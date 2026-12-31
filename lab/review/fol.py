import sys,json,time; sys.path.insert(0,'.')
from pipeline import firecrawl
for h in 'businesssna stillfragments mcfreakery magazine.meem francescooknz cahdoria theharis.ai khormologia leadwithzoe aiwithdivyam cybersecuritygirl alarabiya raqamitv cnbcarabiatv qbcnewsqa 4techs technotes.arabic tech.revolt emkwan fakhrijarar'.split():
    d=None
    for k in range(3):
        d=firecrawl.tool('scrapecreators','instagram/profile',{'handle':h})
        if d: break
        time.sleep(15)
    u=((d or {}).get('data') or d or {}).get('user') or {}
    ed=(u.get('edge_owner_to_timeline_media') or {}).get('edges') or []
    v=[(e['node'].get('video_view_count')) for e in ed if e.get('node',{}).get('is_video')]
    print('FOL|',h,(u.get('edge_followed_by') or {}).get('count'),(u.get('edge_owner_to_timeline_media') or {}).get('count'),v,flush=True)
