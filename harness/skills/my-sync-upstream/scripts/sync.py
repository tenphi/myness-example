#!/usr/bin/env python3
"""sync: bring what is new in the upstream starter into this harness, and keep what the user made their own.

    sync.py plan  [options]     show what a sync would do; changes nothing but the fetched objects
    sync.py apply [options]     do it: write the files, and record the upstream commit in .upstream.json

Options:
    --harness DIR     the harness's clone (default: the git repository of the current folder)
    --upstream URL    the upstream repository (default: `url` in .upstream.json, else tenphi/myness-example)
    --branch B        its branch (default: `branch` in .upstream.json, else main)
    --commit SHA      the upstream commit to sync to (default: the branch's tip): pass the one `plan` printed
    --base SHA        the upstream commit this harness matches now (default: found as below)
    --skip PATH       leave a file, or a folder such as a whole skill, out (repeatable)
    --json            print the plan as JSON

The base is the upstream commit this harness last matched: the `commit` in .upstream.json, else the merge base
with the upstream (a fork or a clone), else the upstream commit whose files equal this repository's first commit
(GitHub's "Use this template"), else the nearest one. Each file the upstream changed since the base is compared
three ways (the base, the upstream, yours):

    add       a new upstream file                           written
    update    you never changed it                          written
    merge     you both changed it, in different places      written, merged
    delete    the upstream removed it, you never changed it removed
    manifest  harness/plugin.json, merged key by key        written; your name, description and projects stay
    conflict  you both changed the same lines               written with git's conflict markers
    kept      the upstream removed it, you changed it       left as yours: decide
    differs   you both added it, or it is not text          left as yours: decide
    missing   you removed it, or the skill it belongs to    left out
    skip      yours to own (repos.md, project entries)      left out

A renamed harness (`name` in harness/plugin.json other than the upstream's) gets the upstream's paths and text
mapped to its name: `my:` IDs, and `my-` skill names when its skills carry its own prefix. Files in a `tests/`
folder move with their skill, but keep their text: their names are test data.

.upstream.json may also hold `own`: more files or folders that are this harness's alone, which the sync leaves
like repos.md (a README rewritten for this harness). And `paths`: upstream files or folders mapped to where this
harness keeps them, such as {"bootstrap/load-harness": "bootstrap/load-myness"}; the longest match wins.

Exit codes: 0 done, 1 failed or refused, 3 applied with conflict, kept, differs or manifest conflicts to decide.
"""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

DEFAULT_URL = 'https://github.com/tenphi/myness-example'
DEFAULT_BRANCH = 'main'
MARKER = '.upstream.json'
MANIFEST = 'harness/plugin.json'
OWNED = ('harness/notes/repos.md', 'harness/projects', MARKER)
PROTECTED = {('name',), ('description',), ('extensions', 'dev.harnesspm', 'projects')}
NOTES = {
    'harness/dev.harnesspm/rules/workflow.md': 'always on: reread the result as an agent that loads it in every session',
    'bootstrap/load-harness/SKILL.md': 'keep your OWNER and REPO, and upload the skill to claude.ai again',
}
SKILL_PATH = re.compile(r'^(harness/(?:projects/[^/]+/)?skills/)([^/]+)(/.+)?$')
VERBATIM = re.compile(r'(^|/)tests/')
REGULAR = ('100644', '100755')
NEAREST_LIMIT = 500
COMMITS_SHOWN = 30
APPLIED = ('add', 'update', 'merge', 'delete', 'manifest')
DECIDE = ('conflict', 'kept', 'differs')
LEFT = ('missing', 'skip')
ORDER = APPLIED + DECIDE + LEFT
ABSENT = object()


class SyncError(Exception):
    pass


