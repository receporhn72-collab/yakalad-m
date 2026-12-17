import json, re, os, html, time
from datetime import datetime, timezone, timedelta
from urllib.parse import urljoin, urlparse, urlunparse, parse_qsl, urlencode, unquote
import requests
from bs4 import BeautifulSoup

PAGES_PER_CHANNEL = 1
BACKFILL_PAGES = 10
CHANNEL_TIME_BUDGET = 22

CHANNELS = [
    "onual_firsat",
    "amazonozel",
    "enesozen",
    "guncelaktuelindirim",
    "indirimleri_amazon",
    "indirimbakanligi",
    "cihaztv",
    "ozelfirsat",
    "kuponla",
    "yurticifirsat",
]

STORE_DOMAINS = {
    "trendyol.com": "Trendyol",
    "hepsiburada.com": "Hepsiburada",
    "amazon.com.tr": "Amazon",
    "amazon.com": "Amazon",
    "n11.com": "n11",
    "pazarama.com": "Pazarama",
    "idefix.com": "idefix",
    "ciceksepeti.com": "Çiçeksepeti",
    "pttavm.com": "PttAVM",
    "teknosa.com": "Teknosa",
    "mediamarkt.com.tr": "MediaMarkt",
    "vatanbilgisayar.com": "Vatan",
    "itopya.com": "İtopya",
    "gaming.gen.tr": "Gaming.Gen.TR",
    "sinerji.gen.tr": "Sinerji",
    "incehesap.com": "İncehesap",
    "monsternotebook.com.tr": "Monster",
    "apple.com": "Apple",
    "samsung.com": "Samsung",
    "mi.com": "Xiaomi",
    "bim.com.tr": "BİM",
    "a101.com.tr": "A101",
    "sokmarket.com.tr": "ŞOK",
    "migros.com.tr": "Migros",
    "carrefoursa.com": "CarrefourSA",
    "getir.com": "Getir",
    "decathlon.com.tr": "Decathlon",
    "boyner.com.tr": "Boyner",
    "beymen.com": "Beymen",
    "lcw.com": "LCW",
    "lcwaikiki.com": "LCW",
    "defacto.com.tr": "DeFacto",
    "koton.com": "Koton",
    "mavi.com": "Mavi",
    "flo.com.tr": "FLO",
    "colins.com.tr": "Colin's",
    "penti.com": "Penti",
    "zara.com": "Zara",
    "hm.com": "H&M",
    "mango.com": "Mango",
    "adidas.com.tr": "Adidas",
    "nike.com": "Nike",
    "puma.com": "Puma",
    "gratis.com": "Gratis",
    "watsons.com.tr": "Watsons",
    "rossmann.com.tr": "Rossmann",
    "sephora.com.tr": "Sephora",
    "yvesrocher.com.tr": "Yves Rocher",
    "koctas.com.tr": "Koçtaş",
    "bauhaus.com.tr": "Bauhaus",
    "ikea.com.tr": "IKEA",
    "karaca.com": "Karaca",
    "englishhome.com": "English Home",
    "madamecoco.com": "Madame Coco",
    "evidea.com": "Evidea",
    "ebebek.com": "ebebek",
    "toyzzshop.com": "Toyzz Shop",
    "dr.com.tr": "D&R",
    "kitapyurdu.com": "Kitapyurdu",
    "bkmkitap.com": "BKM Kitap",
}

BRIDGE_DOMAINS = (
    "zxro.com", "onu.al", "onual.com", "onual.co", "bit.ly", "tinyurl.com", "t.co",
    "cutt.ly", "is.gd", "rb.gy", "shorturl.at", "t.ly", "ow.ly", "buff.ly",
    "dlvr.it", "lnk.bio", "lnkd.in", "goo.gl", "tr.ee", "reklamaction.com",
    "click.linksynergy.com", "go.skimresources.com", "kuponla.com",
    "ozelfirsat.com", "yurticifirsat.com", "indirim.me", "l.instagram.com",
    "l.facebook.com", "t.me", "telegram.me",
)

