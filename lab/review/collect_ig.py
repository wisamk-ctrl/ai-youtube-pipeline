import sys,json,os,concurrent.futures as cf,requests
sys.path.insert(0,'.')
from pipeline import firecrawl
Q=[('en',q) for q in ('AI news','artificial intelligence','ChatGPT','tech news','cybersecurity hack','AI Dubai','Claude AI')]+\
  [('ar',q) for q in ('اخبار الذكاء الاصطناعي','الذكاء الاصطناعي','اخبار التقنية','اختراق','شات جي بي تي','تقنية السعودية','تكنولوجيا')]
def one(a):
    (lang,q),pg=a
    D=firecrawl.tool('scrapecreators','instagram/search-reels',{'query':q,'date_posted':'last-month',**({'page':pg} if pg>1 else {})}) or {}
    return lang,q,D
V={}; first=True
with cf.ThreadPoolExecutor(5) as ex:
    for lang,q,D in ex.map(one,[(q,p) for q in Q for p in (1,2)]):
        L=D.get('reels') or []
        if first and L: print('SAMPLE',json.dumps(L[0],ensure_ascii=False)[:2500]); first=False
        print('Q',lang,q,len(L),{k:v for k,v in D.items() if k!='reels'} if len(str(D))<9000 else list(D))
        for x in L:
            i=x.get('shortcode') or x.get('code'); c=x.get('caption'); c=c if isinstance(c,str) else (c or {}).get('text') or ''
            w=x.get('owner') or x.get('user') or {}
            if i in V: V[i]['q'].append(q); continue
            V[i]=dict(id=i,lang=lang,q=[q],who=w.get('username'),fol=w.get('follower_count') or (w.get('edge_followed_by') or {}).get('count'),views=x.get('video_view_count') or 0,plays=x.get('video_play_count') or 0,likes=x.get('like_count') or 0,com=x.get('comment_count') or 0,dur=round(x.get('video_duration') or 0),t=str(x.get('taken_at'))[:19],desc=c,url=x.get('video_url'),ver=w.get('is_verified'))
print('N',len(V))
for v in sorted(V.values(),key=lambda v:-max(v['views'],v['plays'])): print('ROW|'+json.dumps({k:(x if k!='desc' else x[:260].replace('\n',' ')) for k,x in v.items() if k!='url'}|{'u':bool(v['url'])},ensure_ascii=False))
# our own figures from Instagram's API
import re
for name,base in (('INSTAGRAM_TOKEN','https://graph.instagram.com'),('INSTAGRAM_GRAPH_TOKEN','https://graph.facebook.com')):
    tok=os.environ.get(name,'')
    if not tok: print('API',name,'not set'); continue
    def g(path,**p):
        r=requests.get(f'{base}/v23.0/{path}',params={**p,'access_token':tok},timeout=60)
        t=r.text.replace(tok,'***'); 
        try: return r.status_code,json.loads(t)
        except Exception: return r.status_code,t[:200]
    me='me'
    if 'facebook' in base:
        s,d=g('me/accounts',fields='instagram_business_account'); print('API pages',s,str(d)[:300]); 
        try: me=next(x['instagram_business_account']['id'] for x in d['data'] if x.get('instagram_business_account'))
        except Exception: continue
    print('API me',name,*g(me,fields='username,followers_count,follows_count,media_count,biography,account_type' if me=='me' else 'username,followers_count,follows_count,media_count,biography,website'))
    for m in ('reach','views','profile_views','follows_and_unfollows','accounts_engaged'):
        print('ACC',m,str(g(f'{me}/insights',metric=m,period='day',metric_type='total_value',**({'breakdown':'follow_type'} if m in('reach','views','follows_and_unfollows') else {})))[:500])
    s,d=g(f'{me}/media',fields='id,shortcode,caption,media_product_type,timestamp,like_count,comments_count',limit=100); print('MEDIA',s,str(d)[:200] if s!=200 else len(d['data']))
    if s!=200: continue
    ok=False
    for x in d['data']:
        if x.get('media_product_type')!='REELS': print('OTHER',x.get('media_product_type'),x.get('timestamp')); continue
        s,i=g(x['id']+'/insights',metric='views,reach,saved,shares,total_interactions,ig_reels_avg_watch_time,ig_reels_video_view_total_time')
        if s!=200: print('INS',s,str(i)[:300]); break
        ok=True; print('OWN|'+json.dumps({'id':x['shortcode'],'t':x['timestamp'][:16],'likes':x.get('like_count'),'com':x.get('comments_count'),'cap':(x.get('caption') or '')[:80].replace('\n',' '),**{k['name']:k['values'][0]['value'] for k in i['data']}},ensure_ascii=False))
    if ok: break
for h in ('aithisweek','aithisweek.me','aithisweekme'):
    d=firecrawl.tool('scrapecreators','instagram/profile',{'handle':h}) or {}; u=(d.get('data') or d).get('user') or {}
    if u: print('PROF',h,json.dumps({k:(u.get(k) if not isinstance(u.get(k),dict) else u[k].get('count')) for k in ('username','full_name','biography','external_url','is_private','is_business_account','category_name','edge_followed_by','edge_owner_to_timeline_media','is_professional_account')},ensure_ascii=False))
