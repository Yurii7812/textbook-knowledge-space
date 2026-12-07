#!/usr/bin/env python3
"""Dependency-closed learning states, a restricted KST model. Standard library only.

Commands
  validate MODEL [--sources S] [--learner L] [--log A] [--strict]
  next     MODEL LEARNER [--log A]
  states   MODEL
  migrate  MODEL LEARNER            (prints the migrated learner JSON)

Errors exit 1. Warnings are reported but exit 0 unless --strict.
"""
import argparse, json, sys
from pathlib import Path

STATES = ('unknown', 'learning', 'mastered', 'review')
REL_KINDS = ('prerequisite', 'or_prerequisite', 'recommended_order', 'part_of',
             'instance_of', 'related', 'contrast', 'analogy', 'cites')
REL_STATUS = ('confirmed', 'hypothesis', 'rejected')
CONFIDENCE = ('high', 'medium', 'low')
ACCESS = ('read_full', 'read_partial', 'toc_only', 'abstract_only', 'unavailable')
RESULTS = ('correct', 'partial', 'incorrect', 'no_answer')


class Report:
    def __init__(self):
        self.errors, self.warnings = [], []

    def err(self, msg):
        self.errors.append(msg)

    def warn(self, msg):
        self.warnings.append(msg)


def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def load_jsonl(path, rep):
    rows = []
    for n, line in enumerate(Path(path).read_text(encoding='utf-8').splitlines(), 1):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError as e:
            rep.err(f'{path}:{n}: invalid JSON ({e.msg})')
    return rows


def is_str(x):
    return isinstance(x, str) and x.strip() != ''


