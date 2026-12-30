#!/usr/bin/env python3
"""store: a durable keyed store on this harness's `state` branch, reachable from every machine and cloud session.

    store.py get <ns> <key> [--at N|commit]     print a value (N=0 current, 1 the version before, ...)
    store.py put <ns> <key> [--file F] [-m MSG] write a value from F or stdin (one commit)
    store.py rm <ns> <key> [-m MSG]             delete a key
    store.py ls <ns> [prefix]                   list keys
    store.py history <ns> <key> [-n 20]         versions of a key, newest first
    store.py diff <ns> <key> [--from 1] [--to 0]   compare two versions (JSON is normalized first)
    store.py pull <ns> <dir>                    mirror a namespace into a local folder
    store.py push <ns> <dir> [-m MSG] [--release] [--require-lock]   mirror a pulled folder back, in one commit
    store.py lock <ns> [--hours 3] [--steal]    take or renew a namespace's lock (exit 75 while another session holds it)
    store.py unlock <ns>                        release it
    store.py status [<ns>]                      branch tip, namespaces, locks

A namespace is a folder on the branch owned by one skill or workflow (`handoff`, `perf`, ...). A key is a
path inside it (`runs/2026-11-26.json`); a key ending in `.json` must hold valid JSON. Values are text up to
STORE_MAX_BYTES (1 MB). Every write is a commit, so history and diffs come from git. Writers win per key: a
rejected push re-reads the tip and replays only this write's keys, so writers of different keys never
conflict. A namespace that needs one writer at a time takes the lock; writes to a namespace locked by another
session are refused. A lock belongs to its session (the cloud session id or CLAUDE_CODE_SESSION_ID), so a cloud
session whose container was replaced still holds it; without a session id, to the machine that has its token.
`lock` by the holder renews it. `--steal` takes a live lock from another session: only when the user says so.

The harness's name is read from harness/plugin.json, so a renamed harness needs no change here.

Environment: STORE_REPO (default: the git repository holding this script), STORE_STATE_DIR (the branch's
worktree, default <data>/store/state), STORE_TOKEN_DIR (default <data>/store/tokens), where <data> is
PLUGIN_DATA, which `harnesspm run` sets, or the same folder when run directly: ~/.harnesspm/data/<name>.
Exit codes: 0 done, 1 no such key or version, 75 locked by another session, 2 refused or failed.
"""
import argparse
import datetime as dt
import difflib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import subprocess
import sys
import time

BRANCH = 'state'
LOCK = '.lock.json'
MARKER = '.store'
MAX_BYTES = int(os.environ.get('STORE_MAX_BYTES', str(1024 * 1024)))
HISTORY_DEPTH = int(os.environ.get('STORE_HISTORY_DEPTH', '500'))
NS_RE = re.compile(r'^[a-z0-9][a-z0-9._-]*$')
SEGMENT_RE = re.compile(r'^[A-Za-z0-9_@+][A-Za-z0-9._@+-]*$')
README = """# State

Durable data that this harness's skills keep between machines and cloud sessions, written only through its store script (`harness/dev.harnesspm/scripts/store.py` on the default branch). Never merge this branch into the default branch, and never edit it by hand.

Each top-level folder is a namespace owned by one skill or workflow. Keys are files inside it; every write is a commit, so `git log -- <namespace>/<key>` is a key's history. `.lock.json` exists only while a session holds the namespace's lock.
"""


class StoreError(Exception):
    code = 2


class Missing(StoreError):
    code = 1


class Locked(StoreError):
    code = 75


