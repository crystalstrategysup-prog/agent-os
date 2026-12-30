"""Bounded engineering evidence and repeat decisions; never a side-effect cache."""
from __future__ import annotations
import platform
import re
import sys
import time
from contextlib import contextmanager
from .safeio import GateError, digest, nonempty, now

CLASSES = {'CURRENT_PROVEN', 'HISTORICAL_SUPPORTED', 'HYPOTHESIS', 'CONTRADICTED', 'UNKNOWN'}
OUTCOMES = {'PASS', 'FAIL', 'UNKNOWN', 'BLOCKED'}
IMPROVEMENTS = {'GENERAL', 'DOMAIN_SPECIFIC', 'CASE_ONLY'}
BOTTLENECKS = {'NECESSARY_DURATION', 'EXECUTOR_ERROR', 'CONTRACT_ERROR', 'DOCUMENTATION_GAP', 'ENVIRONMENT_LIMIT', 'PROGRAM_DEFECT', 'EXTERNAL_DEPENDENCY'}


def input_key(*, artifacts: dict, environment: dict, contract_sha: str, fixture_sha: str, hypothesis: str, tool: str):
    if not artifacts or not environment or not hypothesis or not tool:
        raise GateError('exact_inputs_required')
    for sha in [*artifacts.values(), contract_sha, fixture_sha]:
        if not isinstance(sha, str) or re.fullmatch('[a-f0-9]{64}', sha) is None:
            raise GateError('exact_sha256_required')
    return digest({'artifacts': artifacts, 'environment': environment, 'contract_sha': contract_sha, 'fixture_sha': fixture_sha, 'hypothesis': hypothesis, 'tool': tool})


def repeat_decision(history, key, *, reason=None, repeat_plan=None):
    same = [x for x in history if x['input_key'] == key]
    if not same:
        return {'status': 'RUN', 'reason': 'new_exact_inputs'}
    # Two identical failures with no new evidence require a new method/hypothesis.
    tail = same[-2:]
    if len(tail) == 2 and all(x['outcome'] == 'FAIL' and not x['new_evidence'] for x in tail):
        return {'status': 'REVISE_METHOD', 'reason': 'two_identical_failures_without_new_evidence'}
    if repeat_plan is not None:
        if not isinstance(repeat_plan, dict) or repeat_plan.get('purpose') not in {'flakiness', 'race', 'timing', 'reproducibility'} or type(repeat_plan.get('max_runs')) is not int or not 2 <= repeat_plan['max_runs'] <= 100:
            raise GateError('bounded_repeat_plan_required')
        nonempty(repeat_plan.get('declared_before_first_run'), 'repeat_plan_provenance')
        # Caller supplies a plan recorded before the first run; this function
        # does not authenticate that external provenance.
        if len(same) < repeat_plan['max_runs']:
            return {'status': 'RUN', 'reason': repeat_plan['purpose']}
        return {'status': 'REUSE', 'reason': 'declared_repetition_complete'}
    if reason:
        nonempty(reason, 'repeat_reason')
        return {'status': 'RUN', 'reason': reason}
    return {'status': 'REUSE', 'reason': 'unchanged_inputs_need_separate_justification'}


def cache_eligible(*, check_kind, immutable, key, saved_key, outcome):
    return (check_kind in {'static', 'artifact-validation'} and immutable is True
            and isinstance(key, str) and re.fullmatch('[a-f0-9]{64}', key) is not None
            and key == saved_key and outcome == 'PASS')


def _approach_fields(row, fields, optional=()):
    if (not isinstance(row, dict) or not set(fields) <= row.keys()
            or row.keys() - set(fields) - set(optional)):
        raise GateError('invalid_approach_fields')
    for value in row.values():
        if (not isinstance(value, str) or not value or len(value) > 4000
                or value != value.strip() or '\x00' in value):
            raise GateError('invalid_approach_text')


def approach_scope_overlaps(left, right):
    """Scope identifiers are slash-separated effect domains, not filesystem paths."""
    return (left == '*' or right == '*' or left == right
            or left.startswith(right + '/') or right.startswith(left + '/'))


