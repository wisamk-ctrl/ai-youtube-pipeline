import json,os,requests,yaml
s=yaml.safe_load(open('config/settings.yaml'))['social']; uid=str(s.get('instagram_user_id') or ''); tok=os.environ['INSTAGRAM_GRAPH_TOKEN']
def g(path,**p):
    r=requests.get(f'https://graph.facebook.com/v23.0/{path}',params={**p,'access_token':tok},timeout=60)
    try: return r.status_code,json.loads(r.text.replace(tok,'***'))
    except Exception: return r.status_code,r.text[:150].replace(tok,'***')
print('ME',*g(uid,fields='username,name,followers_count,follows_count,media_count,biography,website'))
print('PERM',str(g('me/permissions'))[:900])
for m,b in (('reach','follow_type,media_product_type'),('views','follow_type,media_product_type'),('accounts_engaged',''),('profile_views',''),('follows_and_unfollows','follow_type'),('shares',''),('saves','')):
    import time; now=int(time.time())
    print('ACC',m,json.dumps(g(f'{uid}/insights',metric=m,period='day',metric_type='total_value',since=now-29*86400,until=now,**({'breakdown':b} if b else {})))[:900])
s,d=g(f'{uid}/media',fields='id,shortcode,caption,media_product_type,timestamp,like_count,comments_count,permalink',limit=100); print('MEDIA',s,len(d['data']) if s==200 else str(d)[:300])
bad=0
for x in (d.get('data') or []) if s==200 else []:
    c,i=g(x['id']+'/insights',metric='views,reach,saved,shares,total_interactions,ig_reels_avg_watch_time')
    if c!=200:
        bad+=1; print('INS',c,str(i)[:300])
        if bad>2: break
        continue
    print('OWN|'+json.dumps({'id':x['shortcode'],'type':x.get('media_product_type'),'t':x['timestamp'][:16],'likes':x.get('like_count'),'com':x.get('comments_count'),'cap':(x.get('caption') or '')[:70].replace('\n',' '),**{k['name']:k['values'][0]['value'] for k in i['data']}},ensure_ascii=False))
