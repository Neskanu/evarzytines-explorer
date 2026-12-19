import re
import json
import statistics
from typing import Dict, Any, List, Optional, Tuple
from app.core.database import get_db_connection

# Realistic Lithuanian regional benchmark prices:
# - apartment / house / commercial / garage: EUR per m²
# - land: EUR per aras (100 m²)
DEFAULT_BENCHMARKS: Dict[str, Dict[str, float]] = {
    "vilniaus m": {"apartment": 2400, "house": 1800, "land": 6500, "commercial": 1700, "garage": 1100},
    "palangos": {"apartment": 2800, "house": 2200, "land": 5500, "commercial": 1900, "garage": 1200},
    "neringos": {"apartment": 4500, "house": 3800, "land": 12000, "commercial": 2800, "garage": 1800},
    "druskininkų": {"apartment": 1900, "house": 1400, "land": 2800, "commercial": 1300, "garage": 800},
    "birštono": {"apartment": 2000, "house": 1500, "land": 3000, "commercial": 1300, "garage": 800},
    "kauno m": {"apartment": 1950, "house": 1450, "land": 4200, "commercial": 1350, "garage": 900},
    "klaipėdos m": {"apartment": 1750, "house": 1350, "land": 3500, "commercial": 1250, "garage": 850},
    "vilniaus r": {"apartment": 1500, "house": 1250, "land": 2200, "commercial": 950, "garage": 650},
    "kauno r": {"apartment": 1400, "house": 1200, "land": 1900, "commercial": 900, "garage": 600},
    "klaipėdos r": {"apartment": 1350, "house": 1150, "land": 1700, "commercial": 850, "garage": 600},
    "trakų": {"apartment": 1450, "house": 1150, "land": 1800, "commercial": 900, "garage": 600},
    "šiaulių m": {"apartment": 1100, "house": 850, "land": 1200, "commercial": 750, "garage": 500},
    "panevėžio m": {"apartment": 1050, "house": 800, "land": 1100, "commercial": 700, "garage": 450},
    "alytaus m": {"apartment": 980, "house": 780, "land": 950, "commercial": 650, "garage": 420},
    "marijampolės": {"apartment": 920, "house": 720, "land": 850, "commercial": 600, "garage": 400},
    "_default": {"apartment": 850, "house": 620, "land": 450, "commercial": 550, "garage": 350},
}

TIER_1_MUNIS = ("vilniaus m", "kauno m", "klaipėdos m", "palangos", "neringos", "druskininkų")
TIER_2_MUNIS = ("vilniaus r", "kauno r", "klaipėdos r", "šiaulių m", "panevėžio m", "alytaus m", "marijampolės", "birštono", "trakų")

def _normalize_muni_key(municipality: str) -> str:
    m = (municipality or "").lower().replace("sav.", "").replace("savivaldybė", "").strip()
    for key in DEFAULT_BENCHMARKS:
        if key != "_default" and key in m:
            return key
    return "_default"

def extract_area(title: str, property_type: str) -> Tuple[Optional[float], Optional[str]]:
    """
    Extracts total area from title.
    Returns (value, unit) where unit is 'kv. m' or 'a.'.
    """
    if not title:
        return None, None
    t = title.lower()

    if property_type == "land":
        # Prefer arai (e.g. "105 a." or "10,5 a")
        m_a = re.findall(r'(\d+(?:[.,]\d+)?)\s*a\.(?!\w)', t)
        if m_a:
            vals = [float(x.replace(",", ".")) for x in m_a]
            return round(sum(vals), 2), "a."
        m_ha = re.findall(r'(\d+(?:[.,]\d+)?)\s*ha\b', t)
        if m_ha:
            vals = [float(x.replace(",", ".")) * 100.0 for x in m_ha]
            return round(sum(vals), 2), "a."

    # Square meters (e.g. "77,5 kv. m", "45.2 m²", "120 m2")
    m_sqm = re.findall(r'(\d+(?:[.,]\d+)?)\s*(?:kv\.\s*m|m²|m2)\b', t)
    if m_sqm:
        vals = [float(x.replace(",", ".")) for x in m_sqm]
        return round(sum(vals), 2), "kv. m"

    return None, None

