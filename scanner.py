import json, re, os, html
from datetime import datetime, timezone
from urllib.parse import urljoin, urlparse, urlunparse, parse_qsl, urlencode, unquote
import requests
from bs4 import BeautifulSoup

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
    "teknosa.com": "Teknosa",
    "bim.com.tr": "BİM",
    "a101.com.tr": "A101",
    "sokmarket.com.tr": "ŞOK",
    "migros.com.tr": "Migros",
    "n11.com": "n11",
    "pazarama.com": "Pazarama",
    "idefix.com": "idefix",
    "mediamarkt.com.tr": "MediaMarkt",
    "vatanbilgisayar.com": "Vatan",
    "ciceksepeti.com": "Çiçeksepeti",
    "pttavm.com": "PttAVM",
    "decathlon.com.tr": "Decathlon",
    "boyner.com.tr": "Boyner",
    "gratis.com": "Gratis",
    "watsons.com.tr": "Watsons",
    "rossmann.com.tr": "Rossmann",
    "carrefoursa.com": "CarrefourSA",
    "koctas.com.tr": "Koçtaş",
    "lcw.com": "LCW",
    "lcwaikiki.com": "LCW",
    "defacto.com.tr": "DeFacto",
    "zara.com": "Zara",
    "adidas.com.tr": "Adidas",
    "nike.com": "Nike",
    "dr.com.tr": "D&R",
    "kitapyurdu.com": "Kitapyurdu",
    "sephora.com.tr": "Sephora",
    "ikea.com.tr": "IKEA",
    "itopya.com": "İtopya",
    "gaming.gen.tr": "Gaming.Gen.TR",
    "sinerji.gen.tr": "Sinerji",
    "incehesap.com": "İncehesap",
    "apple.com": "Apple",
    "samsung.com": "Samsung",
    "mi.com": "Xiaomi",
    "getir.com": "Getir",
}

BRIDGE_DOMAINS = (
    "zxro.com", "onu.al", "onual.com", "onual.co", "bit.ly", "tinyurl.com", "t.co",
    "cutt.ly", "is.gd", "rb.gy", "shorturl.at", "t.ly", "ow.ly", "buff.ly",
    "dlvr.it", "lnk.bio", "lnkd.in", "goo.gl", "tr.ee", "reklamaction.com",
    "click.linksynergy.com", "go.skimresources.com", "kuponla.com",
    "ozelfirsat.com", "yurticifirsat.com", "indirim.me", "l.instagram.com",
    "l.facebook.com", "t.me", "telegram.me",
)

SHORTENER_DOMAINS = BRIDGE_DOMAINS + (
    "amzn.to", "ty.gl", "hb.biz", "app.hb.biz",
    "trendyol.onelink.me", "hepsiburada.onelink.me",
    "s.click.aliexpress.com", "enesozen.com",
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

def is_shortener_url(url):
    host = get_host(url)
    return (not host) or any(domain_matches(host, d) for d in SHORTENER_DOMAINS)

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

def resolve_url(url):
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
        emb = extract_embedded_url(curr)
        if emb:
            curr = emb
            if is_store_url(curr):
                break
            continue
        if is_store_url(curr):
            break

        try:
            r = SESSION.get(curr, allow_redirects=False, timeout=6, stream=True)
        except Exception as e:
            print(f"Link acilamadi ({curr}): {e}")
            break

        try:
            if r.status_code in (301, 3