def approach_decision(record, *, bound_scopes=()):
    """Review one criterion in one scenario/environment, from oldest to newest.

    The caller supplies stable mechanism/criterion identities across builds, actual
    evidence references and active constraints from their owning source. A frontier
    names a meaningful reached boundary. A new_finding is an independently meaningful
    change in knowledge; a new receipt or build number alone is not one. A probe
    name on an observation identifies the particular alternative already tried.
    This planner never looks up references, executes proposals or authorizes effects.
    """
    base = {'goal', 'criterion', 'current'}
    collections = {'observations': 256, 'alternatives': 32, 'boundaries': 128}
    if (not isinstance(record, dict) or not base <= record.keys()
            or record.keys() - base - collections.keys()):
        raise GateError('invalid_approach_record')
    _approach_fields({k: record[k] for k in ('goal', 'criterion')}, ('goal', 'criterion'))
    current = record['current']
    _approach_fields(current, ('mechanism', 'scope'))
    for name, limit in collections.items():
        rows = record.get(name, [])
        if not isinstance(rows, list) or len(rows) > limit:
            raise GateError('invalid_approach_' + name)

    history = {}
    seen = {}
    for row in record.get('observations', []):
        _approach_fields(row, ('criterion', 'mechanism', 'outcome', 'frontier', 'evidence'),
                         ('new_finding', 'probe'))
        if row['outcome'] not in OUTCOMES | {'CONTRADICTED'}:
            raise GateError('invalid_approach_outcome')
        key = (row['criterion'], row['mechanism'], row['evidence'])
        if key in seen:
            if seen[key] != row:
                raise GateError('conflicting_approach_observation')
            continue
        seen[key] = row
        if row['criterion'] == record['criterion']:
            history.setdefault(row['mechanism'], []).append(row)

    boundaries = record.get('boundaries', [])
    for row in boundaries:
        _approach_fields(row, ('kind', 'scope', 'reference'))
        if row['kind'] not in {'protected', 'unknown_authority', 'unknown_effect', 'implementation'}:
            raise GateError('invalid_approach_boundary')
    held = [row for row in boundaries if row['kind'] != 'implementation']

    candidates = record.get('alternatives', [])
    names = {current['mechanism'].casefold()}
    for row in candidates:
        _approach_fields(row, ('mechanism', 'scope', 'probe', 'prediction', 'exit_when'))
        key = row['mechanism'].casefold()
        if key in names:
            raise GateError('distinct_approach_mechanisms_required')
        names.add(key)
    if not isinstance(bound_scopes, tuple) or len(bound_scopes) > 128:
        raise GateError('invalid_approach_scope')
    for row in [current, *candidates, *boundaries, *({'scope': label} for label in bound_scopes)]:
        scope = row['scope']
        if scope == '*' and 'kind' in row:
            continue
        if (not isinstance(scope, str) or len(scope) > 1024
                or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,119}(/[A-Za-z0-9][A-Za-z0-9_.-]{0,119})*', scope)):
            raise GateError('invalid_approach_scope')

    trail = history.get(current['mechanism'], [])
    basis = [row['evidence'] for row in trail[-2:]]
    # Additional identities come from a verified primary plan/resource or hold receipt.
    labels = (current['scope'], *bound_scopes)
    current_limits = [row for row in boundaries if any(approach_scope_overlaps(s, row['scope']) for s in labels)]
    current_holds = [row for row in current_limits if row['kind'] != 'implementation']
    held_kinds = {row['kind'] for row in current_holds}

    def result(decision, reason, probe=None):
        return {
            'schema': 'agentos.approach-decision/v1', 'decision': decision, 'reason': reason,
            'goal': record['goal'], 'criterion': record['criterion'], 'current': dict(current),
            'basis': basis, 'next_probe': dict(probe) if probe else None,
            'held_boundaries': [dict(row) for row in held],
            'execution_authorized': False, 'user_acceptance_proven': False,
        }

    latest = trail[-1] if trail else {}
    decisive = next((row for row in reversed(trail) if row['outcome'] in {'PASS', 'CONTRADICTED'}), {})
    if current_limits:
        reason = 'current_route_held' if current_holds else 'revisit_implementation_constraint'
    elif latest.get('outcome') == 'PASS':
        return result('CRITERION_OBSERVED', 'latest_scoped_pass')
    elif decisive.get('outcome') == 'CONTRADICTED':
        reason = 'current_prediction_contradicted'
        if decisive['evidence'] not in basis:
            basis.insert(0, decisive['evidence'])
    elif (len(trail) >= 2 and trail[-2]['outcome'] == latest['outcome']
          and trail[-2]['frontier'] == latest['frontier']
          and (not latest.get('new_finding')
               or any(row.get('new_finding') == latest['new_finding'] for row in trail[:-1]))):
        reason = 'unchanged_criterion_frontier'
    elif latest.get('outcome') == 'BLOCKED':
        reason = 'identify_source_and_scope_of_blocker'
    else:
        return result('CONTINUE', 'no_material_reason_to_replace_current_route')

    for candidate in candidates:
        if any(approach_scope_overlaps(candidate['scope'], boundary['scope']) for boundary in held):
            continue
        # An unclassified STOP is insufficient evidence to suggest another
        # route through the same affected effect. Independent scopes stay visible.
        if (latest.get('outcome') == 'BLOCKED' and not current_limits
                and any(approach_scope_overlaps(label, candidate['scope']) for label in labels)):
            continue
        prior = history.get(candidate['mechanism'], [])
        if any(row.get('probe') == candidate['probe'] for row in prior):
            continue
        return result('COMPARE', reason, candidate)
    if 'protected' in held_kinds:
        return result('HOLD', 'protected_scope_remains_held')
    if 'unknown_effect' in held_kinds:
        return result('RECONCILE', 'read_original_operation_reference')
    if 'unknown_authority' in held_kinds:
        return result('HOLD', 'resolve_authority_at_owning_source')
    return result('REFRAME', reason)


