"""Project-owned starter adapter. Private bindings live in lab --inputs JSON."""
import hashlib
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import struct
import tempfile
import xml.etree.ElementTree as ET
import zipfile


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def outcome(request, status, detail, proof=None, kind=None, fingerprint=None):
    domain = request["pair"]["domain"]
    result = dict(status=status, detail=detail, domain=domain, environment={}, artifact={},
                  evidence=[], recovery="NOT_REQUIRED")
    if proof is not None:
        file = Path(request["evidence_dir"]) / "observation.json"
        file.write_text(json.dumps(proof, ensure_ascii=False, indent=2), encoding="utf-8")
        result.update(environment={"os": platform.system(), "arch": platform.machine()},
                      artifact={"identity": request["project_id"] + "/" + request["case_id"],
                                "kind": kind, "sha256": fingerprint, "evidence_scope": domain},
                      evidence=[file.name])
    return result


class Document(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = set()

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag)


def web(request):
    inputs = request["inputs"]
    path = Path(inputs.get("web_entry", ""))
    if not path.is_absolute() or not path.is_file():
        return outcome(request, "NOT_RUN", "Bind web_entry to the absolute HTML entry file")
    entry_bytes = path.read_bytes()
    artifact = hashlib.sha256(entry_bytes).hexdigest()
    if request.get("bound_source_sha256") != artifact:
        return outcome(request, "NOT_RUN", "Selected HTML differs from the planned source")
    if request["case_id"] == "document":
        parser = Document()
        parser.feed(entry_bytes.decode("utf-8"))
        valid = {"html", "body"}.issubset(parser.tags)
        return outcome(request, "PASS" if valid else "FAIL", "Checked HTML document and body",
                       {"tags": sorted(parser.tags)}, "html_source", artifact)
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return outcome(request, "NOT_RUN", "Playwright is unavailable in this worker interpreter")
    selector = inputs.get("web_selector")
    if not selector:
        return outcome(request, "NOT_RUN", "Bind a visible element using web_selector")
    # Offline static smoke with the exact selected entry; a full site, server,
    # authentication and product journeys belong in a project adapter.
    with sync_playwright() as api:
        selected = inputs.get("web_browser", api.chromium.executable_path)
        if not Path(selected).is_absolute() or not os.access(selected, os.X_OK):
            return outcome(request, "NOT_RUN", "Bind an installed Chromium or install the matching Playwright browser")
        browser = api.chromium.launch(executable_path=selected, chromium_sandbox=True)
        try:
            context = browser.new_context(offline=True)
            page = context.new_page()
            target = "https://qa-entry.invalid/"
            page.route("**/*", lambda route: (route.fulfill(body=entry_bytes, content_type="text/html")
                                              if route.request.url == target else route.abort()))
            page.goto(target, wait_until="load", timeout=15000)
            visible = page.locator(selector).first.is_visible()
            proof = {"selector": selector, "visible": visible, "browser_version": browser.version}
        finally:
            browser.close()
    return outcome(request, "PASS" if visible else "FAIL", "Observed the bound element in offline Chromium",
                   proof, "html_source", artifact)


def contained(root, relative):
    p = Path(relative)
    if p.is_absolute() or ".." in p.parts:
        raise ValueError("Expected a project-relative path")
    result = (root / p).resolve()
    result.relative_to(root)
    return result


def copy_source(source, destination):
    if source == destination or source in destination.parents:
        raise ValueError("Temporary Android build directory must lie outside the source checkout")
    fingerprint = hashlib.sha256()
    excluded = {".git", ".idea", ".gradle", ".kotlin", "build", ".cxx", ".externalNativeBuild"}
    for root, dirs, files in os.walk(source):
        here = Path(root)
        dirs[:] = sorted(d for d in dirs if d not in excluded)
        for name in dirs + files:
            if (here / name).is_symlink():
                raise ValueError("Bind a self-contained Android source without symlinks")
        for name in sorted(files):
            original = here / name
            if not original.is_file():
                raise ValueError("Android source contains a non-regular file")
            relative = original.relative_to(source)
            copied = destination / relative
            copied.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(original, copied)
            fingerprint.update(relative.as_posix().encode() + b"\x00" + bytes.fromhex(digest(copied)))
    return fingerprint.hexdigest()