class Git:
    def __init__(self, root):
        self.root = Path(root)

    def run(self, *args, check=True):
        result = subprocess.run(['git', '-C', str(self.root), *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if check and result.returncode:
            message = (result.stderr or result.stdout).decode(errors='replace').strip()
            raise SyncError(f'git {" ".join(args[:2])}: {message}')
        return result

    def out(self, *args, check=True):
        return self.run(*args, check=check).stdout.decode(errors='replace').strip()

    def ok(self, *args):
        return self.run(*args, check=False).returncode == 0

    def commit(self, rev):
        sha = self.out('rev-parse', '--verify', '--quiet', f'{rev}^{{commit}}', check=False)
        if not sha:
            raise SyncError(f'{rev}: no such commit in this clone')
        return sha

    def tree(self, rev):
        """{path: (mode, object)} for every file of a commit."""
        files = {}
        for entry in self.run('ls-tree', '-r', '-z', '--full-tree', rev).stdout.split(b'\0'):
            if entry:
                meta, path = entry.split(b'\t', 1)
                mode, _kind, sha = meta.decode().split()
                files[path.decode()] = (mode, sha)
        return files

    def blob(self, sha):
        return self.run('cat-file', 'blob', sha).stdout


class Names:
    """Maps the upstream's harness name to this harness's, in paths and text: `my:` IDs and `my-` skill names."""

    def __init__(self, theirs, ours, their_skills, our_skills):
        self.skills = {}
        self.patterns = []
        if not theirs or not ours or theirs == ours:
            return
        prefixed = any(skill.startswith(ours + '-') for skill in our_skills)
        for skill in their_skills:
            if skill.startswith(theirs + '-'):
                mapped = ours + skill[len(theirs):]
                if mapped in our_skills or (skill not in our_skills and prefixed):
                    self.skills[skill] = mapped
        self.patterns.append((re.compile(rf'(?<![\w-]){re.escape(theirs)}:(?=[A-Za-z<])'), lambda m: f'{ours}:'))
        if self.skills:
            names = '|'.join(re.escape(skill) for skill in sorted(self.skills, key=len, reverse=True))
            self.patterns.append((re.compile(rf'(?<![\w-])({names})(?![\w-])'), lambda m: self.skills[m.group(1)]))
        if prefixed:
            self.patterns.append((re.compile(rf'(?<![\w-]){re.escape(theirs)}-(?=<)'), lambda m: f'{ours}-'))

    def path(self, path):
        match = SKILL_PATH.match(path)
        if match and match.group(3) and match.group(2) in self.skills:
            return match.group(1) + self.skills[match.group(2)] + match.group(3)
        return path

    def text(self, data):
        if not self.patterns or data is None:
            return data
        try:
            text = data.decode('utf-8')
        except UnicodeDecodeError:
            return data
        for pattern, replace in self.patterns:
            text = pattern.sub(replace, text)
        return text.encode('utf-8')


def find_root(harness):
    start = Path(harness) if harness else Path.cwd()
    top = Git(start).out('rev-parse', '--show-toplevel', check=False)
    if not top:
        raise SyncError(f'{start} is not in a git repository: pass --harness <the harness clone>')
    root = Path(top)
    if not (root / MANIFEST).is_file():
        raise SyncError(f'{root} has no {MANIFEST}: it is not a harness clone')
    return root


def read_marker(root):
    path = root / MARKER
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text())
    except ValueError as error:
        raise SyncError(f'{MARKER}: not valid JSON ({error})')
    return data if isinstance(data, dict) else {}


def write_marker(root, url, branch, commit):
    old = read_marker(root)
    new = {'url': url, 'branch': branch, 'commit': commit}
    new.update((key, value) for key, value in old.items() if key not in new)
    if new != old:
        (root / MARKER).write_text(json.dumps(new, indent=2) + '\n')


def harness_name(data):
    try:
        name = json.loads(data).get('name')
    except (ValueError, AttributeError, TypeError):
        return None
    return name if isinstance(name, str) else None


def skill_names(paths):
    return {match.group(2) for match in map(SKILL_PATH.match, paths) if match and match.group(3)}


def disk_skill_names(root):
    names = set()
    for parent in [root / 'harness/skills', *(root / 'harness/projects').glob('*/skills')]:
        if parent.is_dir():
            names |= {folder.name for folder in parent.iterdir() if folder.is_dir()}
    return names


def under(path, entries):
    """Whether a path is one of the entries, or inside one of them as a folder."""
    return any(path == entry or path.startswith(entry + '/') for entry in entries)


def local_paths(marker):
    """`own` and `paths` from .upstream.json, checked: what this harness owns, and where it keeps upstream files."""
    own, paths = marker.get('own') or [], marker.get('paths') or {}
    if not isinstance(own, list) or not all(isinstance(entry, str) and entry.strip('/') for entry in own):
        raise SyncError(f'{MARKER}: `own` must be a list of paths')
    if not isinstance(paths, dict) or not all(isinstance(value, str) and key.strip('/') and value.strip('/')
                                                for key, value in paths.items()):
        raise SyncError(f'{MARKER}: `paths` must map upstream paths to paths in this harness')
    moved = sorted(((key.strip('/'), value.strip('/')) for key, value in paths.items()), key=lambda pair: -len(pair[0]))
    return [entry.strip('/') for entry in own], moved


def relocate(path, moved, names):
    """Where this harness keeps an upstream path: `paths` from .upstream.json first, else the name mapping."""
    for theirs, ours in moved:
        if under(path, [theirs]):
            return ours + path[len(theirs):]
    return names.path(path)


def unshallow(git, notes):
    if git.out('rev-parse', '--is-shallow-repository') != 'true':
        return
    if git.ok('fetch', '--quiet', '--unshallow', 'origin'):
        notes.append('fetched the full history of origin, to find the base')
    else:
        notes.append('this clone is shallow and its history could not be fetched: the base may be wrong')


def find_base(git, upstream, marker, given, notes):
    """The upstream commit this harness matches now, and how it was found."""
    if given:
        return git.commit(given), 'given with --base'
    candidates = []
    recorded = marker.get('commit')
    if recorded:
        sha = git.out('rev-parse', '--verify', '--quiet', f'{recorded}^{{commit}}', check=False)
        if sha and git.ok('merge-base', '--is-ancestor', sha, upstream):
            candidates.append((sha, f'the last sync, recorded in {MARKER}'))
        else:
            notes.append(f'the commit in {MARKER} is not in the upstream branch\'s history: finding the base again')
    if not candidates:
        unshallow(git, notes)
    merge_base = git.out('merge-base', 'HEAD', upstream, check=False)
    if merge_base:
        candidates.append((merge_base, 'the merge base of your history and the upstream'))
    if candidates:
        best = candidates[0]
        for candidate in candidates[1:]:
            if git.ok('merge-base', '--is-ancestor', best[0], candidate[0]):
                best = candidate
        return best
    roots = git.out('rev-list', '--max-parents=0', 'HEAD').split()
    commits = [line.split() for line in git.out('log', f'-{NEAREST_LIMIT}', '--format=%H %T', upstream).splitlines()]
    for root in roots:
        tree = git.out('rev-parse', f'{root}^{{tree}}')
        for sha, upstream_tree in commits:
            if upstream_tree == tree:
                return sha, 'the same files as your first commit'
    nearest = None
    for root in roots:
        for sha, _tree in commits:
            count = len(git.out('diff', '--name-only', '--no-renames', root, sha).splitlines())
            if nearest is None or count < nearest[1]:
                nearest = (sha, count)
    if nearest:
        return nearest[0], f'nearest to your first commit: {nearest[1]} files differ'
    return None, 'none found: every upstream file is compared with yours'


def moves(git, base, upstream):
    """{old path: new path} for the files the upstream renamed since the base."""
    tokens = [token.decode() for token in git.run('diff', '--name-status', '-z', '-M', base, upstream).stdout.split(b'\0') if token]
    found, index = {}, 0
    while index < len(tokens):
        status = tokens[index]
        if status[0] in 'RC':
            if status[0] == 'R':
                found[tokens[index + 1]] = tokens[index + 2]
            index += 3
        else:
            index += 2
    return found


def merge_file(base, yours, theirs):
    with tempfile.TemporaryDirectory() as tmp:
        paths = []
        for name, data in (('yours', yours), ('base', base), ('upstream', theirs)):
            path = Path(tmp) / name
            path.write_bytes(data)
            paths.append(str(path))
        result = subprocess.run(['git', 'merge-file', '-p', '--diff3', '-L', 'yours', '-L', 'base', '-L', 'upstream', *paths],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode < 0 or result.returncode > 127:
        raise SyncError(f'git merge-file: {result.stderr.decode(errors="replace").strip()}')
    return result.stdout, result.returncode


def merge_json(base, yours, theirs):
    """Three-way merge of JSON objects, key by key. Returns (merged, conflicting key paths); yours wins a conflict."""
    conflicts = []

    def merge(b, y, u, path):
        if path in PROTECTED or u == b:
            return y
        if y == b or y == u:
            return u
        if isinstance(y, dict) and isinstance(u, dict) and (b is ABSENT or isinstance(b, dict)):
            b = b if isinstance(b, dict) else {}
            merged = {}
            for key in list(y) + [key for key in u if key not in y]:
                value = merge(b.get(key, ABSENT), y.get(key, ABSENT), u.get(key, ABSENT), path + (key,))
                if value is not ABSENT:
                    merged[key] = value
            return merged
        conflicts.append('/'.join(path))
        return y

    return merge(base, yours, theirs, ()), conflicts


def key_changes(old, new, path=()):
    if isinstance(old, dict) and isinstance(new, dict):
        changes = []
        for key in list(old) + [key for key in new if key not in old]:
            changes += key_changes(old.get(key, ABSENT), new.get(key, ABSENT), path + (key,))
        return changes
    if old == new:
        return []
    verb = 'adds' if old is ABSENT else 'removes' if new is ABSENT else 'changes'
    return [f'{verb} {"/".join(path).removeprefix("extensions/dev.harnesspm/")}']


def removed_skill(path, base_paths, root):
    match = SKILL_PATH.match(path)
    if not (match and match.group(3)):
        return None
    folder = match.group(1) + match.group(2)
    if f'{folder}/SKILL.md' in base_paths and not (root / folder / 'SKILL.md').is_file():
        return f'you removed the {match.group(2)} skill'
    return None


def disk_mode(path):
    return '100755' if path.stat().st_mode & 0o100 else '100644'


def classify(item, b, u, y, context):
    """Sets the item's action and reason, and what to write: the merged content and the mode."""
    path, root = item['path'], context['root']
    if path == MANIFEST and None not in (u, y):
        try:
            base_json = json.loads(b) if b is not None else ABSENT
            theirs_json, yours_json = json.loads(u), json.loads(y)
        except ValueError:
            pass
        else:
            merged, conflicts = merge_json(base_json, yours_json, theirs_json)
            changes = key_changes(yours_json, merged)
            if not changes and not conflicts:
                return False
            item.update(action='manifest', reason='; '.join(changes) or 'no change', conflicts=conflicts)
            if conflicts:
                item['reason'] += f'; kept yours where you both changed {", ".join(conflicts)}'
            if changes:
                item['_content'] = (json.dumps(merged, indent=2, ensure_ascii=False) + '\n').encode()
            return True
    moved_from, moved_to = context['moved_from'].get(path), context['moved_to'].get(path)
    if b is None:
        if y is None:
            reason = removed_skill(path, context['base_paths'], root)
            if not reason and moved_from and moved_from in context['base_paths'] and not (root / moved_from).is_file():
                reason = f'you removed {moved_from}, which the upstream moved here'
            if reason:
                item.update(action='missing', reason=reason)
            else:
                item.update(action='add', reason=f'moved from {moved_from}' if moved_from else 'new upstream', _content=u,
                            _mode=context['upstream_mode'])
        else:
            item.update(action='differs', reason='you have a different file here' if context['base'] else 'no base to compare with')
        return True
    if u is None:
        where = f', to {moved_to}' if moved_to else ''
        if y == b:
            item.update(action='delete', reason=f'the upstream moved it{where}' if moved_to else 'the upstream removed it')
        else:
            item.update(action='kept', reason=f'the upstream moved it{where}; you changed it' if moved_to
                        else 'the upstream removed it; you changed it')
        return True
    if y is None:
        item.update(action='missing', reason=removed_skill(path, context['base_paths'], root) or 'you removed it')
        return True
    mode = None
    if context['upstream_mode'] != context['base_mode'] and disk_mode(root / path) == context['base_mode']:
        mode = context['upstream_mode']
    if y == b:
        item.update(action='update', reason='you never changed it', _content=u, _mode=mode)
        return True
    if b'\0' in b + u + y:
        item.update(action='differs', reason='not text, and you both changed it')
        return True
    merged, count = merge_file(b, y, u)
    if count:
        item.update(action='conflict', reason=f'{count} overlapping change{"s" if count > 1 else ""}', _content=merged, _mode=mode)
    else:
        item.update(action='merge', reason='merged with your changes', _content=merged, _mode=mode)
    return True


def build_plan(root, args):
    git = Git(root)
    marker = read_marker(root)
    own, moved = local_paths(marker)
    url = args.upstream or marker.get('url') or DEFAULT_URL
    branch = args.branch or marker.get('branch') or DEFAULT_BRANCH
    notes = []
    git.run('fetch', '--quiet', '--no-tags', url, branch)
    tip = git.commit('FETCH_HEAD')
    upstream = git.commit(args.commit) if args.commit else tip
    if upstream != tip and not git.ok('merge-base', '--is-ancestor', upstream, tip):
        notes.append(f'{upstream[:7]} is not on the upstream branch {branch}')
    base, how = find_base(git, upstream, marker, args.base, notes)

    upstream_tree = git.tree(upstream)
    base_tree = git.tree(base) if base else {}
    ours = harness_name((root / MANIFEST).read_bytes())
    theirs = harness_name(git.blob(upstream_tree[MANIFEST][1])) if MANIFEST in upstream_tree else ours
    base_theirs = harness_name(git.blob(base_tree[MANIFEST][1])) if MANIFEST in base_tree else theirs
    their_skills, our_skills = skill_names(upstream_tree) | skill_names(base_tree), disk_skill_names(root)
    upstream_names = Names(theirs, ours, their_skills, our_skills)
    base_names = upstream_names if base_theirs == theirs else Names(base_theirs, ours, their_skills, our_skills)

    base_by_path = {relocate(path, moved, base_names): path for path in base_tree}
    upstream_by_path = {relocate(path, moved, upstream_names): path for path in upstream_tree}
    renamed = moves(git, base, upstream) if base else {}
    moved_to = {relocate(old, moved, base_names): relocate(new, moved, upstream_names) for old, new in renamed.items()}
    context = {'root': root, 'base': base, 'base_paths': set(base_by_path), 'moved_to': moved_to,
               'moved_from': {new: old for old, new in moved_to.items()}}

    items, unchanged = [], 0
    for path in sorted((set(base_by_path) | set(upstream_by_path)) - {MARKER}):
        base_path, upstream_path = base_by_path.get(path), upstream_by_path.get(path)
        base_entry = base_tree.get(base_path) if base_path else None
        upstream_entry = upstream_tree.get(upstream_path) if upstream_path else None
        if base_entry == upstream_entry and base_names is upstream_names:
            unchanged += 1
            continue
        item = {'path': path, 'upstream_path': upstream_path or base_path}
        if any(entry and entry[0] not in REGULAR for entry in (base_entry, upstream_entry)):
            items.append({**item, 'action': 'skip', 'reason': 'not a regular file'})
            continue
        verbatim = VERBATIM.search(item['upstream_path'])
        b = git.blob(base_entry[1]) if base_entry else None
        u = git.blob(upstream_entry[1]) if upstream_entry else None
        if not verbatim:
            b, u = base_names.text(b), upstream_names.text(u)
        target = root / path
        y = target.read_bytes() if target.is_file() and not target.is_symlink() else None
        if b == u or u == y:
            unchanged += 1
            continue
        if under(item['upstream_path'], OWNED) or under(path, OWNED + tuple(own)):
            items.append({**item, 'action': 'skip', 'reason': 'yours to own'})
            continue
        context.update(base_mode=base_entry and base_entry[0], upstream_mode=upstream_entry and upstream_entry[0])
        if not classify(item, b, u, y, context):
            unchanged += 1
            continue
        if under(path, args.skip) or under(item['upstream_path'], args.skip):
            item = {'path': path, 'upstream_path': item['upstream_path'], 'action': 'skip', 'reason': 'left out with --skip'}
        if path in NOTES and item['action'] in APPLIED + DECIDE:
            item['note'] = NOTES[path]
        items.append(item)

    items.sort(key=lambda item: (ORDER.index(item['action']), item['path']))
    log_range = f'{base}..{upstream}' if base else upstream
    log = git.out('log', f'-{COMMITS_SHOWN + 1}', '--no-merges', '--date=short', '--format=%h %ad %s', log_range).splitlines()
    return {
        'upstream': {'url': url, 'branch': branch, 'commit': upstream,
                     'subject': git.out('log', '-1', '--date=short', '--format=%ad %s', upstream)},
        'base': {'commit': base, 'how': how},
        'names': {'upstream': theirs, 'yours': ours},
        'commits': log[:COMMITS_SHOWN] + (['...'] if len(log) > COMMITS_SHOWN else []),
        'notes': notes,
        'items': items,
        'unchanged': unchanged,
        'applied': False,
    }


def ensure_clean(root):
    if Git(root).out('status', '--porcelain', '--untracked-files=no'):
        raise SyncError('the harness clone has uncommitted changes: a sync applies only to a clean working tree. '
                        'Commit them first, or ask the user what to do with them.')


def apply(root, plan):
    for item in plan['items']:
        target = root / item['path']
        if item['action'] == 'delete':
            target.unlink()
            folder = target.parent
            while folder != root and not any(folder.iterdir()):
                folder.rmdir()
                folder = folder.parent
        elif item.get('_content') is not None:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(item['_content'])
            if item.get('_mode') in REGULAR:
                mode = target.stat().st_mode
                os.chmod(target, mode | 0o111 if item['_mode'] == '100755' else mode & ~0o111)
    upstream = plan['upstream']
    write_marker(root, upstream['url'], upstream['branch'], upstream['commit'])
    plan['applied'] = True


def needs_decision(plan):
    return [item for item in plan['items'] if item['action'] in DECIDE or item.get('conflicts')]


def render(plan):
    upstream, base, names = plan['upstream'], plan['base'], plan['names']
    lines = [f'Upstream: {upstream["url"]} {upstream["branch"]} at {upstream["commit"][:7]} ({upstream["subject"]})',
             f'Base:     {base["commit"][:7] if base["commit"] else "none"} ({base["how"]})']
    if names['upstream'] and names['yours'] and names['upstream'] != names['yours']:
        lines.append(f'Names:    the upstream\'s "{names["upstream"]}" is mapped to your "{names["yours"]}"')
    lines += [f'Note:     {note}' for note in plan['notes']]
    if plan['commits']:
        lines += ['', 'Upstream commits since the base:'] + [f'  {commit}' for commit in plan['commits']]
    groups = (('Applied' if plan['applied'] else 'Applied by `apply`', APPLIED),
              ('To decide' if plan['applied'] else 'To decide after `apply`', DECIDE),
              ('Left as yours', LEFT))
    for title, actions in groups:
        group = [item for item in plan['items'] if item['action'] in actions]
        if group:
            lines += ['', f'{title}:']
        for item in group:
            line = f'  {item["action"]:<9} {item["path"]}  ({item["reason"]})'
            if item['upstream_path'] != item['path']:
                line += f'  [upstream: {item["upstream_path"]}]'
            lines.append(line)
            if item.get('note'):
                lines.append(f'            note: {item["note"]}')
    lines.append('')
    if not plan['items']:
        lines.append(f'Up to date with the upstream at {upstream["commit"][:7]}.')
    lines.append(f'{plan["unchanged"]} more files: unchanged upstream since the base, or already the same as yours.')
    if not plan['applied'] and plan['items']:
        lines.append(f'Apply this plan: sync.py apply --commit {upstream["commit"]}')
    elif plan['applied']:
        lines.append(f'Recorded {upstream["commit"][:7]} in {MARKER}. Commit it with the synced files.')
        if needs_decision(plan):
            lines.append('Resolve each item under "To decide" before you commit.')
    return '\n'.join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(prog='sync.py', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('command', choices=('plan', 'apply'))
    parser.add_argument('--harness')
    parser.add_argument('--upstream')
    parser.add_argument('--branch')
    parser.add_argument('--commit')
    parser.add_argument('--base')
    parser.add_argument('--skip', action='append', default=[])
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args(argv)
    args.skip = [skip.strip('/') for skip in args.skip]
    try:
        root = find_root(args.harness)
        if args.command == 'apply':
            ensure_clean(root)
        plan = build_plan(root, args)
        if args.command == 'apply':
            apply(root, plan)
    except SyncError as error:
        print(f'sync: {error}', file=sys.stderr)
        return 1
    if args.json:
        public = {**plan, 'items': [{key: value for key, value in item.items() if not key.startswith('_')} for item in plan['items']]}
        print(json.dumps(public, indent=2))
    else:
        print(render(plan))
    return 3 if plan['applied'] and needs_decision(plan) else 0


if __name__ == '__main__':
    sys.exit(main())
