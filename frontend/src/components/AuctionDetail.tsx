import React, { useEffect, useMemo, useState } from 'react';
import { Auction } from '../types';
import { 
  ArrowLeft, ExternalLink, MapPin, Calendar, Clock, 
  Building2, Home, Trees, Store, AlertTriangle, CheckCircle2, 
  Navigation, Compass, ChevronLeft, ChevronRight, Layers 
} from './Icons';

interface AuctionDetailProps {
  auction: Auction;
  allAuctions: Auction[];
  onSelectAuction: (auction: Auction) => void;
  onBack: () => void;
  onOpenGallery: (photos: string[], index: number) => void;
  onPhotosLoaded?: (auctionId: string, photos: string[]) => void;
}

export const AuctionDetail: React.FC<AuctionDetailProps> = ({
  auction,
  allAuctions,
  onSelectAuction,
  onBack,
  onOpenGallery,
  onPhotosLoaded,
}) => {
  const [photos, setPhotos] = useState<string[]>(auction.photos || []);
  const [activePhotoIdx, setActivePhotoIdx] = useState(0);
  const [loadingPhotos, setLoadingPhotos] = useState(false);

  // Sync local photos when auction changes & lazily fetch ALL photos from evarzytynes.lt
  useEffect(() => {
    setPhotos(auction.photos || []);
    setActivePhotoIdx(0);

    if (auction.photos_synced) {
      setLoadingPhotos(false);
      return;
    }

    let cancelled = false;
    setLoadingPhotos(true);
    fetch(`/api/auctions/${encodeURIComponent(auction.auction_id)}`)
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (cancelled || !data) return;
        const fullPhotos: string[] = Array.isArray(data.photos) && data.photos.length > 0
          ? data.photos
          : (auction.photos || []);
        setPhotos(fullPhotos);
        if (onPhotosLoaded) {
          onPhotosLoaded(auction.auction_id, fullPhotos);
        }
      })
      .catch(() => {})
      .finally(() => {
        if (!cancelled) setLoadingPhotos(false);
      });

    return () => {
      cancelled = true;
    };
  }, [auction.auction_id]);
  // Find all auctions sharing approximately the same location (within ~150 meters)
  const coLocatedAuctions = useMemo(() => {
    if (!auction.latitude || !auction.longitude) return [auction];
    return allAuctions.filter(a => {
      if (!a.latitude || !a.longitude) return false;
      const dLat = Math.abs(a.latitude - auction.latitude);
      const dLon = Math.abs(a.longitude - auction.longitude);
      // ~0.0015 deg is approx 150m
      return dLat < 0.0018 && dLon < 0.0025;
    });
  }, [auction, allAuctions]);

  const currentIndex = coLocatedAuctions.findIndex(a => a.auction_id === auction.auction_id);

  const handlePrev = () => {
    if (coLocatedAuctions.length <= 1) return;
    const nextIdx = (currentIndex - 1 + coLocatedAuctions.length) % coLocatedAuctions.length;
    onSelectAuction(coLocatedAuctions[nextIdx]);
  };

  const handleNext = () => {
    if (coLocatedAuctions.length <= 1) return;
    const nextIdx = (currentIndex + 1) % coLocatedAuctions.length;
    onSelectAuction(coLocatedAuctions[nextIdx]);
  };

  // Keyboard navigation between overlapping listings
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'ArrowLeft') handlePrev();
      if (e.key === 'ArrowRight') handleNext();
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [currentIndex, coLocatedAuctions]);

  const getIcon = (type: string) => {
    switch (type) {
      case 'apartment': return <Building2 className="w-4 h-4 text-sky-400" />;
      case 'house': return <Home className="w-4 h-4 text-emerald-400" />;
      case 'land': return <Trees className="w-4 h-4 text-amber-400" />;
      case 'commercial': return <Store className="w-4 h-4 text-purple-400" />;
      default: return <Building2 className="w-4 h-4 text-slate-400" />;
    }
  };

  const getCategoryLabel = (type: string) => {
    switch (type) {
      case 'apartment': return 'Butas / Patalpos';
      case 'house': return 'Namas / Pastatas';
      case 'land': return 'Žemės sklypas';
      case 'commercial': return 'Komercinis';
      case 'garage': return 'Garažas / Vieta';
      default: return 'Kitas NT';
    }
  };

  const formatPrice = (val: number | null) => {
    if (val === null || val === undefined) return 'Kaina derinama';
    return `${val.toLocaleString('lt-LT')} €`;
  };

  const mainPhoto = photos.length > 0
    ? photos[Math.min(activePhotoIdx, photos.length - 1)]
    : 'https://images.unsplash.com/photo-1560518883-ce09059eeffa?auto=format&fit=crop&w=800&q=80';

  const handlePrevPhoto = (e: React.MouseEvent) => {
    e.stopPropagation();
    if (photos.length <= 1) return;
    setActivePhotoIdx((idx) => (idx - 1 + photos.length) % photos.length);
  };

  const handleNextPhoto = (e: React.MouseEvent) => {
    e.stopPropagation();
    if (photos.length <= 1) return;
    setActivePhotoIdx((idx) => (idx + 1) % photos.length);
  };

  const googleMapsUrl = auction.latitude && auction.longitude 
    ? `https://www.google.com/maps/search/?api=1&query=${auction.latitude},${auction.longitude}` 
    : null;

  return (
    <div className="flex flex-col h-full bg-slate-900 overflow-y-auto">
      {/* Top Header Bar */}
      <div className="sticky top-0 z-10 px-4 py-3 bg-slate-900/95 backdrop-blur border-b border-slate-800 flex items-center justify-between">
        <button
          onClick={onBack}
          className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-750 text-slate-200 hover:text-white text-xs font-semibold border border-slate-700 transition"
        >
          <ArrowLeft className="w-4 h-4 text-sky-400" />
          <span>Visi objektai</span>
        </button>

        <a
          href={auction.direct_url}
          target="_blank"
          rel="noopener noreferrer"
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white text-xs font-semibold transition shadow-sm"
        >
          <span>eVaržytynės</span>
          <ExternalLink className="w-3.5 h-3.5" />
        </a>
      </div>

      <div className="p-4 space-y-4">
        {/* Co-located / Overlapping Pins Carousel Switcher */}
        {coLocatedAuctions.length > 1 && (
          <div className="bg-sky-950/70 border border-sky-800/70 rounded-xl p-3 shadow-md animate-in fade-in duration-200">
            <div className="flex items-center justify-between mb-2">
              <div className="flex items-center gap-2">
                <Layers className="w-4 h-4 text-sky-400" />
                <span className="text-xs font-bold text-sky-200">
                  Šioje vietoje yra {coLocatedAuctions.length} objektai
                </span>
              </div>

              {/* Navigation Arrows */}
              <div className="flex items-center gap-1.5">
                <button
                  onClick={handlePrev}
                  className="p-1 rounded-lg bg-slate-800 hover:bg-sky-600 text-slate-200 hover:text-white border border-slate-700 transition"
                  title="Ankstesnis objektas šiuo adresu (arba spauskite ◄ rodyklę)"
                >
                  <ChevronLeft className="w-4 h-4" />
                </button>
                <span className="text-xs font-mono font-bold text-sky-300 px-1">
                  {currentIndex + 1} / {coLocatedAuctions.length}
                </span>
                <button
                  onClick={handleNext}
                  className="p-1 rounded-lg bg-slate-800 hover:bg-sky-600 text-slate-200 hover:text-white border border-slate-700 transition"
                  title="Kitas objektas šiuo adresu (arba spauskite ► rodyklę)"
                >
                  <ChevronRight className="w-4 h-4" />
                </button>
              </div>
            </div>

            {/* Quick Chips to jump directly between overlapping listings */}
            <div className="flex gap-1.5 overflow-x-auto pb-1 no-scrollbar">
              {coLocatedAuctions.map((coloc, idx) => {
                const isCurrent = coloc.auction_id === auction.auction_id;
                return (
                  <button
                    key={coloc.auction_id}
                    onClick={() => onSelectAuction(coloc)}
                    className={`flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-[11px] font-medium transition-all whitespace-nowrap border ${
                      isCurrent
                        ? 'bg-sky-500 text-white border-sky-400 shadow'
                        : 'bg-slate-900/80 text-slate-300 border-slate-750 hover:bg-slate-800'
                    }`}
                  >
                    <span>{idx + 1}.</span>
                    <span>{formatPrice(coloc.current_price)}</span>
                    <span className="opacity-75">({coloc.property_type})</span>
                  </button>
                );
              })}
            </div>
          </div>
        )}

        {/* Main Photo with Gallery Arrows & Lightbox */}
        <div className="relative rounded-2xl overflow-hidden bg-slate-950 border border-slate-800 shadow-xl group">
          <img
            src={mainPhoto}
            alt={auction.title}
            onClick={() => onOpenGallery(photos.length > 0 ? photos : [mainPhoto], activePhotoIdx)}
            className="w-full h-56 sm:h-64 object-cover cursor-pointer transition-transform duration-300 group-hover:scale-105"
          />
          <div className="absolute inset-0 bg-gradient-to-t from-slate-950 via-transparent to-transparent opacity-80 pointer-events-none" />

          {/* Prev / Next Photo Arrows */}
          {photos.length > 1 && (
            <>
              <button
                onClick={handlePrevPhoto}
                className="absolute left-2 top-1/2 -translate-y-1/2 w-8 h-8 rounded-full bg-slate-950/75 hover:bg-sky-600 text-white border border-slate-700/80 flex items-center justify-center transition shadow-lg"
                title="Ankstesnė nuotrauka"
              >
                <ChevronLeft className="w-4 h-4" />
              </button>
              <button
                onClick={handleNextPhoto}
                className="absolute right-2 top-1/2 -translate-y-1/2 w-8 h-8 rounded-full bg-slate-950/75 hover:bg-sky-600 text-white border border-slate-700/80 flex items-center justify-center transition shadow-lg"
                title="Kita nuotrauka"
              >
                <ChevronRight className="w-4 h-4" />
              </button>
            </>
          )}

          {/* Photo Counter / Loading Pill */}
          <div className="absolute bottom-3 right-3 flex items-center gap-1.5">
            {loadingPhotos && (
              <span className="text-[10px] font-medium px-2 py-0.5 rounded-full bg-slate-900/90 text-sky-300 border border-slate-700">
                Kraunamos foto...
              </span>
            )}
            {photos.length > 1 && (
              <span className="text-[11px] font-mono font-semibold px-2 py-0.5 rounded-full bg-slate-900/90 text-white border border-slate-700">
                {activePhotoIdx + 1} / {photos.length}
              </span>
            )}
          </div>

          {/* Badges on Photo */}
          <div className="absolute top-3 left-3 flex items-center gap-1.5 flex-wrap max-w-[65%]">
            <div className="flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-slate-900/90 backdrop-blur-md border border-slate-700 shadow">
              {getIcon(auction.property_type)}
              <span>{getCategoryLabel(auction.property_type)}</span>
            </div>
            {auction.deal_type === 'rent' ? (
              <span className="px-2.5 py-1 rounded-full text-xs font-bold bg-cyan-500/25 text-cyan-200 border border-cyan-400/50 backdrop-blur-md shadow">
                Nuoma
              </span>
            ) : (
              <span className="px-2.5 py-1 rounded-full text-xs font-semibold bg-slate-900/85 text-slate-200 border border-slate-600/70 backdrop-blur-md shadow">
                Pardavimas
              </span>
            )}
          </div>

          <div className="absolute top-3 right-3">
            {auction.is_fractional ? (
              <span className="flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium bg-amber-500/20 text-amber-300 border border-amber-500/40 backdrop-blur-md">
                <AlertTriangle className="w-3.5 h-3.5" />
                {auction.share_description || 'Dalinė nuosavybė'}
              </span>
            ) : (
              <span className="flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium bg-emerald-500/20 text-emerald-300 border border-emerald-500/40 backdrop-blur-md">
                <CheckCircle2 className="w-3.5 h-3.5" />
                100% Visa nuosavybė
              </span>
            )}
          </div>

          {/* Price Tag Overlay */}
          <div className="absolute bottom-3 left-3 right-3 flex items-end justify-between">
            <div>
              <div className="text-2xl font-extrabold text-white drop-shadow-md">
                {formatPrice(auction.current_price)}
              </div>
              {auction.starting_price && auction.starting_price !== auction.current_price && (
                <div className="text-xs text-slate-300 line-through">
                  Pradinė kaina: {formatPrice(auction.starting_price)}
                </div>
              )}
            </div>

            {auction.auction_number && (
              <span className="text-xs font-mono font-medium px-2.5 py-1 rounded-lg bg-slate-900/90 text-slate-300 border border-slate-700">
                Nr. {auction.auction_number}
              </span>
            )}
          </div>
        </div>

        {/* Thumbnail Gallery */}
        {photos.length > 1 && (
          <div className="flex gap-2 overflow-x-auto pb-1 no-scrollbar">
            {photos.map((p, idx) => (
              <img
                key={`${p}-${idx}`}
                src={p}
                alt={`Nuotrauka ${idx + 1}`}
                onClick={() => setActivePhotoIdx(idx)}
                onDoubleClick={() => onOpenGallery(photos, idx)}
                className={`w-16 h-16 rounded-xl object-cover cursor-pointer border-2 transition-all flex-shrink-0 ${
                  idx === activePhotoIdx
                    ? 'border-sky-500 scale-105 shadow-md shadow-sky-500/30'
                    : 'border-slate-700 opacity-75 hover:opacity-100 hover:border-slate-500'
                }`}
                loading="lazy"
              />
            ))}
          </div>
        )}

        {/* Title & Formatted Address */}
        <div className="bg-slate-800/60 border border-slate-800 rounded-xl p-4 space-y-2">
          <h2 className="text-base font-bold text-slate-100 leading-snug">
            {auction.title}
          </h2>
          <div className="flex items-start gap-2 text-xs text-slate-400">
            <MapPin className="w-4 h-4 text-sky-400 flex-shrink-0 mt-0.5" />
            <span>{auction.address_formatted || auction.address_raw || auction.municipality || 'Lietuva'}</span>
          </div>
        </div>

        {/* NT Rating / Scoring System Card */}
        {auction.deal_score !== undefined && (
          <div className="bg-slate-800/70 border border-slate-700/80 rounded-xl p-4 space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <span className="text-sm font-bold text-white">⭐ NT Įvertinimas</span>
                <span className="text-xs px-2 py-0.5 rounded-full bg-slate-900 border border-slate-700 text-slate-300">
                  {auction.score_label || 'Įvertinta'}
                </span>
              </div>
              <span className={`text-lg font-extrabold ${
                auction.deal_score >= 80 ? 'text-emerald-400'
                : auction.deal_score >= 65 ? 'text-sky-400'
                : auction.deal_score >= 50 ? 'text-amber-400'
                : 'text-rose-400'
              }`}>
                {auction.deal_score} / 100
              </span>
            </div>

            {/* Progress Bar */}
            <div className="w-full h-2 rounded-full bg-slate-950 overflow-hidden">
              <div
                className={`h-full rounded-full transition-all duration-300 ${
                  auction.deal_score >= 80 ? 'bg-emerald-500'
                  : auction.deal_score >= 65 ? 'bg-sky-500'
                  : auction.deal_score >= 50 ? 'bg-amber-500'
                  : 'bg-rose-500'
                }`}
                style={{ width: `${auction.deal_score}%` }}
              />
            </div>

            {/* Price vs Area Benchmark */}
            {(auction.price_per_unit || auction.area_benchmark) && (
              <div className="grid grid-cols-2 gap-2 text-xs pt-1">
                <div className="bg-slate-900/70 rounded-lg p-2.5 border border-slate-800">
                  <span className="text-slate-400 block">Objekto kaina už {auction.area_unit || 'vnt.'}</span>
                  <span className="font-bold text-white">
                    {auction.price_per_unit ? `${auction.price_per_unit.toLocaleString('lt-LT')} €/${auction.area_unit || 'vnt.'}` : '—'}
                  </span>
                </div>
                <div className="bg-slate-900/70 rounded-lg p-2.5 border border-slate-800">
                  <span className="text-slate-400 block">Vietovės vidurkis / orientyras</span>
                  <span className="font-bold text-sky-300">
                    {auction.area_benchmark ? `${auction.area_benchmark.toLocaleString('lt-LT')} €/${auction.area_unit || 'vnt.'}` : '—'}
                  </span>
                </div>
              </div>
            )}

            {/* Reasons / Pros & Cons */}
            {auction.score_reasons && auction.score_reasons.length > 0 && (
              <ul className="space-y-1 text-xs text-slate-300 pt-1">
                {auction.score_reasons.map((reason, idx) => (
                  <li key={idx} className="flex items-start gap-2">
                    <span className="text-sky-400 mt-0.5">•</span>
                    <span>{reason}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}

        {/* Key Attributes Grid */}
        <div className="grid grid-cols-2 gap-2.5 text-xs">
          <div className="bg-slate-800/50 border border-slate-800/80 rounded-xl p-3">
            <span className="text-slate-400 block mb-1">Aukciono tipas</span>
            <span className={`font-semibold ${auction.deal_type === 'rent' ? 'text-cyan-400' : 'text-sky-400'}`}>
              {auction.deal_type === 'rent' ? 'Nuomos konkursas' : 'Pardavimo aukcionas'}
            </span>
          </div>

          <div className="bg-slate-800/50 border border-slate-800/80 rounded-xl p-3">
            <span className="text-slate-400 block mb-1">Nuosavybės tipas</span>
            <span className={`font-semibold ${auction.is_fractional ? 'text-amber-400' : 'text-emerald-400'}`}>
              {auction.share_description || (auction.is_fractional ? 'Dalinė' : 'Visa')}
            </span>
          </div>

          <div className="bg-slate-800/50 border border-slate-800/80 rounded-xl p-3">
            <span className="text-slate-400 block mb-1">Organizatorius</span>
            <span className="font-semibold text-slate-200 line-clamp-1">
              {auction.organizer_type || 'Varžytynės'}
            </span>
          </div>

          <div className="bg-slate-800/50 border border-slate-800/80 rounded-xl p-3">
            <span className="text-slate-400 block mb-1">Aukciono pradžia</span>
            <span className="font-semibold text-slate-200">
              {auction.auction_start || 'Paskelbta'}
            </span>
          </div>

          <div className="bg-slate-800/50 border border-slate-800/80 rounded-xl p-3">
            <span className="text-slate-400 block mb-1">Aukciono pabaiga</span>
            <span className="font-semibold text-sky-400">
              {auction.auction_end || 'Nenurodyta'}
            </span>
          </div>
        </div>

        {/* External Map Navigation */}
        {googleMapsUrl && (
          <div className="flex gap-2">
            <a
              href={googleMapsUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="flex-1 flex items-center justify-center gap-1.5 py-2 px-3 rounded-xl bg-slate-800 hover:bg-slate-750 border border-slate-700 text-xs font-semibold text-slate-200 hover:text-white transition"
            >
              <Navigation className="w-3.5 h-3.5 text-sky-400" />
              <span>Google Maps</span>
            </a>

            <a
              href={`https://regia.lt/map/redirect?x=${auction.longitude}&y=${auction.latitude}`}
              target="_blank"
              rel="noopener noreferrer"
              className="flex-1 flex items-center justify-center gap-1.5 py-2 px-3 rounded-xl bg-slate-800 hover:bg-slate-750 border border-slate-700 text-xs font-semibold text-slate-200 hover:text-white transition"
            >
              <Compass className="w-3.5 h-3.5 text-emerald-400" />
              <span>Regia.lt</span>
            </a>
          </div>
        )}

        {/* Official e-Auction CTA Button */}
        <div className="pt-2">
          <a
            href={auction.direct_url}
            target="_blank"
            rel="noopener noreferrer"
            className="w-full flex items-center justify-center gap-2 py-3 px-4 rounded-xl bg-gradient-to-r from-sky-600 to-sky-500 hover:from-sky-500 hover:to-sky-400 text-white font-bold text-sm shadow-lg shadow-sky-600/30 transition-all"
          >
            <span>Dalyvauti / Atidaryti eVaržytynėse</span>
            <ExternalLink className="w-4 h-4" />
          </a>
          <p className="text-[11px] text-center text-slate-500 mt-2">
            Nukreipiama tiesiai į oficialų VĮ Registrų centro aukciono puslapį
          </p>
        </div>
      </div>
    </div>
  );
};
