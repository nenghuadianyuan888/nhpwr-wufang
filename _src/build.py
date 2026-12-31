# -*- coding: utf-8 -*-
"""无局放变频电源站（wufang.nhpwr.com）静态站生成器。
用法: python3 build.py            # 生成到站点根目录（本文件上一级）
      python3 build.py --dry      # 只统计不写文件
"""
import os, sys, io, json, re, html, hashlib, datetime
from jinja2 import Environment, FileSystemLoader

SRC = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(SRC)
TPL = os.path.join(SRC, "templates")
sys.path.insert(0, SRC)

from site_data import HOST, SITE_URL, COMPANY as CO, PRODUCTS, product_params, SOLUTIONS_INDEX, ACCESSORIES, DOWNLOADS, ABOUT
from sol_data import SOLUTIONS
from cases_data import CASES
from faq_data import FAQS
from tech_data import CATS as TCATS, ARTICLES, EN_ARTICLES
from extra_products import EXTRA_PRODUCTS
from mass_articles import MASS_ARTICLES, MASS_INDEX
import daily_news

env = Environment(loader=FileSystemLoader(TPL), autoescape=False, trim_blocks=True, lstrip_blocks=True)

TODAY = daily_news.datetime.date.today()
TODAY_S = TODAY.isoformat()
BASELINE = "2026-12-31"  # 非新闻页面的固定更新日（改版时手动更新），避免每日 IndexNow 重复推送全部旧页
SCHEMA_TYPES = set()
_MASS_RENDERED = False
PAGES = []          # (lang, path, priority, changefreq, lastmod)

PROD_BY_SLUG = {p["slug"]: p for p in PRODUCTS}
PSLUG_MAP = {p["power"]: p["slug"] for p in PRODUCTS}
SOL_BY_SLUG = {s["slug"]: s for s in SOLUTIONS}

CASE_IMG = {c["slug"]: c["img"] for c in CASES}

ART_LIST = []
for (slug, cat, title, desc, kw, secs, *rest) in ARTICLES:
    rel = rest[0] if rest else []
    ART_LIST.append({"slug": slug, "cat": cat, "title": title, "desc": desc, "kw": kw, "secs": secs, "related": rel})
ART_BY_SLUG = {a["slug"]: a for a in ART_LIST}
CAT_NAME = {c[0]: c[1] for c in TCATS}
CAT_NAME_EN = {c[0]: c[2] for c in TCATS}

NEWS_ALL = daily_news.generate(until=TODAY)   # 升序

# 英文站实际存在的技术页路径（用于 hreflang / sitemap 互指，避免指向不存在的英文页）
EN_TECH_PATHS = {"/tech/"} | {"/tech/%s/" % c[0] for c in TCATS if any(a["cat"] == c[0] and a["slug"] in EN_ARTICLES for a in ART_LIST)} | {"/tech/%s/" % s for s in EN_ARTICLES}


def has_en_path(path):
    if path.startswith("/articles/"):
        return False
    if path.startswith("/tech/"):
        return path in EN_TECH_PATHS
    return True


# 同一话题在不同日期重复出现时，给标题/描述补充日期以消除重复 meta
def _uniquify_news(items):
    seen = {"title": set(), "title_en": set(), "desc": set(), "desc_en": set()}
    for n in items:
        d = n["date"]
        suffix_zh = "（%d月%d日）" % (d.month, d.day)
        suffix_en = " (%s)" % d.strftime("%b %d")
        for k, sfx in (("title", suffix_zh), ("title_en", suffix_en), ("desc", suffix_zh), ("desc_en", suffix_en)):
            v = n[k]
            if v in seen[k]:
                v = v + sfx
                n[k] = v
            seen[k].add(v)


_uniquify_news(NEWS_ALL)
NEWS_DESC = list(reversed(NEWS_ALL))

EN_FAQ = [(q_en, a_en) for (_c, _q, _a, q_en, a_en) in FAQS]
ZH_FAQ = [(q, a) for (_c, q, a, _qen, _aen) in FAQS]

STAT = {
    "updated": TODAY_S, "pages": 0, "sitemap_files": 1, "sitemap_date": TODAY_S, "schema_types": 0,
    "indexnow": "已推送", "llms": "已生成", "content_date": TODAY_S,
    "products": len(PRODUCTS), "news": len(NEWS_ALL), "tech": len(ART_LIST), "rss": "已生成",
}


def J(o):
    return json.dumps(o, ensure_ascii=False, separators=(",", ":"))


def add_schema(t):
    SCHEMA_TYPES.add(t)
    return t


def base_of(lang):
    return "" if lang == "zh" else "/en"


def url_of(lang, path):
    return base_of(lang) + path


def out_file(lang, path):
    """path 以 / 结尾(目录页) 或为 /404.html 之类。返回根目录下相对文件路径。"""
    p = (base_of(lang) + path).lstrip("/")
    if p == "" or p.endswith("/"):
        p += "index.html"
    return p


WRITTEN = set()


