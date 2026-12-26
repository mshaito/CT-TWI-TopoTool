"""CT-TWI / TopoTool — Streamlit interface."""
# **Step 1**: Install modules
# Install once in a Python 3.12 virtual environment:
#   python -m pip install -r requirements.txt
# Streamlit Community Cloud installs these dependencies automatically.
# Do not put notebook !pip commands in this Python script.

# **Step 2**: Import modules
from __future__ import annotations

# Standard-library tools for session settings, JSON metadata, and change detection.
import hashlib
import json
import os
# Keep the first-run Numba compilation and subsequent concurrent sessions bounded.
os.environ.setdefault("NUMBA_NUM_THREADS","2")
# Mapping, geographic geometry, tabular outputs, and Streamlit web widgets.
import folium
from folium.plugins import Draw, Fullscreen, MousePosition
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium
from shapely.geometry import box, shape, mapping
from shapely.ops import unary_union

# The scientific calculations and data-provider adapters live in topotool.py.
from topotool import (SOURCE_NOTEBOOK, MAX_PIXELS, MAX_MAP_BUILDINGS, clean_aoi,
                      make_grid, uploaded_boundary, county_catalog, run_analysis)

# **Step 3**: Define functions and initialize the Streamlit application
# Configure the application before creating any Streamlit widgets.
st.set_page_config(page_title="CT-TWI | TopoTool",page_icon="🏔️",layout="wide",
                   initial_sidebar_state="expanded")

# Apply the application's page styling and research-tool heading.
st.markdown("""
<style>
[data-testid="stAppViewContainer"] .main .block-container {padding-top:1.7rem;max-width:1400px}
[data-testid="stSidebar"] {border-right:1px solid rgba(128,128,128,.18)}
.hero {padding:1.25rem 1.45rem;background:linear-gradient(120deg,#132d44,#245a68);border-radius:13px;color:white;margin-bottom:1rem}
.hero h1 {font-size:2.1rem;line-height:1.15;color:white;margin:0 0 .35rem;padding:0}
.hero p {color:#dcf4f4;margin:0;font-size:1rem}
[data-testid="stMetric"] {border:1px solid rgba(128,128,128,.23);padding:12px;border-radius:8px}
</style>
<div class="hero"><h1>CT-TWI · TopoTool</h1><p>Topographic analysis &amp; wetness mapping for stormwater planning</p></div>
""",unsafe_allow_html=True)

# Cache the original U.S. county URL catalog to avoid rereading it on each rerun.
@st.cache_data(show_spinner=False)
def catalog():
    return county_catalog()

# Streamlit re-executes this file when users interact with widgets.
# Session state persists the map reset key and the most recent completed run.
if "map_epoch" not in st.session_state:
    st.session_state.map_epoch=0
if "results" not in st.session_state:
    st.session_state.results=None

