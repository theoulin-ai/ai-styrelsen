"""Static release validation. Standard library only."""
import gzip, hashlib, json, re, struct
from pathlib import Path
root = Path(__file__).resolve().parents[1]
site = root/'docs/next'
data = root/'example-data'
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
manifest = read(data/'manifest.json')
assert not (root/'docs/index.html').exists()
assert not (root/'docs/data').exists()
assert len(manifest['files'])==28
for k,digest in manifest['files'].items():
    assert sha(data/k)==digest
    obj=read(data/k)
    for name in ['snapshot_id','schema_version','data_date']:
        assert obj[name]==manifest[name]
pwa=read(site/'manifest.webmanifest')
assert pwa['scope']=='./' and pwa['display']=='standalone' and pwa['start_url'].startswith('./')
for size,name in [(180,'touch'),(192,'192'),(512,'512')]:
    raw=(site/f'assets/{name}.png').read_bytes()
    assert struct.unpack('>II',raw[16:24])==(size,size)
s=(root/'AI-styrelsen.html').read_text()
assert 'window.PREVIEW=' in s
assert 'src="./' not in s and 'href="./' not in s and 'url(./' not in s
assert not re.search(r'<script[^>]+src=',s)
assert '/*__DATA__*/' not in (site/'index.html').read_text()
initial=[site/'index.html',site/'style.css',*site.glob('*.js'),site/'manifest.webmanifest',site/'assets/icon.svg',data/'manifest.json',data/'overview.json']
raw=sum(p.stat().st_size for p in initial)
gz=sum(len(gzip.compress(p.read_bytes(),compresslevel=9,mtime=0)) for p in initial)
print('Initial',raw,'bytes /',gz,'gzip without fonts')
print('Inter', (site/'assets/inter.woff2').stat().st_size,'bytes')
assert gz<150000
print('Initial JSON',sum(p.stat().st_size for p in initial if p.suffix=='.json'),'bytes')
print('Standalone',len(s.encode()),'bytes')
print('Verified all hashes and version ids, PWA scope, icon sizes, JS and CSS embedding.')
