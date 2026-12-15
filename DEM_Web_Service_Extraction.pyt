# -*- coding: utf-8 -*-

import arcpy
import os
import math
import time
import requests
import tempfile


# --------------------------------------------------
# Retrieve Area of Interest
# --------------------------------------------------

def get_aoi_extent(aoi, target_sr):

    desc = arcpy.Describe(aoi)
    source_sr = desc.spatialReference

    if source_sr.name == "Unknown":
        raise ValueError("AOI coordinate system is undefined.")

    extents = []

    with arcpy.da.SearchCursor(aoi, ["SHAPE@"]) as cursor:

        for (geometry,) in cursor:

            if geometry is None:
                continue

            if source_sr.factoryCode != target_sr.factoryCode:

                transformations = arcpy.ListTransformations(
                    source_sr,
                    target_sr,
                    geometry.extent
                )

                if transformations:
                    geometry = geometry.projectAs(
                        target_sr,
                        transformations[0]
                    )
                else:
                    geometry = geometry.projectAs(target_sr)

            extents.append(geometry.extent)

    if not extents:
        raise ValueError("AOI contains no valid features.")

    return (
        min(e.XMin for e in extents),
        min(e.YMin for e in extents),
        max(e.XMax for e in extents),
        max(e.YMax for e in extents)
    )


# --------------------------------------------------
# Align Extraction Extent
# --------------------------------------------------

def align_extent(bounds, cell_size):

    xmin, ymin, xmax, ymax = bounds

    xmin = math.floor(xmin / cell_size) * cell_size
    ymin = math.floor(ymin / cell_size) * cell_size

    xmax = math.ceil(xmax / cell_size) * cell_size
    ymax = math.ceil(ymax / cell_size) * cell_size

    return xmin, ymin, xmax, ymax


# --------------------------------------------------
# Generate Extraction Tiles
# --------------------------------------------------

def generate_tiles(bounds, cell_size, max_tile_pixels):

    xmin, ymin, xmax, ymax = align_extent(
        bounds, cell_size
    )

    width = xmax - xmin
    height = ymax - ymin

    tile_size = max_tile_pixels * cell_size

    columns = math.ceil(width / tile_size)
    rows = math.ceil(height / tile_size)

    tiles = []

    for row in range(rows):
        for col in range(columns):

            x1 = xmin + (col * tile_size)
            y1 = ymin + (row * tile_size)

            x2 = min(x1 + tile_size, xmax)
            y2 = min(y1 + tile_size, ymax)

            tiles.append((x1, y1, x2, y2))

    return tiles


# --------------------------------------------------
# Raster Extraction and Automatic Recovery
# --------------------------------------------------

def extract_tile(service, tile, tile_output, cell_size, sr,
                 max_retries=3):

    xmin, ymin, xmax, ymax = tile

    columns = round((xmax - xmin) / cell_size)
    rows = round((ymax - ymin) / cell_size)

    url = service.rstrip("/") + "/exportImage"

    params = {
        "bbox": ",".join(str(c) for c in tile),
        "bboxSR": sr.factoryCode,
        "imageSR": sr.factoryCode,
        "size": f"{columns},{rows}",
        "format": "tiff",
        "pixelType": "F32",
        "renderingRule": '{"rasterFunction":"None"}',
        "f": "image"
    }

    if arcpy.Exists(tile_output) or os.path.exists(tile_output):
        raise FileExistsError(tile_output)

    for attempt in range(max_retries + 1):

        try:

            response = requests.get(
                url,
                params=params,
                timeout=(10, 60)
            )

            response.raise_for_status()

        except requests.exceptions.RequestException as exc:

            status = (
                exc.response.status_code
                if exc.response is not None else None
            )

            retryable = (
                isinstance(exc, (
                    requests.exceptions.Timeout,
                    requests.exceptions.ConnectionError
                ))
                or status in (408, 429, 500, 502, 503, 504)
            )

            if not retryable:
                arcpy.AddError(str(exc))
                raise

            if attempt == max_retries:
                arcpy.AddError(
                    "FAIL: Unable to recover image service."
                )
                arcpy.AddError(
                    "Extraction suspended. Completed tiles preserved."
                )
                raise

            delay = 5 * (2 ** attempt)

            arcpy.AddWarning(str(exc))
            arcpy.AddWarning("Image service request interrupted.")
            arcpy.AddWarning(
                "Stand by while attempting to reconnect..."
            )

            arcpy.AddMessage(
                f"Reconnect attempt {attempt + 1} "
                f"of {max_retries} in {delay} seconds..."
            )

            time.sleep(delay)
            continue

        if response.content[:4] not in (
            b"II*\x00", b"MM\x00*"
        ):
            arcpy.AddError("Server did not return a valid TIFF.")
            raise RuntimeError(response.text[:500])

        with open(tile_output, "xb") as file:
            file.write(response.content)

        if attempt > 0:
            arcpy.AddMessage(
                "SUCCESS: Image service request recovered."
            )
            arcpy.AddMessage(
                "Resuming normal extraction operations..."
            )

        return tile_output

