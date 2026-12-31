import sys,json,os,concurrent.futures as cf,requests
sys.path.insert(0,'.')
from pipeline import firecrawl
Q=[('ar',q) for q in ('اختراق','شات جي بي تي','تقنية السعودية','تكنولوجيا')]
import time
def one(a):
    (lang,q),pg=a
    time.sleep(13)
    D=firecrawl.tool('scrapecreators','instagram/search-reels',{'query':q,'date_posted':'last-month',**({'page':pg} if pg>1 else {})}) or {}
    return lang,q,D
V={}; first=True
with cf.ThreadPoolExecutor(1) as ex:
    for lang,q,D in ex.map(one,[(q,p) for q in Q for p in (1,)]):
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

time.sleep(15)
for h in ('aithisweekme',):
    d=firecrawl.tool('scrapecreators','instagram/profile',{'handle':h}) or {}; u=(d.get('data') or d).get('user') or {}
    print('PROF',h,json.dumps({k:(u.get(k) if not isinstance(u.get(k),dict) else u[k].get('count')) for k in ('username','full_name','biography','external_url','is_private','is_business_account','category_name','edge_followed_by','edge_follow','edge_owner_to_timeline_media','is_professional_account')},ensure_ascii=False),list(d)[:5])
    cur=None
    for n in range(5):
        time.sleep(12)
        d=firecrawl.tool('scrapecreators','instagram/user/reels',{'handle':h,**({'max_id':cur} if cur else {})}) or {}
        L=d.get('items') or d.get('reels') or []
        for x in L:
            m=x.get('media') or x; print('OWN|'+json.dumps({'id':m.get('code'),'t':m.get('taken_at'),'plays':m.get('play_count') or m.get('ig_play_count'),'likes':m.get('like_count'),'com':m.get('comment_count'),'cap':((m.get('caption') or {}).get('text') or '')[:60].replace('\n',' ')},ensure_ascii=False))
        cur=(d.get('paging_info') or {}).get('max_id')
        if not cur or not L: print('END',list(d)); break
