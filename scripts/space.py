#!/usr/bin/env python3
"""Dependency-closed learning states, a restricted KST model. Standard library."""
import argparse, json, sys
from pathlib import Path

def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))

def model(data):
    if not isinstance(data, dict) or not isinstance(data.get('version'), str) or not isinstance(data.get('domain'), str):
        raise ValueError('model requires domain and version strings')
    rows=data.get('items')
    if not isinstance(rows,list) or not rows: raise ValueError('items must be a nonempty array')
    deps={}
    for row in rows:
        k=row.get('id')
        if not isinstance(k,str) or not k or k in deps: raise ValueError(f'invalid or duplicate id: {k}')
        if not all(isinstance(row.get(f),str) and row[f].strip() for f in ('title','objective')): raise ValueError(f'{k}: missing title/objective')
        req=row.get('requires',[])
        if not isinstance(req,list) or any(not isinstance(x,str) for x in req) or len(set(req))!=len(req): raise ValueError(f'{k}: invalid requires')
        deps[k]=set(req)
    for k, req in deps.items():
        if req-set(deps): raise ValueError(f'{k}: unknown prerequisites {sorted(req-set(deps))}')
    ordered=[]; remaining=set(deps); done=set()
    while remaining:
        ready=sorted(k for k in remaining if deps[k]<=done)
        if not ready: raise ValueError(f'cycle or blocked dependency: {sorted(remaining)}')
        ordered.extend(ready); done.update(ready); remaining.difference_update(ready)
    for rel in data.get('relations',[]):
        if rel.get('from') not in deps or rel.get('to') not in deps: raise ValueError('relation refers to unknown item')
    return deps,ordered

def next_items(data, deps, order, learner):
    if learner.get('model_version')!=data['version']: raise ValueError('learner/model version mismatch; migrate explicitly')
    states=learner.get('states',{})
    if not isinstance(states,dict) or set(states)-set(deps): raise ValueError('invalid learner states or unknown IDs')
    if any(v not in ('unknown','learning','mastered','review') for v in states.values()): raise ValueError('invalid learner state')
    claimed={k for k,v in states.items() if v=='mastered'}
    supported=set()
    for k in order:
        if k in claimed and deps[k]<=supported: supported.add(k)
    conflicts=sorted(claimed-supported)
    return {'supported_mastered':sorted(supported),'conflicts':conflicts,
            'reassess':sorted(set(conflicts)|{k for k,v in states.items() if v=='review'}),
            'frontier':[k for k in order if k not in claimed and deps[k]<=supported],
            'note':'Structural check only; mastery evidence and empirical prerequisites require separate review.'}

def enumerate_states(deps, order):
    if len(order)>16: raise ValueError('state enumeration limited to 16 items; use next for larger domains')
    result=[frozenset()]
    for k in order:
        result.extend(s|{k} for s in list(result) if deps[k]<=s)
    return {'count':len(result),'states':[sorted(s) for s in result]}

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('command',choices=['validate','next','states']); p.add_argument('model'); p.add_argument('learner',nargs='?'); a=p.parse_args()
    try:
        data=load(a.model); deps,order=model(data)
        if a.command=='validate': result={'valid':True,'items':len(deps),'topological_order':order,'note':'Graph validity does not establish pedagogical correctness.'}
        elif a.command=='states': result=enumerate_states(deps,order)
        else:
            if not a.learner: raise ValueError('next requires learner.json')
            result=next_items(data,deps,order,load(a.learner))
        print(json.dumps(result,ensure_ascii=False,indent=2)); return 0
    except (ValueError,TypeError,KeyError,AttributeError,OSError) as e:
        print(json.dumps({'error':str(e)},ensure_ascii=False),file=sys.stderr); return 1

if __name__=='__main__': sys.exit(main())
