import sys,json; sys.path.insert(0,'.')
from pipeline import firecrawl
for h in ('aithisweek','nvvlc','777usernotfound','sammystockz','abdulelah_bs'):
    d=firecrawl.tool('scrapecreators','tiktok/profile',{'handle':h}) or {}
    u=d.get('user') or {}; s=d.get('stats') or d.get('statsV2') or {}
    print('PROF|',h,json.dumps({k:u.get(k) for k in ('nickname','signature','verified','region','language','bioLink','commerceUserInfo','privateAccount','ttSeller','createTime','commentSetting','duetSetting','stitchSetting','downloadSetting','profileTab')},ensure_ascii=False)[:900],json.dumps(s)[:300])
P=json.load(open('lab/review/pick.json'))
import re
for x in P['sel']:
    d=firecrawl.tool('scrapecreators','tiktok/video',{'url':f"https://www.tiktok.com/@{x['who']}/video/{x['id']}"}) or {}
    v=d.get('aweme_detail') or d.get('aweme_info') or d; t=v.get('desc') or ''
    print('TAGS|',x['who'],x['views'],len(re.findall('#',t)),re.findall(r'#\w+',t)[:12])
