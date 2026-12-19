import React from 'react';
import { Auction } from '../types';
import { ExternalLink, MapPin, Calendar, Clock, Building2, Home, Trees, Store, AlertTriangle, CheckCircle2 } from './Icons';

interface AuctionCardProps {
  auction: Auction;
  isSelected?: boolean;
  onSelect: (auction: Auction) => void;
  onPhotoClick?: (photoUrl: string) => void;
}

export const AuctionCard: React.FC<AuctionCardProps> = ({
  auction,
  isSelected,
  onSelect,
  onPhotoClick
}) => {
  const getIcon = () => {
    switch (auction.property_type) {
      case 'apartment': return <Building2 className="w-4 h-4 text-sky-400" />;
      case 'house': return <Home className="w-4 h-4 text-emerald-400" />;
      case 'land': return <Trees className="w-4 h-4 text-amber-400" />;
      case 'commercial': return <Store className="w-4 h-4 text-purple-400" />;
      default: return <Building2 className="w-4 h-4 text-slate-400" />;
    }
  };

  const getCategoryLabel = () => {
    switch (auction.property_type) {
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

  const photo = auction.photos && auction.photos.length > 0 
    ? auction.photos[0] 
    : 'https://images.unsplash.com/photo-1560518883-ce09059eeffa?auto=format&fit=crop&w=400&q=80';

  return (
    <div 
      onClick={() => onSelect(auction)}
      className={`group relative flex flex-col bg-slate-800/90 hover:bg-slate-800 border transition-all duration-200 rounded-xl overflow-hidden cursor-pointer shadow-lg hover:shadow-sky-500/10 ${
        isSelected ? 'border-sky-500 ring-2 ring-sky-500/50 bg-slate-800' : 'border-slate-700/60 hover:border-slate-600'
      }`}
    >
      {/* Top Banner / Image */}
      <div className="relative h-44 w-full bg-slate-950 overflow-hidden">
        <img 
          src={photo} 
          alt={auction.title}
          onClick={(e) => {
            if (onPhotoClick && auction.photos?.length) {
              e.stopPropagation();
              onPhotoClick(photo);
            }
          }}
          className="w-full h-full object-cover transition-transform duration-300 group-hover:scale-105"
          loading="lazy"
        />
        <div className="absolute inset-0 bg-gradient-to-t from-slate-900 via-transparent to-transparent opacity-80" />
        
        {/* Category & Deal Type Pills */}
        <div className="absolute top-2.5 left-2.5 flex items-center gap-1.5 flex-wrap max-w-[65%]">
          <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-slate-900/85 backdrop-blur-md border border-slate-700/60 shadow">
            {getIcon()}
            <span>{getCategoryLabel()}</span>
          </div>
          {auction.deal_type === 'rent' ? (
            <span className="px-2 py-0.5 rounded-full text-[11px] font-bold bg-cyan-500/25 text-cyan-200 border border-cyan-400/50 backdrop-blur-md shadow">
              Nuoma
            </span>
          ) : (
            <span className="px-2 py-0.5 rounded-full text-[11px] font-semibold bg-slate-900/80 text-slate-200 border border-slate-600/60 backdrop-blur-md shadow">
              Pardavimas
            </span>
          )}
        </div>

        {/* Fractional or Whole Badge + Score */}
        <div className="absolute top-2.5 right-2.5 flex flex-col items-end gap-1.5">
          {auction.deal_score !== undefined && (
            <span className={`px-2 py-0.5 rounded-full text-[11px] font-bold border backdrop-blur-md shadow ${
              auction.deal_score >= 80
                ? 'bg-emerald-500/25 text-emerald-200 border-emerald-400/50'
                : auction.deal_score >= 65
                ? 'bg-sky-500/25 text-sky-200 border-sky-400/50'
                : auction.deal_score >= 50
                ? 'bg-amber-500/25 text-amber-200 border-amber-400/50'
                : 'bg-slate-800/80 text-slate-300 border-slate-600'
            }`}>
              ⭐ {auction.deal_score}/100
            </span>
          )}
          {auction.is_fractional ? (
            <span className="flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-medium bg-amber-500/20 text-amber-300 border border-amber-500/40 backdrop-blur-md">
              <AlertTriangle className="w-3.5 h-3.5" />
              {auction.share_description || 'Dalis'}
            </span>
          ) : (
            <span className="flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-medium bg-emerald-500/20 text-emerald-300 border border-emerald-500/40 backdrop-blur-md">
              <CheckCircle2 className="w-3 h-3" />
              Visa nuosavybė
            </span>
          )}
        </div>

        {/* Price on Image Bottom */}
        <div className="absolute bottom-2.5 left-3 right-3 flex items-baseline justify-between">
          <div>
            <div className="text-xl font-bold tracking-tight text-white drop-shadow flex items-baseline gap-1.5">
              <span>{formatPrice(auction.current_price)}</span>
              {auction.deal_type === 'rent' && (
                <span className="text-xs font-medium text-cyan-300">(nuoma)</span>
              )}
            </div>
            {auction.starting_price && auction.starting_price !== auction.current_price && (
              <div className="text-xs text-slate-300 line-through">
                Pradinė: {formatPrice(auction.starting_price)}
              </div>
            )}
          </div>

          {auction.auction_number && (
            <span className="text-xs font-mono px-2 py-0.5 rounded bg-slate-900/80 text-slate-300 border border-slate-700">
              Nr. {auction.auction_number}
            </span>
          )}
        </div>
      </div>

      {/* Content */}
      <div className="p-3.5 flex flex-col flex-grow justify-between gap-2.5">
        <div>
          <h3 className="font-semibold text-sm text-slate-100 line-clamp-2 leading-snug group-hover:text-sky-400 transition-colors">
            {auction.title}
          </h3>

          <div className="mt-2 flex items-start gap-1.5 text-xs text-slate-400">
            <MapPin className="w-3.5 h-3.5 flex-shrink-0 text-sky-400/80 mt-0.5" />
            <span className="line-clamp-1">{auction.address_raw || auction.municipality || 'Lietuva'}</span>
          </div>
        </div>

        {/* Footer Meta */}
        <div className="pt-2 border-t border-slate-700/50 flex items-center justify-between text-xs text-slate-400">
          <div className="flex items-center gap-1.5">
            <Clock className="w-3.5 h-3.5 text-slate-400" />
            <span>Pabaiga: {auction.auction_end ? auction.auction_end.split(' ')[0] : 'Nenurodyta'}</span>
          </div>

          <a 
            href={auction.direct_url} 
            target="_blank" 
            rel="noopener noreferrer"
            onClick={(e) => e.stopPropagation()}
            className="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-sky-600/20 hover:bg-sky-600 text-sky-400 hover:text-white transition-all text-xs font-medium"
          >
            <span>Varžytynės</span>
            <ExternalLink className="w-3 h-3" />
          </a>
        </div>
      </div>
    </div>
  );
};