# **Step 4**: Select your location of interest and configure analysis inputs
# The sidebar records source selection and analytical parameters; it does not
# download or process terrain until the user explicitly starts an analysis.
with st.sidebar:
    st.header("Analysis settings")
    project=st.text_input("Study name",value="Arlington study area",max_chars=80)
    # Select live terrain, a user-provided GeoTIFF, or a synthetic test DEM.
    source_label=st.radio("Elevation source",["Online 30 m terrain","Upload DEM GeoTIFF","Synthetic demonstration"],index=0,
                          help="The online source is the Mapzen terrain mosaic used by the original notebook's elevation package.")
    source={"Online 30 m terrain":"mapzen","Upload DEM GeoTIFF":"upload","Synthetic demonstration":"sample"}[source_label]
    dem_file=None
    if source=="upload":
        dem_file=st.file_uploader("Single-band elevation GeoTIFF (meters)",type=["tif","tiff"])
    elif source=="sample":
        st.info("Artificial data for testing the workflow only. Use an online or uploaded DEM for a real site.")
    else:
        st.caption("30 m output grid · no API key required")
    st.divider()
    # Configure the optional building sources used by Steps 9 and 10.
    # The demonstration mode deliberately does not mix artificial DEMs with
    # real-world building footprints.
    st.subheader("Building footprints")
    modes=["None","U.S. buildings — auto counties","U.S. buildings — select counties","Google Open Buildings v3"]
    building_label=st.selectbox("Source",modes,disabled=source=="sample",
        help="Footprint retrieval is optional and needs internet access. Select manual counties if the SVI boundary archive is unavailable.")
    building_mode=dict(zip(modes,["none","us_auto","us_manual","google"]))[building_label] if source!="sample" else "none"
    counties=None
    # Manual county selection provides an alternative to automatic SVI lookup.
    if building_mode=="us_manual":
        rows=catalog(); states=sorted({r["state"] for r in rows})
        state_selection=st.multiselect("State(s)",states,default=["Texas"])
        available={r["state"]+" / "+r["county"]:r for r in rows if r["state"] in state_selection}
        default=["Texas / Tarrant"] if "Texas / Tarrant" in available else []
        choices=st.multiselect("Counties",list(available),default=default,max_selections=4)
        counties=[available[c] for c in choices]
        st.caption("Select every county intersecting the study area (up to four).")
    elif building_mode=="us_auto":
        st.caption("Uses the notebook's SVI boundary archive to identify intersecting counties; downloads can be large.")
    elif building_mode=="google":
        st.caption("Coverage: Africa, Latin America, Caribbean, South Asia and Southeast Asia; not worldwide.")
    st.divider()
    # Compute flow routing on a buffered rectangle, then mask results to the
    # exact AOI. The positive slope floor prevents division by zero in TWI.
    with st.expander("Advanced terrain settings"):
        buffer_m=st.select_slider("Routing buffer (meters)",options=[0,150,300,500,1000,2000,3000],value=300,
            help="Flow routing includes the surrounding buffer before outputs are masked to the AOI. Still not a full watershed.")
        min_slope=st.number_input("Minimum TWI slope (degrees)",min_value=.01,max_value=5.,value=.1,step=.05,format="%.2f",
            help="Regularizes TWI in flat areas. The default is 0.10 degrees.")
    st.caption("Fixed 30 m metric grid; D8 routing; 1,000,000-cell limit.")
    st.divider()
    st.markdown("**Original research tool**")
    st.caption("Qianjin Zheng, Shihab Uddin & Adnan Rajib · Hydrology and Hydroinformatics Innovation (H2I) Lab · The University of Texas at Arlington")
    st.markdown("[Original notebook]("+SOURCE_NOTEBOOK+") · [H2I Lab](https://www.adnanrajib.com)")

# The study area (AOI) is a WGS84 polygon. It can be drawn, typed as bounds,
# or supplied as a georeferenced vector file.
st.header("1. Study area")
st.caption("Select a small area by drawing on the map, entering its bounds, or uploading a polygon boundary.")
mode=st.radio("Area selection",["Draw on map","Coordinates","Upload boundary"],horizontal=True)
aoi=None
error=None
# Coordinate input: values use longitude/latitude in decimal degrees.
if mode=="Coordinates":
    cols=st.columns(4)
    west=cols[0].number_input("West longitude",min_value=-180.,max_value=180.,value=-97.132,format="%.6f")
    south=cols[1].number_input("South latitude",min_value=-80.,max_value=84.,value=32.726,format="%.6f")
    east=cols[2].number_input("East longitude",min_value=-180.,max_value=180.,value=-97.113,format="%.6f")
    north=cols[3].number_input("North latitude",min_value=-80.,max_value=84.,value=32.742,format="%.6f")
    if west>=east or south>=north:
        error="West must be less than east; south must be less than north."
    else:
        try:aoi=clean_aoi(box(west,south,east,north))
        except ValueError as e:error=str(e)
# Upload input: the backend checks the shapefile/GeoJSON and converts its CRS.
elif mode=="Upload boundary":
    boundary=st.file_uploader("GeoJSON or ZIP containing a complete polygon shapefile",type=["geojson","json","zip"])
    if boundary:
        try:aoi=uploaded_boundary(boundary.name,boundary.getvalue())
        except Exception as e:error=f"Could not read boundary: {e}"
else:
    # Changing the map key resets the component and clears old drawings.
    if st.button("Clear drawn area"):
        st.session_state.map_epoch+=1
        st.rerun()

