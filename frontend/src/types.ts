export interface Auction {
  id: number;
  auction_id: string;
  auction_number: string;
  title: string;
  property_type: 'apartment' | 'house' | 'land' | 'commercial' | 'garage' | 'other';
  deal_type?: 'sale' | 'rent';
  is_fractional: number;
  share_description: string;
  current_price: number | null;
  starting_price: number | null;
  currency: string;
  municipality: string;
  address_raw: string;
  address_formatted: string;
  latitude: number | null;
  longitude: number | null;
  auction_start: string | null;
  auction_end: string | null;
  organizer_name: string;
  organizer_type: string;
  status: string;
  direct_url: string;
  photos: string[];
  photos_synced?: number;
  deal_score?: number;
  score_label?: string;
  score_reasons?: string[];
  area_value?: number | null;
  area_unit?: string | null;
  price_per_unit?: number | null;
  area_benchmark?: number | null;
  price_vs_area_pct?: number | null;
}

export interface AuctionStats {
  total_auctions: number;
  whole_properties: number;
  fractional_shares: number;
  geocoded_locations: number;
  sale_count?: number;
  rent_count?: number;
  by_property_type: Record<string, number>;
}
