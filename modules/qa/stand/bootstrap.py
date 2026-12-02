"""Create a project-owned adapter directory and inspect declared prerequisites."""
import os
import platform
from pathlib import Path
import shutil
from .protocol import Invalid, identifier, read, write


def pairs_for(platform_id):
    cases = {
        "web": [("document", "web_source", True, []),
                ("page", "browser", False, [])],
        "android": [("manifest", "android_source", True, []),
                    ("debug-apk", "android_build", False, ["java"]),
                    ("unit-tests", "android_unit_tests", False, ["java"]),
                    ("device-smoke", "physical_lab", False, ["adb"])],
    }
    cases = cases.get(platform_id, [("native-smoke", "native_runtime", False, [])])
    pairs = [dict(platform=platform_id, target_id=platform_id, case_id=case, domain=domain,
                 light=light, tools=tools, required=True) for case, domain, light, tools in cases]

    for pair in pairs:
        if platform_id == "web":
            pair["input_binding"] = {"kind": "file", "input": "web_entry", "parameters": (
                ["web_selector"] if pair["domain"] == "browser" else [])}
        if platform_id == "android" and pair["domain"] != "physical_lab":
            pair["input_binding"] = {"kind": ("android_manifest" if pair["case_id"] == "manifest" else "android_tree"),
                                     "input": "android_project",
                                     "parameters": ["android_module", "use_project_gradlew"]}
    return pairs

def bootstrap(project, destination, platforms):
    project = identifier(project)
    selected = [identifier(value) for value in platforms]
    if len(set(selected)) != len(selected):
        raise Invalid("Duplicate requested platform")
    path = destination.absolute()
    if path.exists() or path.is_symlink():
        raise Invalid("The adapter destination already exists")
    # Reserve a new directory with mkdir (no existing path is replaced).
    path.mkdir(mode=0o700)
    try:
        shutil.copyfile(Path(__file__).resolve().parents[1] / "templates" / "adapter.py", path / "adapter.py")
        pairs = [pair for name in selected for pair in pairs_for(name)]
        write(path / "project.json", {"id": project, "adapter": "adapter.py", "pairs": pairs})
    except BaseException:
        for name in ("project.json", "adapter.py"):
            (path / name).unlink(missing_ok=True)
        path.rmdir()
        raise
    return {"project_id": project, "directory": str(path), "platforms": selected}


def doctor(projects):
    inventories = []
    for root in projects:
        config = read(root / "project.json")
        project = identifier(config["id"])
        targets = []
        for pair in config["pairs"]:
            names = pair.get("tools", [])
            if not isinstance(names, list):
                raise Invalid("pair.tools must be a list of executable names")
            available = {identifier(name): shutil.which(identifier(name)) is not None for name in names}
            targets.append(dict(platform=pair.get("platform", pair["target_id"]), target_id=pair["target_id"],
                                case_id=pair["case_id"], domain=pair["domain"], tools=available))
        inventories.append({"project_id": project, "pairs": targets})
    return dict(os=platform.system(), arch=platform.machine(), python=platform.python_version(),
                worker_supported=os.name == "posix", projects=inventories, adapters_executed=False)
