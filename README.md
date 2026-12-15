# Automated DEM Extraction

**Python toolbox for ArcGIS Pro** | Version 1.0 · December 2026  
Developed by John Lyman — JL Cartographic

<img width="657" height="660" alt="Example_Output" src="https://github.com/user-attachments/assets/77e2c714-61ec-4300-98e8-ef210980bb6f" />


## Overview

I built this tool to simplify the process of acquiring digital elevation models (DEMs) for GIS projects. Downloading elevation data for a large study area can involve making multiple requests, keeping track of individual rasters, projecting them, and mosaicking them into one dataset. Image services also limit the size of individual requests.

The toolbox automates this process. Enter an elevation service URL, draw or select an area of interest (AOI), choose an output coordinate system and cell size, and run the tool. It handles tiling, downloading, error recovery, raster validation, and mosaicking.

The USGS 3DEP service provides a starting point for elevation extraction across the United States. The toolbox is not tied to USGS and can also work with compatible regional elevation services. Potential applications include terrain analysis, cartography, natural resource mapping, and hydrologic modeling.

## Features

- Draw an AOI directly in ArcGIS Pro or use an existing polygon layer.
- Request elevation data from compatible ArcGIS REST ImageServers.
- Select an output projection independently of the source projection.
- Set the output cell size and maximum tile dimensions.
- Automatically generate an aligned extraction grid and download each tile.
- Retry temporary HTTP failures without restarting the entire extraction.
- Validate individual tiles and the final single-band, 32-bit floating-point GeoTIFF.
- Reuse extraction directories without overwriting previous tiles or final DEMs.

## Demonstration and testing

The toolbox was tested in a clean ArcGIS Pro project using USGS elevation data near Bailey, Colorado. The demonstration produced the following output:

| Property | Result |
|---|---|
| Execution time | 13.59 seconds |
| Output resolution | 5 meters |
| Output coordinate system | WGS 1984 UTM Zone 13N (EPSG:32613) |
| Raster dimensions | 731 × 728 pixels |
| Total raster cells | 532,168 |
| Output format | Single-band Float32 GeoTIFF |

Additional development tests included a four-tile USGS extraction that recovered from two consecutive HTTP 502 errors, and a six-tile Maine extraction producing approximately 15.9 million raster cells. The Maryland service was used to test repeated execution and overwrite protection.

These results reflect the specific test areas, server conditions, and settings used during development, rather than general performance benchmarks.

## Getting started

### Requirements

- ArcGIS Pro with a valid license.
- ArcGIS Pro Python environment with `arcpy` and `requests`.
- Internet access and sufficient disk space for extracted tiles and the final DEM.

The toolbox also uses the Python standard library modules `os`, `math`, `time`, and `tempfile`. No additional ArcGIS extension is called by the toolbox. If `requests` is missing, use ArcGIS Pro's Package Manager to create an environment that includes it.

### Installation

1. Download [`DEM_Web_Service_Extraction.pyt`](DEM_Web_Service_Extraction.pyt) or clone this repository.
2. Open a new or existing ArcGIS Pro project.
3. In the Catalog pane, right-click **Toolboxes**, select **Add Toolbox**, and browse to the `.pyt` file.
4. Expand **DEM Web Service Extraction** and open **Automated DEM Extraction**.

No predefined project folder structure is required.

### Tool Parameters

| Parameter | Description | Example |
|---|---|---|
| DEM Image Service URL | The URL of the elevation image service you want to pull from. It needs to end in `/ImageServer`. | `https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer` |
| Area of Interest | The area you want to extract elevation data from. Draw a polygon or use an existing polygon feature. The tool extracts the rectangular extent of that polygon. | Mount St. Helens, Washington |
| Output Coordinate System | The coordinate system you want the final DEM in. It must be a projected coordinate system that uses meters. | WGS 1984 UTM Zone 10N (32610) |
| Cell Size (Meters) | The output resolution of the DEM. Smaller values give smaller cells, but they do not add detail beyond what the source data supports. | 2 |
| Maximum Tile Dimension (Pixels) | The maximum width or height of each extraction tile. Smaller values make more tiles; larger values make fewer, bigger requests. | 2048 |
| Output DEM | The name and save location for the final mosaicked DEM. Use a new `.tif` filename. | `Mount_St_Helens_DEM.tif` |
| Extracted Tiles Folder | The folder where extracted tile subfolders will be created during the run. The tool makes a new subfolder for each extraction. | `Final_Project` |

