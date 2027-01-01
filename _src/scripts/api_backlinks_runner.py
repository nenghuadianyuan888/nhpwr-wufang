#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Continuous multi-platform API backlink publisher for wufang.nhpwr.com.

Maps the 10,000 deterministic long-tail articles in _src/mass_articles.py to
public third-party pages. Telegraph-compatible pages are published on
telegra.ph and graph.org; additional platforms are glanote.com (indexable,
nofollow anchor), write.as (anonymous post, nofollow ugc anchor) and notes.io
(index/follow page with naked URL text mention). Each page contains the
article summary, sections, FAQ and links back to the site (article, product,
solution, homepage). State is persisted in _backlinks/api_backlinks_state.json
so GitHub Actions can continue until 10,000 pages have been published.

No access tokens are persisted: each run creates a fresh Telegraph/graph.org
account and discards the token after publishing. Other platforms accept
anonymous posts directly.
"""
import argparse
import datetime
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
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
ALL_PLATFORMS = ["telegra.ph", "graph.org", "notes.io", "glanote", "write.as"]
API_BASE = {
    "telegra.ph": "https://api.telegra.ph",
    "graph.org": "https://api.graph.org",
}
LINK_TYPES = {
    "telegra.ph": "nofollow_anchor",
    "graph.org": "nofollow_anchor",
    "glanote": "nofollow_anchor",
    "write.as": "nofollow_anchor",
    "notes.io": "text_mention",
}
GLANOTE_API = "https://glanote.com/api/articles"
WRITEAS_API = "https://write.as/api/posts"
NOTES_API = "https://notes.io/short.php"
BROWSER_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0 Safari/537.36"
# Per-run soft caps. Distribution over one full 100-page batch is:
# telegra 42, graph 23, notes.io 18, glanote 10, write.as 7.
SOFT_CAPS_100 = {"notes.io": 18, "glanote": 10, "write.as": 7}
BJ = datetime.timezone(datetime.timedelta(hours=8))


class FloodWait(Exception):
    def __init__(self, seconds):
        super().__init__("FLOOD_WAIT_%s" % seconds)
        self.seconds = seconds


def now_iso():
    return datetime.datetime.now(BJ).isoformat(timespec="seconds")


def http_json(url, payload, timeout=45, headers=None):
    data = json.dumps(payload).encode("utf-8")
    hdrs = {
        "Content-Type": "application/json; charset=utf-8",
        "User-Agent": "Mozilla/5.0 (compatible; nenghua-api-backlink/1.0)",
    }
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, data=data, headers=hdrs)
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


def article_links(a):
    return {
        "article": "%s/articles/%s/" % (SITE, a["slug"]),
        "product": "%s/products/%s/" % (SITE, PSLUG[a["p"]]),
        "solution": "%s/solutions/%s/" % (SITE, a["solution"]),
        "home": SITE + "/",
    }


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


def build_markdown(a):
    links = article_links(a)
    parts = [a["desc"], ""]
    for heading, paras in a["secs"]:
        parts.append("## " + heading)
        parts.append("")
        for para in paras:
            parts.append(para)
            parts.append("")
    faqs = a.get("faqs") or []
    if faqs:
        parts.append("## 常见问题")
        parts.append("")
        for q, ans in faqs:
            parts.append("**%s**" % q)
            parts.append("")
            parts.append(ans)
            parts.append("")
    parts.append("## 参考链接")
    parts.append("")
    parts.append("- [%s](%s)" % (a["title"], links["article"]))
    parts.append("- [%s %dkW 无局放变频电源](%s)" % (a["model"], a["p"], links["product"]))
    parts.append("- [%s试验方案](%s)" % (a["sp"], links["solution"]))
    parts.append("- [济南能华机电：无局放变频电源](%s)" % links["home"])
    return "\n".join(parts).strip()


def build_plain(a):
    links = article_links(a)
    parts = [a["title"], "", a["desc"], ""]
    for heading, paras in a["secs"]:
        parts.append(heading)
        parts.extend(paras)
        parts.append("")
    faqs = a.get("faqs") or []
    if faqs:
        parts.append("常见问题")
        for q, ans in faqs:
            parts.append(q)
            parts.append(ans)
        parts.append("")
    parts.extend([
        "参考链接：",
        a["title"] + " " + links["article"],
        "%s %dkW 无局放变频电源 %s" % (a["model"], a["p"], links["product"]),
        "%s试验方案 %s" % (a["sp"], links["solution"]),
        "济南能华机电官网：无局放变频电源 " + links["home"],
    ])
    return "\n".join(parts).strip()


def create_telegraph_page(platform, token, article):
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


def create_glanote(article):
    r = http_json(GLANOTE_API, {
        "title": article["title"][:120],
        "content": build_markdown(article),
    }, timeout=60, headers={"User-Agent": BROWSER_UA})
    url = (r.get("url") or r.get("short_url") or "").strip()
    if not url:
        raise RuntimeError("glanote response missing url: %s" % str(r)[:180])
    return url


def create_writeas(article):
    r = http_json(WRITEAS_API, {
        "title": article["title"][:120],
        "body": build_markdown(article),
        "font": "serif",
    }, timeout=60, headers={"User-Agent": BROWSER_UA})
    if int(r.get("code", 0)) != 201:
        raise RuntimeError("write.as unexpected response: %s" % str(r)[:200])
    d = r.get("data") or {}
    pid = str(d.get("id") or "").strip()
    url = str(d.get("url") or "").strip()
    if pid:
        # API returns the .md variant; the canonical public page is write.as/<id>.
        return "https://write.as/%s" % pid
    if url:
        return url
    raise RuntimeError("write.as response missing id/url")


def create_notesio(article):
    data = urllib.parse.urlencode({"txt": build_plain(article)}, encoding="utf-8").encode("utf-8")
    req = urllib.request.Request(NOTES_API, data=data, headers={
        "Content-Type": "application/x-www-form-urlencoded; charset=utf-8",
        "User-Agent": BROWSER_UA,
        "X-Requested-With": "XMLHttpRequest",
        "Referer": "https://notes.io/",
        "Origin": "https://notes.io",
    })
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            body = r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        err = e.read().decode("utf-8", "replace")[:200]
        raise RuntimeError("HTTP %s: %s" % (e.code, err))
    m = re.search(r"https://notes\.io/([A-Za-z0-9]+)", body)
    if not m:
        raise RuntimeError("notes.io response missing url: %s" % body[:200])
    time.sleep(0.4)
    return "https://notes.io/" + m.group(1)


def create_page(platform, token, article):
    if platform in API_BASE:
        return create_telegraph_page(platform, token, article)
    if platform == "glanote":
        return create_glanote(article)
    if platform == "write.as":
        return create_writeas(article)
    if platform == "notes.io":
        return create_notesio(article)
    raise RuntimeError("unknown platform: %s" % platform)


def preferred_platform(idx):
    """Deterministic platform mix over each block of 100 articles."""
    b = idx % 100
    if b < 42:
        return "telegra.ph"
    if b < 65:
        return "graph.org"
    if b < 83:
        return "notes.io"
    if b < 93:
        return "glanote"
    return "write.as"


def soft_caps(batch_size):
    if batch_size <= 0:
        return {}
    if batch_size == 100:
        return dict(SOFT_CAPS_100)
    # Scale caps with small manual batches, but keep at least one try.
    return {
        "notes.io": max(1, int(round(batch_size * 0.18))),
        "glanote": max(1, int(round(batch_size * 0.10))),
        "write.as": max(1, int(round(batch_size * 0.07))),
    }


def load_state():
    default = {
        "target": TARGET,
        "next_index": 0,
        "success": 0,
        "platform_counts": {p: 0 for p in ALL_PLATFORMS},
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
    s.setdefault("platform_counts", {})
    for p in ALL_PLATFORMS:
        s["platform_counts"].setdefault(p, 0)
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
        for idx in batch[:5]:
            a = MASS_ARTICLES[idx]
            print("DRY", idx + 1, preferred_platform(idx), a["title"],
                  "telegraph_nodes=%d" % len(build_nodes(a)),
                  "md_chars=%d" % len(build_markdown(a)),
                  "plain_chars=%d" % len(build_plain(a)), flush=True)
        return 0

    tokens = {}
    run_results = []
    published = 0
    caps = soft_caps(len(batch))
    used = {p: 0 for p in caps}
    disabled = set()
    consecutive_fail = {}

    def token_for(platform):
        if platform not in tokens or not tokens[platform]:
            tokens[platform] = create_token(platform)
        return tokens[platform]

    def candidates_for(idx):
        pref = preferred_platform(idx)
        order = [pref] + [p for p in ALL_PLATFORMS if p != pref]
        return order

    for idx in batch:
        if st["success"] >= target:
            break
        a = MASS_ARTICLES[idx]
        ok = False
        errors = []
        for platform in candidates_for(idx):
            if platform in disabled:
                continue
            if platform in caps and used.get(platform, 0) >= caps[platform]:
                continue
            try:
                token = token_for(platform) if platform in API_BASE else None
                url = create_page(platform, token, a)
                st["success"] += 1
                st["platform_counts"][platform] = st["platform_counts"].get(platform, 0) + 1
                if platform in used:
                    used[platform] += 1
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
                    "link_type": LINK_TYPES.get(platform, "nofollow_anchor"),
                    "published_at": now_iso(),
                }
                run_results.append(rec)
                published += 1
                consecutive_fail[platform] = 0
                save_state(st)
                print("OK %d/%d %s %s %s" % (idx + 1, target, platform, url, rec["article_url"]), flush=True)
                ok = True
                break
            except FloodWait as e:
                errors.append("%s:%s" % (platform, e))
                if platform in API_BASE:
                    disabled.add(platform)
            except Exception as e:
                msg = str(e)
                errors.append("%s:%s" % (platform, msg[:160]))
                if platform in caps:
                    consecutive_fail[platform] = consecutive_fail.get(platform, 0) + 1
                    if re.search(r"HTTP (429|529|503)", msg) and consecutive_fail[platform] >= 1:
                        disabled.add(platform)
                if platform in API_BASE and "HTTP 403" in msg:
                    tokens[platform] = ""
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
    print("RUN_DONE published=%d success=%d/%d next_index=%d failed=%d platform_counts=%s"
          % (published, st["success"], target, st["next_index"], len(st["failed"]),
             json.dumps(st["platform_counts"], ensure_ascii=False)), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
