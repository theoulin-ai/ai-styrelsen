"""One-off, read-only curation of the pinned public snapshot for visual QA.
No portfolio calculations and no network calls. Does not write into the repository.
Usage: python3 tests/fixture.py PATH_TO_EXTRACTED_COMMIT NEW_OUTPUT_DIRECTORY
"""
from pathlib import Path
import sys,json,hashlib,shutil,re
ROOT=Path(sys.argv[1]).resolve()
DST=Path(sys.argv[2]).resolve()
assert not DST.is_relative_to(ROOT)
DST.mkdir(parents=True,exist_ok=True)
assert not list(DST.iterdir()), 'Use a new empty directory'
def get(f):return json.loads((ROOT/f).read_bytes())
def digest(b):return hashlib.sha256(b).hexdigest()
M=get('docs/data/manifest.json')
assert M['snapshot_id']=='2026-12-18-1032c94ce7d5dcbb'
head={k:M[k] for k in ('schema_version','snapshot_id','data_date')}
M.update(fixture=True,source_commit='838768ae2cb42cdae7e6ee8b7fade066eccef888')
for f,h in M['files'].items():
    b=(ROOT/'docs/data'/f).read_bytes()
    assert digest(b)==h
    (DST/f).parent.mkdir(exist_ok=True,parents=True)
    (DST/f).write_bytes(b)
def emit(f,d):
    assert not set(d).intersection(head)
    b=json.dumps({**head,**d},ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
    (DST/f).parent.mkdir(parents=True,exist_ok=True)
    (DST/f).write_bytes(b)
    M['files'][f]=digest(b)
s=get('state/sida.json')
p=get('state/portfolio.json')
meetings=get('state/meetings.json')
trades=get('docs/data/trades.json')['trades']
facit=s['facit']
items=[]
index=[]
for n,row in enumerate(meetings,1):
    day=row['date']
    assert re.fullmatch(r'2026-12-\d\d',day)
    log=get('logs/'+day+'.json')
    assert log['date']==day and log['data_date']==row['data_date']
    raw=log['minutes']
    models={}
    for call in log.get('calls',[]):
        k=call['roll']
        if k not in ['spanare','analyst','sentiment','bull','bear','risk','chair']:continue
        if k in models:assert call['modell']==models[k]
        models[k]=call['modell']
    notes=[[k,v.get('signal'),v['text']] for k,v in raw['analyst'].items() if isinstance(v,dict) and v.get('text')]
    mt={'number':n,'date':day,'market_date':row['data_date'],'cost':row.get('cost'),'models':models,
        'type':row.get('möte',{}).get('typ'),'has_scout':bool(row.get('spanare'))}
    refs=[]
    for d in [x for x in s['decisions'] if x['date']==day]:
        # Projection keys for this snapshot, not permanent ids.
        key=day+'-'+str(len(refs)+1)
        tk=d['ticker']
        r={**d,'id':key,'number':n,'name':s['names'].get(tk)}
        matches=[t for t in trades if t['ticker']==tk and t['reason']==d['reason'] and
                t['side']==d['action'] and d['status'].startswith('fylld '+t['date']+' '+t['time'])]
        assert len(matches)==(0 if d['action']=='hold' else 1)
        if matches:
            t=matches[0]
            r['trade_id']=t['trade_id']
            outcome=[x for x in facit['affärer'] if x['ticker']==tk and x['datum']==t['date'] and
               x['affär']=={'buy':'köp','sell':'sälj'}[t['side']] and x['skäl']==d['reason'][:220]]
            assert len(outcome)<=1
            if outcome:
                r['outcome']={k:x for k,x in outcome[0].items() if k not in ('skäl','modeller_vid_köp')}
        refs.append(key)
        items.append(r)
    mt['decisions']=refs
    index.append(mt)
    tickers=[r['ticker'] for r in items if r['id'] in refs and r['ticker']]
    th={}
    for ticker in tickers:
        before=(log.get('memory_before',{}).get('investeringsteser') or {}).get(ticker)
        now=(raw['chair'].get('theses') or {}).get(ticker)
        th[ticker]={'before':before,'at_meeting':now}
    emit('meetings/'+day+'.json',dict(meeting=mt,notes=notes,counts=row['analyst']['counts'],
        sentiment=row['sentiment'],bull=row['bull'],bear=row['bear'],risk=row['risk'],chair=row['chair'],
        scout=row.get('spanare'),stances=raw.get('spanarens_förslag'),rejected=row['rejected'],theses=th))
assert len(items)==len(s['decisions'])==24
assert len(set(i['trade_id'] for i in items if 'trade_id' in i))==len(trades)==22
assert sum('outcome' in i for i in items)==len(facit['affärer'])==21
emit('board.json',dict(meetings=index,revision_date=s['audit']['date'],stage=s['tier']['name']))
emit('decisions.json',dict(items=items,reliability=facit['tillförlitlighet']))
rv=get('logs/2026-12-20-revisor.json')['usage']
emit('memory.json',dict(lessons=s['lessons'],book=p['lesson_book'],history=p['lesson_book_history'],
    archive=p['lesson_archive'],audits=p['audits'],themes=s['themes'],qa=s['qa'],
    reviewer=next(iter(rv)) if len(rv)==1 else None))
emit('system.json',dict(tier=s['tier'],rules=s['rules'],policy=s['policy'],policies=s['policy_history'],vakt=s['vakt'],
    costs=p['cost_log'],universe=s['meta']['universe_n'],candidates=s['meta']['cand_n']))
# No experiment export in this snapshot: null is distinct from a measured zero.
emit('experiment.json',dict(status='unavailable',period=None,manager=None,reviewer=None,disagreements=None,
                            forecasts=None,reservations=None,series=None))
(DST/'manifest.json').write_text(json.dumps(M,ensure_ascii=False,separators=(',',':')))
print(len(index),'meetings,',len(items),'decisions,',len(trades),'fills,',len(facit['affärer']),'matched outcomes.')