For this example, use the USGS 3DEP service:

```text
https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer
```

Enter the parameters above and click **Run**. Monitor the geoprocessing messages as each tile is downloaded and validated. With the example settings, a roughly 2 × 2 km AOI should produce four tiles. The exact number depends on the extent you draw. The default maximum tile dimension in the toolbox is 2048 pixels.

<img width="1917" height="1017" alt="Setup" src="https://github.com/user-attachments/assets/ff0e23d7-8157-4046-ad6c-6f70f4fa456c" />


### Cell size and tile dimensions

Cell size determines the output pixel size. Maximum tile dimension determines how much data is requested from the server at one time.

`Maximum tile dimension × Cell size = Maximum projected tile width or height`

For example, 2048 pixels at a 5-meter cell size produces tiles up to 10,240 × 10,240 meters in the selected projection. Reducing the tile dimension increases the number of requests without changing the requested resolution.

## Outputs

The tool produces a georeferenced, single-band, 32-bit floating-point GeoTIFF at the specified output path. The DEM covers the rectangular bounding extent of the AOI, aligned to the requested cell size. If you want the DEM clipped to your exact custom boundary, use the original AOI polygon with ArcGIS Pro's Clip Raster tool and enable clipping geometry.

The individual tiles are retained in a unique run folder inside the directory you select. For example:

```text
Your_Project_Folder/
├── Final_DEM.tif
└── Run_YYYYMMDD_HHMMSS_uniqueID/
    ├── DEM_Tile_001.tif
    ├── DEM_Tile_002.tif
    └── ...
```

To confirm a successful run, check the geoprocessing messages, verify that the final TIFF exists, and inspect the raster's location, elevation values, projection, cell size, dimensions, pixel type, and band count in ArcGIS Pro.

You can run the tool again using the same parent extraction directory. Choose a different output DEM filename. Previous run folders are not automatically deleted.

## Elevation services

The following services successfully returned elevation data during notebook or toolbox development testing:

