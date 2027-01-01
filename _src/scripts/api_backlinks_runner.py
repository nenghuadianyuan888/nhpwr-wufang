#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Continuous API backlink publisher for wufang.nhpwr.com.

Maps the 10,000 deterministic long-tail articles in _src/mass_articles.py to
public API pages on telegra.ph and graph.org. Each page contains the article
summary, 4 outbound links to the site (article, product, solution, homepage)
and the FAQ. State is persisted in _backlinks/api_backlinks_state.json so the
GitHub Actions schedule can continue until 10,000 pages have been published.

No access tokens are stored: each run creates a fresh Telegraph/graph.org
account and discards the token after publishing.
"""
import argparse
import datetime
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(HERE)
ROOT = os.path.dirname(SRC)
sys.path.insert(0, SRC)

from mass_articles import MASS_ARTICLES, PSLUG  # noqa: E402

SITE = "https://wufang.nhpwr.com"
TARGET = 10000
STATE_DIR = os.path.join(ROOT, "_backlinks")
STATE_PATH = os.path.join(STATE_DIR, "api_backlinks_state.json")
RESULTS_DIR = os.path.join(STATE_DIR, "results")
PLATFORMS = ["telegra.ph", "graph.org"]
API_BASE = {
    "telegra.ph": "https://api.telegra.ph",
    "graph.org": "https://api.graph.org",
}
BJ = datetime.timezone(datetime.timedelta(hours=8))


class FloodWait(Exception):
    def __init__(self, seconds):
        super().__init__("FLOOD_WAIT_%s" % seconds)
        self.seconds = seconds


def now_iso():
    return datetime.datetime.now(BJ).isoformat(timespec="seconds")


def http_json(url, payload, timeout=45):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": "Mozilla/5.0 (compatible; nenghua-api-backlink/1.0)",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        raise RuntimeError("HTTP %s: %s" % (e.code, body[:240]))
    try:
        return json.loads(body)
    except Exception:
        raise RuntimeError("non-JSON response: %s" % body[:240])


def create_token(platform):
    r = http_json(API_BASE[platform] + "/createAccount", {
        "short_name": "NenghuaWufang",
        "author_name": "Jinan Nenghua",
    })
    if not r.get("ok"):
        raise RuntimeError("createAccount %s failed: %s" % (platform, r.get("error")))
    return r["result"]["access_token"]


def build_nodes(a):
    art_url = "%s/articles/%s/" % (SITE, a["slug"])
    prod_url = "%s/products/%s/" % (SITE, PSLUG[a["p"]])
    sol_url = "%s/solutions/%s/" % (SITE, a["solution"])
    nodes = [
        {"tag": "p", "children": [a["desc"]]},
    ]
    for heading, paras in a["secs"]:
        nodes.append({"tag": "h3", "children": [heading]})
        for para in paras:
            nodes.append({"tag": "p", "children": [para]})
    faqs = a.get("faqs") or []
    if faqs:
        nodes.append({"tag": "h3", "children": ["常见问题"]})
        for q, ans in faqs:
            nodes.append({"tag": "p", "children": [{"tag": "b", "children": [q]}]})
            nodes.append({"tag": "p", "children": [ans]})
    nodes.append({"tag": "h3", "children": ["参考链接"]})
    nodes.append({"tag": "p", "children": [
        "站内文章：",
        {"tag": "a", "attrs": {"href": art_url}, "children": [a["title"]]},
    ]})
    nodes.append({"tag": "p", "children": [
        "对应机型：",
        {"tag": "a", "attrs": {"href": prod_url}, "children": ["%s %dkW 无局放变频电源" % (a["model"], a["p"])]},
        "；试验方案：",
        {"tag": "a", "attrs": {"href": sol_url}, "children": ["%s试验方案" % a["sp"]]},
    ]})
    nodes.append({"tag": "p", "children": [
        "济南能华机电官网：",
        {"tag": "a", "attrs": {"href": SITE + "/"}, "children": ["无局放变频电源"]},
    ]})
    return nodes


def create_page(platform, token, article):
    r = http_json(API_BASE[platform] + "/createPage", {
        "access_token": token,
        "title": article["title"][:120],
        "author_name": "Jinan Nenghua",
        "content": build_nodes(article),
        "return_content": False,
    })
    if r.get("ok"):
        return r["result"]["url"]
    err = str(r.get("error", "unknown"))
    m = re.search(r"FLOOD_WAIT_(\d+)", err)
    if m:
        raise FloodWait(int(m.group(1)))
    raise RuntimeError("%s createPage failed: %s" % (platform, err))


def load_state():
    default = {
        "target": TARGET,
        "next_index": 0,
        "success": 0,
        "platform_counts": {p: 0 for p in PLATFORMS},
        "failed": [],
        "updated_at": now_iso(),
        "started_at": now_iso(),
    }
    if os.path.exists(STATE_PATH):
        try:
            s = json.load(open(STATE_PATH, encoding="utf-8"))
        except Exception:
            s = default
    else:
        s = default
    s.setdefault("target", TARGET)
    s.setdefault("next_index", 0)
    s.setdefault("success", 0)
    s.setdefault("platform_counts", {p: 0 for p in PLATFORMS})
    s.setdefault("failed", [])
    return s


def save_state(s):
    os.makedirs(STATE_DIR, exist_ok=True)
    s["updated_at"] = now_iso()
    tmp = STATE_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(s, f, ensure_ascii=False, indent=1)
    os.replace(tmp, STATE_PATH)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-pages", type=int, default=100)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if len(MASS_ARTICLES) < TARGET:
        raise SystemExit("article pool too small: %d < %d" % (len(MASS_ARTICLES), TARGET))

    st = load_state()
    target = int(st.get("target", TARGET))
    if st["success"] >= target:
        print("GOAL_REACHED %d/%d" % (st["success"], target))
        return 0

    start = int(st["next_index"])
    batch = list(range(start, min(start + args.max_pages, len(MASS_ARTICLES))))
    # Once all 10,000 primary indices have been attempted, retry any failed ones.
    if not batch and st["failed"]:
        batch = list(st["failed"][: args.max_pages])

    print("RUN_START target=%d success=%d next_index=%d batch=%d dry_run=%s"
          % (target, st["success"], st["next_index"], len(batch), args.dry_run), flush=True)

    if args.dry_run:
        for idx in batch[:3]:
            a = MASS_ARTICLES[idx]
            plat = PLATFORMS[idx % len(PLATFORMS)]
            nodes = build_nodes(a)
            print("DRY", idx + 1, plat, a["title"], "nodes=%d" % len(nodes),
                  "links=%d" % str(nodes).count('"href"'), flush=True)
        return 0

    tokens = {}
    run_results = []
    published = 0

    def token_for(platform):
        if platform not in tokens or not tokens[platform]:
            tokens[platform] = create_token(platform)
        return tokens[platform]

    for idx in batch:
        if st["success"] >= target:
            break
        a = MASS_ARTICLES[idx]
        preferred = PLATFORMS[idx % len(PLATFORMS)]
        order = [preferred] + [p for p in PLATFORMS if p != preferred]
        ok = False
        errors = []
        for platform in order:
            try:
                url = create_page(platform, token_for(platform), a)
                st["success"] += 1
                st["platform_counts"][platform] = st["platform_counts"].get(platform, 0) + 1
                if idx == st["next_index"]:
                    st["next_index"] = idx + 1
                if idx in st["failed"]:
                    st["failed"].remove(idx)
                rec = {
                    "index": idx + 1,
                    "slug": a["slug"],
                    "title": a["title"],
                    "platform": platform,
                    "url": url,
                    "article_url": "%s/articles/%s/" % (SITE, a["slug"]),
                    "published_at": now_iso(),
                }
                run_results.append(rec)
                published += 1
                save_state(st)
                print("OK %d/%d %s %s %s" % (idx + 1, target, platform, url, rec["article_url"]), flush=True)
                ok = True
                break
            except FloodWait as e:
                errors.append("%s:%s" % (platform, e))
            except Exception as e:
                errors.append("%s:%s" % (platform, str(e)[:160]))
        if not ok:
            if idx not in st["failed"]:
                st["failed"].append(idx)
            # Only advance the main cursor when processing the primary index range.
            if idx == st["next_index"]:
                st["next_index"] = idx + 1
            print("FAIL %d/%d %s" % (idx + 1, target, " | ".join(errors)), flush=True)
        time.sleep(1.2)

    save_state(st)
    if run_results:
        os.makedirs(RESULTS_DIR, exist_ok=True)
        run_id = os.environ.get("GITHUB_RUN_ID", "") or datetime.datetime.now(BJ).strftime("%Y%m%d%H%M%S")
        out = os.path.join(RESULTS_DIR, "api_backlinks_%s.json" % run_id)
        with open(out, "w", encoding="utf-8") as f:
            json.dump(run_results, f, ensure_ascii=False, indent=1)
    print("RUN_DONE published=%d success=%d/%d next_index=%d failed=%d"
          % (published, st["success"], target, st["next_index"], len(st["failed"])), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
