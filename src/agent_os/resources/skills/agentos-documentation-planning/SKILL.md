---
name: agentos-documentation-planning
description: "Select and maintain project documentation according to project type, risk, and actual change."
---

# agentos-documentation-planning

Input: the current dossier/inventory, verified project types and features, and
the applicable selection from entry or read-only diagnosis. For temporary
diagnostic level 0, follow **Project diagnostics** in `resources/docs/PROCESS.md`
or `agentos workflow guidance --method project-diagnostics`. Compare actual
sources with the owning documents; expose missing, stale or conflicting content
and update it through its writer within the authorized scope. Retain UNKNOWN
and reasoned N/A, the saved 1–5 mode and a clear next action. A completed audit
does not certify that every document or product behavior is correct.

Use the document catalog to select meaningful IDs and suitable formats. Do not
create OpenAPI, ERD, or policies that the change does not need. A small document
may satisfy several IDs; a complex project may separate product, architecture,
data, contracts, and operations.

Build documentation from the evidence-backed architecture and ×N diagrams,
not as a substitute for understanding the system. Reuse the same canonical
architecture and journal; do not create a second diagram/report set for each
zoom or edit. Preserve links between overview, enlarged branches, evidence,
measurements, decisions and accepted simplifications. A document must distinguish
observed facts, hypotheses, proposed removals/replacements and UNKNOWN.

Fill templates with facts, sources, decisions, unknowns, and an owner. Register
current document hashes; the stage document must name the exact task. Read the
result as the next developer: what is this, how does it work, what is complete,
and what happens next? Output a current document registry, applicability reasons,
and readiness evidence. Contradictions and placeholders are not current documents.

Root or inherited `AGENTS.md` is a short routing index: scope, universal limits,
and links to relevant documents and skills. Keep details in project docs and load
them on demand. Verify dated status against current source or runtime. A size
target is editorial guidance, not a gate. A read-only request may flag truncation
risk but does not authorize rewriting instructions.

The installed `resources/docs/PROCESS.md` and README are normative; locate them with
`agentos resources`. Project gates apply to real changes. Reading requires no
intake or observation. Native hooks remain excluded and must not be enabled or
restored. Neither CLI output nor profile text grants external authority.
