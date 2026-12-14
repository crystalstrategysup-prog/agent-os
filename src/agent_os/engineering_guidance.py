"""Materialize the existing public engineering method, without task or host effects.

PROCESS.md remains the sole normative source. Returning its actual selected text
proves which bytes were supplied, never that a client read or followed them.
"""

from __future__ import annotations

import re
from pathlib import Path

from . import __version__, planning
from .development_level import default, normalize
from .safeio import GateError, sha

PROCESS_PATH = Path(__file__).parent / "resources" / "docs" / "PROCESS.md"
DEFAULT_METHOD = "project-development"
COMMON_METHOD = "solution-integrity"
DIAGNOSTIC_METHOD = "project-diagnostics"
HYGIENE_METHOD = "workspace-hygiene"
MICROSCOPE_METHOD = "crystal-microscope"
EXTERNAL_JOURNAL_METHOD = "external-journal"
METHODS = (DEFAULT_METHOD, planning.METHOD, "causal-debugging", COMMON_METHOD, DIAGNOSTIC_METHOD,
           HYGIENE_METHOD, MICROSCOPE_METHOD, "chatgpt-orchestration", EXTERNAL_JOURNAL_METHOD)
PLANNING_METHODS = (DEFAULT_METHOD, DIAGNOSTIC_METHOD, "chatgpt-orchestration", planning.METHOD,
                    EXTERNAL_JOURNAL_METHOD)
START = "<!-- agentos:project-development:start -->"
END = "<!-- agentos:project-development:end -->"
MAX_DOCUMENT_BYTES = 128 * 1024
MAX_SECTION_BYTES = 16 * 1024
# The current canonical project-development section is 16,732 UTF-8 bytes.
# Keep the existing common/other-method and aggregate bounds unchanged.
MAX_PROJECT_DEVELOPMENT_BYTES = 17 * 1024
MAX_CONTENT_BYTES = 2 * MAX_SECTION_BYTES + 2


def _section(text: str, method: str) -> tuple[str, tuple[int, int]]:
    start = f"<!-- agentos:{method}:start -->"
    end = f"<!-- agentos:{method}:end -->"
    if (text.count(start) != 1 or text.count(end) != 1
            or text.index(end) <= text.index(start)):
        raise GateError("engineering_guidance_section_invalid")
    first, last = text.index(start), text.index(end)
    content = text[first + len(start):last].strip()
    limit = MAX_PROJECT_DEVELOPMENT_BYTES if method == DEFAULT_METHOD else MAX_SECTION_BYTES
    if not content or len(content.encode("utf-8")) > limit:
        raise GateError("engineering_guidance_section_bound")
    return content, (first, last + len(end))


def _read_process() -> tuple[bytes, str]:
    try:
        if PROCESS_PATH.is_symlink() or not PROCESS_PATH.is_file():
            raise GateError("engineering_guidance_document_required")
        with PROCESS_PATH.open("rb") as stream:
            raw = stream.read(MAX_DOCUMENT_BYTES + 1)
        if len(raw) > MAX_DOCUMENT_BYTES:
            raise GateError("engineering_guidance_document_bound")
        text = raw.decode("utf-8")
    except (OSError, UnicodeError) as exc:
        raise GateError("engineering_guidance_document_unavailable") from exc
    return raw, text


def _hygiene_fragment(text: str) -> dict:
    content, _bounds = _section(text, HYGIENE_METHOD)
    raw = content.encode("utf-8")
    return {"source": "docs/PROCESS.md#" + HYGIENE_METHOD, "content": content,
            "content_bytes": len(raw), "content_sha256": sha(raw)}


def workspace_hygiene() -> dict:
    """Read the same bounded method for reports without inventing an engineering goal."""
    _raw, text = _read_process()
    return _hygiene_fragment(text)


def _reading(content: str, selected: str) -> dict:
    """Index complete Markdown units in this response, without doubling its text."""
    # Keep the shared laws intact. Its adjacent title and revision headings
    # form one unit. Only index subheadings in the selected additional method.
    first = len(content) - len(selected)
    starts = [0]
    if first:
        starts.append(first)
        starts.extend(first + m.start() for m in re.finditer(r"^### ", selected, re.MULTILINE))
    return {
        "selected": starts.index(first),
        "starts": starts,
        "read": "Parse JSON first. For g = foundation_guidance or the direct object, "
                "set i = g['reading']['selected'] for the selected method. "
                "Use character offsets in this same response: "
                "p = g['reading']['starts'] + [len(g['content'])]. "
                "Print g['content'][p[i]:] for the whole method or g['content'][p[i]:p[i+1]] for one unit. "
                "Read all required parts in order, including the shared laws and supplied policies. "
                "A prefix, digest or MATERIALIZED does not show application. "
                "Resume the open question on the retained revision and perform its next permitted check.",
    }


