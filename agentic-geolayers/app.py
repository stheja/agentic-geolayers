import streamlit as st
import pandas as pd
import pydeck as pdk
import os
import time
from datetime import datetime
import json
from google.genai import types

import config
import adapters
import pipeline

# 1. Page Configuration
st.set_page_config(
    page_title="Agentic Geolayers",
    page_icon="◆",
    layout="wide",
    initial_sidebar_state="expanded",
)

# 2. Styling System Config (Zinc Dark Theme Defaults)
IS_DARK = True

CSS_VARS = """
:root {
    --bg: #09090b;
    --bg-subtle: #0c0c0f;
    --card: #0c0c0f;
    --card-hover: #131316;
    --border: #1e1e24;
    --border-subtle: #16161a;
    --text: #fafafa;
    --text-muted: #71717a;
    --text-dim: #52525b;
    --accent: #2563eb;
    --accent-muted: #1d4ed8;
    --green: #22c55e;
    --green-muted: rgba(34,197,94,0.12);
    --red: #ef4444;
    --red-muted: rgba(239,68,68,0.12);
    --amber: #f59e0b;
    --amber-muted: rgba(245,158,11,0.12);
    --shadow: none;
    --radius: 8px;
}
"""

st.markdown(f"""
<style>
{CSS_VARS}

/* Hide streamlit decoration & header but keep layout visible */
header[data-testid="stHeader"] {{
    background: transparent !important;
}}
.stDeployButton {{
    display: none !important;
}}

/* Global resets */
html, body, [data-testid="stAppViewContainer"], [data-testid="stApp"], .main, .block-container, section[data-testid="stMain"] {{
    background-color: var(--bg) !important;
    color: var(--text) !important;
    font-family: 'DM Sans', -apple-system, sans-serif !important;
}}

.block-container {{
    padding: 1.5rem 2rem 2rem !important;
    max-width: 1380px !important;
}}

/* Comprehensive Contrast Styling for Inputs & Buttons */
/* Sidebar styling */
section[data-testid="stSidebar"] {{
    background-color: var(--bg-subtle) !important;
    border-right: 1px solid var(--border) !important;
}}

/* Standard Markdown/Label Text color contrast */
[data-testid="stMarkdownContainer"] p, 
[data-testid="stMarkdownContainer"] h3, 
[data-testid="stMarkdownContainer"] li,
[data-testid="stWidgetLabel"] p,
label,
span,
caption {{
    color: var(--text) !important;
}}

/* Interactive secondary buttons (like theme toggle or clear local cache) */
button[data-testid="stBaseButton-secondary"] {{
    color: var(--text) !important;
    background-color: var(--card) !important;
    border: 1px solid var(--border) !important;
    transition: all 0.2s ease-in-out !important;
}}
button[data-testid="stBaseButton-secondary"]:hover {{
    background-color: var(--card-hover) !important;
    border-color: var(--accent) !important;
    color: var(--accent) !important;
}}

/* Primary buttons (like search or download) */
button[data-testid="stBaseButton-primary"] {{
    background-color: var(--accent) !important;
    color: #ffffff !important;
    border: 1px solid var(--accent) !important;
    transition: all 0.2s ease-in-out !important;
}}
button[data-testid="stBaseButton-primary"]:hover {{
    background-color: var(--accent-muted) !important;
    border-color: var(--accent-muted) !important;
    color: #ffffff !important;
}}

/* Streamlit Download buttons (handled similarly to primary/secondary) */
[data-testid="stDownloadButton"] button {{
    background-color: var(--accent) !important;
    color: #ffffff !important;
    border: 1px solid var(--accent) !important;
    width: 100% !important;
}}
[data-testid="stDownloadButton"] button:hover {{
    background-color: var(--accent-muted) !important;
    border-color: var(--accent-muted) !important;
    color: #ffffff !important;
}}

/* Text input fields styling */
div[data-testid="stTextInput"] div[data-baseweb="input"],
div[data-testid="stTextArea"] div[data-baseweb="textarea"] {{
    background-color: var(--bg) !important;
    border: 1px solid var(--border) !important;
    border-radius: var(--radius) !important;
    color: var(--text) !important;
}}
div[data-testid="stTextInput"] div[data-baseweb="input"] > div,
div[data-testid="stTextArea"] div[data-baseweb="textarea"] > div {{
    background-color: transparent !important;
}}
div[data-testid="stTextInput"] input,
div[data-testid="stTextArea"] textarea {{
    color: var(--text) !important;
    background-color: transparent !important;
}}

/* Slider labels and value indicator contrast */
div[data-testid="stSlider"] [data-testid="stWidgetLabel"] p {{
    color: var(--text) !important;
}}
div[data-testid="stSlider"] div {{
    color: var(--text) !important;
}}

/* Expanders background and borders styling */
[data-testid="stExpander"] {{
    background-color: var(--card) !important;
    border: 1px solid var(--border) !important;
    border-radius: var(--radius) !important;
    margin-bottom: 0.5rem !important;
}}
[data-testid="stExpander"] summary {{
    color: var(--text) !important;
}}

/* Toast and notification styles contrast */
[data-testid="stNotification"] {{
    background-color: var(--card) !important;
    border: 1px solid var(--border) !important;
    color: var(--text) !important;
}}

/* Card containers */
.metric-card {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 1rem 1.25rem;
    box-shadow: var(--shadow);
    margin-bottom: 0.75rem;
}}
.metric-label {{
    font-size: 0.75rem;
    color: var(--text-muted);
    font-weight: 500;
}}
.metric-value {{
    font-size: 1.5rem;
    font-weight: 700;
    color: var(--text);
    letter-spacing: -0.02em;
    margin-top: 0.2rem;
}}
.metric-subtitle {{
    font-size: 0.68rem;
    color: var(--text-dim);
    margin-top: 0.3rem;
}}

.chart-wrap {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 1rem;
    box-shadow: var(--shadow);
    margin-bottom: 1rem;
}}
.chart-title {{
    font-size: 0.88rem;
    font-weight: 600;
    color: var(--text);
    margin-bottom: 0.15rem;
}}
.chart-subtitle {{
    font-size: 0.75rem;
    color: var(--text-muted);
    margin-bottom: 0.75rem;
}}

/* Details section card */
.detail-card {{
    background: var(--bg-subtle);
    border: 1px solid var(--accent);
    border-radius: var(--radius);
    padding: 1rem 1.25rem;
    margin-bottom: 1rem;
}}
.detail-title {{
    font-size: 1rem;
    font-weight: 700;
    color: var(--text);
}}
.detail-meta {{
    font-size: 0.75rem;
    color: var(--text-muted);
    margin: 0.3rem 0;
}}
.detail-desc {{
    font-size: 0.85rem;
    line-height: 1.4;
    color: var(--text);
    margin: 0.5rem 0;
}}

/* Data tables */
.data-table {{
    width: 100%;
    border-collapse: separate;
    border-spacing: 0;
    font-size: 0.8rem;
    margin-top: 0.5rem;
}}
.data-table th {{
    text-align: left;
    padding: 0.5rem 0.6rem;
    color: var(--text-muted);
    font-weight: 600;
    font-size: 0.72rem;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    border-bottom: 1px solid var(--border);
}}
.data-table td {{
    padding: 0.55rem 0.6rem;
    color: var(--text);
    border-bottom: 1px solid var(--border-subtle);
    vertical-align: top;
}}
.data-table tr:hover td {{
    background-color: var(--card-hover);
}}
.data-table tr:last-child td {{
    border-bottom: none;
}}

/* Badges */
.badge {{
    display: inline-block;
    padding: 2px 7px;
    border-radius: 4px;
    font-size: 0.68rem;
    font-weight: 600;
}}
.badge-green {{
    color: var(--green);
    background: var(--green-muted);
}}
.badge-blue {{
    color: var(--accent);
    background: rgba(37,99,235,0.12);
}}
.badge-warn {{
    color: var(--amber);
    background: var(--amber-muted);
}}

/* Custom layouts adjustments */
[data-testid="stHorizontalBlock"] {{
    gap: 1rem !important;
}}
</style>
""", unsafe_allow_html=True)

