# CT-TWI / TopoTool — Streamlit

A standalone web app adapted from [TopoTool: A Python-based tool for topographic analysis by instantly accessing Digital Elevation Model (DEM)](https://tinyurl.com/CT-TWITool), notebook **Topography_v2_Global_updated11.17.2026.ipynb**.

Original developers: **Qianjin Zheng, Shihab Uddin, and Adnan Rajib**, Hydrology and Hydroinformatics Innovation (H2I) Lab, The University of Texas at Arlington. Contact: adnan.rajib@uta.edu. [H2I Lab](https://www.adnanrajib.com).

The app converts the notebook's interactive cells into a single workflow: select a small area → get a DEM → compute slope, D8 flow accumulation and TWI → optionally overlay buildings → download GIS outputs. It does not require Colab or Google Earth Engine.

## 1. Project files

Keep all files in the same GitHub repository.

| File | Purpose |
|---|---|
| `app.py` | Streamlit interface; main file for deployment |
| `topotool.py` | Terrain computation, downloads, building adapters, mapping and exports |
| `county_catalog.csv` | All 3,108 U.S. state/county download records extracted from the source notebook |
| `requirements.txt` | Tested Python package versions |
| `.streamlit/config.toml` | Theme and 100 MB per-file upload limit |
| `tests/test_topotool.py` | GIS, terrain, export and mocked provider tests |
| `README.md` | This deployment and user guide |

**Use Python 3.12.** The project was tested with Python 3.12.16. The dependencies use available binary wheels; no GDAL CLI, separate GDAL Python bindings, TensorFlow, Colab or apt package installation is required.

## 2. Run on your computer first

1. Unzip the project.
2. Open Terminal on Mac/Linux or PowerShell on Windows. Navigate to the directory that contains `app.py`.
3. Create and activate a virtual environment:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

   On Windows PowerShell:

   ```powershell
   py -3.12 -m venv .venv
   .venv\Scripts\Activate.ps1
   ```

4. Install the packages:

   ```bash
   python -m pip install --upgrade pip
   python -m pip install -r requirements.txt
   ```

5. Start:

   ```bash
   python -m streamlit run app.py
   ```

6. Open the local URL displayed by Streamlit, normally `http://localhost:8501`.

Use **Synthetic demonstration** as the elevation source and **Coordinates** for area selection. The example coordinates are near Arlington, Texas; synthetic elevations are not real observations. Click **Run topographic analysis** to check the entire pipeline without external data access. Then switch to **Online 30 m terrain** for a real study area.

## 3. Deploy on Streamlit Community Cloud

This is the same repository → Streamlit Community Cloud workflow as the Floodplain Land Use Change app.

1. Go to [GitHub](https://github.com/new) and create a repository, for example `CT-TWI-TopoTool`. Select visibility according to your organization's rules and your rights to publish the adapted notebook/data catalog.
2. Extract the ZIP. Upload the **contents of the project folder**, not the ZIP file itself. Ensure the repository root contains `app.py`, `topotool.py`, `county_catalog.csv`, `requirements.txt`, `.streamlit/config.toml`, and `README.md`. The tests are optional for deployment but useful for maintenance. Ensure hidden directories are retained when uploading; Git is the easiest way to include `.streamlit`.
3. Commit the files to the `main` branch.
4. Open [Streamlit Community Cloud](https://share.streamlit.io/) and sign in. Choose to create/deploy an app from your GitHub repository.
5. Select the repository, branch `main`, and main file path `app.py`. In advanced settings select **Python 3.12** if prompted.
6. Deploy the app. Wait for all dependencies to install, then test the synthetic demonstration mode, followed by a small real DEM-only run.
7. Share your app URL with intended users, once its visibility and access settings are appropriate.

Unlike the Floodplain Land Use Change app, **no Earth Engine project, service account, Earth Engine token or CDS API key is needed**. The terrain and building download adapters use public sources, which may impose their own terms, rate limits, coverage and availability. No visitor login is required by the app itself; Streamlit workspace visibility may still control access. Confirm data-source licensing and server quota suitability before making the app publicly available.

### Optional: upload with Git

After creating the empty GitHub repository, run within the extracted folder:

```bash
git init
git add .
git commit -m "Convert CT-TWI TopoTool to Streamlit"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/CT-TWI-TopoTool.git
git push -u origin main
```

Replace the placeholder remote with your actual repository URL. Do not publish unless permitted by the original research project's license/owners and your institution.

## 4. Use the app

1. Enter a study name and choose an elevation source.
   - **Online 30 m terrain:** fetch only the one-degree tiles needed for the area plus routing buffer. This uses the Mapzen Terrain Tiles mosaic, the default data source used by the notebook's elevation 2.x package. It contains a mixture of elevation sources, including SRTM where available; it is not uniformly pure NASA SRTM across the world.
   - **Upload DEM GeoTIFF:** single band, elevations in meters, valid georeferencing/CRS, and sufficient coverage of the AOI and buffer.
   - **Synthetic demonstration:** generates a deterministic artificial DEM for testing. Results are not observed terrain.
2. Specify your study area:
   - **Draw on map:** draw a small polygon or rectangle; edit/delete it with the map tools. Multiple shapes are combined.
   - **Coordinates:** enter west, south, east, north (WGS84 longitude/latitude).
   - **Upload boundary:** WGS84 GeoJSON or ZIP containing one polygon shapefile (.shp, .shx, .dbf, .prj, and optional supporting files). The boundary is reprojected to WGS84; a valid CRS must be present.
3. Choose building footprints (optional):
   - **None:** terrain-only, fastest; recommended for the initial test.
   - **U.S. buildings — auto counties:** uses the same SVI boundary archive and original Figshare county catalog as the notebook. The county archive(s) intersecting the AOI are downloaded automatically.
   - **U.S. buildings — select counties:** select every intersecting state/county from the notebook's catalog. This avoids the national SVI archive dependency. Multiple counties can be selected, up to four.
   - **Google Open Buildings v3:** for covered areas in Africa, Latin America, Caribbean, South Asia and Southeast Asia. It downloads public level-6 S2 polygon CSV.GZ tiles from the original dataset; processes in bounded chunks and selects centroids in the AOI followed by polygon clipping. Coverage is not worldwide.
4. Optionally adjust the routing buffer and minimum TWI slope under **Advanced terrain settings**.
5. Click **Run topographic analysis**. Follow the progress messages. The first calculation may take longer while Numba compiles hydrology operations.
6. Review the result map and use its layer selector to switch between DEM, slope, logarithmically colored accumulation, TWI and available footprints. The Terrain maps tab contains the 2 × 2 comparison, the Summary tab gives values and parameters, and the Download tab provides the GIS ZIP.
7. Changing input settings does not silently relabel old results. Run again to regenerate. If footprints fail, terrain results remain available with a visible warning.

## 5. Downloaded outputs

| File | Content |
|---|---|
| `DEM.tif` | Elevation (m) |
| `slope.tif` | Slope (degrees) |
| `accum_d8.tif` | D8 contributing-cell count |
| `TWI_results.tif` | Dimensionless TWI |
| `study_area.geojson` | User's study boundary, WGS84 |
| `summary.csv` | Valid cells, minimum, average and maximum for each raster |
| `Figures.pdf` | Four-panel comparison, also separately downloadable |
| `terrain_maps.png` | Four-panel map image |
| `interactive_map.html` | Interactive Folium layer map (basemaps/scripts require internet) |
| `run_metadata.json` | Source, grid, formula, buffer, slope floor, coverage, building status and warnings |
| `buildings.gpkg` and `buildings.geojson` | Polygon-footprint files when data intersects the AOI and retrieval succeeds |

The output rasters share a local 30 m UTM grid (meters), with an explicit NoData value of -9999 and a validity mask. Outputs are masked to the selected polygon; features are clipped to it. All four layers are kept at their physical values. The map uses a separate browser-sized Web Mercator rendering for correct geographic placement.

## 6. Scientific and implementation differences from the notebook

The original notebook's DEM acquisition, D8 conditioning/routing (pit fill, depression fill, flat resolution, flow directions, accumulation), TWI concept, four color ramps, original building sources and complete U.S. county catalog are retained.

- The original executed `elevation.clip()` without specifying a product. In elevation 2.x its default is the Mapzen terrain mosaic. The app requests those same Skadi-format 1-degree tiles directly and reprojects them with bilinear resampling to a local 30 m projected grid rather than using the notebook's geographic raster. Actual native DEM resolution varies with latitude/source.
- Slope is calculated using a Horn-style 3 × 3 gradient in meters, excluding NoData neighborhoods. In contrast, the notebook used GDAL slope with a fixed meters-per-degree scale. Grid and edge differences may change individual cell values.
- D8 routing still uses PySheds with the original direction mapping. Processing uses a bounding rectangle around the polygon with an adjustable buffer (default 300 m) and then masks the final rasters to the true AOI. Flow accumulation is upstream contributing **cells**, not square meters.
- TWI uses the source notebook's **+1 cell numerator convention**, corrected from degrees to physical cell width:

  **TWI = ln[((D8 contributing-cell count + 1) × 30 m) / tan(max(slope, minimum slope))]**

  The tangent uses radians internally. The minimum slope defaults to 0.10° (adjustable 0.01–5°) to regularize flat areas. Invalid/nonpositive accumulation or missing slope becomes NoData. Unlike the notebook's erroneous equality operation for invalid cells, no uninitialized values are written. Unlike its display-only negative-TWI clamp, the new TWI raster and visualization preserve valid negative indices. The +1 cell follows the requested notebook's convention; it is not identical to every published TWI formulation.
- The original `google.colab.files`, shell installs, `/content/project` paths, shared output deletion, ipyleaflet, GDAL bindings, TensorFlow GCS reader, multiprocessing and `input()` prompts are replaced with browser widgets, public HTTPS, bounded data processing and isolated temporary directories. No shared project folder is deleted.
- U.S. building files retain their source attributes (source FID is renamed to avoid collision with GeoPackage IDs); Google Open Buildings retains confidence and other supplied attributes. Outputs use GeoPackage plus GeoJSON instead of shapefile to preserve names and CRS. Google selects footprints by centroid then clips to the actual polygon, matching the source approach with support for nonrectangular areas.
- Interactive maps preserve the original four types of terrain visualization and building toggle. The accumulation color scale is logarithmic (the underlying raster is not log-transformed).

**The app is not numerically identical to the source notebook.** Validate on known reference study areas before using it in publications. TWI is a screening indicator of topographic predisposition to wetness, not flood depth, a hydraulic model or a determination of stormwater retention suitability. Upstream drainage outside the processing extent, urban infrastructure, soils, land cover, precipitation, and DEM quality can substantially affect interpretation.

## 7. Deployment and troubleshooting

| Symptom | What to do |
|---|---|
| App fails to build / pip error | Select Python 3.12; make sure all project files are at repository root. Use tested requirements; in Manage app, check logs. |
| First run appears slow | PySheds / Numba first-use compilation may take a few minutes. Analysis runs after clicking Run, not at page load. |
| Invalid boundary | Draw a polygon/rectangle, supply coordinates in correct order, or include shapefile CRS and all required parts. |
| Grid limit error | Reduce AOI or routing buffer. Community Cloud default cap is 1,000,000 30 m cells (roughly 900 km² for a square processing grid including buffer). Complex/large regions can still exceed memory or runtime. |
| Online elevation missing | Try a different location or upload a valid single-band DEM. The app rejects runs with under 90% valid DEM coverage in the AOI and warns for any missing cells in the processing extent. UTM coverage is latitude -80° to 84°; dateline-crossing regions are not supported. |
| SVI archive / auto county detection fails | Use U.S. buildings — select counties and select all appropriate county archives. The source notebook's Drive archive can change permissions, filenames, or availability. |
| U.S. county building ZIP fails | Check whether the matching Figshare archive is still available; try a smaller AOI, terrain-only, or another county. Only four archives per run, 200 MB compressed per archive and a 1 GB expanded limit. |
| Google buildings unavailable or slow | Check the dataset's regional coverage; S2 tiles can be hundreds of MB, even for very small AOIs. Terrain will remain available on footprint failure. Use a workstation for larger downloads or higher memory limits. |
| Buildings not visible on the map | Enable Building footprints in the layer menu. Over 8,000 geometries, the app omits the interactive overlay for browser performance but exports the full retrieved set, up to 50,000. |
| Map background blank | Browser access to basemap and Folium Javascript services is required. The GIS rasters, CSV and figures can still be useful offline. |
| Download archives missing footprints | Read the building status and warnings in the app / run_metadata.json; optional footprint failure never invalidates otherwise successful terrain analysis. |

For public deployment, consider concurrency, rate limiting, large remote archives and the availability/terms of upstream data. This app uses an in-memory result ZIP per browser session. Its safeguards reduce resource use but do not guarantee successful execution on shared hosting. A sufficiently provisioned local machine or private server is recommended for large projects. The SVI archive is downloaded in the automatic mode; it is unnecessary when manually selecting counties.

## 8. Validation

Run automated tests with:

```bash
python -m unittest discover -s tests -v
```

Validation performed during conversion:
- Streamlit AppTest: initial render, synthetic demonstration + prefilled coordinates, result metrics and stale-results warning.
- Seven automated tests: metric-grid size limit, slope and TWI formulas, NODATA handling, original catalog size, secure boundary upload, upload-DEM analysis and georeferenced archive outputs, mock U.S. SVI/county archives, mock Open Buildings v3 tile selection/clipping.
- Live online DEM analysis: small area near Arlington, Texas, using the original elevation default data mosaic; 100% valid TWI cells (42 cells).
- Live U.S. footprint retrieval: source catalog's Texas / Tarrant archive; 18 intersecting features in the same small test rectangle.
- Live Google Open Buildings v3: the original level-6 tile downloaded and parsed successfully for a very small Nairobi rectangle; no matching footprints in that rectangle. Automated fixture tests confirmed nonempty footprint clipping.
- Live SVI automatic county selection: the notebook’s original Google Drive archive downloaded successfully and the test rectangle correctly resolved to Texas / Tarrant.
- Building archive export also passed a focused test with duplicate source FIDs from multiple features, preserved as source_fid.
- The final public Streamlit deployment and account-specific hosting settings were not tested.

## 9. References and data sources

- Original TopoTool notebook: https://tinyurl.com/CT-TWITool
- NASA Shuttle Radar Topography Mission (SRTM) Global: https://doi.org/10.5066/F7PR7TFT
- elevation 2.x default dataset clarification: https://elevation.bopen.eu/en/stable/migration.html
- Mapzen Terrain Tiles: https://registry.opendata.aws/terrain-tiles/
- PySheds: https://github.com/pysheds/pysheds
- U.S. building-footprint reference cited by the notebook: Heris et al. (2020), *A rasterized building footprint dataset for the United States*. https://doi.org/10.1038/s41597-020-0542-3
- Figshare county archive URLs: bundled from source notebook; see county_catalog.csv.
- Google Open Buildings v3: https://sites.research.google/open-buildings/
- Sirko et al. (2021), *Continental-scale building detection from high resolution satellite imagery*. https://arxiv.org/abs/2107.12283
