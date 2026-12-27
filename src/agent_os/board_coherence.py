"""Narrow, non-authoritative checks on an already loaded current stage."""
import re

_LABEL = r"\b(?:dev|rc)[0-9]{1,8}\b"
_BUILD = re.compile(_LABEL, re.I)
_CURRENT = re.compile(
    rf"^(?:current build|build|текущая сборка|сборка)(?:\s*[:·—-]\s*|\s+)({_LABEL})",
    re.I,
)
_ROW = re.compile(rf"(?:(?:in|в|shipped in|собрано в)\s+)?({_LABEL})", re.I)
_BOARD = re.compile(r"\b(?:board|доска)\b", re.I)


def review_stage(body: str) -> dict:
    """Report disagreement, never choose a winner by version ordering.

    Limit inference to the opening section. An explicit build supersedes
    inference from delivery rows, which can legitimately describe older work.
    """
    heading = None
    fields = set()
    rows = set()
    fence = None
    for line in body.splitlines():
        line = line.strip()
        if fence:
            if line.startswith(fence) and not line.strip(fence[0]):
                fence = None
            continue
        marker = re.match(r"(?:\x60{3,}|~{3,})", line)
        if marker:
            fence = marker[0]
            continue
        if line.startswith("# "):
            if heading is not None:
                break
            heading = line
            continue
        if line.startswith("##"):
            break
        if heading is None:
            continue
        plain = line.replace("**", "").replace(chr(96), "").strip()
        field = _CURRENT.match(plain)
        if field:
            fields.add(field[1].upper())
        elif plain.startswith("|") and plain.count("|") >= 3:
            state = plain.strip("|").split("|")[-1].strip()
            row = _ROW.fullmatch(state)
            if row:
                rows.add(row[1].upper())
        if len(fields) > 1:
            break

    labels = _BUILD.findall(heading or "")
    title = labels[0].upper() if len(labels) == 1 and _BOARD.search(heading) else None
    if len(fields) > 1:
        evidence, source = sorted(fields), "current_fields"
    elif title and fields and title not in fields:
        evidence, source = [title, *fields], "title_and_current"
    elif title and not fields and len(rows) == 1 and title not in rows:
        evidence, source = [title, *rows], "title_and_rows"
    else:
        return {}
    return {"board_review": {
        "status": "REVIEW",
        "reason": "conflicting_build_labels",
        "source": source,
        "labels": evidence,
        "next_action": "reconcile_current_build_with_delivery_evidence",
    }}
