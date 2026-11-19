import time
import re
import math
import hashlib
import httpx
from typing import Optional, Tuple, Dict, Any, List
from app.core.database import get_cached_coordinates, set_cached_coordinates
from app.core.config import settings

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"

# Accurate centroid coordinates for all 60 Lithuanian Municipalities
LT_MUNICIPALITY_CENTROIDS = {
    "akmenės": (56.2464, 22.7533),
    "alytaus m": (54.3963, 24.0414),
    "alytaus r": (54.3963, 24.0414),
    "alytaus": (54.3963, 24.0414),
    "anykščių": (55.5256, 25.1056),
    "birštono": (54.6069, 24.0322),
    "biržų": (56.2000, 24.7578),
    "druskininkų": (54.0167, 23.9667),
    "elektrėnų": (54.7861, 24.6625),
    "ignalinos": (55.3422, 26.1611),
    "jonavos": (55.0747, 24.2758),
    "joniškio": (56.2408, 23.6167),
    "jurbarko": (55.0789, 22.7667),
    "kaišiadorių": (54.8608, 24.4564),
    "kalvarijos": (54.4167, 23.2267),
    "kauno m": (54.8985, 23.9036),
    "kauno r": (54.8985, 23.9036),
    "kauno": (54.8985, 23.9036),
    "kazlų rūdos": (54.7497, 23.4939),
    "kėdainių": (55.2889, 23.9786),
    "kelmės": (55.6322, 22.9344),
    "klaipėdos m": (55.7033, 21.1443),
    "klaipėdos r": (55.7126, 21.4036),
    "klaipėdos": (55.7033, 21.1443),
    "kretingos": (55.8897, 21.2464),
    "kupiškio": (55.8397, 24.9781),
    "lazdijų": (54.2333, 23.5167),
    "marijampolės": (54.5599, 23.3543),
    "mažeikių": (56.3117, 22.3414),
    "molėtų": (55.2306, 25.4217),
    "neringos": (55.3086, 21.0047),
    "pagėgių": (55.1350, 21.9083),
    "pakruojo": (55.9817, 23.8569),
    "palangos": (55.9175, 21.0686),
    "panevėžio m": (55.7348, 24.3575),
    "panevėžio r": (55.7348, 24.3575),
    "panevėžio": (55.7348, 24.3575),
    "pasvalio": (56.0617, 24.4036),
    "plungės": (55.9122, 21.8447),
    "prienų": (54.6333, 23.9483),
    "radviliškio": (55.8089, 23.5456),
    "rietavo": (55.7236, 21.9317),
    "rokiškio": (55.9556, 25.5861),
    "skuodo": (56.2694, 21.5283),
    "šakių": (54.9547, 23.0478),
    "šalčininkų": (54.3056, 25.3853),
    "šiaulių m": (55.9349, 23.3137),
    "šiaulių r": (55.9349, 23.3137),
    "šiaulių": (55.9349, 23.3137),
    "šilalės": (55.4917, 22.1817),
    "šilutės": (55.3489, 21.4839),
    "širvintų": (55.0450, 24.9600),
    "švenčionių": (55.1328, 26.1583),
    "tauragės": (55.2522, 22.2897),
    "telšių": (55.9814, 22.2472),
    "trakų": (54.6381, 24.9344),
    "ukmergės": (55.2453, 24.7758),
    "utenos": (55.4984, 25.6022),
    "varėnos": (54.2125, 24.5714),
    "vilkaviškio": (54.6517, 23.0333),
    "vilniaus m": (54.6872, 25.2797),
    "vilniaus r": (54.6872, 25.2797),
    "vilniaus": (54.6872, 25.2797),
    "visagino": (55.5986, 26.4358),
    "zarasų": (55.7333, 26.2483),
}

