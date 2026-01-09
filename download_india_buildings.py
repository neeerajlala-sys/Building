"""
Download India building footprints from Microsoft Global Buildings dataset
and save as GeoJSON in the output folder.
"""

import os
import pandas as pd
import geopandas as gpd
from shapely.geometry import shape

def main():
    # Configuration
    location = 'India'
    output_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
    os.makedirs(output_dir, exist_ok=True)
    output_file = os.path.join(output_dir, "buildings_india.geojson")
    
    print(f"Downloading building footprints for {location}...")
    print(f"Output will be saved to: {output_file}")
    
    # Load dataset links
    print("Loading dataset index...")
    dataset_links = pd.read_csv("https://minedbuildings.z5.web.core.windows.net/global-buildings/dataset-links.csv")
    
    # Filter for India
    india_links = dataset_links[dataset_links.Location == location]
    print(f"Found {len(india_links)} tiles for {location}")
    
    if len(india_links) == 0:
        print(f"Error: No tiles found for location '{location}'")
        print("Available locations:", dataset_links.Location.unique()[:20])
        return
    
    # Combine all buildings into one GeoDataFrame
    all_buildings = gpd.GeoDataFrame()
    
    for idx, (_, row) in enumerate(india_links.iterrows(), 1):
        print(f"[{idx}/{len(india_links)}] Processing QuadKey: {row.QuadKey}")
        try:
            # Download and convert to GeoDataFrame
            df = pd.read_json(row.Url, lines=True)
            df['geometry'] = df['geometry'].apply(shape)
            gdf = gpd.GeoDataFrame(df, crs=4326)
            
            # Append to combined dataset
            all_buildings = pd.concat([all_buildings, gdf], ignore_index=True)
            print(f"  Added {len(gdf)} buildings (Total: {len(all_buildings)})")
            
        except Exception as e:
            print(f"  Error processing {row.QuadKey}: {e}")
            continue
    
    # Save combined GeoJSON
    if not all_buildings.empty:
        print(f"\nSaving {len(all_buildings)} buildings to {output_file}...")
        all_buildings.to_file(output_file, driver="GeoJSON")
        print(f"✓ Successfully saved {len(all_buildings)} buildings to {output_file}")
    else:
        print("No buildings found!")

if __name__ == "__main__":
    main()

