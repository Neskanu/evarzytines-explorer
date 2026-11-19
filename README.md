# E-Varžytynės Modern Explorer & Interactive Map 🗺️🏢

A modern, fast, and responsive full-screen web application designed to fix the usability limitations of the official Lithuanian electronic auction portal (**[evarzytynes.lt](https://www.evarzytynes.lt)**).

---

## 🌟 Key Features

1. **🗺️ Interactive Full-Screen Map (Leaflet & CartoDB Voyager)**:
   - Visualizes all active real estate auctions across Lithuania.
   - Color-coded pins for property types:
     - 🏢 **Blue**: Apartments & Flats (*Butai / Patalpos*)
     - 🏡 **Emerald**: Houses & Homesteads (*Gyvenamieji namai / Sodybos*)
     - 🌾 **Lime**: Land plots (*Žemės sklypai*)
     - 🏬 **Purple**: Commercial / Industrial premises
   - Quick popup previews with photos, current bid, address, and direct links.

2. **🛡️ Smart Curation & "Hide Fractional Shares"**:
   - The official portal is saturated with undesirable fractional shares (e.g. `1/2`, `3/8`, `12/100` of an apartment or plot).
   - Our intelligent heuristic parser identifies and separates fractional shares from whole properties.
   - **"Slėpti dalis (1/2 ir kt.)"** toggle is **ON by default**, showing only clean, 100% full-ownership opportunities.

3. **📱 Mobile-First Responsive Design**:
   - Desktop: High-productivity split screen (map on the left, high-density listing drawer on the right).
   - Mobile: 100% full-screen map with bottom drawer preview and quick tab toggle between map and list views.

4. **⚡ Fast Local Address Geocoding & Caching**:
   - Parses Lithuanian cadastral naming formats (`Vilniaus m. sav.`, `Kelmės r. sav.`, etc.).
   - Multi-tier geocoder using OpenStreetMap Nominatim with SQLite coordinate caching and centroid fallbacks for all 60 Lithuanian municipalities.

5. **🔄 Live Refresh & Synchronizer**:
   - Built-in crawler can be triggered on demand or run periodically.

---

## 🚀 Quick Start (1-Click Launch)

Simply double-click:
```text
start.bat
```
This will:
1. Start the FastAPI backend server on `http://127.0.0.1:8000`
2. Start the Vite React frontend on `http://localhost:5173`
3. Automatically open your default web browser to `http://localhost:5173`

### Or Run Manually in Two Terminals:

**Terminal 1 (Backend):**
```powershell
.\run_backend.bat
```

**Terminal 2 (Frontend):**
```powershell
.\run_frontend.bat
```

---

## 📂 Project Structure

```text
C:\Aukcionai\
├── backend\
│   ├── app\
│   │   ├── api\
│   │   │   └── routes.py         # FastAPI endpoints (/api/auctions, /api/stats, /api/scrape)
│   │   ├── core\
│   │   │   ├── config.py         # App configuration & paths
│   │   │   └── database.py       # SQLite connection, WAL mode & queries
│   │   ├── scraper\
│   │   │   ├── crawler.py        # Evarzytynes HTTP crawler & card parser
│   │   │   ├── filters.py        # Fractional share detector & heuristics
│   │   │   └── geocoder.py       # Nominatim geocoder + 60 LT municipalities cache
│   │   └── main.py               # FastAPI entrypoint with CORS
│   └── requirements.txt
│
├── frontend\
│   ├── src\
│   │   ├── components\
│   │   │   ├── MapView.tsx       # Leaflet interactive map & custom SVG pins
│   │   │   ├── AuctionCard.tsx   # Property card with photo, badges, countdown
│   │   │   ├── FilterBar.tsx     # Search, category pills, fraction toggle, sort
│   │   │   └── Icons.tsx         # Lightweight zero-dependency SVG icon set
│   │   ├── types.ts              # TypeScript auction interfaces
│   │   ├── App.tsx               # Main responsive layout (Desktop + Mobile)
│   │   └── main.tsx              # React DOM root
│   ├── package.json
│   ├── tailwind.config.js
│   └── vite.config.ts
│
├── data\
│   └── auctions.db               # SQLite database with auctions & geocoding cache
├── start.bat                     # 1-click startup script
├── run_backend.bat               # Backend launcher
├── run_frontend.bat              # Frontend launcher
└── README.md
```

---

## 🔌 API Endpoints Reference

| Endpoint | Method | Description |
| :--- | :---: | :--- |
| `/api/auctions` | `GET` | Filter auctions (`property_type`, `hide_fractional=true`, `search`, `sort_by`, `min_price`, `max_price`, `bbox`) |
| `/api/auctions/{id}` | `GET` | Get single auction by ID |
| `/api/stats` | `GET` | Get overview stats (total, whole vs fractional, by property type) |
| `/api/scrape` | `POST` | Trigger crawler in background (`pages=5`) |
| `/docs` | `GET` | Interactive Swagger API documentation |
