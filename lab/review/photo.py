import requests,re
from pathlib import Path
out=Path('lab/review/img'); out.mkdir(exist_ok=True); H={'User-Agent':'news-show-photo-check/1.0'}
n=0
for q in ('"Elon Musk" 2025 OR 2026 portrait','intitle:"Elon Musk"'):
    d=requests.get('https://commons.wikimedia.org/w/api.php',headers=H,timeout=30,params={'action':'query','format':'json','generator':'search','gsrnamespace':6,'gsrlimit':30,'gsrsearch':q+' filetype:bitmap','prop':'imageinfo','iiprop':'url|size|extmetadata','iiurlwidth':1280}).json()
    for p in sorted((d.get('query') or {}).get('pages',{}).values(),key=lambda p:p.get('index',0)):
        i=p['imageinfo'][0]; m=i['extmetadata']; g=lambda k: re.sub('<[^>]+>','',str((m.get(k) or {}).get('value','')))[:70]
        lic=g('LicenseShortName'); 
        if i['width']<1100 or not re.search(r'CC BY|CC0|Public domain',lic): continue
        print('CAND|',n,p['title'],i['width'],i['height'],lic,'|',g('Artist'),'|',g('DateTimeOriginal'))
        if n<12:
            r=requests.get(i['thumburl'],headers=H,timeout=40)
            if r.ok: (out/f'm{n}.jpg').write_bytes(r.content)
        n+=1
