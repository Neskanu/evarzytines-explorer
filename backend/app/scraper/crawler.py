import re
import urllib.parse
from datetime import datetime
from typing import List, Dict, Optional, Any
import httpx
from bs4 import BeautifulSoup

from app.core.config import settings
from app.core.database import init_db, upsert_auction
from app.scraper.filters import analyze_ownership_share, detect_property_type
from app.scraper.geocoder import geocode_address

BASE_URL = "https://www.evarzytynes.lt"
SEARCH_URL = f"{BASE_URL}/evs/pages/auctions.do"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "lt-LT,lt;q=0.9,en-US;q=0.8,en;q=0.7",
}

def parse_price(price_str: Optional[str]) -> Optional[float]:
    """Converts strings like '9 300 Eur' or '12.500,50 Eur' to float."""
    if not price_str:
        return None
    # Remove non-breaking spaces and standard whitespace
    cleaned = price_str.replace('\xa0', '').replace(' ', '').replace('Eur', '').replace('€', '').strip()
    # Handle comma as decimal separator: "12,50" -> "12.50", "1.200,50" -> "1200.50"
    if ',' in cleaned and '.' in cleaned:
        cleaned = cleaned.replace('.', '').replace(',', '.')
    elif ',' in cleaned:
        cleaned = cleaned.replace(',', '.')
    
    match = re.search(r'[\d.]+', cleaned)
    if match:
        try:
            return float(match.group(0))
        except ValueError:
            return None
    return None

def extract_municipality(address_text: str) -> str:
    """Attempts to isolate the municipality or city from Lithuanian address text."""
    if not address_text:
        return ""
    # Matches patterns like 'Vilniaus m. sav.', 'Kauno r. sav.', 'Klaipėdos m.', 'Palangos m. sav.'
    muni_match = re.search(r'([A-ZĄČĘĖĮŠŲŪŽ][a-ząčęėįšųūž]+(?:\s+[mkr]\.)?\s*sav\.?)', address_text)
    if muni_match:
        return muni_match.group(1).strip()
    
    # Check for direct major city mentions
    for city in ["Vilnius", "Kaunas", "Klaipėda", "Šiauliai", "Panevėžys", "Alytus", "Marijampolė", "Palanga", "Druskininkai", "Neringa"]:
        if city.lower() in address_text.lower():
            return f"{city} m. sav."
            
    return ""