# 3. Connection Verification and Configuration Helpers
def check_connections():
    results = {
        "gemini": {"ok": False, "msg": "Not checked"},
        "sheets": {"ok": False, "msg": "Not checked"},
        "drive": {"ok": False, "msg": "Not checked"}
    }
    
    # Check Gemini API Key
    if config.GEMINI_API_KEY:
        try:
            from google import genai
            client = genai.Client(api_key=config.GEMINI_API_KEY)
            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents="Hello",
                config=types.GenerateContentConfig(max_output_tokens=5)
            )
            results["gemini"] = {"ok": True, "msg": "Gemini API Connection: Success (Model generated test content successfully)"}
        except Exception as e:
            results["gemini"] = {"ok": False, "msg": f"Gemini API Error: {str(e)}"}
    else:
        results["gemini"] = {"ok": False, "msg": "Gemini API Key is empty"}
        
    # Check Google Sheets & Drive Credentials
    creds_path = "credentials.json"
    if os.path.exists(creds_path):
        try:
            adapters._init_cloud_libraries()
            creds = adapters._get_cloud_credentials()
            
            # Verify Sheets
            try:
                sheet_client = adapters.gspread.authorize(creds)
                try:
                    sh = sheet_client.open(config.GOOGLE_SHEET_NAME)
                    results["sheets"] = {"ok": True, "msg": f"Google Sheets: Success (Found and opened sheet '{config.GOOGLE_SHEET_NAME}')"}
                except adapters.gspread.exceptions.SpreadsheetNotFound:
                    sh = sheet_client.create(config.GOOGLE_SHEET_NAME)
                    results["sheets"] = {"ok": True, "msg": f"Google Sheets: Success (Created new sheet '{config.GOOGLE_SHEET_NAME}')"}
            except Exception as e:
                results["sheets"] = {"ok": False, "msg": f"Google Sheets Connection Error: {str(e)}"}
                
            # Verify Drive
            if config.GOOGLE_DRIVE_FOLDER_ID:
                try:
                    drive_service = adapters.googleapiclient_discovery('drive', 'v3', credentials=creds)
                    folder = drive_service.files().get(fileId=config.GOOGLE_DRIVE_FOLDER_ID, fields='id, name').execute()
                    results["drive"] = {"ok": True, "msg": f"Google Drive Folder: Success (Accessed folder '{folder.get('name')}')"}
                except Exception as e:
                    results["drive"] = {"ok": False, "msg": f"Google Drive Folder Error: {str(e)}"}
            else:
                results["drive"] = {"ok": True, "msg": "Google Drive Folder: Bypassed (Folder ID is empty, uploads will go to Root)"}
                
        except Exception as e:
            results["sheets"] = {"ok": False, "msg": f"Credentials File Error: Failed to parse Google credentials: {str(e)}"}
            results["drive"] = {"ok": False, "msg": "Credentials File Error: Bypassed"}
    else:
        results["sheets"] = {"ok": False, "msg": "Google Sheets Connection: Failed (credentials.json is missing)"}
        results["drive"] = {"ok": False, "msg": "Google Drive Folder: Failed (credentials.json is missing)"}
        
    return results

