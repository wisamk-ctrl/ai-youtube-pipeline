import sys,json,re,requests,concurrent.futures as cf; sys.path.insert(0,'.')
from pipeline.google_auth import client
y=client('youtube')
J=[('en',q,'viewCount') for q in('AI news','artificial intelligence','ChatGPT','tech news','cybersecurity hack','Claude AI')]+[('ar',q,'viewCount') for q in('الذكاء الاصطناعي','اخبار الذكاء الاصطناعي','شات جي بي تي','اخبار التقنية','اختراق','تكنولوجيا')]+[('en','AI news today','date'),('ar','اخبار الذكاء الاصطناعي اليوم','date'),('en','AI agents OpenAI wedding','relevance'),('ar','رئيس الذكاء الاصطناعي ميتا البشر اغبياء','relevance')]
V={}
for lang,q,o in J:
    try: d=y.search().list(part='snippet',q=q,type='video',videoDuration='short',order=o,publishedAfter='2026-12-02T00:00:00Z',relevanceLanguage=lang,regionCode='AE',maxResults=50).execute()
    except Exception as e: print('ERR',q,str(e)[:200]); continue
    print('Q',lang,q,o,len(d.get('items',[])))
    for x in d.get('items',[]): V.setdefault(x['id']['videoId'],dict(lang=lang,q=q,o=o))
L=list(V)
for i in range(0,len(L),50):
    for x in y.videos().list(part='snippet,statistics,contentDetails,status',id=','.join(L[i:i+50])).execute()['items']:
        m=re.match(r'PT(?:(\d+)M)?(?:(\d+)S)?$',x['contentDetails']['duration']); s=x['statistics']; n=x['snippet']
        V[x['id']].update(id=x['id'],dur=int(m[1] or 0)*60+int(m[2] or 0) if m else 999,views=int(s.get('viewCount',0)),likes=int(s.get('likeCount',0)),com=int(s.get('commentCount',0)),title=n['title'],ch=n['channelId'],who=n['channelTitle'],at=n['publishedAt'][:10],al=n.get('defaultAudioLanguage'),syn=x.get('status',{}).get('containsSyntheticMedia'))
V={k:v for k,v in V.items() if v.get('dur',999)<=180}
C=list({v['ch'] for v in V.values()}); S={}
for i in range(0,len(C),50):
    for c in y.channels().list(part='statistics',id=','.join(C[i:i+50])).execute()['items']: S[c['id']]=(int(c['statistics'].get('subscriberCount',0)),int(c['statistics'].get('videoCount',0)))
def vert(i): return requests.head(f'https://i.ytimg.com/vi/{i}/oar2.jpg',timeout=20).status_code==200
with cf.ThreadPoolExecutor(12) as ex: K=dict(zip(V,ex.map(vert,V)))
print('N',len(V),'vertical',sum(K.values()))
for v in sorted(V.values(),key=lambda v:-v['views']):
    if K[v['id']]: v['subs'],v['vids']=S.get(v['ch'],(None,None)); print('ROW|'+json.dumps(v,ensure_ascii=False))