def android(request):
    options, case = request["inputs"], request["case_id"]
    src = Path(options.get("android_project", ""))
    if not src.is_absolute() or not src.is_dir():
        return outcome(request, "NOT_RUN", "Bind android_project to a trusted Android Gradle checkout")
    src = src.resolve()
    module = options.get("android_module", "app")
    if not isinstance(module, str) or not re.fullmatch(r"[A-Za-z0-9_-]+(:[A-Za-z0-9_-]+)*", module):
        raise ValueError("Invalid Android module")
    relative_module = Path(*module.split(":"))
    manifest = contained(src, relative_module / "src/main/AndroidManifest.xml")
    if case == "manifest":
        if not manifest.is_file():
            return outcome(request, "NOT_RUN", "No main manifest at the selected Android module")
        digest_value = digest(manifest)
        if digest_value != request.get("bound_source_sha256"):
            return outcome(request, "NOT_RUN", "Selected manifest differs from the planned source")
        try:
            tag = ET.parse(manifest).getroot().tag
        except ET.ParseError:
            tag = None
        return outcome(request, "PASS" if tag == "manifest" else "FAIL", "Parsed main Android manifest",
                       {"root_tag": tag}, "android_manifest", digest_value)
    if case not in {"debug-apk", "unit-tests"}:
        return outcome(request, "NOT_RUN", "This device needs a project-owned qualified runtime driver")
    if request["mode"] != "provision":
        return outcome(request, "NOT_RUN", "Use provision to build the selected source in a fresh directory")
    gradle = options.get("android_gradle")
    if not gradle and options.get("use_project_gradlew") is not True:
        return outcome(request, "NOT_RUN", "Bind android_gradle or explicitly enable the project Gradle wrapper")
    if gradle and (not Path(gradle).is_absolute() or not os.access(gradle, os.X_OK)):
        return outcome(request, "NOT_RUN", "The bound Gradle executable is unavailable")
    java = shutil.which("java") or Path(os.environ.get("JAVA_HOME", "")) / "bin/java"
    if not os.access(java, os.X_OK):
        return outcome(request, "NOT_RUN", "Java is unavailable for Android Gradle execution")
    task = "assembleDebug" if case == "debug-apk" else "testDebugUnitTest"
    with tempfile.TemporaryDirectory(prefix="qa-android-") as temp:
        work = Path(temp) / "project"
        source_hash = copy_source(src, work)
        if request.get("bound_source_sha256") != source_hash:
            return outcome(request, "NOT_RUN", "Staged Android project differs from the planned source")
        exe = gradle or str(work / "gradlew")
        if not os.access(exe, os.X_OK):
            return outcome(request, "NOT_RUN", "The project has no executable Gradle wrapper")
        args = [exe, "--offline", "--no-daemon", "--no-build-cache", ":" + module + ":" + task]
        with tempfile.TemporaryFile() as log:
            proc = subprocess.run(args, cwd=work, stdin=subprocess.DEVNULL, stdout=log, stderr=log)
        proof = {"task": task, "exit": proc.returncode, "source_sha256": source_hash}
        build = contained(work, relative_module / "build")
        if proc.returncode:
            return outcome(request, "UNKNOWN", "Gradle exited " + str(proc.returncode) + " at " + task
                           + "; the toolchain or product cause is unresolved",
                           proof, "android_project_source", source_hash)
        if case == "debug-apk":
            files = sorted(build.glob("outputs/apk/debug/*.apk"))
            if len(files) != 1:
                return outcome(request, "FAIL", "Expected one fresh debug APK for the selected module",
                               proof, "android_project_source", source_hash)
            apk = contained(work, files[0].relative_to(work))
            try:
                with zipfile.ZipFile(apk) as archive:
                    metadata = archive.getinfo("AndroidManifest.xml")
                    with archive.open(metadata) as compiled:
                        header = compiled.read(8)
                    valid = (len(header) == 8 and struct.unpack("<HHI", header) == (3, 8, metadata.file_size)
                             and metadata.file_size > 8 and archive.testzip() is None)
            except (zipfile.BadZipFile, KeyError):
                valid = False
            proof.update(apk=apk.name, bytes=apk.stat().st_size, zip_manifest=valid, apk_sha256=digest(apk))
            if valid:
                retained = Path(request["evidence_dir"]) / "debug.apk"
                shutil.copyfile(apk, retained)
                result = outcome(request, "PASS", "Built and verified the fresh debug APK", proof, "debug_apk", digest(retained))
                result["evidence"].append(retained.name)
                return result
            return outcome(request, "FAIL", "Debug APK did not pass archive and manifest checks",
                           proof, "android_project_source", source_hash)
        ran, skipped, failed = 0, 0, 0
        reports = sorted(build.glob("test-results/testDebugUnitTest/TEST-*.xml"))
        hashes = []
        cases = []
        for report in reports:
            path = contained(work, report.relative_to(work))
            hashes.append(digest(path))
            for test in ET.parse(path).iter("testcase"):
                state = "SKIPPED" if test.find("skipped") is not None else (
                    "FAIL" if test.find("failure") is not None or test.find("error") is not None else "PASS")
                cases.append({"class": test.get("classname"), "name": test.get("name"), "result": state})
                if state == "SKIPPED":
                    skipped += 1
                else:
                    ran += 1
                    failed += int(test.find("failure") is not None or test.find("error") is not None)
        proof.update(executed=ran, skipped=skipped, failed=failed, junit_sha256=hashes, test_cases=cases)
        return outcome(request, "PASS" if ran and not failed else "FAIL",
                       "Checked executed JUnit cases from this fresh build", proof, "android_project_source", source_hash)


def main():
    request = json.loads(Path(sys.argv[1]).read_text())
    handler = {"web": web, "android": android}.get(request["pair"]["platform"])
    result = (handler(request) if handler else outcome(request, "NOT_RUN", "Bind a project-owned native driver"))
    Path(sys.argv[2]).write_text(json.dumps(result))


if __name__ == "__main__":
    main()