def extract_rooms(title: str) -> Optional[int]:
    if not title:
        return None
    m = re.search(r'\b(\d+)\s*kamb', title.lower())
    if m:
        try:
            return int(m.group(1))
        except ValueError:
            return None
    return None

def get_score_label(score: int) -> str:
    if score >= 80:
        return "Puikus pasiūlymas"
    if score >= 65:
        return "Labai geras"
    if score >= 50:
        return "Geras"
    if score >= 35:
        return "Vidutinis"
    return "Rizikingas"

def score_single_auction(
    row: Dict[str, Any],
    area_medians: Dict[Tuple[str, str], float],
) -> Dict[str, Any]:
    title = row.get("title") or ""
    prop_type = row.get("property_type") or "other"
    deal_type = row.get("deal_type") or ("rent" if "nuom" in (row.get("organizer_type") or "").lower() else "sale")
    muni = row.get("municipality") or ""
    muni_key = _normalize_muni_key(muni)
    current_price = row.get("current_price")
    starting_price = row.get("starting_price")
    is_fractional = bool(row.get("is_fractional"))
    address_raw = row.get("address_raw") or ""
    photos_raw = row.get("photos_json") or "[]"
    try:
        photos = json.loads(photos_raw) if isinstance(photos_raw, str) else photos_raw
    except Exception:
        photos = []

    area_val, area_unit = extract_area(title, prop_type)
    rooms = extract_rooms(title)

    price_per_unit = None
    if current_price and area_val and area_val > 0:
        price_per_unit = round(current_price / area_val, 2)

    # Determine benchmark price per unit ONLY for sale auctions (don't compare rent vs sale prices)
    benchmark = None
    benchmark_source = "vietovės vidurkis"
    if deal_type == "sale":
        benchmark = area_medians.get((muni_key, prop_type))
        if benchmark is None:
            muni_defaults = DEFAULT_BENCHMARKS.get(muni_key, DEFAULT_BENCHMARKS["_default"])
            benchmark = muni_defaults.get(prop_type)
            benchmark_source = "regiono orientyras"

    score = 50
    reasons: List[str] = []
    price_vs_area_pct: Optional[float] = None

    # 1. Price vs local area benchmark (sale only)
    if deal_type == "rent":
        reasons.append("Nuomos konkursas (kaina nelyginama su pardavimo vidurkiu)")
    elif price_per_unit is not None and benchmark and benchmark > 0:
        price_vs_area_pct = round(((price_per_unit - benchmark) / benchmark) * 100.0, 1)
        if price_vs_area_pct <= -40:
            score += 30
            reasons.append(f"Kaina {abs(price_vs_area_pct):.0f}% žemesnė nei {benchmark_source}")
        elif price_vs_area_pct <= -25:
            score += 22
            reasons.append(f"Kaina {abs(price_vs_area_pct):.0f}% žemesnė nei {benchmark_source}")
        elif price_vs_area_pct <= -10:
            score += 14
            reasons.append(f"Kaina {abs(price_vs_area_pct):.0f}% žemesnė nei {benchmark_source}")
        elif price_vs_area_pct <= 10:
            score += 4
            reasons.append(f"Kaina atitinka {benchmark_source}")
        elif price_vs_area_pct <= 25:
            score -= 8
            reasons.append(f"Kaina {price_vs_area_pct:.0f}% aukštesnė nei {benchmark_source}")
        else:
            score -= 18
            reasons.append(f"Kaina {price_vs_area_pct:.0f}% aukštesnė nei {benchmark_source}")

    # 2. Ownership completeness (crucial for Lithuanian auctions)
    if is_fractional:
        score -= 28
        reasons.append("Dalinė nuosavybė (mažesnis likvidumas)")
    else:
        score += 12
        reasons.append("100% pilna nuosavybė (1/1)")

    # 3. Location liquidity tier
    if muni_key in TIER_1_MUNIS:
        score += 8
        reasons.append("Labai likvidi vietovė (didmiestis / kurortas)")
    elif muni_key in TIER_2_MUNIS:
        score += 5
        reasons.append("Gera vietovė (priemiestis / apskrities centras)")

    # 4. Practical property size / type
    if prop_type == "apartment":
        if (rooms and rooms in (2, 3)) or (area_val and 35 <= area_val <= 85):
            score += 5
            reasons.append("Paklausus buto dydis (2–3 kamb. / 35–85 m²)")
    elif prop_type == "house" and area_val and 80 <= area_val <= 220:
        score += 5
        reasons.append("Optimalus gyvenamojo namo plotas")
    elif prop_type == "land" and area_val and 6 <= area_val <= 25:
        score += 4
        reasons.append("Patogus sklypo dydis statyboms (6–25 a.)")

    # 5. Transparency & auction dynamics
    if re.search(r'\b(?:g\.|pr\.|al\.|skg\.)\s*\d+', address_raw.lower()):
        score += 3
        reasons.append("Tikslus gatvės ir namo adresas")
    if photos and len(photos) > 0:
        score += 2
        reasons.append("Pateiktos objekto nuotraukos")

    if starting_price and current_price and starting_price > 0:
        diff_pct = ((current_price - starting_price) / starting_price) * 100.0
        if diff_pct <= -5:
            score += 6
            reasons.append(f"Kaina {abs(diff_pct):.0f}% mažesnė už pradinę")
        elif diff_pct >= 20:
            score -= 4
            reasons.append(f"Kaina pakilusi +{diff_pct:.0f}% (didelė konkurencija)")

    score = max(0, min(100, int(round(score))))
    return {
        "deal_score": score,
        "score_label": get_score_label(score),
        "score_reasons_json": json.dumps(reasons, ensure_ascii=False),
        "area_value": area_val,
        "area_unit": area_unit,
        "price_per_unit": price_per_unit,
        "area_benchmark": round(benchmark, 2) if benchmark else None,
        "price_vs_area_pct": price_vs_area_pct,
    }

