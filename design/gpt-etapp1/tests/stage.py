"""Create a NEW throw-away directory for a local review. Never edits a repository."""
import shutil
import sys
from pathlib import Path
src = Path(__file__).resolve().parents[1]
dst = Path(sys.argv[1]).resolve()
if dst.exists():
    raise SystemExit("Välj en ny, tom sökväg för testet.")
dst.mkdir(parents=True)
shutil.copytree(src/'docs/next',dst/'next')
shutil.copytree(src/'example-data',dst/'data')
shutil.copy2(src/'AI-styrelsen.html',dst/'preview.html')
for file in ('gallery.html','test.html','performance.html'):
    shutil.copy2(src/'tests'/file,dst/('index.html' if file=='gallery.html' else file))
print("Testkopia",dst)
