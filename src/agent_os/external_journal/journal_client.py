"""Small HTTPS client matching Store's public operations; no remote admin API."""
import hashlib
import hmac
import ipaddress
import json
import os
from pathlib import Path
import re
import ssl
import urllib.error
import urllib.parse
import urllib.request

from .journal_core import JournalError, Limits, canonical, identifier, key_digest, no_symlink_path, private_file, write_private


SAFE_ERRORS = {
    "authentication_failed", "chief_required", "journal_expired", "idempotency_conflict",
    "revision_conflict", "journal_quota_exceeded", "aggregate_quota_exceeded",
    "journal_count_exceeded", "entry_too_large", "page_too_small", "cursor_ahead",
    "cursor_regression", "renewal_must_extend", "create_request_capacity",
    "tenant_create_request_capacity", "create_request_expired", "request_from_future",
    "invalid_create_request_id", "invalid_ttl_seconds", "invalid_expected_revision",
    "invalid_json", "invalid_request", "request_too_large", "busy", "storage_error",
    "distinct_keys_required", "state_must_be_object", "invalid_arguments",
    "rate_limited",
}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise JournalError("redirect_refused", 502)


def validate_endpoint(endpoint, allow_local_http=False):
    if not isinstance(endpoint, str) or len(endpoint) > 2048 or any(ord(c) < 33 for c in endpoint):
        raise JournalError("invalid_endpoint")
    try:
        u = urllib.parse.urlsplit(endpoint)
        u.port
    except ValueError:
        raise JournalError("invalid_endpoint") from None
    if not u.hostname or u.username or u.password or u.query or u.fragment:
        raise JournalError("invalid_endpoint")
    if u.scheme != "https":
        try:
            loopback = ipaddress.ip_address(u.hostname).is_loopback
        except ValueError:
            loopback = False
        if not (allow_local_http and u.scheme == "http" and loopback):
            raise JournalError("https_required")
    if "%" in u.path or "\\" in u.path or any(p in (".", "..") for p in u.path.split("/")):
        raise JournalError("invalid_endpoint")
    return endpoint.rstrip("/")


