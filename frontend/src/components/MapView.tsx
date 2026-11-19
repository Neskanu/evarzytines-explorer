import React, { useEffect, useRef } from 'react';
import L from 'leaflet';
import { Auction } from '../types';

interface MapViewProps {
  auctions: Auction[];
  selectedAuction: Auction | null;
  onSelectAuction: (auction: Auction) => void;
  onBoundsChange?: (bbox: string) => void;
}

export const MapView: React.FC<MapViewProps> = ({
  auctions,
  selectedAuction,
  onSelectAuction,
}) => {
  const mapContainerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<L.Map | null>(null);
  const markersRef = useRef<{ [key: string]: L.Marker }>({});

  const getMarkerColor = (type: string, isFractional: number) => {
    if (isFractional) return '#f59e0b'; // amber warning for fraction
    switch (type) {
      case 'apartment': return '#0284c7'; // sky blue
      case 'house': return '#10b981'; // emerald
      case 'land': return '#84cc16'; // lime green
      case 'commercial': return '#8b5cf6'; // purple
      default: return '#64748b'; // slate
    }
  };

  const createCustomIcon = (type: string, isFractional: number, isSelected: boolean, count: number = 1) => {
    const color = getMarkerColor(type, isFractional);
    const size = isSelected ? 36 : 28;

    const countBadge = count > 1 ? `
      <div style="
        position: absolute;
        top: -7px;
        right: -7px;
        background: #0284c7;
        color: #ffffff;
        border-radius: 9999px;
        font-size: 10px;
        font-weight: 800;
        width: 18px;
        height: 18px;
        display: flex;
        align-items: center;
        justify-content: center;
        border: 2px solid #ffffff;
        box-shadow: 0 2px 5px rgba(0,0,0,0.5);
        transform: rotate(45deg);
      ">
        ${count}
      </div>
    ` : '';

    const svgHtml = `
      <div style="
        position: relative;
        width: ${size}px; 
        height: ${size}px; 
        background-color: ${color}; 
        border: 2px solid ${isSelected ? '#ffffff' : 'rgba(255,255,255,0.85)'};
        border-radius: 50% 50% 50% 0;
        transform: rotate(-45deg);
        box-shadow: 0 4px 10px rgba(0,0,0,0.45);
        display: flex;
        align-items: center;
        justify-content: center;
        transition: transform 0.2s;
      ">
        <div style="
          width: ${size / 2.5}px; 
          height: ${size / 2.5}px; 
          background-color: #ffffff; 
          border-radius: 50%;
        "></div>
        ${countBadge}
      </div>
    `;

    return L.divIcon({
      html: svgHtml,
      className: 'custom-auction-pin',
      iconSize: [size, size],
      iconAnchor: [size / 2, size],
      popupAnchor: [0, -size],
    });
  };

  // Initialize Map
  useEffect(() => {
    if (!mapContainerRef.current || mapRef.current) return;

    const map = L.map(mapContainerRef.current, {
      center: [55.1694, 23.8813], // Lithuania center
      zoom: 7,
      zoomControl: false,
    });

    // Check for Carto API key or custom tile URL
    const rawKey = import.meta.env.VITE_CARTO_API_KEY || '';
    const cartoApiKey = typeof rawKey === 'string' ? rawKey.trim() : '';
    const customTileUrl = import.meta.env.VITE_MAP_TILE_URL || '';

    let tileUrl = 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png'; // default fallback
    let attribution = '&copy; <a href="https://openstreetmap.org">OpenStreetMap</a>';

    if (customTileUrl) {
      tileUrl = customTileUrl;
      attribution = '&copy; <a href="https://carto.com/">CARTO</a> &copy; <a href="https://openstreetmap.org">OSM</a>';
    } else if (cartoApiKey) {
      // CARTO official endpoint with ?key= parameter
      tileUrl = `https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png?key=${cartoApiKey}&api_key=${cartoApiKey}`;
      attribution = '&copy; <a href="https://carto.com/">CARTO</a> &copy; <a href="https://openstreetmap.org">OSM</a>';
    }

    L.tileLayer(tileUrl, {
      attribution: attribution,
      maxZoom: 19,
      subdomains: cartoApiKey || customTileUrl ? 'abcd' : 'abc',
    }).addTo(map);

    // Zoom control at bottom right
    L.control.zoom({ position: 'bottomright' }).addTo(map);

    mapRef.current = map;

    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, []);

  // Update Markers
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    // Clear existing markers
    Object.values(markersRef.current).forEach(m => m.remove());
    markersRef.current = {};

    // Count co-located auctions (within approx 150m)
    const locationCounts: { [key: string]: number } = {};
    auctions.forEach(a => {
      if (a.latitude === null || a.longitude === null) return;
      const key = `${a.latitude.toFixed(3)},${a.longitude.toFixed(3)}`;
      locationCounts[key] = (locationCounts[key] || 0) + 1;
    });

    auctions.forEach((auction) => {
      if (auction.latitude === null || auction.longitude === null) return;

      const locKey = `${auction.latitude.toFixed(3)},${auction.longitude.toFixed(3)}`;
      const coLocatedCount = locationCounts[locKey] || 1;

      const isSelected = selectedAuction?.auction_id === auction.auction_id;
      const icon = createCustomIcon(auction.property_type, auction.is_fractional, isSelected, coLocatedCount);

      const marker = L.marker([auction.latitude, auction.longitude], { icon }).addTo(map);

      // Popup Content
      const photo = auction.photos?.[0] || 'https://images.unsplash.com/photo-1560518883-ce09059eeffa?auto=format&fit=crop&w=300&q=80';
      const priceText = auction.current_price ? `${auction.current_price.toLocaleString('lt-LT')} €` : 'Kaina derinama';
      
      const coLocatedBanner = coLocatedCount > 1 ? `
        <div style="font-size: 11px; font-weight: 600; color: #38bdf8; background: rgba(2, 132, 199, 0.2); border: 1px solid rgba(2, 132, 199, 0.4); padding: 4px 8px; border-radius: 6px; margin-bottom: 6px; display: flex; justify-content: space-between; align-items: center;">
          <span>📍 Šiuo adresu: <b>${coLocatedCount} objektai</b></span>
          <span style="font-size: 10px; color: #94a3b8;">(◄ ► rodyklės šone)</span>
        </div>
      ` : '';

      const popupHtml = `
        <div style="width: 240px; overflow: hidden; border-radius: 8px;">
          <img src="${photo}" style="width: 100%; height: 110px; object-fit: cover; display: block;" />
          <div style="padding: 10px;">
            ${coLocatedBanner}
            <div style="font-size: 11px; font-weight: 600; color: #38bdf8; text-transform: uppercase; margin-bottom: 2px;">
              ${auction.property_type}
            </div>
            <div style="font-size: 13px; font-weight: 700; color: #ffffff; line-height: 1.2; margin-bottom: 6px; overflow: hidden; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical;">
              ${auction.title}
            </div>
            <div style="font-size: 14px; font-weight: 800; color: #34d399; margin-bottom: 8px;">
              ${priceText}
            </div>
            <div style="font-size: 11px; color: #94a3b8; margin-bottom: 8px;">
              📍 ${auction.address_raw || auction.municipality || 'Lietuva'}
            </div>
            <a href="${auction.direct_url}" target="_blank" rel="noopener noreferrer" style="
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

      marker.bindPopup(popupHtml, { maxWidth: 260 });

      marker.on('click', () => {
        onSelectAuction(auction);
      });

      markersRef.current[auction.auction_id] = marker;
    });
  }, [auctions, onSelectAuction]);

  // Fly to selected auction
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !selectedAuction) return;

    if (selectedAuction.latitude !== null && selectedAuction.longitude !== null) {
      map.flyTo([selectedAuction.latitude, selectedAuction.longitude], 13, {
        duration: 1.2,
      });

      const marker = markersRef.current[selectedAuction.auction_id];
      if (marker) {
        marker.openPopup();
      }
    }
  }, [selectedAuction]);

  return (
    <div className="relative w-full h-full">
      <div ref={mapContainerRef} className="w-full h-full z-0" />
    </div>
  );
};
