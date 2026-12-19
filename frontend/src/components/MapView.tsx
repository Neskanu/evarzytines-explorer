import React, { useEffect, useRef, useMemo } from 'react';
import L from 'leaflet';
import { Auction } from '../types';

interface MapViewProps {
  auctions: Auction[];
  selectedAuction: Auction | null;
  onSelectAuction: (auction: Auction) => void;
  onBoundsChange?: (bbox: string) => void;
}

const getMarkerColor = (type: string, isFractional: number, dealType?: string): string => {
  if (dealType === 'rent') return '#06b6d4'; // cyan for rental competitions
  if (isFractional) return '#f59e0b'; // amber warning for fraction
  switch (type) {
    case 'apartment': return '#0284c7'; // sky blue
    case 'house': return '#10b981'; // emerald
    case 'land': return '#84cc16'; // lime green
    case 'commercial': return '#8b5cf6'; // purple
    default: return '#64748b'; // slate
  }
};

const escapeHtml = (str: string): string =>
  (str || '').replace(/[&<>"']/g, (ch) => (
    { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch] || ch
  ));

const buildPopupHtml = (auction: Auction, coLocatedCount: number): string => {
  const photo = auction.photos?.[0] || 'https://images.unsplash.com/photo-1560518883-ce09059eeffa?auto=format&fit=crop&w=300&q=80';
  const priceText = auction.current_price ? `${auction.current_price.toLocaleString('lt-LT')} €` : 'Kaina derinama';

  const scoreBadge = auction.deal_score !== undefined ? `
    <span style="
      font-size: 10px;
      font-weight: 700;
      padding: 2px 6px;
      border-radius: 9999px;
      background: ${auction.deal_score >= 80 ? 'rgba(16,185,129,0.25)' : auction.deal_score >= 65 ? 'rgba(14,165,233,0.25)' : 'rgba(245,158,11,0.25)'};
      color: ${auction.deal_score >= 80 ? '#6ee7b7' : auction.deal_score >= 65 ? '#7dd3fc' : '#fcd34d'};
      border: 1px solid rgba(255,255,255,0.15);
    ">⭐ ${auction.deal_score}/100</span>
  ` : '';

  const coLocatedBanner = coLocatedCount > 1 ? `
    <div style="font-size: 11px; font-weight: 600; color: #38bdf8; background: rgba(2, 132, 199, 0.2); border: 1px solid rgba(2, 132, 199, 0.4); padding: 4px 8px; border-radius: 6px; margin-bottom: 6px; display: flex; justify-content: space-between; align-items: center;">
      <span>📍 Šiuo adresu: <b>${coLocatedCount} objektai</b></span>
      <span style="font-size: 10px; color: #94a3b8;">(◄ ► šone)</span>
    </div>
  ` : '';

  const dealBadge = auction.deal_type === 'rent'
    ? `<span style="font-size:10px;font-weight:700;padding:1px 6px;border-radius:9999px;background:rgba(6,182,212,0.25);color:#67e8f9;border:1px solid rgba(34,211,238,0.4);">NUOMA</span>`
    : `<span style="font-size:10px;font-weight:600;padding:1px 6px;border-radius:9999px;background:rgba(51,65,85,0.8);color:#cbd5e1;border:1px solid rgba(100,116,139,0.4);">PARDAVIMAS</span>`;

  return `
    <div style="width: 240px; overflow: hidden; border-radius: 8px;">
      <img src="${escapeHtml(photo)}" style="width: 100%; height: 110px; object-fit: cover; display: block;" loading="lazy" />
      <div style="padding: 10px;">
        ${coLocatedBanner}
        <div style="display: flex; justify-content: space-between; align-items: center; gap: 4px; margin-bottom: 4px; flex-wrap: wrap;">
          <span style="font-size: 11px; font-weight: 600; color: #38bdf8; text-transform: uppercase;">
            ${escapeHtml(auction.property_type)}
          </span>
          <div style="display:flex;align-items:center;gap:4px;">
            ${dealBadge}
            ${scoreBadge}
          </div>
        </div>
        <div style="font-size: 13px; font-weight: 700; color: #ffffff; line-height: 1.2; margin-bottom: 6px; overflow: hidden; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical;">
          ${escapeHtml(auction.title)}
        </div>
        <div style="font-size: 14px; font-weight: 800; color: #34d399; margin-bottom: 6px;">
          ${priceText}
        </div>
        <div style="font-size: 11px; color: #94a3b8; margin-bottom: 8px;">
          📍 ${escapeHtml(auction.address_raw || auction.municipality || 'Lietuva')}
        </div>
        <a href="${escapeHtml(auction.direct_url)}" target="_blank" rel="noopener noreferrer" style="
          display: block;
          text-align: center;
          padding: 6px 10px;
          background: #0284c7;
          color: #ffffff;
          font-weight: 600;
          font-size: 12px;
          border-radius: 6px;
          text-decoration: none;
        ">
          Atidaryti E-varžytynėse ↗
        </a>
      </div>
    </div>
  `;
};

