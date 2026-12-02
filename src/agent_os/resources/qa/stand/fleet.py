import hashlib
import json
import stat
import uuid
from contextlib import contextmanager
import os
import socket
from pathlib import Path
from .gate import evaluate
from .profiles import checked_holds, jobs_digest, plan_jobs
from .protocol import Invalid, file_in, identifier, read, unseal
from .runner import execute


def worker(planpath, out, worker_id, projects, inputs, store, timeout, expected_jobs=None, hold_records=()):
    plan, digest = unseal(planpath)
    plan_jobs(plan)
    name = identifier(worker_id)
    hostname = socket.gethostname()
    if plan.get("hosts", {}).get(name) != hostname:
        raise Invalid(f"Worker {name} does not match planned hostname {hostname}")
    jobs = [j for j in plan["jobs"] if j["worker"] == name]
    holds = checked_holds(hold_records, jobs, expected_jobs)
    if not jobs:
        raise Invalid(f"No jobs assigned to {name}")
    adapters = {}
    for project in projects:
        cfg = read(project/"project.json")
        key = identifier(cfg["id"])
        if key in adapters:
            raise Invalid("Duplicate project adapter for this worker")
        adapters[key] = file_in(project, cfg["adapter"])
    if not {j["project_id"] for j in jobs}.issubset(adapters):
        raise Invalid("Missing project adapter for this worker")
    root = out.resolve()/identifier(plan["run_id"])
    root.parent.mkdir(parents=True,exist_ok=True)
    root.mkdir(mode=0o700)
    execute(root,plan,adapters,inputs,store,timeout,worker=name,
            worker_holds=holds, reviewed_jobs=jobs_digest(jobs))
    print(f"WORKER_DIR={root}")
    return 0


@contextmanager
def anchored_parent(root, name, create=False):
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open(root, flags)
    try:
        for part in Path(name).parts[:-1]:
            if create:
                try:
                    os.mkdir(part, mode=0o700, dir_fd=fd)
                except FileExistsError:
                    pass
            another = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = another
        yield fd, Path(name).name
    finally:
        os.close(fd)


def open_regular(fd, name):
    f = os.fdopen(os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd), "rb")
    if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
        f.close()
        raise Invalid("Collector expected a regular file")
    return f


def stream_digest(f):
    h = hashlib.sha256()
    for chunk in iter(lambda:f.read(1024*1024), b""):
        h.update(chunk)
    return h.hexdigest()


def deliver(root, source, relative, worker_id):
    with anchored_parent(source,relative) as (sfd,name), anchored_parent(root,relative,True) as (dfd,dest):
        tmp = ".receiving-"+uuid.uuid4().hex
        fd = os.open(tmp,os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW,0o600,dir_fd=dfd)
        try:
            digest = hashlib.sha256()
            with os.fdopen(fd,"wb") as output, open_regular(sfd,name) as inp:
                for block in iter(lambda:inp.read(1024*1024),b""):
                    output.write(block)
                    digest.update(block)
                output.flush()
                os.fsync(output.fileno())
            try:
                os.link(tmp,dest,src_dir_fd=dfd,dst_dir_fd=dfd,follow_symlinks=False)
            except FileExistsError:
                with open_regular(dfd,dest) as existing:
                    local_hash = stream_digest(existing)
                if local_hash != digest.hexdigest():
                    entry = {"worker":worker_id,"file":relative,"existing_sha256":local_hash,
                             "received_sha256":digest.hexdigest()}
                    conflict = "conflicts/"+uuid.uuid4().hex+".json"
                    with anchored_parent(root,conflict,True) as (journal,leaf):
                        handle = os.open(leaf,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600,dir_fd=journal)
                        with os.fdopen(handle,"w") as out:
                            json.dump(entry,out)
                            out.flush()
                            os.fsync(out.fileno())
                    raise Invalid(f"Conflicting receipt delivery at {relative}; retained in reconciliation journal")
        finally:
            os.unlink(tmp,dir_fd=dfd)


def collect(root, source, worker_id):
    """Copy exactly the planned children of a completed worker, comparing duplicate deliveries."""
    plan, base_digest = unseal(file_in(root,"plan.json"))
    incoming, worker_digest = unseal(file_in(source,"plan.json"))
    if base_digest != worker_digest:
        raise Invalid("Worker plan digest differs from coordinator plan")
    worker_id = identifier(worker_id)
    expected = {j["job_id"] for j in plan["jobs"] if j["worker"] == worker_id}
    if not expected or not plan.get("hosts", {}).get(worker_id):
        raise Invalid("Unknown or unbound worker")
    # Missing children from other workers are expected until final aggregation.
    verdict = evaluate(source)
    selected = [row for row in verdict["rows"] if row["job_id"] in expected]
    listed = {p.name for p in (source/"children").iterdir()}
    if listed != {jid+".json" for jid in expected} or any(row["issues"] for row in selected):
        raise Invalid("Missing, conflicting or unverified worker children")
    if any(x.startswith(("Unexpected or conflicting", "Unresolved conflict in worker receipt deliveries"))
           for x in verdict["issues"]):
        raise Invalid("Unexpected or unresolved receipt conflict on worker")
    paths = []
    for row in selected:
        for a in row["attempts"]:
            rid = a["receipt_id"]
            payload, _ = unseal(file_in(source,f"receipts/{rid}.json"))
            if payload.get("worker_hostname") != plan["hosts"][worker_id]:
                raise Invalid("Receipt hostname differs from assigned worker")
            paths.extend(f"evidence/{rid}/{f['path']}" for f in a["files"])
            paths.append(f"receipts/{rid}.json")
        paths.append(f"children/{row['job_id']}.json")
    for relative in paths:
        deliver(root,source,relative,worker_id)
    print(f"COLLECTED worker={worker_id} children={len(expected)} files={len(paths)}")
    return 0
