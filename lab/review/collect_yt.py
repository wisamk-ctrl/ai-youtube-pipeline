import sys,json,time,subprocess as sp; sys.path.insert(0,'.')
from pipeline import firecrawl
EN=['AI news shorts','artificial intelligence news','ChatGPT news','tech news today','cybersecurity hack','Claude AI','AI Dubai']
AR=['اخبار الذكاء الاصطناعي','الذكاء الاصطناعي','اخبار التقنية','اختراق هاتف','شات جي بي تي','تقنية السعودية','تكنولوجيا']
V={};first=1
for lang,Q in(('en',EN),('ar',AR)):
    for query in Q:
        for sort in('popular','relevance'):
            d=firecrawl.tool('scrapecreators','youtube/search',{'query':query,'filter':'shorts','uploadDate':'this_month','sortBy':sort}) or {}
            L=(d.get('shorts') or [])+(d.get('videos') or [])
            if first and L: print('SAMPLE',json.dumps(L[0],ensure_ascii=False)[:900]); first=0
            print('Q',lang,query,sort,len(L),{k:(len(x) if isinstance(x,list) else str(x)[:40]) for k,x in d.items()})
            for x in L:
                i=x.get('id'); c=x.get('channel') or {}; 
                if i in V: V[i]['n']+=1; continue
                V[i]=dict(id=i,lang=lang,q=query,who=c.get('handle') or c.get('title'),name=c.get('title'),views=x.get('viewCountInt') or 0,title=x.get('title') or '',dur=x.get('lengthSeconds'),when=x.get('publishedTimeText') or x.get('publishedTime'),badges=str(x.get('badges'))[:60],n=1,url=x.get('url'))
            time.sleep(3)
for v in sorted(V.values(),key=lambda v:-v['views']): print('ROW|'+json.dumps(v,ensure_ascii=False))