def normalize_lithuanian_settlement(raw_name: str) -> List[str]:
    """
    Generates nominative variants for Lithuanian settlement names in genitive.
    e.g. 'Liepynų' -> ['Liepynai', 'Liepynys', 'Liepynų']
         'Alsėdžių' -> ['Alsėdžiai', 'Alsėdžių']
         'Virbalio' -> ['Virbalis', 'Virbalas', 'Virbalio']
    """
    if not raw_name:
        return []
    variants = [raw_name]
    
    # Specific known irregulars
    irregulars = {
        "linkmenų": "Linkmenys",
        "alsėdžių": "Alsėdžiai",
        "kaišiadorių": "Kaišiadorys",
        "širvintų": "Širvintos",
        "švenčionių": "Švenčionys",
        "panevėžio": "Panevėžys",
        "vilniaus": "Vilnius",
        "kauno": "Kaunas",
        "klaipėdos": "Klaipėda",
        "šiaulių": "Šiauliai",
        "alytaus": "Alytus",
        "marijampolės": "Marijampolė",
        "jurbarko": "Jurbarkas",
        "biržų": "Biržai",
        "trakų": "Trakai",
        "telšių": "Telšiai",
        "virbalio": "Virbalis",
        "ventos": "Venta",
        "pajevonio": "Pajevonys",
        "keleriškių": "Keleriškiai",
        "valčiūnų": "Valčiūnai",
        "grabupių": "Grabupiai",
        "skapiškio": "Skapiškis",
        "kolainių": "Kolainiai",
    }
    low = raw_name.lower()
    if low in irregulars:
        variants.insert(0, irregulars[low])
        return variants

    # Rules for standard Lithuanian genitive suffixes:
    if low.endswith("ių"):
        base = raw_name[:-2]
        variants.insert(0, base + "iai")
    elif low.endswith("ų"):
        base = raw_name[:-1]
        variants.insert(0, base + "ai")
        variants.insert(1, base + "ys")
    elif low.endswith("io"):
        base = raw_name[:-2]
        variants.insert(0, base + "is")
        variants.insert(1, base + "as")
    elif low.endswith("ės"):
        base = raw_name[:-2]
        variants.insert(0, base + "ė")
    elif low.endswith("os"):
        base = raw_name[:-2]
        variants.insert(0, base + "a")

    return list(dict.fromkeys(variants))

def extract_address_components(raw_address: str, municipality: str = "") -> Dict[str, Any]:
    raw = raw_address.strip() if raw_address else ""
    muni = municipality.strip() if municipality else ""

    # Clean apartment numbers: "8-3" -> "8"
    cleaned = re.sub(r'(\d+)\s*-\s*\d+', r'\1', raw)

    # Street & House (e.g. 'Skardžio g. 44A', 'Vyšnių g. 16')
    street_and_house = ""
    street_clean_no_letter = ""
    street_match = re.search(r'([A-ZĄČĘĖĮŠŲŪŽ][a-ząčęėįšųūž\.\s\-]+(?:g\.|pr\.|al\.|kelias|plentas)\s*\d+[A-Za-z]?)', cleaned)
    if street_match:
        street_and_house = street_match.group(1).strip()
        # Also version without sub-letter: '44A' -> '44'
        street_clean_no_letter = re.sub(r'(\d+)[A-Za-z]', r'\1', street_and_house)

    # Settlement
    settlement_raw = ""
    settlement_match = re.search(r'([A-ZĄČĘĖĮŠŲŪŽ][a-ząčęėįšųūž]+)\s+(?:m\.|k\.|mstl\.)', cleaned)
    if settlement_match:
        cand = settlement_match.group(1)
        # Avoid matching municipality descriptor like 'Vilniaus r.'
        if "sav" not in cleaned[settlement_match.end():settlement_match.end()+10].lower():
            settlement_raw = cand

    # Municipality
    if not muni:
        muni_match = re.search(r'([A-ZĄČĘĖĮŠŲŪŽ][a-ząčęėįšųūž]+(?:\s+[mkr]\.)?\s*sav\.?)', cleaned)
        if muni_match:
            muni = muni_match.group(1)

    return {
        "raw": raw,
        "municipality": muni,
        "settlement_raw": settlement_raw,
        "settlement_variants": normalize_lithuanian_settlement(settlement_raw),
        "street_and_house": street_and_house,
        "street_clean_no_letter": street_clean_no_letter,
    }

def get_municipality_centroid(municipality: str) -> Optional[Tuple[float, float, str]]:
    if not municipality:
        return None
    muni_clean = municipality.lower().replace("sav.", "").replace("savivaldybė", "").strip()
    for key, coords in sorted(LT_MUNICIPALITY_CENTROIDS.items(), key=lambda x: -len(x[0])):
        if key in muni_clean:
            return coords[0], coords[1], f"{municipality} (Savivaldybės centras)"
    return None

def query_nominatim(query_str: str) -> Optional[Tuple[float, float, str, str]]:
    """
    Executes Nominatim lookup and extracts:
    (lat, lon, formatted_display_name, postcode)
    """
    try:
        headers = {"User-Agent": settings.NOMINATIM_USER_AGENT}
        params = {
            "q": query_str,
            "format": "json",
            "countrycodes": "lt",
            "limit": 1,
            "addressdetails": 1
        }
        with httpx.Client(timeout=4.0) as client:
            resp = client.get(NOMINATIM_URL, params=params, headers=headers)
            if resp.status_code == 200:
                data = resp.json()
                if data:
                    lat = float(data[0]["lat"])
                    lon = float(data[0]["lon"])
                    display_name = data[0].get("display_name", query_str)
                    postcode = data[0].get("address", {}).get("postcode", "")
                    return lat, lon, display_name, postcode
            time.sleep(0.3)
    except Exception as e:
        safe_msg = f"[Geocoder] Nominatim error for '{query_str}': {e}".encode('ascii', 'replace').decode('ascii')
        print(safe_msg)
    return None

