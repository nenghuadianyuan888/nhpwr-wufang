#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把当天新增/更新的 URL 推送给 IndexNow（Bing / Yandex / Seznam / Naver 共用端点）。
规则：
  - 只推送 lastmod == 今天（北京时间）的 URL，保证“站上已真实存在的当天新页面”才推；
  - 若解析到的 URL 数为 0，则直接退出（不推送）；
  - 推送后写入 state/indexnow_<date>.json 记录。
"""
import os, sys, json, glob, re, datetime, urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(HERE)
ROOT = os.path.dirname(SRC)
CFG = json.load(open(os.path.join(HERE, "push_config.json"), encoding="utf-8"))
BJ = datetime.timezone(datetime.timedelta(hours=8))
TODAY = datetime.datetime.now(BJ).date().isoformat()


def today_urls():
    urls = []
    for f in sorted(glob.glob(os.path.join(ROOT, "sitemap-*.xml")) + [os.path.join(ROOT, "sitemap.xml")]):
        s = open(f, encoding="utf-8").read()
        for m in re.finditer(r"<url><loc>(.*?)</loc><lastmod>(.*?)</lastmod>", s):
            if m.group(2) == TODAY:
                urls.append(m.group(1))
    return sorted(set(urls))


def post(endpoint, payload, timeout=20):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(endpoint, data=data, headers={"Content-Type": "application/json; charset=utf-8", "User-Agent": "nenghua-indexnow/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()[:300].decode("utf-8", "ignore")
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:300].decode("utf-8", "ignore")
    except Exception as e:
        return -1, str(e)


def main():
    urls = today_urls()
    if not urls:
        print("no URLs with lastmod == today (%s); skip push" % TODAY)
        return 0
    host = CFG["host"]
    key = CFG["indexnow_key"]
    key_file = os.path.join(ROOT, key + ".txt")
    if not os.path.exists(key_file):
        open(key_file, "w", encoding="utf-8").write(key)
    batch = 10000
    ok = 0
    for ep in CFG["indexnow_endpoints"]:
        for i in range(0, len(urls), batch):
            payload = {"host": host, "key": key, "keyLocation": "https://%s/%s.txt" % (host, key), "urlList": urls[i:i + batch]}
            code, body = post(ep, payload)
            print("IndexNow", ep, "urls=%d" % len(urls[i:i + batch]), "->", code, body[:120])
            if code in (200, 202):
                ok += 1
    rec = {"date": TODAY, "urls": len(urls), "ok": ok, "sample": urls[:5]}
    os.makedirs(os.path.join(SRC, "state"), exist_ok=True)
    json.dump(rec, open(os.path.join(SRC, "state", "indexnow_%s.json" % TODAY), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("pushed", len(urls), "urls;", ok, "accepted endpoint calls")
    return 0


if __name__ == "__main__":
    sys.exit(main())