const createSelectedPinIcon = (type: string, isFractional: number, count: number, dealType?: string) => {
  const color = getMarkerColor(type, isFractional, dealType);
  const badge = count > 1
    ? `<span style="position:absolute;top:-6px;right:-6px;background:#0284c7;color:#fff;border:2px solid #fff;border-radius:9999px;font-size:10px;font-weight:800;min-width:18px;height:18px;display:flex;align-items:center;justify-content:center;padding:0 3px;transform:rotate(45deg);">${count}</span>`
    : '';

  return L.divIcon({
    html: `
      <div style="
        position: relative;
        width: 32px;
        height: 32px;
        background-color: ${color};
        border: 3px solid #ffffff;
        border-radius: 50% 50% 50% 0;
        transform: rotate(-45deg);
        box-shadow: 0 4px 12px rgba(0,0,0,0.55);
        display: flex;
        align-items: center;
        justify-content: center;
      ">
        <div style="width: 11px; height: 11px; background-color: #ffffff; border-radius: 50%;"></div>
        ${badge}
      </div>
    `,
    className: 'custom-auction-pin-selected',
    iconSize: [32, 32],
    iconAnchor: [16, 32],
    popupAnchor: [0, -32],
  });
};

export const MapView: React.FC<MapViewProps> = ({
  auctions,
  selectedAuction,
  onSelectAuction,
}) => {
  const mapContainerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<L.Map | null>(null);
  const canvasRendererRef = useRef<L.Canvas | null>(null);
  const markersLayerRef = useRef<L.LayerGroup | null>(null);
  const selectedMarkerRef = useRef<L.Marker | null>(null);
  const onSelectRef = useRef(onSelectAuction);

  // Keep latest callback without forcing marker rebuilds
  useEffect(() => {
    onSelectRef.current = onSelectAuction;
  }, [onSelectAuction]);

  // Precompute co-located counts once per auctions array
  const locationCounts = useMemo(() => {
    const counts: Record<string, number> = {};
    for (let i = 0; i < auctions.length; i++) {
      const a = auctions[i];
      if (a.latitude === null || a.longitude === null) continue;
      const key = `${a.latitude.toFixed(3)},${a.longitude.toFixed(3)}`;
      counts[key] = (counts[key] || 0) + 1;
    }
    return counts;
  }, [auctions]);

  // Initialize Map with Canvas renderer for 60 FPS panning/zooming
  useEffect(() => {
    if (!mapContainerRef.current || mapRef.current) return;

    const canvasRenderer = L.canvas({ padding: 0.5, tolerance: 6 });
    canvasRendererRef.current = canvasRenderer;

    const map = L.map(mapContainerRef.current, {
      center: [55.1694, 23.8813],
      zoom: 7,
      zoomControl: false,
      preferCanvas: true,
      renderer: canvasRenderer,
      wheelDebounceTime: 40,
      wheelPxPerZoomLevel: 90,
      fadeAnimation: false,
    });

    const rawKey = import.meta.env.VITE_CARTO_API_KEY || '';
    const cartoApiKey = typeof rawKey === 'string' ? rawKey.trim() : '';
    const customTileUrl = import.meta.env.VITE_MAP_TILE_URL || '';

    let tileUrl = 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png';
    let attribution = '&copy; <a href="https://openstreetmap.org">OpenStreetMap</a>';

    if (customTileUrl) {
      tileUrl = customTileUrl;
      attribution = '&copy; <a href="https://carto.com/">CARTO</a> &copy; <a href="https://openstreetmap.org">OSM</a>';
    } else if (cartoApiKey) {
      tileUrl = `https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png?key=${cartoApiKey}&api_key=${cartoApiKey}`;
      attribution = '&copy; <a href="https://carto.com/">CARTO</a> &copy; <a href="https://openstreetmap.org">OSM</a>';
    }

    L.tileLayer(tileUrl, {
      attribution,
      maxZoom: 19,
      subdomains: cartoApiKey || customTileUrl ? 'abcd' : 'abc',
      updateWhenZooming: false,
      updateWhenIdle: false,
      keepBuffer: 4,
    }).addTo(map);

    L.control.zoom({ position: 'bottomright' }).addTo(map);

    markersLayerRef.current = L.layerGroup().addTo(map);
    mapRef.current = map;

    return () => {
      map.remove();
      mapRef.current = null;
      markersLayerRef.current = null;
      selectedMarkerRef.current = null;
    };
  }, []);

  // Render all auction markers on single HTML5 Canvas (ultra-fast even for 5000+ pins)
  useEffect(() => {
    const layer = markersLayerRef.current;
    const renderer = canvasRendererRef.current;
    if (!layer || !renderer) return;

    layer.clearLayers();

    for (let i = 0; i < auctions.length; i++) {
      const auction = auctions[i];
      if (auction.latitude === null || auction.longitude === null) continue;

      const locKey = `${auction.latitude.toFixed(3)},${auction.longitude.toFixed(3)}`;
      const coLocatedCount = locationCounts[locKey] || 1;
      const color = getMarkerColor(auction.property_type, auction.is_fractional, auction.deal_type);

      const marker = L.circleMarker([auction.latitude, auction.longitude], {
        renderer,
        radius: coLocatedCount > 1 ? 8 : 6.5,
        fillColor: color,
        fillOpacity: 0.92,
        color: '#ffffff',
        weight: coLocatedCount > 1 ? 2.5 : 1.5,
      });

      // Only notify selection on click — zero eager popup DOM creation!
      marker.on('click', () => {
        onSelectRef.current(auction);
      });

      layer.addLayer(marker);
    }
  }, [auctions, locationCounts]);

  // Single elevated DOM pin + lazy popup for the currently selected auction
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    if (selectedMarkerRef.current) {
      selectedMarkerRef.current.remove();
      selectedMarkerRef.current = null;
    }

    if (!selectedAuction || selectedAuction.latitude === null || selectedAuction.longitude === null) {
      return;
    }

    const locKey = `${selectedAuction.latitude.toFixed(3)},${selectedAuction.longitude.toFixed(3)}`;
    const coLocatedCount = locationCounts[locKey] || 1;

    const icon = createSelectedPinIcon(
      selectedAuction.property_type,
      selectedAuction.is_fractional,
      coLocatedCount,
      selectedAuction.deal_type
    );

    const marker = L.marker([selectedAuction.latitude, selectedAuction.longitude], {
      icon,
      zIndexOffset: 1000,
    }).addTo(map);

    marker.bindPopup(buildPopupHtml(selectedAuction, coLocatedCount), {
      maxWidth: 260,
      autoPanPadding: [40, 40],
    });

    selectedMarkerRef.current = marker;

    const targetZoom = Math.max(map.getZoom(), 13);
    map.setView([selectedAuction.latitude, selectedAuction.longitude], targetZoom, {
      animate: true,
      duration: 0.45,
    });
    marker.openPopup();
  }, [selectedAuction, locationCounts]);

  return (
    <div className="relative w-full h-full">
      <div ref={mapContainerRef} className="w-full h-full z-0" />
    </div>
  );
};
