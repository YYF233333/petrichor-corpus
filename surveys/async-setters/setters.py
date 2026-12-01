"""Setters and getters whose body contains `await`, and where such a setter stores its property.

    python surveys/async-setters/setters.py CORPUS OUT

CORPUS is a corpus checkout, such as corpus/v2 (CORPUS_MANIFEST names its manifest).
Prints the counts and writes OUT/setters.tsv, one row per accessor.
Only first-party code counts, with the scopes of property-accessors/extract.py.
The store position is read from the first `await` in source order, by indentation.
"""
import os
import re
import sys
from urllib.parse import quote

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'property-accessors'))
sys.dont_write_bytecode = True
import extract as E  # noqa: E402
from scope import scope_of  # noqa: E402

G = E.G
AWAIT = re.compile(r'\bawait\b')
STORES = ('before', 'before and after', 'on some paths before', 'after', 'never')


def width(text):
    return len(text.expandtabs(4)) - len(text.expandtabs(4).lstrip(' '))


def scope(access, repo, rel):
    if G.MANIFEST_DATA.get('version') == 1:
        return scope_of(repo, rel)
    if not access.first_party(rel):
        return 'vendored'
    return 'test' if any(p in ('test', 'tests') for p in rel.split('/')) else 'first-party'


def awaited(target):
    if re.match(r'(?:self\.)?ready\b', target):
        return 'ready'
    if re.search(r'process_frame|physics_frame|idle_frame', target):
        return 'frame'
    if re.search(r'create_timer|timeout', target):
        return 'timer'
    if re.search(r'\)\s*$', target) and not re.search(r'\.\w+$', target):
        return 'coroutine call'
    return 'other signal'


def guard_of(conditions, what):
    if not conditions:
        return 'none'
    c = conditions[-1]
    if re.search(r'is_inside_tree', c):
        negated = re.search(r'\bnot\b|!\s*(?:self\.)?is_inside_tree', c)
        return 'is_inside_tree() inverted' if not negated and what == 'ready' else 'not is_inside_tree()'
    if re.search(r'is_node_ready', c):
        return 'not is_node_ready()'
    if what == 'ready' and re.match(r'if\s+(?:not\s+(?:is_instance_valid\()?\s*[\w.]+\)?|[\w.]+\s*==\s*null)\s*:$', c):
        return 'member is null'
    return 'other condition'


def classify(name, form, code):
    """code: [(line, text)] of the setter, strings and comments blanked."""
    lines = [(n, width(t), t.strip()) for n, t in code if t.strip()]
    head, body = lines[0], lines[1:]
    if form == 'inline' and ':' in head[2] and head[2].split(':', 1)[1].strip():
        body = [(head[0], head[1] + 4, head[2].split(':', 1)[1].strip())] + body
    awaits = [l for l in body if AWAIT.search(l[2])]
    first = awaits[0]
    k = body.index(first)
    field = re.escape(name)
    backing = re.escape('_' + name.lstrip('_'))
    write = re.compile(rf'^(?:self\.)?(?:{field}(?:\[[^\]]*\])?\s*(?:[-+*/%|&^]|<<|>>|\*\*)?=(?!=)|'
                       rf'{field}\.(?:append|push_back|erase|clear|merge|resize|insert|assign|fill|sort|append_array)\s*\(' +
                       (rf'|{backing}\s*=(?!=))' if not name.startswith('_') else ')'))
    pre = [l for l in body[:k] if write.match(l[2])]
    post = [l for l in body[k:] if write.match(l[2])]  # `x = await f()` stores after resuming

    def encloses(w):
        between = body[body.index(w) + 1:k]
        return w[1] <= first[1] and all(l[1] >= w[1] for l in between)

    if any(encloses(w) for w in pre):
        store = 'before and after' if post else 'before'
    elif pre:
        store = 'on some paths before'
    else:
        store = 'after' if post else 'never'
    conditions = []
    cur = first[1]
    for l in reversed(body[:k]):
        if l[1] < cur:
            if re.match(r'(if|elif|else|match|while|for)\b', l[2]):
                conditions.insert(0, l[2])
            cur = l[1]
    inline_if = re.match(r'(if\s.*?):\s*await\b', first[2])
    if inline_if:
        conditions.append(inline_if.group(1) + ':')
    target = re.search(r'\bawait\s+(.*)$', first[2]).group(1).strip()
    what = awaited(target)
    return dict(store=store, guard=guard_of(conditions, what), awaited=what, awaits=len(awaits))


