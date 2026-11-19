export interface Auction {
  id: number;
  auction_id: string;
  auction_number: string;
  title: string;
  property_type: 'apartment' | 'house' | 'land' | 'commercial' | 'garage' | 'other';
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
}

export interface AuctionStats {
  total_auctions: number;
  whole_properties: number;
  fractional_shares: number;
  geocoded_locations: number;
  by_property_type: Record<string, number>;
}