# ---------------------------------------------------------------- model
def check_model(data, rep):
    """Return (deps, order). Structural problems go to rep.errors."""
    if not isinstance(data, dict) or not is_str(data.get('version')) or not is_str(data.get('domain')):
        raise ValueError('model requires domain and version strings')
    rows = data.get('items')
    if not isinstance(rows, list) or not rows:
        raise ValueError('items must be a nonempty array')
    deps, rows_by_id = {}, {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError('each item must be an object')
        k = row.get('id')
        if not is_str(k) or k in deps:
            raise ValueError(f'invalid or duplicate id: {k}')
        if not all(is_str(row.get(f)) for f in ('title', 'objective')):
            rep.err(f'{k}: missing title/objective')
        req = row.get('requires', [])
        if not isinstance(req, list) or any(not is_str(x) for x in req) or len(set(req)) != len(req):
            raise ValueError(f'{k}: invalid requires')
        if k in req:
            rep.err(f'{k}: requires itself')
        deps[k] = set(req)
        rows_by_id[k] = row
    ids = set(deps)
    for k, req in deps.items():
        if req - ids:
            raise ValueError(f'{k}: unknown prerequisites {sorted(req - ids)}')

    order, remaining, done = [], set(deps), set()
    while remaining:
        ready = sorted(k for k in remaining if deps[k] <= done)
        if not ready:
            raise ValueError(f'cycle or blocked dependency: {sorted(remaining)}')
        order.extend(ready); done.update(ready); remaining.difference_update(ready)

    # evidence must justify exactly the confirmed prerequisites
    for k, row in rows_by_id.items():
        ev = row.get('evidence', [])
        if not isinstance(ev, list):
            rep.err(f'{k}: evidence must be an array'); continue
        seen = set()
        for e in ev:
            if not isinstance(e, dict) or not is_str(e.get('id')):
                rep.err(f'{k}: evidence entry without id'); continue
            eid = e['id']
            if eid not in deps[k]:
                rep.err(f'{k}: evidence for {eid}, which is not in requires')
            if eid in seen:
                rep.warn(f'{k}: duplicate evidence for {eid}')
            seen.add(eid)
            if not is_str(e.get('reason')):
                rep.warn(f'{k}: evidence for {eid} has no reason')
            if e.get('confidence') not in CONFIDENCE:
                rep.warn(f'{k}: evidence for {eid} lacks confidence ({"/".join(CONFIDENCE)})')
            elif e['confidence'] == 'low':
                rep.warn(f'{k}: {eid} is a low-confidence prerequisite; consider a hypothesis relation instead')
            if not e.get('sources'):
                rep.warn(f'{k}: evidence for {eid} cites no source')
        for missing in sorted(deps[k] - seen):
            rep.warn(f'{k}: prerequisite {missing} has no evidence entry')
        if not row.get('sources'):
            rep.warn(f'{k}: item cites no source')
        if row.get('status') == 'deprecated':
            rep.warn(f'{k}: deprecated item still present; move it to a migration map')

    # relations
    rels = data.get('relations', [])
    if not isinstance(rels, list):
        rep.err('relations must be an array'); rels = []
    for i, rel in enumerate(rels):
        tag = f'relation[{i}]'
        if not isinstance(rel, dict):
            rep.err(f'{tag}: must be an object'); continue
        kind, status = rel.get('kind'), rel.get('status', 'confirmed')
        if kind not in REL_KINDS:
            rep.err(f'{tag}: unknown kind {kind!r} (allowed: {", ".join(REL_KINDS)})')
        if status not in REL_STATUS:
            rep.err(f'{tag}: unknown status {status!r}')
        src = rel.get('from')
        srcs = src if isinstance(src, list) else [src]
        if kind == 'or_prerequisite':
            if not isinstance(src, list) or len(src) < 2:
                rep.err(f'{tag}: or_prerequisite needs "from" as an array of 2+ ids')
        elif isinstance(src, list):
            rep.err(f'{tag}: only or_prerequisite may have an array "from"')
        bad = [s for s in srcs + [rel.get('to')] if s not in ids]
        if bad:
            rep.err(f'{tag}: refers to unknown item(s) {bad}'); continue
        if rel.get('to') in srcs:
            rep.err(f'{tag}: self-relation on {rel.get("to")}')
        if kind == 'prerequisite':
            if status == 'confirmed':
                rep.err(f'{tag}: confirmed prerequisites belong in items[].requires, not relations')
            elif src in deps[rel['to']]:
                rep.warn(f'{tag}: {src}->{rel["to"]} is {status} here but confirmed in requires')
        if status == 'hypothesis' and rel.get('confidence') not in CONFIDENCE:
            rep.warn(f'{tag}: hypothesis without confidence')
        if not is_str(rel.get('reason')):
            rep.warn(f'{tag}: no reason')
        if not rel.get('sources') and status != 'hypothesis':
            rep.warn(f'{tag}: cites no source')

    # migrations
    for i, m in enumerate(data.get('migrations', [])):
        if not isinstance(m, dict) or not is_str(m.get('from_version')) or not is_str(m.get('to_version')) \
                or not isinstance(m.get('map', {}), dict):
            rep.err(f'migrations[{i}]: needs from_version, to_version, map'); continue
        if m['to_version'] == data['version']:
            for old, new in m.get('map', {}).items():
                tgt = new.get('to') if isinstance(new, dict) else new
                if tgt is not None and tgt not in ids:
                    rep.err(f'migrations[{i}]: {old} maps to unknown item {tgt}')
    return deps, order


def cited_source_ids(data):
    out = {}
    for row in data.get('items', []):
        for s in row.get('sources', []) or []:
            out.setdefault(s, []).append(row.get('id'))
        for e in row.get('evidence', []) or []:
            for s in (e.get('sources') or []) if isinstance(e, dict) else []:
                out.setdefault(s, []).append(f'{row.get("id")}.evidence')
    for i, rel in enumerate(data.get('relations', []) or []):
        for s in (rel.get('sources') or []) if isinstance(rel, dict) else []:
            out.setdefault(s, []).append(f'relation[{i}]')
    return out


def check_sources(data, src_data, rep):
    rows = src_data.get('sources') if isinstance(src_data, dict) else None
    if not isinstance(rows, list):
        rep.err('sources.json must be {"sources": [...]}'); return
    by_id = {}
    for r in rows:
        if not isinstance(r, dict) or not is_str(r.get('id')):
            rep.err('source without id'); continue
        if r['id'] in by_id:
            rep.err(f'duplicate source id {r["id"]}')
        by_id[r['id']] = r
        if not is_str(r.get('citation')):
            rep.err(f'{r["id"]}: missing citation')
        if r.get('access') not in ACCESS:
            rep.err(f'{r["id"]}: access must be one of {", ".join(ACCESS)}')
        if not is_str(r.get('checked')):
            rep.warn(f'{r["id"]}: no checked date')
    for sid, users in sorted(cited_source_ids(data).items()):
        if sid not in by_id:
            rep.err(f'unknown source {sid} cited by {sorted(set(users))}')
        elif by_id[sid].get('access') in ('toc_only', 'unavailable'):
            ev = [u for u in users if '.evidence' in u or u.startswith('relation')]
            if ev:
                rep.warn(f'{sid} is {by_id[sid]["access"]} but used as evidence by {sorted(set(ev))}')
    unused = set(by_id) - set(cited_source_ids(data))
    if unused:
        rep.warn(f'sources never cited: {sorted(unused)}')


# ---------------------------------------------------------------- learner
def learner_states(learner, deps, rep):
    """Normalise states to {id: {'state':..., 'evidence': [...]}}."""
    raw = learner.get('states', {}) if isinstance(learner, dict) else None
    if not isinstance(raw, dict):
        raise ValueError('learner.states must be an object')
    out = {}
    for k, v in raw.items():
        if k not in deps:
            rep.err(f'learner: unknown item {k}'); continue
        rec = {'state': v, 'evidence': []} if isinstance(v, str) else v
        if not isinstance(rec, dict) or rec.get('state') not in STATES:
            rep.err(f'learner: {k} has invalid state'); continue
        ev = rec.get('evidence', [])
        if not isinstance(ev, list):
            rep.err(f'learner: {k}.evidence must be an array'); ev = []
        out[k] = {'state': rec['state'], 'evidence': ev}
    return out


def check_log(rows, deps, states, version, rep):
    ids = set()
    for n, r in enumerate(rows, 1):
        tag = f'assessment[{n}]'
        if not isinstance(r, dict) or not is_str(r.get('id')):
            rep.err(f'{tag}: missing id'); continue
        if r['id'] in ids:
            rep.err(f'{tag}: duplicate id {r["id"]}')
        ids.add(r['id'])
        if r.get('item') not in deps:
            rep.warn(f'{tag}: item {r.get("item")!r} not in current model (older version?)')
        if r.get('result') not in RESULTS:
            rep.err(f'{tag}: result must be one of {", ".join(RESULTS)}')
        for f in ('time', 'task_type', 'rationale'):
            if not is_str(r.get(f)):
                rep.warn(f'{tag}: missing {f}')
        if r.get('model_version') not in (None, version):
            pass  # historical record; kept as is
    for k, rec in (states or {}).items():
        for a in rec['evidence']:
            if a not in ids:
                rep.err(f'learner: {k} cites missing assessment {a}')
    return ids


def next_items(data, deps, order, states, rep):
    claimed = {k for k, r in states.items() if r['state'] == 'mastered'}
    for k in sorted(claimed):
        if not states[k]['evidence']:
            rep.warn(f'{k}: mastered without assessment evidence')
    supported = set()
    for k in order:
        if k in claimed and deps[k] <= supported:
            supported.add(k)
    conflicts = sorted(claimed - supported)
    return {'supported_mastered': sorted(supported), 'conflicts': conflicts,
            'reassess': sorted(set(conflicts) | {k for k, r in states.items() if r['state'] == 'review'}),
            'frontier': [k for k in order if k not in claimed and deps[k] <= supported],
            'note': 'Structural check only; mastery evidence and empirical prerequisites require separate review.'}


def enumerate_states(deps, order):
    if len(order) > 16:
        raise ValueError('state enumeration limited to 16 items; use next for larger domains')
    result = [frozenset()]
    for k in order:
        result.extend(s | {k} for s in list(result) if deps[k] <= s)
    return {'count': len(result), 'states': [sorted(s) for s in result]}


RANK = {'unknown': 0, 'learning': 1, 'review': 2, 'mastered': 3}


def migrate(data, deps, learner):
    ver, target = learner.get('model_version'), data['version']
    if ver == target:
        return learner, []
    steps = {m['from_version']: m for m in data.get('migrations', []) if isinstance(m, dict)}
    states = {k: ({'state': v, 'evidence': []} if isinstance(v, str) else dict(v))
              for k, v in learner.get('states', {}).items()}
    log, seen = [], set()
    while ver != target:
        if ver in seen or ver not in steps:
            raise ValueError(f'no migration path from {ver} to {target}; add model.migrations')
        seen.add(ver)
        m = steps[ver]
        new = {}
        for old, rec in states.items():
            spec = m.get('map', {}).get(old, old)
            to, reassess = (spec.get('to'), bool(spec.get('reassess'))) if isinstance(spec, dict) else (spec, False)
            if to is None:
                log.append(f'{ver}->{m["to_version"]}: {old} dropped (state {rec["state"]} kept in history)'); continue
            rec = dict(rec)
            if reassess and rec['state'] == 'mastered':
                rec['state'] = 'review'; log.append(f'{old}->{to}: meaning changed, mastered -> review')
            if to in new:  # merge: keep evidence, take the weaker claim
                a, b = new[to], rec
                weaker = a if RANK[a['state']] <= RANK[b['state']] else b
                if a['state'] != b['state']:
                    log.append(f'{to}: merged states {a["state"]}/{b["state"]} -> {weaker["state"]}')
                rec = {'state': weaker['state'], 'evidence': a.get('evidence', []) + b.get('evidence', [])}
            new[to] = rec
        states, ver = new, m['to_version']
    unknown = set(states) - set(deps)
    if unknown:
        raise ValueError(f'after migration, unknown ids remain: {sorted(unknown)}; extend the map')
    hist = list(learner.get('history', []))
    hist.append({'migrated_from': learner.get('model_version'), 'to': target,
                 'previous_states': learner.get('states', {}), 'log': log})
    out = {'model_version': target, 'states': states, 'history': hist}
    return out, log


# ---------------------------------------------------------------- cli
def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('command', choices=['validate', 'next', 'states', 'migrate'])
    p.add_argument('model')
    p.add_argument('learner', nargs='?')
    p.add_argument('--sources'); p.add_argument('--log'); p.add_argument('--learner', dest='learner_opt'); p.add_argument('--strict', action='store_true')
    a = p.parse_args()
    rep = Report()
    try:
        data = load(a.model)
        deps, order = check_model(data, rep)
        result = {}
        learner_path = a.learner or a.learner_opt
        if a.command == 'validate':
            if a.sources:
                check_sources(data, load(a.sources), rep)
            states = None
            if learner_path:
                learner = load(learner_path)
                if learner.get('model_version') != data['version']:
                    rep.err('learner/model version mismatch; run migrate')
                else:
                    states = learner_states(learner, deps, rep)
            if a.log:
                check_log(load_jsonl(a.log, rep), deps, states, data['version'], rep)
            result = {'valid': not rep.errors, 'items': len(deps), 'topological_order': order,
                      'note': 'Graph validity does not establish pedagogical correctness.'}
        elif a.command == 'states':
            result = enumerate_states(deps, order)
        elif a.command in ('next', 'migrate'):
            if not learner_path:
                raise ValueError(f'{a.command} requires learner.json')
            learner = load(learner_path)
            if a.command == 'migrate':
                out, log = migrate(data, deps, learner)
                learner_states(out, deps, rep)
                if rep.errors:
                    raise ValueError('; '.join(rep.errors))
                print(json.dumps(out, ensure_ascii=False, indent=2))
                for line in log:
                    print(f'migrate: {line}', file=sys.stderr)
                return 0
            if learner.get('model_version') != data['version']:
                raise ValueError('learner/model version mismatch; run: space.py migrate MODEL LEARNER')
            states = learner_states(learner, deps, rep)
            if a.log:
                check_log(load_jsonl(a.log, rep), deps, states, data['version'], rep)
            result = next_items(data, deps, order, states, rep)
        if rep.errors:
            result['errors'] = rep.errors
        if rep.warnings:
            result['warnings'] = rep.warnings
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 1 if rep.errors or (a.strict and rep.warnings) else 0
    except (ValueError, TypeError, KeyError, AttributeError, OSError, json.JSONDecodeError) as e:
        print(json.dumps({'error': str(e), 'errors': rep.errors}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