IGNORE_DOMAINS = (
    "instagram.com", "facebook.com", "twitter.com", "x.com", "youtube.com",
    "whatsapp.com", "wa.me", "tiktok.com", "linkedin.com", "pinterest.com",
    "google.com", "play.google.com", "apps.apple.com", "cloudflare.com",
    "gstatic.com", "googleapis.com", "w3.org", "schema.org",
)

DROP_PARAMS = {
    "fbclid", "gclid", "yclid", "msclkid", "ref", "ref_", "tag",
    "linkcode", "linkid", "camp", "creative", "creativeasin", "adid",
    "srsltid", "ascsubtag", "aff_id", "aff_sub", "aff_sub2", "affiliate",
    "wbraid", "gbraid", "adjust_t", "adjust_campaign", "adjust_adgroup",
    "adjust_creative", "adjust_tracker", "c_id", "click_id",
}

REDIRECT_PARAMS = ("url", "u", "target", "redirect", "redirect_url", "to", "dest", "link", "r", "next")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8",
}

SKIP_TITLE_PAT = re.compile(
    r'^(?:f[ıi]rsat(?:\s+[üu]r[üu]n[üu])?|indirim(?:li)?|kampanya|stok(?:ta)?|link\s*:?|sat[ıi]n\s*al|hemen\s*al|fiyat\s*:?|amazon|trendyol|hepsiburada|n11|kuponla|reklam|i[şs]birli[ğg]i|#[a-z0-9çğıöşü_]+|https?://)',
    re.I
)

PRICE_INNER = r'(?:(?:₺|TL|tl)\s*(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d{1,2}))?|(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d{1,2}))?\s*(?:₺|TL|tl))'
PRICE_PAT = re.compile(PRICE_INNER)
OLD_LABEL_BEFORE = re.compile(
    r'(?:eski|normal|piyasa|liste|önceki|ilk|mağaza)\s*fiyat[ıi]?\s*[:\-]?\s*' + PRICE_INNER,
    re.I
)
OLD_LABEL_AFTER = re.compile(
    PRICE_INNER + r'\s*(?:yerine|\'?\s*d[ae]n\b|->|→|yer\.)',
    re.I
)
SKIP_AFTER_PAT = re.compile(
    r'^\s*(?:kupon|indirim\b|puan|hediye|taksit|nakit|bonus|chip|kargo\s*ücret)'
)

RESOLVE_CACHE = {}
SESSION = requests.Session()
SESSION.headers.update(HEADERS)

def get_host(url):
    try:
        host = urlparse(url).netloc.lower().split(":")[0]
        return host[4:] if host.startswith("www.") else host
    except Exception:
        return ""

def domain_matches(host, domain):
    return host == domain or host.endswith("." + domain)

def is_store_url(url):
    host = get_host(url)
    return any(domain_matches(host, d) for d in STORE_DOMAINS)

def is_bridge_url(url):
    host = get_host(url)
    return (not host) or any(domain_matches(host, d) for d in BRIDGE_DOMAINS)

def is_ignored_url(url):
    host = get_host(url)
    return any(domain_matches(host, d) for d in IGNORE_DOMAINS)

def clean_url(url):
    try:
        p = urlparse(url)
        if p.scheme not in ("http", "https") or not p.netloc:
            return url
        kept = []
        for k, v in parse_qsl(p.query, keep_blank_values=False):
            kl = k.lower()
            if kl.startswith(("utm_", "pf_rd_", "pd_rd_", "adj_")) or kl in DROP_PARAMS:
                continue
            kept.append((k, v))
        return urlunparse((p.scheme, p.netloc, p.path, p.params, urlencode(kept, doseq=True), ""))
    except Exception:
        return url

