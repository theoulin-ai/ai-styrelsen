"""Bundle the immutable sample locally. No bundling step for docs/next/."""
from pathlib import Path
import base64,json,re,hashlib
root=Path(__file__).resolve().parents[1]
src=root/'docs/next'
data=root/'example-data' if (root/'example-data').exists() else root/'docs/data'
manifest=json.loads((data/'manifest.json').read_text())
objects={'manifest.json':manifest}
for name,digest in manifest['files'].items():
    raw=(data/name).read_bytes()
    assert hashlib.sha256(raw).hexdigest()==digest
    objects[name]=json.loads(raw)
def uri(name,mime):return 'data:'+mime+';base64,'+base64.b64encode((src/name).read_bytes()).decode()
s=(src/'index.html').read_text()
s=re.sub(r'  <link rel="(manifest|apple-touch-icon|preload)".*?\n','',s)
s=s.replace('./assets/icon.svg',uri('assets/icon.svg','image/svg+xml'))
css=(src/'style.css').read_text().replace('./assets/inter.woff2',uri('assets/inter.woff2','font/woff2'))
s=s.replace('<link rel="stylesheet" href="./style.css">','<style>'+css+'</style>')
s=re.sub(r'  <script defer.*?</script>\n','',s)
js='window.PREVIEW='+json.dumps(objects,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')+';\n'
for name in ['earth','chart','ui','app']:
    js+=(src/(name+'.js')).read_text()+'\n'
assert '</script' not in js.lower()
license=(src/'assets/Inter-OFL.txt').read_text().replace('--','–')
s=s.replace('</body>','<!-- Inter OFL 1.1\n'+license+'\nNatural Earth · public domain -->\n<script>'+js+'</script>\n</body>')
(root/'AI-styrelsen.html').write_text(s)
print('Verified',len(objects)-1,'files. Standalone bytes:',len(s.encode()))