# --------------------------------------------------
# Raster Validation
# --------------------------------------------------

def validate_tile(tile_output, tile, cell_size, sr):

    if not arcpy.Exists(tile_output):
        return False

    raster = arcpy.Raster(tile_output)

    x1, y1, x2, y2 = tile

    expected_width = round((x2 - x1) / cell_size)
    expected_height = round((y2 - y1) / cell_size)

    actual_extent = (
        raster.extent.XMin,
        raster.extent.YMin,
        raster.extent.XMax,
        raster.extent.YMax
    )

    extent_valid = all(
        math.isclose(
            actual,
            expected,
            rel_tol=0,
            abs_tol=cell_size * 0.000001
        )
        for actual, expected in zip(actual_extent, tile)
    )

    return (
        raster.width == expected_width
        and raster.height == expected_height
        and math.isclose(raster.meanCellWidth, cell_size)
        and math.isclose(raster.meanCellHeight, cell_size)
        and raster.spatialReference.factoryCode == sr.factoryCode
        and sr.factoryCode > 0
        and raster.pixelType == "F32"
        and raster.bandCount == 1
        and extent_valid
    )


# --------------------------------------------------
# Automated Batch Extraction
# --------------------------------------------------

def extract_batch(service, tiles, tile_folder, cell_size, sr):

    os.makedirs(tile_folder, exist_ok=True)

    extracted_rasters = []
    total = len(tiles)

    for i, tile in enumerate(tiles, start=1):

        tile_output = os.path.join(
            tile_folder,
            f"DEM_Tile_{i:03d}.tif"
        )

        arcpy.AddMessage(
            f"Extracting tile {i} of {total}..."
        )

        result = extract_tile(
            service,
            tile,
            tile_output,
            cell_size,
            sr
        )

        if not validate_tile(result, tile, cell_size, sr):

            arcpy.AddError(
                f"Tile {i} failed raster validation."
            )

            raise RuntimeError(
                "Extraction terminated. Mosaicking cancelled."
            )

        extracted_rasters.append(result)

        arcpy.AddMessage(
            f"Tile {i} extracted and validated."
        )

    arcpy.AddMessage("All tiles successfully extracted.")

    return extracted_rasters

class Toolbox:
    def __init__(self):
        """Define the Python toolbox."""

        self.label = "DEM Web Service Extraction"
        self.alias = "dem_extraction"

        self.tools = [DEMExtraction]


