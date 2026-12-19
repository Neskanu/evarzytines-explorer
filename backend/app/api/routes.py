import json
from datetime import datetime
from typing import Optional, List
from fastapi import APIRouter, Query, BackgroundTasks, HTTPException
from app.core.database import get_db_connection
from app.scraper.crawler import crawl_all, fetch_auction_photos
from app.scraper.scoring import compute_all_scores

router = APIRouter(prefix="/api")

def _active_clause() -> str:
    return (
        "(auction_end IS NULL OR auction_end = '' OR auction_end >= ?) "
        "AND (registration_end IS NULL OR registration_end = '' OR registration_end >= ?) "
        "AND lower(COALESCE(status, '')) NOT LIKE '%įvyk%' "
        "AND lower(COALESCE(status, '')) NOT LIKE '%atšauk%' "
        "AND lower(COALESCE(status, '')) NOT LIKE '%baigt%' "
        "AND lower(COALESCE(status, '')) NOT LIKE '%nutrauk%' "
        "AND lower(COALESCE(status, '')) NOT LIKE '%sustabd%'"
    )

@router.get("/auctions")
def get_auctions(
    property_type: Optional[str] = None,
    deal_type: Optional[str] = "all",
    hide_fractional: bool = True,
    active_only: bool = True,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    min_score: Optional[int] = None,
    municipality: Optional[str] = None,
    search: Optional[str] = None,
    bbox: Optional[str] = None,
    sort_by: str = "score_desc",
    limit: int = 250
):
    conn = get_db_connection()
    cursor = conn.cursor()

    conditions = []
    params = []

    if active_only:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        conditions.append(_active_clause())
        params.extend([now_str, now_str])

    if hide_fractional:
        conditions.append("is_fractional = 0")

    if property_type and property_type.lower() != "all":
        conditions.append("property_type = ?")
        params.append(property_type.lower())

    if deal_type and deal_type.lower() in ("sale", "rent"):
        conditions.append("deal_type = ?")
        params.append(deal_type.lower())

    if min_price is not None:
        conditions.append("current_price >= ?")
        params.append(min_price)

    if max_price is not None:
        conditions.append("current_price <= ?")
        params.append(max_price)

    if min_score is not None:
        conditions.append("deal_score >= ?")
        params.append(min_score)

    if municipality:
        conditions.append("municipality LIKE ?")
        params.append(f"%{municipality}%")

    if search:
        conditions.append("(title LIKE ? OR address_raw LIKE ? OR auction_number LIKE ?)")
        search_pattern = f"%{search}%"
        params.extend([search_pattern, search_pattern, search_pattern])

    if bbox:
        try:
            min_lon, min_lat, max_lon, max_lat = map(float, bbox.split(","))
            conditions.append("latitude BETWEEN ? AND ? AND longitude BETWEEN ? AND ?")
            params.extend([min_lat, max_lat, min_lon, max_lon])
        except Exception:
            pass

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    # Sort order
    order_clause = "ORDER BY "
    if sort_by == "score_desc":
        order_clause += "COALESCE(deal_score, 0) DESC, current_price ASC"
    elif sort_by == "price_asc":
        order_clause += "current_price ASC"
    elif sort_by == "price_desc":
        order_clause += "current_price DESC"
    elif sort_by == "newest":
        order_clause += "id DESC"
    else:  # end_asc (closing soonest)
        order_clause += "auction_end ASC"

    query = f"""
        SELECT 
            id, auction_id, auction_number, title, property_type, deal_type, is_fractional,
            share_description, current_price, starting_price, currency,
            municipality, address_raw, address_formatted, latitude, longitude,
            auction_start, auction_end, organizer_name, organizer_type,
            status, direct_url, photos_json, updated_at,
            deal_score, score_label, score_reasons_json,
            area_value, area_unit, price_per_unit, area_benchmark, price_vs_area_pct,
            photos_synced
        FROM auctions
        {where_clause}
        {order_clause}
        LIMIT ?
    """
    params.append(limit)

    cursor.execute(query, params)
    rows = cursor.fetchall()

    results = []
    for r in rows:
        d = dict(r)
        d["photos"] = json.loads(d.pop("photos_json") or "[]")
        d["score_reasons"] = json.loads(d.pop("score_reasons_json") or "[]")
        results.append(d)

    conn.close()
    return {
        "count": len(results),
        "items": results
    }

@router.get("/auctions/{auction_id}")
def get_auction(auction_id: str, enrich_photos: bool = True):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM auctions WHERE auction_id = ? OR id = ?", (auction_id, auction_id))
    row = cursor.fetchone()

    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Auction not found")

    d = dict(row)
    photos = json.loads(d.pop("photos_json") or "[]")
    d["score_reasons"] = json.loads(d.pop("score_reasons_json") or "[]")

    # Lazily fetch ALL photos from evarzytynes.lt detail page and cache them in SQLite
    if enrich_photos and not d.get("photos_synced") and d.get("direct_url"):
        fetched = fetch_auction_photos(d["direct_url"])
        if fetched:
            photos = fetched
        cursor.execute(
            "UPDATE auctions SET photos_json = ?, photos_synced = 1 WHERE auction_id = ?",
            (json.dumps(photos), d["auction_id"]),
        )
        conn.commit()
        d["photos_synced"] = 1

    conn.close()
    d["photos"] = photos
    return d

@router.get("/stats")
def get_stats(active_only: bool = True):
    conn = get_db_connection()
    cursor = conn.cursor()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    active_sql = f"WHERE {_active_clause()}" if active_only else ""
    active_and = f"AND {_active_clause()}" if active_only else ""
    p = (now_str, now_str) if active_only else ()

    cursor.execute(f"SELECT COUNT(*) FROM auctions {active_sql}", p)
    total = cursor.fetchone()[0]

    cursor.execute(f"SELECT COUNT(*) FROM auctions WHERE is_fractional = 0 {active_and}", p)
    whole_properties = cursor.fetchone()[0]

    cursor.execute(f"SELECT COUNT(*) FROM auctions WHERE is_fractional = 1 {active_and}", p)
    fractional = cursor.fetchone()[0]

    cursor.execute(f"SELECT COUNT(*) FROM auctions WHERE latitude IS NOT NULL {active_and}", p)
    geocoded = cursor.fetchone()[0]

    cursor.execute(f"""
        SELECT property_type, COUNT(*) 
        FROM auctions 
        WHERE is_fractional = 0 {active_and}
        GROUP BY property_type
    """, p)
    by_type = dict(cursor.fetchall())

    cursor.execute(f"SELECT COUNT(*) FROM auctions WHERE deal_type = 'sale' {active_and}", p)
    sale_count = cursor.fetchone()[0]

    cursor.execute(f"SELECT COUNT(*) FROM auctions WHERE deal_type = 'rent' {active_and}", p)
    rent_count = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM auctions WHERE auction_end IS NOT NULL AND auction_end != '' AND auction_end < ?", (now_str,))
    ended_count = cursor.fetchone()[0]

    conn.close()
    return {
        "total_auctions": total,
        "whole_properties": whole_properties,
        "fractional_shares": fractional,
        "geocoded_locations": geocoded,
        "sale_count": sale_count,
        "rent_count": rent_count,
        "ended_hidden": ended_count,
        "by_property_type": by_type
    }

@router.post("/scrape")
def trigger_scrape(background_tasks: BackgroundTasks, pages: int = 60):
    background_tasks.add_task(crawl_all, max_pages=pages, geocode=True)
    return {"message": f"Crawling scheduled for {pages} pages in background."}

@router.post("/rescore")
def trigger_rescore():
    return compute_all_scores()
