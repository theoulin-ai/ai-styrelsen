"""Portable, inert-data HTML for visual approval. No build on GitHub Pages."""
import re, json,base64,hashlib
from pathlib import Path
root=Path(__file__).resolve().parents[1]
src=root/'docs/next'; data=root/'example-data'
manifest=json.loads((data/'manifest.json').read_text())
items={'manifest.json':manifest}
for n,sha in manifest['files'].items():
    raw=(data/n).read_bytes()
    assert hashlib.sha256(raw).hexdigest()==sha
    items[n]=json.loads(raw)
def uri(name,mime):return 'data:'+mime+';base64,'+base64.b64encode((src/name).read_bytes()).decode()
s=(src/'index.html').read_text()
s=re.sub(r'  <link rel="(manifest|apple-touch-icon|preload)".*?\n','',s)
s=s.replace('./assets/icon.svg',uri('assets/icon.svg','image/svg+xml'))
for name in ['style','atlas']:
    css=(src/(name+'.css')).read_text().replace('./assets/inter.woff2',uri('assets/inter.woff2','font/woff2'))
    s=s.replace('<link rel="stylesheet" href="./'+name+'.css">','<style>'+css+'</style>')
s=re.sub(r'  <script defer.*?</script>\n','',s)
js='window.PREVIEW='+json.dumps(items,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')+';\n'
for name in ['earth','chart','ui','portraits','atlas','app']:
    js+=(src/(name+'.js')).read_text()+'\n'
assert '</script' not in js.lower()
license=(src/'assets/Inter-OFL.txt').read_text().replace('--','–')
s=s.replace('</body>','<!-- Inter OFL 1.1\n'+license+'\nNatural Earth · public domain -->\n<script>'+js+'</script>\n</body>')
(root/'AI-styrelsen-2-3.html').write_text(s)
print('Verified',len(items)-1,'files. Standalone bytes:',len(s.encode()))
