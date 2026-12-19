import time
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
import httpx
from bs4 import BeautifulSoup

from app.core.database import init_db, get_db_connection, upsert_auction
from app.scraper.crawler import SEARCH_URL, HEADERS, parse_auction_card, is_participatable
from app.scraper.geocoder import geocode_address
from app.scraper.scoring import compute_all_scores


def fetch_page_cards(page: int, now_str: str):
    params = {
        "listType": "1",
        "page": str(page),
        "estateType": "1",
        "stateType": "PASKELBTA-IR-VYKSTA",
    }
    try:
        with httpx.Client(follow_redirects=True, timeout=20.0, headers=HEADERS) as client:
            r = client.get(SEARCH_URL, params=params)
            if r.status_code != 200:
                return page, 0, [], 0
            soup = BeautifulSoup(r.text, "html.parser")
            cards = soup.select("ul.bid_list > li")
            if not cards:
                return page, 0, [], 0
            kept = []
            skipped = 0
            for card in cards:
                d = parse_auction_card(card)
                if not d:
                    continue
                if not is_participatable(d, now_str):
                    skipped += 1
                    continue
                kept.append(d)
            return page, len(cards), kept, skipped
    except Exception as e:
        print(f"[Page {page}] Error: {e}", flush=True)
        return page, 0, [], 0


def geocode_pair(pair):
    raw_addr, muni = pair
    with httpx.Client(timeout=8.0) as client:
        lat, lon, fmt = geocode_address(raw_addr, muni, use_cache=True, client=client)
    return pair, (lat, lon, fmt)


def main():
    t0 = time.time()
    init_db()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    print(f"[Reindex Live] Starting at {now_str} (skipping ended/concluded/closed-registration)...", flush=True)

    # 1. Discover total pages from page 0
    with httpx.Client(follow_redirects=True, timeout=20.0, headers=HEADERS) as client:
        r0 = client.get(SEARCH_URL, params={"listType": "1", "page": "0", "estateType": "1", "stateType": "PASKELBTA-IR-VYKSTA"})
        soup0 = BeautifulSoup(r0.text, "html.parser")
        pag = soup0.find("ul", class_="pagination") or soup0.find("div", class_="pagination")
        max_page = 50
        if pag:
            nums = [int(a.get_text(strip=True)) for a in pag.find_all("a") if a.get_text(strip=True).isdigit()]
            if nums:
                max_page = max(nums)
    print(f"[Reindex Live] Detected {max_page} total pages.", flush=True)

    # 2. Fetch all pages concurrently
    all_items = {}
    total_raw = 0
    total_skipped = 0
    with ThreadPoolExecutor(max_workers=6) as ex:
        futures = [ex.submit(fetch_page_cards, p, now_str) for p in range(max_page)]
        for f in as_completed(futures):
            p, raw_c, kept, skipped = f.result()
            total_raw += raw_c
            total_skipped += skipped
            for item in kept:
                all_items[item["auction_id"]] = item

    print(
        f"[Reindex Live] Fetched {total_raw} raw cards in {time.time() - t0:.1f}s | "
        f"Participatable: {len(all_items)} | Skipped (ended/reg closed): {total_skipped}",
        flush=True,
    )

    # 3. Geocode unique addresses (uses SQLite address_cache first -> very fast!)
    unique_pairs = list({((d.get("address_raw") or "").strip(), (d.get("municipality") or "").strip()) for d in all_items.values()})
    print(f"[Reindex Live] Geocoding {len(unique_pairs)} unique addresses (cached + ArcGIS LTU)...", flush=True)
    geo_map = {}
    done = 0
    t_geo = time.time()
    with ThreadPoolExecutor(max_workers=8) as ex:
        futures = [ex.submit(geocode_pair, pair) for pair in unique_pairs]
        for f in as_completed(futures):
            pair, res = f.result()
            geo_map[pair] = res
            done += 1
            if done % 100 == 0 or done == len(unique_pairs):
                print(f"  Geocoded {done}/{len(unique_pairs)} in {time.time() - t_geo:.1f}s", flush=True)

    # 4. Save fresh participatable auctions & remove stale/ended ones
    active_ids = set(all_items.keys())
    conn = get_db_connection()
    # Preserve already-synced full photo galleries for auctions still active
    existing_synced = {
        row[0]: (row[1], row[2])
        for row in conn.execute("SELECT auction_id, photos_json, photos_synced FROM auctions WHERE photos_synced = 1").fetchall()
    }
    conn.close()

    for aid, d in all_items.items():
        key = ((d.get("address_raw") or "").strip(), (d.get("municipality") or "").strip())
        lat, lon, fmt = geo_map.get(key, (None, None, ""))
        d["latitude"] = lat
        d["longitude"] = lon
        if fmt:
            d["address_formatted"] = fmt
        upsert_auction(d)

    # Remove stale/concluded auctions not in the fresh live participatable set
    conn = get_db_connection()
    all_db_ids = [r[0] for r in conn.execute("SELECT auction_id FROM auctions").fetchall()]
    to_delete = [(aid,) for aid in all_db_ids if aid not in active_ids]
    if to_delete:
        conn.executemany("DELETE FROM auctions WHERE auction_id = ?", to_delete)
    # Restore synced photo galleries for retained auctions
    for aid, (pjson, psync) in existing_synced.items():
        if aid in active_ids:
            conn.execute("UPDATE auctions SET photos_json = ?, photos_synced = ? WHERE auction_id = ?", (pjson, psync, aid))
    conn.commit()
    conn.close()

    # 5. Recompute NT scores on the fresh live dataset
    score_res = compute_all_scores()

    conn = get_db_connection()
    total = conn.execute("SELECT COUNT(*) FROM auctions").fetchone()[0]
    sales = conn.execute("SELECT COUNT(*) FROM auctions WHERE deal_type = 'sale'").fetchone()[0]
    rents = conn.execute("SELECT COUNT(*) FROM auctions WHERE deal_type = 'rent'").fetchone()[0]
    whole = conn.execute("SELECT COUNT(*) FROM auctions WHERE is_fractional = 0").fetchone()[0]
    conn.close()

    print(
        f"\n[Reindex Live] COMPLETE in {time.time() - t0:.1f}s!\n"
        f"  Removed stale/ended: {len(to_delete)}\n"
        f"  Active participatable: {total} (Sales: {sales} | Rentals: {rents} | Whole 1/1: {whole})\n"
        f"  Scoring: {score_res}",
        flush=True,
    )


if __name__ == "__main__":
    main()