def save_config_to_env(gemini_key, sheet_name, drive_folder, use_mockup):
    env_path = ".env"
    env_data = {}
    
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                if "=" in line and not line.strip().startswith("#"):
                    k, v = line.split("=", 1)
                    val = v.strip()
                    if val.startswith('"') and val.endswith('"'):
                        val = val[1:-1]
                    elif val.startswith("'") and val.endswith("'"):
                        val = val[1:-1]
                    env_data[k.strip()] = val
                    
    env_data["GEMINI_API_KEY"] = gemini_key
    env_data["GOOGLE_SHEET_NAME"] = sheet_name
    env_data["GOOGLE_DRIVE_FOLDER_ID"] = drive_folder
    env_data["USE_LOCAL_MOCKUP"] = "True" if use_mockup else "False"
    
    with open(env_path, "w", encoding="utf-8") as f:
        f.write("# DUAL-MODE ENVIRONMENT TOGGLE\n")
        f.write(f"USE_LOCAL_MOCKUP={env_data['USE_LOCAL_MOCKUP']}\n\n")
        f.write("# ENGINE CREDENTIALS\n")
        f.write(f"GEMINI_API_KEY=\"{env_data['GEMINI_API_KEY']}\"\n")
        f.write(f"GOOGLE_SHEET_NAME=\"{env_data['GOOGLE_SHEET_NAME']}\"\n")
        f.write(f"GOOGLE_DRIVE_FOLDER_ID=\"{env_data['GOOGLE_DRIVE_FOLDER_ID']}\"\n")

# Initialize session state variables for configs
if "config_gemini_key" not in st.session_state:
    st.session_state.config_gemini_key = config.GEMINI_API_KEY
if "config_sheet_name" not in st.session_state:
    st.session_state.config_sheet_name = config.GOOGLE_SHEET_NAME
if "config_drive_folder" not in st.session_state:
    st.session_state.config_drive_folder = config.GOOGLE_DRIVE_FOLDER_ID
if "config_use_mockup" not in st.session_state:
    st.session_state.config_use_mockup = config.USE_LOCAL_MOCKUP
if "verification_results" not in st.session_state:
    st.session_state.verification_results = None

# 4. Helper UI Component Rendering Functions
def render_metric_card(label, value, subtitle=None):
    sub_html = f'<div class="metric-subtitle">{subtitle}</div>' if subtitle else ""
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-label">{label}</div>
        <div class="metric-value">{value}</div>
        {sub_html}
    </div>
    """, unsafe_allow_html=True)

# 5. Pipeline Logs Holder in Session State
if "pipeline_logs" not in st.session_state:
    st.session_state.pipeline_logs = []
if "pipeline_running" not in st.session_state:
    st.session_state.pipeline_running = False

def update_pipeline_progress(log_message: str, progress_fraction: float):
    st.session_state.pipeline_logs.append(f"[{datetime.now().strftime('%H:%M:%S')}] {log_message}")

# Sync functions and state variables for bidirectional controls
if "query_depth" not in st.session_state:
    st.session_state.query_depth = 1
if "scrape_depth" not in st.session_state:
    st.session_state.scrape_depth = 2

if "slider_qd" not in st.session_state:
    st.session_state.slider_qd = st.session_state.query_depth
if "num_qd" not in st.session_state:
    st.session_state.num_qd = st.session_state.query_depth

if "slider_sd" not in st.session_state:
    st.session_state.slider_sd = st.session_state.scrape_depth
if "num_sd" not in st.session_state:
    st.session_state.num_sd = st.session_state.scrape_depth

def on_slider_qd_change():
    st.session_state.num_qd = st.session_state.slider_qd
    st.session_state.query_depth = st.session_state.slider_qd

def on_num_qd_change():
    val = st.session_state.num_qd
    clamped = max(1, min(int(val), 10))
    st.session_state.slider_qd = clamped
    st.session_state.num_qd = clamped
    st.session_state.query_depth = clamped

def on_slider_sd_change():
    st.session_state.num_sd = st.session_state.slider_sd
    st.session_state.scrape_depth = st.session_state.slider_sd

def on_num_sd_change():
    val = st.session_state.num_sd
    clamped = max(1, min(int(val), 50))
    st.session_state.slider_sd = clamped
    st.session_state.num_sd = clamped
    st.session_state.scrape_depth = clamped

# 6. Main App Header Setup
st.markdown(f"""
<div style="display: flex; align-items: center; gap: 0.5rem; margin-bottom: 0.5rem;">
    <span style="font-size: 1.75rem; font-weight: 800; background: linear-gradient(90deg, var(--text), var(--accent)); -webkit-background-clip: text; -webkit-text-fill-color: transparent;">◆ Agentic Spatiotemporal Geolayers</span>