def product_key(url):
    try:
        p = urlparse(url)
        host = get_host(url)
        path = p.path.rstrip("/")
        if "amazon." in host:
            m = re.search(r'/(?:dp|gp/product)/([A-Za-z0-9]{10})', path)
            if m:
                return f"amazon:{m.group(1).lower()}"
        if "trendyol.com" in host:
            m = re.search(r'-p-(\d+)', path)
            if m:
                return f"trendyol:{m.group(1)}"
        if "hepsiburada.com" in host:
            m = re.search(r'-pm?-([A-Za-z0-9]+)', path)
            if m:
                return f"hepsiburada:{m.group(1).lower()}"
        if "n11.com" in host:
            m = re.search(r'-(\d{6,})$', path)
            if m:
                return f"n11:{m.group(1)}"
        if "teknosa.com" in host:
            m = re.search(r'-p-(\d+)', path)
            if m:
                return f"teknosa:{m.group(1)}"
        if "mediamarkt.com.tr" in host:
            m = re.search(r'-(\d{6,})\.html$', path)
            if m:
                return f"mediamarkt:{m.group(1)}"
        if "pazarama.com" in host:
            m = re.search(r'-p-(\d+)', path)
            if m:
                return f"pazarama:{m.group(1)}"
        if len(path) >= 8:
            return f"{host}:{path.lower()}"
    except Exception:
        pass
    return ""

def extract_embedded_url(url):
    try:
        for k, v in parse_qsl(urlparse(url).query):
            if k.lower() in REDIRECT_PARAMS:
                cand = unquote(v).strip()
                if cand.startswith(("http://", "https://")) and not is_bridge_url(cand):
                    return cand
    except Exception:
        pass
    return ""

def extract_html_redirect(body, base_url):
    m = re.search(r'<meta[^>]+http-equiv=["\']?refresh["\']?[^>]+content=["\']?\s*\d+\s*;\s*url=([^"\'>\s]+)', body, re.I)
    if not m:
        m = re.search(r'<meta[^>]+content=["\']?\s*\d+\s*;\s*url=([^"\'>\s]+)["\']?[^>]+http-equiv=["\']?refresh', body, re.I)
    if m:
        return urljoin(base_url, html.unescape(m.group(1).strip("'\" ")))

    norm = body.replace("\\/", "/")
    for pat in (
        r'(?:window\.|document\.)?location(?:\.href)?\s*=\s*["\'](https?://[^"\'\s<>]+)["\']',
        r'location\.replace\(\s*["\'](https?://[^"\'\s<>]+)["\']\s*\)',
        r'window\.open\(\s*["\'](https?://[^"\'\s<>]+)["\']',
    ):
        for hit in re.findall(pat, norm, re.I):
            cand = html.unescape(hit)
            if not is_bridge_url(cand) and not is_ignored_url(cand):
                return cand

    for hit in re.findall(r'https?://[^\s"\'<>\\)]+', norm, re.I):
        cand = html.unescape(hit.rstrip(".,;"))
        if any(cand.lower().endswith(ext) for ext in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".ico", ".css", ".js", ".woff2")):
            continue
        if is_store_url(cand):
            return cand

    soup = BeautifulSoup(body, "html.parser")
    base_host = get_host(base_url)
    for a in soup.select("a[href]"):
        href = urljoin(base_url, html.unescape(a["href"].strip()))
        if href.startswith(("http://", "https://")) and get_host(href) != base_host and not is_bridge_url(href) and not is_ignored_url(href):
            return href
    return ""

