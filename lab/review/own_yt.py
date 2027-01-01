import sys,json,os,requests; sys.path.insert(0,'.'); sys.path.insert(0,'scripts')
os.environ.setdefault('GITHUB_REPOSITORY','x/y')
from scripts import channel as C
tok=C.token(); U='https://youtubeanalytics.googleapis.com/v2/reports'
def q(**p):
    r=requests.get(U,timeout=40,headers={'Authorization':'Bearer '+tok},params={'ids':'channel==MINE','startDate':'2026-11-15','endDate':'2026-12-31',**p}); d=r.json()
    if r.status_code!=200: print('ERR',p.get('metrics','')[:60],str(d)[:200]); return []
    return d.get('rows') or []
Q=json.load(open('data/social_queue.json')); ids={}
for e in Q:
    y=e['posts'].get('youtube',{})
    if y.get('url'): ids[y['url'].rstrip('/').split('/')[-1].split('=')[-1]]=dict(lang=e['lang'],var=e.get('variant'),title=e['title'],at=y.get('at','')[:16],id=e['id'])
S='creatorContentType==shorts'
print('TOT',q(metrics='views,engagedViews,averageViewDuration,averageViewPercentage,likes,comments,shares,subscribersGained,subscribersLost',dimensions='creatorContentType'))
M='views,engagedViews,averageViewDuration,averageViewPercentage,likes,comments,shares,subscribersGained'
rows=[]
L=list(ids)
for i in range(0,len(L),40): rows+=q(metrics=M,dimensions='video',filters='video=='+','.join(L[i:i+40]),maxResults=200)
for r in sorted(rows,key=lambda r:-r[1]): print('OWN|'+json.dumps({**ids.get(r[0],{}),'v':r[0],'views':r[1],'eng':r[2],'avg_s':r[3],'pct':r[4],'likes':r[5],'com':r[6],'sh':r[7],'subs':r[8]},ensure_ascii=False))
for d in ('country','insightTrafficSourceType','ageGroup,gender','subscribedStatus','deviceType'):
    print('DIM',d,q(metrics='views,engagedViews,averageViewPercentage' if d not in('ageGroup,gender',) else 'viewerPercentage',dimensions=d,filters=S,sort='-views' if d=='country' else '',maxResults=12) if d!='ageGroup,gender' else q(metrics='viewerPercentage',dimensions=d))
for lang in ('ar','en'):
    v=[k for k in L if ids[k]['lang']==lang][:200]
    print('LANG',lang,len(v),'country',q(metrics='views,engagedViews,averageViewPercentage',dimensions='country',filters='video=='+','.join(v[:150]),sort='-views',maxResults=8))
    print('LANG',lang,'src',q(metrics='views,engagedViews,averageViewPercentage',dimensions='insightTrafficSourceType',filters='video=='+','.join(v[:150])))
top=[r[0] for r in sorted(rows,key=lambda r:-r[1])[:10]]
for v in top:
    a=q(metrics='audienceWatchRatio,relativeRetentionPerformance',dimensions='elapsedVideoTimeRatio',filters='video=='+v)
    print('RET',v,ids[v]['title'],[(x[0],round(x[1],2),round(x[2],2)) for x in a if round(x[0]*100)%10==1 or x[0]<.06])
