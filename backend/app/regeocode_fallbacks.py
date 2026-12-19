import time
from concurrent.futures import ThreadPoolExecutor, as_completed
import httpx
from app.core.database import get_db_connection
from app.scraper.geocoder import geocode_address

def worker(addr_pair):
    raw_addr, muni = addr_pair
    with httpx.Client(timeout=8.0) as client:
        lat, lon, fmt = geocode_address(
            raw_addr,
            muni,
            use_cache=False,
            client=client,
        )
    return (raw_addr, muni), (lat, lon, fmt)

def main():
    conn = get_db_connection()
    conn.execute("DELETE FROM address_cache")
    conn.commit()

    rows = [
        dict(r)
        for r in conn.execute("SELECT id, address_raw, municipality FROM auctions").fetchall()
    ]
    conn.close()

    # Deduplicate by (address_raw, municipality) so identical addresses are queried once!
    unique_pairs = list({((r["address_raw"] or "").strip(), (r["municipality"] or "").strip()) for r in rows})
    print(f"[ArcGIS Re-geocode] Total auctions: {len(rows)} | Unique addresses: {len(unique_pairs)}", flush=True)

    results = {}
    t0 = time.time()
    done = 0
    exact_hits = 0

    with ThreadPoolExecutor(max_workers=8) as ex:
        futures = [ex.submit(worker, pair) for pair in unique_pairs]
        for f in as_completed(futures):
            pair, res = f.result()
            results[pair] = res
            done += 1
            if "Savivaldybės centras" not in res[2] and "(Lietuva)" not in res[2]:
                exact_hits += 1
            if done % 100 == 0 or done == len(unique_pairs):
                elapsed = time.time() - t0
                print(f"  Progress: {done}/{len(unique_pairs)} (exact: {exact_hits}) in {elapsed:.1f}s", flush=True)

    # Batch update all auctions in SQLite
    updates = []
    for r in rows:
        key = ((r["address_raw"] or "").strip(), (r["municipality"] or "").strip())
        lat, lon, fmt = results[key]
        updates.append((lat, lon, fmt, r["id"]))

    conn = get_db_connection()
    conn.executemany(
        "UPDATE auctions SET latitude = ?, longitude = ?, address_formatted = ? WHERE id = ?",
        updates,
    )
    conn.commit()

    # Final stats
    total = conn.execute("SELECT COUNT(*) FROM auctions").fetchone()[0]
    centroid = conn.execute("SELECT COUNT(*) FROM auctions WHERE address_formatted LIKE '%Savivaldybės centras%'").fetchone()[0]
    lt_only = conn.execute("SELECT COUNT(*) FROM auctions WHERE address_formatted LIKE '%(Lietuva)%'").fetchone()[0]
    conn.close()

    elapsed = time.time() - t0
    print(f"\n[ArcGIS Re-geocode] DONE in {elapsed:.1f}s!", flush=True)
    print(f"  Total auctions: {total}", flush=True)
    print(f"  Exact address/village coordinates: {total - centroid - lt_only} ({((total - centroid - lt_only) / total * 100):.1f}%)", flush=True)
    print(f"  Municipality centroid fallbacks: {centroid}", flush=True)
    print(f"  Country fallbacks: {lt_only}", flush=True)

if __name__ == "__main__":
    main()