def resolve_url(url, deadline=None):
    url = url.strip()
    if not url.startswith(("http://", "https://")):
        return ""
    if url in RESOLVE_CACHE:
        return RESOLVE_CACHE[url]
    if is_store_url(url):
        res = clean_url(url)
        RESOLVE_CACHE[url] = res
        return res

    curr = url
    for _ in range(8):
        if deadline and time.time() > deadline:
            break
        emb = extract_embedded_url(curr)
        if emb:
            curr = emb
            if is_store_url(curr):
                break
            continue
        if is_store_url(curr):
            break

        try:
            r = SESSION.get(curr, allow_redirects=False, timeout=5, stream=True)
        except Exception as e:
            print(f"Link acilamadi ({curr}): {e}")
            break

        try:
            if r.status_code in (301, 302, 303, 307, 308):
                loc = r.headers.get("Location", "").strip()
                if not loc:
                    break
                nxt = urljoin(curr, loc)
                if nxt == curr:
                    break
                curr = nxt
                if is_store_url(curr):
                    break
                continue

            ctype = r.headers.get("Content-Type", "").lower()
            if r.status_code == 200 and "text/html" in ctype:
                raw = b""
                for chunk in r.iter_content(chunk_size=16384):
                    raw += chunk
                    if len(raw) >= 200000:
                        break
                body = raw.decode("utf-8", errors="ignore")
                nxt = extract_html_redirect(body, curr)
                if nxt and nxt != curr:
                    curr = nxt
                    if is_store_url(curr):
                        break
                    continue
        finally:
            r.close()
        break

    final = clean_url(curr)
    RESOLVE_CACHE[url] = final
    return final

def detect_store(text, url):
    host = get_host(url)
    for dom, name in STORE_DOMAINS.items():
        if domain_matches(host, dom):
            return name
    hay = text.lower()
    for dom, name in STORE_DOMAINS.items():
        if dom.split(".")[0] in hay and len(dom.split(".")[0]) >= 4:
            return name
    return "Diğer"

def extract_title(text):
    lines = [re.sub(r'^[^\wçğıöşüÇĞİÖŞÜ]+', '', ln).strip() for ln in text.split("\n")]
    lines = [ln for ln in lines if len(ln) >= 6 and not ln.lower().startswith("http")]
    for ln in lines:
        if re.fullmatch(r'[\d.,\s₺tlTL]+', ln):
            continue
        if SKIP_TITLE_PAT.match(ln) and len(ln) < 35:
            continue
        return ln[:90].strip()
    return lines[0][:90].strip() if lines else ""

def extract_match_val(m):
    whole = (m.group(1) or m.group(3)).replace('.', '')
    dec = (m.group(2) or m.group(4) or '00').ljust(2, '0')
    val = float(f"{whole}.{dec}")
    return round(val, 2) if val >= 5 else None

def parse_prices(text, box):
    candidates = []
    for m in PRICE_PAT.finditer(text):
        val = extract_match_val(m)
        if not val:
            continue
        after = text[m.end():m.end() + 20].lower()
        if SKIP_AFTER_PAT.match(after):
            continue
        candidates.append(val)
    if not candidates:
        return None, None
    curr = min(candidates)

    old_candidates = []
    for tag in box.select("s, del, strike"):
        for m in PRICE_PAT.finditer(tag.get_text(" ", strip=True)):
            val = extract_match_val(m)
            if val:
                old_candidates.append(val)
    for pat in (OLD_LABEL_BEFORE, OLD_LABEL_AFTER):
        for m in pat.finditer(text):
            val = extract_match_val(m)
            if val:
                old_candidates.append(val)

    old_candidates = [v for v in old_candidates if curr < v <= curr * 4]
    old_price = min(old_candidates) if old_candidates else None
    return curr, old_price

def extract_post_date(msg, fallback):
    t = msg.select_one("time[datetime]")
    if t and t.get("datetime"):
        raw = t["datetime"].strip().replace("Z", "+00:00")
        try:
            return datetime.fromisoformat(raw).astimezone(timezone.utc).strftime("%Y-%m-%d")
        except Exception:
            m = re.match(r'(\d{4}-\d{2}-\d{2})', raw)
            if m:
                return m.group(1)
    return fallback