_FRESH_UPDATE_CHECKS = {'artifact-integrity', 'compatibility', 'post-install-smoke'}
_OFFLINE_UPDATE_CHECKS = {'regression', 'installer-rehearsal'}


def verification_plan(value):
    """Plan bounded update checks, never execute them or authorize a switch.

    Caller verifies receipt bytes and the COMPLETE transitive dependency scope.
    These declarations and hashes are not authenticated provenance. Evidence is
    ordered oldest first; the latest record for a check supersedes an old PASS.
    Reuse covers an isolated offline check, never current target or side effects.
    """
    def require(condition):
        if not condition:
            raise GateError('invalid_update_verification_plan')

    def text(value, maximum=256):
        return type(value) is str and 0 < len(value) <= maximum and '\x00' not in value

    def sha(value):
        return type(value) is str and re.fullmatch('[a-f0-9]{64}', value) is not None

    def pins(value):
        return (type(value) is dict and len(value) <= 128
                and all(text(k) and sha(v) for k, v in value.items()))

    require(type(value) is dict and set(value) == {'checks', 'evidence'})
    checks, evidence = value['checks'], value['evidence']
    require(type(checks) is list and 1 <= len(checks) <= 64)
    require(type(evidence) is list and len(evidence) <= 256)
    latest = {}
    for row in evidence:
        require(type(row) is dict and set(row) == {
            'check_id', 'input_key', 'outcome', 'receipt_ref', 'receipt_sha256'})
        require(text(row['check_id'], 80) and sha(row['input_key'])
                and text(row['outcome']) and row['outcome'] in OUTCOMES
                and text(row['receipt_ref'], 512) and sha(row['receipt_sha256']))
        latest[row['check_id']] = row
    result, ids, kinds = [], set(), set()
    for check in checks:
        require(type(check) is dict and set(check) == {
            'id', 'kind', 'dependency_pins', 'environment_pins', 'coverage'})
        require(text(check['id'], 80) and check['id'] not in ids)
        require(text(check['kind']) and check['kind'] in _FRESH_UPDATE_CHECKS | _OFFLINE_UPDATE_CHECKS)
        require(pins(check['dependency_pins']) and pins(check['environment_pins']))
        require(text(check['coverage']) and check['coverage'] in {'COMPLETE', 'PARTIAL', 'UNKNOWN'})
        ids.add(check['id'])
        kinds.add(check['kind'])
        key = digest(check)
        prior = latest.get(check['id'])
        action, reason = 'RUN', 'no_matching_pass'
        if check['kind'] in _FRESH_UPDATE_CHECKS:
            reason = 'current_target_requires_fresh_check'
        elif (check['coverage'] != 'COMPLETE' or not check['dependency_pins']
              or not check['environment_pins']):
            reason = 'dependency_scope_unproven'
        elif prior and prior['outcome'] == 'PASS' and prior['input_key'] == key:
            action, reason = 'REUSE', 'verified_offline_scope_unchanged'
        row = {'id': check['id'], 'action': action, 'reason': reason, 'input_key': key}
        if action == 'REUSE':
            row.update(receipt_ref=prior['receipt_ref'], receipt_sha256=prior['receipt_sha256'])
        result.append(row)
    require(_FRESH_UPDATE_CHECKS <= kinds)
    return {'schema': 'agentos.update-verification-plan/v1', 'checks': result,
            'execution_authorized': False}


