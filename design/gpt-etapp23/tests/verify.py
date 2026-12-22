"""Run with Python 3.10+ and assertions enabled. Network-free delivery and provenance checks."""
import json, re, hashlib, gzip, sys, shutil, subprocess
from pathlib import Path
assert __debug__
root=Path(__file__).resolve().parents[1]
src=root/'docs/next'; data=root/'example-data'
read=lambda p: json.loads(p.read_bytes())
m=read(data/'manifest.json')
assert m['fixture'] and m['source_commit']=='838768ae2cb42cdae7e6ee8b7fade066eccef888'
assert set(m['files'])=={p.relative_to(data).as_posix() for p in data.rglob('*.json') if p.name!='manifest.json'}
parts={}
for path,hash in m['files'].items():
    raw=(data/path).read_bytes()
    assert hashlib.sha256(raw).hexdigest()==hash,path
    parts[path]=item=json.loads(raw)
    assert all(item[k]==m[k] for k in ['snapshot_id','schema_version','data_date'])
print(len(parts),'files with verified hash and matching version')
board=parts['board.json']['meetings']
ds=parts['decisions.json']['items']
tx={t['trade_id']:t for t in parts['trades.json']['trades']}
assert len({d['id'] for d in ds})==len(ds)==24
assert set(tx)=={d['trade_id'] for d in ds if d['action']!='hold'}
assert sum(bool(d.get('outcome')) for d in ds)==21
assert len(tx)==22 and len(board)==15
assert {d['id'] for d in ds}=={i for d in board for i in d['decisions']}
assert len({i['date'] for i in board})==len(board)
assert [i['date'] for i in board]==sorted(i['date'] for i in board)
assert sum(1 for i in board if i['has_scout'])==1
for d in ds:
    if d['action']=='hold':
        assert not d.get('trade_id') and not d.get('outcome')
        continue
    t=tx[d['trade_id']]
    assert d['ticker']==t['ticker'] and d['reason']==t['reason'] and d['action']==t['side']
    if d.get('outcome'):
        o=d['outcome']
        assert o['datum']==t['date'] and o['ticker']==t['ticker'] and o['affär']=={'buy':'köp','sell':'sälj'}[t['side']]
    else:
        assert t['ticker']=='CBSH' and t['date']=='2026-12-21' and t['date']>m['data_date']
n=0
for meeting in board:
    full=parts['meetings/'+meeting['date']+'.json']
    assert full['meeting']==meeting
    assert bool(full.get('scout'))==meeting['has_scout']
    n+=len(full['notes'])
assert n==633
print(len(board),'meetings,',n,'analyses,',len(ds),'decisions,',len(tx),'trades, 21 outcomes, CBSH withheld')
if len(sys.argv)>1:
    pinned=Path(sys.argv[1])
    d=read(pinned/'state/sida.json')
    for day in board:
        assert (pinned/'reports'/(day['date']+'.md')).is_file()
        assert (pinned/'logs'/(day['date']+'.json')).is_file()
    for f in re.findall(r"file:\s*'(src/[^']+)'",(src/'atlas.js').read_text(encoding='utf-8')):
        assert (pinned/f).is_file(),f
    for path in read(pinned/'docs/data/manifest.json')['files']:
        assert (data/path).read_bytes()==(pinned/'docs/data'/path).read_bytes()
    for i in ds:
        if i.get('outcome'):
            assert len([x for x in d['facit']['affärer'] if all(x[k]==v for k,v in i['outcome'].items())])==1
    print('Public source files, raw outcomes and references verified')
e=parts['experiment.json']
assert e['status']=='unavailable' and all(e[key] is None for key in ('period','manager','reviewer','disagreements','forecasts','reservations','series'))
for js in sorted(src.glob('*.js')):
    if shutil.which('node'):subprocess.run(['node','--check',str(js)],check=True)
pw=read(src/'manifest.webmanifest')
assert pw['scope']==pw['id']=='./' and pw['start_url']=='./#/styrelsen'
for icon in pw['icons']:assert (src/icon['src']).is_file()
assert not (root/'docs/index.html').exists() and not (root/'docs/data').exists()
preview=(root/'AI-styrelsen-2-3.html').read_text(encoding='utf-8')
assert '<script defer' not in preview and not re.search(r'<link[^>]*href="\./',preview)
assert 'url(./assets/' not in preview and preview.count('<script>window.PREVIEW=')==1
blob=preview.split('<script>window.PREVIEW=',1)[1].split(';\n',1)[0]
assert json.loads(blob)==dict(parts,**{'manifest.json':m})
assert not re.search(r'(?i)sk-(?:ant-|proj-)?[a-z0-9_-]{32,}|github_pat_\w{20,}|ghp_\w{30,}|BEGIN [A-Z ]*PRIVATE KEY|GTM-[a-zA-Z0-9]{6,}',preview)
assert not re.search(r'<(?:script|iframe|img|link)\b[^>]{0,300}(?:src|href)=["\x27]https?:',preview,re.I)
app=[*src.glob('*.js'),*src.glob('*.css'),src/'index.html']
first=app+[data/f for f in ['manifest.json','overview.json']]
def size(files):return sum(len(gzip.compress(f.read_bytes(),compresslevel=9,mtime=0)) for f in files)
meet=[data/'board.json',data/'decisions.json',data/'meetings'/('2026-12-19.json')]
print('Gzip bytes excluding font, icons and HTTP overhead. Overview:',size(first),'latest board:',size(first+meet))
print('Gzip split. HTML JS CSS:',size(app),'base JSON:',size(first[len(app):]),'board JSON:',size(meet))
assert size(first+meet)<150000
print('PASS')

