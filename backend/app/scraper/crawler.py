import re
import urllib.parse
from datetime import datetime
from typing import List, Dict, Optional, Any, Tuple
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

def extract_iso_datetime(text: str) -> Optional[str]:
    """Extracts clean 'YYYY-MM-DD HH:MM' (or with seconds) from label strings."""
    if not text:
        return None
    m = re.search(r'(\d{4}-\d{2}-\d{2}(?:\s+\d{2}:\d{2}(?::\d{2})?)?)', text)
    return m.group(1).strip() if m else None


def to_full_res_photo(url: str) -> str:
    """Strips /small, /medium, or /big from evarzytynes image URLs to serve full original resolution."""
    if not url:
        return url
    return re.sub(r'(/evap-image/image/\d+/\d+)/(?:small|medium|big)$', r'\1', url.strip())


def fetch_auction_photos(direct_url: str, timeout: float = 12.0) -> List[str]:
    """
    Fetches ALL unique full-resolution (original) photo URLs from an evarzytynes.lt
    auction detail page.
    """
    if not direct_url:
        return []
    try:
        with httpx.Client(follow_redirects=True, timeout=timeout, headers=HEADERS) as client:
            resp = client.get(direct_url)
            if resp.status_code != 200:
                return []
            matches = re.findall(r'/evap-image/image/\d+/\d+(?:/(?:big|medium|small))?', resp.text)
            seen = set()
            photos: List[str] = []
            for m in matches:
                base = re.sub(r'/(?:big|medium|small)$', '', m)
                if base not in seen:
                    seen.add(base)
                    photos.append(f"{BASE_URL}{base}")
            return photos
    except Exception as e:
        print(f"[Photos] Failed to fetch photos from {direct_url}: {e}")
        return []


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

        # 2. Photos (upgrade thumbnails to full original resolution)
        photos = []
        img_elem = card_soup.find("a", class_="foto")
        if img_elem and img_elem.find("img"):
            img_src = img_elem.find("img").get("src")
            if img_src:
                full_img_url = to_full_res_photo(urllib.parse.urljoin(BASE_URL, img_src))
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
        reg_end_date = None
        starting_price = None
        current_price = None

        desc_items = card_soup.select("ul.desc > li")
        for di in desc_items:
            txt_span = di.find("span", class_="txt")
            txt_label = txt_span.get_text(strip=True).lower() if txt_span else ""
            raw_val = di.get_text(" ", strip=True)

            if "registracijos" in txt_label and "pabaiga" in txt_label:
                reg_end_date = extract_iso_datetime(raw_val)
            elif "pradžia" in txt_label and "registracijos" not in txt_label:
                start_date = extract_iso_datetime(raw_val)
            elif "pabaiga" in txt_label and "registracijos" not in txt_label:
                end_date = extract_iso_datetime(raw_val)
            elif "pradinė" in txt_label:
                starting_price = parse_price(raw_val)
            elif "paskutinė" in txt_label or "didžiausia" in txt_label:
                current_price = parse_price(raw_val)

        if not end_date and reg_end_date:
            end_date = reg_end_date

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

        # 6. Fractional share & deal type detection
        is_fractional, share_desc = analyze_ownership_share(title, address_raw)
        prop_type = detect_property_type(title, address_raw)
        deal_type = "rent" if "nuom" in (organizer_type or "").lower() else "sale"

        return {
            "auction_id": str(auction_id),
            "auction_number": str(auction_number) if auction_number else "",
            "title": title,
            "property_type": prop_type,
            "deal_type": deal_type,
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
            "registration_end": reg_end_date,
            "organizer_name": organizer_type,
            "organizer_type": organizer_type,
            "status": status,
            "direct_url": direct_url,
            "photos": photos,
        }
    except Exception as e:
        print(f"[Parser] Error parsing card: {e}")
        return None

INACTIVE_STATUS_KEYWORDS = ("įvyk", "neįvyk", "atšauk", "baigt", "baigė", "nutrauk", "sustabd")

def is_participatable(data: Dict[str, Any], now_str: Optional[str] = None) -> bool:
    """Returns True only if the auction is still open to participate in."""
    if not now_str:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    status_low = (data.get("status") or "").lower()
    if any(kw in status_low for kw in INACTIVE_STATUS_KEYWORDS):
        return False
    end_date = data.get("auction_end") or ""
    if end_date and end_date < now_str:
        return False
    reg_end = data.get("registration_end") or ""
    if reg_end and reg_end < now_str:
        return False
    return True

def fetch_and_save_page(client: httpx.Client, page: int, geocode: bool = True) -> Tuple[int, int]:
    """
    Fetches a single page of real estate auctions and saves ONLY participatable ones.
    Returns (raw_cards_count, saved_active_count).
    """
    params = {
        "listType": "1",
        "page": str(page),
        "estateType": "1",  # Real estate
        "stateType": "PASKELBTA-IR-VYKSTA",
    }
    
    resp = client.get(SEARCH_URL, params=params, headers=HEADERS, timeout=20.0)
    if resp.status_code != 200:
        print(f"[Crawler] Page {page} returned status {resp.status_code}")
        return 0, 0

    soup = BeautifulSoup(resp.text, "html.parser")
    cards = soup.select("ul.bid_list > li")
    if not cards:
        return 0, 0

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    saved_count = 0
    for card in cards:
        data = parse_auction_card(card)
        if not data:
            continue
        if not is_participatable(data, now_str):
            continue
        if geocode and (data.get("address_raw") or data.get("municipality")):
            lat, lon, fmt_addr = geocode_address(data["address_raw"], data["municipality"], client=client)
            data["latitude"] = lat
            data["longitude"] = lon
            if fmt_addr:
                data["address_formatted"] = fmt_addr
        
        upsert_auction(data)
        saved_count += 1

    return len(cards), saved_count

def crawl_all(max_pages: int = 60, geocode: bool = True) -> Dict[str, Any]:
    """
    Crawls all active real estate auctions until no more pages exist,
    skipping ended/concluded ones and keeping only participatable auctions.
    """
    init_db()
    total_saved = 0
    
    with httpx.Client(follow_redirects=True, timeout=15.0) as client:
        for page in range(max_pages):
            print(f"[Crawler] Fetching page {page}...", flush=True)
            raw_count, saved = fetch_and_save_page(client, page, geocode=geocode)
            print(f"[Crawler] Page {page}: {saved}/{raw_count} participatable auctions saved.", flush=True)
            total_saved += saved
            if raw_count == 0:
                print(f"[Crawler] Reached end of catalog at page {page}.", flush=True)
                break

    try:
        from app.scraper.scoring import compute_all_scores
        compute_all_scores()
    except Exception as e:
        print(f"[Crawler] Scoring update failed: {e}", flush=True)

    return {"status": "success", "total_auctions_processed": total_saved}

if __name__ == "__main__":
    init_db()
    res = crawl_all(max_pages=2, geocode=True)
    print("Done:", res)
