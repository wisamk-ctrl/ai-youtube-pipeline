import os,re,json,sys,collections,datetime as d
import requests
sys.path.insert(0,'.')
K=os.environ['FIRECRAWL_API_KEY'].strip(); H={'Authorization':'Bearer '+K}
TAG=re.compile(r'#([^\W_][\w]{1,40})')
def tally(posts):
    v,a=collections.Counter(),collections.defaultdict(set)
    for who,views,text in posts:
        for t in {x.lower() for x in TAG.findall(text or '')}: v[t]+=views; a[t].add(who)
    return [(t,n,len(a[t])) for t,n in sorted(v.items(),key=lambda x:(-len(a[x[0]]),-x[1]))[:18]]
def tool(cap,opt):
    r=requests.post('https://api.firecrawl.dev/v2/scrape',headers=H,json={'alexandria':{'provider':'scrapecreators','capability':cap,'options':opt}},timeout=90)
    j=r.json(); f=((j.get('data') or {}).get('alexandria') or [{}])[0]
    if not isinstance(f.get('data'),dict): print('   !!',cap,r.status_code,str(f.get('error') or j)[:400]); return {}
    return f['data']
Q=['Anthropic SpaceX Claude','OpenAI Codex iPhone','bank data breach dark web','الذكاء الاصطناعي كلود','تسريب بيانات بنك']
for q in Q[:5]:
    print('== TIKTOK',q)
    for cap in ('tiktok/search-videos',):
        D=tool(cap,{'query':q,'date_posted':'this-week','sort_by':'relevance','region':'AE'})
        if D: break
    P=[((x.get('aweme_info') or x).get('author',{}).get('unique_id'),((x.get('aweme_info') or x).get('statistics') or {}).get('play_count') or 0,(x.get('aweme_info') or x).get('desc')) for x in D.get('search_item_list') or D.get('aweme_list') or []]
    print(list(D)[:8],len(P),'posts',tally(P))
for q in Q[2:]:
    print('== IG REELS',q)
    for cap in ('instagram/search-reels',):
        D=tool(cap,{'query':q,'date_posted':'last-week'})
        if D: break
    P=[((x.get('owner') or x.get('user') or {}).get('username'),x.get('video_view_count') or x.get('video_play_count') or x.get('like_count') or 0,x.get('caption') if isinstance(x.get('caption'),str) else (x.get('caption') or {}).get('text')) for x in D.get('reels') or []]
    print(list(D)[:10],len(P),tally(P))
for q in Q:
    print('== LINKEDIN',q); D=tool('linkedin/search-posts',{'query':q,'date_posted':'last-week'})
    L=D.get('posts') or D.get('results') or []
    print(list(D)[:10],len(L),json.dumps(L[0],ensure_ascii=False)[:900] if L else '')
    P=[(str((x.get('author') or {}).get('name') if isinstance(x.get('author'),dict) else x.get('author')),x.get('likeCount') or x.get('like_count') or x.get('likes') or 0,json.dumps(x,ensure_ascii=False)) for x in L]; print(tally(P))
r=requests.post('https://api.firecrawl.dev/v2/search',headers=H,json={'query':'scrapecreators tiktok trending hashtags popular','sources':['alexandria'],'limit':5},timeout=60)
print([(t['provider'],t['capability'],t['description'][:160]) for t in r.json()['data']['tools']])