def apply_deterministic_jitter(lat: float, lon: float, seed_str: str, radius_meters: float = 40.0) -> Tuple[float, float]:
    """
    Applies a small deterministic offset (~20-50m) so multiple co-located listings
    don't occlude each other on the map.
    """
    h = int(hashlib.md5(seed_str.encode()).hexdigest(), 16)
    angle = (h % 360) * (math.pi / 180.0)
    dist = 10.0 + ((h >> 8) % int(radius_meters))
    
    # 1 degree latitude ~ 111,111 meters
    delta_lat = (dist * math.cos(angle)) / 111111.0
    delta_lon = (dist * math.sin(angle)) / (111111.0 * math.cos(math.radians(lat)))
    
    return round(lat + delta_lat, 6), round(lon + delta_lon, 6)

def geocode_address(raw_address: str, municipality: str = "", item_id: str = "") -> Tuple[Optional[float], Optional[float], str]:
    """
    Multi-tier intelligent Lithuanian geocoder with declension normalization,
    postal code extraction, and co-location anti-stacking jitter.
    """
    if not raw_address and not municipality:
        return 54.6872, 25.2797, "Lietuva"

    cache_key = f"{raw_address} | {municipality}".strip().lower()
    cached = get_cached_coordinates(cache_key)
    if cached and cached["latitude"] is not None and cached["longitude"] is not None:
        lat, lon = cached["latitude"], cached["longitude"]
        if item_id:
            lat, lon = apply_deterministic_jitter(lat, lon, item_id, radius_meters=35.0)
        return lat, lon, cached["display_name"] or raw_address

    comp = extract_address_components(raw_address, municipality)
    muni = comp["municipality"] or municipality
    clean_muni = muni.replace("sav.", "").replace("savivaldybė", "").strip()
    streets = [comp["street_and_house"], comp["street_clean_no_letter"]] if comp["street_clean_no_letter"] else [comp["street_and_house"]]
    streets = [s for s in streets if s]
    settlements = comp["settlement_variants"]

    result = None
    postcode = ""

    # Tier 1: Street + Normalized Settlement + Municipality
    for st in streets:
        for stl in settlements:
            q = f"{st}, {stl}, {clean_muni}, Lietuva"
            res = query_nominatim(q)
            if res:
                result = (res[0], res[1], res[2])
                postcode = res[3]
                break
        if result:
            break

    # Tier 2: Street + Normalized Settlement
    if not result:
        for st in streets:
            for stl in settlements:
                q = f"{st}, {stl}, Lietuva"
                res = query_nominatim(q)
                if res:
                    result = (res[0], res[1], res[2])
                    postcode = res[3]
                    break
            if result:
                break

    # Tier 3: Normalized Settlement + Municipality (Village/Town centroid!)
    if not result:
        for stl in settlements:
            q = f"{stl}, {clean_muni}, Lietuva" if clean_muni else f"{stl}, Lietuva"
            res = query_nominatim(q)
            if res:
                result = (res[0], res[1], res[2])
                postcode = res[3]
                break

    # Tier 4: Municipality Centroid fallback (STRICT)
    if not result and muni:
        m_res = get_municipality_centroid(muni)
        if m_res:
            result = m_res

    # Tier 5: Clean raw address fallback
    if not result and raw_address:
        clean_raw = re.sub(r'(\d+)\s*-\s*\d+', r'\1', raw_address)
        res = query_nominatim(f"{clean_raw}, Lietuva")
        if res:
            result = (res[0], res[1], res[2])
            postcode = res[3]

    if not result:
        lat, lon, display_name = 55.1694, 23.8813, f"{muni or raw_address} (Lietuva)"
    else:
        lat, lon, display_name = result
        if postcode and f"LT-{postcode}" not in display_name:
            display_name = f"LT-{postcode} {display_name}"

    # Cache original base coords
    set_cached_coordinates(cache_key, lat, lon, display_name)

    # Apply gentle anti-stacking jitter if item_id provided
    if item_id:
        lat, lon = apply_deterministic_jitter(lat, lon, item_id, radius_meters=35.0)

    return lat, lon, display_name
