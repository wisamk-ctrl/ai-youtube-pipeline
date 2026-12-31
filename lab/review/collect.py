import sys,json,re,datetime as d,concurrent.futures as cf
sys.path.insert(0,'.')
from pipeline import firecrawl
Q=[('en',q) for q in ('AI news','artificial intelligence news today','ChatGPT OpenAI news','tech news today','cybersecurity hack news','AI in Dubai UAE','Claude Anthropic AI')]+\
  [('ar',q) for q in ('اخبار الذكاء الاصطناعي','ذكاء اصطناعي','اخبار التقنية','اختراق بيانات','شات جي بي تي','الذكاء الاصطناعي السعودية','تقنية الامارات')]
def one(a):
    (lang,q),sort,when=a
    D=firecrawl.tool('scrapecreators','tiktok/search-videos',{'query':q,'date_posted':when,'sort_by':sort,'region':'AE'}) or {}
    return lang,q,sort,[x.get('aweme_info') or x for x in D.get('search_item_list') or []]
jobs=[(q,s,'this-month') for q in Q for s in ('most-liked','relevance')]
V={}
with cf.ThreadPoolExecutor(6) as ex:
    for lang,q,sort,L in ex.map(one,jobs):
        print('Q',lang,q,sort,len(L))
        for v in L:
            i=str(v.get('aweme_id')); s=v.get('statistics') or {}; a=v.get('author') or {}; vid=v.get('video') or {}
            if i in V: V[i]['q'].append(q); continue
            urls=[]
            for k in ('download_addr','play_addr_h264','play_addr'): urls+=((vid.get(k) or {}).get('url_list') or [])
            V[i]=dict(id=i,lang=lang,q=[q],who=a.get('unique_id'),name=a.get('nickname'),fol=a.get('follower_count'),views=s.get('play_count') or 0,likes=s.get('digg_count') or 0,com=s.get('comment_count') or 0,sh=s.get('share_count') or 0,save=s.get('collect_count') or 0,dur=round((vid.get('duration') or v.get('duration') or 0)/1000),t=v.get('create_time'),desc=v.get('desc') or '',ai=(v.get('aigc_info') or {}).get('aigc_label_type'),photo=bool(v.get('image_post_info')),music=((v.get('music') or v.get('added_sound_music_info') or {}).get('title') or '')[:50],vlang=v.get('desc_language'),urls=urls)
own=firecrawl.tool('scrapecreators','tiktok/user-videos',{'handle':'aithisweek','sort_by':'popular'}) or {}
own2=firecrawl.tool('scrapecreators','tiktok/user-videos',{'handle':'aithisweek','sort_by':'latest'}) or {}
O={}
for v in (own.get('aweme_list') or [])+(own2.get('aweme_list') or []):
    s=v.get('statistics') or {}; vid=v.get('video') or {}; a=v.get('author') or {}; urls=[]
    for k in ('download_addr','play_addr_h264','play_addr'): urls+=((vid.get(k) or {}).get('url_list') or [])
    O[str(v['aweme_id'])]=dict(id=str(v['aweme_id']),lang='own',who='aithisweek',fol=a.get('follower_count'),views=s.get('play_count') or 0,likes=s.get('digg_count') or 0,com=s.get('comment_count') or 0,sh=s.get('share_count') or 0,save=s.get('collect_count') or 0,dur=round((vid.get('duration') or 0)/1000),t=v.get('create_time'),desc=v.get('desc') or '',urls=urls,q=[])
json.dump({'v':list(V.values()),'own':list(O.values())},open('collected.json','w'),ensure_ascii=False)
print('N',len(V),'own',len(O))
for v in sorted(V.values(),key=lambda v:-v['views']): print('ROW|'+'|'.join(str(x).replace('|','/').replace('\n',' ') for x in (v['lang'],v['id'],v['who'],v['fol'],v['views'],v['likes'],v['com'],v['sh'],v['save'],v['dur'],v['t'],v['ai'],v['photo'],v['music'],len(v['urls']),v['desc'][:170])))
for v in O.values(): print('OWN|'+'|'.join(str(x).replace('\n',' ') for x in (v['id'],v['fol'],v['views'],v['likes'],v['com'],v['sh'],v['save'],v['dur'],v['t'],len(v['urls']),v['desc'][:90])))
