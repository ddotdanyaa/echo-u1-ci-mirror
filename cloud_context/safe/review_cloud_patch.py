"""w9-safe, N179: a check of a cloud branch (or a .patch file) before it is merged on the laptop. Read-only: it runs ``git diff`` and nothing else.

What it looks at, in the ADDED lines only (a removed secret is the history's problem, see the report):
  secret      block  a private key, a GitHub/OpenAI/Slack/AWS/Google token, a JWT, ``Bearer <long>``, ``password|token|secret|api_key = '<long>'``
                     (the obvious fakes of the tests - not-a-real, SECRET, dummy, example, fake, xxx - pass). The value is NEVER printed: file, line, rule.
  call_trace  block  a call trace or a phone transcript added as data, not code (an ``ev`` of user_final and its kin, a file named like logs/echo_calls/<time>-<id>.jsonl)
  network     warn   echo_sync/: a new import or call that talks to a network or starts a program (socket, urllib, http.client, requests, httpx,
                     aiohttp, websockets, subprocess, os.system, Popen, urlopen, create_connection)
  log_text    warn   echo_sync/: a log line that formats a text-like value (text, question, transcript, query, answer, heard, said, words, prompt)
                     other than its length, an f-string log line, ``exc_info=True``
  weak_test   warn   tests/: a new skip, an xfail that is not strict, a removed ``assert`` line not put back elsewhere in the same file
  owner       info   the files with owners (CLAUDE.md): controlled_media.py (the coordinator), fast_text.py (A2), cloud_context/scripts/ (A4)
Exit code 1 if any ``block``. Usage:
  python cloud_context/safe/review_cloud_patch.py <base> <ref> [<ref> ...]      # each ref: git diff <base>...<ref>
  python cloud_context/safe/review_cloud_patch.py --patch <file.patch> [...]
"""
import re
import subprocess
import sys

OWNERS = {'echo_sync/controlled_media.py': 'coordinator', 'echo_sync/fast_text.py': 'A2', 'cloud_context/scripts/': 'A4'}
LEVEL = {'secret': 'block', 'call_trace': 'block', 'network': 'warn', 'log_text': 'warn', 'weak_test': 'warn', 'owner': 'info'}

_SECRETS = [
    ('private_key', re.compile(r'-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY')),
    ('github_token', re.compile(r'\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})')),
    ('openai_key', re.compile(r'\bsk-(?:proj-|svcacct-|admin-)?[A-Za-z0-9_-]{32,}')),
    ('slack_token', re.compile(r'\bxox[abposr]-[A-Za-z0-9-]{10,}')),
    ('aws_key', re.compile(r'\b(?:AKIA|ASIA)[0-9A-Z]{16}\b')),
    ('google_key', re.compile(r'\bAIza[0-9A-Za-z_-]{35}\b')),
    ('jwt', re.compile(r'\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}')),
    ('bearer', re.compile(r'\bBearer\s+[A-Za-z0-9._~+/=-]{24,}')),
    ('assigned', re.compile(r'''(?i)\b(?:password|passwd|pwd|secret|token|api_?key|access_?key|refresh_?token|cookie)\b['"]?\s*[:=]\s*['"]([^'"\s]{12,})['"]''')),
]
_FAKE = re.compile(r'(?i)not-a-real|secret|dummy|example|fake|placeholder|xxxx|test|redacted|<[^>]*>|\.\.\.|header\.payload|do-not-copy|changeme')
_TRACE_DATA = re.compile(r'''["']ev["']\s*:\s*["'](?:user_final|assistant_final|cue|fast_partial|fast_refused)["']''')
_TRACE_FILE = re.compile(r'(?:^|/)logs/echo_calls/|(?:^|/)\d{8}-\d{6}-[0-9A-Za-z]{1,32}\.jsonl$')
_NETWORK = re.compile(r'^\s*(?:import|from)\s+(?:socket|urllib|http\.client|requests|httpx|aiohttp|websockets?|subprocess|ftplib|smtplib)\b'
                      r'|\b(?:urlopen|create_connection|Popen|os\.system|check_output|getaddrinfo)\s*\(')
_LOG = re.compile(r'\b(?:logger|logging|log)\.(?:debug|info|warning|warn|error|exception|critical)\s*\(')
_TEXTISH = re.compile(r'\b(?:text|question|transcript|query|answer|heard|said|words|prompt|utterance|message)\b')
_LENGTH = re.compile(r'\blen\s*\(\s*[^()]*\b(?:text|question|transcript|query|answer|heard|said|words|prompt|utterance|message)\b')