def parse_auction_card(card_soup: BeautifulSoup) -> Optional[Dict[str, Any]]:
    """Parses a single <li> element from ul.bid_list."""
    try:
        # 1. Links & IDs
        link_elem = card_soup.find("a", href=lambda h: h and "/evs/pages/auction.do" in h)
        if not link_elem:
            return None

        href = link_elem.get("href", "")
        direct_url = urllib.parse.urljoin(BASE_URL, href)
        
        parsed_url = urllib.parse.urlparse(href)
        params = urllib.parse.parse_qs(parsed_url.query)
        auction_id = params.get("id", [None])[0]
        auction_number = params.get("number", [None])[0]

        if not auction_id:
            return None

        # 2. Photos
        photos = []
        img_elem = card_soup.find("a", class_="foto")
        if img_elem and img_elem.find("img"):
            img_src = img_elem.find("img").get("src")
            if img_src:
                full_img_url = urllib.parse.urljoin(BASE_URL, img_src)
                photos.append(full_img_url)

        # 3. Badges (Status & Organizer)
        status = "ACTIVE"
        organizer_type = "Varžytynės"
        badges = card_soup.select(".top_block .label")
        if len(badges) >= 1:
            status = badges[0].get_text(strip=True)
        if len(badges) >= 2:
            organizer_type = badges[1].get_text(strip=True)

        # 4. Dates & Prices from <ul class="desc">
        start_date = None
        end_date = None
        starting_price = None
        current_price = None

        desc_items = card_soup.select("ul.desc > li")
        for di in desc_items:
            txt_span = di.find("span", class_="txt")
            txt_label = txt_span.get_text(strip=True).lower() if txt_span else ""
            full_val = di.get_text(strip=True).replace(txt_label, "").strip()

            if "pradžia" in txt_label:
                start_date = full_val
            elif "pabaiga" in txt_label:
                end_date = full_val
            elif "pradinė" in txt_label:
                starting_price = parse_price(full_val)
            elif "paskutinė" in txt_label or "didžiausia" in txt_label:
                current_price = parse_price(full_val)

        if current_price is None and starting_price is not None:
            current_price = starting_price

        # 5. Property titles & Address from <div class="list_box">
        property_items = []
        address_raw = ""
        municipality = ""

        list_box = card_soup.find("div", class_="list_box")
        if list_box:
            prop_lis = list_box.select("ul.list > li")
            for pli in prop_lis:
                # Address is frequently inside <span class="small">
                small_span = pli.find("span", class_="small")
                if small_span:
                    addr_candidate = small_span.get_text(strip=True)
                    if not address_raw or len(addr_candidate) > len(address_raw):
                        address_raw = addr_candidate
                    small_span.decompose()
                
                item_title = pli.get_text(" ", strip=True)
                if item_title:
                    property_items.append(item_title)

        title = " | ".join(property_items) if property_items else f"Aukcionas Nr. {auction_number or auction_id}"
        municipality = extract_municipality(address_raw)

        # 6. Fractional share detection
        is_fractional, share_desc = analyze_ownership_share(title, address_raw)
        prop_type = detect_property_type(title, address_raw)

        return {
            "auction_id": str(auction_id),
            "auction_number": str(auction_number) if auction_number else "",
            "title": title,
            "property_type": prop_type,
            "is_fractional": 1 if is_fractional else 0,
            "share_description": share_desc,
            "current_price": current_price,
            "starting_price": starting_price,
            "currency": "EUR",
            "municipality": municipality,
            "address_raw": address_raw,
            "address_formatted": address_raw,
            "latitude": None,
            "longitude": None,
            "auction_start": start_date,
            "auction_end": end_date,
            "organizer_name": organizer_type,
            "organizer_type": organizer_type,
            "status": status,
            "direct_url": direct_url,
            "photos": photos,
        }
    except Exception as e:
        print(f"[Parser] Error parsing card: {e}")
        return None

def fetch_and_save_page(client: httpx.Client, page: int, geocode: bool = True) -> int:
    """Fetches a single page of real estate auctions and saves them to the DB."""
    params = {
        "listType": "1",
        "page": str(page),
        "estateType": "1",  # Real estate
        "stateType": "PASKELBTA-IR-VYKSTA",
    }
    
    resp = client.get(SEARCH_URL, params=params, headers=HEADERS, timeout=20.0)
    if resp.status_code != 200:
        print(f"[Crawler] Page {page} returned status {resp.status_code}")
        return 0

    soup = BeautifulSoup(resp.text, "html.parser")
    cards = soup.select("ul.bid_list > li")
    if not cards:
        return 0

    saved_count = 0
    for card in cards:
        data = parse_auction_card(card)
        if data:
            if geocode and (data.get("address_raw") or data.get("municipality")):
                lat, lon, fmt_addr = geocode_address(data["address_raw"], data["municipality"])
                data["latitude"] = lat
                data["longitude"] = lon
                if fmt_addr:
                    data["address_formatted"] = fmt_addr
            
            upsert_auction(data)
            saved_count += 1

    return saved_count

def crawl_all(max_pages: int = 60, geocode: bool = True) -> Dict[str, Any]:
    """
    Crawls all active real estate auctions until no more pages exist.
    """
    init_db()
    total_saved = 0
    
    with httpx.Client(follow_redirects=True) as client:
        for page in range(max_pages):
            print(f"[Crawler] Fetching page {page}...", flush=True)
            count = fetch_and_save_page(client, page, geocode=geocode)
            print(f"[Crawler] Page {page}: Saved/updated {count} auctions.", flush=True)
            total_saved += count
            if count == 0:
                print(f"[Crawler] Reached end of catalog at page {page}.", flush=True)
                break
                
    return {"status": "success", "total_auctions_processed": total_saved}

if __name__ == "__main__":
    init_db()
    res = crawl_all(max_pages=2, geocode=True)
    print("Done:", res)