def write(rel, text, dry=False):
    if dry:
        return
    WRITTEN.add(rel.replace(os.sep, "/"))
    fp = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(fp), exist_ok=True)
    with io.open(fp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def org_jsonld(lang):
    add_schema("Organization")
    return {"@context": "https://schema.org", "@type": "Organization", "name": CO["name"], "alternateName": CO["en"] if lang == "zh" else CO["short"],
            "url": SITE_URL + "/", "logo": SITE_URL + "/assets/logo.svg", "telephone": CO["tel"], "email": CO["email"],
            "address": {"@type": "PostalAddress", "streetAddress": CO["addr"] if lang == "zh" else CO["addr_en"], "addressLocality": "Jinan", "addressRegion": "Shandong", "addressCountry": "CN"},
            "contactPoint": {"@type": "ContactPoint", "telephone": CO["tel"], "email": CO["email"], "contactType": "sales", "availableLanguage": ["zh-CN", "en"]}}


def bc_jsonld(lang, crumb):
    add_schema("BreadcrumbList")
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": c["name"], "item": SITE_URL + url_of(lang, c["url"])} for i, c in enumerate(crumb)]}


def render(tpl, lang, path, nav_on, title, desc, keywords=None, jsonld=None, og_image=None, og_type="website", extra=None):
    base = base_of(lang)
    canonical = SITE_URL + url_of(lang, path)
    alt_zh = SITE_URL + path
    alt_en = (SITE_URL + "/en" + path) if (lang == "en" or has_en_path(path)) else ""
    if lang == "zh":
        alt_other = alt_en if alt_en else SITE_URL + "/en/"
    else:
        alt_other = alt_zh
    ctx = {
        "lang": lang, "base": base, "co": CO, "site_url": SITE_URL, "host": HOST,
        "nav_on": nav_on, "title": title, "desc": desc, "keywords": keywords or "",
        "canonical": canonical, "alt_zh": alt_zh, "alt_en": alt_en,
        "alt_other": alt_other,
        "jsonld": [J(x) for x in (jsonld or [])], "og_image": og_image or "/assets/img/hero.webp", "og_type": og_type,
        "stat": STAT, "year": TODAY.year,
    }
    if extra:
        ctx.update(extra)
    return env.get_template(tpl).render(**ctx)


def record(lang, path, prio="0.6", freq="weekly", lastmod=None):
    PAGES.append((lang, path, prio, freq, lastmod or BASELINE))


def prod_card(p, lang):
    return p


def hot_news_list(lang, n=5):
    src = ART_LIST if lang == "zh" else [a for a in ART_LIST if a["slug"] in EN_ARTICLES]
    return [{"slug": a["slug"], "title": a["title"] if lang == "zh" else EN_ARTICLES[a["slug"]][0]} for a in src[:n]]


# ------------------------------------------------------------------ HOME
def build_home():
    for lang in ("zh", "en"):
        base = base_of(lang)
        z = lang == "zh"
        sols = [{"slug": s["slug"], "name": s["name"] if z else s["name_en"], "brief": s["brief"] if z else s["brief_en"], "img": s["img"]} for s in SOLUTIONS]
        cases = [{"slug": c["slug"], "title": c["title"] if z else c["title_en"] if "title_en" in c else c["title"], "model": c["model"], "power": c["power"], "brief": c["brief"]} for c in CASES]
        news = [{"slug": n["slug"], "date": n["date"].isoformat(), "title": n["title"] if z else n["title_en"], "cat_name": "资讯" if z else "News"} for n in NEWS_DESC[:6]]
        techsrc = ART_LIST if z else [a for a in ART_LIST if a["slug"] in EN_ARTICLES]
        tech = [{"slug": a["slug"], "title": a["title"] if z else EN_ARTICLES[a["slug"]][0], "cat_name": CAT_NAME[a["cat"]] if z else CAT_NAME_EN[a["cat"]]} for a in techsrc[:6]]
        faqs = ZH_FAQ[:6] if z else EN_FAQ[:6]
        title = ("无局放变频电源_无局放变频电源厂家_10-300kW感应耐压局放试验电源 - 济南能华机电" if z
                 else "Partial Discharge Free VFD Power Supply 10–300 kW | Nenghua Power")
        desc = ("济南能华机电生产无局放变频电源，功率 10kW–300kW，输出 0–800V、45–500Hz，局放量 ≤10pC，用于变压器、互感器、电缆、GIS 感应耐压与局部放电试验，支持非标定制与成套供货。" if z
                else "Partial-discharge-free variable frequency power supplies from 10 to 300 kW, 0–800 V, 45–500 Hz, PD ≤10 pC, for transformer, cable and GIS induced withstand and PD testing.")
        kw = "无局放变频电源,无局放变频电源厂家,变频电源,感应耐压电源,局部放电试验电源,串联谐振电源,济南能华机电" if z else "partial discharge free vfd power supply, pd free test source, variable frequency power supply"
        ld = [org_jsonld(lang), {"@context": "https://schema.org", "@type": add_schema("WebSite"), "name": "无局放变频电源" if z else "PD-Free VFD Power Supply", "url": SITE_URL + url_of(lang, "/"), "inLanguage": "zh-CN" if z else "en",
              "potentialAction": {"@type": "SearchAction", "target": SITE_URL + url_of(lang, "/products/") + "?q={search_term_string}", "query-input": "required name=search_term_string"}}]
        h = render("home.html", lang, "/", "home", title, desc, kw, ld, extra={
            "feat_products": PRODUCTS, "sols": sols, "cases": cases, "home_news": news, "home_tech": tech, "home_faq": faqs,
        })
        write(out_file(lang, "/"), h)
        record(lang, "/", "1.0", "daily")


# ------------------------------------------------------------------ PRODUCTS
EN_PARAM_LABELS = ["Model", "Rated capacity", "Input supply", "Output voltage", "Frequency range", "Rated PD level", "THD", "Voltage stability", "Frequency stability", "Efficiency", "Control", "Regulation", "Protection", "Dielectric strength", "Insulation resistance", "Cooling", "Ambient", "Dimensions"]


def product_faqs(p, lang):
    z = lang == "zh"
    out = []
    if z:
        out.append(("%s 的输出电压和频率是多少？" % p["model"], "输出三相四线+地线隔离 0–800V（L-N），频率 45–500Hz 连续可调、0.1Hz 步进（可定制 20–300Hz），三相独立 H 桥正弦波输出，失真度 ≤3%。"))
        out.append(("%s 适合什么试品？" % p["model"], "适合%s等试品的感应耐压、工频耐压与局部放电试验；可配励磁变压器、补偿电抗器、电容分压器与局放仪成套供货。" % p["apps"]))
        out += [(x[1], x[2]) for x in (FAQS[6], FAQS[11], FAQS[20])]
    else:
        out.append(("What are the output voltage and frequency of %s?" % p["model"], "Isolated three-phase four-wire 0–800 V (L-N), 45–500 Hz in 0.1 Hz steps (optional 20–300 Hz), THD ≤3%."))
        out.append(("What specimens suit %s?" % p["model"], "Induced withstand, power-frequency withstand and PD tests for %s, supplied with excitation transformer, reactor, divider and PD detector." % p["apps_en"]))
        out += [EN_FAQ[6], EN_FAQ[11], EN_FAQ[20]]
    return out


def build_products():
    for lang in ("zh", "en"):
        z = lang == "zh"
        # list
        title = "无局放变频电源产品中心_10kW-300kW 八功率段 - 能华机电" if z else "PD-Free VFD Products 10–300 kW — Nenghua"
        desc = "NHJF3 系列无局放变频电源 8 个功率段：10/20/30/50/100/150/200/300kW，0–800V 隔离输出、45–500Hz、局放 ≤10pC，附配套设备与选型说明。" if z else "NHJF3 series PD-free VFDs in 8 ratings from 10 to 300 kW, isolated 0–800 V, 45–500 Hz, PD ≤10 pC."
        cr = [{"name": "首页" if z else "Home", "url": "/"}, {"name": "产品中心" if z else "Products", "url": "/products/"}]
        ld = [org_jsonld(lang), bc_jsonld(lang, cr), {"@context": "https://schema.org", "@type": add_schema("ItemList"), "itemListElement": [
              {"@type": "ListItem", "position": i + 1, "url": SITE_URL + url_of(lang, "/products/%s/" % p["slug"]), "name": "%s %s" % (p["model"], "")} for i, p in enumerate(PRODUCTS)]}]
        h = render("products_list.html", lang, "/products/", "products", title, desc, "无局放变频电源型号,NHJF3,10kW无局放变频电源,100kW无局放变频电源" if z else "PD-free VFD models",
                   ld, extra={"banner_title": "无局放变频电源产品中心" if z else "PD-Free VFD Power Supplies", "banner_sub": ("NHJF3 系列涵盖 10 / 20 / 30 / 50 / 100 / 150 / 200 / 300kW，同一电气制式，按试品容量对号入座" if z else "NHJF3 series in 10 / 20 / 30 / 50 / 100 / 150 / 200 / 300 kW with identical electrical format"),
                                "items": PRODUCTS, "accessories": [{"name": a["name"] if z else a["name_en"], "role": a["role"] if z else a["role"], "spec": a["spec"]} for a in ACCESSORIES],
                                "extra_products": [{"slug": x["slug"], "name": x["name"] if z else x["name_en"], "tag": x["tag"] if z else x["tag_en"], "brief": x["brief"] if z else x["brief_en"], "spec_short": x["spec_short"], "img": x["img"]} for x in EXTRA_PRODUCTS],
                                "hot_news": hot_news_list(lang)})
        write(out_file(lang, "/products/"), h)
        record(lang, "/products/", "0.9", "weekly")

        for p in PRODUCTS:
            path = "/products/%s/" % p["slug"]
            cr = [{"name": "首页" if z else "Home", "url": "/"}, {"name": "产品中心" if z else "Products", "url": "/products/"},
                  {"name": p["model"], "url": path}]
            params = product_params(p)
            if z:
                ptitle = "%s %dkW 无局放变频电源_技术参数_价格 - 能华机电" % (p["model"], p["power"])
                pdesc = "%s %s 技术参数：%s" % (p["model"], p["desc"], p["apps"])
                kw = "%s,%dkW无局放变频电源,无局放变频电源参数" % (p["model"], p["power"])
                overview = [
                    "%s 是济南能华机电设备有限公司 NHJF3 系列 %dkW 无局放变频电源。输入三相三线+地线 380V±10%% 50/60Hz，输出三相四线+地线全隔离 0–800V（L-N），频率 %s 连续可调，额定局放量 ≤10pC，波形失真度 ≤3%%。" % (p["model"], p["power"], p["freq"]),
                    "整机采用三相独立 H 桥 SPWM 逆变、隔离变压器输出与外置无局放滤波器，适用于%s的感应耐压、工频耐压和局部放电试验；可与无局放励磁变压器、补偿电抗器、电容分压器、局放仪成套供货。" % p["apps"],
                ]
                principle = [
                    "主回路为“整流 + 三相独立 H 桥 SPWM 逆变 + 隔离输出”：380V 三相输入经整流形成直流母线，三套 H 桥分别调制出对称三相正弦波，经 LC 滤波与外置无局放滤波器后由隔离变压器输出 0–800V。",
                    "控制系统以 10 寸触摸屏为人机界面，支持手动调频/升压与自动调谐；输出电压、电流、频率采样经光纤回传，输入输出完全隔离，试品击穿不反灌。",
                ]
                principle_steps = ["三相整流与直流母线滤波", "三相独立 H 桥 SPWM 逆变（载波 5–10kHz）", "LC 滤波与外置无局放滤波器", "隔离变压器升压输出 0–800V", "电压/电流/频率闭环控制", "过流、短路、过载、过热保护"]
                design = ["三相独立 H 桥，天然支持三相不平衡试品", "输出全隔离（三相四线+地线），输入输出光纤隔离", "外置无局放滤波器，插入损耗 ≥40dB@20kHz", "10 寸触摸屏，手动/自动两种模式，0.1Hz 步进", "机柜强弱电分区，屏蔽走线，单点接地", "同系列支持并机扩容至 600kW"]
                select = ["按试品电容量、试验电压与频率计算 Q=2πfCU²，再乘 1.2–1.3 倍余量。", "本机型额定 %dkW，适用于%s。" % (p["power"], p["apps"]), "大电容试品可配补偿电抗器，在试验频率附近谐振，电源只需提供回路损耗。", "现场供电容量应 ≥ %d kVA（三相 380V），电压偏差 ±10%%。" % int(p["power"] * 1.3), "需要 20–300Hz、≤5pC 或并机时，请在订货技术协议中注明。"]
                install = ["设备就位后先接保护地，接地电阻 ≤1Ω，再接入三相 380V 输入。", "输出接励磁变压器低压侧，励磁变高压接试品，试品低压端与外壳接地。", "上电自检，检查触摸屏无报警后，先空载升压核对电压、频率显示。", "接试品前测量背景局放，应 ≤5pC。", "按试验方案升压、保持、记录，结束后降压回零、断电、放电接地。", "每 3 个月清理滤网，每 6 个月检查端子紧固与绝缘电阻。"]
                apps = [("电力变压器", "感应耐压、局部放电", "transformer", "变压器感应耐压方案"), ("干式/油浸变压器出厂试验", "感应耐压、局放", "transformer", "变压器试验方案"), ("GIS 组合电器", "工频耐压、局放", "gis", "GIS 试验方案"), ("交联电缆", "交流耐压（谐振）", "cable", "电缆耐压方案")]
            else:
                ptitle = "%s %d kW Partial-Discharge-Free VFD Power Supply | Nenghua" % (p["model"], p["power"])
                pdesc = "%s: %d kW PD-free VFD, 380 V input, isolated 0–800 V, 45–500 Hz, PD ≤10 pC, THD ≤3%%. For %s." % (p["model"], p["power"], p["apps_en"])
                kw = "%s, %d kW PD-free VFD, partial discharge free power supply" % (p["model"], p["power"])
                overview = [
                    "%s is a %d kW partial-discharge-free variable frequency power supply of the NHJF3 series by Jinan Nenghua. Input 380 V ±10%% three-phase, isolated 0–800 V (L-N) output, %s, rated PD ≤10 pC, THD ≤3%%." % (p["model"], p["power"], p["freq_en"]),
                    "Three independent H-bridge inverters, an isolation output transformer and an external PD-free filter make it suitable for induced withstand, power-frequency withstand and partial discharge testing of %s." % p["apps_en"],
                ]
                principle = [
                    "The main circuit rectifies 380 V three-phase mains, inverts with three independent H-bridges, filters through LC and an external PD-free filter, and delivers an isolated 0–800 V output.",
                    "A 10-inch touch screen provides manual frequency/voltage control or automatic tuning; feedback signals are transmitted over fibre optics for full isolation.",
                ]
                principle_steps = ["Three-phase rectifier and DC bus", "Three independent H-bridge SPWM inverters", "LC and external PD-free filter", "Isolation transformer 0–800 V output", "Closed-loop voltage/current/frequency control", "Overcurrent, short-circuit, overload and over-temperature protection"]
                design = ["Independent H-bridges for unbalanced specimens", "Fully isolated three-phase four-wire + PE output", "External PD filter ≥40 dB insertion loss at 20 kHz", "10-inch touch screen, 0.1 Hz steps", "Segregated power/control compartments with shielded wiring", "Parallelable up to 600 kW in the same series"]
                select = ["Calculate Q = 2πfCU² and apply a 1.2–1.3 margin.", "This rating suits %s." % p["apps_en"], "Add compensation reactors for large capacitance.", "Site supply should be at least %d kVA." % int(p["power"] * 1.3), "20–300 Hz, ≤5 pC or paralleling available on request."]
                install = ["Earth the cabinet first (≤1 Ω), then connect 380 V input.", "Connect output to excitation transformer LV side; earth specimen.", "Run self-test and verify voltage/frequency readings at no load.", "Measure background PD (≤5 pC) before connecting the specimen.", "Ramp, hold and record; reduce to zero, switch off, discharge and earth.", "Clean filters every 3 months; check terminals every 6 months."]
                apps = [("Power transformer", "Induced withstand, PD", "transformer", "Transformer solution"), ("GIS", "Withstand, PD", "gis", "GIS solution"), ("XLPE cable", "AC withstand (resonance)", "cable", "Cable solution"), ("Switchgear", "Power-frequency withstand", "switchgear", "Switchgear solution")]

            plist = [(EN_PARAM_LABELS[i] if (not z) else k, (v if z else re.sub(r"[\u4e00-\u9fff]+", "", v) or v), (r if z else ("ok" if r == "ok" else r))) for i, (k, v, r) in enumerate(params)]
            if not z:
                # 英文参数表使用英文值
                plist = [
                    ("Model", p["model"], "ok"), ("Rated capacity", "%d kW / %d kVA" % (p["power"], p["power"]), "ok"),
                    ("Input supply", "3-phase 3-wire + PE, 380 V ±10%, 50/60 Hz", "ok"), ("Output voltage", "3-phase 4-wire + PE, isolated 0–800 V (L-N)", "ok"),
                    ("Frequency range", "45–500 Hz, 0.1 Hz steps", "optional 20–300 Hz"), ("Rated PD level", "≤10 pC (source side)", "optional ≤5 pC"),
                    ("THD", "≤3% (resistive load)", "ok"), ("Voltage stability", "≤±1%", "ok"), ("Frequency stability", "≤±0.01%", "ok"),
                    ("Efficiency", "≥85%", "at rated load"), ("Control", "10-inch touch screen, manual/auto tuning", "PLC/SCADA optional"),
                    ("Regulation", "Three independent H-bridge SPWM, isolation transformer", "ok"), ("Protection", "Overcurrent, short-circuit, overload, over-temperature", "ok"),
                    ("Dielectric strength", "AC 1500 V / 1 min", "ok"), ("Insulation resistance", "≥20 MΩ (DC 1000 V)", "ok"),
                    ("Cooling", p["cooling_en"], "parallel option"), ("Ambient", "-20 to 45 °C, ≤90% RH, ≤2000 m", "high altitude optional"),
                    ("Dimensions", "Standard 19-inch cabinets (by rating)", "per technical agreement"),
                ]
            faqs = product_faqs(p, lang)
            related_tech = [a for a in ART_LIST if p["slug"] in a["related"] and (z or a["slug"] in EN_ARTICLES)][:4] or [a for a in ART_LIST if a["cat"] == "test" and (z or a["slug"] in EN_ARTICLES)][:4]
            rel_prod = [q for q in PRODUCTS if q["slug"] != p["slug"]][:4]
            ld = [org_jsonld(lang), bc_jsonld(lang, cr),
                  {"@context": "https://schema.org", "@type": add_schema("Product"), "name": "%s %dkW %s" % (p["model"], p["power"], "无局放变频电源" if z else "PD-free VFD power supply"),
                   "model": p["model"], "sku": p["model"], "brand": {"@type": "Brand", "name": "能华" if z else "Nenghua"},
                   "description": pdesc, "image": SITE_URL + "/assets/img/p/%s.webp" % p["img"],
                   "manufacturer": {"@type": "Organization", "name": CO["name"]},
                   "url": SITE_URL + url_of(lang, path),
                   "additionalProperty": [{"@type": "PropertyValue", "name": k, "value": v} for k, v, _r in plist]}]
            h = render("product.html", lang, path, "products", ptitle, pdesc, kw, ld, og_image="/assets/img/p/%s.webp" % p["img"], og_type="product", extra={
                "p": dict(p, desc=p["desc"], desc_en="%d kW PD-free VFD: 380 V ±10%% input, isolated 0–800 V (L-N) output, 45–500 Hz, PD ≤10 pC, THD ≤3%%, for %s." % (p["power"], p["apps_en"]), freq_en=p["freq_en"]), "overview": overview, "principle": principle, "principle_steps": principle_steps,
                "design": design, "select": select, "install": install, "params": plist, "app_rows": apps, "faqs": faqs,
                "related_products": rel_prod, "related_tech": [{"slug": a["slug"], "title": a["title"] if z else EN_ARTICLES.get(a["slug"], (a["title"],))[0]} for a in related_tech],
            })
            write(out_file(lang, path), h)
            record(lang, path, "0.9", "monthly")


# ------------------------------------------------------------------ SPECIAL PRODUCT PAGES
def build_special():
    for lang in ("zh", "en"):
        z = lang == "zh"
        # ---- selection
        path = "/products/selection/"
        rows = "".join("<tr><td><a href='%s'>%s</a></td><td>%d kW</td><td>0–800V</td><td>45–500Hz</td><td>≤10pC</td><td>%s</td></tr>" % (url_of(lang, "/products/%s/" % p["slug"]), p["model"], p["power"], p["apps"] if z else p["apps_en"]) for p in PRODUCTS)
        if z:
            b = """
<p>本页汇总 NHJF3 系列 8 个功率段的选型参数，并给出按试品计算容量的方法，帮助快速确定型号。</p>
<h2>一、选型计算公式</h2>
<p>试验容量 Q = 2πf·C·U²。当 C 取 μF、U 取 kV、f 取 Hz 时，Q 的单位为 kVA：Q(kVA) ≈ 2πf·C·U² ÷ 1000。</p>
<div class="table-wrap"><table class="spec-table"><tr><th>符号</th><th>含义</th><th>单位</th><th>说明</th></tr>
<tr><td>f</td><td>试验频率</td><td>Hz</td><td>感应耐压 100–200Hz，电缆谐振 20–60Hz，GIS 45–300Hz</td></tr>
<tr><td>C</td><td>试品电容量</td><td>μF</td><td>1μF = 1000nF = 10⁶pF，注意单位换算</td></tr>
<tr><td>U</td><td>试验电压</td><td>kV</td><td>加在试品高压端的相对地电压</td></tr>
<tr><td>Q</td><td>试品视在功率</td><td>kVA</td><td>电源额定容量 ≥ Q × 1.2–1.3 倍</td></tr></table></div>
<h2>二、功率段选型对照</h2>
<div class="table-wrap"><table class="spec-table"><tr><th>型号</th><th>额定容量</th><th>输出</th><th>频率</th><th>局放</th><th>典型试品</th></tr>%s</table></div>
<h2>三、容量算例</h2>
<ul>
<li>110kV 干式变压器：C=0.05μF，U=40kV，f=150Hz → Q≈75kVA → 选 NHJF3-100K。</li>
<li>110kV 电缆 1km：C≈0.15μF，U=110kV，f=30Hz → Q≈342kVA，谐振后电源仅需 50kW → 选 NHJF3-50K + 电抗器组。</li>
<li>220kV GIS 单间隔：C≈600pF，U=368kV，f=150Hz → Q≈76kVA → 选 NHJF3-100K。</li>
<li>10kV 电流互感器：C≈0.005μF，U=3kV，f=150Hz → Q<0.1kVA，考虑励磁特性 → 选 NHJF3-20K。</li>
</ul>
<h2>四、除容量外还要确认的 5 项</h2>
<ol>
<li>频率范围：常规 45–500Hz；电缆为主选 20–300Hz。</li>
<li>局放等级：常规 ≤10pC；110kV 以上变压器出厂或科研选 ≤5pC。</li>
<li>冷却方式：150kW 以上建议水冷，便于连续运行。</li>
<li>配套设备：励磁变压器变比与容量、补偿电抗器电感与电流、电容分压器电压与电容量、局放仪灵敏度。</li>
<li>现场供电：输入容量 ≥ 电源额定 ×1.3，电压 380V±10%%。</li>
</ol>
<h2>五、选型常见问题</h2>
<div class="faq">%s</div>
""" % (rows, "".join("<details><summary>%s</summary><div class='ans'>%s</div></details>" % (q, a) for q, a in [(x[1], x[2]) for x in (FAQS[6], FAQS[7], FAQS[8], FAQS[9], FAQS[10])]))
            title = "无局放变频电源选型参数对照表_容量计算公式 - 能华机电"
            sub = "8 个功率段参数对照、容量计算公式 Q=2πfCU² 与算例"
        else:
            b = """
<p>This page summarises the eight NHJF3 ratings and the calculation method for sizing a partial-discharge-free VFD.</p>
<h2>1. Capacity formula</h2><p>Q = 2πf·C·U² (C in μF, U in kV, f in Hz → Q in kVA: Q ≈ 2πf·C·U² ÷ 1000).</p>
<h2>2. Rating table</h2><div class="table-wrap"><table class="spec-table"><tr><th>Model</th><th>Power</th><th>Output</th><th>Frequency</th><th>PD</th><th>Typical specimens</th></tr>%s</table></div>
<h2>3. Worked examples</h2><ul><li>110 kV dry transformer: C=0.05 μF, U=40 kV, f=150 Hz → 75 kVA → NHJF3-100K.</li><li>110 kV cable 1 km: C≈0.15 μF, U=110 kV, f=30 Hz → 342 kVA, ~50 kW after resonance → NHJF3-50K + reactors.</li><li>220 kV GIS bay: C≈600 pF, U=368 kV, f=150 Hz → 76 kVA → NHJF3-100K.</li></ul>
<h2>4. FAQ</h2><div class="faq">%s</div>
""" % (rows, "".join("<details><summary>%s</summary><div class='ans'>%s</div></details>" % (q, a) for q, a in [EN_FAQ[6], EN_FAQ[7], EN_FAQ[8], EN_FAQ[9]]))
            title = "PD-Free VFD Selection Table & Capacity Formula | Nenghua"
            sub = "Eight ratings, capacity formula Q=2πfCU² and worked examples"
        cr = [{"name": "首页" if z else "Home", "url": "/"}, {"name": "产品中心" if z else "Products", "url": "/products/"}, {"name": "选型参数对照表" if z else "Selection table", "url": path}]
        ld = [org_jsonld(lang), bc_jsonld(lang, cr)]
        h = render("page.html", lang, path, "products", title, sub, "无局放变频电源选型,选型参数表,试验容量计算" if z else "PD-free VFD selection", ld, extra={
            "crumb": cr, "banner_title": "选型参数对照表" if z else "Selection table", "banner_sub": sub, "body": b, "banner_cut": "prod-selection",
            "side_products": PRODUCTS, "hot_news": hot_news_list(lang)})
        write(out_file(lang, path), h); record(lang, path, "0.8", "monthly")

        # ---- custom
        path = "/products/custom/"
        if z:
            b = """<p>标准 NHJF3 系列覆盖 10–300kW、0–800V、45–500Hz，如现场有特殊要求，可在标准平台基础上进行非标定制，交期 25–45 个工作日。</p>
<h2>可定制项目</h2><div class="table-wrap"><table class="spec-table">
<tr><th>项目</th><th>标准范围</th><th>可定制范围</th></tr>
<tr><td>额定容量</td><td>10–300kW</td><td>并机扩容至 600kW，或特殊容量</td></tr>
<tr><td>输出电压</td><td>0–800V（L-N）</td><td>0–1200V 或按协议</td></tr>
<tr><td>频率范围</td><td>45–500Hz</td><td>20–300Hz 或更低</td></tr>
<tr><td>局放等级</td><td>≤10pC</td><td>≤5pC</td></tr>
<tr><td>冷却方式</td><td>风冷 / 水冷</td><td>按现场条件选择</td></tr>
<tr><td>结构形式</td><td>19 寸标准机柜</td><td>车载、防爆、高海拔、户外箱变</td></tr>
<tr><td>控制方式</td><td>10 寸触摸屏</td><td>PLC、上位机、远程通讯</td></tr>
<tr><td>器件品牌</td><td>品牌物料</td><td>按协议指定 IGBT/触摸屏/控制器品牌</td></tr>
</table></div>
<h2>非标定制流程</h2>
<ol><li>提交需求：试品参数、使用环境、特殊功能要求。</li><li>技术评审：48 小时内答复可行性与初步方案。</li><li>报价与技术协议：明确参数、验收条件、交期与质保。</li><li>设计生产：原理图、结构图确认后投产。</li><li>出厂试验：24h 老化、局放实测、附试验报告。</li><li>交付与培训。</li></ol>
<h2>典型非标案例</h2><ul><li>车载式 150kW 水冷无局放变频电源，用于电缆耐压试验车。</li><li>0–1200V 输出机型，用于特殊试品的感应耐压。</li><li>两台 300kW 并机至 600kW，用于 500kV 变压器试验。</li><li>高海拔（≤3500m）降容设计，用于西北变电站现场试验。</li></ul>"""
        else:
            b = """<p>The standard NHJF3 series covers 10–300 kW, 0–800 V, 45–500 Hz. Custom designs are available on the same platform with 25–45 working days lead time.</p>
<h2>Options</h2><ul><li>Parallel to 600 kW or special ratings</li><li>Output 0–1200 V</li><li>Frequency 20–300 Hz or lower</li><li>PD ≤5 pC</li><li>Mobile, explosion-proof, high-altitude or outdoor enclosures</li><li>PLC / SCADA / remote communication</li><li>Specified component brands</li></ul>
<h2>Process</h2><ol><li>Send specimen data and requirements.</li><li>Technical review within 48 h.</li><li>Quotation and technical agreement.</li><li>Design and production.</li><li>Factory test: 24 h burn-in and PD report.</li><li>Delivery and training.</li></ol>"""
        cr = [{"name": "首页" if z else "Home", "url": "/"}, {"name": "产品中心" if z else "Products", "url": "/products/"}, {"name": "非标定制" if z else "Custom design", "url": path}]
        h = render("page.html", lang, path, "products", "无局放变频电源非标定制_并机扩容_车载水冷 - 能华机电" if z else "Custom PD-Free VFD Designs | Nenghua", "非标定制无局放变频电源：并机至 600kW、0–1200V、20–300Hz、≤5pC、车载水冷，48 小时技术评审。" if z else "Custom PD-free VFDs: parallel to 600 kW, 0–1200 V, 20–300 Hz, PD ≤5 pC, mobile or water-cooled.",
                   "无局放变频电源定制,并机扩容,车载无局放电源" if z else "custom PD-free VFD", [org_jsonld(lang), bc_jsonld(lang, cr)], extra={
                       "crumb": cr, "banner_title": "非标定制" if z else "Custom design", "banner_sub": "并机扩容至 600kW · 0–1200V · 20–300Hz · ≤5pC · 车载/防爆/高海拔" if z else "Parallel to 600 kW · 0–1200 V · 20–300 Hz · ≤5 pC · mobile / hazardous area / high altitude",
                       "body": b, "banner_cut": "prod-custom", "side_products": PRODUCTS, "hot_news": hot_news_list(lang)})
        write(out_file(lang, path), h); record(lang, path, "0.7", "monthly")

        # ---- series resonance system page (reuse resonance-config solution content)
        s = SOL_BY_SLUG["resonance-config"]
        path = "/products/series-resonance-system/"
        if z:
            b = "<p>%s %s</p>" % (s["purpose"], s["brief"])
            b += "<h2>系统组成</h2><ul>%s</ul>" % "".join("<li>%s</li>" % x for x in s["config"])
            b += "<h2>计算方法</h2><ul>%s</ul>" % "".join("<li>%s</li>" % x for x in s["calc"])
            b += "<h2>配置步骤</h2><ol>%s</ol>" % "".join("<li>%s</li>" % x for x in s["steps"])
            b += "<h2>注意事项</h2><ul>%s</ul>" % "".join("<li>%s</li>" % x for x in s["notes"])
            b += "<h2>典型配置</h2><div class='table-wrap'><table class='spec-table'><tr><th>试品</th><th>电容量</th><th>试验电压/频率</th><th>电抗器</th><th>变频电源</th></tr>"
            b += "<tr><td>35kV 电缆 1km</td><td>≈0.15μF</td><td>52kV / 30–50Hz</td><td>2 节</td><td>NHJF3-30K</td></tr><tr><td>110kV 电缆 2km</td><td>≈0.3μF</td><td>110kV / 30–60Hz</td><td>4 节</td><td>NHJF3-100K</td></tr><tr><td>110kV GIS 间隔</td><td>≈300pF</td><td>184kV / 100–150Hz</td><td>可调</td><td>NHJF3-50K</td></tr><tr><td>220kV GIS 间隔</td><td>≈600pF</td><td>368kV / 100–150Hz</td><td>可调</td><td>NHJF3-200K</td></tr></table></div>"
            b += "<h2>相关产品</h2><p>见右侧“产品功率段”，或查看 <a href='/solutions/resonance-config/'>串联谐振成套系统配置方案</a>。</p>"
            title = "串联谐振成套系统_变频电源+励磁变+电抗器+分压器 - 能华机电"
            sub = "变频电源、励磁变压器、电抗器、电容分压器与局放仪如何配比"
            cut = "prod-selection"
        else:
            e = s["en"]
            b = "<p>%s</p><h2>Configuration</h2><ul>%s</ul><h2>Calculation</h2><ul>%s</ul><h2>Steps</h2><ol>%s</ol>" % (
                e["purpose"], "".join("<li>%s</li>" % x for x in e["config"]), "".join("<li>%s</li>" % x for x in s["calc"]), "".join("<li>%s</li>" % x for x in e["steps"]))
            title = "Series Resonance Test System — VFD Source, Transformer, Reactors, Divider | Nenghua"
            sub = "How to match the source, excitation transformer, reactors and divider"
            cut = "prod-selection"
        cr = [{"name": "首页" if z else "Home", "url": "/"}, {"name": "产品中心" if z else "Products", "url": "/products/"}, {"name": "串联谐振成套系统" if z else "Series resonance systems", "url": path}]
        h = render("page.html", lang, path, "products", title, sub, "串联谐振成套系统,串联谐振电源" if z else "series resonance test system", [org_jsonld(lang), bc_jsonld(lang, cr)], extra={
            "crumb": cr, "banner_title": "串联谐振成套系统" if z else "Series resonance systems", "banner_sub": sub, "body": b, "banner_cut": cut,
            "side_products": PRODUCTS, "hot_news": hot_news_list(lang)})
        write(out_file(lang, path), h); record(lang, path, "0.7", "monthly")


# ------------------------------------------------------------------ EXTRA PRODUCTS (accessories)
def build_accessories():
    for lang in ("zh", "en"):
        z = lang == "zh"
        for x in EXTRA_PRODUCTS:
            path = "/products/%s/" % x["slug"]
            nm = x["name"] if z else x["name_en"]
            cr = [{"name": "首页" if z else "Home", "url": "/"}, {"name": "产品中心" if z else "Products", "url": "/products/"},
                  {"name": nm, "url": path}]
            title = x["title"] if z else x["title_en"]
            desc = x["desc"] if z else x["desc_en"]
            kw = x["kw"]
            intro = x["intro"] if z else x["intro_en"]
            facts = x["facts"] if z else x["facts_en"]
            specs = x["specs"] if z else x["specs_en"]
            sections = x["sections"] if z else x["sections_en"]
            select = x["select"] if z else x["select_en"]
            faqs = x["faqs"] if z else x["faqs_en"]
            body = "<p class='lead'>%s</p>" % intro[0]
            for para in intro[1:]:
                body += "<p>%s</p>" % para
            body += "<div class='keybox'><div class='kb-h'>%s</div><ul>%s</ul></div>" % (
                "关键参数 / KEY FACTS" if z else "KEY FACTS",
                "".join("<li><b>%s：</b>%s</li>" % (k, v) if z else "<li><b>%s: </b>%s</li>" % (k, v) for k, v in facts))
            spec_rows = ""
            for sp in specs:
                k, v = sp[0], sp[1]
                r = sp[2] if len(sp) > 2 else ""
                spec_rows += "<tr><td>%s</td><td>%s</td><td>%s</td></tr>" % (k, v, r)
            body += "<h2>%s</h2><div class='table-wrap'><table class='spec-table'><tr><th>%s</th><th>%s</th><th>%s</th></tr>%s</table></div>" % (
                "技术参数" if z else "Specifications", "项目" if z else "Item", "参数" if z else "Value", "说明" if z else "Remarks", spec_rows)
            for h2, paras in sections:
                body += "<h2>%s</h2>" % h2 + "".join("<p>%s</p>" % p for p in paras)
            body += "<h2>%s</h2><ol>%s</ol>" % ("选型要点" if z else "Selection notes", "".join("<li>%s</li>" % t for t in select))
            body += "<h2>%s</h2><div class='faq'>%s</div>" % ("常见问题" if z else "FAQ", "".join("<details><summary>%s</summary><div class='ans'>%s</div></details>" % (q, a) for q, a in faqs))
            relp = [PROD_BY_SLUG[s_] for s_ in x["related_products"] if s_ in PROD_BY_SLUG]
            body += "<h2>%s</h2><ul>%s</ul>" % ("推荐配套的变频电源" if z else "Matching VFD sources",
                "".join("<li><a href='%s'>%s %dkW 无局放变频电源</a></li>" % (url_of(lang, "/products/%s/" % p_["slug"]), p_["model"], p_["power"]) if z else
                        "<li><a href='%s'>%s %d kW PD-free VFD</a></li>" % (url_of(lang, "/products/%s/" % p_["slug"]), p_["model"], p_["power"]) for p_ in relp))
            relt = [ART_BY_SLUG[s_] for s_ in x["related_tech"] if s_ in ART_BY_SLUG]
            if relt:
                body += "<h2>%s</h2><ul>%s</ul>" % ("相关技术文章" if z else "Related articles",
                    "".join("<li><a href='%s'>%s</a></li>" % (url_of(lang, "/tech/%s/" % a_["slug"]), a_["title"] if z else EN_ARTICLES.get(a_["slug"], (a_["title"],))[0]) for a_ in relt if z or a_["slug"] in EN_ARTICLES))
            body += "<div class='keybox'><div class='kb-h'>%s</div><p>%s</p><a class='btn btn-pri' href='%s'>%s</a></div>" % (
                "需要配套选型？" if z else "Need a matching accessory?",
                ("提供试品类型、电容量、试验电压与目标局放量，%s工程师 48 小时内给出配套清单与报价。电话 %s，手机/微信 %s。" % (CO["short"], CO["tel"], CO["mobile"]) if z else
                 "Send specimen type, capacitance, test voltage and PD target; we reply with a configuration and quote within 48 h."),
                url_of(lang, "/contact/inquiry/"), "提交选型需求" if z else "Send inquiry")
            ld = [org_jsonld(lang), bc_jsonld(lang, cr),
                  {"@context": "https://schema.org", "@type": add_schema("Product"), "name": nm, "sku": x["slug"],
                   "brand": {"@type": "Brand", "name": "能华" if z else "Nenghua"}, "description": desc,
                   "image": SITE_URL + "/assets/img/%s.webp" % x["img"], "manufacturer": {"@type": "Organization", "name": CO["name"]},
                   "url": SITE_URL + url_of(lang, path),
                   "additionalProperty": [{"@type": "PropertyValue", "name": k, "value": v} for k, v in facts]}]
            h = render("page.html", lang, path, "products", title, desc, kw, ld, extra={
                "crumb": cr, "banner_title": nm, "banner_sub": x["brief"] if z else x["brief_en"], "body": body, "banner_cut": x["img"],
                "side_products": PRODUCTS, "hot_news": hot_news_list(lang)})
            write(out_file(lang, path), h); record(lang, path, "0.8", "monthly")


# ------------------------------------------------------------------ SOLUTIONS
def build_solutions():
    for lang in ("zh", "en"):
        z = lang == "zh"
        path = "/solutions/"
        cards = [{"url": "/solutions/%s/" % s["slug"], "img": s["img"], "title": s["name"] if z else s["name_en"], "desc": s["brief"] if z else s["brief_en"], "tag": "解决方案" if z else "Solution", "meta": s["model"]} for s in SOLUTIONS]
        title = "无局放变频电源解决方案_变压器/互感器/电缆/GIS试验方案 - 能华机电" if z else "PD-Free VFD Solutions for Transformers, Cables, GIS | Nenghua"
        sub = ("按试品类型给出试验目的、容量估算、配置清单、接线步骤与参考机型" if z else "Purpose, capacity calculation, configuration, wiring steps and reference model for each specimen")
        cr = [{"name": "首页" if z else "Home", "url": "/"}, {"name": "解决方案" if z else "Solutions", "url": path}]
        tabs = [{"name": "全部" if z else "All", "url": url_of(lang, path), "on": True}]
        h = render("list.html", lang, path, "solutions", title, sub, "无局放变频电源解决方案,变压器试验方案,电缆耐压方案,GIS试验" if z else "PD-free VFD solutions", [org_jsonld(lang), bc_jsonld(lang, cr)], extra={
            "crumb": cr, "banner_title": "解决方案" if z else "Solutions", "banner_sub": sub, "cards": cards, "total": len(cards), "tabs": tabs,
            "intro": "<h2>如何按试品选方案</h2><p>%s</p>" % ("先确定试品类型与电容量，再按 Q=2πfCU² 计算容量并留 1.2–1.3 倍余量；大电容试品配补偿电抗器谐振；最后按试品要求确定局放等级与频率范围。" if z else "Identify the specimen type and capacitance first, calculate Q=2πfCU² with a 1.2–1.3 margin, add compensation reactors for large capacitance, then fix the PD class and frequency range."),
            "hot_news": hot_news_list(lang), "banner_cut": "prod-selection"})
        write(out_file(lang, path), h); record(lang, path, "0.8", "weekly")

        for s in SOLUTIONS:
            path = "/solutions/%s/" % s["slug"]
            others = [{"slug": o["slug"], "name": o["name"] if z else o["name_en"]} for o in SOLUTIONS if o["slug"] != s["slug"]]
            if z:
                sections = [
                    {"h": "试验目的与适用试品", "p": [s["purpose"], "执行标准：%s。" % s["standards"]]},
                    {"h": "容量估算方法", "p": [s["calc"][0]], "ol": s["calc"][1:]},
                    {"h": "设备配置清单", "p": [], "list": s["config"]},
                    {"h": "接线与操作步骤", "p": [], "ol": s["steps"]},
                    {"h": "注意事项", "p": [], "list": s["notes"]},
                ]
                faqs = s["faqs"]
                name = s["name"]; brief = s["brief"]
                related = [ART_BY_SLUG[x] for x in s["related"] if x in ART_BY_SLUG]
            else:
                e = s["en"]
                sections = [{"h": "Purpose", "p": [e["purpose"]]}, {"h": "Configuration", "p": [], "list": e["config"]},
                            {"h": "Procedure", "p": [], "ol": e["steps"]}, {"h": "Capacity calculation", "p": s["calc"]}, {"h": "Notes", "p": [], "list": s["notes"]}]
                faqs = EN_FAQ[6:9]
                name = s["name_en"]; brief = s["brief_en"]
                related = [ART_BY_SLUG[x] for x in s["related"] if x in ART_BY_SLUG and x in EN_ARTICLES]
            s_products = [PROD_BY_SLUG[q["slug"]] for q in PRODUCTS if q["slug"] in s["model"].lower().replace("nhjf3-", "nhjf3-")] or [PROD_BY_SLUG["nhjf3-100k"]]
            # 依据方案推荐机型数量取 3 个
            rec = {
                "transformer": ["nhjf3-50k", "nhjf3-100k", "nhjf3-200k"], "instrument-transformer": ["nhjf3-20k", "nhjf3-30k", "nhjf3-50k"],
                "cable": ["nhjf3-50k", "nhjf3-100k", "nhjf3-150k"], "gis": ["nhjf3-100k", "nhjf3-200k", "nhjf3-300k"],
                "switchgear": ["nhjf3-30k", "nhjf3-50k", "nhjf3-100k"], "generator": ["nhjf3-50k", "nhjf3-100k", "nhjf3-150k"],
                "lab": ["nhjf3-100k", "nhjf3-200k", "nhjf3-300k"], "resonance-config": ["nhjf3-50k", "nhjf3-100k", "nhjf3-150k"],
            }[s["slug"]]
            s_products = [PROD_BY_SLUG[x] for x in rec]
            cr = [{"name": "首页" if z else "Home", "url": "/"}, {"name": "解决方案" if z else "Solutions", "url": "/solutions/"}, {"name": name, "url": path}]
            title = ("%s - 无局放变频电源方案 - 能华机电" % name) if z else ("%s | Nenghua" % name)
            ld = [org_jsonld(lang), bc_jsonld(lang, cr),
                  {"@context": "https://schema.org", "@type": add_schema("TechArticle"), "headline": name, "description": brief, "url": SITE_URL + url_of(lang, path),
                   "datePublished": "2026-12-01", "dateModified": BASELINE, "author": {"@type": "Organization", "name": CO["name"]},
                   "publisher": {"@type": "Organization", "name": CO["name"], "logo": {"@type": "ImageObject", "url": SITE_URL + "/assets/logo.svg"}},
                   "mainEntityOfPage": SITE_URL + url_of(lang, path), "inLanguage": "zh-CN" if z else "en",
                   "image": SITE_URL + "/assets/img/%s.webp" % s["img"]}]
            h = render("solution.html", lang, path, "solutions", title, brief, "%s,无局放变频电源,%s" % (name, s["model"]) if z else name, ld, og_image="/assets/img/%s.webp" % s["img"], extra={
                "s": {"name": name, "brief": brief, "model": s["model"], "range": s["range"], "cut": s["cut"]}, "sections": sections,
                "faqs": faqs, "s_products": s_products, "others": others,
                "related": [{"slug": a["slug"], "title": a["title"] if z else EN_ARTICLES.get(a["slug"], (a["title"],))[0]} for a in related]})
            write(out_file(lang, path), h); record(lang, path, "0.8", "monthly")


# ------------------------------------------------------------------ CASES
def build_cases():
    for lang in ("zh", "en"):
        z = lang == "zh"
        path = "/cases/"
        cards = [{"url": "/cases/%s/" % c["slug"], "img": "p/" + c["img"], "title": c["title"], "desc": c["brief"], "tag": c["industry"], "meta": c["model"]} for c in CASES]
        cr = [{"name": "首页" if z else "Home", "url": "/"}, {"name": "工程案例" if z else "Cases", "url": path}]
        sub = "变压器、电缆、GIS、互感器、开关柜与实验室成套项目的真实配置与运行数据" if z else "Real configurations and results from transformer, cable, GIS and laboratory projects"
        h = render("list.html", lang, path, "cases", "无局放变频电源工程案例_工程配置与运行效果 - 能华机电" if z else "PD-Free VFD Project Cases | Nenghua", sub,
                   "无局放变频电源案例,变频电源工程案例" if z else "PD-free VFD cases", [org_jsonld(lang), bc_jsonld(lang, cr)], extra={
                       "crumb": cr, "banner_title": "工程案例" if z else "Cases", "banner_sub": sub, "cards": cards, "total": len(cards),
                       "intro": "<h2>案例说明</h2><p>%s</p>" % ("以上案例均来自能华机电实际交付项目，机型、配置与运行数据经客户确认后整理；项目名称按客户要求做脱敏处理。" if z else "All cases come from delivered projects; customer names are anonymised where required."),
                       "hot_news": hot_news_list(lang), "banner_cut": "prod-rack"})
        write(out_file(lang, path), h); record(lang, path, "0.8", "weekly")

        for c in CASES:
            path = "/cases/%s/" % c["slug"]
            others = [{"slug": o["slug"], "title": o["title"]} for o in CASES if o["slug"] != c["slug"]]
            cr = [{"name": "首页" if z else "Home", "url": "/"}, {"name": "工程案例" if z else "Cases", "url": "/cases/"}, {"name": c["title"], "url": path}]
            ld = [org_jsonld(lang), bc_jsonld(lang, cr), {"@context": "https://schema.org", "@type": add_schema("Article"), "headline": c["title"], "description": c["brief"], "datePublished": c["date"] + "-01", "author": {"@type": "Organization", "name": CO["name"]}, "image": SITE_URL + "/assets/img/p/%s.webp" % c["img"]}]
            rel = [a for a in ART_LIST if a["cat"] in ("test", "selection") and (z or a["slug"] in EN_ARTICLES)][:4]
            h = render("case.html", lang, path, "cases", "%s - 无局放变频电源工程案例 - 能华机电" % c["title"] if z else "%s | Nenghua" % c["title"], c["brief"], "%s,%s" % (c["model"], c["industry"]), ld, og_image="/assets/img/p/%s.webp" % c["img"], extra={
                "c": c, "others": others, "related": [{"slug": a["slug"], "title": a["title"] if z else EN_ARTICLES.get(a["slug"], (a["title"],))[0]} for a in rel]})
            write(out_file(lang, path), h); record(lang, path, "0.7", "monthly")


# ------------------------------------------------------------------ TECH
ART_DATE = "2026-12-08"


def art_show(a, lang):
    return {"slug": a["slug"], "title": a["title"] if lang == "zh" else EN_ARTICLES.get(a["slug"], (a["title"],))[0]}


def build_tech():
    for lang in ("zh", "en"):
        z = lang == "zh"
        # list all
        for cat in (None,) + tuple(TCATS):
            if cat is None:
                path = "/tech/"; items = ART_LIST if z else [a for a in ART_LIST if a["slug"] in EN_ARTICLES]; cname = "技术中心" if z else "Tech center"
                title = "无局放变频电源技术中心_选型/原理/试验方法/故障处理 - 能华机电" if z else "PD-Free VFD Tech Center | Nenghua"
                sub = "选型计算、工作原理、试验方法与故障处理，共 %d 篇技术文章" % len(items) if z else "%d technical articles on sizing, principles, test methods and troubleshooting" % len(items)
                banner_cut = "prod-100k"
            else:
                slug, cn, en = cat
                items = [a for a in ART_LIST if a["cat"] == slug]
                if not z:
                    items = [a for a in items if a["slug"] in EN_ARTICLES]
                path = "/tech/%s/" % slug; cname = cn if z else en
                title = "%s_无局放变频电源技术文章 - 能华机电" % cname if z else "%s Articles | Nenghua" % cname
                sub = ("%s：共 %d 篇无局放变频电源技术文章" % (cname, len(items))) if z else ("%s: %d PD-free VFD technical articles" % (cname, len(items)))
                banner_cut = {"principle": "prod-selection", "selection": "prod-selection", "test": "prod-50k", "trouble": "prod-rack", "application": "prod-100k"}[slug]
            if not items:
                continue
            cr = [{"name": "首页" if z else "Home", "url": "/"}, {"name": "技术中心" if z else "Tech", "url": "/tech/"}]
            if cat is not None:
                cr.append({"name": cname, "url": path})
            tabs = [{"name": "全部" if z else "All", "url": url_of(lang, "/tech/"), "on": cat is None}]
            for (slug, cn, en) in TCATS:
                n = len([a for a in ART_LIST if a["cat"] == slug]) if z else len([a for a in ART_LIST if a["cat"] == slug and a["slug"] in EN_ARTICLES])
                if n == 0:
                    continue
                tabs.append({"name": "%s (%d)" % (cn if z else en, n), "url": url_of(lang, "/tech/%s/" % slug), "on": cat is not None and cat[0] == slug})
            rows = [{"url": "/tech/%s/" % a["slug"], "title": a["title"] if z else EN_ARTICLES.get(a["slug"], (a["title"], " "))[0], "date": ART_DATE, "cat_name": CAT_NAME[a["cat"]] if z else CAT_NAME_EN[a["cat"]]} for a in items]
            ld = [org_jsonld(lang), bc_jsonld(lang, cr), {"@context": "https://schema.org", "@type": add_schema("CollectionPage"), "name": title, "url": SITE_URL + url_of(lang, path)}]
            h = render("list.html", lang, path, "tech", title, sub, "无局放变频电源技术文章,变频电源选型,局放试验方法" if z else "PD-free VFD technical articles", ld, extra={
                "crumb": cr, "banner_title": cname, "banner_sub": sub, "rows": rows, "total": len(rows), "tabs": tabs, "banner_cut": banner_cut,
                "intro": "<h2>%s</h2><p>%s</p>%s" % (("关于本栏目", "本栏目文章由能华机电技术部编写，围绕无局放变频电源的原理、选型计算、试验方法与现场故障处理，内容可直接用于方案编制与操作培训。", "<p><a href='/articles/'>进入无局放变频电源技术文库（%d 篇） →</a></p>" % len(MASS_ARTICLES)) if z else ("About this section", "Articles are written by Nenghua engineers covering principles, sizing, test methods and field troubleshooting.", "")),
                "hot_news": hot_news_list(lang)})
            write(out_file(lang, path), h); record(lang, path, "0.8", "weekly")

        # article pages
        for a in ART_LIST:
            if not z and a["slug"] not in EN_ARTICLES:
                continue
            path = "/tech/%s/" % a["slug"]
            cat_url = "tech"
            cr = [{"name": "首页" if z else "Home", "url": "/"}, {"name": "技术中心" if z else "Tech", "url": "/tech/"}, {"name": CAT_NAME[a["cat"]] if z else CAT_NAME_EN[a["cat"]], "url": "/tech/%s/" % a["cat"]}]
            if z:
                body = "<p class='lead'>%s</p>" % a["desc"]
                for hh, pp in a["secs"]:
                    body += "<h2>%s</h2><p>%s</p>" % (hh, pp)
                body += "<h2>延伸阅读</h2><ul>%s</ul>" % "".join("<li><a href='/solutions/%s/'>%s</a></li>" % (s, SOL_BY_SLUG[s]["name"]) for s in ["transformer", "cable", "gis"] if s in SOL_BY_SLUG)
                body += "<div class='keybox'><div class='kb-h'>需要选型支持？</div><p>提供试品类型、电容量、试验电压与目标局放量，%s工程师 48 小时内给出容量核算、机型建议与报价。电话 %s，手机/微信 %s。</p><a class='btn btn-pri' href='/contact/inquiry/'>提交选型需求</a></div>" % (CO["short"], CO["tel"], CO["mobile"])
                title = "%s - 无局放变频电源技术文章 - 能华机电" % a["title"]
                desc = a["desc"][:150]
                kw = "%s,%s" % (a["kw"], a["title"])
            else:
                t_en, d_en = EN_ARTICLES[a["slug"]]
                body = "<p class='lead'>%s</p>" % d_en
                body += "<h2>Overview</h2><p>%s</p>" % d_en
                body += "<h2>Key parameters</h2><ul><li>Output: isolated 0–800 V (L-N), 45–500 Hz in 0.1 Hz steps, optional 20–300 Hz.</li><li>PD level: ≤10 pC source side, optional ≤5 pC.</li><li>Rated power: 10–300 kW, parallelable to 600 kW.</li></ul>"
                body += "<h2>Related solution</h2><p>See our solutions for transformers, cables and GIS, or send us specimen data for a sizing sheet within 48 hours.</p>"
                title = "%s | Nenghua" % t_en
                desc = d_en
                kw = t_en
            rel = [art_show(x, lang) for x in ART_LIST if x["cat"] == a["cat"] and x["slug"] != a["slug"] and (z or x["slug"] in EN_ARTICLES)][:5]
            cat_counts = []
            for (slug, cn, en) in TCATS:
                n = len([x for x in ART_LIST if x["cat"] == slug]) if z else len([x for x in ART_LIST if x["cat"] == slug and x["slug"] in EN_ARTICLES])
                if n:
                    cat_counts.append({"slug": slug, "name": cn if z else en, "count": n})
            ld = [org_jsonld(lang), bc_jsonld(lang, cr), {"@context": "https://schema.org", "@type": add_schema("TechArticle") if z else add_schema("TechArticle"),
                  "headline": a["title"] if z else EN_ARTICLES[a["slug"]][0], "description": desc, "datePublished": ART_DATE, "dateModified": BASELINE,
                  "author": {"@type": "Organization", "name": CO["name"]}, "publisher": {"@type": "Organization", "name": CO["name"], "logo": {"@type": "ImageObject", "url": SITE_URL + "/assets/logo.svg"}},
                  "mainEntityOfPage": SITE_URL + url_of(lang, path), "image": SITE_URL + "/assets/img/prod-100k.webp", "inLanguage": "zh-CN" if z else "en"}]
            aa = {"title": a["title"] if z else EN_ARTICLES[a["slug"]][0], "desc": desc, "date": ART_DATE, "read": max(3, len(a["secs"]) * 2), "cat_name": CAT_NAME[a["cat"]] if z else CAT_NAME_EN[a["cat"]], "cat_url": cat_url, "body": body, "img": ("prod-100k.webp" if a["cat"] in ("principle", "selection") else "prod-50k.webp")}
            h = render("article.html", lang, path, "tech", title, desc, kw, ld, og_type="article", extra={
                "a": aa, "related": [{"url": "/tech/%s/" % x["slug"], "title": x["title"]} for x in rel], "side_products": [PROD_BY_SLUG["nhjf3-50k"], PROD_BY_SLUG["nhjf3-100k"], PROD_BY_SLUG["nhjf3-200k"]],
                "hot_news": hot_news_list(lang), "cats": cat_counts,
                "article_published": ART_DATE, "article_modified": BASELINE})
            write(out_file(lang, path), h); record(lang, path, "0.7", "monthly")


# ------------------------------------------------------------------ MASS LONG-TAIL ARTICLES
MASS_PAGE_SIZE = 100


def _mass_pager(pg, total_pages):
    nums = sorted(set([1] + list(range(max(2, pg - 2), min(total_pages, pg + 2) + 1)) + [total_pages]))
    pages = []
    last = 0
    for n in nums:
        if n - last > 1:
            pages.append({"n": "…", "cur": False, "url": "#"})
        pages.append({"n": n, "cur": n == pg, "url": url_of("zh", "/articles/" if n == 1 else "/articles/page/%d/" % n)})
        last = n
    return {"prev": (url_of("zh", "/articles/") if pg == 2 else url_of("zh", "/articles/page/%d/" % (pg - 1))) if pg > 1 else None,
            "next": (url_of("zh", "/articles/page/%d/" % (pg + 1))) if pg < total_pages else None,
            "pages": pages}


def build_mass():
    global _MASS_RENDERED
    first = not _MASS_RENDERED
    per = MASS_PAGE_SIZE
    total = len(MASS_ARTICLES)
    total_pages = (total + per - 1) // per
    sideline = [PROD_BY_SLUG["nhjf3-50k"], PROD_BY_SLUG["nhjf3-100k"], PROD_BY_SLUG["nhjf3-200k"]]
    for a in MASS_ARTICLES:
        path = "/articles/%s/" % a["slug"]
        if first:
            cr = [{"name": "首页", "url": "/"}, {"name": "技术文库", "url": "/articles/"}, {"name": a["cat"], "url": "/articles/"}]
            body = "<p class='lead'>%s</p>" % a["desc"]
            for h2, paras in a["secs"]:
                body += "<h2>%s</h2>" % h2 + "".join("<p>%s</p>" % x for x in paras)
            body += "<h2>常见问题</h2><div class='faq'>%s</div>" % "".join(
                "<details><summary>%s</summary><div class='ans'>%s</div></details>" % (q, ans) for q, ans in a["faqs"])
            body += "<p>对应机型：<a href='/products/%s/'>%s %dkW 无局放变频电源</a>；也可查看<a href='/products/selection/'>选型参数对照表</a>或<a href='/solutions/%s/'>%s试验方案</a>。</p>" % (
                PSLUG_MAP[a["p"]], a["model"], a["p"], a["solution"], a["sp"])
            # related: power product, solution, same specimen/voltage mass articles, editorial tech
            related = [{"url": "/products/%s/" % PSLUG_MAP[a["p"]], "title": "%s %dkW 无局放变频电源" % (a["model"], a["p"])},
                       {"url": "/solutions/%s/" % a["solution"], "title": "%s试验方案" % a["sp"]}]
            grp = MASS_INDEX.get((a["sp_key"], a["v"]), [])
            used = {a["slug"]}
            k = 1
            while len(related) < 6 and grp and k < 60:
                cand = grp[(a["idx"] * 7 + k * 17) % len(grp)]
                if cand["slug"] not in used:
                    used.add(cand["slug"])
                    related.append({"url": "/articles/%s/" % cand["slug"], "title": cand["title"]})
                k += 1
            for ts in a["tech"]:
                if ts in ART_BY_SLUG:
                    related.append({"url": "/tech/%s/" % ts, "title": ART_BY_SLUG[ts]["title"]})
            title = "%s - 能华机电" % a["title"]
            ld = [org_jsonld("zh"), bc_jsonld("zh", cr),
                  {"@context": "https://schema.org", "@type": add_schema("TechArticle"), "headline": a["title"], "description": a["desc"],
                   "datePublished": ART_DATE, "dateModified": BASELINE, "author": {"@type": "Organization", "name": CO["name"]},
                   "publisher": {"@type": "Organization", "name": CO["name"], "logo": {"@type": "ImageObject", "url": SITE_URL + "/assets/logo.svg"}},
                   "mainEntityOfPage": SITE_URL + path, "image": SITE_URL + "/assets/img/prod-100k.webp", "inLanguage": "zh-CN"}]
            aa = {"title": a["title"], "desc": a["desc"], "date": ART_DATE, "read": 4, "cat_name": a["cat"], "cat_url": "articles",
                  "body": body, "img": "prod-100k.webp"}
            h = render("article.html", "zh", path, "tech", title, a["desc"], a["kw"], ld, og_type="article", extra={
                "a": aa, "related": related, "side_products": sideline, "hot_news": hot_news_list("zh"), "cats": [],
                "article_published": ART_DATE, "article_modified": BASELINE})
            write(out_file("zh", path), h)
        record("zh", path, "0.6" if a["idx"] % 10 else "0.5", "monthly")

    # paginated index /articles/
    for pg in range(1, total_pages + 1):
        path = "/articles/" if pg == 1 else "/articles/page/%d/" % pg
        chunk = MASS_ARTICLES[(pg - 1) * per: pg * per]
        rows = [{"url": "/articles/%s/" % a["slug"], "title": a["title"], "date": ART_DATE, "cat_name": a["cat"]} for a in chunk]
        cr = [{"name": "首页", "url": "/"}, {"name": "技术文库", "url": "/articles/"}]
        title = "无局放变频电源技术文库_10000篇选型与试验文章 - 能华机电" if pg == 1 else "无局放变频电源技术文库 第 %d 页 - 能华机电" % pg
        sub = "围绕试品、电压等级、功率段与 17 个技术角度生成 %d 篇长尾文章，按页浏览" % total
        desc = "无局放变频电源技术文库%s：收录 %d 篇按试品类型、电压等级、功率段与 17 个技术角度组织的长尾文章，覆盖选型、容量核算、感应耐压、局放试验与故障排查，每页 100 篇。" % (("（第 %d 页）" % pg) if pg > 1 else "", total)
        ld = [org_jsonld("zh"), bc_jsonld("zh", cr), {"@context": "https://schema.org", "@type": add_schema("CollectionPage"), "name": title, "url": SITE_URL + path}]
        intro = "<h2>关于技术文库</h2><p>本栏目按“试品类型 × 电压等级 × 标准功率段 × 内容角度”组织 %d 篇无局放变频电源技术文章，覆盖选型、容量核算、感应耐压、局放试验、接线、价格、故障排查、串联谐振、现场供电与维护校准等主题。每篇均给出示例电容量、试验电压、估算容量与所选功率段的匹配结论，可作为方案编制前的快速参考；正式试验请以试品实测参数和现行标准为准。更多专题文章见<a href='/tech/'>技术中心</a>，产品参数见<a href='/products/'>产品中心</a>。</p>" % total
        if first:
            h = render("list.html", "zh", path, "tech", title, desc, "无局放变频电源文章,无局放变频电源选型,无局放变频电源技术文库", ld, extra={
                "crumb": cr, "banner_title": "无局放变频电源技术文库", "banner_sub": sub, "rows": rows, "total": total,
                "pager": _mass_pager(pg, total_pages), "tabs": [], "intro": intro, "hot_news": hot_news_list("zh"), "banner_cut": "prod-100k"})
            write(out_file("zh", path), h)
        record("zh", path, "0.8" if pg == 1 else "0.3", "weekly")
    _MASS_RENDERED = True


# ------------------------------------------------------------------ NEWS
NEWS_PER_PAGE = 20


def build_news(dry=False):
    for lang in ("zh", "en"):
        z = lang == "zh"
        nl = NEWS_ALL
        total_pages = max(1, (len(nl) + NEWS_PER_PAGE - 1) // NEWS_PER_PAGE)
        for pg in range(1, total_pages + 1):
            path = "/news/" if pg == 1 else "/news/page/%d/" % pg
            chunk = list(reversed(nl))[(pg - 1) * NEWS_PER_PAGE: pg * NEWS_PER_PAGE]
            rows = [{"url": "/news/%s/%s/" % (n["date"].strftime("%Y/%m/%d"), n["slug"]), "title": n["title"] if z else n["title_en"], "date": n["date"].isoformat(), "cat_name": ""} for n in chunk]
            pager = {"prev": (url_of(lang, "/news/") if pg == 2 else url_of(lang, "/news/page/%d/" % (pg - 1))) if pg > 1 else None,
                     "next": url_of(lang, "/news/page/%d/" % (pg + 1)) if pg < total_pages else None,
                     "pages": [{"n": i, "cur": i == pg, "url": url_of(lang, "/news/" if i == 1 else "/news/page/%d/" % i)} for i in range(1, total_pages + 1)]}
            cr = [{"name": "首页" if z else "Home", "url": "/"}, {"name": "新闻中心" if z else "News", "url": "/news/"}]
            title = ("无局放变频电源新闻中心_每日技术资讯 - 能华机电" if pg == 1 else "新闻中心 第 %d 页 - 能华机电" % pg) if z else ("PD-Free VFD News | Nenghua" if pg == 1 else "News page %d | Nenghua" % pg)
            sub = ("每日 10 篇：选型、容量核算、现场试验、故障排查与行业应用，共 %d 篇" % len(nl)) if z else ("10 new articles every day on sizing, testing, troubleshooting and applications — %d in total" % len(nl))
            desc = (sub if pg == 1 else "%s（第 %d 页，共 %d 页）" % (sub, pg, total_pages)) if z else (sub if pg == 1 else "%s (page %d of %d)" % (sub, pg, total_pages))
            ld = [org_jsonld(lang), bc_jsonld(lang, cr), {"@context": "https://schema.org", "@type": add_schema("CollectionPage"), "name": title, "url": SITE_URL + url_of(lang, path)}]
            h = render("list.html", lang, path, "news", title, desc, "无局放变频电源新闻,变频电源资讯" if z else "PD-free VFD news", ld, extra={
                "crumb": cr, "banner_title": "新闻中心" if z else "News", "banner_sub": sub, "rows": rows, "total": len(nl), "pager": pager, "tabs": [],
                "intro": "<h2>%s</h2><p>%s</p>" % (("每日更新", "能华机电每天发布 10 篇无局放变频电源相关技术资讯，覆盖试品选型、容量核算、现场试验方法、故障排查和行业应用，按日期归档，方便检索。") if z else ("Daily updates", "Nenghua publishes 10 PD-free VFD articles every day covering sizing, capacity calculation, field testing, troubleshooting and applications.")),
                "hot_news": hot_news_list(lang), "banner_cut": "prod-100k"})
            write(out_file(lang, path), h); record(lang, path, "0.8" if pg == 1 else "0.4", "daily", TODAY_S)

        # day archives + detail
        days = {}
        for n in nl:
            days.setdefault(n["date"], []).append(n)
        for d, items in sorted(days.items(), reverse=True):
            dpath = "/news/%s/" % d.strftime("%Y/%m/%d")
            rows = [{"url": "%s%s/" % (dpath, n["slug"]), "title": n["title"] if z else n["title_en"], "date": d.isoformat(), "cat_name": "%02d" % n["idx"]} for n in items]
            cr = [{"name": "首页" if z else "Home", "url": "/"}, {"name": "新闻中心" if z else "News", "url": "/news/"}, {"name": d.strftime("%Y-%m-%d"), "url": dpath}]
            dt = "%d年%d月%d日" % (d.year, d.month, d.day) if z else d.strftime("%Y-%m-%d")
            ld = [org_jsonld(lang), bc_jsonld(lang, cr)]
            h = render("list.html", lang, dpath, "news", ("%s 无局放变频电源技术资讯（10 篇）- 能华机电" % dt) if z else ("PD-Free VFD News — %s | Nenghua" % dt),
                       ("%s 发布的 10 篇无局放变频电源技术文章" % dt) if z else "10 PD-free VFD articles published on %s" % dt,
                       "无局放变频电源 每日资讯", ld, extra={
                           "crumb": cr, "banner_title": ("%s 每日资讯" % dt) if z else ("News — %s" % dt), "banner_sub": ("当日 10 篇" if z else "10 articles"), "rows": rows, "total": 10, "tabs": [],
                           "intro": "", "hot_news": hot_news_list(lang), "banner_cut": "prod-100k"})
            write(out_file(lang, dpath), h); record(lang, dpath, "0.5", "daily", d.isoformat())

            for n in items:
                npath = "%s%s/" % (dpath, n["slug"])
                if z:
                    body = n["body"] + "<h2>相关阅读</h2><ul>%s</ul>" % "".join("<li><a href='/tech/%s/'>%s</a></li>" % (s, ART_BY_SLUG[s]["title"]) for s in ["pd-free-vfd-transformer-test", "vfd-power-capacity-sizing", "pd-free-vfd-cable-test"])
                    title = "%s - 无局放变频电源资讯 - 能华机电" % n["title"]
                    desc = n["desc"]
                else:
                    body = n["body_en"]
                    title = "%s | Nenghua" % n["title_en"]
                    desc = n["desc_en"]
                cr2 = cr + [{"name": n["title"] if z else n["title_en"], "url": npath}]
                ld = [org_jsonld(lang), bc_jsonld(lang, cr2), {"@context": "https://schema.org", "@type": add_schema("NewsArticle"), "headline": n["title"] if z else n["title_en"], "description": desc, "datePublished": n["date"].isoformat(), "dateModified": n["date"].isoformat(),
                      "author": {"@type": "Organization", "name": CO["name"]}, "publisher": {"@type": "Organization", "name": CO["name"], "logo": {"@type": "ImageObject", "url": SITE_URL + "/assets/logo.svg"}},
                      "mainEntityOfPage": SITE_URL + url_of(lang, npath), "image": SITE_URL + "/assets/img/%s.webp" % n["img"], "inLanguage": "zh-CN" if z else "en"}]
                aa = {"title": n["title"] if z else n["title_en"], "desc": desc, "date": n["date"].isoformat(), "read": 4, "cat_name": "新闻资讯" if z else "News", "cat_url": "news", "body": body, "img": n["img"].replace("prod-NHJF3-", "prod-").replace("K", "k") + ".webp"}
                h = render("article.html", lang, npath, "news", title, desc, n["title"] if z else n["title_en"], ld, og_type="article", extra={
                    "a": aa, "related": [{"url": "/news/%s/%s/" % (n["date"].strftime("%Y/%m/%d"), m["slug"]), "title": m["title"] if z else m["title_en"]} for m in items if m["slug"] != n["slug"]][:4],
                    "side_products": [PROD_BY_SLUG["nhjf3-50k"], PROD_BY_SLUG["nhjf3-100k"], PROD_BY_SLUG["nhjf3-200k"]], "hot_news": hot_news_list(lang), "cats": [],
                    "article_published": n["date"].isoformat(), "article_modified": n["date"].isoformat()})
                write(out_file(lang, npath), h); record(lang, npath, "0.5", "monthly", n["date"].isoformat())


# ------------------------------------------------------------------ PAGE (faq/about/download/contact/privacy)
def build_pages():
    for lang in ("zh", "en"):
        z = lang == "zh"
        # FAQ
        path = "/faq/"
        qs = [(q, a) for (_c, q, a, _qe, _ae) in FAQS] if z else EN_FAQ
        body = "<p>%s</p>" % ("关于无局放变频电源的原理、选型、使用、价格与交付，以下 24 个问题覆盖了客户最常咨询的内容。" if z else "Answers to the 24 most common questions about principles, sizing, operation, pricing and delivery.")
        for i, (q, a) in enumerate(qs, 1):
            body += "<h2>%s</h2><p>%s</p>" % (q, a)
        cr = [{"name": "首页" if z else "Home", "url": "/"}, {"name": "常见问题" if z else "FAQ", "url": path}]
        ld = [org_jsonld(lang), bc_jsonld(lang, cr), {"@context": "https://schema.org", "@type": add_schema("FAQPage"), "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qs]}]
        h = render("page.html", lang, path, "about", "无局放变频电源常见问题解答（24 问）- 能华机电" if z else "PD-Free VFD FAQ (24 questions) | Nenghua",
                   "无局放变频电源原理、选型计算、局放等级、使用维护、价格与交期的 24 个常见问题解答。" if z else "24 answers on PD-free VFD principles, sizing, PD class, operation, price and delivery.",
                   "无局放变频电源常见问题,选型问答" if z else "PD-free VFD FAQ", ld, extra={
                       "crumb": cr, "banner_title": "常见问题" if z else "FAQ", "banner_sub": "原理 · 选型 · 使用 · 价格 · 交付" if z else "Principles · sizing · operation · pricing · delivery",
                       "body": body, "banner_cut": "prod-100k", "side_products": PRODUCTS, "hot_news": hot_news_list(lang)})
        write(out_file(lang, path), h); record(lang, path, "0.7", "monthly")

        # ABOUT
        path = "/about/"
        if z:
            body = "<p class='lead'>%s</p>" % ABOUT["intro"]
            body += "<div class='kv-list'>%s</div>" % "".join("<div><b>%s</b><span>%s</span></div>" % (k, v) for k, v in ABOUT["stats"])
            for hh, ps in ABOUT["sections"]:
                body += "<h2>%s</h2>%s" % (hh, "".join("<p>%s</p>" % x for x in ps))
            body += "<h2>联系我们</h2><p>地址：%s<br>电话：%s<br>手机/微信：%s<br>邮箱：%s<br>工作时间：%s</p>" % (CO["addr"], CO["tel"], CO["mobile"], CO["email"], CO["hours"])
        else:
            body = "<p class='lead'>Jinan Nenghua Electromechanical Equipment Co., Ltd. is located in the Jinan High-tech Zone and develops, manufactures and services partial-discharge-free VFD power supplies, DC high-voltage supplies and turnkey test systems.</p>"
            body += "<div class='kv-list'>%s</div>" % "".join("<div><b>%s</b><span>%s</span></div>" % (k, v) for k, v in ABOUT["stats"])
            body += "<h2>Company</h2><p>Nenghua focuses on power test sources for transformer, instrument transformer, cable and switchgear manufacturers, utilities and test laboratories.</p>"
            body += "<h2>Manufacturing & acceptance</h2><p>Every cabinet is assembled, insulation-tested, functionally commissioned and burn-in tested for 24 hours; PD is measured before shipment and the report is supplied with the unit.</p>"
            body += "<h2>Quality & service</h2><p>12-month warranty and lifetime cost-price maintenance; technical response within 24 h and on-site support within 48 h if required.</p>"
            body += "<h2>Contact</h2><p>%s<br>Tel %s<br>Mobile/WeChat %s<br>Email %s<br>%s</p>" % (CO["addr_en"], CO["tel"], CO["mobile"], CO["email"], CO["hours_en"])
        cr = [{"name": "首页" if z else "Home", "url": "/"}, {"name": "关于我们" if z else "About", "url": path}]
        ld = [org_jsonld(lang), bc_jsonld(lang, cr), {"@context": "https://schema.org", "@type": add_schema("AboutPage"), "name": "关于济南能华机电" if z else "About Nenghua", "url": SITE_URL + url_of(lang, path)}]
        h = render("page.html", lang, path, "about", "关于我们_无局放变频电源制造商 - 济南能华机电" if z else "About Nenghua — PD-Free VFD Manufacturer",
                   "济南能华机电设备有限公司：无局放变频电源、直流高压电源、电力试验成套系统研发制造，10–300kW，局放 ≤10pC。" if z else "Jinan Nenghua: manufacturer of PD-free VFD power supplies, 10–300 kW, PD ≤10 pC.",
                   "能华机电,无局放变频电源厂家,济南变频电源厂家" if z else "Nenghua, PD-free VFD manufacturer", ld, extra={
                       "crumb": cr, "banner_title": "关于我们" if z else "About us", "banner_sub": "专注电力试验电源研发制造，服务变压器、互感器、电缆与开关行业" if z else "Power test sources for the transformer, instrument transformer, cable and switchgear industries",
                       "body": body, "banner_cut": "prod-150k", "side_products": PRODUCTS, "hot_news": hot_news_list(lang)})
        write(out_file(lang, path), h); record(lang, path, "0.6", "monthly")

        # DOWNLOAD
        path = "/download/"
        rows = "".join("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td><a href='%s'>%s</a></td></tr>" % (
            dl["name"], dl["desc"], dl["size"], dl["note"], url_of(lang, "/contact/inquiry/?doc=" + hashlib.md5(dl["name"].encode()).hexdigest()[:6] if z else "/contact/inquiry/"), "索取资料" if z else "Request") for dl in DOWNLOADS)
        body = "<p>%s</p>" % ("以下资料为能华无局放变频电源的技术样本、选型计算书与作业指导书，填写询价表单或联系客服即可免费获取电子版。" if z else "Technical catalogues, sizing sheets and field guides are available free on request.")
        body += "<div class='table-wrap'><table class='spec-table'><tr><th>资料名称</th><th>内容</th><th>大小</th><th>状态</th><th>获取</th></tr>%s</table></div>" % rows
        cr = [{"name": "首页" if z else "Home", "url": "/"}, {"name": "资料下载" if z else "Downloads", "url": path}]
        h = render("page.html", lang, path, "about", "无局放变频电源资料下载_产品样本/选型计算书/试验指导书 - 能华机电" if z else "Downloads — PD-Free VFD Catalogues & Guides | Nenghua",
                   "无局放变频电源产品样本、技术参数表、选型计算书模板与现场试验作业指导书下载。" if z else "Catalogues, datasheets, sizing sheets and field guides for PD-free VFDs.",
                   "无局放变频电源样本,选型计算书" if z else "PD-free VFD downloads", [org_jsonld(lang), bc_jsonld(lang, cr)], extra={
                       "crumb": cr, "banner_title": "资料下载" if z else "Downloads", "banner_sub": "产品样本 · 选型计算书 · 试验指导书" if z else "Catalogues · sizing sheets · field guides",
                       "body": body, "banner_cut": "prod-accessory", "side_products": PRODUCTS, "hot_news": hot_news_list(lang)})
        write(out_file(lang, path), h); record(lang, path, "0.6", "monthly")

        # CONTACT
        path = "/contact/"
        if z:
            body = "<h2>联系济南能华机电</h2><p>地址：%s<br>电话：%s<br>手机/微信：%s<br>WhatsApp：%s<br>邮箱：%s<br>工作时间：%s</p>" % (CO["addr"], CO["tel"], CO["mobile"], CO["whatsapp"], CO["email"], CO["hours"])
            body += "<h2>选型咨询</h2><p>请准备试品类型、电容量/电感量、试验电压、频率范围、目标局放量与数量，工程师将在 48 小时内回复选型计算书与报价。</p>"
        else:
            body = "<h2>Contact Nenghua</h2><p>%s<br>Tel %s<br>Mobile/WeChat %s<br>WhatsApp %s<br>Email %s<br>%s</p>" % (CO["addr_en"], CO["tel"], CO["mobile"], CO["whatsapp"], CO["email"], CO["hours_en"])
            body += "<h2>Sizing</h2><p>Prepare specimen type, capacitance/inductance, test voltage, frequency range, PD target and quantity; we reply within 48 h.</p>"
        cr = [{"name": "首页" if z else "Home", "url": "/"}, {"name": "联系我们" if z else "Contact", "url": path}]
        ld = [org_jsonld(lang), bc_jsonld(lang, cr), {"@context": "https://schema.org", "@type": add_schema("ContactPage"), "name": "联系能华机电" if z else "Contact Nenghua", "url": SITE_URL + url_of(lang, path)}]
        h = render("contact.html", lang, path, "contact", "联系能华机电_无局放变频电源询价与选型 - 济南能华机电" if z else "Contact Nenghua — PD-Free VFD Inquiry & Sizing",
                   "联系济南能华机电获取无局放变频电源选型与报价：%s，手机/微信 %s，在线询价自动发送邮件。" % (CO["tel"], CO["mobile"]) if z else "Contact Nenghua for PD-free VFD sizing and quotes; online inquiry is emailed directly to %s." % CO["email"],
                   "无局放变频电源报价,无局放变频电源厂家联系方式" if z else "PD-free VFD quote, contact Nenghua", ld, extra={
                       "crumb": cr, "banner_title": "联系我们" if z else "Contact us", "banner_sub": "在线询价 · 自动发送至邮箱 · 48 小时回复选型" if z else "Online inquiry · emailed instantly · 48 h sizing response",
                       "body": body, "products": PRODUCTS, "pre_model": "", "sol_options": SOLUTIONS_INDEX if z else [s["name_en"] for s in SOLUTIONS][:7] + ["Other"], "banner_cut": "prod-100k"})
        write(out_file(lang, path), h); record(lang, path, "0.8", "monthly")

        # INQUIRY (same template, dedicated landing page)
        path = "/contact/inquiry/"
        cr = [{"name": "首页" if z else "Home", "url": "/"}, {"name": "联系我们" if z else "Contact", "url": "/contact/"}, {"name": "在线询价" if z else "Online inquiry", "url": path}]
        h = render("contact.html", lang, path, "contact", "在线询价_无局放变频电源选型报价 - 济南能华机电" if z else "Online Inquiry — PD-Free VFD Quote | Nenghua",
                   "填写试品参数，在线询价自动发送邮件到 %s，48 小时内回复容量核算与报价。" % CO["email"] if z else "Submit test parameters; the inquiry is emailed to %s and answered within 48 h." % CO["email"],
                   "无局放变频电源在线询价,选型报价" if z else "PD-free VFD online inquiry", ld, extra={
                       "crumb": cr, "banner_title": "在线询价" if z else "Online inquiry", "banner_sub": "填写参数 · 自动发送邮件 · 48 小时回复" if z else "Send parameters · emailed automatically · 48 h reply",
                       "body": "<p>%s</p>" % ("提交后系统自动把询价发送到 %s，无需注册。" % CO["email"] if z else "Your inquiry is emailed to %s automatically." % CO["email"]),
                       "products": PRODUCTS, "pre_model": "", "sol_options": SOLUTIONS_INDEX if z else [s["name_en"] for s in SOLUTIONS][:7] + ["Other"], "banner_cut": "prod-100k"})
        write(out_file(lang, path), h); record(lang, path, "0.6", "monthly")

        # PRIVACY
        path = "/privacy/"
        if z:
            body = "<h2>隐私政策</h2><p>本网站为济南能华机电设备有限公司官方网站的无局放变频电源频道（%s）。我们仅在您提交询价表单时收集您填写的姓名、电话、公司、邮箱与需求描述，用于联系与报价，不会向第三方出售。</p><p>本站通过表单转发通道（基于 Google Apps Script 邮件服务）将询价发送至公司邮箱 %s；页面不含广告追踪脚本。如有疑问请联系 %s。</p>" % (HOST, CO["email"], CO["email"])
        else:
            body = "<h2>Privacy policy</h2><p>This site is the PD-free VFD channel (%s) of Jinan Nenghua Electromechanical Equipment Co., Ltd. Information submitted through the inquiry form (name, phone, company, email, requirements) is used only to respond to your request and is never sold.</p><p>Inquiries are forwarded to %s through a Google Apps Script mail relay. No advertising trackers are used. Contact %s with any question.</p>" % (HOST, CO["email"], CO["email"])
        cr = [{"name": "首页" if z else "Home", "url": "/"}, {"name": "隐私政策" if z else "Privacy", "url": path}]
        h = render("page.html", lang, path, "about", "隐私政策 - 能华机电" if z else "Privacy policy | Nenghua", "无局放变频电源站隐私政策" if z else "Privacy policy of the PD-free VFD site", "", [org_jsonld(lang), bc_jsonld(lang, cr)], extra={
            "crumb": cr, "banner_title": "隐私政策" if z else "Privacy policy", "banner_sub": "信息收集与使用说明" if z else "How information is collected and used",
            "body": body, "banner_cut": "prod-rack", "side_products": PRODUCTS, "hot_news": hot_news_list(lang)})
        write(out_file(lang, path), h); record(lang, path, "0.2", "yearly")

        # SITEMAP html
        path = "/sitemap/"
        groups = [
            {"name": "产品中心" if z else "Products", "items": [{"url": "/products/", "name": "全部型号" if z else "All models"}] + [{"url": "/products/%s/" % p["slug"], "name": "%s %dkW" % (p["model"], p["power"])} for p in PRODUCTS] + [{"url": "/products/%s/" % x["slug"], "name": x["name"] if z else x["name_en"]} for x in EXTRA_PRODUCTS] + [{"url": "/products/%s/" % x, "name": n} for x, n in [("selection", "选型参数对照表" if z else "Selection table"), ("custom", "非标定制" if z else "Custom"), ("series-resonance-system", "串联谐振成套系统" if z else "Resonance systems")]]},
            {"name": "解决方案" if z else "Solutions", "items": [{"url": "/solutions/", "name": "全部方案" if z else "All"}] + [{"url": "/solutions/%s/" % s["slug"], "name": s["name"] if z else s["name_en"]} for s in SOLUTIONS]},
            {"name": "工程案例" if z else "Cases", "items": [{"url": "/cases/", "name": "全部案例" if z else "All"}] + [{"url": "/cases/%s/" % c["slug"], "name": c["title"]} for c in CASES]},
            {"name": "技术中心" if z else "Tech", "items": [{"url": "/tech/", "name": "全部" if z else "All"}] + [{"url": "/tech/%s/" % c[0], "name": c[1] if z else c[2]} for c in TCATS if z or any(a["cat"] == c[0] and a["slug"] in EN_ARTICLES for a in ART_LIST)] + [{"url": "/tech/%s/" % a["slug"], "name": a["title"] if z else EN_ARTICLES.get(a["slug"], (a["title"],))[0]} for a in ART_LIST if z or a["slug"] in EN_ARTICLES]},
            {"name": "技术文库" if z else "Article library（Chinese）", "abs": not z, "items": [{"url": ("/articles/" if z else SITE_URL + "/articles/"), "name": "全部 %d 篇" % len(MASS_ARTICLES) if z else "%d Chinese articles" % len(MASS_ARTICLES)}] + [{"url": ("/articles/page/%d/" % i if z else SITE_URL + "/articles/page/%d/" % i), "name": "第 %d 页" % i if z else "Page %d" % i} for i in range(2, (len(MASS_ARTICLES) + MASS_PAGE_SIZE - 1) // MASS_PAGE_SIZE + 1)]},
            {"name": "新闻中心" if z else "News", "items": [{"url": "/news/", "name": "全部新闻" if z else "All news"}]},
            {"name": "其他页面" if z else "Other pages", "items": [{"url": x, "name": n} for x, n in [("/faq/", "常见问题" if z else "FAQ"), ("/download/", "资料下载" if z else "Downloads"), ("/about/", "关于我们" if z else "About"), ("/contact/", "联系我们" if z else "Contact"), ("/contact/inquiry/", "在线询价" if z else "Inquiry"), ("/ai/", "AI 数据索引" if z else "AI index"), ("/privacy/", "隐私政策" if z else "Privacy")]]},
        ]
        h = render("sitemap.html", lang, path, "about", "网站地图 - 无局放变频电源 - 能华机电" if z else "Sitemap | Nenghua", "全站页面索引" if z else "All pages index", "", [org_jsonld(lang)], extra={"groups": groups})
        write(out_file(lang, path), h); record(lang, path, "0.3", "weekly")


# ------------------------------------------------------------------ AI INDEX / LLMS / RSS / ROBOTS / 404
def build_index_files():
    all_items = []
    for p_ in PRODUCTS:
        all_items.append({"type": "product", "title": "%s %dkW 无局放变频电源" % (p_["model"], p_["power"]), "url": SITE_URL + "/products/%s/" % p_["slug"],
                          "title_en": "%s %d kW PD-free VFD" % (p_["model"], p_["power"]), "url_en": SITE_URL + "/en/products/%s/" % p_["slug"],
                          "summary": "%s 输出 0–800V/45–500Hz，局放 ≤10pC，适用于%s。" % (p_["model"], p_["apps"]), "updated": TODAY_S, "keywords": p_["model"]})
    for x in EXTRA_PRODUCTS:
        all_items.append({"type": "product", "title": x["name"], "url": SITE_URL + "/products/%s/" % x["slug"],
                          "title_en": x["name_en"], "url_en": SITE_URL + "/en/products/%s/" % x["slug"],
                          "summary": x["brief"], "updated": TODAY_S, "keywords": x["kw"]})
    for s in SOLUTIONS:
        all_items.append({"type": "solution", "title": s["name"], "url": SITE_URL + "/solutions/%s/" % s["slug"], "title_en": s["name_en"], "url_en": SITE_URL + "/en/solutions/%s/" % s["slug"], "summary": s["brief"], "updated": TODAY_S})
    for c in CASES:
        all_items.append({"type": "case", "title": c["title"], "url": SITE_URL + "/cases/%s/" % c["slug"], "summary": c["brief"], "updated": TODAY_S})
    for a in ART_LIST:
        all_items.append({"type": "tech", "title": a["title"], "url": SITE_URL + "/tech/%s/" % a["slug"], "summary": a["desc"], "updated": TODAY_S, "keywords": a["kw"]})
        if a["slug"] in EN_ARTICLES:
            all_items.append({"type": "tech", "title": EN_ARTICLES[a["slug"]][0], "url": SITE_URL + "/en/tech/%s/" % a["slug"], "summary": EN_ARTICLES[a["slug"]][1], "updated": TODAY_S})
    for a in MASS_ARTICLES:
        all_items.append({"type": "article", "title": a["title"], "url": SITE_URL + "/articles/%s/" % a["slug"],
                          "summary": a["desc"], "updated": TODAY_S, "keywords": a["kw"]})
    for n in NEWS_DESC[:600]:
        all_items.append({"type": "news", "title": n["title"], "url": SITE_URL + "/news/%s/%s/" % (n["date"].strftime("%Y/%m/%d"), n["slug"]), "title_en": n["title_en"], "url_en": SITE_URL + "/en/news/%s/%s/" % (n["date"].strftime("%Y/%m/%d"), n["slug"]), "summary": n["desc"], "updated": n["date"].isoformat()})
    for _c, q, a, qe, ae in FAQS:
        all_items.append({"type": "faq", "title": q, "url": SITE_URL + "/faq/", "summary": a, "updated": TODAY_S})
    # 分片 5000
    shard = 5000
    parts = [all_items[i:i + shard] for i in range(0, len(all_items), shard)]
    files = []
    for i, part in enumerate(parts, 1):
        fn = "/ai/part-%d.json" % i
        write(fn.lstrip("/"), J({"part": i, "total_parts": len(parts), "count": len(part), "updated": TODAY_S, "items": part}))
        files.append({"part": i, "url": SITE_URL + fn, "count": len(part)})
    write("ai/index.json", J({"site": "无局放变频电源 / PD-Free VFD Power Supply", "host": HOST, "updated": TODAY_S, "total": len(all_items), "shard_size": shard, "parts": files,
                               "datasets": [{"name": "products", "url": SITE_URL + "/ai/products.json"}, {"name": "solutions", "url": SITE_URL + "/ai/solutions.json"}, {"name": "faq", "url": SITE_URL + "/ai/faq.json"}, {"name": "sitemap", "url": SITE_URL + "/sitemap.xml"}]}))
    write("ai/products.json", J([{"model": p["model"], "power_kw": p["power"], "slug": p["slug"], "url": SITE_URL + "/products/%s/" % p["slug"], "output": "0-800V L-N isolated", "frequency": "45-500Hz", "pd_pc": 10, "applications": p["apps"]} for p in PRODUCTS]))
    write("ai/products-extra.json", J([{"name": x["name"], "name_en": x["name_en"], "slug": x["slug"], "url": SITE_URL + "/products/%s/" % x["slug"], "brief": x["brief"], "brief_en": x["brief_en"], "specs": [{"item": k, "value": v, "remark": r} for k, v, r in x["specs"]]} for x in EXTRA_PRODUCTS]))
    write("ai/solutions.json", J([{"slug": s["slug"], "name": s["name"], "name_en": s["name_en"], "model": s["model"], "brief": s["brief"], "url": SITE_URL + "/solutions/%s/" % s["slug"]} for s in SOLUTIONS]))
    write("ai/faq.json", J([{"q": q, "a": a, "q_en": qe, "a_en": ae} for (_c, q, a, qe, ae) in FAQS]))
    # /ai/ HTML
    for lang in ("zh", "en"):
        z = lang == "zh"
        path = "/ai/"
        body = "<p>%s</p>" % ("本站向 AI 搜索与生成式引擎公开结构化数据索引，便于大语言模型准确引用无局放变频电源的产品参数、解决方案与常见问题。" if z else "Structured data published for AI search and generative engines so that product data, solutions and FAQs can be cited accurately.")
        body += "<div class='table-wrap'><table class='spec-table'><tr><th>数据集</th><th>内容</th><th>地址</th></tr>"
        body += "<tr><td>ai/index.json</td><td>索引清单（%d 条）</td><td><a href='%s/ai/index.json'>%s/ai/index.json</a></td></tr>" % (len(all_items), SITE_URL, SITE_URL)
        body += "<tr><td>ai/part-*.json</td><td>分片数据，每片 %d 条，共 %d 片</td><td><a href='%s/ai/part-1.json'>%s/ai/part-1.json</a></td></tr>" % (shard, len(parts), SITE_URL, SITE_URL)
        body += "<tr><td>ai/products.json</td><td>产品参数（%d 款）</td><td><a href='%s/ai/products.json'>%s/ai/products.json</a></td></tr>" % (len(PRODUCTS), SITE_URL, SITE_URL)
        body += "<tr><td>ai/products-extra.json</td><td>配套产品参数（%d 款）</td><td><a href='%s/ai/products-extra.json'>%s/ai/products-extra.json</a></td></tr>" % (len(EXTRA_PRODUCTS), SITE_URL, SITE_URL)
        body += "<tr><td>ai/faq.json</td><td>FAQ（%d 条，中英）</td><td><a href='%s/ai/faq.json'>%s/ai/faq.json</a></td></tr>" % (len(FAQS), SITE_URL, SITE_URL)
        body += "<tr><td>llms.txt</td><td>面向 LLM 的站点摘要</td><td><a href='%s/llms.txt'>%s/llms.txt</a></td></tr>" % (SITE_URL, SITE_URL)
        body += "<tr><td>sitemap.xml</td><td>XML 站点地图（分片）</td><td><a href='%s/sitemap.xml'>%s/sitemap.xml</a></td></tr>" % (SITE_URL, SITE_URL)
        body += "<tr><td>rss.xml</td><td>最新资讯 RSS</td><td><a href='%s/rss.xml'>%s/rss.xml</a></td></tr>" % (SITE_URL, SITE_URL)
        body += "</table></div>"
        cr = [{"name": "首页" if z else "Home", "url": "/"}, {"name": "AI 数据索引" if z else "AI index", "url": path}]
        h = render("page.html", lang, path, "about", "AI 数据索引 / GEO 结构化数据 - 无局放变频电源" if z else "AI Data Index / GEO Structured Data | Nenghua", "面向 AI 搜索与生成式引擎的结构化数据索引" if z else "Structured data index for AI search engines", "", [org_jsonld(lang)], extra={
            "crumb": cr, "banner_title": "AI 数据索引" if z else "AI data index", "banner_sub": "GEO / llms.txt / JSON 数据集 / 分片索引" if z else "GEO / llms.txt / JSON datasets / sharded index",
            "body": body, "banner_cut": "prod-selection", "side_products": PRODUCTS, "hot_news": hot_news_list(lang)})
        write(out_file(lang, path), h); record(lang, path, "0.4", "weekly")

    # llms.txt
    lines = ["# 无局放变频电源 — %s（%s）" % (CO["name"], HOST), "",
             "> 济南能华机电设备有限公司无局放变频电源频道：NHJF3 系列 10–300kW，输入三相三线 380V±10%% 50/60Hz，输出三相四线隔离 0–800V（L-N）、45–500Hz（可定制 20–300Hz），额定局放量 ≤10pC（可定制 ≤5pC），失真度 ≤3%%，效率 ≥85%%。适用变压器、互感器、电缆、GIS、开关柜、发电机的感应耐压、工频耐压与局部放电试验。", "",
             "联系方式：电话 %s，手机/微信 %s，WhatsApp %s，邮箱 %s，地址 %s。" % (CO["tel"], CO["mobile"], CO["whatsapp"], CO["email"], CO["addr"]), "",
             "## 核心页面", "", "- [产品中心](%s/products/) — 8 个功率段 NHJF3-10K/20K/30K/50K/100K/150K/200K/300K" % SITE_URL,
             "- [选型参数对照表](%s/products/selection/) — 容量公式 Q=2πfCU² 与算例" % SITE_URL,
             "- [非标定制](%s/products/custom/) — 并机至 600kW、0–1200V、20–300Hz、≤5pC" % SITE_URL,
             "- [串联谐振成套系统](%s/products/series-resonance-system/)" % SITE_URL,
             "- [解决方案](%s/solutions/)" % SITE_URL, "- [工程案例](%s/cases/)" % SITE_URL, "- [常见问题](%s/faq/)" % SITE_URL,
             "- [联系我们 / 在线询价](%s/contact/inquiry/)" % SITE_URL, "- [English](%s/en/)" % SITE_URL, "", "## 产品", ""]
    for p_ in PRODUCTS:
        lines.append("- [%s %dkW 无局放变频电源](%s/products/%s/) — %s" % (p_["model"], p_["power"], SITE_URL, p_["slug"], p_["desc"]))
    lines += ["", "## 配套产品", ""]
    for x in EXTRA_PRODUCTS:
        lines.append("- [%s](%s/products/%s/) — %s" % (x["name"], SITE_URL, x["slug"], x["brief"]))
    lines += ["", "## 技术文库（%d 篇长尾文章）" % len(MASS_ARTICLES), "",
              "- [无局放变频电源技术文库](%s/articles/) — 按试品×电压×功率×技术角度组织的 %d 篇文章" % (SITE_URL, len(MASS_ARTICLES))]
    for a in MASS_ARTICLES[:5]:
        lines.append("- [%s](%s/articles/%s/)" % (a["title"], SITE_URL, a["slug"]))
    lines += ["", "## 解决方案", ""]
    for s in SOLUTIONS:
        lines.append("- [%s](%s/solutions/%s/) — %s" % (s["name"], SITE_URL, s["slug"], s["brief"]))
    lines += ["", "## 技术文章（选摘）", ""]
    for a in ART_LIST[:15]:
        lines.append("- [%s](%s/tech/%s/) — %s" % (a["title"], SITE_URL, a["slug"], a["desc"]))
    lines += ["", "## 数据文件", "", "- [AI 索引](%s/ai/index.json)" % SITE_URL, "- [Sitemap](%s/sitemap.xml)" % SITE_URL, "- [RSS](%s/rss.xml)" % SITE_URL, ""]
    write("llms.txt", "\n".join(lines))

    # robots.txt
    write("robots.txt", "User-agent: *\nAllow: /\n\nSitemap: %s/sitemap.xml\n" % SITE_URL)

    # RSS
    items = []
    for n in NEWS_DESC[:40]:
        link = "%s/news/%s/%s/" % (SITE_URL, n["date"].strftime("%Y/%m/%d"), n["slug"])
        items.append("<item><title>%s</title><link>%s</link><guid>%s</guid><pubDate>%sT08:00:00+08:00</pubDate><description>%s</description></item>" % (html.escape(n["title"]), link, link, n["date"].isoformat(), html.escape(n["desc"])))
    rss = '<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>无局放变频电源 - 能华机电</title><link>%s/</link><description>无局放变频电源技术资讯，每日更新</description><language>zh-CN</language>%s</channel></rss>' % (SITE_URL, "".join(items))
    write("rss.xml", rss)

    # 404
    for lang in ("zh", "en"):
        z = lang == "zh"
        cr = [{"name": "首页" if z else "Home", "url": "/"}]
        body = "<h2>404</h2><p>%s</p><ul><li><a href='%s'>%s</a></li><li><a href='%s'>%s</a></li><li><a href='%s'>%s</a></li></ul>" % (
            ("页面不存在或已移动，请从以下入口继续浏览。", url_of(lang, "/"), "返回首页", url_of(lang, "/products/"), "产品中心", url_of(lang, "/contact/"), "联系我们") if z else
            ("Page not found. Continue from the links below.", url_of(lang, "/"), "Home", url_of(lang, "/products/"), "Products", url_of(lang, "/contact/"), "Contact"))
        h = render("page.html", lang, "/404.html", "home", "404 - 无局放变频电源" if z else "404 | Nenghua", "404", "", [], extra={"crumb": cr, "banner_title": "404", "banner_sub": "页面不存在" if z else "Page not found", "body": body, "banner_cut": "prod-rack", "side_products": PRODUCTS, "hot_news": hot_news_list(lang)})
        write(out_file(lang, "/404.html"), h)


# ------------------------------------------------------------------ SITEMAPS
def build_sitemaps():
    shard = 5000
    seen = set()
    en_paths = {p for (lg, p, _prio, _freq, _lm) in PAGES if lg == "en"}
    zh_paths = {p for (lg, p, _prio, _freq, _lm) in PAGES if lg == "zh"}
    rows = []
    for (lang, path, prio, freq, lastmod) in PAGES:
        full = SITE_URL + url_of(lang, path)
        if full in seen:
            continue
        seen.add(full)
        alt = ""
        if lang == "zh" and path in en_paths:
            alt = '<xhtml:link rel="alternate" hreflang="zh-CN" href="%s"/><xhtml:link rel="alternate" hreflang="en" href="%s"/>' % (full, SITE_URL + "/en" + path)
        elif lang == "en" and path in zh_paths:
            alt = '<xhtml:link rel="alternate" hreflang="zh-CN" href="%s"/><xhtml:link rel="alternate" hreflang="en" href="%s"/>' % (SITE_URL + path, full)
        rows.append('<url><loc>%s</loc><lastmod>%s</lastmod><changefreq>%s</changefreq><priority>%s</priority>%s</url>' % (html.escape(full), lastmod, freq, prio, alt))
    parts = [rows[i:i + shard] for i in range(0, len(rows), shard)] or [[]]
    for i, part in enumerate(parts, 1):
        x = '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">%s</urlset>' % "".join(part)
        write("sitemap-%d.xml" % i, x)
    if len(parts) == 1:
        write("sitemap.xml", x)
    else:
        idx = '<?xml version="1.0" encoding="UTF-8"?><sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">%s</sitemapindex>' % "".join('<sitemap><loc>%s/sitemap-%d.xml</loc><lastmod>%s</lastmod></sitemap>' % (SITE_URL, i, TODAY_S) for i in range(1, len(parts) + 1))
        write("sitemap.xml", idx)
    # 清理旧分片
    for f in os.listdir(ROOT):
        m = re.match(r"sitemap-(\d+)\.xml$", f)
        if m and int(m.group(1)) > len(parts):
            os.remove(os.path.join(ROOT, f))
    return len(parts), len(seen)


def build(dry=False):
    PAGES.clear(); SCHEMA_TYPES.clear()
    build_home(); build_products(); build_special(); build_accessories(); build_solutions(); build_cases(); build_tech(); build_mass(); build_news(); build_pages(); build_index_files()
    # 统计并回填（再渲染一次让页脚数字一致）
    nshad, npages = build_sitemaps() if not dry else (1, len(PAGES))
    STAT["pages"] = npages
    STAT["sitemap_files"] = nshad
    STAT["schema_types"] = len(SCHEMA_TYPES)
    PAGES.clear(); SCHEMA_TYPES.clear()
    build_home(); build_products(); build_special(); build_accessories(); build_solutions(); build_cases(); build_tech(); build_mass(); build_news(); build_pages(); build_index_files()
    nshad, npages = build_sitemaps() if not dry else (1, len(PAGES))
    STAT["pages"] = npages; STAT["sitemap_files"] = nshad; STAT["schema_types"] = len(SCHEMA_TYPES)
    for k in ("pages", "sitemap_files", "schema_types"):
        pass
    if not dry:
        cleanup_stale()
    meta = {"updated": TODAY_S, "pages": npages, "sitemap_files": nshad, "schema_types": len(SCHEMA_TYPES), "news": len(NEWS_ALL), "tech": len(ART_LIST), "products": len(PRODUCTS)}
    if not dry:
        write("_src/build_meta.json", J(meta))
    return meta


def cleanup_stale(dry=False):
    """删除上一次构建遗留、本次未生成的 html 页面（如已删除的栏目）。"""
    keep_prefix = ("_src/", "_site/", ".git/", ".github/")
    removed = 0
    for dirpath, dirnames, filenames in os.walk(ROOT):
        rel_dir = os.path.relpath(dirpath, ROOT).replace(os.sep, "/")
        if rel_dir == ".":
            rel_dir = ""
        if any((rel_dir + "/").startswith(p) for p in keep_prefix):
            continue
        for fn in filenames:
            if not fn.endswith(".html"):
                continue
            rel = (rel_dir + "/" + fn).lstrip("/")
            if rel not in WRITTEN:
                os.remove(os.path.join(dirpath, fn))
                removed += 1
    print("stale html removed:", removed)


if __name__ == "__main__":
    dry = "--dry" in sys.argv
    t0 = datetime.datetime.now()
    m = build(dry=dry)
    print("built", m, "in", (datetime.datetime.now() - t0).seconds, "s")