</div>
""", unsafe_allow_html=True)

# 7. Sidebar Controls
with st.sidebar:
    st.markdown("### 🛠️ Ingestion Controls")
    
    # Keyword configuration (outside form)
    search_keyword = st.text_input("Pipeline Search Keyword", value="", placeholder="e.g. historical shipwrecks, Arctic trade paths")
    
    # Date Range Boundaries Configuration
    st.markdown("**Date Range Boundaries (Optional)**")
    enable_date_filter = st.checkbox("Enable Date Range Filter", value=False)
    start_date_val = None
    end_date_val = None
    if enable_date_filter:
        col_d1, col_d2 = st.columns(2)
        with col_d1:
            start_date_val = st.date_input(
                "Start Date", 
                value=datetime(2000, 1, 1).date(),
                min_value=datetime(1, 1, 1).date(),
                max_value=datetime.now().date()
            )
        with col_d2:
            end_date_val = st.date_input(
                "End Date", 
                value=datetime.now().date(),
                min_value=datetime(1, 1, 1).date(),
                max_value=datetime.now().date()
            )

    # Query Expansion (Sub-queries) - Bidirectional Sync
    st.markdown("**Query Expansion (Sub-queries)**")
    col_qd_l, col_qd_r = st.columns([2.5, 1])
    with col_qd_l:
        slider_qd_val = st.slider(
            "Slider Expansion", 
            min_value=1, 
            max_value=10, 
            key="slider_qd", 
            on_change=on_slider_qd_change,
            label_visibility="collapsed"
        )
    with col_qd_r:
        num_qd_val = st.number_input(
            "Box Expansion", 
            min_value=1, 
            max_value=10, 
            key="num_qd", 
            on_change=on_num_qd_change,
            label_visibility="collapsed"
        )
    
    # Scraping Depth - Bidirectional Sync
    st.markdown("**Scraping Depth (URLs per query)**")
    col_sd_l, col_sd_r = st.columns([2.5, 1])
    with col_sd_l:
        slider_sd_val = st.slider(
            "Slider Scraping", 
            min_value=1, 
            max_value=50, 
            key="slider_sd", 
            on_change=on_slider_sd_change,
            label_visibility="collapsed"
        )
    with col_sd_r:
        num_sd_val = st.number_input(
            "Box Scraping", 
            min_value=1, 
            max_value=50, 
            key="num_sd", 
            on_change=on_num_sd_change,
            label_visibility="collapsed"
        )

    # Ingestion Option (Expand vs New)
    st.markdown("---")
    st.markdown("### 📥 Ingestion Run Mode")
    ingest_mode = st.radio(
        "Ingestion Destination Option",
        options=["Expand Query", "New Query"],
        index=0,
        help="Expand Query appends and deduplicates inside the sheet tab. New Query creates a brand new tab and overwrites existing data."
    )

    # Warnings for large selections to prevent rate limiting
    if st.session_state.query_depth > 3 or st.session_state.scrape_depth > 5:
        st.warning("⚠️ High search/scrape depths may cause Gemini rate limits (429 Resource Exhausted) on standard keys.")

    # Run trigger (using simple button now that we have real-time syncing and enter key ignores)
    run_button = st.button("🚀 Run Agentic Ingestion Pipeline", use_container_width=True, type="primary")
    
    st.markdown("---")
    
    # Logs Window
    if st.session_state.pipeline_logs:
        st.markdown("### 📊 Ingestion Pipeline Logs")
        logs_box = "\n".join(st.session_state.pipeline_logs)
        st.text_area("Live Log Output", value=logs_box, height=180, disabled=True)
        if st.button("Clear Logs", use_container_width=True):
            st.session_state.pipeline_logs = []
            st.rerun()

# 8. Handling Pipeline Execution
if run_button and search_keyword:
    st.session_state.pipeline_running = True
    st.session_state.pipeline_logs = []
    
    # Sanitize the sheet name based on the keyword
    target_tab = adapters.sanitize_worksheet_name(search_keyword)
    st.session_state.selected_sheet = target_tab  # Switch active sheet to the target sheet
    
    # Visual loading wrapper
    with st.spinner("Executing agentic spatiotemporal extraction..."):
        try:
            update_pipeline_progress(f"Initializing Gemini Client for keyword: '{search_keyword}'", 0.05)
            
            # Execute search, scraping, JSON extraction and cross-referencing
            extracted_df = pipeline.run_spatiotemporal_pipeline(
                keyword=search_keyword,
                num_links=st.session_state.scrape_depth,
                progress_updater=update_pipeline_progress,
                query_depth=st.session_state.query_depth,
                start_date=start_date_val,
                end_date=end_date_val
            )
            
            if not extracted_df.empty:
                update_pipeline_progress(f"Writing spatiotemporal records to worksheet tab '{target_tab}'...", 0.9)
                
                # Save data using adapter: overwrite if user selected "New Query"
                overwrite_sheet = (ingest_mode == "New Query")
                adapters.save_event_data(extracted_df, worksheet_name=target_tab, overwrite=overwrite_sheet)
                
                update_pipeline_progress("Compiling and preparing KML map assets...", 0.95)
                # Generate KML
                kml_str = pipeline.compile_kml_string(extracted_df)
                safe_filename = f"{target_tab.replace(' ', '_').lower()}_{int(time.time())}.kml"
                
                # Save KML using adapter
                try:
                    save_msg = adapters.save_kml_asset(kml_str, safe_filename)
                    update_pipeline_progress(save_msg, 1.0)
                except Exception as kml_err:
                    warning_msg = f"KML Upload Warning: {str(kml_err)}"
                    update_pipeline_progress(warning_msg, 1.0)
                    st.warning("Spatiotemporal events saved to Google Sheet, but KML upload to Google Drive failed. You can still download the KML file locally using the sidebar download button.")
                
                st.toast(f"Success! {len(extracted_df)} spatiotemporal events loaded.", icon="✅")
            else:
                update_pipeline_progress("Pipeline warning: No events extracted from scraped text sources.", 1.0)
                st.toast("No events found. Try expanding search parameters.", icon="⚠️")
                
        except Exception as e:
            err_msg = f"Pipeline execution failed: {str(e)}"
            update_pipeline_progress(err_msg, 1.0)
            st.error(err_msg)
            
    st.session_state.pipeline_running = False

# 9. Query History Selection & Active Sheet Setup
available_sheets = adapters.list_available_queries()
if "selected_sheet" not in st.session_state or st.session_state.selected_sheet not in available_sheets:
    st.session_state.selected_sheet = available_sheets[0] if available_sheets else "Default"

# Display sheet selector at the top of the main area
col_title, col_sheet = st.columns([3, 2])
with col_title:
    st.markdown(f"**Active Workspace Storage:** `{config.GOOGLE_SHEET_NAME if not config.USE_LOCAL_MOCKUP else 'Local CSV'}`")
with col_sheet:
    # Use selectbox to switch sheets
    selected_sheet = st.selectbox(
        "📂 Active Query History / Worksheet Tab",
        options=available_sheets,
        key="selected_sheet_selector",
        index=available_sheets.index(st.session_state.selected_sheet) if st.session_state.selected_sheet in available_sheets else 0,
        help="Select a worksheet tab to display historical queries, or write to it during Ingestion."
    )
    # If the user selected a different sheet, update session state and reload
    if selected_sheet != st.session_state.selected_sheet:
        st.session_state.selected_sheet = selected_sheet
        st.rerun()

# Add sheet re-titling expander below the main selector row
with st.expander("✏️ Rename / Delete Active Worksheet Tab"):
    col_rn_input, col_rn_btn, col_del_chk, col_del_btn = st.columns([2.5, 1, 1, 1])
    with col_rn_input:
        new_sheet_name = st.text_input(
            "New Worksheet Name", 
            value=st.session_state.selected_sheet,
            label_visibility="collapsed",
            placeholder="Enter new sheet tab name"
        )
    with col_rn_btn:
        if st.button("Apply New Name", type="secondary", use_container_width=True):
            if new_sheet_name.strip() and new_sheet_name.strip() != st.session_state.selected_sheet:
                try:
                    old_name = st.session_state.selected_sheet
                    sanitized_new_name = adapters.sanitize_worksheet_name(new_sheet_name)
                    adapters.rename_worksheet(old_name, sanitized_new_name)
                    st.session_state.selected_sheet = sanitized_new_name
                    st.toast(f"Renamed sheet to '{sanitized_new_name}' successfully!", icon="✅")
                    st.rerun()
                except Exception as e:
                    st.error(f"Rename failed: {e}")
    with col_del_chk:
        confirm_del = st.checkbox("Confirm delete", key="confirm_delete_sheet_cb", help="Check this to enable the delete button")
    with col_del_btn:
        if st.button("Delete Sheet", type="primary", use_container_width=True, disabled=not confirm_del):
            try:
                old_name = st.session_state.selected_sheet
                adapters.delete_worksheet(old_name)
                
                # Fetch fresh list of sheets and switch
                available_sheets = adapters.list_available_queries()
                st.session_state.selected_sheet = available_sheets[0] if available_sheets else "Default"
                
                st.toast(f"Deleted sheet '{old_name}' successfully!", icon="🗑️")
                st.rerun()
            except Exception as e:
                st.error(f"Delete failed: {e}")

# Load records from the selected sheet
try:
    events_df = adapters.load_event_data(st.session_state.selected_sheet)
except Exception as e:
    st.error(f"Failed to load records from storage adapter: {e}")
    events_df = pd.DataFrame()

# 10. Navigation Tabs Setup
tab_dashboard, tab_settings = st.tabs(["🗺️ Dashboard & Map", "⚙️ Connection Settings"])

with tab_dashboard:
    # 11. Dashboard Layout and KPIs
    kpi1, kpi2, kpi3, kpi4 = st.columns(4)
    
    total_records = len(events_df)
    min_date, max_date = "N/A", "N/A"
    if not events_df.empty and "Timestamp" in events_df.columns:
        try:
            # Sort and clean timestamps for metrics
            clean_dates = pd.to_datetime(events_df["Timestamp"], errors="coerce").dropna()
            if not clean_dates.empty:
                min_date = clean_dates.min().strftime("%b %d, %Y")
                max_date = clean_dates.max().strftime("%b %d, %Y")
        except Exception:
            pass
            
    with kpi1:
        render_metric_card("Total Event Points", f"{total_records} Placemarks", "Extracted spatiotemporal pins")
    with kpi2:
        date_range_str = f"{min_date} - {max_date}" if min_date != "N/A" else "No Data"
        render_metric_card("Spatiotemporal Range", date_range_str, "Earliest to latest recorded event")
    with kpi3:
        # Estimate clustering by coordinate groupings
        clusters = 0
        if not events_df.empty:
            clusters = events_df.groupby([events_df["Latitude"].round(1), events_df["Longitude"].round(1)]).ngroups
        render_metric_card("Unique Geographic Clusters", f"{clusters} Hubs", "Distinct general locations")
    with kpi4:
        active_adapter_txt = "Local CSV Store" if config.USE_LOCAL_MOCKUP else "Google Sheet Sync"
        render_metric_card("Active Adapter Storage", active_adapter_txt, f"Target: {'data_store.csv' if config.USE_LOCAL_MOCKUP else config.GOOGLE_SHEET_NAME}")

    # 12. Main Panels: Map Visualization & Details Card
    c_left, c_right = st.columns([5, 3])
    selected_row_details = None
    
    with c_left:
        st.markdown("""
        <div class="chart-wrap">
            <div class="chart-title">WebGL Map Viewer</div>
            <div class="chart-subtitle">Hover over markers to view tooltips. Click markers to reveal dynamic detailed narration in the sidebar panel.</div>
        """, unsafe_allow_html=True)
        
        if not events_df.empty:
            # Ensure coordinates are float type
            map_df = events_df.copy()
            map_df["Latitude"] = pd.to_numeric(map_df["Latitude"], errors="coerce")
            map_df["Longitude"] = pd.to_numeric(map_df["Longitude"], errors="coerce")
            map_df = map_df.dropna(subset=["Latitude", "Longitude"])
            
            # Configure WebGL pydeck ScatterplotLayer
            layer = pdk.Layer(
                "ScatterplotLayer",
                data=map_df,
                get_position="[Longitude, Latitude]",
                get_color="[37, 99, 235, 180]" if not IS_DARK else "[79, 133, 255, 200]",
                get_radius=100000,
                pickable=True,
                auto_highlight=True,
            )
            
            view_state = pdk.ViewState(
                latitude=map_df["Latitude"].mean() if not map_df.empty else 20.0,
                longitude=map_df["Longitude"].mean() if not map_df.empty else 0.0,
                zoom=1.5,
                pitch=0,
            )
            
            r = pdk.Deck(
                layers=[layer],
                initial_view_state=view_state,
                tooltip={
                    "html": "<b>{Title}</b><br/>Date: {Timestamp}<br/>{Summary}",
                    "style": {
                        "backgroundColor": "#18181b",
                        "color": "#fafafa",
                        "border": "1px solid #27272a",
                        "fontSize": "0.75rem",
                        "fontFamily": "sans-serif"
                    }
                }
            )
            
            select_event = st.pydeck_chart(r, on_select="rerun", selection_mode="single-object")
            
            if select_event and "selection" in select_event:
                objects = select_event["selection"].get("objects", [])
                if objects:
                    selected_row_details = objects[0]
        else:
            st.info("No spatiotemporal data records available yet. Run the ingestion pipeline in the sidebar to populate the map.")
            
        st.markdown("</div>", unsafe_allow_html=True)
        
    with c_right:
        st.markdown("### 📍 Location Details")
        if selected_row_details:
            st.markdown(f"""
            <div class="detail-card">
                <div class="detail-title">{selected_row_details.get('Title', 'Unknown Event')}</div>
                <div class="detail-meta">📅 <b>Date:</b> {selected_row_details.get('Timestamp', 'N/A')}</div>
                <div class="detail-meta">🌐 <b>Coords:</b> Lat {selected_row_details.get('Latitude', 0.0):.4f}, Lon {selected_row_details.get('Longitude', 0.0):.4f}</div>
                <div class="detail-desc">{selected_row_details.get('Summary', '')}</div>
            </div>
            """, unsafe_allow_html=True)
            
            srcs = selected_row_details.get('Source_URLs', '')
            if srcs:
                st.markdown("**Original Data Sources:**")
                for url in srcs.split(","):
                    url = url.strip()
                    if url.startswith("http"):
                        st.markdown(f"- 🔗 [{url}]({url})")
                    else:
                        st.markdown(f"- {url}")
        else:
            st.caption("Click a marker point on the WebGL map viewer to display detailed event narration and working hyperlinked sources.")
            
        st.markdown("---")
        
        st.markdown("### 💾 Compiled Map Exports")
        if not events_df.empty:
            compiled_kml = pipeline.compile_kml_string(events_df)
            st.download_button(
                label="📥 Download Compiled KML Map File",
                data=compiled_kml,
                file_name=f"agentic_geolayers_{int(time.time())}.kml",
                mime="application/vnd.google-earth.kml+xml",
                use_container_width=True
            )
            
            st.markdown("<br/>", unsafe_allow_html=True)
            with st.expander("🗑️ Advanced Maintenance"):
                if st.button("Delete Local Cache Records", type="secondary", use_container_width=True):
                    # Delete all local cache files matching data_store_*.csv or data_store.csv
                    for f in os.listdir("."):
                        if (f.startswith("data_store_") and f.endswith(".csv")) or f == "data_store.csv":
                            try:
                                os.remove(f)
                            except Exception:
                                pass
                    if os.path.exists(adapters.LOCAL_KML_DIR):
                        for f in os.listdir(adapters.LOCAL_KML_DIR):
                            try:
                                os.remove(os.path.join(adapters.LOCAL_KML_DIR, f))
                            except Exception:
                                pass
                    st.success("Local mockup cache cleared successfully!")
                    st.rerun()
        else:
            st.caption("KML downloads and export options will appear here once spatiotemporal events have been ingested.")

    # 13. Ingested Spatiotemporal Records (Streamlit native dataframe)
    st.markdown("---")
    st.markdown("### 📋 Ingested Spatiotemporal Records")
    if not events_df.empty:
        st.dataframe(
            events_df[["Title", "Timestamp", "Latitude", "Longitude", "Summary", "Source_URLs"]],
            column_config={
                "Title": st.column_config.TextColumn("Title", width="medium"),
                "Timestamp": st.column_config.TextColumn("Timestamp (ISO)", width="small"),
                "Latitude": st.column_config.NumberColumn("Latitude", format="%.4f"),
                "Longitude": st.column_config.NumberColumn("Longitude", format="%.4f"),
                "Summary": st.column_config.TextColumn("Summary Narrative", width="large"),
                "Source_URLs": st.column_config.LinkColumn("Source URLs", help="Clickable link to original source"),
            },
            use_container_width=True,
            hide_index=True
        )
    else:
        st.info("Spatiotemporal events database is empty. Trigger ingestion in the sidebar to populate records.")

with tab_settings:
    st.markdown("## ⚙️ Connection & Integration Settings")
    st.markdown("Manage your API keys, Google credentials, and storage mode settings.")
    
    # Toggle for Local Mockup Mode
    use_mockup_form = st.toggle(
        "Use Local Mockup Mode (Bypasses Google Sheets & Google Drive sync)", 
        value=st.session_state.config_use_mockup
    )
    
    st.markdown("### 🔌 API Keys & Target Files")
    gemini_key_form = st.text_input(
        "Gemini API Key", 
        value=st.session_state.config_gemini_key, 
        type="password", 
        help="API Key for Google GenAI SDK (Gemini 2.5 Flash)"
    )
    sheet_name_form = st.text_input(
        "Google Sheet Name", 
        value=st.session_state.config_sheet_name, 
        help="Target Google Sheet filename where records will sync"
    )
    drive_folder_form = st.text_input(
        "Google Drive Folder ID", 
        value=st.session_state.config_drive_folder, 
        help="Folder ID on Google Drive to upload KML outputs"
    )
    
    # credentials.json status and uploader
    st.markdown("### 🔑 Google Service Account Credentials")
    creds_exist = os.path.exists("credentials.json")
    client_email = "Unknown"
    if creds_exist:
        try:
            with open("credentials.json", "r") as f:
                data = json.load(f)
                client_email = data.get("client_email", "Unknown")
        except Exception:
            pass
            
    if creds_exist:
        st.success(f"🟢 `credentials.json` is present at the project root.\n\n**Service Account Email:** `{client_email}`")
    else:
        st.warning("🔴 `credentials.json` is missing. Live Cloud Production Mode requires this file.")
        
    uploaded_file = st.file_uploader("Upload new credentials.json", type=["json"])
    
    # Buttons for Save / Cancel
    st.markdown("<br/>", unsafe_allow_html=True)
    col_save, col_cancel = st.columns(2)
    
    with col_save:
        if st.button("💾 Save Configurations", type="primary", use_container_width=True):
            if uploaded_file is not None:
                with open("credentials.json", "wb") as f:
                    f.write(uploaded_file.getbuffer())
                    
            save_config_to_env(gemini_key_form, sheet_name_form, drive_folder_form, use_mockup_form)
            
            # Update in-memory configurations
            config.GEMINI_API_KEY = gemini_key_form
            config.GOOGLE_SHEET_NAME = sheet_name_form
            config.GOOGLE_DRIVE_FOLDER_ID = drive_folder_form
            config.USE_LOCAL_MOCKUP = use_mockup_form
            
            # Sync session state
            st.session_state.config_gemini_key = gemini_key_form
            st.session_state.config_sheet_name = sheet_name_form
            st.session_state.config_drive_folder = drive_folder_form
            st.session_state.config_use_mockup = use_mockup_form
            
            # Run Diagnostics
            with st.spinner("Verifying connection settings..."):
                st.session_state.verification_results = check_connections()
                
            st.success("Configurations updated successfully!")
            st.rerun()
            
    with col_cancel:
        if st.button("❌ Cancel Changes", use_container_width=True):
            st.session_state.config_gemini_key = config.GEMINI_API_KEY
            st.session_state.config_sheet_name = config.GOOGLE_SHEET_NAME
            st.session_state.config_drive_folder = config.GOOGLE_DRIVE_FOLDER_ID
            st.session_state.config_use_mockup = config.USE_LOCAL_MOCKUP
            st.session_state.verification_results = None
            st.toast("Changes discarded.")
            st.rerun()
            
    # Connection Diagnostics Results
    if st.session_state.verification_results is not None:
        st.markdown("---")
        st.markdown("### 🔍 Connection Diagnostics Results")
        results = st.session_state.verification_results
        
        # Gemini API Status
        gem_ok = results["gemini"]["ok"]
        gem_badge = "badge-green" if gem_ok else "badge-red"
        st.markdown(f"**Gemini API Integration:** <span class='badge {gem_badge}'>{'Connected' if gem_ok else 'Failed'}</span>", unsafe_allow_html=True)
        st.caption(results["gemini"]["msg"])
        
        # Sheets Status
        sheet_ok = results["sheets"]["ok"]
        sheet_badge = "badge-green" if sheet_ok else "badge-red"
        st.markdown(f"**Google Sheets Integration:** <span class='badge {sheet_badge}'>{'Synced' if sheet_ok else 'Failed'}</span>", unsafe_allow_html=True)
        st.caption(results["sheets"]["msg"])
        
        # Drive Status
        drive_ok = results["drive"]["ok"]
        drive_badge = "badge-green" if drive_ok else "badge-red"
        st.markdown(f"**Google Drive Integration:** <span class='badge {drive_badge}'>{'Synced' if drive_ok else 'Failed'}</span>", unsafe_allow_html=True)
        st.caption(results["drive"]["msg"])

    # Setup Guide Documentation
    st.markdown("---")
    with st.expander("📖 Step-by-Step Setup & Integration Guide"):
        st.markdown("""
        ### 1. How to get a Gemini API Key
        1. Visit [Google AI Studio](https://aistudio.google.com/).
        2. Sign in with your Google account.
        3. Click the **Get API Key** button on the left sidebar.
        4. Click **Create API Key** and copy it into the **Gemini API Key** input field above.
        
        ### 2. How to set up Google Service Account Credentials
        To save data to Google Sheets or upload maps to Google Drive, you need a Service Account credentials key file:
        1. Go to the [Google Cloud Console](https://console.cloud.google.com/).
        2. Create a new project or select an existing one.
        3. Enable the **Google Sheets API** and **Google Drive API** by searching for them in the APIs Library.
        4. Go to **IAM & Admin** > **Service Accounts** > click **Create Service Account**.
        5. Provide a name, click **Create and Continue**, and select **Done**.
        6. Click on the newly created Service Account > Go to the **Keys** tab > **Add Key** > **Create New Key** > Select **JSON** > click **Create**.
        7. A JSON key file will be downloaded. Drag and drop this file into the **Upload new credentials.json** field above.
        
        ### 3. Sharing Requirement (CRITICAL)
        Google APIs require you to share access with your service account email address just like a regular user:
        - Open the credentials JSON file or check the presence email indicator above to find your Service Account Email (e.g., `your-account@project-id.iam.gserviceaccount.com`).
        - Open the target Google Sheet in your web browser, click the **Share** button, paste the email address, select **Editor** permissions, and click **Share**.
        - Open the target Google Drive folder in your browser, click **Share**, paste the email address, select **Editor** permissions, and click **Share**.
        
        ### 4. How to find the Google Drive Folder ID
        1. Open the target folder in your web browser.
        2. Look at the URL in the address bar. It will look like this: `https://drive.google.com/drive/folders/1abc12345xyz67890...`
        3. The string of letters and numbers after `/folders/` is your **Google Drive Folder ID**. Copy it into the input field above.
        """)
