import os
import sys
import tempfile
import site

# Set up logging to file early
log_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "run_log.txt")
def log(msg):
    try:
        with open(log_file, "a") as f:
            f.write(str(msg) + "\n")
    except Exception:
        pass
    print(msg)
    sys.stdout.flush()

# Add user site-packages to path (for packages installed with --user flag)
user_site = site.getusersitepackages()
if user_site and os.path.exists(user_site) and user_site not in sys.path:
    sys.path.insert(0, user_site)
    log_msg = f"Added user site-packages to path: {user_site}"
else:
    log_msg = f"User site-packages: {user_site}"

log("--- SCRIPT START ---")
log(f"Python: {sys.executable}")
log(log_msg)

def main():
    log("Checking NumPy version...")
    try:
        import numpy
        log(f"NumPy version: {numpy.__version__}")
        if numpy.__version__.startswith("2."):
            log("! WARNING: NumPy 2.x detected. This may cause issues with pandas/geopandas.")
    except ImportError:
        log("NumPy not found.")

    log("Importing major libraries (pandas, geopandas, mercantile)...")
    try:
        import pandas as pd
        import geopandas as gpd
        from shapely import geometry
        import mercantile
        log("Core imports successful.")
    except Exception as e:
        log(f"FATAL ERROR DURING IMPORT: {e}")
        import traceback
        log(traceback.format_exc())
        return
    
    # Try to import arcpy (optional - only needed for adding to ArcGIS Pro map)
    arcpy = None
    try:
        import arcpy
        log("arcpy imported successfully (ArcGIS Pro available).")
    except Exception as e:
        log(f"Note: arcpy not available (running outside ArcGIS Pro): {e}")

    # Configuration
    from datetime import datetime
    output_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
    os.makedirs(output_dir, exist_ok=True)
    
    # Create a timestamped run directory
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_output_dir = os.path.join(output_dir, f"run_{timestamp}")
    os.makedirs(run_output_dir, exist_ok=True)
    log(f"Output directory for this run: {run_output_dir}")

    # India Extent (approximate bounding box)
    INDIA_EXTENT = {"minx": 68.0, "miny": 6.0, "maxx": 97.0, "maxy": 37.0}

    log("Using manual extent for India...")
    minx, miny, maxx, maxy = INDIA_EXTENT["minx"], INDIA_EXTENT["miny"], INDIA_EXTENT["maxx"], INDIA_EXTENT["maxy"]
    aoi_shape = geometry.box(minx, miny, maxx, maxy)

    log("Generating QuadKeys...")
    quad_keys = [mercantile.quadkey(t) for t in mercantile.tiles(minx, miny, maxx, maxy, zooms=9)]
    log(f"Generated {len(quad_keys)} QuadKey(s): {quad_keys}")

    log("Loading Microsoft Building Dataset Index...")
    try:
        df_index = pd.read_csv("https://minedbuildings.z5.web.core.windows.net/global-buildings/dataset-links.csv", dtype=str)
        log(f"Index loaded. Total tiles in world: {len(df_index)}")
    except Exception as e:
        log(f"Error loading index: {e}")
        return

    # Filter to only India tiles
    log("Filtering to India region only...")
    region_col = None
    if "RegionName" in df_index.columns:
        region_col = "RegionName"
    elif "Location" in df_index.columns:
        region_col = "Location"
    
    if region_col:
        india_tiles = df_index[df_index[region_col].str.contains("India", case=False, na=False)]
        log(f"Found {len(india_tiles)} tiles in India region (out of {len(df_index)} total tiles)")
        # Get QuadKeys that are in India
        india_quadkeys = set(india_tiles["QuadKey"].unique())
        # Filter quad_keys to only those in India
        quad_keys = [qk for qk in quad_keys if qk in india_quadkeys]
        log(f"Filtered to {len(quad_keys)} QuadKeys in India region")
    else:
        log("Warning: 'RegionName' or 'Location' column not found in index. Will filter by geometry only.")

    # Processing - download and save each tile immediately (no merge, no temp files)
    log("=" * 60)
    log("INCREMENTAL DOWNLOAD MODE - Each tile saved immediately")
    log("=" * 60)
    
    total_buildings = 0
    successful_tiles = 0
    
    for i, qk in enumerate(quad_keys):
        log(f"[{i+1}/{len(quad_keys)}] Processing QuadKey: {qk}")
        rows = df_index[df_index["QuadKey"] == qk]
        if not rows.empty:
            # Double check it's India region
            if region_col:
                location = rows.iloc[0].get(region_col, "")
                if "India" not in str(location):
                    log(f"  Skipping - not India region ({region_col}: {location})")
                    continue
            
            url = rows.iloc[0]["Url"]
            log(f"  Downloading from: {url}")
            try:
                df_json = pd.read_json(url, lines=True)
                df_json["geometry"] = df_json["geometry"].apply(geometry.shape)
                gdf = gpd.GeoDataFrame(df_json, crs="EPSG:4326")
                # Use within for more precise filtering (only buildings inside India bbox)
                gdf = gdf[gdf.geometry.within(aoi_shape)]
                
                if not gdf.empty:
                    log(f"  Found {len(gdf)} buildings in India.")
                    # Save immediately - no waiting for merge
                    output_fn = os.path.join(run_output_dir, f"buildings_{qk}.geojson")
                    gdf.to_file(output_fn, driver="GeoJSON")
                    log(f"  ✓ Saved to: {output_fn}")
                    total_buildings += len(gdf)
                    successful_tiles += 1
                else:
                    log(f"  No buildings found within India extent for this tile.")
            except Exception as e:
                log(f"  ✗ Error processing {qk}: {e}")
                import traceback
                log(traceback.format_exc())
    
    log("=" * 60)
    log(f"DOWNLOAD COMPLETE")
    log(f"Successful tiles: {successful_tiles}/{len(quad_keys)}")
    log(f"Total buildings downloaded: {total_buildings}")
    log(f"Output directory: {run_output_dir}")
    log("=" * 60)
    
    # Optionally add all layers to ArcGIS Pro map
    if arcpy is not None and successful_tiles > 0:
        log("Attempting to add layers to ArcGIS Pro Map...")
        try:
            aprx = arcpy.mp.ArcGISProject("CURRENT")
            mv = aprx.activeView
            if mv:
                # Add all GeoJSON files to the map
                geojson_files = [f for f in os.listdir(run_output_dir) if f.endswith('.geojson')]
                for geojson_file in geojson_files:
                    file_path = os.path.join(run_output_dir, geojson_file)
                    mv.map.addDataFromPath(file_path)
                    log(f"  Added to map: {geojson_file}")
                log(f"Added {len(geojson_files)} layers to map.")
            else:
                log("No active map view found.")
        except Exception as e:
            log(f"Note: Could not add layers to ArcGIS Pro map: {e}")
    else:
        if successful_tiles > 0:
            log("Note: arcpy not available, skipping map addition.")
        else:
            log("Note: No tiles were successfully downloaded.")

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        log(f"CRITICAL ERROR: {e}")
        import traceback
        log(traceback.format_exc())
