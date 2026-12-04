# Runtime verification

Accept an explicit managed foundation root from the task. Resolve `current`
and verify it is a direct child of that root's `releases` directory. Require
`.venv/bin/agentos`, `.venv/bin/atlasctl` and exactly one
`crystal_agent_os-*.dist-info/METADATA` in the selected Python site-packages.

The probe uses only the standard library. Run with Python `-B`; subprocesses
inherit `PYTHONDONTWRITEBYTECODE=1`. It has no installation, user-data, registry,
service, network, authentication or publication operation. It reads no sessions
or transcripts. Fixed CLI calls have a 12-second deadline and a combined 64 KiB
stdout/stderr cap. Cleanup kills only the newly created process group and reaps
its direct child, with no retry. Require POSIX process groups. This is not an OS
sandbox or protection against a changed executable that escapes its group.

The audit profile classifies this audit using real installed AgentOS policy.
It grants no later mutation rights. Fail on version disagreement, symlink
movement observed through target/inode/timestamp pins, missing executable, failed
command, timeout, malformed/nonfinite/duplicate/deep JSON, or disagreement with
the typed read-only audit profile and foundation route. Matching before/after
pins do not establish continuous writer quiescence.

New CLI processes and selected `current` prove only new invocation resolution.
Existing workers may retain old imports. Preserve them unless their lifecycle
is explicitly authorized.

Use the actual registered binding for other Atlas commands. If a source policy
is required, read its content from the selected source or verified installed
resource; a hash or path alone does not establish that it was read.
