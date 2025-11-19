"""
hydrology_workflow.py

Implements the ArcGIS Pro Hydrologic Analysis workflow:
1. Fill sinks
2. Optional: identify sinks
3. Flow direction
4. Flow accumulation
5. Define stream raster via threshold (Con)
6. Stream order (Strahler or Shreve)
7. Flow length
8. Watershed delineation from pour points (optional)
9. Convert stream raster to polyline (optional)

Requirements:
- ArcGIS Pro (ArcPy)
- Spatial Analyst extension checked out
- Input DEM (raster)
"""

import arcpy
from arcpy import env
from arcpy.sa import *

import os
import sys

# ---------- USER PARAMETERS ----------
dem = r"C:\data\input\dem.tif"            # path to input DEM raster
workspace = r"C:\data\hydro_workspace"    # workspace for outputs
threshold = 100                            # flow-accumulation cell count threshold to define stream
pour_points = None                         # Optional: path to pour points feature class (set to None to skip watershed step)
stream_order_method = "STRAHLER"           # "STRAHLER" or "SHREVE"
snap_distance = 30                         # meters (if snapping pour points)
cell_size = None                           # optionally set processing cell size (None to use DEM)
# -------------------------------------

arcpy.env.overwriteOutput = True
env.workspace = workspace
if not os.path.exists(workspace):
    os.makedirs(workspace)

# Output file names
filled_dem = os.path.join(workspace, "dem_filled.tif")
sink_raster = os.path.join(workspace, "dem_sinks.tif")
flow_dir = os.path.join(workspace, "flow_direction.tif")
flow_acc = os.path.join(workspace, "flow_accumulation.tif")
streams_raster = os.path.join(workspace, "streams_binary.tif")
stream_order_raster = os.path.join(workspace, "stream_order.tif")
flow_length_raster = os.path.join(workspace, "flow_length.tif")
watersheds_raster = os.path.join(workspace, "watersheds.tif")
streams_poly = os.path.join(workspace, "streams_poly.shp")

try:
    # Check out Spatial Analyst extension
    arcpy.CheckOutExtension("Spatial")

    # Optionally set processing cell size
    if cell_size:
        arcpy.env.cellSize = cell_size

    print("1) Filling sinks in DEM...")
    filled = Fill(dem)
    filled.save(filled_dem)
    print("  -> filled DEM saved to:", filled_dem)

    # Identify sinks (optional step)
    print("2) Identifying sinks (optional)...")
    sinks = Sink(filled)
    sinks.save(sink_raster)
    print("  -> sink raster saved to:", sink_raster)

    # Flow direction
    print("3) Calculating flow direction...")
    fdir = FlowDirection(filled, force_flow="NORMAL")  # NORMAL is typical; FORCE might be an option depending on version
    fdir.save(flow_dir)
    print("  -> flow direction raster saved to:", flow_dir)

    # Flow accumulation
    print("4) Calculating flow accumulation...")
    facc = FlowAccumulation(fdir)
    facc.save(flow_acc)
    print("  -> flow accumulation raster saved to:", flow_acc)

    # Define streams using threshold with Con
    print(f"5) Defining stream raster with threshold >= {threshold}...")
    streams = Con(facc >= threshold, 1)
    streams.save(streams_raster)
    print("  -> binary stream raster saved to:", streams_raster)

    # Stream order (Strahler or Shreve)
    print(f"6) Calculating stream order ({stream_order_method})...")
    sorder = StreamOrder(streams, fdir, method=stream_order_method)
    sorder.save(stream_order_raster)
    print("  -> stream order raster saved to:", stream_order_raster)

    # Flow length (downslope)
    print("7) Calculating flow length (downslope)...")
    flen = FlowLength(fdir, "DOWNSTREAM")
    flen.save(flow_length_raster)
    print("  -> flow length raster saved to:", flow_length_raster)

    # Optional: watershed delineation from pour points
    if pour_points:
        print("8) Delineating watersheds from pour points...")

        # Snap pour points to highest accumulation cell within snap_distance (optional)
        snapped_pp = os.path.join(workspace, "pour_points_snapped.shp")
        snapToRaster = flow_acc  # we snap to highest accumulation raster
        arcpy.SnapPourPoint_edit(pour_points, snapToRaster, snap_distance)
        # The tool above edits input in-place; if you want to write copy, use CopyFeatures first.

        # Compute watershed using snapped pour points and the flow direction raster
        ws = Watershed(fdir, pour_points)
        ws.save(watersheds_raster)
        print("  -> watersheds raster saved to:", watersheds_raster)
    else:
        print("8) Skipping watershed delineation (no pour_points provided).")

    # Convert stream raster to polyline for vector output
    print("9) Converting stream raster to polyline...")
    # RasterToPolyline requires an integer raster; our streams raster is 0/1 (1 for stream)
    arcpy.RasterToPolyline_conversion(in_raster=streams_raster,
                                     out_polyline=streams_poly,
                                     background_value="NO_SIMPLIFY",
                                     field="VALUE")
    print("  -> stream polyline saved to:", streams_poly)

    print("\nHydrologic workflow completed successfully.")

except arcpy.ExecuteError:
    print("ArcPy execution error:")
    print(arcpy.GetMessages(2))
    sys.exit(1)

except Exception as ex:
    print("General error:")
    print(str(ex))
    sys.exit(2)

finally:
    # Release Spatial Analyst extension
    try:
        arcpy.CheckInExtension("Spatial")
    except:
        pass
