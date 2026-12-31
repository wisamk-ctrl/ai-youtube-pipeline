import sys,json,subprocess as sp,re,base64,os,traceback,concurrent.futures as cf,requests
sys.path.insert(0,'.')
from pathlib import Path
from pydantic import BaseModel,Field
from pipeline import firecrawl,budget
from faster_whisper import WhisperModel
W=WhisperModel('small',device='cpu',compute_type='int8',cpu_threads=4)
P=json.load(open('lab/review/pick_ig.json')); import threading; LOCK=threading.Lock(); D=Path('vid'); D.mkdir(exist_ok=True)
H={'User-Agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130 Safari/537.36','Referer':'https://www.instagram.com/'}
class Look(BaseModel):
    speaker:str=Field(description="who carries it: real person to camera / tv anchor / tv clip of a guest / ai avatar or digital presenter / voice over footage / text only")
    first_frame:str=Field(description="what a viewer sees in the very first frame, max 20 words")
    text_on_screen:str=Field(description="exact large text in the first 3 seconds (translate to English in brackets if not English); 'none' if none")
    text_size:str=Field(description="none / small / medium / huge")
    captions:str=Field(description="none / word by word / short lines / long lines; and position")
    first_line:str=Field(description="first spoken sentence, with English translation if needed")
    hook:str=Field(description="threat or fear / surprise or strange fact / personal benefit / question / conflict or accusation / demo or wow visual / plain news statement / story / other")
    you:bool=Field(description="does the opening make it about the viewer (your phone, your job, your money)?")
    register_:str=Field(description="casual talk / presenter news voice / formal")
    motion:str=Field(description="static / slow / lively, over the first 6 seconds")
    looks_like:str=Field(description="native phone video / tv news / slick template or slideshow / ai generated / screen recording")
    why:str=Field(description="the one thing in the opening most likely to keep or lose a viewer, max 25 words, concrete")
def sh(*a): return sp.run(a,capture_output=True,text=True)
def get(x):
    f=D/f"{re.sub(r'[^A-Za-z0-9-]','_',x['id'])}.mp4"
    import time,threading
    with LOCK:
        d=None
        for k in range(4):
            d=firecrawl.tool('scrapecreators','instagram/post',{'url':f"https://www.instagram.com/reel/{x['id']}/"})
            if d: break
            time.sleep(20)
        time.sleep(1)
    m=((d or {}).get('data') or d or {}); m=m.get('xdt_shortcode_media') or m
    u=m.get('video_url'); urls=[u] if u else []
    o=m.get('owner') or {}; x['fol']=(o.get('edge_followed_by') or {}).get('count') or x.get('fol')
    x['plays_now']=m.get('video_play_count'); x['views_now']=m.get('video_view_count'); x['paid']=m.get('is_paid_partnership')
    if not u: return None,'no url '+str(list(m))[:200]
    for u in urls:
        try:
            r=requests.get(u,headers=H,timeout=60)
            if r.ok and len(r.content)>50000: f.write_bytes(r.content); return f,''
        except Exception as e: pass
    return None,f'download refused ({len(urls)} urls)'
def look(x):
    f,why=get(x)
    if not f: return {**x,'err':why}
    dur=float(sh('ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(f)).stdout.strip() or 0)
    def cuts(t): return len(re.findall('pts_time',sp.run(['ffmpeg','-hide_banner','-t',str(t),'-i',str(f),'-vf',"scale=240:-2,select='gt(scene,0.22)',showinfo",'-an','-f','null','-'],capture_output=True,text=True).stderr))
    fr=[]
    for t in (0,.7,1.5,3,6):
        o=f.with_suffix(f'.{t}.jpg'); sh('ffmpeg','-v','error','-y','-ss',str(t),'-i',str(f),'-frames:v','1','-vf','scale=360:-2',str(o))
        if o.exists(): fr.append(base64.b64encode(o.read_bytes()).decode())
    a=f.with_suffix('.wav'); sh('ffmpeg','-v','error','-y','-t','25','-i',str(f),'-ac','1','-ar','16000',str(a))
    seg=[]
    if a.exists():
        s,_=W.transcribe(str(a),language=None if x.get('lang')!='ar' else 'ar',beam_size=1,word_timestamps=True); seg=[(w.start,w.word) for g in s for w in (g.words or [])]
    txt=''.join(w for _,w in seg).strip(); first=seg[0][0] if seg else None; wpm=round(len(seg)/max(1,(seg[-1][0]-seg[0][0]))*60) if len(seg)>8 else None
    c=budget.anthropic_client(max_retries=2,timeout=120)
    m=c.messages.parse(model='claude-sonnet-5-5',max_tokens=8000,output_format=Look,system='You study why short news and tech videos on Instagram Reels hold viewers. Describe only what is visible or in the transcript. Never guess.',messages=[{'role':'user','content':[{'type':'text','text':f'Frames at 0, 0.7, 1.5, 3 and 6 seconds, then the start of the speech (machine transcript):\n{txt[:700]}'}]+[{'type':'image','source':{'type':'base64','media_type':'image/jpeg','data':b}} for b in fr]}]).parsed_output
    return {**x,'dur':round(dur),'cuts6':cuts(6),'cutsall':cuts(9999),'first_word':first,'wpm':wpm,'say':txt[:260],**m.model_dump()}
def safe(x):
    try: return look(x)
    except Exception as e: return {**x,'err':type(e).__name__+' '+str(e)[:200]}
with cf.ThreadPoolExecutor(6) as ex:
    for r in ex.map(safe,P['own']+P['sel']): r.pop('url',None); print('LOOK|'+json.dumps(r,ensure_ascii=False),flush=True)
from pipeline import usage

import shutil
o=Path('lab/review/sheet'); shutil.rmtree(o,ignore_errors=True); o.mkdir(parents=True)
for i,x in enumerate(P['own']+P['sel']):
    f=D/f"{re.sub(r'[^A-Za-z0-9-]','_',x['id'])}.mp4"
    if f.exists(): sh('ffmpeg','-v','error','-y','-t','6','-i',str(f),'-vf','fps=1/1.5,scale=150:266:force_original_aspect_ratio=decrease,pad=150:266:(ow-iw)/2:(oh-ih)/2,tile=4x1','-frames:v','1',str(o/f'{i:02d}.jpg'))
L=sorted(o.glob('*.jpg')); print('SHEETS',len(L),[l.stem for l in L])
from PIL import Image
for g in range(0,len(L),12):
    S=Image.new('RGB',(600*3,266*4)); [S.paste(Image.open(l),(600*(k%3),266*(k//3))) for k,l in enumerate(L[g:g+12])]; S.save(o/f'all{g//12}.jpg',quality=80)
for l in L: l.unlink()
