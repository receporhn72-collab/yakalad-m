import json, re, os
from datetime import datetime, timezone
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

STORES = {
    "trendyol": "Trendyol",
    "hepsiburada": "Hepsiburada",
    "amazon": "Amazon",
    "amzn.to": "Amazon",
    "teknosa": "Teknosa",
    "bim.com.tr": "BİM",
    "a101": "A101",
    "sokmarket": "ŞOK",
    "şok": "ŞOK",
    "migros": "Migros",
}

def detect_store(text, url):
    hay = f"{text} {url}".lower()
    for key, name in STORES.items():
        if key in hay:
            return name
    return "Diğer"

def parse_price(text):
    p1 = r'(?:₺|TL|tl)\s*(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d{1,2}))?'
    p2 = r'(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d{1,2}))?\s*(?:₺|TL|tl)'
    m = re.search(p1, text) or re.search(p2, text)
    if not m:
        return None
    whole = m.group(1).replace('.', '')
    dec = (m.group(2) or '00').ljust(2, '0')
    val = float(f"{whole}.{dec}")
    return round(val, 2) if val >= 5 else None

def extract_image(msg):
    selectors = [
        ".tgme_widget_message_photo_wrap",
        ".link_preview_image",
        ".link_preview_right_image",
    ]
    for sel in selectors:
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

def fetch_channel(ch):
    url = f"https://t.me/s/{ch}"
    r = requests.get(url, timeout=15, headers={"User-Agent": "Mozilla/5.0"})
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    items = []
    for msg in soup.select(".tgme_widget_message"):
        box = msg.select_one(".tgme_widget_message_text")
        if not box:
            continue
        text = box.get_text("\n", strip=True)
        price = parse_price(text)
        if not price:
            continue
        link = ""
        for a in box.select("a[href]"):
            href = a["href"]
            if href.startswith("http") and "t.me/" not in href:
                link = href
                break
        if not link:
            continue
        title = text.split("\n")[0][:90].strip()
        store = detect_store(text, link)
        image = extract_image(msg)
        items.append({
            "id": make_id(title, store),
            "title": title,
            "store": store,
            "price": price,
            "url": link,
            "image": image,
        })
    return items

def load_json(path, default):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return default

def main():
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    history = load_json("history.json", {})

    for ch in CHANNELS:
        try:
            for item in fetch_channel(ch):
                rec = history.setdefault(item["id"], {
                    "title": item["title"],
                    "store": item["store"],
                    "url": item["url"],
                    "image": "",
                    "points": []
                })
                rec["title"] = item["title"]
                rec["url"] = item["url"]
                if item["image"]:
                    rec["image"] = item["image"]
                pts = [p for p in rec["points"] if p["date"] != today]
                pts.append({"date": today, "price": item["price"]})
                rec["points"] = sorted(pts, key=lambda x: x["date"])[-180:]
        except Exception as e:
            print(f"{ch} hatasi: {e}")

    deals = []
    for item_id, rec in history.items():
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

    deals.sort(key=lambda x: (not x["isLowest180"], x["price"] - x["avg180"]))

    with open("history.json", "w", encoding="utf-8") as f:
        json.dump(history, f, ensure_ascii=False, indent=2)
    with open("deals.json", "w", encoding="utf-8") as f:
        json.dump({"updatedAt": datetime.now(timezone.utc).isoformat(), "deals": deals}, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