| Test location | Data provider | Service URL |
|---|---|---|
| Colorado | USGS 3DEP | [ImageServer](https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer) |
| Wisconsin | Wisconsin DNR | [ImageServer](https://dnrmaps.wi.gov/arcgis_image/rest/services/DW_Elevation/EN_DEM_from_LiDAR/ImageServer) |
| Minnesota | MnTOPO | [ImageServer](https://enterprise.gisdata.mn.gov/agsimg/rest/services/MnTopo/2nd_Generation_Seamless_Lidar_DEM/ImageServer) |
| Maine | State of Maine | [ImageServer](https://gis.maine.gov/image/rest/services/DEM/Maine_Elevation_DEM_Statewide/ImageServer) |
| Maryland | State of Maryland | [ImageServer](https://mdgeodata.md.gov/lidar/rest/services/Statewide/MD_statewide_dem_m/ImageServer) |

A [state-by-state list of additional DEM service URLs](data_inputs/DEM_Service_URLs.txt) is included for reference. Not all listed services have been tested, and their availability and export capabilities may change.

## How it works

```mermaid
flowchart TD
    A[Service URL and user-defined AOI] --> B[Project AOI and align extent]
    B --> C[Generate extraction tiles]
    C --> D[Request tile using REST exportImage]
    D --> E{Temporary request failure?}
    E -->|Retry available| F[Wait and retry current tile]
    F --> D
    E -->|Retries exhausted| X[Stop extraction]
    E -->|Request successful| G[Validate downloaded raster]
    G --> H{Valid tile?}
    H -->|No| X
    H -->|Yes| I{More tiles?}
    I -->|Yes| D
    I -->|No| J[Mosaic tiles with ArcPy]
    J --> K[Validate final DEM]
    K --> L[Output GeoTIFF]
```

The tool projects the AOI into the selected output coordinate system, aligns the extent to the requested cell size, and builds a grid of rectangular tiles. Each tile is requested through the REST `exportImage` operation using the desired extent, spatial reference, raster dimensions, TIFF format, and Float32 pixel type.

Individual rasters are checked for their expected dimensions, cell size, spatial reference, extent, pixel type, and band count. ArcPy's `MosaicToNewRaster()` combines the completed tiles, and the same validation checks are applied to the final DEM.

## Development challenges

**Web service compatibility.** The original implementation used ArcPy's `MakeImageServerLayer()` and `Clip()`. This worked with Wisconsin's elevation service but failed or hung with USGS and Minnesota. I replaced the remote extraction portion with direct REST requests using `requests`, while retaining ArcPy for geometry processing, raster validation, and mosaicking.

**Server interruptions.** Temporary server errors originally stopped the extraction. I implemented up to three retries with delays of 5, 10, and 20 seconds. During a four-tile USGS test, the second tile returned two HTTP 502 errors before recovering on the second retry. The tool completed the extraction and mosaic in 28.66 seconds without user intervention.

**Projection flexibility.** I wanted users to choose an output projection rather than being tied to the source service's projection. To test this, I intentionally requested Maine elevation data in NAD 1983 UTM Zone 13N. The service returned six tiles, and the tool produced a 1-meter DEM containing 15,914,978 raster cells in approximately 42 seconds. Zone 13N is not a suitable projection for Maine; this was a compatibility test, not a recommended analysis setup.

**Raster alignment.** Combining multiple rasters required consistent spatial references, cell sizes, and grid alignment. I aligned the extraction bounds to the requested cell size, adjusted the edge tiles, and implemented raster validation before mosaicking.

**Repeated execution.** The original version required an empty extraction folder because automatically named tiles could conflict with previous runs. I used `tempfile.mkdtemp()` to create a timestamped, unique folder for each extraction, allowing the same parent directory to be reused.

**Overwrite protection.** Testing revealed that an existing final DEM could be overwritten despite the check inside `execute()`. I added a check to the toolbox's `updateMessages()` method so an existing output filename is rejected before execution. Subsequent Maryland tests confirmed that new filenames worked while existing outputs were protected in the tool interface.

## Limitations and troubleshooting

- The source must be a publicly accessible ArcGIS REST ImageServer supporting `exportImage`, TIFF, Float32, a single elevation band, the requested output projection, and the `None` rendering rule used by the tool.
- The output coordinate system must be a registered projected coordinate system in meters. Geographic coordinate systems and projected systems in feet are not supported.
- Requested cell size is not the same as native source resolution. Resampling does not add elevation detail.
- Horizontal units in meters do not guarantee that elevation values are in meters. Check the source's vertical units, datum, coverage, and resolution before using the data for analysis.
- Raster validation checks structural properties, not elevation accuracy, seams, or the absence of NoData cells.
- Retries recover the current request during an active run. A failed run cannot automatically be resumed later. Previously extracted tiles are retained, but a new run starts from the beginning.
- Connection and read-inactivity timeouts are 10 and 60 seconds respectively, not hard overall execution deadlines.

| Problem | What to check |
|---|---|
| HTTP 400 / Bad Request | Check the URL, supported projection, rendering rule, and tile dimensions. Invalid requests are not retried. |
| HTTP 502 or temporary server failure | The tool retries supported temporary failures. If recovery fails, try again later or use another compatible service. |
| Invalid TIFF or validation failure | Check service coverage and export capabilities. Try a smaller tile dimension or another service. |
| Output already exists | Select a new output filename. The extraction parent folder can remain the same. |
| Large or slow extraction | Reduce the AOI or use a larger cell size if appropriate for your analysis. Check disk space and server request limits. |


## Project Origins

This toolbox evolved from a Python notebook I originally developed to automate elevation data acquisition and raster processing. The original notebook remains available to document the development and progression of this project from a scripted workflow to a reusable ArcGIS Pro geoprocessing tool.

[View the Original DEM Processing Notebook](https://github.com/JL-Cartographic/automated-dem-processing-notebook)

---

**JL Cartographic**

Cheers!
