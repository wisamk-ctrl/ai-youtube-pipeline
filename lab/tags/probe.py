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
for q in ('tiktok search videos by keyword','instagram reels search by keyword'):
    r=requests.post('https://api.firecrawl.dev/v2/search',headers=H,json={'query':q,'sources':['alexandria'],'limit':6},timeout=60)
    print('FIND',q,r.status_code); print(json.dumps((r.json().get('data') or {}).get('tools') or r.json())[:5000])
r=requests.get('https://api.firecrawl.dev/v2/team/credit-usage',headers=H,timeout=30); print('CREDITS',r.text[:300])
Q=['Anthropic SpaceX Claude','OpenAI Codex iPhone','bank data breach dark web','الذكاء الاصطناعي كلود','تسريب بيانات بنك']
for q in Q[:5]:
    print('== TIKTOK',q)
    for cap in ('tiktok/search-keyword','tiktok/keyword-search','tiktok/search/keyword'):
        D=tool(cap,{'query':q,'date_posted':'this-week','sort_by':'relevance','region':'AE'})
        if D: break
    P=[((x.get('aweme_info') or x).get('author',{}).get('unique_id'),((x.get('aweme_info') or x).get('statistics') or {}).get('play_count') or 0,(x.get('aweme_info') or x).get('desc')) for x in D.get('search_item_list') or D.get('aweme_list') or []]
    print(len(P),'posts',tally(P))
for q in Q[:2]:
    print('== IG REELS',q)
    for cap in ('instagram/reels-search','instagram/search-reels','instagram/reels/search'):
        D=tool(cap,{'query':q,'date_posted':'last-week'})
        if D: break
    P=[((x.get('owner') or x.get('user') or {}).get('username'),x.get('video_view_count') or x.get('video_play_count') or x.get('like_count') or 0,x.get('caption') if isinstance(x.get('caption'),str) else (x.get('caption') or {}).get('text')) for x in D.get('reels') or []]
    print(list(D)[:10],len(P),tally(P))
from pipeline.google_auth import client
yt=client('youtube'); after=(d.datetime.now(d.timezone.utc)-d.timedelta(days=7)).strftime('%Y-%m-%dT%H:%M:%SZ')
for q in Q:
    print('== YOUTUBE',q)
    try:
        ids=[i['id']['videoId'] for i in yt.search().list(part='id',q=q,type='video',order='relevance',publishedAfter=after,maxResults=50,regionCode='AE').execute()['items']]
        V=yt.videos().list(part='snippet,statistics',id=','.join(ids)).execute()['items']
        print(len(V),tally([(x['snippet']['channelId'],int(x['statistics'].get('viewCount',0)),x['snippet']['title']+' '+x['snippet']['description']) for x in V]))
    except Exception as e: print('   !!',str(e)[:300])
t=os.environ.get('INSTAGRAM_GRAPH_TOKEN','')
r=requests.get('https://graph.facebook.com/v23.0/ig_hashtag_search',params={'user_id':'17841465579773696','q':'anthropic','access_token':t},timeout=30); print('IG GRAPH',r.status_code,r.text[:300].replace(t,'***') if t else 'no token')