def compute_all_scores() -> Dict[str, Any]:
    """Recomputes area medians and scores every auction in SQLite."""
    conn = get_db_connection()
    rows = [dict(r) for r in conn.execute("SELECT * FROM auctions").fetchall()]

    # Collect whole-property SALE price_per_unit samples per (muni_key, prop_type)
    buckets: Dict[Tuple[str, str], List[float]] = {}
    for r in rows:
        deal_type = r.get("deal_type") or ("rent" if "nuom" in (r.get("organizer_type") or "").lower() else "sale")
        if deal_type != "sale" or r.get("is_fractional"):
            continue
        price = r.get("current_price")
        if not price or price <= 0:
            continue
        area_val, _ = extract_area(r.get("title") or "", r.get("property_type") or "other")
        if area_val and area_val > 0:
            key = (_normalize_muni_key(r.get("municipality") or ""), r.get("property_type") or "other")
            buckets.setdefault(key, []).append(price / area_val)

    area_medians: Dict[Tuple[str, str], float] = {}
    for key, vals in buckets.items():
        if len(vals) >= 3:
            area_medians[key] = statistics.median(vals)

    updates = []
    for r in rows:
        s = score_single_auction(r, area_medians)
        updates.append((
            s["deal_score"],
            s["score_label"],
            s["score_reasons_json"],
            s["area_value"],
            s["area_unit"],
            s["price_per_unit"],
            s["area_benchmark"],
            s["price_vs_area_pct"],
            r["id"],
        ))

    conn.executemany(
        """
        UPDATE auctions
        SET deal_score = ?,
            score_label = ?,
            score_reasons_json = ?,
            area_value = ?,
            area_unit = ?,
            price_per_unit = ?,
            area_benchmark = ?,
            price_vs_area_pct = ?
        WHERE id = ?
        """,
        updates,
    )
    conn.commit()
    conn.close()

    return {"scored_count": len(updates), "local_benchmarks": len(area_medians)}

if __name__ == "__main__":
    print(compute_all_scores())
