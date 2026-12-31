#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""每日外链提交（免登录目录站，配置驱动）。
- 目标站清单在 backlink_targets.json，每条：name / endpoint / method / fields（{字段: 值模板}）
  模板变量：{url} {title} {desc} {home} {date}
- 每天按日期轮换一个站内 URL（产品/方案/技术文章/新闻），对每个已配置 endpoint 的目标提交一次；
- 未配置 endpoint 的目标只记账为 skipped，不会发请求；
- 结果写 state/backlinks.json，避免重复提交同一 (target,url)。
"""
import os, sys, json, datetime, urllib.request, urllib.parse, hashlib, glob, random

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(HERE)
ROOT = os.path.dirname(SRC)
BJ = datetime.timezone(datetime.timedelta(hours=8))
TODAY = datetime.datetime.now(BJ).date()
SITE = "https://wufang.nhpwr.com"
STATE = os.path.join(SRC, "state", "backlinks.json")


def load_state():
    if os.path.exists(STATE):
        return json.load(open(STATE, encoding="utf-8"))
    return {"done": [], "log": []}


def save_state(st):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    json.dump(st, open(STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def pick_url():
    """按日期确定性挑选一个当日曝光 URL：优先当日新闻，其次产品/方案。"""
    cands = []
    d = TODAY.strftime("%Y/%m/%d")
    for f in glob.glob(os.path.join(ROOT, "news", d, "*", "index.html")):
        rel = "/" + os.path.relpath(os.path.dirname(f), ROOT).replace(os.sep, "/") + "/"
        cands.append(rel)
    if cands:
        return SITE + sorted(cands)[TODAY.day % len(cands)]
    pool = ["/products/", "/products/nhjf3-100k/", "/products/selection/", "/solutions/transformer/", "/solutions/cable/", "/solutions/gis/", "/products/custom/"]
    return SITE + pool[TODAY.toordinal() % len(pool)]


def submit(t, url):
    fields = {}
    for k, v in t.get("fields", {}).items():
        fields[k] = v.format(url=url, title=t.get("title", "无局放变频电源 - 济南能华机电"), desc=t.get("desc", "10-300kW 无局放变频电源，0-800V/45-500Hz，局放≤10pC，用于变压器、互感器、电缆、GIS 感应耐压与局放试验。"), home=SITE + "/", date=TODAY.isoformat())
    data = urllib.parse.urlencode(fields).encode("utf-8")
    req = urllib.request.Request(t["endpoint"], data=data, headers={"Content-Type": "application/x-www-form-urlencoded", "User-Agent": "Mozilla/5.0 (compatible; nenghua-backlink/1.0)"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.status, r.read()[:200].decode("utf-8", "ignore")
    except Exception as e:
        return -1, str(e)


def main():
    cfg_path = os.path.join(HERE, "backlink_targets.json")
    targets = json.load(open(cfg_path, encoding="utf-8"))["targets"] if os.path.exists(cfg_path) else []
    st = load_state()
    url = pick_url()
    n_ok = 0
    for t in targets:
        key = t["name"] + "|" + url
        if key in st["done"]:
            continue
        if not t.get("endpoint"):
            st["log"].append({"date": TODAY.isoformat(), "target": t["name"], "url": url, "status": "skipped: endpoint not configured"})
            continue
        if t.get("daily_limit", 1) <= sum(1 for x in st["log"] if x.get("target") == t["name"] and x.get("date") == TODAY.isoformat() and x.get("status", "").startswith("ok")):
            continue
        code, body = submit(t, url)
        status = ("ok %s" % code) if (isinstance(code, int) and 200 <= code < 400) else ("fail %s %s" % (code, body[:80]))
        st["log"].append({"date": TODAY.isoformat(), "target": t["name"], "url": url, "status": status})
        if status.startswith("ok"):
            st["done"].append(key); n_ok += 1
        print("backlink", t["name"], url, "->", status)
    save_state(st)
    print("backlinks done:", n_ok, "submitted; url =", url)
    return 0


if __name__ == "__main__":
    sys.exit(main())
