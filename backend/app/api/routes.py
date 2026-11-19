import json
from typing import Optional, List
from fastapi import APIRouter, Query, BackgroundTasks, HTTPException
from app.core.database import get_db_connection
from app.scraper.crawler import crawl_all

router = APIRouter(prefix="/api")

@router.get("/auctions")
def get_auctions(
    property_type: Optional[str] = None,
    hide_fractional: bool = True,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    municipality: Optional[str] = None,
    search: Optional[str] = None,
    bbox: Optional[str] = None,
    sort_by: str = "end_asc",
    limit: int = 250
):
    conn = get_db_connection()
    cursor = conn.cursor()

    conditions = []
    params = []

    if hide_fractional:
        conditions.append("is_fractional = 0")

    if property_type and property_type.lower() != "all":
        conditions.append("property_type = ?")
        params.append(property_type.lower())

    if min_price is not None:
        conditions.append("current_price >= ?")
        params.append(min_price)

    if max_price is not None:
        conditions.append("current_price <= ?")
        params.append(max_price)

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
    if sort_by == "price_asc":
        order_clause += "current_price ASC"
    elif sort_by == "price_desc":
        order_clause += "current_price DESC"
    elif sort_by == "newest":
        order_clause += "id DESC"
    else:  # end_asc (closing soonest)
        order_clause += "auction_end ASC"

    query = f"""
        SELECT 
            id, auction_id, auction_number, title, property_type, is_fractional,
            share_description, current_price, starting_price, currency,
            municipality, address_raw, address_formatted, latitude, longitude,
            auction_start, auction_end, organizer_name, organizer_type,
            status, direct_url, photos_json, updated_at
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
        results.append(d)

    conn.close()
    return {
        "count": len(results),
        "items": results
    }

@router.get("/auctions/{auction_id}")
def get_auction(auction_id: str):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM auctions WHERE auction_id = ? OR id = ?", (auction_id, auction_id))
    row = cursor.fetchone()
    conn.close()

    if not row:
        raise HTTPException(status_code=404, detail="Auction not found")

    d = dict(row)
    d["photos"] = json.loads(d.pop("photos_json") or "[]")
    return d

@router.get("/stats")
def get_stats():
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) FROM auctions")
    total = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM auctions WHERE is_fractional = 0")
    whole_properties = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM auctions WHERE is_fractional = 1")
    fractional = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM auctions WHERE latitude IS NOT NULL")
    geocoded = cursor.fetchone()[0]

    cursor.execute("""
        SELECT property_type, COUNT(*) 
        FROM auctions 
        WHERE is_fractional = 0 
        GROUP BY property_type
    """)
    by_type = dict(cursor.fetchall())

    conn.close()
    return {
        "total_auctions": total,
        "whole_properties": whole_properties,
        "fractional_shares": fractional,
        "geocoded_locations": geocoded,
        "by_property_type": by_type
    }

@router.post("/scrape")
def trigger_scrape(background_tasks: BackgroundTasks, pages: int = 60):
    background_tasks.add_task(crawl_all, max_pages=pages, geocode=True)
    return {"message": f"Crawling scheduled for {pages} pages in background."}
