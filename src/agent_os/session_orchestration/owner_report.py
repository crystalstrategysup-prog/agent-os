"""Standalone and text views share the same journal-derived report."""

from html import escape


STAGE_LABELS = {
    'session_orchestration': 'Session orchestration',
    'continuous_task_queue': 'CTQ',
}


def _show(value):
    return 'unknown' if value is None else str(value)


def text_report(report):
    cover = report['coverage']
    lines = [f"{report['project_id']} · {report['run_id']} · {report['checked_at']} · Stage · {STAGE_LABELS[report['stage']]}",
             f"Accepted {cover['accepted']} of {cover['total']} · In progress {report['in_progress']} · Awaiting review {report['awaiting_review']} · Blocked {report['blocked']}",
             f"Weighted progress {_show(report['percent'])}% · Estimated seconds remaining: {_show(report['forecast_remaining_seconds'])}"]
    for idx, row in enumerate(report['rows'], 1):
        lines.append(f"{idx}. {row['item_id']} · {row['status']} · {_show(row['last_changed_at'])} · {_show(row['source_event_id'])}")
    return '\n'.join(lines)


def html_report(report):
    esc = lambda x: escape(_show(x), quote=True)
    def row(r):
        estimate = f"{esc(r['baseline_points'])} → {esc(r['points'])}"
        return (f"<tr><th scope='row'>{esc(r['item_id'])}</th><td>{esc(r['status'])}</td>"
                f"<td>{estimate}</td><td>{esc(r['last_changed_at'])}</td><td>{esc(r['source_event_id'])}</td></tr>")
    items = ''.join(row(r) for r in report['rows'])
    queues = ''.join(f"<li><b>{esc(k)}</b> · ready {esc(v['ready'])} · reserve {esc(v['minimum'])}/{esc(v['target'])}</li>"
                     for k, v in report.get('queues', {}).items())
    blockers = ''.join(f"<li>{esc(r['item_id'])} · {esc(r.get('blocker') or r.get('dependencies_pending'))}</li>"
                       for r in report['rows'] if r['status'] in ('blocked', 'waiting_dependencies'))
    cover = report['coverage']
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Summary {esc(report['project_id'])}</title><style>
:root{{color-scheme:light;font:16px/1.5 system-ui,sans-serif;color:#18252b;background:#f6f7f3}}
main{{margin:auto;max-width:76rem;padding:clamp(1rem,5vw,4rem)}}h1{{font-family:Georgia,serif;font-size:clamp(2rem,5vw,4rem);margin:.25rem 0}}
h2{{font-size:1.25rem}}small,time{{color:#475363}}section,details{{background:white;border:1px solid #cfd7d2;border-radius:.5rem;padding:1rem;margin:1rem 0}}
dl{{display:flex;flex-wrap:wrap;gap:2rem}}dt{{color:#475363}}dd{{margin:0;font-weight:650;font-size:1.45rem}}table{{border-collapse:collapse;width:100%;text-align:left}}
th,td{{padding:.55rem;border-bottom:1px solid #d6dad6}}.scroll{{overflow:auto}}summary{{cursor:pointer;font-weight:650}}progress{{width:100%;accent-color:#19735b}}
</style><main><header><small>AgentOS · {esc(report['run_id'])}</small><h1>{esc(report['project_id'])}</h1>
<time>{esc(report['checked_at'])}</time><p>Stage · {STAGE_LABELS[report['stage']]} · Result · {esc(report['outcome'])}</p></header><section><h2>Progress</h2><dl>
<div><dt>Accepted</dt><dd>{cover['accepted']} / {cover['total']}</dd></div><div><dt>In progress</dt><dd>{report['in_progress']}</dd></div>
<div><dt>Awaiting review</dt><dd>{report['awaiting_review']}</dd></div><div><dt>Blocked</dt><dd>{report['blocked']}</dd></div><div><dt>Estimated seconds remaining</dt><dd>{esc(report['forecast_remaining_seconds'])}</dd></div>
</dl><progress value="{cover['accepted']}" max="{max(1,cover['total'])}" aria-label="Accepted work items"></progress></section>
<details open><summary>Roadmap</summary><div class="scroll"><table><thead><tr><th>Item</th><th>Status</th><th>Estimate, initial → current</th><th>Updated (UTC)</th><th>Event</th></tr></thead>
<tbody>{items}</tbody></table></div></details><details open><summary>Role queues</summary><ul>{queues}</ul></details>
<details><summary>Dependencies and blockers</summary><ul>{blockers}</ul></details><footer>Journal revision {report['revision']}</footer></main></html>"""