def git(cwd, *args, check=True):
    result = subprocess.run(['git', '-C', str(cwd), *args], text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if check and result.returncode:
        raise StoreError(f'git {" ".join(args[:3])}: {(result.stderr or result.stdout).strip()}')
    return result


def git_bytes(cwd, *args):
    result = subprocess.run(['git', '-C', str(cwd), *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return result.stdout if result.returncode == 0 else None


def session_id():
    return (os.environ.get('CLAUDE_CODE_REMOTE_SESSION_ID') or os.environ.get('CLAUDE_CODE_SESSION_ID')
            or os.environ.get('CODEX_SESSION_ID') or '')


def holder():
    sid = session_id()
    return f'{socket.gethostname()} session {sid}' if sid else socket.gethostname()


def check_ns(ns):
    if not NS_RE.match(ns or ''):
        raise StoreError(f'bad namespace {ns!r}: lowercase letters, digits, ".", "_" and "-"')
    return ns


def check_key(key):
    parts = (key or '').split('/')
    if not key or any(not SEGMENT_RE.match(p) for p in parts):
        raise StoreError(f'bad key {key!r}: path segments of letters, digits and ._@+- , none starting with "."')
    return key


def validate(key, data):
    if len(data) > MAX_BYTES:
        raise StoreError(f'{key}: {len(data)} bytes is over the {MAX_BYTES}-byte limit; keep large artifacts elsewhere')
    if key.endswith('.json'):
        try:
            json.loads(data.decode('utf-8'))
        except (UnicodeDecodeError, ValueError) as error:
            raise StoreError(f'{key}: not valid JSON ({error})')


def find_repo():
    explicit = os.environ.get('STORE_REPO')
    start = Path(explicit) if explicit else Path(__file__).resolve().parent
    top = git(start, 'rev-parse', '--show-toplevel', check=False)
    if top.returncode:
        raise StoreError(f'{start} is not inside a git clone of the harness; set STORE_REPO')
    return Path(top.stdout.strip())


def plugin_name(repo):
    """The harness's name from harness/plugin.json, else the repository's folder name."""
    try:
        name = json.loads((Path(repo) / 'harness' / 'plugin.json').read_text())['name']
    except (OSError, ValueError, KeyError, TypeError):
        name = None
    return name if isinstance(name, str) and NS_RE.match(name) else Path(repo).name


def data_dir(repo):
    """PLUGIN_DATA when harnesspm runs the script, and the same folder when a person runs it directly."""
    return Path(os.environ.get('PLUGIN_DATA') or f'~/.harnesspm/data/{plugin_name(repo)}').expanduser()


class Store:
    def __init__(self, repo=None, worktree=None, token_dir=None):
        self.repo = Path(repo) if repo else find_repo()
        self.wt = Path(worktree or os.environ.get('STORE_STATE_DIR') or data_dir(self.repo) / 'store' / 'state').expanduser()
        self.tokens = Path(token_dir or os.environ.get('STORE_TOKEN_DIR') or data_dir(self.repo) / 'store' / 'tokens').expanduser()
        self.remote = False

    # --- the branch's checkout -------------------------------------------------------------
    def fetch(self, depth=1):
        fetched = git(self.repo, 'fetch', '--quiet', f'--depth={depth}', 'origin',
                      f'+refs/heads/{BRANCH}:refs/remotes/origin/{BRANCH}', check=False)
        if fetched.returncode and "couldn't find remote ref" not in fetched.stderr:
            raise StoreError(f'cannot fetch the {BRANCH} branch: {fetched.stderr.strip()}')
        self.remote = fetched.returncode == 0
        return self.remote

    def sync(self):
        """Bring the worktree to the remote tip; it is only staging, so nothing local is kept."""
        remote = self.fetch()
        if not (self.wt / '.git').exists():
            git(self.repo, 'worktree', 'prune')
            self.wt.parent.mkdir(parents=True, exist_ok=True)
            git(self.repo, 'worktree', 'add', '--detach', '--quiet', str(self.wt))
            if not remote:
                git(self.wt, 'checkout', '--quiet', '--orphan', BRANCH)
                git(self.wt, 'rm', '-rq', '--cached', '--ignore-unmatch', '.')
                for child in self.wt.iterdir():
                    if child.name != '.git':
                        shutil.rmtree(child) if child.is_dir() else child.unlink()
        if remote:
            git(self.wt, 'checkout', '--quiet', '-B', BRANCH, f'origin/{BRANCH}')
            git(self.wt, 'reset', '--quiet', '--hard', f'origin/{BRANCH}')
            git(self.wt, 'clean', '-qfd')
        return remote

    def drop(self):
        shutil.rmtree(self.wt, ignore_errors=True)
        git(self.repo, 'worktree', 'prune', check=False)

    # --- reading -------------------------------------------------------------------------------
    def read(self, ns, key):
        path = self.wt / check_ns(ns) / check_key(key)
        return path.read_bytes() if path.is_file() else None

    def keys(self, ns, prefix=''):
        root = self.wt / check_ns(ns)
        if not root.is_dir():
            return []
        found = []
        for path in root.rglob('*'):
            rel = path.relative_to(root)
            if path.is_file() and not any(part.startswith('.') for part in rel.parts):
                found.append(rel.as_posix())
        return sorted(k for k in found if k.startswith(prefix))

    def namespaces(self):
        return sorted(p.name for p in self.wt.iterdir() if p.is_dir() and NS_RE.match(p.name)) \
            if self.wt.is_dir() else []

    def history(self, ns, key, limit=20):
        path = f'{check_ns(ns)}/{check_key(key)}'
        if self.remote:
            self.fetch(depth=HISTORY_DEPTH)
            git(self.wt, 'reset', '--quiet', '--hard', f'origin/{BRANCH}')
        log = git(self.wt, 'log', f'-n{limit}', '--format=%H%x09%cI%x09%s', 'HEAD', '--', path, check=False)
        return [line.split('\t', 2) for line in log.stdout.splitlines() if line] if log.returncode == 0 else []

    def read_at(self, ns, key, at='0'):
        if str(at).isdigit():
            if int(at) == 0:
                value = self.read(ns, key)
                if value is None:
                    raise Missing(f'{ns}/{key}: no such key')
                return value
            versions = self.history(ns, key, int(at) + 1)
            if len(versions) <= int(at):
                raise Missing(f'{ns}/{key}: only {len(versions)} version(s) on record')
            at = versions[int(at)][0]
        value = git_bytes(self.wt, 'show', f'{at}:{check_ns(ns)}/{check_key(key)}')
        if value is None:
            raise Missing(f'{ns}/{key}: not present at {at}')
        return value

    # --- locks -----------------------------------------------------------------------------------
    def token_file(self, ns):
        return self.tokens / f'{check_ns(ns)}.{session_id() or "machine"}.token'

    def lock_info(self, ns):
        try:
            lock = json.loads((self.wt / check_ns(ns) / LOCK).read_text())
            expires = dt.datetime.fromisoformat(lock['expiresAt'])
        except (OSError, ValueError, KeyError, TypeError):
            return None
        return lock if expires > dt.datetime.now(dt.timezone.utc) else None

    def holds(self, ns):
        lock = self.lock_info(ns)
        if lock and session_id() and lock.get('session') == session_id():
            return True
        token = self.token_file(ns).read_text().strip() if self.token_file(ns).exists() else None
        return bool(lock and token and lock.get('token') == token)

    def check_lock(self, ns):
        lock = self.lock_info(ns)
        if lock and not self.holds(ns):
            raise Locked(f'{ns} is locked by {lock.get("holder")} since {lock.get("startedAt")}, '
                         f'until {lock.get("expiresAt")}')

    # --- writing ---------------------------------------------------------------------------------
    def write(self, ns, changes, message, lock_change=None, hours=3.0, require_lock=False, attempts=5, steal=False):
        """Apply {key: bytes | None} on the remote tip in one commit; `changes` may be a function of the
        store, re-evaluated after each re-read. lock_change: 'take', 'release' or None."""
        check_ns(ns)
        for attempt in range(attempts):
            self.sync()
            if require_lock and not self.holds(ns):
                raise StoreError(f'this session does not hold the {ns} lock (it expired and was taken, or '
                                 '`lock` never ran); nothing was written')
            if not steal:
                self.check_lock(ns)
            current = changes(self) if callable(changes) else changes
            token = secrets.token_hex(8) if lock_change == 'take' else None
            outcome = self._attempt(ns, current, message, lock_change, token, hours)
            if outcome != 'rejected':
                if token:
                    self.token_file(ns).parent.mkdir(parents=True, exist_ok=True)
                    self.token_file(ns).write_text(token + '\n')
                if lock_change == 'release':
                    self.token_file(ns).unlink(missing_ok=True)
                return outcome == 'pushed'
            time.sleep(0.3 * (attempt + 1))
        raise StoreError(f'could not push to {BRANCH} after {attempts} attempts')

    def _attempt(self, ns, changes, message, lock_change=None, token=None, hours=3.0):
        root = self.wt / ns
        for key, data in changes.items():
            path = root / check_key(key)
            if data is None:
                if path.exists():
                    path.unlink()
                continue
            validate(key, data)
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.exists() or path.read_bytes() != data:
                path.write_bytes(data)
        if lock_change == 'take':
            now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
            root.mkdir(parents=True, exist_ok=True)
            (root / LOCK).write_text(json.dumps({
                'holder': holder(), 'session': session_id(), 'token': token, 'startedAt': now.isoformat(),
                'expiresAt': (now + dt.timedelta(hours=hours)).isoformat()}, indent=2) + '\n')
        elif lock_change == 'release':
            (root / LOCK).unlink(missing_ok=True)
        if not (self.wt / 'README.md').exists():
            (self.wt / 'README.md').write_text(README)
        git(self.wt, 'add', '-A')
        if git(self.wt, 'diff', '--cached', '--quiet', check=False).returncode == 0:
            return 'unchanged'
        name = git(self.wt, 'config', 'user.name', check=False).stdout.strip() or 'harness store'
        email = git(self.wt, 'config', 'user.email', check=False).stdout.strip() or 'store@harness.invalid'
        git(self.wt, '-c', f'user.name={name}', '-c', f'user.email={email}', 'commit', '--quiet', '-m',
            f'{ns}: {message}')
        pushed = git(self.wt, '-c', 'push.negotiate=true', 'push', '--quiet', 'origin',
                     f'HEAD:refs/heads/{BRANCH}', check=False)
        return 'pushed' if pushed.returncode == 0 else 'rejected'

    def put(self, ns, key, data, message=None):
        return self.write(ns, {check_key(key): data}, message or f'put {key}')

    def rm(self, ns, key, message=None):
        return self.write(ns, {check_key(key): None}, message or f'rm {key}')

    def lock(self, ns, hours=3.0, steal=False):
        return self.write(ns, {}, f'{"steal the " if steal else ""}lock ({holder()})', lock_change='take',
                          hours=hours, steal=steal)

    def unlock(self, ns):
        self.sync()
        if not self.holds(ns):
            return False
        return self.write(ns, {}, f'unlock ({holder()})', lock_change='release', require_lock=True)

    def mirror_changes(self, ns, wanted):
        """The changes that make a namespace hold exactly `wanted` ({key: bytes})."""
        def compute(store):
            changes = {k: v for k, v in wanted.items() if store.read(ns, k) != v}
            changes.update({k: None for k in store.keys(ns) if k not in wanted})
            return changes
        return compute

    def push_dir(self, ns, folder, message, release=False, require_lock=False):
        folder = Path(folder)
        if not folder.is_dir():
            raise StoreError(f'no folder {folder}')
        self.sync()
        marker = folder / MARKER
        if self.keys(ns) and not (marker.exists() and marker.read_text().strip() == ns):
            # Mirroring back a folder that never held the namespace would delete every key it lacks.
            raise StoreError(f'{folder} was not pulled from {ns}, which has data: `pull {ns} <dir>` first, then '
                             'change that folder and push it (or `put` one key); nothing was written')
        wanted = {}
        for path in folder.rglob('*'):
            rel = path.relative_to(folder)
            if path.is_file() and not any(part.startswith('.') for part in rel.parts):
                wanted[check_key(rel.as_posix())] = path.read_bytes()
        pushed = self.write(ns, self.mirror_changes(ns, wanted), message,
                            lock_change='release' if release else None, require_lock=require_lock or release)
        marker.write_text(ns + '\n')  # from here on it holds the whole namespace
        return pushed

    def pull_dir(self, ns, folder):
        self.sync()
        folder = Path(folder)
        marker = folder / MARKER
        if folder.exists() and any(folder.iterdir()):
            if not marker.exists() or marker.read_text().strip() != ns:
                raise StoreError(f'{folder} is not empty and was not pulled from {ns}; use an empty folder')
        folder.mkdir(parents=True, exist_ok=True)
        keys = self.keys(ns)
        for key in keys:
            target = folder / key
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(self.read(ns, key))
        for path in sorted(folder.rglob('*'), reverse=True):
            rel = path.relative_to(folder)
            if path.is_file() and path != marker and rel.as_posix() not in keys:
                path.unlink()
            elif path.is_dir() and not any(path.iterdir()):
                path.rmdir()
        marker.write_text(ns + '\n')
        return len(keys)


def normalized(data):
    try:
        return json.dumps(json.loads(data.decode('utf-8')), indent=2, sort_keys=True, ensure_ascii=False) + '\n'
    except (UnicodeDecodeError, ValueError):
        return data.decode('utf-8', errors='replace')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)
    p = sub.add_parser('get'); p.add_argument('ns'); p.add_argument('key'); p.add_argument('--at', default='0')
    p = sub.add_parser('put'); p.add_argument('ns'); p.add_argument('key'); p.add_argument('--file'); p.add_argument('-m', '--message')
    p = sub.add_parser('rm'); p.add_argument('ns'); p.add_argument('key'); p.add_argument('-m', '--message')
    p = sub.add_parser('ls'); p.add_argument('ns'); p.add_argument('prefix', nargs='?', default='')
    p = sub.add_parser('history'); p.add_argument('ns'); p.add_argument('key'); p.add_argument('-n', type=int, default=20)
    p = sub.add_parser('diff'); p.add_argument('ns'); p.add_argument('key'); p.add_argument('--from', dest='frm', default='1'); p.add_argument('--to', default='0')
    p = sub.add_parser('pull'); p.add_argument('ns'); p.add_argument('dir')
    p = sub.add_parser('push'); p.add_argument('ns'); p.add_argument('dir'); p.add_argument('-m', '--message', default='push')
    p.add_argument('--release', action='store_true'); p.add_argument('--require-lock', action='store_true')
    p = sub.add_parser('lock'); p.add_argument('ns'); p.add_argument('--hours', type=float, default=3.0)
    p.add_argument('--steal', action='store_true')
    p = sub.add_parser('unlock'); p.add_argument('ns')
    p = sub.add_parser('status'); p.add_argument('ns', nargs='?')
    args = parser.parse_args(argv)
    try:
        store = Store()
        c = args.command
        if c == 'get':
            store.sync()
            sys.stdout.buffer.write(store.read_at(args.ns, args.key, args.at))
        elif c == 'put':
            data = Path(args.file).read_bytes() if args.file else sys.stdin.buffer.read()
            print('STORE=' + ('written' if store.put(args.ns, args.key, data, args.message) else 'unchanged'))
        elif c == 'rm':
            print('STORE=' + ('removed' if store.rm(args.ns, args.key, args.message) else 'absent'))
        elif c == 'ls':
            store.sync()
            print('\n'.join(store.keys(args.ns, args.prefix)))
        elif c == 'history':
            store.sync()
            for sha, when, subject in store.history(args.ns, args.key, args.n):
                print(f'{sha[:10]}\t{when}\t{subject}')
        elif c == 'diff':
            store.sync()
            old, new = store.read_at(args.ns, args.key, args.frm), store.read_at(args.ns, args.key, args.to)
            sys.stdout.writelines(difflib.unified_diff(
                normalized(old).splitlines(True), normalized(new).splitlines(True),
                f'{args.ns}/{args.key}@{args.frm}', f'{args.ns}/{args.key}@{args.to}'))
        elif c == 'pull':
            print(f'STORE=pulled keys={store.pull_dir(args.ns, args.dir)}')
        elif c == 'push':
            pushed = store.push_dir(args.ns, args.dir, args.message, args.release, args.require_lock)
            print('STORE=' + ('pushed' if pushed else 'unchanged'))
        elif c == 'lock':
            store.lock(args.ns, args.hours, args.steal)
            print(f'LOCK=held by {holder()} for {args.hours}h')
        elif c == 'unlock':
            print('LOCK=' + ('released' if store.unlock(args.ns) else 'not held by this session'))
        elif c == 'status':
            store.sync()
            if not store.remote:
                print(f'no {BRANCH} branch yet')
                return 0
            print('tip: ' + git(store.wt, 'log', '-1', '--format=%h %cI %s').stdout.strip())
            for ns in [args.ns] if args.ns else store.namespaces():
                lock = store.lock_info(ns)
                print(f'{ns}: {len(store.keys(ns))} keys, lock: ' +
                      (f'{lock["holder"]} until {lock["expiresAt"]}' if lock else 'free'))
        return 0
    except StoreError as error:
        print(f'store: {error}', file=sys.stderr)
        return error.code


if __name__ == '__main__':
    sys.exit(main())
