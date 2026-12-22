"""Assemble the static delivery in a new, empty work directory only. No deployment."""
import argparse, shutil
from pathlib import Path
src=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('destination',type=Path)
parser.add_argument('--isolated',action='store_true',help='Use a nested preview data directory. Copy only next/ to the preview.')
args=parser.parse_args()
base=args.destination.resolve()
if base.exists() or base.is_relative_to(src/'docs') or base.is_relative_to(src/'example-data'):
    parser.error('Välj en ny, separat katalog utanför docs och example-data.')
base.mkdir(parents=True)
web=base/'next'
shutil.copytree(src/'docs/next',web)
shutil.copytree(src/'example-data',web/'data' if args.isolated else base/'data')
if args.isolated:
    path=web/'index.html'
    text=path.read_text(encoding='utf-8')
    path.write_text(text.replace('<head>', '<head>\n  <meta name="preview-data" content="./data/">',1),encoding='utf-8')
else:
    for name in ['test.html','performance.html']:
        shutil.copyfile(src/'tests'/name,base/name)
    shutil.copyfile(src/'AI-styrelsen-2-3.html',base/'preview.html')
print('Förhandsvisning i',web)