def extract_image(msg):
    for sel in (
        ".tgme_widget_message_photo_wrap",
        ".link_preview_image",
        ".link_preview_right_image",
        ".tgme_widget_message_video_thumb",
    ):
        el = msg.select_one(sel)
        if not el:
            continue
        style = el.get("style", "")
        m = re.search(r"background-image:\s*url\(['\"]?(https?://[^'\")]+)['\"]?\)", style)
        if m:
            return m.group(1)
    img = msg.select_one(".tgme_widget_message_grouped_wrap img, .link_preview_image img")
    if img and img.get("src", "").startswith("http"):
        return img["src"]
    return ""

def make_id(title, store):
    words = re.findall(r'[a-z0-9çğıöşü]+', title.lower())[:6]
    return f"{store.lower()}-{'-'.join(words)}"

def fetch_channel(ch, pages, fallback_date):
    items = []
    before = None
    seen_ids = set()
    ch_deadline = time.time() + CHANNEL_TIME_BUDGET

    for _ in range(pages):
        if time.time() > ch_deadline:
            break
        url = f"https://t.me/s/{ch}" + (f"?before={before}" if before else "")
        r = SESSION.get(url, timeout=12)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        msgs = soup.select(".tgme_widget_message")
        if not msgs:
            break
        page_nums = []
        for msg in msgs:
            dp = msg.get("data-post", "")
            if "/" in dp:
                tail = dp.split("/")[-1]
                if tail.isdigit():
                    num = int(tail)
                    page_nums.append(num)
                    if num in seen_ids:
                        continue
                    seen_ids.add(num)
            box = msg.select_one(".tgme_widget_message_text")
            if not box:
                continue
            text = box.get_text("\n", strip=True)
            price, old_price = parse_prices(text, box)
            if not price:
                continue
            if time.time() > ch_deadline:
                break
            link_els = msg.select(
                ".tgme_widget_message_text a[href], "
                "a.tgme_widget_message_link_preview[href], "
                "a.tgme_widget_message_inline_button[href]"
            )
            links = []
            for a in link_els:
                href = a.get("href", "").strip()
                if href.startswith("http") and "t.me/" not in href and not is_ignored_url(href):
                    if href not in links:
                        links.append(href)
            if not links:
                continue
            direct = [u for u in links if is_store_url(u)]
            non_bridge = [u for u in links if not is_bridge_url(u) and u not in direct]
            rest = [u for u in links if u not in direct and u not in non_bridge]
            link = ""
            for cand in (direct + non_bridge + rest)[:3]:
                resolved = resolve_url(cand, deadline=ch_deadline)
                if resolved and is_store_url(resolved):
                    link = resolved
                    break
            if not link:
                continue
            title = extract_title(text)
            if not title:
                continue
            store = detect_store(text, link)
            image = extract_image(msg)
            post_date = extract_post_date(msg, fallback_date)
            items.append({
                "id": make_id(title, store),
                "title": title,
                "store": store,
                "price": price,
                "old_price": old_price,
                "date": post_date,
                "url": link,
                "image": image,
            })
        if not page_nums:
            break
        nxt_before = min(page_nums)
        if before is not None and nxt_before >= before:
            break
        before = nxt_before
    return items

def mix_by_store(items):
    buckets = {}
    for d in items:
        buckets.setdefault(d["store"], []).append(d)
    out = []
    while buckets:
        for st in list(buckets.keys()):
            out.append(buckets[st].pop(0))
            if not buckets[st]:
                del buckets[st]
    return out

def load_json(path, default):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return default

