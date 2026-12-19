import sqlite3
import json
from datetime import datetime
from typing import List, Dict, Optional, Any
from app.core.config import settings

def get_db_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(str(settings.DATABASE_PATH), timeout=10.0)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA busy_timeout=5000;")
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Auctions table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS auctions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        auction_id TEXT UNIQUE NOT NULL,
        auction_number TEXT,
        title TEXT NOT NULL,
        property_type TEXT DEFAULT 'other',
        is_fractional INTEGER DEFAULT 0,
        share_description TEXT,
        current_price REAL,
        starting_price REAL,
        currency TEXT DEFAULT 'EUR',
        municipality TEXT,
        address_raw TEXT,
        address_formatted TEXT,
        latitude REAL,
        longitude REAL,
        auction_start TEXT,
        auction_end TEXT,
        organizer_name TEXT,
        organizer_type TEXT,
        status TEXT DEFAULT 'ACTIVE',
        direct_url TEXT,
        photos_json TEXT DEFAULT '[]',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # Index for fast geographic and filter queries
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_auctions_fractional ON auctions(is_fractional);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_auctions_prop_type ON auctions(property_type);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_auctions_coords ON auctions(latitude, longitude);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_auctions_end ON auctions(auction_end);")

    # Migration-safe scoring columns
    existing_cols = {row[1] for row in cursor.execute("PRAGMA table_info(auctions)").fetchall()}
    scoring_cols = [
        ("deal_type", "TEXT DEFAULT 'sale'"),
        ("registration_end", "TEXT"),
        ("deal_score", "INTEGER DEFAULT 50"),
        ("score_label", "TEXT DEFAULT ''"),
        ("score_reasons_json", "TEXT DEFAULT '[]'"),
        ("area_value", "REAL"),
        ("area_unit", "TEXT"),
        ("price_per_unit", "REAL"),
        ("area_benchmark", "REAL"),
        ("price_vs_area_pct", "REAL"),
        ("photos_synced", "INTEGER DEFAULT 0"),
    ]
    for col_name, col_def in scoring_cols:
        if col_name not in existing_cols:
            cursor.execute(f"ALTER TABLE auctions ADD COLUMN {col_name} {col_def};")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_auctions_score ON auctions(deal_score);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_auctions_deal_type ON auctions(deal_type);")
    # Backfill deal_type from organizer_type for existing records
    cursor.execute("""
        UPDATE auctions
        SET deal_type = CASE
            WHEN lower(COALESCE(organizer_type, '')) LIKE '%nuom%' THEN 'rent'
            ELSE 'sale'
        END
    """)

    # Geocoding cache table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS address_cache (
        query TEXT PRIMARY KEY,
        latitude REAL,
        longitude REAL,
        display_name TEXT,
        cached_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    """)

    conn.commit()
    conn.close()

def upsert_auction(auction_data: Dict[str, Any]) -> None:
    conn = get_db_connection()
    cursor = conn.cursor()

    photos_json = json.dumps(auction_data.get("photos", []))
    now = datetime.utcnow().isoformat()

    cursor.execute("""
    INSERT INTO auctions (
        auction_id, auction_number, title, property_type, deal_type, is_fractional,
        share_description, current_price, starting_price, currency,
        municipality, address_raw, address_formatted, latitude, longitude,
        auction_start, auction_end, registration_end, organizer_name, organizer_type,
        status, direct_url, photos_json, updated_at
    ) VALUES (
        :auction_id, :auction_number, :title, :property_type, :deal_type, :is_fractional,
        :share_description, :current_price, :starting_price, :currency,
        :municipality, :address_raw, :address_formatted, :latitude, :longitude,
        :auction_start, :auction_end, :registration_end, :organizer_name, :organizer_type,
        :status, :direct_url, :photos_json, :updated_at
    )
    ON CONFLICT(auction_id) DO UPDATE SET
        deal_type = excluded.deal_type,
        current_price = excluded.current_price,
        status = excluded.status,
        auction_start = excluded.auction_start,
        auction_end = excluded.auction_end,
        registration_end = excluded.registration_end,
        latitude = COALESCE(excluded.latitude, auctions.latitude),
        longitude = COALESCE(excluded.longitude, auctions.longitude),
        address_formatted = COALESCE(excluded.address_formatted, auctions.address_formatted),
        photos_json = CASE WHEN excluded.photos_json != '[]' THEN excluded.photos_json ELSE auctions.photos_json END,
        updated_at = :updated_at;
    """, {
        **auction_data,
        "deal_type": auction_data.get("deal_type", "sale"),
        "registration_end": auction_data.get("registration_end"),
        "photos_json": photos_json,
        "updated_at": now
    })
    conn.commit()
    conn.close()

def get_cached_coordinates(query: str) -> Optional[Dict[str, Any]]:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT latitude, longitude, display_name FROM address_cache WHERE query = ?", (query.strip().lower(),))
    row = cursor.fetchone()
    conn.close()
    if row:
        return dict(row)
    return None

def set_cached_coordinates(query: str, lat: Optional[float], lon: Optional[float], display_name: str = ""):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
    INSERT INTO address_cache (query, latitude, longitude, display_name)
    VALUES (?, ?, ?, ?)
    ON CONFLICT(query) DO UPDATE SET
        latitude = excluded.latitude,
        longitude = excluded.longitude,
        display_name = excluded.display_name,
        cached_at = CURRENT_TIMESTAMP;
    """, (query.strip().lower(), lat, lon, display_name))
    conn.commit()
    conn.close()
