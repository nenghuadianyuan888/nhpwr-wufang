#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Continuous per-platform API backlink publisher for wufang.nhpwr.com.

Each enabled platform runs its own 10,000-page campaign using the 10,000
deterministic long-tail articles in _src/mass_articles.py. The runner persists
per-platform done/failed/next_index state so every platform eventually gets a
unique page for all 10,000 articles.

Platforms:
  telegra.ph / graph.org : Telegraph-compatible pages, nofollow anchor
  notes.io               : indexable page, naked URL text mention
  envs.sh                : indexable plain-text page, naked URL text mention
  glanote.com            : indexable page, nofollow anchor (10/run soft cap)

Usage:
  python3 _src/scripts/api_backlinks_runner.py \
      --platforms telegra.ph,graph.org,notes.io \
      --state _backlinks/api_backlinks_state.json \
      --results-prefix api_backlinks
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
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from mass_articles import MASS_ARTICLES, PSLUG  # noqa: E402

SITE = "https://wufang.nhpwr.com"
TARGET_PER_PLATFORM = 10000
DEFAULT_STATE_PATH = os.path.join(ROOT, "_backlinks", "api_backlinks_state.json")
RESULTS_DIR = os.path.join(ROOT, "_backlinks", "results")
API_BASE = {
    "telegra.ph": "https://api.telegra.ph",
    "graph.org": "https://api.graph.org",
}
LINK_TYPES = {
    "telegra.ph": "nofollow_anchor",
    "graph.org": "nofollow_anchor",
    "glanote": "nofollow_anchor",
    "notes.io": "text_mention",
    "envs.sh": "text_mention",
}
# Per-run caps chosen to respect platform rate limits and stay well inside the
# GitHub Actions job timeout. Each platform still has its own 10,000 target.
PLATFORM_CAPS = {
    "telegra.ph": 220,
    "graph.org": 80,
    "notes.io": 80,
    "envs.sh": 160,
    "glanote": 10,
}
GLANOTE_API = "https://glanote.com/api/articles"
NOTES_API = "https://notes.io/short.php"
ENVS_API = "https://envs.sh"
BROWSER_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0 Safari/537.36"
BJ = datetime.timezone(datetime.timedelta(hours=8))
RATE_LIMIT_RE = re.compile(r"HTTP (429|500|502|503|504|529)|FLOOD_WAIT|rate.?limit|too many", re.I)


class FloodWait(Exception):
    def __init__(self, seconds):
        super().__init__("FLOOD_WAIT_%s" % seconds)
        self.seconds = seconds


def now_iso():
    return datetime.datetime.now(BJ).isoformat(timespec="seconds")


def log(*parts):
    print(*parts, flush=True)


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


def get_article(idx):
    base = MASS_ARTICLES[idx % len(MASS_ARTICLES)]
    if idx < len(MASS_ARTICLES):
        return base
    a = dict(base)
    a["title"] = base["title"] + "（工程选型补充）"
    a["desc"] = "补充说明：" + base["desc"]
    return a


def article_links(a):
    return {
        "article": "%s/articles/%s/" % (SITE, a["slug"]),
        "product": "%s/products/%s/" % (SITE, PSLUG[a["p"]]),
        "solution": "%s/solutions/%s/" % (SITE, a["solution"]),
        "home": SITE + "/",
    }


