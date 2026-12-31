import sys,json,shutil; sys.path.insert(0,'.')
from pathlib import Path
from pipeline.post import photos
used=set(); out=Path('lab/review/img'); out.mkdir(exist_ok=True)
for n in range(3):
    r=photos.fetch_photo('Elon Musk',Path(f'cache{n}'),avoid=used)
    if not r: print('none'); break
    f,m=r; shutil.copy(f,out/f'musk{n}{f.suffix}'); print('PHOTO|',f.name,json.dumps(m,ensure_ascii=False)[:600]); used|={str(m.get(k)) for k in ('title','page','url','id','file') if m.get(k)}