def load(method: str = DEFAULT_METHOD, *, development: dict | None = None, investigation: dict | None = None) -> dict:
    """Read shared laws and the selected bounded method without side effects."""
    if method not in METHODS:
        raise GateError("engineering_guidance_unknown_method")
    selected = default() if development is None else normalize(development)
    raw, text = _read_process()
    methods = (COMMON_METHOD,) if method == COMMON_METHOD else (COMMON_METHOD, method)
    fragments, sections = [], []
    previous_end = -1
    for selected_method in methods:
        fragment, (first, last) = _section(text, selected_method)
        if first < previous_end:
            raise GateError("engineering_guidance_section_invalid")
        previous_end = last
        encoded_fragment = fragment.encode("utf-8")
        fragments.append(fragment)
        sections.append({
            "source": f"docs/PROCESS.md#{selected_method}",
            "content_sha256": sha(encoded_fragment),
            "content_bytes": len(encoded_fragment),
        })
    content = "\n\n".join(fragments)
    encoded = content.encode("utf-8")
    if len(encoded) > MAX_CONTENT_BYTES:
        raise GateError("engineering_guidance_section_bound")
    result = {
        "schema": "agentos.engineering-guidance/v1",
        "status": "MATERIALIZED",
        "version": __version__,
        "source": f"docs/PROCESS.md#{method}",
        "development": selected,
        "document_sha256": sha(raw),
        "content_sha256": sha(encoded),
        "content_bytes": len(encoded),
        "content": content,
        "sections": sections,
        "reading": _reading(content, fragments[-1]),
        "authority_granted": False,
        "native_hooks": "DISABLED",
        "behavior_compliance": "NOT_PROVEN",
        "writes": [],
    }
    from .microscope_module import _IntegrityError, describe_context

    # The native instrument is part of every engineering entry, not a separate
    # skill-installation prerequisite. Reference the already read PROCESS bytes;
    # an unselected method is not loaded or claimed to have been applied.
    try:
        microscope = (describe_context(development=selected) if investigation is None else
                      describe_context(development=selected, investigation=investigation))
    except _IntegrityError as exc:
        # The native module emits fixed, public-safe integrity reason codes.
        raise GateError("engineering_microscope_unavailable:" + str(exc)) from exc
    microscope_section = next(
        (section for section in sections
         if section["source"] == f"docs/PROCESS.md#{MICROSCOPE_METHOD}"), None
    )
    microscope["method"] = {
        "id": MICROSCOPE_METHOD,
        "source": f"docs/PROCESS.md#{MICROSCOPE_METHOD}",
        "document_sha256": result["document_sha256"],
        "content_loaded": microscope_section is not None,
        "content_sha256": microscope_section["content_sha256"] if microscope_section else None,
        "content_bytes": microscope_section["content_bytes"] if microscope_section else None,
        "lookup": ["agentos", "workflow", "guidance", "--method", MICROSCOPE_METHOD,
                   "--development-level", str(selected["level"]),
                   "--development-scope", selected["scope"]],
    }
    result["microscope"] = microscope
    result["planning"] = planning.describe()
    if method in PLANNING_METHODS:
        plan_text, _bounds = _section(text, planning.METHOD)
        # Keep the established selected-method bytes/digest and their bound.
        # The capsule binds this additional, separately bounded policy as well.
        plan_bytes = plan_text.encode("utf-8")
        result["planning"].update(source="docs/PROCESS.md#" + planning.METHOD,
                                  content=plan_text, content_bytes=len(plan_bytes),
                                  content_sha256=sha(plan_bytes))
    if method not in (COMMON_METHOD, HYGIENE_METHOD):
        # One separately bounded carrier. Do not also copy this body into the
        # Work snapshot below: context capsules retain their existing limit.
        # Explicit hygiene already carries this body in content/sections, while
        # standalone laws remain independent of any unselected method.
        result["workspace_hygiene"] = _hygiene_fragment(text)
    # Normal development entry and orchestration deliver the actual optional
    # policy, separately from the selected method's existing content/hash.
    # This is instruction materialization only: no journal lookup or creation.
    from . import work_module

    if method in (DEFAULT_METHOD, "chatgpt-orchestration", EXTERNAL_JOURNAL_METHOD):
        external_text, _bounds = _section(text, EXTERNAL_JOURNAL_METHOD)
        result["work"] = work_module.snapshot(external_text, planning_text=result["planning"]["content"])
    else:
        result["work"] = work_module.identity()
    if method == DIAGNOSTIC_METHOD:
        # A method lookup supplies instructions; only an explicit diagnostic run
        # changes the task's temporary mode. The saved 1–5 choice stays intact.
        result["execution"] = {
            "level": 0, "mode": "diagnostic", "temporary": True,
            "return_development": selected, "lifecycle": "GUIDANCE_ONLY",
        }
    return result