def build_nodes(a):
    links = article_links(a)
    nodes = [{"tag": "p", "children": [a["desc"]]}]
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
        {"tag": "a", "attrs": {"href": links["article"]}, "children": [a["title"]]},
    ]})
    nodes.append({"tag": "p", "children": [
        "对应机型：",
        {"tag": "a", "attrs": {"href": links["product"]}, "children": ["%s %dkW 无局放变频电源" % (a["model"], a["p"])]},
        "；试验方案：",
        {"tag": "a", "attrs": {"href": links["solution"]}, "children": ["%s试验方案" % a["sp"]]},
    ]})
    nodes.append({"tag": "p", "children": [
        "济南能华机电官网：",
        {"tag": "a", "attrs": {"href": links["home"]}, "children": ["无局放变频电源"]},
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




def create_envs(article):
    text = build_plain(article)
    boundary = "----nenghua-envs-%s" % int(time.time() * 1000)
    filename = "wufang-%s.txt" % article["slug"][:80]
    body = bytearray()
    body.extend(("--%s\r\n" % boundary).encode())
    body.extend(('Content-Disposition: form-data; name="file"; filename="%s"\r\n' % filename).encode())
    body.extend(b"Content-Type: text/plain; charset=utf-8\r\n\r\n")
    body.extend(text.encode("utf-8"))
    body.extend(("\r\n--%s--\r\n" % boundary).encode())
    req = urllib.request.Request(ENVS_API, data=bytes(body), headers={
        "Content-Type": "multipart/form-data; boundary=%s" % boundary,
        "User-Agent": BROWSER_UA,
    })
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            out = r.read().decode("utf-8", "replace").strip()
    except urllib.error.HTTPError as e:
        err = e.read().decode("utf-8", "replace")[:200]
        raise RuntimeError("HTTP %s: %s" % (e.code, err))
    if "envs.sh/" not in out:
        raise RuntimeError("envs.sh response missing url: %s" % out[:200])
    m = re.search(r"https://envs\.sh/[A-Za-z0-9._-]+", out)
    if not m:
        raise RuntimeError("envs.sh url parse failed: %s" % out[:200])
    return m.group(0)


def create_page(platform, token, article):
    if platform in API_BASE:
        return create_telegraph_page(platform, token, article)
    if platform == "glanote":
        return create_glanote(article)
    if platform == "notes.io":
        return create_notesio(article)
    if platform == "envs.sh":
        return create_envs(article)
    raise RuntimeError("unknown platform: %s" % platform)


def new_platform_state(target):
    return {"target": target, "success": 0, "done": [], "next_index": 0, "failed": []}


def load_state(path, platforms, target):
    if os.path.exists(path):
        try:
            s = json.load(open(path, encoding="utf-8"))
        except Exception:
            s = {}
    else:
        s = {}
    s.setdefault("target_per_platform", target)
    s.setdefault("started_at", now_iso())
    s.setdefault("platforms", {})
    for p in platforms:
        ps = s["platforms"].setdefault(p, new_platform_state(int(s.get("target_per_platform", target))))
        ps.setdefault("target", int(s.get("target_per_platform", target)))
        ps.setdefault("done", [])
        ps.setdefault("next_index", 0)
        ps.setdefault("failed", [])
        done = sorted(set(int(x) for x in ps["done"]))
        ps["done"] = done
        ps["success"] = len(done)
        ps["failed"] = [int(x) for x in ps.get("failed", []) if int(x) not in set(done)]
    return s


def save_state(path, s):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    s["updated_at"] = now_iso()
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(s, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def write_results(prefix, run_id, records):
    os.makedirs(RESULTS_DIR, exist_ok=True)
    out = os.path.join(RESULTS_DIR, "%s_%s.json" % (prefix, run_id))
    tmp = out + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=1)
    os.replace(tmp, out)
    return out


def is_goal_reached(state, state_platforms):
    target = int(state.get("target_per_platform", TARGET_PER_PLATFORM))
    for p in state_platforms:
        ps = state.get("platforms", {}).get(p, {})
        if len(set(ps.get("done", []))) < int(ps.get("target", target)):
            return False
    return True


def parse_caps(text):
    caps = dict(PLATFORM_CAPS)
    if not text:
        return caps
    for item in text.split(","):
        item = item.strip()
        if not item or "=" not in item:
            continue
        k, v = item.split("=", 1)
        try:
            caps[k.strip()] = int(v.strip())
        except Exception:
            pass
    return caps


def process_platform(platform, state, state_path, token_box, caps, run_results, results_prefix, run_id, dry_run):
    ps = state["platforms"][platform]
    target = int(ps.get("target", state.get("target_per_platform", TARGET_PER_PLATFORM)))
    done = set(int(x) for x in ps.get("done", []))
    failed = [int(x) for x in ps.get("failed", []) if int(x) not in done]
    ps["done"] = sorted(done)
    ps["failed"] = failed
    ps["success"] = len(done)
    cap = int(caps.get(platform, PLATFORM_CAPS.get(platform, 10)))
    slots = 0
    if len(done) >= target:
        log("PLATFORM_DONE %s %d/%d" % (platform, len(done), target))
        return 0
    if dry_run:
        idx = None
        for x in failed:
            if x not in done:
                idx = x
                break
        if idx is None:
            x = int(ps.get("next_index", 0))
            while x < target and x in done:
                x += 1
            idx = x if x < target else None
        log("DRY %s success=%d/%d next_index=%d failed=%d cap=%d next_candidate=%s"
            % (platform, len(done), target, ps.get("next_index", 0), len(failed), cap, idx))
        return 0

    disabled = False
    published = 0

    def get_token():
        if platform not in API_BASE:
            return None
        if not token_box.get(platform):
            token_box[platform] = create_token(platform)
        return token_box[platform]

    def record_success(idx, url):
        nonlocal published, slots
        done.add(idx)
        if idx in failed:
            failed.remove(idx)
        ps["done"] = sorted(done)
        ps["failed"] = failed
        ps["success"] = len(done)
        a = get_article(idx)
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
        write_results(results_prefix, run_id, run_results)
        save_state(state_path, state)
        published += 1
        slots += 1
        log("OK %s %d/%d idx=%d %s %s" % (platform, len(done), target, idx + 1, url, rec["article_url"]))

    # 1) Retry previously failed indices first (once each per run).
    for idx in list(failed):
        if disabled or slots >= cap:
            break
        if idx in done:
            failed.remove(idx)
            continue
        try:
            url = create_page(platform, get_token(), get_article(idx))
            record_success(idx, url)
        except FloodWait as e:
            log("FLOODWAIT %s %s" % (platform, e))
            disabled = True
            break
        except Exception as e:
            msg = str(e)
            log("RETRY_FAIL %s idx=%d %s" % (platform, idx + 1, msg[:180]))
            if RATE_LIMIT_RE.search(msg):
                disabled = True
                break
            slots += 1

    # 2) Publish next unseen indices sequentially from the platform cursor.
    while not disabled and slots < cap:
        idx = int(ps.get("next_index", 0))
        while idx < target and idx in done:
            idx += 1
        if idx >= target:
            ps["next_index"] = idx
            break
        ps["next_index"] = idx + 1
        try:
            url = create_page(platform, get_token(), get_article(idx))
            record_success(idx, url)
        except FloodWait as e:
            log("FLOODWAIT %s %s" % (platform, e))
            ps["next_index"] = idx
            disabled = True
            break
        except Exception as e:
            msg = str(e)
            if RATE_LIMIT_RE.search(msg):
                log("RATE_LIMIT %s idx=%d %s" % (platform, idx + 1, msg[:180]))
                ps["next_index"] = idx
                disabled = True
                break
            log("FAIL %s idx=%d %s" % (platform, idx + 1, msg[:180]))
            if idx not in failed:
                failed.append(idx)
            ps["failed"] = failed
            ps["next_index"] = idx + 1
            save_state(state_path, state)
            slots += 1
        time.sleep(1.2)

    ps["success"] = len(done)
    ps["done"] = sorted(done)
    ps["failed"] = failed
    save_state(state_path, state)
    log("PLATFORM_END %s published=%d success=%d/%d next_index=%d failed=%d"
        % (platform, published, len(done), target, ps.get("next_index", 0), len(failed)))
    return published


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--platforms", default="telegra.ph,graph.org,notes.io,glanote")
    ap.add_argument("--state", default=DEFAULT_STATE_PATH)
    ap.add_argument("--results-prefix", default="api_backlinks")
    ap.add_argument("--target", type=int, default=TARGET_PER_PLATFORM)
    ap.add_argument("--caps", default="")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    platforms = [p.strip() for p in args.platforms.split(",") if p.strip()]
    for p in platforms:
        if p not in LINK_TYPES:
            raise SystemExit("unknown platform: %s" % p)
    if len(MASS_ARTICLES) < args.target:
        raise SystemExit("article pool too small: %d < %d" % (len(MASS_ARTICLES), args.target))

    state_path = args.state if os.path.isabs(args.state) else os.path.join(ROOT, args.state)
    state = load_state(state_path, platforms, args.target)
    caps = parse_caps(args.caps)
    run_id = os.environ.get("GITHUB_RUN_ID", "") or datetime.datetime.now(BJ).strftime("%Y%m%d%H%M%S")
    token_box = {}
    run_results = []

    log("RUN_START platforms=%s target_each=%d state=%s caps=%s"
        % (",".join(platforms), args.target, os.path.relpath(state_path, ROOT),
           ",".join("%s=%d" % (p, caps.get(p, 0)) for p in platforms)))

    total_published = 0
    for p in platforms:
        total_published += process_platform(
            p, state, state_path, token_box, caps, run_results, args.results_prefix, run_id, args.dry_run
        )
    if not args.dry_run:
        save_state(state_path, state)
        log("RUN_DONE published=%d platforms=%s"
            % (total_published, json.dumps({p: state["platforms"][p].get("success", 0) for p in platforms}, ensure_ascii=False)))
        result_path = os.environ.get("RUN_RESULT_PATH")
        if result_path:
            try:
                with open(result_path, "w", encoding="utf-8") as f:
                    json.dump({"published": total_published, "platforms": platforms}, f)
            except Exception as e:
                log("WARN failed to write RUN_RESULT_PATH: %s" % e)
        if is_goal_reached(state, platforms):
            log("ALL_GOALS_REACHED %s" % platforms)
    return 0


if __name__ == "__main__":
    sys.exit(main())
