import html
import uuid
from datetime import datetime
from pathlib import Path
from urllib.parse import quote
from .protocol import Invalid, file_in, write, write_bytes


def esc(v):
    return html.escape(str(v))


def millis(value):
    return int(datetime.fromisoformat(value).timestamp()*1000)


def publish(root, verdict):
    out = root / "allure-results"
    if out.is_symlink() or (out.exists() and not out.is_dir()):
        raise Invalid("Expected a real Allure results directory inside the selected run")
    write(root/"result.json", verdict)
    lines = ['<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Crystal QA Stand</title>',
             '<style>body{font:16px system-ui;color:#152232;margin:2rem auto;max-width:84rem;padding:0 1rem}h1{font-size:1.65rem}table{border-collapse:collapse;width:100%}td,th{padding:.5rem;border:1px solid #ccd5df;text-align:left;vertical-align:top}small{color:#506377}summary{cursor:pointer}.PASS{color:#186135}.FAIL,.BLOCKED,.UNKNOWN,.INFRA_ERROR,.FLAKY{color:#a43726}code{overflow-wrap:anywhere}</style>',
             f'<h1>Crystal QA Stand · <span class="{esc(verdict["gate"])}">{esc(verdict["gate"])}</span></h1>',
             f'<p><code>{esc(verdict["run_id"])}</code> · {esc(verdict["mode"])} · '+esc(" · ".join(f"{n} {s}" for s,n in verdict["counts"].items()))+'</p>',
             '<p><a href="plan.json">Plan</a> · <a href="result.json">Result JSON</a></p>']
    if "stage_gate" in verdict:
        lines.append("<p>Profile " + esc(verdict["profile"]) + " · stage gate " + esc(verdict["stage_gate"]) + "</p>")
    review = verdict.get("approach_review")
    if isinstance(review, dict) and review.get("decisions"):
        lines.append("<h2>Evidence review</h2><ul>")
        for record in review["decisions"]:
            lines.append("<li>" + " · ".join(esc(record[key]) for key in (
                "goal", "criterion", "decision") if record.get(key)))
            probe = record.get("next_probe")
            if isinstance(probe, dict):
                lines.append("<p>" + " · ".join(esc(probe[key]) for key in (
                    "mechanism", "scope", "probe", "prediction", "exit_when") if probe.get(key)) + "</p>")
            for boundary in record.get("held_boundaries", []):
                if isinstance(boundary, dict):
                    lines.append("<p>" + " · ".join(esc(boundary[key]) for key in (
                        "kind", "scope", "reference") if boundary.get(key)) + "</p>")
            lines.append("</li>")
        lines.append("</ul>")
    if verdict["issues"]:
        lines.append('<ul>'+''.join('<li>'+esc(x)+'</li>' for x in verdict["issues"])+'</ul>')
    lines.append('<table><thead><tr><th>Project and target</th><th>Case</th><th>Evidence scope</th><th>Outcome</th><th>Attempts and primary evidence</th></tr></thead><tbody>')
    for row in verdict["rows"]:
        attempt_lines = []
        for a in row["attempts"]:
            rid = a["receipt_id"]
            links = [f'<a href="receipts/{quote(rid)}.json">receipt</a>']
            links.extend('<a href="'+quote(f"evidence/{rid}/{f['path']}")+'">'+esc(f["path"])+'</a>' for f in a["files"])
            obj, env = a["artifact"], a["environment"]
            detail = f'{esc(a["detail"])} · recovery {esc(a["recovery"])}'
            if obj:
                detail += f'<br><small>{esc(obj.get("kind",""))} · {esc(obj.get("identity",""))} · <code>{esc(obj.get("sha256",""))}</code></small>'
            if env:
                detail += f'<br><small>{esc(env.get("os",""))} · {esc(env.get("arch",""))}</small>'
            attempt_lines.append(f'<details><summary>#{a["attempt"]} {esc(a["status"])}</summary>{detail}<br>'+" · ".join(links)+'</details>')
        detail = esc(row.get("deferred_reason", "")) + ''.join(attempt_lines)+''.join('<p>'+esc(e)+'</p>' for e in row["issues"])
        for boundary in row.get("hold_boundaries", []):
            detail += "<p>" + " · ".join(esc(boundary[k]) for k in ("kind", "scope", "reference")) + "</p>"
        lines.append(f'<tr><td>{esc(row["project_id"])}<br><small>{esc(row["target_id"])}</small></td><td>{esc(row["case_id"])}<br><small>'+("required" if row["required"] else "optional")+f'</small></td><td>{esc(row["domain"])}</td><td class="{esc(row["status"])}">{esc(row["status"])}</td><td>{detail}</td></tr>')
    write_bytes(root / "index.html", "\n".join(lines + ["</tbody></table></html>"]).encode("utf-8"))
    export_allure(root, verdict)


def export_allure(root, verdict):
    out = root/"allure-results"
    out.mkdir(exist_ok=True)
    statuses = {"PASS":"passed","FAIL":"failed","UNKNOWN":"broken","INFRA_ERROR":"broken","NOT_RUN":"skipped"}
    for row in verdict["rows"]:
        for a in row["attempts"]:
            name = ".".join(row[k] for k in ("project_id","target_id","case_id"))
            rid = a["receipt_id"]
            uid = str(uuid.uuid5(uuid.NAMESPACE_URL, f"crystal-qa/{verdict['run_id']}/{rid}"))
            receipt = file_in(root, "receipts/" + rid + ".json")
            attachment = uid+"-attachment.json"
            write_bytes(out / attachment, receipt.read_bytes())
            write(out/(uid+"-result.json"), {
                "uuid":uid, "historyId":str(uuid.uuid5(uuid.NAMESPACE_URL,name)), "fullName":name,
                "name":name, "status":statuses[a["status"]], "stage":"finished",
                "statusDetails":{"message":a["detail"],"flaky":row["status"]=="FLAKY"},
                "start":millis(a["started_at"]),"stop":millis(a["finished_at"]),
                "labels":[{"name":"suite","value":row["project_id"]},{"name":"host","value":row["target_id"]}],
                "parameters":[{"name":"attempt","value":str(a["attempt"])},{"name":"evidence domain","value":row["domain"]}],
                "attachments":[{"name":"Verified attempt and primary evidence hashes","source":attachment,"type":"application/json"}]
            })