# Create the study-area map: street, light, and satellite basemaps.
m=folium.Map(location=[32.735,-97.123],zoom_start=11,tiles="OpenStreetMap",control_scale=True)
folium.TileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}",attr="Tiles © Esri",name="Light basemap").add_to(m)
folium.TileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
                 attr="Tiles © Esri",name="Satellite").add_to(m)
Fullscreen().add_to(m); MousePosition(position="bottomright").add_to(m)
# Display a coordinate- or upload-selected AOI and zoom to its bounds.
if aoi:
    w,s,e,n=aoi.bounds
    folium.GeoJson(mapping(aoi),style_function=lambda _:{"color":"#087d88","weight":3,"fillOpacity":.15}).add_to(m)
    m.fit_bounds([[s,w],[n,e]])
# Enable only polygon/rectangle drawing and editing—not point/line tools.
if mode=="Draw on map":
    Draw(export=False,position="topleft",draw_options={"polygon":{"allowIntersection":False,"shapeOptions":{"color":"#087d88"}},
        "rectangle":{"shapeOptions":{"color":"#087d88"}},"polyline":False,"circle":False,"circlemarker":False,"marker":False},
        edit_options={"edit":True,"remove":True}).add_to(m)
folium.LayerControl().add_to(m)
# Retrieve edited drawings from the interactive map. Merge all polygons
# into one AOI and validate that it is suitable for terrain analysis.
if mode=="Draw on map":
    data=st_folium(m,height=500,use_container_width=True,key=f"aoi_{st.session_state.map_epoch}",
                   returned_objects=["all_drawings"])
    shapes=data.get("all_drawings") or []
    if shapes:
        try:
            aoi=clean_aoi(unary_union([shape(f["geometry"]) for f in shapes if f.get("geometry")]))
        except Exception as e:error=f"Invalid drawn area: {e}"
else:
    st.iframe(m.get_root().render(),height=370)

# Preview the projected 30 m grid and reject out-of-range or oversized
# selections before downloading large external datasets.
spec=None
if aoi is not None:
    try:
        spec,mask,projected=make_grid(aoi,buffer_m)
        met=st.columns(3)
        met[0].metric("Study area",f"{projected.area/1e6:,.2f} km²")
        met[1].metric("Processing cells",f"{spec.pixels:,}")
        met[2].metric("Output grid",f"30 m · {spec.crs.to_string()}")
    except Exception as e:
        error=str(e)
if error:st.error(error)
elif aoi is None:st.info("Draw a rectangle or polygon, or switch to coordinates or a boundary file.")

# Steps 5–10: Run the scientific workflow from one Streamlit button
# The actual numbered processing steps are implemented in topotool.py:
# **Step 5**: Download 30-m DEM (SRTM-based terrain mosaic), or load an uploaded DEM
# **Step 6**: Calculate slope from DEM
# **Step 7**: Generate flow accumulation
# **Step 8**: Calculate topographic wetness index (TWI)
# **Step 9**: Download building footprint data for your location of interest
# **Step 10**: Identify the building footprints in your location of interest
st.header("2. Run terrain analysis")
st.caption("Elevation → slope → depression filling & D8 routing → flow accumulation → topographic wetness index")
st.caption("The first run may take a few minutes to compile the flow-routing library. Building downloads may take longer.")
# Hash all parameters and the uploaded DEM bytes to identify a completed
# result. If inputs change, the old results remain visibly marked as stale.
upload_bytes=dem_file.getvalue() if dem_file else None
signature=hashlib.sha256((json.dumps({"aoi":mapping(aoi) if aoi else None,"source":source,"buffer":buffer_m,
    "min_slope":min_slope,"buildings":building_mode,"counties":counties,"study":project},sort_keys=True)+
    (hashlib.sha256(upload_bytes).hexdigest() if upload_bytes else "")).encode()).hexdigest()
