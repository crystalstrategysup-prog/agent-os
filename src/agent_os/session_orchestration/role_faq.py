"""Read the shared guidance and the relevant section from the packaged method."""

from importlib.resources import files

HEADINGS = {'chief': 'Chief or hiring supervisor', 'helper': 'Direct Chief helper',
            'parent': 'Chat or Work manager', 'native': 'Native executor or reviewer'}


def read(role):
    resource = 'SESSION_ROLE_FAQ.md'
    path = files('agent_os').joinpath('resources', 'docs', resource)
    body = path.read_text(encoding='utf-8')
    common = body.split('\n## ' + HEADINGS['chief'] + '\n', 1)[0].strip()
    heading = '## ' + HEADINGS[role]
    section = body.split('\n' + heading + '\n', 1)[1].split('\n## ', 1)[0].strip()
    return {'role': role, 'source': 'docs/' + resource, 'common': common, 'guidance': heading + '\n\n' + section}