def main():
    corpus, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    rows = []
    repos = files = total = 0
    for name, url, commit, group in sorted(G.REPOS, key=lambda r: r[0].lower()):
        root = os.path.join(corpus, name)
        if not os.path.isdir(root):
            continue
        repos += 1
        access = G.Repo(corpus, name, group)
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = sorted(d for d in dirnames if d != '.git')
            for fn in sorted(f for f in filenames if f.endswith('.gd')):
                path = os.path.join(dirpath, fn)
                rel = os.path.relpath(path, root).replace('\\', '/')
                if scope(access, name, rel) != 'first-party':
                    continue
                if os.name == 'nt':
                    path = '\\\\?\\' + os.path.abspath(path)
                found, n, _, _ = E.scan(path)
                files += 1
                total += n
                if not found:
                    continue
                code, _ = E.clean_lines(open(path, encoding='utf-8', errors='replace').read())
                for rec in found:
                    for kind in ('setter', 'getter'):
                        acc = rec[kind]
                        if not acc or not acc.get('lines'):
                            continue
                        a, b = acc['lines'][0][0], acc['lines'][-1][0]
                        span = [(i, code[i - 1]) for i in range(a, b + 1)]
                        if not any(AWAIT.search(t) for _, t in span):
                            continue
                        row = dict(repo=name, file=rel, line=a, kind=kind, form=acc['kind'],
                                   property=rec['name'], export='yes' if rec['export'] else 'no',
                                   store='-', guard='-', awaited='-', awaits='-',
                                   url=f'{url.removesuffix(".git")}/blob/{commit}/{quote(rel)}#L{a}')
                        if kind == 'setter':
                            row.update(classify(rec['name'], acc['kind'], span))
                        rows.append(row)
    columns = ['repo', 'file', 'line', 'kind', 'form', 'property', 'export', 'store', 'guard', 'awaited', 'awaits', 'url']
    with open(os.path.join(out, 'setters.tsv'), 'w', encoding='utf-8', newline='\n') as fh:
        fh.write('\t'.join(columns) + '\n')
        for r in rows:
            fh.write('\t'.join(str(r[c]) for c in columns) + '\n')

    setters = [r for r in rows if r['kind'] == 'setter']
    print(f'corpus: {repos} repositories, {files} first-party .gd files, {total} lines')
    print(f'setters containing await: {len(setters)} in {len({r["repo"] for r in setters})} repositories')
    print(f'getters containing await: {sum(r["kind"] == "getter" for r in rows)}')
    print(f'exported setters: {sum(r["export"] == "yes" for r in setters)}')
    print('\nwhere the setter stores its property, relative to the first await:')
    for s in STORES:
        print(f'  {s}: {sum(r["store"] == s for r in setters)}')
    first = [r for r in setters if r['store'] in ('on some paths before', 'after', 'never')]
    second = [r for r in setters if r['store'] in ('before and after', 'after')]
    print(f'\na path reaches an await before any store: {len(first)}')
    print(f'a store follows an await: {len(second)}')
    print(f'either: {len({id(r) for r in first + second})}')
    for key, title in (('guard', 'condition around the first await'), ('awaited', 'what the first await waits for')):
        print(f'\n{title}:')
        counts = {}
        for r in setters:
            counts[r[key]] = counts.get(r[key], 0) + 1
        for value, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])):
            print(f'  {value}: {n}')
    print(f'\nsetters with more than one await: {sum(r["awaits"] > 1 for r in setters)}')


if __name__ == '__main__':
    main()
