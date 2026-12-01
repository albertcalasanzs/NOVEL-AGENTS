import json,urllib.request,urllib.parse,concurrent.futures as cf
import os

BASE = os.environ.get("QA_SEARX_URL", "http://127.0.0.1:8888").rstrip("/")
cfg=json.load(urllib.request.urlopen(BASE+"/config",timeout=10))
names=sorted({e['name'] for e in cfg['engines']
              if set(e.get('categories',[])) & {'general','science','it','news'}})
def probe(n):
    q=urllib.parse.urlencode({'q':'narrative structure theory','format':'json','engines':n})
    try:
        d=json.load(urllib.request.urlopen(f"{BASE}/search?{q}",timeout=30))
        nres=len(d.get('results',[])); nib=len(d.get('infoboxes',[]))
        un=d.get('unresponsive_engines') or []
        err=un[0][1] if un else ''
        return (n,nres,nib,err)
    except Exception as e:
        return (n,-1,0,f"{type(e).__name__}:{str(e)[:40]}")
with cf.ThreadPoolExecutor(8) as ex:
    rows=list(ex.map(probe,names))
ok=[r for r in rows if r[1]>0 or r[2]>0]
bad=[r for r in rows if not(r[1]>0 or r[2]>0)]
print(f"=== WORKING ({len(ok)}) ===")
for n,r,i,e in sorted(ok,key=lambda x:-x[1]): print(f"  {n:28s} results={r:3d} infobox={i}")
print(f"\n=== FAILING ({len(bad)}) ===")
for n,r,i,e in bad: print(f"  {n:28s} {e[:55]}")
