"""Typed coordinator commands for an operator using supported native controls."""

import argparse
import json
import os
import re
import stat
import sys
from pathlib import Path

from ..handoff_store import parse
from ..safeio import GateError
from . import courier_cli, ctq_cli, project_work, role_faq
from .store import MAX_COMMAND, RunStore
from .validation import fields, require

COMMANDS = ('init', 'plan', 'roadmap', 'apply', 'status', 'packet', 'poll', 'next', 'wait', 'inbox', 'submit-result', 'submit-feedback', 'reassign-chief', 'history', 'project-work', 'faq', 'resolve-surface', 'codex-start', 'codex-continue', 'codex-stop', 'owner-hosts-next', 'owner-hosts-bind', 'owner-hosts-return', 'archive')


def read_command(path):
    if str(path) == '-':
        stream = getattr(sys.stdin, 'buffer', sys.stdin)
        data = stream.read(MAX_COMMAND + 1)
        if isinstance(data, str):
            data = data.encode()
    else:
        require(not path.is_symlink() and path.is_file(), 'input_regular_file_required')
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as stream:
            require(stat.S_ISREG(os.fstat(stream.fileno()).st_mode), 'input_regular_file_required')
            data = stream.read(MAX_COMMAND + 1)
    require(len(data) <= MAX_COMMAND, 'command_bound')
    return parse(data)


