#!/usr/bin/env python3
"""Normalize channel exports, optionally import a fresh authorized feed, check links, and build M3U."""
from __future__ import annotations
import json, os, pathlib, re, time
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError
ROOT=pathlib.Path(__file__).resolve().parents[1]
SOURCE=ROOT/"data/yacine_channels.json"; PUBLIC=ROOT/"public"
REFRESH_FEED=os.getenv("CHANNEL_REFRESH_FEED_URL","").strip()
TIMEOUT=int(os.getenv("CHANNEL_CHECK_TIMEOUT","12"))
def read_json(path): return json.loads(path.read_text(encoding="utf-8"))
def fetch_json(url):
    req=Request(url,headers={"Accept":"application/json","User-Agent":"YacineTV-Web-Monitor/1.0"})
    with urlopen(req,timeout=TIMEOUT) as r: return json.loads(r.read().decode("utf-8"))
def normalize(raw):
    cats=[]; cat_ids=set()
    for c in raw.get("categories") or []:
        cid=str(c.get("id","")).strip()
        if cid and cid not in cat_ids: cats.append({"id":cid,"name":str(c.get("name") or "Uncategorized")}); cat_ids.add(cid)
    channels=[]; seen=set()
    for c in raw.get("channels") or []:
        cid=str(c.get("id","")).strip()
        if not cid or cid in seen: continue
        seen.add(cid); catid=str(c.get("categoryId") or "uncategorized")
        if catid not in cat_ids: cats.append({"id":catid,"name":str(c.get("categoryName") or "Uncategorized")}); cat_ids.add(catid)
        streams=[]
        for s in c.get("streams") or []:
            u=str(s.get("url") or "").strip()
            if u.startswith(("https://","http://")):
                streams.append({"name":str(s.get("name") or "Stream"),"url":u,"headers":{str(k):str(v) for k,v in (s.get("headers") or {}).items()}})
        channels.append({"id":cid,"name":str(c.get("name") or cid),"categoryId":catid,"logo":c.get("logo"),"streams":streams,"status":"unknown"})
    return {"format":"yacine-web-catalog","version":1,"updatedAt":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),"categories":cats,"channels":channels}
def check_url(url, headers):
    h={"Range":"bytes=0-0","User-Agent":"Mozilla/5.0 YacineTV-Web-Monitor"}
    for k,v in (headers or {}).items():
        if k.lower() not in {"host","content-length"}: h[k]=v
    try:
        req=Request(url,headers=h,method="GET")
        with urlopen(req,timeout=TIMEOUT) as r:
            r.read(1); return r.status in (200,206),r.status,r.geturl()
    except HTTPError as e: return False,e.code,url
    except (URLError,TimeoutError,OSError) as e: return False,str(e),url
def safe(v): return re.sub(r"[\r\n]"," ",str(v or ""))
def build_m3u(catalog):
    lines=["#EXTM3U"]
    for c in catalog["channels"]:
        group=next((x["name"] for x in catalog["categories"] if x["id"]==c["categoryId"]),"Uncategorized")
        for s in c["streams"]:
            lines.append(f'#EXTINF:-1 tvg-id="{safe(c["id"])}" tvg-name="{safe(c["name"])}" tvg-logo="{safe(c.get("logo"))}" group-title="{safe(group)}",{safe(c["name"])}')
            headers=s.get("headers") or {}
            if headers:
                lines.append("#EXTHTTP:"+json.dumps(headers,ensure_ascii=False,separators=(",",":")))
                ua=next((v for k,v in headers.items() if k.lower()=="user-agent"),None)
                ref=next((v for k,v in headers.items() if k.lower() in ("referer","referrer")),None)
                if ua: lines.append("#EXTVLCOPT:http-user-agent="+safe(ua))
                if ref: lines.append("#EXTVLCOPT:http-referrer="+safe(ref))
            lines.append(s["url"])
    (PUBLIC/"yacine.m3u").write_text("\n".join(lines)+"\n",encoding="utf-8")
def main():
    PUBLIC.mkdir(parents=True,exist_ok=True)
    catalog=normalize(read_json(SOURCE))
    refreshed=False
    if REFRESH_FEED:
        fresh=normalize(fetch_json(REFRESH_FEED))
        if not fresh["channels"]: raise RuntimeError("Refresh feed returned no channels; keeping the current catalogue.")
        catalog=fresh; refreshed=True
    statuses={"checkedAt":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),"channels":{}}
    for c in catalog["channels"]:
        results=[]
        for s in c["streams"]:
            ok,status,final=check_url(s["url"],s.get("headers"))
            if ok and final.startswith(("http://","https://")): s["url"]=final
            results.append({"name":s["name"],"ok":ok,"status":status})
        c["status"]="online" if any(x["ok"] for x in results) else ("offline" if results else "unknown")
        statuses["channels"][c["id"]]={"status":c["status"],"streams":results}
    (PUBLIC/"channels.json").write_text(json.dumps(catalog,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    (ROOT/"data/channel_status.json").write_text(json.dumps(statuses,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    build_m3u(catalog)
    print(f'{len(catalog["channels"])} channels checked; refresh feed configured={bool(REFRESH_FEED)}; imported fresh feed={refreshed}')
if __name__=="__main__": main()