@contextmanager
def stage(*, tool, input_key, versions, repeat_reason=None, emit):
    """Emit once on exit, including exceptions; caller durably persists the event."""
    nonempty(tool, 'tool'); nonempty(input_key, 'input_key')
    if not isinstance(versions, dict) or not versions:
        raise GateError('versions_required')
    start_utc, start_ns = now(), time.monotonic_ns()
    row = {'schema': 'agentos.investigation-stage/v1', 'tool': tool, 'input_key': input_key,
           'versions': versions, 'repeat_reason': repeat_reason, 'new_evidence': [],
           'start_utc': start_utc, 'start_monotonic_ns': start_ns, 'outcome': 'UNKNOWN'}
    try:
        yield row
    except BaseException:
        row['outcome'] = 'FAIL'
        raise
    finally:
        row['end_monotonic_ns'] = time.monotonic_ns()
        row['end_utc'] = now()
        row['duration_ns'] = row['end_monotonic_ns'] - start_ns
        if row['outcome'] not in OUTCOMES:
            row['outcome'] = 'UNKNOWN'
        emit(row)


def criterion_plan(request):
    """Plan checks for a supplied, complete criterion set. No execution or acceptance."""
    if (type(request) is not dict or set(request) != {"schema", "criteria"}
            or request["schema"] != "agentos.verification/v1"
            or type(request["criteria"]) is not list or not 1 <= len(request["criteria"]) <= 256):
        raise GateError("invalid_verification_plan")

    def valid_key(value):
        return type(value) is str and re.fullmatch("[a-f0-9]{64}", value)

    seen = set()
    rows = []
    for item in request["criteria"]:
        if type(item) is not dict or set(item) != {
            "id", "input_key", "last_key", "outcome", "fresh", "failed_repairs"
        }:
            raise GateError("invalid_criterion")
        name, current, last = item["id"], item["input_key"], item["last_key"]
        state, fresh, failures = item["outcome"], item["fresh"], item["failed_repairs"]
        if (type(name) is not str or not re.fullmatch("[a-zA-Z0-9_.-]{1,80}", name)
                or name in seen or not valid_key(current)
                or type(fresh) is not bool or type(failures) is not int or failures < 0
                or type(state) is not str or state not in OUTCOMES | {"NEW"}
                or (last is not None and not valid_key(last))
                or (state == "NEW") != (last is None)
                or (state == "NEW" and failures)):
            raise GateError("invalid_criterion")
        seen.add(name)

        # Never let a changed dependency or clock erase an uncertain effect.
        if state == "UNKNOWN":
            action = "RECONCILE"
        elif state == "BLOCKED":
            action = "HOLD"
        elif state == "NEW" or current != last:
            action = "CHECK"
        elif state == "FAIL":
            action = "REVIEW" if failures else "REPAIR"
        elif not fresh:
            action = "CHECK"
        else:
            action = "SATISFIED"
        rows.append({"id": name, "action": action,
                     "microscope_depth": 5 if action in {"REPAIR", "REVIEW"} else None})

    return {"schema": "agentos.verification-plan/v1",
            "status": "STOP" if all(r["action"] == "SATISFIED" for r in rows) else "OPEN",
            "criteria": rows, "execution_authorized": False}


def current_environment():
    return {'python': sys.version, 'platform': platform.platform(), 'executable': sys.executable}


def main(argv=None):
    """Explicit JSON planning entry; no private profiles, discovery or writes."""
    import argparse
    import json
    from pathlib import Path
    from .safeio import read_json_input

    parser = argparse.ArgumentParser(description='Plan an investigation from supplied JSON without executing a probe.')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--update-plan', type=Path)
    mode.add_argument('--approach-plan', type=Path)
    mode.add_argument('--verification-plan', type=Path)
    mode.add_argument('--delivery-plan', type=Path)
    mode.add_argument('--succession-plan', type=Path)
    args = parser.parse_args(argv)
    try:
        if args.succession_plan is not None:
            from .goal_succession import succession_plan
            result = succession_plan(read_json_input(args.succession_plan))
        elif args.delivery_plan is not None:
            from .delivery_review import delivery_plan
            result = delivery_plan(read_json_input(args.delivery_plan))
        elif args.verification_plan is not None:
            result = criterion_plan(read_json_input(args.verification_plan))
        elif args.approach_plan is not None:
            result = approach_decision(read_json_input(args.approach_plan))
        else:
            result = verification_plan(read_json_input(args.update_plan))
    except (GateError, ValueError, OSError):
        error = 'invalid_approach_plan' if args.approach_plan is not None else 'invalid_update_verification_plan'
        if args.verification_plan is not None:
            error = 'invalid_verification_plan'
        if args.delivery_plan is not None:
            error = 'invalid_delivery_plan'
        if args.succession_plan is not None:
            error = 'invalid_succession_plan'
        print(json.dumps({'status': 'BLOCKED', 'error': error}))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