def main(argv=None, *, home=None):
    parser = argparse.ArgumentParser(prog='agentos sessions', description='Coordinate browser Chat, explicitly selected browser Work, and terminal Codex workers. The bare CLI command lists local Codex history.')
    commands = parser.add_subparsers(dest='action', required=True)
    for cmd in COMMANDS[:-1]:
        p = commands.add_parser(cmd)
        if cmd == 'resolve-surface':
            p.add_argument('label', nargs='?', help='Owner session label (for example: две сессии кодекса)')
            continue
        if cmd == 'faq':
            p.add_argument('--role', required=True, choices=role_faq.HEADINGS)
            continue
        p.add_argument('--root', type=Path, required=True, help='Private coordinator directory (0700)')
        if cmd == 'project-work':
            p.add_argument('--project', required=True, help='Stable project ID')
            p.add_argument('--scope', help='Narrow the view to a goal or area')
            continue
        p.add_argument('--run', required=True, help='Exact run ID')
        if cmd in ('init', 'plan', 'roadmap', 'apply', 'submit-result', 'submit-feedback', 'reassign-chief', 'codex-start', 'codex-continue', 'codex-stop'):
            p.add_argument('--input', type=Path, required=True, help='Typed JSON file or - for stdin')
        if cmd in ('owner-hosts-bind', 'owner-hosts-return'):
            p.add_argument('--input', type=Path, required=True, help='Exact claimed ticket and client-approved arguments or actual connector result')
        if cmd == 'packet':
            target = p.add_mutually_exclusive_group()
            target.add_argument('--task')
            target.add_argument('--chief')
            p.add_argument('--kind', choices=('assignment', 'go', 'chief', 'chief-bootstrap'), default='assignment')
            p.add_argument('--generation', type=int)
        if cmd == 'wait':
            p.add_argument('--until', help='Absolute UTC deadline or retained next_check_at from the previous slice')
            p.add_argument('--ultrafast', action='store_true', help='Legacy service-tier metadata; quiet-mode cadence is independent of tier')
            p.add_argument('--interval-seconds', type=int,
                           help='Explicit fixed internal-check interval for this call (1..86400 seconds); not saved')
            p.add_argument('--after-revision', type=int, required=True, help='Already inspected journal revision')
            p.add_argument('--awaiting', action='append', default=[], metavar='ACTION:ID',
                           help='One specific ready step already awaiting an observed external input; repeatable')
        if cmd in ('next', 'wait'):
            p.add_argument('--parent', help='Filter action view for one exact parent; no automatic external send')
    from ..session_archive import register_archive_cli
    register_archive_cli(commands)
    courier_cli.register(commands)
    ctq_cli.register(commands)
    args = parser.parse_args(argv)
    try:
        if args.action == 'project-packet':
            result = courier_cli.project_packet(args)
        elif args.action == 'resolve-surface':
            from .surface_policy import resolve_surface
            result = {'mode': resolve_surface(args.label)}
        elif args.action == 'project-work':
            result = project_work.lookup(args.root, args.project, args.scope)
        elif args.action == 'faq':
            result = role_faq.read(args.role)
        elif args.action == 'archive':
            from ..session_archive import dispatch_archive
            result = dispatch_archive(args)
        else:
            store = RunStore(args.root, args.run)
            if args.action in courier_cli.ACTIONS:
                result = courier_cli.handle(args, store)
            elif args.action in ('ctq', 'ctq-claim'):
                result = ctq_cli.handle(args, store)
            elif args.action in ('owner-hosts-next', 'owner-hosts-bind', 'owner-hosts-return'):
                from .owner_hosts_bridge import bind_client_command, claim_next, deliver
                store._read()  # Verify the run and its private journal root.
                mailbox = store.root / (store.run_id + '.owner-hosts')
                if args.action == 'owner-hosts-next':
                    result = claim_next(mailbox)
                elif args.action == 'owner-hosts-bind':
                    proposal = read_command(args.input)
                    fields(proposal, ('ticket', 'arguments'))
                    result = bind_client_command(mailbox, proposal['ticket'], proposal['arguments'])
                else:
                    response = read_command(args.input)
                    fields(response, ('ticket', 'result'))
                    result = deliver(mailbox, response['ticket'], response['result'])
            elif args.action.startswith('codex-'):
                from .codex_team import submit
                result = submit(store, args.action, read_command(args.input), home=home)
            elif args.action == 'packet':
                require((args.kind == 'chief') == (args.chief is not None), 'packet_subject_mismatch')
                if args.kind == 'chief':
                    require(args.generation is None, 'packet_subject_mismatch')
                    result = store.chief_packet(args.chief)
                else:
                    result = store.packet(args.task, args.kind, args.generation)
            elif args.action == 'reassign-chief':
                result = store.reassign_chief(read_command(args.input))
            elif args.action == 'submit-feedback':
                result = store.submit_feedback(read_command(args.input))
            elif args.action == 'submit-result':
                result = store.submit_result(read_command(args.input))
            elif args.action == 'wait':
                result = store.wait(args.until, args.after_revision, args.parent, args.awaiting,
                                    ultrafast=args.ultrafast, interval_seconds=args.interval_seconds)
            elif args.action == 'next':
                result = store.next(args.parent)
            elif args.action in ('init', 'apply', 'plan', 'roadmap'):
                command = read_command(args.input)
                if args.action in ('plan', 'roadmap'):
                    fields(command, ('event_id', 'expected_revision', 'data'), ('chief_id',))
                    command = {**command, 'kind': args.action}
                result = store.create(command) if args.action == 'init' else store.apply(command)
            else:
                result = getattr(store, args.action)()
        print(result if isinstance(result, str) else json.dumps(result, ensure_ascii=False, indent=2))
        if args.action in ('codex-start', 'codex-continue') and result.get('status', 'completed') != 'completed':
            return 3
        return 0
    except (ValueError, OSError, RecursionError, OverflowError) as exc:
        # I/O failures can include the entire private path. Keep them out of CLI diagnostics.
        provider_code = getattr(exc, 'code', None)
        if isinstance(provider_code, str) and re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{0,95}', provider_code):
            code = provider_code
        elif isinstance(exc, GateError) and re.fullmatch(r'[A-Za-z0-9_– -]{1,160}', str(exc)):
            code = str(exc)
        else:
            code = type(exc).__name__
        print(json.dumps({'status': 'REFUSED', 'error': code}), file=sys.stderr)
        return 2
