from app.api.routes import get_stats, get_auctions

def test():
    stats = get_stats()
    print("API STATS:")
    print("  Total:", stats["total_auctions"])
    print("  Whole properties:", stats["whole_properties"])
    print("  Fractional shares:", stats["fractional_shares"])
    print("  Geocoded locations:", stats["geocoded_locations"])
    print("  By property type:", stats["by_property_type"])

    auctions = get_auctions(hide_fractional=True, limit=5)
    print("\nAPI AUCTIONS (Filtered Whole Properties):", auctions["count"])
    for a in auctions["items"]:
        print(f"  - [{a['property_type']}] Nr. {a['auction_number']}: {a['current_price']} EUR | Coords: ({a['latitude']}, {a['longitude']})")

if __name__ == "__main__":
    test()
