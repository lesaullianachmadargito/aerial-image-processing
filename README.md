# Aerial image processing, from the flight plan to the field check

Public drone and satellite images taken through mission planning, photogrammetry, palm counting, land-change review and fire preparation. Every step reports its error.

Live page: https://lesaullianachmadargito.github.io/aerial-image-processing/

## Results

| Step | Result | Checked against |
|---|---|---|
| Orthophoto, surface and ground model from 103 photos | 10 cm vertical and 6 cm horizontal error, down from 215 and 35 cm | Surveyed points kept out of the solution. With each of five points left out once: 11 and 6 cm |
| Oil palm count | 636 counted, 640 labelled. F1 0.78 within 1.5 m. Finds 500 of 511 healthy and 51 of 61 sick palms away from tile edges | Separate plantation blocks, used once. Every disagreement reviewed |
| Land change by RSPO review period | 28% of the cover lost from 2015 to 2025 stood on palm planted before 2014 | Tree cover loss crossed with planting year |
| River buffer list | 63 sites, 14 take-off points, 6 of them cover 80% of the area | Five Sentinel-2 dates in 2026 |
| Fire risk | Top 20% of land held 58% of the 2023 detections. A plain map of past fires held 51% | Years the model had not seen |
| Operations workbook | 603 formulas, six quality gates, 18-step SOP | Totals counted in two ways. Fictional estate, simulated flights |

## Run it

The scripts are numbered in running order. Scripts 1, 2, 3_4, 4 and 6 need the Python that comes with QGIS (GDAL, GeoPandas). The others need NumPy, SciPy, OpenCV, PyTorch and openpyxl.

| Script | Does |
|---|---|
| `1_satellite_layers.py` | Clips tree cover, water, terrain, Sentinel-2 and planting year to one grid |
| `2_landscape_change.py` | Splits loss by review period, river buffer and old palm |
| `3_1_shutter_and_gps.py` | States the RTK accuracy, corrects the photo marks for the rolling shutter |
| `3_2_checkpoints.py` | Intersects photo rays at surveyed points and reports the error |
| `3_3_compare_settings.py` | Compares four settings and leaves each point out once |
| `3_4_photo_maps.py` | Draws the orthophoto and height maps |
| `4_fire_risk.py` | Trains on earlier years, tests on later years, compares with past fires |
| `crowns.py`, `rays.py` | Shared functions for the counter and the photo rays |
| `5_1_train_crowns.py` | Trains and tests the crown counter |
| `5_2_second_site.py` | Runs it on another estate and compares with plots marked beforehand |
| `5_3_error_review.py` | Builds sheets of every disagreement and sorts the causes |
| `6_maps_and_inspection.py` | Draws the maps and builds the inspection list |
| `7_operations_workbook.py` | Builds the Excel workbook |
| `8_web_data.py` | Writes the page text and numbers from the result files |

Planner tests: `node test/planner.test.js`

Drone photos were processed with OpenDroneMap 3.6 and OpenSfM. The final setting: 3 cm RTK accuracy, three control points, 30 ms rolling shutter readout.

## Limits

The photogrammetry check covers one small site. On 29% of it no ground was seen within 2 m, almost all under trees, so the ground model is a guess there. Tree cover loss at 30 m misses small clearings and does not say who caused a change. The inspection list is a reason to look, not a finding, so it carries grid references and no coordinates. The palm counter does not diagnose disease.

## Data and licences

- Drone photos: [Helenenschacht](https://github.com/OpenDroneMap/odm_data_helenenschacht), GPL-3.0. `img/ortho.jpg`, `img/dsm.jpg`, `img/dtm.jpg` and `img/chm.jpg` are derived from it and keep that licence.
- Palm tiles: UAV RGB Image Dataset for Object Detection of Ganoderma-Affected Oil Palm Trees, DOI [10.17632/s23jvbpnr3.2](https://doi.org/10.17632/s23jvbpnr3.2), CC BY 4.0.
- Header image: Mohamad Azuwan Mohd Ibrahim, [OpenAerialMap](https://openaerialmap.org), CC BY 4.0.
- Tree cover: Hansen/UMD/Google/USGS/NASA 1.13. Planting year: Descals and others 2024, [Zenodo 11034131](https://zenodo.org/records/11034131). Both CC BY 4.0.
- Surface water: EC JRC/Google. Terrain: Copernicus DEM. Contains modified Copernicus Sentinel data 2018 and 2026.
- Fires: NASA FIRMS. Map features: OpenStreetMap contributors, ODbL.
- Typeface: B612, SIL Open Font License, see `fonts/OFL.txt`.

Code: MIT. By Les' Aullian Achmad Argito.