class RemoteStore:
    def __init__(self, endpoint, client_root, allow_local_http=False, timeout=15):
        self.endpoint = validate_endpoint(endpoint, allow_local_http)
        self.root = Path(os.path.abspath(os.path.expanduser(str(client_root))))
        no_symlink_path(self.root)
        self.root.mkdir(mode=0o700, exist_ok=True)
        st = self.root.stat()
        if not self.root.is_dir() or st.st_uid != os.geteuid() or st.st_mode & 0o077:
            raise JournalError("private_client_directory_required")
        self.limits, self.timeout = Limits(), timeout
        handlers = [NoRedirect(), urllib.request.HTTPSHandler(context=ssl.create_default_context())]
        if allow_local_http:
            handlers.append(urllib.request.ProxyHandler({}))
        self.opener = urllib.request.build_opener(*handlers)

    @staticmethod
    def _path(tenant_id, journal_id=None):
        tenant = urllib.parse.quote(identifier(tenant_id, "tenant_id"), safe="")
        path = "/tenants/" + tenant + "/journals"
        if journal_id is not None:
            if not isinstance(journal_id, str) or not re.fullmatch(r"[0-9a-f]{32}", journal_id):
                raise JournalError("invalid_journal_id")
            path += "/" + journal_id
        return path

    def _request(self, method, path, key, body=None, raw=False):
        key_digest(key)
        if not path.startswith("/tenants/") or path.startswith("//"):
            raise JournalError("invalid_endpoint_path")
        data = None if body is None else canonical(body)
        if data is not None and len(data) > 69632:
            raise JournalError("request_too_large", 413)
        req = urllib.request.Request(self.endpoint + path, data=data, method=method,
                                     headers={"Authorization": "Bearer " + key,
                                              "Accept": "application/json", "Content-Type": "application/json"})
        maximum = 16 * 1024 * 1024 if raw else self.limits.max_page_bytes
        try:
            with self.opener.open(req, timeout=self.timeout) as response:
                # Redirects are forbidden even to the same origin.
                if response.geturl() != req.full_url:
                    raise JournalError("redirect_refused", 502)
                payload = response.read(maximum + 1)
                headers = response.headers
            if len(payload) > maximum:
                raise JournalError("response_too_large", 502)
            if raw:
                digest = headers.get("X-Content-SHA256", "")
                if not re.fullmatch(r"[0-9a-f]{64}", digest) or not hmac.compare_digest(hashlib.sha256(payload).hexdigest(), digest):
                    raise JournalError("export_digest_mismatch", 502)
                document = json.loads(payload)
                if str(document.get("revision")) != headers.get("X-Journal-Revision"):
                    raise JournalError("export_revision_mismatch", 502)
                return {"data": payload, "bytes": len(payload), "sha256": digest,
                        "revision": document["revision"]}
            value = json.loads(payload)
            if not isinstance(value, dict):
                raise ValueError("response_object_required")
            return value
        except urllib.error.HTTPError as e:
            payload = e.read(4097)
            if method != "GET" and e.code >= 500:
                raise JournalError("transport_outcome_unknown", e.code) from None
            code = "remote_http_error"
            if len(payload) <= 4096:
                try:
                    value = json.loads(payload).get("error")
                    if isinstance(value, str) and value in SAFE_ERRORS:
                        code = value
                except (ValueError, AttributeError):
                    pass
            raise JournalError(code, e.code) from None
        except JournalError as e:
            if method != "GET" and e.code in {"response_too_large", "invalid_remote_response"}:
                raise JournalError("transport_outcome_unknown", 502) from None
            raise
        except (urllib.error.URLError, OSError, TimeoutError):
            code = "transport_unavailable" if method == "GET" else "transport_outcome_unknown"
            raise JournalError(code, 503) from None
        except (ValueError, TypeError, AttributeError):
            code = "invalid_remote_response" if method == "GET" else "transport_outcome_unknown"
            raise JournalError(code, 502) from None

    def create(self, tenant_id, creator_key, request_id, worker_key, chief_key, initial_state=None, ttl_seconds=None):
        body = {"request_id": request_id, "worker_key": worker_key, "chief_key": chief_key,
                "initial_state": {} if initial_state is None else initial_state}
        if ttl_seconds is not None:
            body["ttl_seconds"] = ttl_seconds
        return self._request("POST", self._path(tenant_id), creator_key, body)

    def append(self, tenant_id, journal_id, key, request_id, body, expected_revision=None):
        payload = {"request_id": request_id, "body": body}
        if expected_revision is not None:
            payload["expected_revision"] = expected_revision
        return self._request("POST", self._path(tenant_id, journal_id) + "/events", key, payload)

    def read(self, tenant_id, journal_id, key, consumer_id, after=None, limit=100, page_bytes=None):
        query = {"consumer_id": consumer_id, "limit": limit}
        if after is not None:
            query["after"] = after
        if page_bytes is not None:
            query["page_bytes"] = page_bytes
        return self._request("GET", self._path(tenant_id, journal_id) + "?" + urllib.parse.urlencode(query), key)

    def ack(self, tenant_id, journal_id, key, consumer_id, seq):
        return self._request("POST", self._path(tenant_id, journal_id) + "/cursors/" + urllib.parse.quote(identifier(consumer_id, "consumer_id"), safe=""), key, {"seq": seq})

    def update_state(self, tenant_id, journal_id, chief_key, state, expected_revision):
        return self._request("PUT", self._path(tenant_id, journal_id) + "/state", chief_key,
                             {"state": state, "expected_revision": expected_revision})

    def renew(self, tenant_id, journal_id, chief_key, ttl_seconds):
        return self._request("POST", self._path(tenant_id, journal_id) + "/renew", chief_key, {"ttl_seconds": ttl_seconds})

    def export(self, tenant_id, journal_id, chief_key):
        return self._request("GET", self._path(tenant_id, journal_id) + "/export", chief_key, raw=True)

    def delete(self, tenant_id, journal_id, chief_key):
        result = self._request("DELETE", self._path(tenant_id, journal_id), chief_key)
        result["client_credential_cleanup"] = self._cleanup(journal_id)
        return result

    def register_credential_file(self, journal_id, filename):
        if not re.fullmatch(r"[A-Za-z0-9_.-]{1,200}\.json", filename):
            raise JournalError("invalid_credential_filename")
        self._path("owner", journal_id)  # validate the opaque ID, no request
        folder = self.root / "credentials"
        data = private_file(folder / filename)
        manifest = folder / (journal_id + ".client-files.json")
        if manifest.exists():
            previous = private_file(manifest)
            refs = json.loads(previous)
            expected = hashlib.sha256(previous).hexdigest()
        else:
            refs, expected = {}, None
        refs[filename] = hashlib.sha256(data).hexdigest()
        write_private(manifest, canonical(refs) + b"\n", expected)

    def _cleanup(self, journal_id):
        folder = self.root / "credentials"
        manifest = folder / (journal_id + ".client-files.json")
        if not manifest.exists():
            return {"removed_files": 0, "pending_files": 0}
        refs = json.loads(private_file(manifest))
        removed, pending = 0, 0
        for name, digest in refs.items():
            if not re.fullmatch(r"[A-Za-z0-9_.-]{1,200}\.json", name):
                pending += 1
                continue
            p = folder / name
            try:
                data = private_file(p)
                if not hmac.compare_digest(hashlib.sha256(data).hexdigest(), digest):
                    pending += 1
                    continue
                p.unlink()
                removed += 1
            except FileNotFoundError:
                pass
            except (OSError, JournalError):
                pending += 1
        if not pending:
            manifest.unlink()
        return {"removed_files": removed, "pending_files": pending}
