import sys,json,base64,io,requests,concurrent.futures as cf,subprocess as sp; sys.path.insert(0,'.')
from pathlib import Path
from pydantic import BaseModel,Field
from pipeline import firecrawl,budget
class Look(BaseModel):
    person:str=Field(description="first frame: a real person's face clearly visible / real person small or partly / ai-generated or cartoon person / no person")
    who:str=Field(description="who carries the video across the four frames: one person to camera / tv anchor or reporter / guest clip / voice over footage / text cards / ai avatar / unclear")
    first_frame:str=Field(description="what fills the very first frame, max 18 words")
    text:str=Field(description="large text in the first frame, translated to English if needed; 'none'")
    template:bool=Field(description="does it look like an automated news template, slideshow or title card (fixed bands, logo bar, stock background)?")
    full:bool=Field(description="does one picture fill the whole vertical screen in the first frame, rather than a small video between bands?")
    title_hook:str=Field(description="the title: threat / surprise or strange fact / conflict / benefit to the viewer / question / plain news line / roundup of several stories / other")
    curious:str=Field(description="what makes a stranger stay or swipe, max 18 words, only from what is visible")
P=json.load(open('lab/review/pick_yt.json')); o=Path('lab/review/sheet'); o.mkdir(exist_ok=True)
T={}
def go(x):
    fr=[]
    for k in('frame0','hq1','hq2','hq3'):
        r=requests.get(f"https://i.ytimg.com/vi/{x['id']}/{k}.jpg",timeout=30)
        if r.ok: (o/f"{x['id']}.{k}.jpg").write_bytes(r.content); fr.append((k,base64.b64encode(r.content).decode()))
    m=budget.anthropic_client(max_retries=2,timeout=120).messages.parse(model='claude-sonnet-5-5',max_tokens=8000,output_format=Look,system='You study why people stay on or swipe away YouTube Shorts. Describe only what is visible. Never guess.',messages=[{'role':'user','content':[{'type':'text','text':f"Title: {x.get('title') or '(ours)'}\nStills: first frame, then about 25%, 50% and 75% through."}]+[{'type':'image','source':{'type':'base64','media_type':'image/jpeg','data':b}} for _,b in fr]}]).parsed_output
    return {**x,'n':len(fr),**m.model_dump()}
def safe(x):
    try: return go(x)
    except Exception as e: return {**x,'err':str(e)[:200]}
with cf.ThreadPoolExecutor(6) as ex:
    for r in ex.map(safe,P): print('LOOK|'+json.dumps(r,ensure_ascii=False),flush=True)
L=[o/f"{x['id']}.frame0.jpg" for x in P]
for g in range(0,len(L),15):
    ins=[]; 
    for l in L[g:g+15]: ins+=['-i',str(l)] if l.exists() else ['-f','lavfi','-i','color=black:s=160x284']
    n=len(L[g:g+15]); f=';'.join(f'[{i}]scale=150:266:force_original_aspect_ratio=decrease,pad=150:266:(ow-iw)/2:(oh-ih)/2,setsar=1[a{i}]' for i in range(n))+';'+''.join(f'[a{i}]' for i in range(n))+f'hstack={n}'
    print('SHEET',sp.run(['ffmpeg','-v','error','-y',*sum([],ins),'-filter_complex',f,'-frames:v','1',str(o/f's{g//15}.png')],capture_output=True,text=True).stderr[:200])
for l in o.glob('*.jpg'): l.unlink()
