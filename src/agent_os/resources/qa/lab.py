#!/usr/bin/env python3
import argparse
import json
import os
import socket
import sqlite3
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from stand import resources
from stand.bootstrap import bootstrap, doctor
from stand.bindings import bind_active_jobs
from stand.profiles import jobs_digest, observations, seal_holds, select
from stand.fleet import collect, worker
from stand.gate import evaluate
from stand.protocol import Invalid, identifier, read, seal
from stand.report import publish
from stand.runner import execute, make_plan

BASE = Path(__file__).resolve().parent


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run product adapters and verify every required target/case.")
    cmds = parser.add_subparsers(dest="command", required=True)
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--project", type=Path, action="append", required=True, help="trusted project adapter directory; repeatable")
    shared.add_argument("--out", "--runs", type=Path, help="parent for unique run directories (required for writes)")
    shared.add_argument("--inputs", type=Path, help="private JSON object keyed by project ID")
    run_options = argparse.ArgumentParser(add_help=False)
    run_options.add_argument("--resource-store", type=Path, help="authoritative local resource register")
    run_options.add_argument("--hold-job", action="append", type=json.loads, default=[], metavar="JSON",
                             help="withhold a reviewed job and preserve its original effect boundary")
    run_options.add_argument("--expect-jobs-digest", help="execute only these reviewed job contracts")
    run_options.add_argument("--timeout", type=int, default=180, help="maximum seconds per adapter call")
    plan_options = argparse.ArgumentParser(add_help=False)
    plan_options.add_argument("--mode", choices=["attach","provision"], default="attach")
    plan_options.add_argument("--run-id")
    plan_options.add_argument("--profile", choices=["light", "full"], default="full")
    plan_options.add_argument("--platform", action="append", default=[], metavar="PROJECT=PLATFORM")
    plan_options.add_argument("--light-case", action="append", default=[], metavar="PROJECT=TARGET/CASE",
                              help="explicit light scope for legacy project adapters")
    plan_options.add_argument("--development-level", type=int, choices=range(1, 6))
    plan_options.add_argument("--development-scope")
    plan_options.add_argument("--bind-worker", action="append", default=[], metavar="ID=HOSTNAME")
    plan_options.add_argument("--retry", type=int, choices=range(4), default=0)
    cmds.add_parser("run",parents=[shared,run_options,plan_options])
    planning = cmds.add_parser("plan", parents=[shared, plan_options])
    planning.add_argument("--preview", action="store_true",
                          help="print the unsealed plan payload without creating run files")
    w = cmds.add_parser("worker",parents=[shared,run_options])
    w.add_argument("--plan",type=Path,required=True)
    w.add_argument("--worker-id",required=True)
    c = cmds.add_parser("collect")
    c.add_argument("run_dir",type=Path)
    c.add_argument("--from",dest="source",type=Path,required=True)
    c.add_argument("--worker-id",required=True)
    init = cmds.add_parser("init", help="create a new project-owned QA adapter")
    init.add_argument("--project-id", required=True)
    init.add_argument("--directory", type=Path, required=True)
    init.add_argument("--platform", action="append", required=True)
    health = cmds.add_parser("doctor", help="inspect declared tools without executing adapters")
    health.add_argument("--project", type=Path, action="append", required=True)
    for name in ("gate","report","observe"):
        cmd = cmds.add_parser(name)
        cmd.add_argument("run_dir",type=Path)
    resource = cmds.add_parser("resource")
    resource.add_argument("action", choices=["register","status"])
    resource.add_argument("--store", type=Path, required=True)
    resource.add_argument("--id")
    args = parser.parse_args(argv)
    if args.command == "init":
        print(json.dumps(bootstrap(args.project_id, args.directory, args.platform), ensure_ascii=False))
        return 0
    if args.command == "doctor":
        print(json.dumps(doctor(args.project), ensure_ascii=False))
        return 0
    if args.command == "resource":
        if args.action == "register":
            resources.register(args.store,identifier(args.id))
        print(json.dumps(resources.status(args.store),ensure_ascii=False,indent=2))
        return 0
    if args.command == "collect":
        return collect(args.run_dir.resolve(),args.source.resolve(),args.worker_id)
    if args.command in {"run","plan","worker"}:
        if hasattr(args,"timeout") and not 1 <= args.timeout <= 14400:
            raise Invalid("timeout must be between 1 and 14400 seconds")
        projects = [path.resolve(strict=True) for path in args.project]
        if args.out is None and not getattr(args, "preview", False):
            raise Invalid("Supply --out for this QA operation")
        output = args.out.resolve() if args.out else None
        if output is not None and any(output == project or project in output.parents for project in projects):
            raise Invalid("Keep run output outside the pinned adapter directory")
        inputs = read(args.inputs) if args.inputs else {}
        if not isinstance(inputs,dict):
            raise Invalid("Inputs must be an object keyed by project ID")
        if args.command == "worker":
            return worker(args.plan,args.out,args.worker_id,projects,inputs,args.resource_store,args.timeout,args.expect_jobs_digest,args.hold_job)
        run_id = args.run_id or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ-")+uuid.uuid4().hex[:12]
        hosts = {}
        for spec in args.bind_worker:
            name, sep, hostname = spec.partition("=")
            if not sep or not hostname or name in hosts:
                raise Invalid("Invalid or duplicate worker binding")
            hosts[identifier(name)] = hostname
        plan, adapters = make_plan(projects, inputs, run_id, args.mode, args.retry, hosts,
                                   args.development_level, args.development_scope, bind_inputs=False)
        select(plan, args.profile, args.platform, args.light_case)
        bind_active_jobs(plan, inputs)
        plan["jobs_digest"] = jobs_digest(plan["jobs"])
        if args.command == "run":
            seal_holds(plan, args.hold_job, args.expect_jobs_digest)
        if args.command == "plan" and any(j["worker"] == "local" for j in plan["jobs"]):
            plan["hosts"].setdefault("local", socket.gethostname())
        if args.command == "plan" and args.preview:
            print(json.dumps(plan, ensure_ascii=False))
            return 0
        if args.command == "plan" and set(j["worker"] for j in plan["jobs"])-set(plan["hosts"]):
            raise Invalid("Every distributed worker needs a hostname binding")
        root = args.out.resolve()/run_id
        root.parent.mkdir(parents=True,exist_ok=True)
        root.mkdir(mode=0o700)
        print(f"RUN_DIR={root}",flush=True)
        if args.command == "plan":
            print("PLAN_SHA256="+seal(root/"plan.json",plan))
            return 0
        execute(root,plan,adapters,inputs,args.resource_store,args.timeout)
    else:
        root = args.run_dir.resolve()
    verdict = evaluate(root)
    if args.command == "observe":
        print(json.dumps(dict(verdict, observations=observations(verdict)), ensure_ascii=False))
        return 0
    if args.command != "gate":
        publish(root, verdict)
    required = [r for r in verdict["rows"] if r["required"]]
    print(json.dumps(dict(run_id=verdict["run_id"],gate=verdict["gate"],counts=verdict["counts"],
                          required=len(required),stage_gate=verdict.get("stage_gate", verdict["gate"]),
                          issues=verdict["issues"]), ensure_ascii=False))
    return 0 if verdict["gate"] == "PASS" else 2


if __name__=="__main__":
    os.umask(0o077)
    try:
        sys.exit(main())
    except (Invalid,OSError,sqlite3.Error,ValueError,TypeError,KeyError,AttributeError) as exc:
        print(f"ERROR: {exc}",file=sys.stderr)
        sys.exit(1)