def main():
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    history = load_json("history.json", {})

    all_dates_before = {p["date"] for rec in history.values() for p in rec.get("points", [])}
    pages = BACKFILL_PAGES if len(all_dates_before) < 10 else PAGES_PER_CHANNEL

    key_map = {}
    for eid, rec in history.items():
        pk = product_key(rec.get("url", ""))
        if pk:
            key_map[pk] = eid

    for ch in CHANNELS:
        try:
            for item in fetch_channel(ch, pages, today):
                pk = product_key(item["url"])
                item_id = key_map.get(pk) if pk else None
                if not item_id:
                    item_id = item["id"]
                    if pk:
                        key_map[pk] = item_id

                rec = history.setdefault(item_id, {
                    "title": item["title"],
                    "store": item["store"],
                    "url": item["url"],
                    "image": "",
                    "lastSeen": item["date"],
                    "points": []
                })

                if item["date"] >= rec.get("lastSeen", ""):
                    rec["title"] = item["title"]
                    rec["lastSeen"] = item["date"]
                    if is_store_url(item["url"]):
                        rec["url"] = item["url"]
                        rec["store"] = item["store"]
                    if item["image"]:
                        rec["image"] = item["image"]
                elif not rec.get("image") and item["image"]:
                    rec["image"] = item["image"]

                pts_by_date = {p["date"]: p for p in rec.get("points", [])}
                existing = pts_by_date.get(item["date"])
                if existing is None or existing.get("source") == "stated" or item["price"] < existing["price"]:
                    pts_by_date[item["date"]] = {"date": item["date"], "price": item["price"]}

                if item["old_price"]:
                    prev_dt = (datetime.strptime(item["date"], "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
                    if prev_dt not in pts_by_date:
                        pts_by_date[prev_dt] = {"date": prev_dt, "price": item["old_price"], "source": "stated"}

                rec["points"] = sorted(pts_by_date.values(), key=lambda x: x["date"])[-180:]
        except Exception as e:
            print(f"{ch} hatasi: {e}")

    retry_deadline = time.time() + 30
    deals = []
    skipped = 0
    for item_id, rec in history.items():
        if not is_store_url(rec.get("url", "")) and rec.get("resolveTried") != today and time.time() < retry_deadline:
            rec["resolveTried"] = today
            resolved = resolve_url(rec.get("url", ""), deadline=retry_deadline)
            if resolved and is_store_url(resolved):
                rec["url"] = resolved
                rec["store"] = detect_store(rec.get("title", ""), resolved)
        if not is_store_url(rec.get("url", "")):
            skipped += 1
            continue

        prices = [p["price"] for p in rec["points"]]
        if not prices:
            continue
        curr = prices[-1]
        low180 = min(prices)
        avg180 = round(sum(prices) / len(prices), 2)
        p60 = prices[-60:]
        low60 = min(p60)
        avg60 = round(sum(p60) / len(p60), 2)
        deals.append({
            "id": item_id,
            "title": rec["title"],
            "store": rec["store"],
            "url": rec["url"],
            "image": rec.get("image", ""),
            "price": curr,
            "low180": low180,
            "avg180": avg180,
            "isLowest180": curr <= low180,
            "low60": low60,
            "avg60": avg60,
            "daysTracked": len(prices),
            "history180": prices,
            "history60": p60,
        })

    deals.sort(key=lambda x: (
        not x["isLowest180"],
        x["daysTracked"] < 2,
        (x["price"] - x["avg180"]) / max(x["avg180"], 1.0),
    ))
    lowest_hist = [d for d in deals if d["isLowest180"] and d["daysTracked"] >= 2]
    lowest_flat = [d for d in deals if d["isLowest180"] and d["daysTracked"] < 2]
    others = [d for d in deals if not d["isLowest180"]]
    deals = mix_by_store(lowest_hist) + mix_by_store(lowest_flat) + mix_by_store(others)

    all_dates_after = {p["date"] for rec in history.values() for p in rec.get("points", [])}
    with_hist = sum(1 for d in deals if d["daysTracked"] >= 2)

    with open("history.json", "w", encoding="utf-8") as f:
        json.dump(history, f, ensure_ascii=False, indent=2)
    with open("deals.json", "w", encoding="utf-8") as f:
        json.dump({"updatedAt": datetime.now(timezone.utc).isoformat(), "deals": deals}, f, ensure_ascii=False, indent=2)
    print(f"Kaydedilen urun: {len(deals)} | Gecmisli urun: {with_hist} | Farkli tarih sayisi: {len(all_dates_after)} | Atlanan araci link: {skipped}")

if __name__ == "__main__":
    main()