class DEMExtraction:
    def __init__(self):
        """Define the DEM extraction tool."""

        self.label = "Automated DEM Extraction"

        self.description = (
            "Extracts elevation data from a remote image service "
            "using automated tiling, error recovery, "
            "raster validation, and mosaicking."
        )

    def getParameterInfo(self):
        """Define the tool parameters."""

        param0 = arcpy.Parameter(
            displayName="DEM Image Service URL",
            name="service_url",
            datatype="GPString",
            parameterType="Required",
            direction="Input"
        )

        param1 = arcpy.Parameter(
            displayName="Area of Interest",
            name="aoi",
            datatype="GPFeatureRecordSetLayer",
            parameterType="Required",
            direction="Input"
        )

        param1.filter.list = ["Polygon"]

        param2 = arcpy.Parameter(
            displayName="Output Coordinate System",
            name="output_sr",
            datatype="GPSpatialReference",
            parameterType="Required",
            direction="Input"
        )

        param3 = arcpy.Parameter(
            displayName="Cell Size (Meters)",
            name="cell_size",
            datatype="GPDouble",
            parameterType="Required",
            direction="Input"
        )

        param3.value = 1

        param4 = arcpy.Parameter(
            displayName="Maximum Tile Dimension (Pixels)",
            name="max_tile_pixels",
            datatype="GPLong",
            parameterType="Required",
            direction="Input"
        )

        param4.value = 2048

        param5 = arcpy.Parameter(
            displayName="Output DEM",
            name="output_dem",
            datatype="DERasterDataset",
            parameterType="Required",
            direction="Output"
        )

        param6 = arcpy.Parameter(
            displayName="Extracted Tiles Folder",
            name="tile_folder",
            datatype="DEFolder",
            parameterType="Required",
            direction="Input"
        )

        return [
            param0,
            param1,
            param2,
            param3,
            param4,
            param5,
            param6
        ]

    def isLicensed(self):
        """Set whether the tool is licensed to execute."""
        return True

    def updateParameters(self, parameters):
        """Modify the values and properties of parameters before internal
        validation is performed.  This method is called whenever a parameter
        has been changed."""
        return

    def updateMessages(self, parameters):

        final_dem = parameters[5].valueAsText

        if final_dem:
            if os.path.exists(final_dem) or arcpy.Exists(final_dem):
                parameters[5].setErrorMessage(
                    "Output DEM already exists. "
                    "Choose a different output filename."
                )

        return

    def execute(self, parameters, messages):
        """Execute the DEM extraction workflow."""

        # Retrieve user parameters
        service = parameters[0].valueAsText
        aoi = parameters[1].valueAsText
        sr = parameters[2].value
        cell_size = float(parameters[3].valueAsText)
        max_tile_pixels = int(parameters[4].valueAsText)
        final_dem = parameters[5].valueAsText
        tile_folder = parameters[6].valueAsText

        output_folder = os.path.dirname(final_dem)
        output_name = os.path.basename(final_dem)

        # Validate user inputs
        if cell_size <= 0:
            raise ValueError("Cell size must be greater than zero.")

        if max_tile_pixels <= 0:
            raise ValueError("Tile dimension must be greater than zero.")

        if sr.type != "Projected" or sr.factoryCode <= 0:
            raise ValueError("Select a registered projected coordinate system.")

        if not math.isclose(sr.metersPerUnit, 1.0):
            raise ValueError("Coordinate system must use meters.")

        if not final_dem.lower().endswith(".tif"):
            raise ValueError("Output DEM must be a GeoTIFF (.tif).")

        if arcpy.Exists(final_dem):
            raise ValueError("Output DEM already exists.")

        # Configure processing environment
        with arcpy.EnvManager(
            overwriteOutput=False,
            cellSize=cell_size,
            outputCoordinateSystem=sr,
            extent=None,
            snapRaster=None
        ):

            # Determine extraction extent
            arcpy.AddMessage("Determining area of interest...")

            bounds = get_aoi_extent(aoi, sr)

            # Generate extraction tiles
            tiles = generate_tiles(
                bounds,
                cell_size,
                max_tile_pixels
            )

            arcpy.AddMessage(f"Generated {len(tiles)} extraction tiles.")

            # Create a unique extraction folder for this run
            tile_folder = tempfile.mkdtemp(
                prefix=time.strftime("Run_%Y%m%d_%H%M%S_"),
                dir=tile_folder
            )

            arcpy.AddMessage(f"Extraction folder: {tile_folder}")

            # Extract and validate raster tiles
            arcpy.AddMessage("Using direct REST image extraction...")

            tile_rasters = extract_batch(
                service,
                tiles,
                tile_folder,
                cell_size,
                sr
            )

            # Prevent incomplete mosaics
            if len(tile_rasters) != len(tiles):
                raise RuntimeError(
                    "Incomplete extraction. Mosaicking cancelled."
                )

            # Mosaic extracted rasters
            arcpy.AddMessage("Beginning DEM mosaicking...")

            arcpy.management.MosaicToNewRaster(
                input_rasters=tile_rasters,
                output_location=output_folder,
                raster_dataset_name_with_extension=output_name,
                coordinate_system_for_the_raster=sr,
                pixel_type="32_BIT_FLOAT",
                cellsize=cell_size,
                number_of_bands=1,
                mosaic_method="FIRST"
            )

            # Validate final DEM
            if not validate_tile(
                final_dem,
                align_extent(bounds, cell_size),
                cell_size,
                sr
            ):
                raise RuntimeError("Final DEM failed validation.")

            raster = arcpy.Raster(final_dem)

            arcpy.AddMessage("DEM successfully extracted and mosaicked.")
            arcpy.AddMessage(f"Columns: {raster.width}")
            arcpy.AddMessage(f"Rows: {raster.height}")
            arcpy.AddMessage(f"Total cells: {raster.width * raster.height:,}")
            arcpy.AddMessage(f"Output: {final_dem}")

            parameters[5].value = final_dem

        return

    def postExecute(self, parameters):
        """This method takes place after outputs are processed and
        added to the display."""
        return