# Prevent analysis until the area and all required input selections are valid.
disabled=spec is None or bool(error) or (source=="upload" and not upload_bytes) or (building_mode=="us_manual" and not counties)
# The backend executes the terrain steps, optional footprint retrieval,
# figures, map creation and ZIP packaging. Progress is shown during the run.
if st.button("Run topographic analysis",type="primary",disabled=disabled,width="stretch"):
    st.session_state.results=None
    with st.status("Running topographic analysis…",expanded=True) as status:
        try:
            # Execute the backend pipeline; it uses isolated temporary files.
            result=run_analysis(aoi,source,upload_bytes,buffer_m,min_slope,building_mode,counties,progress=st.write,study_name=project)
            result["signature"]=signature
            result["study"]=project
            # Store finished outputs only; preserve them across widget reruns.
            st.session_state.results=result
            status.update(label="Terrain analysis completed",state="complete",expanded=False)
        # Render a useful message if any required terrain operation fails.
        except Exception as e:
            status.update(label="Analysis failed",state="error",expanded=True)
            st.error(f"{type(e).__name__}: {str(e)[:400]}")
            st.caption("Try a smaller area or an uploaded DEM. For network errors, check the data provider and try again later.")

# **Step 11**: Map building footprints and topographic wetness index
# Display the completed metrics and the four terrain layers. The backend's
# map renderer supplies geographically aligned overlays and layer controls.
res=st.session_state.results
if res:
    md=res["metadata"]; rows=res["summary"]
    st.divider()
    st.header("3. Results")
    st.markdown(f"**Study:** {res['study'] or 'Unnamed study'}")
    # Warn if settings differ from the ones used for the stored run.
    if res["signature"]!=signature:
        st.warning("Settings were changed after this run. These results are from the previous analysis. Run again to update.")
    if md["source"]=="sample":
        st.warning("SYNTHETIC DEM — illustrative values, not real-world terrain.")
    cols=st.columns(4)
    cols[0].metric("Elevation range",f"{rows[0]['minimum']:.1f}–{rows[0]['maximum']:.1f} m")
    cols[1].metric("Mean slope",f"{rows[1]['mean']:.2f}°" if rows[1]["mean"] is not None else "N/A")
    cols[2].metric("Mean TWI",f"{rows[3]['mean']:.2f}")
    cols[3].metric("Valid TWI coverage",f"{md['valid_twi_percent']:.1f}%")
    # A building-provider failure is optional; original terrain results
    # remain downloadable, and any coverage warnings are shown here.
    if md["building_count"] is not None:
        st.caption(f"Building footprints: {md['building_count']:,}")
    elif md["building_status"]!="Not requested":
        st.caption("Building footprints: unavailable")
    for note in md["notes"]:
        st.warning(note)
    # Organize visualizations, scientific metadata and exports separately.
    tabs=st.tabs(["Interactive map","Terrain maps","Summary & parameters","Download results"])
    with tabs[0]:
        st.caption("Use the layer control to switch between elevation, slope, accumulation, TWI, and available buildings.")
        st.iframe(res["map_html"],height=670)
    # Static figures complement the interactive map and can be downloaded.
    with tabs[1]:
        st.image(res["png"],width="stretch")
        st.download_button("Download map figures (PDF)",res["pdf"],"Figures.pdf","application/pdf",on_click="ignore")
    # Report valid-cell statistics and all inputs needed to reproduce a run.
    with tabs[2]:
        st.dataframe(pd.DataFrame(rows),hide_index=True,width="stretch")
        st.markdown("**TWI formula:**  ln[(D8 contributing cells + 1) × 30 / tan(max(slope, minimum slope))]")
        st.caption("The numerator follows the original notebook's +1 cell convention, with 30 m in place of its degree-based cell width. Slope is measured in degrees; the tangent uses radians.")
        st.json(md,expanded=False)
        st.warning("TWI is a terrain-based screening index, not a flood-depth or stormwater engineering model. Verify site conditions and upstream drainage before decisions.")
    # **Step 12**: Save your results and download to your computer
    # The in-memory archive includes native GIS rasters and vectors, figures,
    # the HTML map, summary statistics and processing metadata.
    with tabs[3]:
        st.write("Four GIS-ready GeoTIFFs, the area boundary, summary CSV, PDF/PNG maps, interactive HTML map, run metadata, and building GIS files if available.")
        st.download_button("Download GIS results ZIP",res["zip"],"CT_TWI_results.zip","application/zip",
                           type="primary",width="stretch",on_click="ignore")
else:
    st.info("Run an analysis to generate terrain maps, statistics and downloadable GIS files.")
