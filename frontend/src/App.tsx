import React, { useState, useEffect, useCallback } from 'react';
import { Auction, AuctionStats } from './types';
import { MapView } from './components/MapView';
import { AuctionCard } from './components/AuctionCard';
import { AuctionDetail } from './components/AuctionDetail';
import { FilterBar } from './components/FilterBar';
import { Map, List, X, ExternalLink, ShieldCheck, Building, Info, ChevronLeft, ChevronRight } from './components/Icons';

export const App: React.FC = () => {
  const [auctions, setAuctions] = useState<Auction[]>([]);
  const [selectedAuction, setSelectedAuction] = useState<Auction | null>(null);
  const [search, setSearch] = useState('');
  const [propertyType, setPropertyType] = useState('all');
  const [dealType, setDealType] = useState<'all' | 'sale' | 'rent'>('sale');
  const [hideFractional, setHideFractional] = useState(true);
  const [minScoreOnly, setMinScoreOnly] = useState(false);
  const [sortBy, setSortBy] = useState('score_desc');
  const [stats, setStats] = useState<AuctionStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [gallery, setGallery] = useState<{ photos: string[]; index: number } | null>(null);
  const [mobileTab, setMobileTab] = useState<'map' | 'list' | 'detail'>('map');
  const [visibleCount, setVisibleCount] = useState(40);

  // Fetch Stats
  const fetchStats = async () => {
    try {
      const res = await fetch('/api/stats');
      if (res.ok) {
        const data = await res.json();
        setStats(data);
      }
    } catch (e) {
      console.error('Failed to load stats:', e);
    }
  };

  // Fetch Auctions
  const fetchAuctions = async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (propertyType !== 'all') params.append('property_type', propertyType);
      params.append('deal_type', dealType);
      params.append('hide_fractional', hideFractional ? 'true' : 'false');
      if (minScoreOnly) params.append('min_score', '70');
      params.append('sort_by', sortBy);
      if (search.trim()) params.append('search', search.trim());
      params.append('limit', '1000');

      const res = await fetch(`/api/auctions?${params.toString()}`);
      if (res.ok) {
        const data = await res.json();
        setAuctions(data.items || []);
        setVisibleCount(40);
      }
    } catch (e) {
      console.error('Failed to load auctions:', e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchStats();
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => {
      fetchAuctions();
    }, 250);
    return () => clearTimeout(timer);
  }, [propertyType, dealType, hideFractional, minScoreOnly, sortBy, search]);

  const handleRefresh = async () => {
    setIsRefreshing(true);
    try {
      await fetch('/api/scrape?pages=50', { method: 'POST' });
      setTimeout(() => {
        fetchAuctions();
        fetchStats();
        setIsRefreshing(false);
      }, 5000);
    } catch (e) {
      console.error('Refresh trigger failed:', e);
      setIsRefreshing(false);
    }
  };

  const handleOpenGallery = useCallback((photos: string[], index: number) => {
    if (!photos || photos.length === 0) return;
    setGallery({ photos, index: Math.max(0, Math.min(index, photos.length - 1)) });
  }, []);

  const handlePhotoClick = useCallback((photoUrl: string) => {
    setGallery({ photos: [photoUrl], index: 0 });
  }, []);

  const handlePhotosLoaded = useCallback((auctionId: string, fullPhotos: string[]) => {
    setAuctions((prev) =>
      prev.map((a) => (a.auction_id === auctionId ? { ...a, photos: fullPhotos, photos_synced: 1 } : a))
    );
    setSelectedAuction((prev) =>
      prev && prev.auction_id === auctionId ? { ...prev, photos: fullPhotos, photos_synced: 1 } : prev
    );
  }, []);

  // Keyboard navigation inside full-screen photo lightbox
  useEffect(() => {
    if (!gallery) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setGallery(null);
      if (e.key === 'ArrowLeft' && gallery.photos.length > 1) {
        setGallery((g) => (g ? { ...g, index: (g.index - 1 + g.photos.length) % g.photos.length } : null));
      }
      if (e.key === 'ArrowRight' && gallery.photos.length > 1) {
        setGallery((g) => (g ? { ...g, index: (g.index + 1) % g.photos.length } : null));
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [gallery]);

  const handleSelectAuction = useCallback((auction: Auction) => {
    setSelectedAuction(auction);
    if (window.innerWidth < 1024) {
      setMobileTab('detail');
    }
  }, []);

  return (
    <div className="flex flex-col h-screen w-screen overflow-hidden bg-slate-950 text-slate-100">
      {/* Top Header */}
      <header className="h-14 bg-slate-900 border-b border-slate-800 flex items-center justify-between px-4 flex-shrink-0 z-30">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-lg bg-gradient-to-tr from-sky-600 to-emerald-400 flex items-center justify-center shadow-md shadow-sky-500/20">
            <Building className="w-4 h-4 text-white" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="font-bold text-base tracking-tight text-white">E-Varžytynės</h1>
              <span className="text-[10px] font-semibold tracking-wider uppercase px-1.5 py-0.5 rounded bg-sky-500/20 text-sky-400 border border-sky-500/30">
                Explorer
              </span>
            </div>
            <p className="text-[11px] text-slate-400 hidden sm:block">
              Lietuvos oficialių NT varžytynių ir aukcionų žemėlapis
            </p>
          </div>
        </div>

        {/* Header Stats & Mobile View Switcher */}
        <div className="flex items-center gap-3">
          {stats && (
            <div className="hidden md:flex items-center gap-2 text-xs">
              <span className="px-2.5 py-1 rounded-full bg-slate-800 text-slate-300 border border-slate-700">
                Viso: <strong className="text-white">{stats.total_auctions}</strong>
              </span>
              <span className="px-2.5 py-1 rounded-full bg-emerald-500/10 text-emerald-300 border border-emerald-500/30">
                Pilni objektai: <strong className="text-white">{stats.whole_properties}</strong>
              </span>
              <span className="px-2.5 py-1 rounded-full bg-amber-500/10 text-amber-300 border border-amber-500/30">
                Daliniai: <strong className="text-white">{stats.fractional_shares}</strong>
              </span>
            </div>
          )}

          {/* Mobile view switch pill */}
          <div className="flex lg:hidden bg-slate-800 p-0.5 rounded-lg border border-slate-700">
            <button
              onClick={() => setMobileTab('map')}
              className={`flex items-center gap-1.5 px-3 py-1 rounded-md text-xs font-medium transition-all ${
                mobileTab === 'map' ? 'bg-sky-600 text-white shadow' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              <Map className="w-3.5 h-3.5" />
              <span>Žemėlapis</span>
            </button>
            <button
              onClick={() => setMobileTab('list')}
              className={`flex items-center gap-1.5 px-3 py-1 rounded-md text-xs font-medium transition-all ${
                mobileTab === 'list' || mobileTab === 'detail' ? 'bg-sky-600 text-white shadow' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              <List className="w-3.5 h-3.5" />
              <span>Sąrašas ({auctions.length})</span>
            </button>
          </div>
        </div>
      </header>

      {/* Filter and Search Bar */}
      <FilterBar
        search={search}
        onSearchChange={setSearch}
        propertyType={propertyType}
        onPropertyTypeChange={setPropertyType}
        dealType={dealType}
        onDealTypeChange={setDealType}
        saleCount={stats?.sale_count}
        rentCount={stats?.rent_count}
        hideFractional={hideFractional}
        onToggleHideFractional={() => setHideFractional(!hideFractional)}
        sortBy={sortBy}
        onSortByChange={setSortBy}
        minScoreOnly={minScoreOnly}
        onToggleMinScoreOnly={() => setMinScoreOnly(!minScoreOnly)}
        totalCount={stats?.total_auctions || auctions.length}
        shownCount={auctions.length}
        isRefreshing={isRefreshing}
        onRefresh={handleRefresh}
      />

      {/* Main Content Area */}
      <main className="flex-1 relative flex overflow-hidden">
        {/* Map Container */}
        <div 
          className={`h-full w-full lg:w-3/5 xl:w-2/3 relative transition-all duration-300 ${
            mobileTab === 'map' ? 'block' : 'hidden lg:block'
          }`}
        >
          <MapView
            auctions={auctions}
            selectedAuction={selectedAuction}
            onSelectAuction={handleSelectAuction}
          />

          {/* Mobile Floating Preview Card if an auction is selected on map */}
          {selectedAuction && mobileTab === 'map' && (
            <div className="lg:hidden absolute bottom-4 left-3 right-3 z-[1000] animate-in fade-in slide-in-from-bottom duration-200">
              <div className="relative">
                <button
                  onClick={() => setSelectedAuction(null)}
                  className="absolute -top-3 -right-2 z-10 w-7 h-7 rounded-full bg-slate-900 border border-slate-700 text-slate-300 flex items-center justify-center shadow-lg"
                >
                  <X className="w-4 h-4" />
                </button>
                <AuctionCard
                  auction={selectedAuction}
                  isSelected={true}
                  onSelect={() => setMobileTab('detail')}
                  onPhotoClick={handlePhotoClick}
                />
              </div>
            </div>
          )}
        </div>

        {/* Right Side Panel: EITHER Detail View OR Card List */}
        <div 
          className={`h-full w-full lg:w-2/5 xl:w-1/3 flex flex-col bg-slate-900 border-l border-slate-800 transition-all duration-300 ${
            mobileTab === 'list' || mobileTab === 'detail' ? 'block' : 'hidden lg:flex'
          }`}
        >
          {selectedAuction ? (
            /* Show Full Auction Detail when a pin or card is clicked */
            <AuctionDetail
              auction={selectedAuction}
              allAuctions={auctions}
              onSelectAuction={setSelectedAuction}
              onBack={() => setSelectedAuction(null)}
              onOpenGallery={handleOpenGallery}
              onPhotosLoaded={handlePhotosLoaded}
            />
          ) : (
            /* Show List of Cards when no single auction is selected */
            <>
              {/* Header of the list panel */}
              <div className="px-4 py-2.5 border-b border-slate-800 bg-slate-900/90 flex items-center justify-between text-xs text-slate-400">
                <span>
                  Surasta: <strong className="text-slate-100">{auctions.length}</strong> objektų
                </span>
                {hideFractional && (
                  <span className="flex items-center gap-1 text-sky-400 text-[11px]">
                    <ShieldCheck className="w-3.5 h-3.5" /> Dalys išfiltruotos
                  </span>
                )}
              </div>

              {/* Scrollable Cards Container */}
              <div className="flex-1 overflow-y-auto p-3.5 space-y-3.5">
                {loading ? (
                  <div className="h-64 flex flex-col items-center justify-center text-slate-400 gap-3">
                    <div className="w-8 h-8 border-2 border-sky-500 border-t-transparent rounded-full animate-spin" />
                    <span className="text-sm">Kraunami aukcionai...</span>
                  </div>
                ) : auctions.length === 0 ? (
                  <div className="h-64 flex flex-col items-center justify-center text-center p-6 text-slate-400 gap-2">
                    <Info className="w-8 h-8 text-slate-500" />
                    <div className="font-semibold text-slate-200">Objektų nerasta</div>
                    <p className="text-xs text-slate-400 max-w-xs">
                      Pabandykite išjungti „Slėpti dalis“ filtrą arba praplėsti paieškos kriterijus.
                    </p>
                  </div>
                ) : (
                  <>
                    {auctions.slice(0, visibleCount).map((auction) => (
                      <AuctionCard
                        key={auction.auction_id}
                        auction={auction}
                        isSelected={false}
                        onSelect={handleSelectAuction}
                        onPhotoClick={handlePhotoClick}
                      />
                    ))}
                    {auctions.length > visibleCount && (
                      <button
                        onClick={() => setVisibleCount((c) => c + 40)}
                        className="w-full py-2.5 rounded-xl bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs font-semibold text-sky-300 transition"
                      >
                        Rodyti daugiau ({auctions.length - visibleCount} liko)
                      </button>
                    )}
                  </>
                )}
              </div>
            </>
          )}
        </div>
      </main>

      {/* Full-Screen Photo Gallery Lightbox */}
      {gallery && (
        <div 
          className="fixed inset-0 z-50 bg-black/95 backdrop-blur-md flex items-center justify-center p-4"
          onClick={() => setGallery(null)}
        >
          <button
            onClick={() => setGallery(null)}
            className="absolute top-4 right-4 z-10 w-10 h-10 rounded-full bg-slate-800/90 text-white flex items-center justify-center hover:bg-slate-700 transition"
            title="Uždaryti (Esc)"
          >
            <X className="w-6 h-6" />
          </button>

          {gallery.photos.length > 1 && (
            <>
              <div className="absolute top-5 left-1/2 -translate-x-1/2 px-3 py-1 rounded-full bg-slate-900/90 border border-slate-700 text-xs font-mono text-white">
                {gallery.index + 1} / {gallery.photos.length}
              </div>
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  setGallery((g) => (g ? { ...g, index: (g.index - 1 + g.photos.length) % g.photos.length } : null));
                }}
                className="absolute left-4 top-1/2 -translate-y-1/2 z-10 w-11 h-11 rounded-full bg-slate-800/90 hover:bg-sky-600 text-white flex items-center justify-center transition shadow-xl border border-slate-700"
                title="Ankstesnė nuotrauka (◄)"
              >
                <ChevronLeft className="w-6 h-6" />
              </button>
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  setGallery((g) => (g ? { ...g, index: (g.index + 1) % g.photos.length } : null));
                }}
                className="absolute right-4 top-1/2 -translate-y-1/2 z-10 w-11 h-11 rounded-full bg-slate-800/90 hover:bg-sky-600 text-white flex items-center justify-center transition shadow-xl border border-slate-700"
                title="Kita nuotrauka (►)"
              >
                <ChevronRight className="w-6 h-6" />
              </button>
            </>
          )}

          <img 
            src={gallery.photos[gallery.index]} 
            alt={`Nuotrauka ${gallery.index + 1}`} 
            className="max-w-full max-h-[88vh] object-contain rounded-xl shadow-2xl border border-slate-700" 
            onClick={(e) => e.stopPropagation()}
          />
        </div>
      )}
    </div>
  );
};
