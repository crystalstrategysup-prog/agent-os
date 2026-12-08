"""Queue projection, bounded journal reads, and atomic next-item reservation."""

from pathlib import Path

from .validation import fields, require


def register(subparsers):
    for name in ('ctq', 'ctq-claim'):
        parser = subparsers.add_parser(name)
        parser.add_argument('--root', type=Path, required=True)
        parser.add_argument('--run', required=True)
        if name == 'ctq-claim':
            parser.add_argument('--input', type=Path, required=True)
        else:
            selector = parser.add_mutually_exclusive_group()
            selector.add_argument('--queue', help='Logical queue ID')
            selector.add_argument('--work-for-task', help='Read the frozen work method referenced by a compact assignment')
            parser.add_argument('--events', action='store_true', help='Read from the saved courier cursor')
            parser.add_argument('--after-revision', type=int)
            parser.add_argument('--after-event')
            parser.add_argument('--limit', type=int, default=20)


def handle(args, store):
    if args.action == 'ctq-claim':
        from .cli import read_command
        command = read_command(args.input)
        fields(command, ('event_id', 'expected_revision', 'data'), ('chief_id',))
        return store.apply({**command, 'kind': 'ctq_claim'})
    if args.events or args.after_revision is not None or args.after_event is not None:
        require(args.queue is None and args.work_for_task is None, 'ctq_event_filter_conflict')
        return store.ctq_events(args.after_revision, args.after_event, args.limit)
    if args.work_for_task is not None:
        return store.ctq_work(args.work_for_task)
    return store.ctq(args.queue)
