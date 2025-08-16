import os
import json
import time
from typing import Dict, Any, List, Tuple, Set
import requests

# ====================== CONFIG PATHS ======================
CONFIG_PATH = "config.json"
CITIES_PATH = "cities.json"
SEEN_PATH = "data/seen_ids.json"

# ====================== TELEGRAM SETUP ======================
BOT_TOKEN = os.getenv("BOT_TOKEN")
CHAT_ID = os.getenv("CHAT_ID")

# Wallapop search endpoint
WALLAPOP_SEARCH_URL = "https://api.wallapop.com/api/v3/general/search"

# HTTP headers to mimic a browser
HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json"
}

# ====================== HELPER FUNCTIONS ======================

def send_telegram(text: str) -> None:
    # Send a message to Telegram using bot token and chat_id
    if not BOT_TOKEN or not CHAT_ID:
        print("⚠️ BOT_TOKEN/CHAT_ID not set, skipping:", text)
        return
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    try:
        r = requests.post(url, data={"chat_id": CHAT_ID, "text": text})
        if r.status_code != 200:
            print("⚠️ Telegram error:", r.status_code, r.text)
    except Exception as e:
        print("⚠️ Telegram exception:", e)

def ensure_dirs() -> None:
    # Ensure that the data directory exists
    os.makedirs(os.path.dirname(SEEN_PATH), exist_ok=True)

def load_json(path: str, default):
    # Load JSON from file, return default if file not found
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default

def save_json(path: str, data) -> None:
    # Save JSON data to file
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def geocode_city(city: str) -> Tuple[float, float]:
    # Fallback geocoding using Nominatim if city not found in cities.json
    try:
        url = "https://nominatim.openstreetmap.org/search"
        params = {"q": city, "format": "json", "limit": 1}
        r = requests.get(url, params=params, headers={"User-Agent": "WallapopMonitor/1.0"})
        if r.status_code == 200:
            data = r.json()
            if data:
                return float(data[0]["lat"]), float(data[0]["lon"])
    except Exception as e:
        print(f"⚠️ Geocoding failed for {city}: {e}")
    return 0.0, 0.0

def get_city_coords(city: str, cities_map: Dict[str, Dict[str, float]]) -> Tuple[float, float]:
    # Get coordinates of city from cities.json, fallback to geocoding
    for k, v in cities_map.items():
        if k.lower() == city.lower():
            return v["lat"], v["lon"]
    lat, lon = geocode_city(city)
    if lat and lon:
        return lat, lon
    raise RuntimeError(f"No coordinates for city: {city}")

def normalize_text(s: str) -> str:
    # Normalize string to lowercase
    return (s or "").lower()

def text_matches(title: str, desc: str, keywords_any: List[str], must_have: List[str], blacklist: List[str]) -> bool:
    # Check if text matches keywords/must_have and doesn't contain blacklist words
    blob = f"{normalize_text(title)} {normalize_text(desc)}"
    if keywords_any and not any(kw.lower() in blob for kw in keywords_any):
        return False
    if must_have and not all(kw.lower() in blob for kw in must_have):
        return False
    if blacklist and any(bad.lower() in blob for bad in blacklist):
        return False
    return True

def fetch_wallapop(lat: float, lon: float, radius_km: int, query: str) -> List[Dict[str, Any]]:
    # Fetch Wallapop listings using API endpoint
    params = {
        "keywords": query,
        "order_by": "newest",
        "latitude": lat,
        "longitude": lon,
        "distance": int(radius_km * 1000)
    }
    r = requests.get(WALLAPOP_SEARCH_URL, params=params, headers=HEADERS, timeout=20)
    if r.status_code != 200:
        print("⚠️ Wallapop request error:", r.status_code, r.text[:200])
        return []
    data = r.json()
    return data.get("search_objects", []) or []

def load_seen_ids() -> Set[str]:
    # Load seen IDs from file
    seen = load_json(SEEN_PATH, default=[])
    return set(str(x) for x in seen)

def save_seen_ids(seen: Set[str]) -> None:
    # Save seen IDs to file
    save_json(SEEN_PATH, sorted(list(seen)))

def format_item_link(item_id: Any) -> str:
    # Format Wallapop URL for item
    return f"https://es.wallapop.com/item/{item_id}"

def handle_search(search: Dict[str, Any], cities_map: Dict[str, Dict[str, float]], seen: Set[str]) -> None:
    # Process a single search config: fetch items, filter, send notifications
    name = search.get("name", "Search")
    keywords_any = search.get("keywords_any", [])
    must_have = search.get("must_have", [])
    blacklist = search.get("blacklist", [])
    max_price = search.get("max_price", None)
    cities = search.get("cities", [])
    radius_km = int(search.get("radius_km", 10))

    query = " ".join(list(set([*keywords_any, *must_have]))).strip()

    for city in cities:
        try:
            lat, lon = get_city_coords(city, cities_map)
        except RuntimeError as e:
            print("⚠️", e)
            continue

        items = fetch_wallapop(lat, lon, radius_km, query)
        for it in items:
            item_id = str(it.get("id", ""))
            if not item_id or item_id in seen:
                continue

            title = it.get("title", "")
            desc = it.get("description", "")
            price_obj = it.get("price") or {}
            price = None
            if isinstance(price_obj, dict):
                price = price_obj.get("amount", None)
            elif isinstance(price_obj, (int, float)):
                price = price_obj

            if max_price is not None and price is not None and price > max_price:
                continue
            if not text_matches(title, desc, keywords_any, must_have, blacklist):
                continue

            link = format_item_link(item_id)
            msg = f"🔎 [{name}] {title}\n💶 {price if price is not None else 'N/A'} €\n📍 {city} (+{radius_km}km)\n🔗 {link}"
            send_telegram(msg)

            seen.add(item_id)
            time.sleep(0.5)

def main() -> None:
    # Main execution: load config, cities, seen IDs, run all searches
    ensure_dirs()
    config = load_json(CONFIG_PATH, default={"searches": []})
    if not config.get("searches"):
        print("⚠️ config.json is empty: no 'searches' section")
        return

    cities_map = load_json(CITIES_PATH, default={})
    seen = load_seen_ids()

    for search in config["searches"]:
        handle_search(search, cities_map, seen)

    save_seen_ids(seen)

if __name__ == "__main__":
    main()
