import sys
from app.core.database import get_db_connection
from app.scraper.geocoder import geocode_address
from app.scraper.crawler import crawl_all

def regeocode_all():
    print("[Re-index] Clearing old geocoding cache...")
    conn = get_db_connection()
    conn.execute("DELETE FROM address_cache")
    conn.commit()

    rows = [dict(r) for r in conn.execute("SELECT id, address_raw, municipality FROM auctions").fetchall()]
    conn.close()

    print(f"[Re-index] Re-geocoding {len(rows)} auctions with multi-tier parser...")
    for r in rows:
        lat, lon, fmt = geocode_address(r["address_raw"], r["municipality"])
        c = get_db_connection()
        c.execute("UPDATE auctions SET latitude = ?, longitude = ?, address_formatted = ? WHERE id = ?", (lat, lon, fmt, r["id"]))
        c.commit()
        c.close()
    print("[Re-index] All existing auctions re-geocoded successfully.")

if __name__ == "__main__":
    regeocode_all()
    print("\n[Crawler] Crawling 10 pages (~200 auctions)...")
    res = crawl_all(max_pages=10, geocode=True)
    print("Done crawl:", res)
