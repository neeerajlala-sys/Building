"""
Download USA building footprints from Microsoft Global Buildings dataset
and save as GeoJSON files continuously in the BUILDING_USA/output folder.
Each tile is saved immediately as it's downloaded.
"""

import os
import pandas as pd
import geopandas as gpd
from shapely.geometry import shape
from datetime import datetime

def main():
    # Configuration
    location = 'United States'
    base_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "BUILDING_USA")
    
    # Create output folder with timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_dir = os.path.join(base_dir, "output", f"run_{timestamp}")
    os.makedirs(output_dir, exist_ok=True)
    
    print("=" * 60)
    print("USA Building Footprints Downloader")
    print("=" * 60)
    print(f"Downloading building footprints for {location}...")
    print(f"Output directory: {output_dir}")
    print("=" * 60)
    print()
    
    # Load dataset links
    print("Loading dataset index...")
    dataset_links = pd.read_csv("https://minedbuildings.z5.web.core.windows.net/global-buildings/dataset-links.csv")
    
    # Filter for USA - try multiple location name variations
    usa_links = None
    location_variations = ['United States', 'USA', 'US', 'United States of America']
    
    for loc_var in location_variations:
        usa_links = dataset_links[dataset_links.Location == loc_var]
        if len(usa_links) > 0:
            print(f"Found {len(usa_links)} tiles for location: {loc_var}")
            break
    
    # If exact match not found, try case-insensitive contains
    if usa_links is None or len(usa_links) == 0:
        usa_links = dataset_links[dataset_links.Location.str.contains('United States|USA|US', case=False, na=False)]
        print(f"Found {len(usa_links)} tiles using pattern matching")
    
    if len(usa_links) == 0:
        print(f"Error: No tiles found for location '{location}'")
        print("Available locations:", dataset_links.Location.unique()[:20])
        return
    
    print()
    print("=" * 60)
    print("INCREMENTAL DOWNLOAD MODE - Each tile saved immediately")
    print("=" * 60)
    print()
    
    total_buildings = 0
    successful_tiles = 0
    
    # Process each tile and save immediately
    for idx, (_, row) in enumerate(usa_links.iterrows(), 1):
        quad_key = row.QuadKey
        print(f"[{idx}/{len(usa_links)}] Processing QuadKey: {quad_key}")
        
        try:
            # Download and convert to GeoDataFrame
            print(f"  Downloading from: {row.Url}")
            df = pd.read_json(row.Url, lines=True)
            df['geometry'] = df['geometry'].apply(shape)
            gdf = gpd.GeoDataFrame(df, crs=4326)
            
            if not gdf.empty:
                # Save immediately - no waiting for merge
                output_file = os.path.join(output_dir, f"buildings_{quad_key}.geojson")
                gdf.to_file(output_file, driver="GeoJSON")
                print(f"  ✓ Saved {len(gdf)} buildings to: {output_file}")
                total_buildings += len(gdf)
                successful_tiles += 1
            else:
                print(f"  No buildings found in this tile.")
            
        except Exception as e:
            print(f"  ✗ Error processing {quad_key}: {e}")
            import traceback
            print(traceback.format_exc())
            continue
    
    print()
    print("=" * 60)
    print("DOWNLOAD COMPLETE")
    print("=" * 60)
    print(f"Successful tiles: {successful_tiles}/{len(usa_links)}")
    print(f"Total buildings downloaded: {total_buildings}")
    print(f"Output directory: {output_dir}")
    print("=" * 60)

if __name__ == "__main__":
    main()

