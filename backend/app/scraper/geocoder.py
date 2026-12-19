import time
import re
import math
import httpx
from typing import Optional, Tuple, Dict, Any, List
from app.core.database import get_cached_coordinates, set_cached_coordinates
from app.core.config import settings

ARCGIS_URL = "https://geocode.arcgis.com/arcgis/rest/services/World/GeocodeServer/findAddressCandidates"
PHOTON_URL = "https://photon.komoot.io/api/"
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
LT_BBOX = "20.9,53.8,26.9,56.5"

# Accurate centroid coordinates for all 60 Lithuanian Municipalities (used for validation & last-resort fallback)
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
    "rūdos": (54.7497, 23.4939),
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
    "raseinių": (55.3814, 23.1233),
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

def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))

def get_municipality_centroid(municipality: str) -> Optional[Tuple[float, float, str]]:
    if not municipality:
        return None
    muni_clean = municipality.lower().replace("sav.", "").replace("savivaldybė", "").strip()
    for key, coords in sorted(LT_MUNICIPALITY_CENTROIDS.items(), key=lambda x: -len(x[0])):
        if key in muni_clean:
            return coords[0], coords[1], f"{municipality} (Savivaldybės centras)"
    return None

def is_within_municipality(lat: float, lon: float, municipality: str, max_km: float = 55.0) -> bool:
    if not (53.85 <= lat <= 56.50 and 20.90 <= lon <= 26.85):
        return False
    centroid = get_municipality_centroid(municipality)
    if not centroid:
        return True
    return haversine_km(lat, lon, centroid[0], centroid[1]) <= max_km

def query_arcgis(address_str: str, expected_muni: str = "", client: Optional[httpx.Client] = None) -> Optional[Tuple[float, float, str]]:
    """
    Primary geocoder: ArcGIS World Geocoding Service restricted to Lithuania (LTU).
    Natively understands Lithuanian Address Register format (genitive case, k./mstl./m., apartment numbers).
    """
    if not address_str:
        return None

    def _do_req(c: httpx.Client):
        for attempt in range(2):
            try:
                resp = c.get(
                    ARCGIS_URL,
                    params={
                        "SingleLine": address_str,
                        "sourceCountry": "LTU",
                        "f": "json",
                        "maxLocations": 3,
                        "outFields": "Match_addr,Addr_type,Postal",
                    },
                )
                if resp.status_code in (429, 503):
                    time.sleep(0.5 * (attempt + 1))
                    continue
                if resp.status_code != 200:
                    return None
                cands = resp.json().get("candidates", [])
                for cand in cands:
                    score = cand.get("score", 0)
                    if score < 70:
                        continue
                    loc = cand.get("location", {})
                    lat = float(loc.get("y", 0))
                    lon = float(loc.get("x", 0))
                    if expected_muni and not is_within_municipality(lat, lon, expected_muni, max_km=55.0):
                        continue
                    attr = cand.get("attributes", {})
                    match_addr = attr.get("Match_addr") or cand.get("address") or address_str
                    postal = attr.get("Postal") or ""
                    if postal and f"LT-{postal}" not in match_addr and postal not in match_addr:
                        match_addr = f"LT-{postal} {match_addr}"
                    return round(lat, 6), round(lon, 6), match_addr
                return None
            except Exception:
                time.sleep(0.25)
        return None

    if client is not None:
        return _do_req(client)
    with httpx.Client(timeout=8.0) as c:
        return _do_req(c)

def query_photon(query_str: str, expected_muni: str = "", client: Optional[httpx.Client] = None) -> Optional[Tuple[float, float, str]]:
    def _do_req(c: httpx.Client):
        try:
            resp = c.get(PHOTON_URL, params={"q": query_str, "limit": 3, "bbox": LT_BBOX})
            if resp.status_code != 200:
                return None
            for f in resp.json().get("features", []):
                lon, lat = f["geometry"]["coordinates"]
                if expected_muni and not is_within_municipality(lat, lon, expected_muni, max_km=55.0):
                    continue
                p = f.get("properties", {})
                parts = [p.get("street", ""), p.get("housenumber", ""), p.get("city") or p.get("name") or "", p.get("county") or ""]
                disp = ", ".join([x for x in parts if x])
                return round(float(lat), 6), round(float(lon), 6), disp or query_str
        except Exception:
            pass
        return None

    if client is not None:
        return _do_req(client)
    with httpx.Client(timeout=5.0, headers={"User-Agent": settings.NOMINATIM_USER_AGENT}) as c:
        return _do_req(c)

def geocode_address(
    raw_address: str,
    municipality: str = "",
    item_id: str = "",
    use_cache: bool = True,
    client: Optional[httpx.Client] = None,
) -> Tuple[Optional[float], Optional[float], str]:
    """
    High-accuracy Lithuanian geocoder:
    1. ArcGIS LTU (exact building/subaddress/village from Lithuanian Address Register)
    2. ArcGIS LTU without apartment number if first missed
    3. Photon OSM fallback
    4. Strict Municipality Centroid fallback
    """
    raw = (raw_address or "").strip()
    muni = (municipality or "").strip()

    if "kazlų rūdos" in raw.lower():
        muni = "Kazlų Rūdos sav."
    if not muni and raw:
        m = re.search(r'((?:Kazlų\s+)?[A-ZĄČĘĖĮŠŲŪŽ][a-ząčęėįšųūž]+(?:\s+[mkr]\.)?\s*sav\.?)', raw)
        if m:
            muni = m.group(1)

    if not raw and not muni:
        return 55.1694, 23.8813, "Lietuva"

    cache_key = f"{raw} | {muni}".strip().lower()
    if use_cache:
        cached = get_cached_coordinates(cache_key)
        if cached and cached["latitude"] is not None and cached["longitude"] is not None:
            disp = cached["display_name"] or raw
            if "Savivaldybės centras" not in disp and "(Lietuva)" not in disp:
                return cached["latitude"], cached["longitude"], disp

    # 1. ArcGIS direct full raw address (best accuracy for Lithuanian Address Register format)
    res = query_arcgis(raw or muni, expected_muni=muni, client=client)

    # 2. If apartment number or trailing notes caused miss, strip apartment "-12" and retry ArcGIS
    if not res and raw:
        cleaned = re.sub(r'(\d+[A-Za-z]?)\s*-\s*\d+', r'\1', raw)
        if cleaned != raw:
            res = query_arcgis(cleaned, expected_muni=muni, client=client)

    # 3. Photon fallback
    if not res and raw:
        res = query_photon(f"{raw}, Lietuva", expected_muni=muni, client=client)

    # 4. Strict Municipality Centroid fallback
    is_fallback = False
    if not res and muni:
        res = get_municipality_centroid(muni)
        is_fallback = True

    if not res:
        lat, lon, display_name = 55.1694, 23.8813, f"{muni or raw} (Lietuva)"
        is_fallback = True
    else:
        lat, lon, display_name = res

    if not is_fallback:
        set_cached_coordinates(cache_key, lat, lon, display_name)

    return round(lat, 6), round(lon, 6), display_name
