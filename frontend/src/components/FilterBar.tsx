import React from 'react';
import { Search, Filter, RefreshCw, Eye, EyeOff, Building2, Home, Trees, Store, Layers } from './Icons';

interface FilterBarProps {
  search: string;
  onSearchChange: (val: string) => void;
  propertyType: string;
  onPropertyTypeChange: (val: string) => void;
  dealType: 'all' | 'sale' | 'rent';
  onDealTypeChange: (val: 'all' | 'sale' | 'rent') => void;
  saleCount?: number;
  rentCount?: number;
  hideFractional: boolean;
  onToggleHideFractional: () => void;
  sortBy: string;
  onSortByChange: (val: string) => void;
  minScoreOnly: boolean;
  onToggleMinScoreOnly: () => void;
  totalCount: number;
  shownCount: number;
  isRefreshing: boolean;
  onRefresh: () => void;
}

export const FilterBar: React.FC<FilterBarProps> = ({
  search,
  onSearchChange,
  propertyType,
  onPropertyTypeChange,
  dealType,
  onDealTypeChange,
  saleCount,
  rentCount,
  hideFractional,
  onToggleHideFractional,
  sortBy,
  onSortByChange,
  minScoreOnly,
  onToggleMinScoreOnly,
  totalCount,
  shownCount,
  isRefreshing,
  onRefresh,
}) => {
  const categories = [
    { id: 'all', label: 'Visi', icon: Layers },
    { id: 'apartment', label: 'Butai', icon: Building2 },
    { id: 'house', label: 'Namai', icon: Home },
    { id: 'land', label: 'Sklypai', icon: Trees },
    { id: 'commercial', label: 'Komercinis', icon: Store },
  ];

  return (
    <div className="bg-slate-900/95 backdrop-blur-md border-b border-slate-800 p-3 flex flex-col gap-2.5 z-20 shadow-md">
      {/* Top row: Search, Fraction Toggle, Refresh */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        {/* Search Input */}
        <div className="relative flex-1 min-w-[200px]">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="Ieškoti pagal adresą, savivaldybę, numerį..."
            className="w-full pl-9 pr-3 py-2 bg-slate-800/90 border border-slate-700/80 rounded-xl text-sm text-slate-100 placeholder-slate-400 focus:outline-none focus:border-sky-500 focus:ring-1 focus:ring-sky-500 transition-colors"
          />
        </div>

        {/* Smart Fraction Filter Toggle */}
        <button
          onClick={onToggleHideFractional}
          className={`flex items-center gap-2 px-3.5 py-2 rounded-xl text-xs font-semibold border transition-all shadow-sm ${
            hideFractional
              ? 'bg-sky-500/15 border-sky-500/40 text-sky-300 hover:bg-sky-500/25'
              : 'bg-slate-800 border-slate-700 text-slate-300 hover:bg-slate-750'
          }`}
          title="Filtruoja dalis (pvz. 1/2, 1/4 buto) ir rodo tik pilnus objektus"
        >
          {hideFractional ? <EyeOff className="w-4 h-4 text-sky-400" /> : <Eye className="w-4 h-4 text-slate-400" />}
          <span>Slėpti dalis (1/2 ir kt.)</span>
          <span className={`w-2 h-2 rounded-full ${hideFractional ? 'bg-sky-400 animate-pulse' : 'bg-slate-500'}`} />
        </button>

        {/* Top Rated Filter Toggle */}
        <button
          onClick={onToggleMinScoreOnly}
          className={`flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold border transition-all shadow-sm ${
            minScoreOnly
              ? 'bg-emerald-500/20 border-emerald-500/50 text-emerald-300 hover:bg-emerald-500/30'
              : 'bg-slate-800 border-slate-700 text-slate-300 hover:bg-slate-750'
          }`}
          title="Rodyti tik aukšto įvertinimo objektus (70+ balų)"
        >
          <span>⭐ 70+</span>
        </button>

        {/* Sort Select */}
        <select
          value={sortBy}
          onChange={(e) => onSortByChange(e.target.value)}
          className="bg-slate-800 border border-slate-700 rounded-xl px-3 py-2 text-xs font-medium text-slate-200 focus:outline-none focus:border-sky-500 cursor-pointer"
        >
          <option value="score_desc">⭐ Geriausias įvertinimas</option>
          <option value="end_asc">⏳ Baigiasi greičiausiai</option>
          <option value="price_asc">💶 Kaina: nuo mažiausios</option>
          <option value="price_desc">💶 Kaina: nuo didžiausios</option>
          <option value="newest">✨ Naujausi</option>
        </select>

        {/* Sync/Refresh button */}
        <button
          onClick={onRefresh}
          disabled={isRefreshing}
          className="flex items-center gap-1.5 px-3 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs font-medium text-slate-200 transition-colors disabled:opacity-50"
          title="Atnaujinti duomenis iš evarzytynes.lt"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${isRefreshing ? 'animate-spin text-sky-400' : 'text-slate-400'}`} />
          <span className="hidden sm:inline">Atnaujinti</span>
        </button>
      </div>

      {/* Bottom row: Deal Type (Pardavimas/Nuoma), Category Pills & Counter */}
      <div className="flex items-center justify-between gap-2 overflow-x-auto pb-0.5 no-scrollbar">
        <div className="flex items-center gap-2">
          {/* Deal Type Segmented Toggle */}
          <div className="flex items-center bg-slate-800/90 p-0.5 rounded-lg border border-slate-700/70 flex-shrink-0">
            <button
              onClick={() => onDealTypeChange('sale')}
              className={`px-2.5 py-1 rounded-md text-xs font-semibold transition-all whitespace-nowrap ${
                dealType === 'sale'
                  ? 'bg-emerald-600 text-white shadow'
                  : 'text-slate-300 hover:text-white'
              }`}
            >
              Pardavimas{saleCount !== undefined ? ` (${saleCount})` : ''}
            </button>
            <button
              onClick={() => onDealTypeChange('rent')}
              className={`px-2.5 py-1 rounded-md text-xs font-semibold transition-all whitespace-nowrap ${
                dealType === 'rent'
                  ? 'bg-cyan-600 text-white shadow'
                  : 'text-slate-300 hover:text-white'
              }`}
            >
              Nuoma{rentCount !== undefined ? ` (${rentCount})` : ''}
            </button>
            <button
              onClick={() => onDealTypeChange('all')}
              className={`px-2.5 py-1 rounded-md text-xs font-semibold transition-all whitespace-nowrap ${
                dealType === 'all'
                  ? 'bg-slate-600 text-white shadow'
                  : 'text-slate-400 hover:text-white'
              }`}
            >
              Visi
            </button>
          </div>

          <div className="h-5 w-px bg-slate-700/80 flex-shrink-0" />

          <div className="flex items-center gap-1.5">
          {categories.map((cat) => {
            const Icon = cat.icon;
            const isActive = propertyType === cat.id;
            return (
              <button
                key={cat.id}
                onClick={() => onPropertyTypeChange(cat.id)}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition-all whitespace-nowrap ${
                  isActive
                    ? 'bg-sky-600 text-white shadow-md shadow-sky-600/30'
                    : 'bg-slate-800/70 text-slate-300 hover:bg-slate-800 hover:text-white border border-slate-700/50'
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                <span>{cat.label}</span>
              </button>
            );
          })}
          </div>
        </div>

        <div className="text-xs text-slate-400 whitespace-nowrap flex-shrink-0">
          Rodoma <span className="text-sky-400 font-semibold">{shownCount}</span> iš {totalCount}
        </div>
      </div>
    </div>
  );
};