def _secret(line):
    for name, rule in _SECRETS:
        for match in rule.finditer(line):
            value = match.group(match.lastindex or 0)
            if not _FAKE.search(value) and not _FAKE.search(line[max(0, match.start() - 40):match.end() + 40]):
                return name
    return None


def _log_text(line):
    if not _LOG.search(line):
        return False
    if 'exc_info=True' in line or re.search(r'''\(\s*f['"]''', line[_LOG.search(line).end() - 1:]):
        return True
    args = line[_LOG.search(line).end():]
    head = re.match(r'''\s*(['"]).*?(?<!\\)\1''', args)
    rest = args[head.end():] if head else args
    return bool(_TEXTISH.search(_LENGTH.sub('', rest)))


def files_of(diff):
    """``{path: {'added': [(line number, text)], 'removed': [text], 'binary': bool}}`` of a unified diff (git diff / git format-patch)."""
    files, current, number = {}, None, 0
    for raw in diff.splitlines():
        if raw.startswith('diff --git '):
            path = raw.split(' b/', 1)[-1]
            current = files.setdefault(path, {'added': [], 'removed': [], 'binary': False})
        elif current is None:
            continue
        elif raw.startswith('+++ '):
            path = raw[4:].strip()
            if path != '/dev/null':
                path = path[2:] if path.startswith('b/') else path
        elif raw.startswith('Binary files'):
            current['binary'] = True
        elif raw.startswith('@@'):
            hunk = re.search(r'\+(\d+)', raw)
            number = int(hunk.group(1)) if hunk else 0
        elif raw.startswith('+'):
            current['added'].append((number, raw[1:])); number += 1
        elif raw.startswith('-') and not raw.startswith('---'):
            current['removed'].append(raw[1:])
        elif raw.startswith(' '):
            number += 1
    return files


def review(diff):
    """The findings of ``diff``: ``[{'level', 'rule', 'file', 'line', 'note'}]``. A finding never carries the matched value."""
    out = []
    def add(rule, path, line, note):
        out.append({'level': LEVEL[rule], 'rule': rule, 'file': path, 'line': line, 'note': note})
    for path, body in files_of(diff).items():
        for prefix, owner in OWNERS.items():
            if path == prefix or (prefix.endswith('/') and path.startswith(prefix)):
                add('owner', path, None, owner)
        if _TRACE_FILE.search(path):
            add('call_trace', path, None, 'a call trace file')
        engine, test = path.startswith('echo_sync/') and path.endswith('.py'), path.startswith('tests/') and path.endswith('.py')
        added_asserts = 0
        for number, line in body['added']:
            name = _secret(line)
            if name:
                add('secret', path, number, name)
            if _TRACE_DATA.search(line) and not path.endswith('.py'):
                add('call_trace', path, number, 'a record of a call trace as data')
            if engine and _NETWORK.search(line):
                add('network', path, number, 'network or process')
            if engine and _log_text(line):
                add('log_text', path, number, 'a log line formats a text')
            if test:
                added_asserts += line.lstrip().startswith('assert')
                if re.search(r'pytest\.mark\.skip\b|pytest\.skip\(|unittest\.skip', line):
                    add('weak_test', path, number, 'a new skip')
                if re.search(r'mark\.xfail\(', line) and 'strict=True' not in line:
                    add('weak_test', path, number, 'an xfail that is not strict')
        if test:
            removed = sum(line.lstrip().startswith('assert') for line in body['removed'])
            if removed > added_asserts:
                add('weak_test', path, None, f'{removed - added_asserts} assert lines fewer')
    return out


def table(name, findings):
    """A markdown block of ``findings`` of ``name`` (the branch or the patch)."""
    head = f'### {name}: ' + ', '.join(f'{level} {sum(f["level"] == level for f in findings)}' for level in ('block', 'warn', 'info'))
    rows = [f'| {f["level"]} | {f["rule"]} | `{f["file"]}` | {f["line"] or ""} | {f["note"]} |' for f in findings]
    return '\n'.join([head] + (['', '| уровень | правило | файл | строка | что |', '|---|---|---|---|---|'] + rows if rows else []))


def main(argv):
    if len(argv) < 2:
        print(__doc__); return 2
    if argv[0] == '--patch':
        sources = [(path, open(path, encoding='utf-8', errors='replace').read()) for path in argv[1:]]
    else:
        base = argv[0]
        sources = [(ref, subprocess.run(['git', 'diff', '--no-color', '--no-ext-diff', f'{base}...{ref}'], capture_output=True, text=True,
                                        encoding='utf-8', errors='replace', check=True).stdout) for ref in argv[1:]]
    blocked = False
    for name, diff in sources:
        findings = review(diff)
        blocked |= any(f['level'] == 'block' for f in findings)
        print(table(name, findings)); print()
    return 1 if blocked else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
