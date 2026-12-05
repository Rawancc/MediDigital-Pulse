from __future__ import annotations

from itertools import product
from html import escape as html_escape
from pathlib import Path
from typing import Any

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st


# ---------------------------------------------------------------------------
# MediDigital Pulse — local portfolio dashboard
# Reads the curated CSV produced by src/transform_data.py. It does not call
# AWS or modify any source data; the dashboard is a read-only presentation.
# ---------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parent
CURATED_FILE = ROOT / "data" / "curated" / "medidigital_observations.csv"
STAGING_FILE = ROOT / "data" / "staging" / "world_bank_observations.csv"
KEY_COLUMNS = ["country_code", "indicator_code", "year"]
REQUIRED_COLUMNS = {
    "country_code",
    "country_name",
    "indicator_code",
    "indicator_name",
    "year",
    "value",
    "unit",
    "source_organization",
    "observation_status",
    "retrieved_at_utc",
    "source_url",
}
COUNTRY_ORDER = ["EGY", "ITA", "LBY", "MAR", "TUN"]
COUNTRY_LABELS = {
    "EGY": "Egypt",
    "ITA": "Italy",
    "LBY": "Libya",
    "MAR": "Morocco",
    "TUN": "Tunisia",
}
# Consistent country colors across every chart.
COUNTRY_COLORS = {
    "Egypt": "#F1E5CC",      # warm cream
    "Italy": "#C4A66A",      # muted champagne bronze
    "Libya": "#16A078",      # emerald
    "Morocco": "#D84A55",    # ruby red
    "Tunisia": "#7776D8",    # indigo
}
INDICATOR_ORDER = [
    "IT.NET.USER.ZS",
    "IT.NET.BBND.P2",
    "IT.CEL.SETS.P2",
    "IT.NET.SECR.P6",
]
INDICATOR_SHORT = {
    "IT.NET.USER.ZS": "Internet users",
    "IT.NET.BBND.P2": "Fixed broadband",
    "IT.CEL.SETS.P2": "Mobile subscriptions",
    "IT.NET.SECR.P6": "Secure servers",
}

st.set_page_config(
    page_title="MediDigital Pulse | Digital Connectivity Explorer",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
      @import url('https://fonts.googleapis.com/css2?family=Playfair+Display:wght@400;500;600;700;800&display=swap');

      :root {
        --mdp-black: #070707;
        --mdp-panel: #10100F;
        --mdp-panel-2: #15130F;
        --mdp-gold: #D6AD58;
        --mdp-gold-light: #F3D995;
        --mdp-ivory: #F1E8D7;
        --mdp-muted: #B8AD9A;
        --primary-color: #F1E8D7;
      }

      /* Keep every visible text control in the original Playfair Display font. */
      html, body, .stApp,
      .stApp *:not(svg):not(svg *):not(.material-symbols-rounded):not(.material-icons):not([data-testid="stIconMaterial"]),
      [data-testid="stSidebar"] *:not(svg):not(svg *):not(.material-symbols-rounded):not(.material-icons):not([data-testid="stIconMaterial"]),
      [data-baseweb] *:not(svg):not(svg *):not(.material-symbols-rounded):not(.material-icons):not([data-testid="stIconMaterial"]) {
        font-family: 'Playfair Display', Georgia, serif !important;
      }
      .stApp, [data-testid="stAppViewContainer"], .main {
        background: var(--mdp-black) !important;
        color: var(--mdp-ivory) !important;
      }
      [data-testid="stHeader"] { background: rgba(7,7,7,.96) !important; }
      [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #10100F 0%, #090909 100%) !important;
        border-right: 1px solid rgba(214,173,88,.26);
      }
      [data-testid="stSidebar"] * { color: var(--mdp-ivory); }
      .block-container { padding-top: 1.5rem; padding-bottom: 3rem; max-width: 1540px; }

      .hero {
        padding: 1.65rem 1.8rem;
        border: 1px solid rgba(214,173,88,.54);
        border-radius: 18px;
        margin-bottom: 1.1rem;
        background:
          radial-gradient(circle at 88% 14%, rgba(214,173,88,.16), transparent 34%),
          linear-gradient(112deg, #17130C 0%, #0D0D0C 58%, #15110B 100%);
        box-shadow: 0 14px 40px rgba(0,0,0,.35), inset 0 1px 0 rgba(243,217,149,.12);
      }
      .eyebrow {
        text-transform: uppercase; letter-spacing: .18em; font-size: .72rem;
        font-weight: 700; color: var(--mdp-gold-light); margin-bottom: .5rem;
      }
      .hero h1 {
        font-size: clamp(2rem, 3.3vw, 2.9rem); line-height: 1.12;
        margin: 0 0 .45rem 0; color: #F5DFA9; letter-spacing: .01em;
      }
      .hero p { font-size: 1rem; color: #D8CEBC; margin: 0; max-width: 940px; }
      h1, h2, h3, h4 { color: #E8C77F !important; letter-spacing: .01em; }
      p, label, .stMarkdown, .stCaption, [data-testid="stMetricLabel"] p {
        color: var(--mdp-ivory);
      }
      .small-note { font-size: .83rem; color: var(--mdp-muted); }
      .section-note { margin-top: -.5rem; margin-bottom: .8rem; color: var(--mdp-muted); font-size: .9rem; }

      .kpi-card {
        min-height: 126px;
        padding: 1.05rem 1.15rem 1rem;
        border-radius: 16px;
        border: 1px solid rgba(255,228,164,.72);
        background: linear-gradient(132deg, #624311 0%, #A87820 35%, #D6AD58 68%, #F1D991 100%);
        box-shadow: 0 9px 26px rgba(174,126,35,.18), inset 0 1px 0 rgba(255,247,218,.5);
        position: relative;
        overflow: hidden;
      }
      .kpi-card:after {
        content: ""; position: absolute; inset: 0;
        background: linear-gradient(115deg, transparent 12%, rgba(255,255,255,.14) 45%, transparent 72%);
        pointer-events: none;
      }
      .kpi-label {
        color: #2C210E !important; font-size: .9rem; font-weight: 700;
        letter-spacing: .025em; margin-bottom: .55rem;
      }
      .kpi-value {
        color: #100D07 !important; font-size: clamp(1.9rem, 2.4vw, 2.45rem);
        line-height: 1.05; font-weight: 800; letter-spacing: -.02em;
        font-variant-numeric: tabular-nums;
      }
      .kpi-help { color: #352711 !important; font-size: .75rem; margin-top: .38rem; opacity: .9; }

      .stTabs [data-baseweb="tab-list"] {
        gap: .45rem; border-bottom: 1px solid rgba(214,173,88,.24);
      }
      .stTabs [data-baseweb="tab"] {
        background: #11100E; border: 1px solid rgba(214,173,88,.20);
        border-radius: 10px 10px 0 0; color: #D9CEBB;
        padding: .55rem .95rem;
      }
      .stTabs [aria-selected="true"] {
        color: #F2D48D !important; border-color: rgba(214,173,88,.7) !important;
        background: #1B160D !important;
      }
      div[data-testid="stDataFrame"], div[data-testid="stTable"] {
        border: 1px solid rgba(214,173,88,.18); border-radius: 12px; overflow: hidden;
      }
      div[data-testid="stAlert"] { background: #17140E; border: 1px solid rgba(214,173,88,.3); }
      div[data-testid="stDownloadButton"] button, div[data-testid="stButton"] button {
        border: 1px solid #D6AD58; color: #171108;
        background: linear-gradient(115deg, #B98731, #F1D991);
        border-radius: 10px; font-weight: 700;
      }
      div[data-testid="stDownloadButton"] button:hover, div[data-testid="stButton"] button:hover {
        border-color: #F6E2AE; color: #080705;
        background: linear-gradient(115deg, #D6AD58, #FFE6A5);
      }
      hr { border-color: rgba(214,173,88,.24) !important; }
      a { color: #E3BE6C !important; }
      [data-testid="stToolbar"] { background: transparent !important; }
      .quality-pass {
        display: inline-block; color: #171108; background: linear-gradient(110deg,#C69A45,#F0D58F);
        border-radius: 20px; padding: .12rem .55rem; font-size: .72rem;
        font-weight: 800; letter-spacing: .06em; margin-right: .35rem;
      }
      .quality-fail {
        display: inline-block; color: #FFF0EE; background: #9B3039;
        border-radius: 20px; padding: .12rem .55rem; font-size: .72rem;
        font-weight: 800; letter-spacing: .06em; margin-right: .35rem;
      }

      /* --- Cream and gold controls: Streamlit / BaseWeb widgets --- */
      /* Multi-select outer control and country input field. */
      [data-testid="stSidebar"] [data-testid="stMultiSelect"] [data-baseweb="select"],
      [data-testid="stSidebar"] [data-testid="stMultiSelect"] [data-baseweb="select"] > div,
      [data-testid="stSidebar"] [data-testid="stMultiSelect"] [role="combobox"],
      [data-testid="stSidebar"] [data-testid="stSelectbox"] [data-baseweb="select"] > div,
      [data-testid="stSidebar"] [data-testid="stSelectbox"] [role="combobox"] {
        background: linear-gradient(115deg, #F1E8D7 0%, #E9D9B9 58%, #D6AD58 100%) !important;
        background-color: #E9D9B9 !important;
        border-color: #D6AD58 !important;
        color: #21180B !important;
        box-shadow: none !important;
      }
      [data-testid="stSidebar"] [data-testid="stMultiSelect"] [data-baseweb="tag"],
      [data-testid="stSidebar"] [data-testid="stMultiSelect"] [data-baseweb="tag"] > span,
      [data-testid="stSidebar"] [data-testid="stMultiSelect"] [data-baseweb="tag"] > div,
      [data-testid="stSidebar"] [data-baseweb="tag"],
      [data-testid="stSidebar"] [data-baseweb="tag"] > span,
      [data-testid="stSidebar"] [data-baseweb="tag"] > div {
        background: linear-gradient(115deg, #F1E8D7 0%, #E9D9B9 100%) !important;
        background-color: #E9D9B9 !important;
        border: 1px solid #D6AD58 !important;
        border-radius: 7px !important;
        color: #21180B !important;
      }
      [data-testid="stSidebar"] [data-testid="stMultiSelect"] [data-baseweb="tag"] *,
      [data-testid="stSidebar"] [data-baseweb="tag"] * {
        color: #21180B !important;
        fill: #21180B !important;
        font-family: 'Playfair Display', Georgia, serif !important;
      }
      [data-testid="stSidebar"] [data-testid="stMultiSelect"] input,
      [data-testid="stSidebar"] [data-baseweb="select"] input {
        color: #21180B !important;
        caret-color: #21180B !important;
      }
      [data-testid="stSidebar"] [data-testid="stMultiSelect"] input::placeholder,
      [data-testid="stSidebar"] [data-baseweb="select"] input::placeholder {
        color: #665333 !important;
      }
      /* Dropdowns are rendered in a popover/portal, outside the sidebar wrapper. */
      [data-baseweb="popover"],
      [data-baseweb="popover"] > div,
      [data-baseweb="popover"] ul[role="listbox"],
      [data-baseweb="menu"],
      [role="listbox"] {
        background: linear-gradient(145deg, #F1E8D7 0%, #E9D9B9 58%, #D6AD58 100%) !important;
        background-color: #E9D9B9 !important;
        border-color: #D6AD58 !important;
        color: #21180B !important;
      }
      [data-baseweb="popover"] [role="option"],
      [role="listbox"] [role="option"] {
        background: transparent !important;
        color: #21180B !important;
        font-family: 'Playfair Display', Georgia, serif !important;
      }
      [data-baseweb="popover"] [role="option"]:hover,
      [data-baseweb="popover"] [role="option"][aria-selected="true"],
      [data-baseweb="popover"] [role="option"][data-highlighted="true"],
      [role="listbox"] [role="option"]:hover,
      [role="listbox"] [role="option"][aria-selected="true"] {
        background: linear-gradient(115deg, #B98731 0%, #D6AD58 58%, #F1D991 100%) !important;
        color: #21180B !important;
      }
      [data-baseweb="popover"] [role="option"] *,
      [role="listbox"] [role="option"] * {
        color: #21180B !important;
      }

      /* Force the selected country chips to cream, including BaseWeb's nested token wrappers. */
      .st-key-country_filter [data-baseweb="tag"],
      .st-key-country_filter [data-baseweb="tag"] > span,
      .st-key-country_filter [data-baseweb="tag"] > div,
      .st-key-country_filter [data-baseweb="tag"] > span > div,
      .st-key-country_filter [data-baseweb="tag"] > span > div > div {
        background: linear-gradient(115deg, #F1E8D7 0%, #E9D9B9 58%, #D6AD58 100%) !important;
        background-color: #E9D9B9 !important;
        border-color: #D6AD58 !important;
        color: #21180B !important;
        box-shadow: none !important;
      }
      .st-key-country_filter [data-baseweb="tag"] *,
      .st-key-country_filter [data-baseweb="tag"] svg {
        color: #21180B !important;
        fill: #21180B !important;
      }

      /* The Streamlit accent color controls the filled section of the range slider.
         The project config also sets theme.primaryColor to the same cream. */
      .st-key-year_range_filter,
      .st-key-year_range_filter [data-baseweb="slider"] {
        --primary-color: #F1E8D7 !important;
        --theme-primary-color: #F1E8D7 !important;
      }
      .st-key-year_range_filter [data-baseweb="slider"] > div > div,
      .st-key-year_range_filter [data-baseweb="slider"] [role="progressbar"],
      .st-key-year_range_filter [data-baseweb="slider"] [class*="track"],
      .st-key-year_range_filter [data-baseweb="slider"] [class*="Track"] {
        background-color: #F1E8D7 !important;
        background: #F1E8D7 !important;
      }

      /* Slider rail, selected range and handles: cream, not Streamlit teal. */
      [data-testid="stSlider"] [data-baseweb="slider"] [role="progressbar"],
      [data-testid="stSlider"] [data-baseweb="slider"] [aria-hidden="true"],
      [data-testid="stSlider"] [data-baseweb="slider"] [class*="track"],
      [data-testid="stSlider"] [data-baseweb="slider"] [class*="rail"],
      [data-testid="stSlider"] [data-baseweb="slider"] div[style*="background-color"],
      [data-testid="stSlider"] [data-baseweb="slider"] div[style*="background:"] {
        background: #F1E8D7 !important;
        background-color: #F1E8D7 !important;
      }
      [data-testid="stSlider"] [data-baseweb="slider"] [role="slider"] {
        background: #F1E8D7 !important;
        background-color: #F1E8D7 !important;
        border: 2px solid #D6AD58 !important;
        box-shadow: 0 0 0 2px rgba(241,232,215,.16) !important;
      }
      [data-testid="stSlider"] [data-baseweb="slider"] [role="slider"]:focus {
        outline: 2px solid #F1E8D7 !important;
        outline-offset: 2px !important;
      }

      /* Gold-gradient notices instead of the default navy/blue info panel. */
      .gold-notice {
        background: linear-gradient(118deg, #624311 0%, #A87820 34%, #D6AD58 68%, #F1D991 100%) !important;
        color: #21180B !important;
        border: 1px solid rgba(255,235,181,.82) !important;
        border-radius: 12px !important;
        padding: 1rem 1.1rem !important;
        box-shadow: 0 8px 24px rgba(174,126,35,.16), inset 0 1px 0 rgba(255,247,218,.42) !important;
        line-height: 1.55 !important;
      }
      .gold-notice * {
        color: #21180B !important;
        font-family: 'Playfair Display', Georgia, serif !important;
      }
      div[data-testid="stAlert"] {
        background: linear-gradient(118deg, #624311 0%, #A87820 34%, #D6AD58 68%, #F1D991 100%) !important;
        border: 1px solid rgba(255,235,181,.82) !important;
        border-radius: 12px !important;
      }
      div[data-testid="stAlert"] > div { background: transparent !important; }
      div[data-testid="stAlert"] p,
      div[data-testid="stAlert"] span,
      div[data-testid="stAlert"] svg { color: #21180B !important; fill: #21180B !important; }

      /* FINAL OVERRIDES: selected multiselect chips must be cream, never teal. */
      [data-testid="stSidebar"] .stMultiSelect [data-baseweb="tag"],
      [data-testid="stSidebar"] [data-testid="stMultiSelect"] [data-baseweb="tag"],
      [data-testid="stSidebar"] .st-key-country_filter [data-baseweb="tag"],
      .st-key-country_filter [data-baseweb="tag"] {
        background: linear-gradient(115deg, #F7F0E3 0%, #E9D9B9 58%, #D6AD58 100%) !important;
        background-color: #E9D9B9 !important;
        border: 1px solid #D6AD58 !important;
        color: #21180B !important;
        opacity: 1 !important;
      }
      [data-testid="stSidebar"] .stMultiSelect [data-baseweb="tag"] *,
      [data-testid="stSidebar"] [data-testid="stMultiSelect"] [data-baseweb="tag"] *,
      .st-key-country_filter [data-baseweb="tag"] * {
        background: transparent !important;
        background-color: transparent !important;
        color: #21180B !important;
        fill: #21180B !important;
        opacity: 1 !important;
      }
      [data-testid="stSidebar"] .stMultiSelect [data-baseweb="tag"] svg,
      [data-testid="stSidebar"] [data-testid="stMultiSelect"] [data-baseweb="tag"] svg {
        color: #21180B !important;
        fill: #21180B !important;
      }

      /* FINAL TEXT VISIBILITY FIX: BaseWeb selected-country tag labels.
         Keep the chip fill cream/gold and force the actual label glyphs dark.
         -webkit-text-fill-color is included because some BaseWeb builds use it
         independently of the CSS color property. */
      [data-testid="stSidebar"] [data-testid="stMultiSelect"] [data-baseweb="tag"],
      [data-testid="stSidebar"] [data-testid="stMultiSelect"] [data-baseweb="tag"] *,
      [data-testid="stSidebar"] [data-testid="stMultiSelect"] [data-baseweb="tag"] span,
      [data-testid="stSidebar"] [data-testid="stMultiSelect"] [data-baseweb="tag"] div,
      .st-key-country_filter [data-baseweb="tag"],
      .st-key-country_filter [data-baseweb="tag"] * {
        color: #21180B !important;
        -webkit-text-fill-color: #21180B !important;
        opacity: 1 !important;
        visibility: visible !important;
        text-shadow: none !important;
        font-family: 'Playfair Display', Georgia, serif !important;
      }
      [data-testid="stSidebar"] [data-testid="stMultiSelect"] [data-baseweb="tag"] > span,
      .st-key-country_filter [data-baseweb="tag"] > span {
        font-size: .82rem !important;
        line-height: 1.25 !important;
      }

      /* Reliable country selection labels. Streamlit's native BaseWeb chips are
         hidden because their text is not rendering reliably with the custom theme.
         The selected values are re-rendered as normal HTML badges immediately below
         the multiselect, so labels remain visible without depending on BaseWeb internals. */
      .st-key-country_filter [data-baseweb="tag"] {
        display: none !important;
      }
      .mdp-selected-country-wrap {
        display: flex !important;
        flex-wrap: wrap !important;
        align-items: center !important;
        gap: 6px !important;
        margin: 7px 0 2px 0 !important;
        width: 100% !important;
      }
      .mdp-selected-country-chip {
        display: inline-flex !important;
        align-items: center !important;
        justify-content: center !important;
        padding: 5px 10px !important;
        border: 1px solid #D6AD58 !important;
        border-radius: 7px !important;
        background: linear-gradient(115deg, #F7F0E3 0%, #E9D9B9 58%, #D6AD58 100%) !important;
        color: #21180B !important;
        -webkit-text-fill-color: #21180B !important;
        font-family: 'Playfair Display', Georgia, serif !important;
        font-size: .82rem !important;
        font-weight: 500 !important;
        line-height: 1.25 !important;
        white-space: nowrap !important;
        opacity: 1 !important;
        visibility: visible !important;
      }
      .mdp-selected-country-empty {
        margin: 7px 0 2px 0 !important;
        color: #B8AD9A !important;
        font-family: 'Playfair Display', Georgia, serif !important;
        font-size: .8rem !important;
      }

      /* BaseWeb range-slider active rail and both handles. The TOML theme below
         also sets primaryColor to cream, so the component's own accent is cream. */
      [data-testid="stSidebar"] [data-testid="stSlider"] [data-baseweb="slider"] [role="progressbar"],
      [data-testid="stSidebar"] [data-testid="stSlider"] [data-baseweb="slider"] [class*="track"],
      [data-testid="stSidebar"] [data-testid="stSlider"] [data-baseweb="slider"] [class*="Track"],
      [data-testid="stSidebar"] .st-key-year_range_filter [role="progressbar"] {
        background: #F1E8D7 !important;
        background-color: #F1E8D7 !important;
      }
      [data-testid="stSidebar"] [data-testid="stSlider"] [role="slider"] {
        background: #F1E8D7 !important;
        background-color: #F1E8D7 !important;
        border: 2px solid #D6AD58 !important;
      }

      /* Country selector is a popover with checkboxes, not a multiselect input.
         This avoids rendering native selected-token chips/blank boxes entirely. */
      [data-testid="stSidebar"] [data-testid="stPopover"] > button {
        width: 100% !important;
        justify-content: space-between !important;
        background: linear-gradient(115deg, #F1E8D7 0%, #E9D9B9 58%, #D6AD58 100%) !important;
        border: 1px solid #D6AD58 !important;
        color: #21180B !important;
        border-radius: 9px !important;
        font-family: 'Playfair Display', Georgia, serif !important;
      }
      [data-testid="stSidebar"] [data-testid="stPopover"] > button * {
        color: #21180B !important;
        fill: #21180B !important;
        font-family: 'Playfair Display', Georgia, serif !important;
      }
      [data-testid="stPopoverBody"] {
        background: linear-gradient(145deg, #F1E8D7 0%, #E9D9B9 58%, #D6AD58 100%) !important;
        border: 1px solid #D6AD58 !important;
        border-radius: 11px !important;
      }
      [data-testid="stPopoverBody"] [data-testid="stCheckbox"] label,
      [data-testid="stPopoverBody"] [data-testid="stCheckbox"] p,
      [data-testid="stPopoverBody"] [data-testid="stWidgetLabel"] {
        color: #21180B !important;
        -webkit-text-fill-color: #21180B !important;
        font-family: 'Playfair Display', Georgia, serif !important;
      }
      [data-testid="stPopoverBody"] button {
        border-color: #D6AD58 !important;
        background: linear-gradient(115deg, #B98731, #F1D991) !important;
        color: #21180B !important;
      }

    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data(show_spinner="Loading curated observations…")
def load_dataset(file_path: str, last_modified: float) -> pd.DataFrame:
    """Load and lightly type the curated CSV. Blank values remain NaN."""
    del last_modified  # Included in the cache key so edits invalidate the cache.
    frame = pd.read_csv(file_path, dtype={"country_code": "string", "indicator_code": "string"})
    missing_columns = REQUIRED_COLUMNS - set(frame.columns)
    if missing_columns:
        raise ValueError(f"Curated CSV is missing required columns: {sorted(missing_columns)}")

    frame["year"] = pd.to_numeric(frame["year"], errors="coerce").astype("Int64")
    # Empty CSV cells become NaN. We intentionally do not fill them with zero.
    raw_values = frame["value"].astype("string").str.strip()
    numeric_values = pd.to_numeric(raw_values, errors="coerce")
    frame["invalid_numeric_value"] = (
        raw_values.notna() & raw_values.ne("") & numeric_values.isna()
    ).fillna(False)
    frame["value"] = numeric_values
    frame["country_code"] = frame["country_code"].astype(str)
    frame["indicator_code"] = frame["indicator_code"].astype(str)
    frame["country_label"] = frame["country_code"].map(COUNTRY_LABELS).fillna(frame["country_name"])
    frame["indicator_label"] = frame["indicator_code"].map(INDICATOR_SHORT).fillna(frame["indicator_name"])
    return frame


def source_file() -> Path | None:
    if CURATED_FILE.exists():
        return CURATED_FILE
    if STAGING_FILE.exists():
        return STAGING_FILE
    return None


def make_summary(frame: pd.DataFrame) -> pd.DataFrame:
    """Create one concise summary row per country and indicator."""
    rows: list[dict[str, Any]] = []
    if frame.empty:
        return pd.DataFrame()

    for (code, country, indicator, indicator_name, unit), group in frame.groupby(
        ["country_code", "country_label", "indicator_code", "indicator_name", "unit"],
        dropna=False,
        sort=False,
    ):
        available = group.dropna(subset=["value", "year"]).sort_values("year")
        values = available["value"]
        latest = available.iloc[-1] if not available.empty else None
        rows.append(
            {
                "country_code": code,
                "country": country,
                "indicator_code": indicator,
                "indicator": INDICATOR_SHORT.get(indicator, indicator_name),
                "unit": unit,
                "observations": len(group),
                "available": int(group["value"].notna().sum()),
                "missing": int(group["value"].isna().sum()),
                "coverage_pct": (group["value"].notna().mean() * 100) if len(group) else 0.0,
                "minimum": values.min() if not values.empty else None,
                "maximum": values.max() if not values.empty else None,
                "average": values.mean() if not values.empty else None,
                "latest_year": int(latest["year"]) if latest is not None else None,
                "latest_value": float(latest["value"]) if latest is not None else None,
            }
        )
    return pd.DataFrame(rows)


def audit_dataset(frame: pd.DataFrame) -> dict[str, int | bool]:
    """Calculate transparent structural checks for the expected 2000–2025 panel."""
    duplicate_count = int(frame.duplicated(KEY_COLUMNS).sum()) if all(c in frame for c in KEY_COLUMNS) else -1
    invalid_years = int(frame["year"].isna().sum())
    negative_values = int((frame["value"].dropna() < 0).sum())
    malformed_numeric_values = int(frame["invalid_numeric_value"].sum())
    non_finite_values = int(frame["value"].isin([float("inf"), float("-inf")]).sum())
    internet_values = frame.loc[frame["indicator_code"] == "IT.NET.USER.ZS", "value"].dropna()
    internet_out_of_range = int(((internet_values < 0) | (internet_values > 100)).sum())

    expected_countries = set(COUNTRY_LABELS)
    expected_indicators = set(INDICATOR_ORDER)
    expected_keys = set(
        product(expected_countries, expected_indicators, range(2000, 2026))
    )
    observed_keys = set()
    valid_key_rows = frame.dropna(subset=KEY_COLUMNS)
    for row in valid_key_rows[KEY_COLUMNS].itertuples(index=False, name=None):
        country, indicator, year = row
        observed_keys.add((str(country), str(indicator), int(year)))

    missing_combinations = len(expected_keys - observed_keys)
    unexpected_combinations = len(observed_keys - expected_keys)
    return {
        "duplicate_keys": duplicate_count,
        "invalid_years": invalid_years,
        "negative_values": negative_values,
        "malformed_numeric_values": malformed_numeric_values,
        "non_finite_values": non_finite_values,
        "internet_percent_out_of_range": internet_out_of_range,
        "expected_panel_keys": len(expected_keys),
        "observed_unique_keys": len(observed_keys),
        "missing_combinations": missing_combinations,
        "unexpected_combinations": unexpected_combinations,
        "panel_complete": (
            missing_combinations == 0
            and unexpected_combinations == 0
            and duplicate_count == 0
            and invalid_years == 0
        ),
    }


def fmt_number(value: float | int | None, digits: int = 2) -> str:
    if value is None or pd.isna(value):
        return "—"
    return f"{value:,.{digits}f}"


def gold_table(frame: pd.DataFrame) -> pd.io.formats.style.Styler:
    """Apply reliable per-cell bronze-to-gold fills to Streamlit data grids."""
    display = frame.copy()
    styler = display.style.set_properties(
        **{
            "background-color": "#30230F",
            "color": "#F1E8D7",
            "border-color": "#76551F",
            "font-family": "Playfair Display, Georgia, serif",
            "font-size": "12px",
        }
    )
    # Glide-backed st.dataframe supports background-color from Pandas Styler.
    # Use discrete hex fills to create a gold gradient without unsupported
    # CSS background-image/linear-gradient declarations.
    palette = ["#493316", "#71501C", "#9C7028", "#C39442", "#E0BD70", "#F1D991"]

    def cell_style(value: Any, low: float, high: float) -> str:
        if value is None or pd.isna(value):
            return "background-color: #30230F; color: #B8AD9A;"
        try:
            number = float(value)
        except (TypeError, ValueError):
            return "background-color: #30230F; color: #F1E8D7;"
        ratio = 0.5 if high <= low else min(1.0, max(0.0, (number - low) / (high - low)))
        index = min(len(palette) - 1, int(round(ratio * (len(palette) - 1))))
        text_color = "#21180B" if index >= 3 else "#F7EEDB"
        return f"background-color: {palette[index]}; color: {text_color};"

    numeric_columns = list(display.select_dtypes(include=["number", "bool"]).columns)
    for column in numeric_columns:
        values = pd.to_numeric(display[column], errors="coerce").dropna()
        if values.empty:
            continue
        low, high = float(values.min()), float(values.max())
        styler = styler.map(lambda value, lo=low, hi=high: cell_style(value, lo, hi), subset=[column])
    return styler


def style_figure(fig: go.Figure) -> go.Figure:
    """Apply the dashboard's black-and-gold visual system to Plotly charts."""
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#070707",
        plot_bgcolor="#0B0B0A",
        font={"family": "Playfair Display, Georgia, serif", "color": "#F1E8D7", "size": 13},
        legend={"title": {"font": {"color": "#E8C77F"}}, "font": {"color": "#E9DFCD"}, "bgcolor": "rgba(0,0,0,0)"},
        hoverlabel={"bgcolor": "#17130C", "bordercolor": "#D6AD58", "font": {"family": "Playfair Display, Georgia, serif", "color": "#FFF5DF"}},
        title_font={"family": "Playfair Display, Georgia, serif", "color": "#E8C77F"},
    )
    fig.update_xaxes(
        color="#D9CBAF", gridcolor="rgba(214,173,88,.12)",
        linecolor="rgba(214,173,88,.28)", zerolinecolor="rgba(214,173,88,.18)",
        tickfont={"color": "#D9CBAF"}, title_font={"color": "#E8C77F"},
    )
    fig.update_yaxes(
        color="#D9CBAF", gridcolor="rgba(214,173,88,.12)",
        linecolor="rgba(214,173,88,.28)", zerolinecolor="rgba(214,173,88,.18)",
        tickfont={"color": "#D9CBAF"}, title_font={"color": "#E8C77F"},
    )
    return fig


# Load local data with an actionable error if it has not been generated yet.
file_path = source_file()
if file_path is None:
    st.error("Could not find the curated or staging dataset.")
    st.code("Expected: data/curated/medidigital_observations.csv")
    st.info("Run `python src\\transform_data.py` from the project root, then refresh this page.")
    st.stop()

try:
    data = load_dataset(str(file_path), file_path.stat().st_mtime)
except Exception as exc:  # Show a friendly local diagnostic without a traceback.
    st.error(f"Could not load the dataset: {exc}")
    st.stop()

if data.empty:
    st.warning("The selected data file contains no observations.")
    st.stop()

# Sidebar filters.
st.sidebar.markdown("## Explore the dataset")
st.sidebar.caption("Filters update the charts and tables on this page.")
all_countries = [c for c in COUNTRY_ORDER if c in data["country_code"].unique()]
all_countries += sorted(set(data["country_code"].unique()) - set(all_countries))
country_options = {code: COUNTRY_LABELS.get(code, code) for code in all_countries}

# Use a checkbox popover instead of st.multiselect. Streamlit's native multiselect
# creates selected-token chips inside the input; in this dashboard's custom CSS those
# tokens rendered as empty boxes. A popover has no selected-token chips at all.
COUNTRY_STATE_KEY = "mdp_selected_countries"
if COUNTRY_STATE_KEY not in st.session_state:
    st.session_state[COUNTRY_STATE_KEY] = list(all_countries)
for code in all_countries:
    checkbox_key = f"mdp_country_choice_{code}"
    if checkbox_key not in st.session_state:
        st.session_state[checkbox_key] = code in st.session_state[COUNTRY_STATE_KEY]

selected_count = sum(bool(st.session_state.get(f"mdp_country_choice_{code}", False)) for code in all_countries)
with st.sidebar.popover(
    f"Countries · {selected_count}/{len(all_countries)} selected",
    width="stretch",
):
    action_all, action_none = st.columns(2)
    if action_all.button("Select all", key="mdp_select_all_countries", width="stretch"):
        for code in all_countries:
            st.session_state[f"mdp_country_choice_{code}"] = True
    if action_none.button("Clear", key="mdp_clear_countries", width="stretch"):
        for code in all_countries:
            st.session_state[f"mdp_country_choice_{code}"] = False
    for code in all_countries:
        st.checkbox(country_options[code], key=f"mdp_country_choice_{code}")

selected_countries = [
    code for code in all_countries
    if bool(st.session_state.get(f"mdp_country_choice_{code}", False))
]
st.session_state[COUNTRY_STATE_KEY] = selected_countries

# Render the selected values once, as readable HTML badges below the popover button.
if selected_countries:
    selected_country_badges = "".join(
        f"<span class='mdp-selected-country-chip'>{html_escape(country_options[code])}</span>"
        for code in selected_countries
    )
    st.sidebar.markdown(
        f"<div class='mdp-selected-country-wrap' aria-label='Selected countries'>{selected_country_badges}</div>",
        unsafe_allow_html=True,
    )
else:
    st.sidebar.markdown(
        "<div class='mdp-selected-country-empty'>No countries selected</div>",
        unsafe_allow_html=True,
    )

indicator_codes = [c for c in INDICATOR_ORDER if c in data["indicator_code"].unique()]
indicator_codes += sorted(set(data["indicator_code"].unique()) - set(indicator_codes))
selected_indicator = st.sidebar.selectbox(
    "Indicator for trend and comparison",
    options=indicator_codes,
    format_func=lambda code: f"{INDICATOR_SHORT.get(code, code)} · {code}",
)

valid_years = data["year"].dropna().astype(int)
min_year = int(valid_years.min())
max_year = int(valid_years.max())
year_range = st.sidebar.slider(
    "Year range",
    min_value=min_year,
    max_value=max_year,
    value=(min_year, max_year),
    step=1,
    key="year_range_filter",
)
st.sidebar.divider()
st.sidebar.caption(f"Local source file: `{file_path.relative_to(ROOT).as_posix()}`")
st.sidebar.caption("Read-only dashboard · no AWS calls or cloud compute")

filtered = data[
    data["country_code"].isin(selected_countries)
    & data["indicator_code"].eq(selected_indicator)
    & data["year"].between(year_range[0], year_range[1])
].copy()

indicator_row = data.loc[data["indicator_code"] == selected_indicator].head(1)
indicator_name = (
    str(indicator_row.iloc[0]["indicator_name"])
    if not indicator_row.empty
    else INDICATOR_SHORT.get(selected_indicator, selected_indicator)
)
unit = str(indicator_row.iloc[0]["unit"]) if not indicator_row.empty else ""
source_orgs = sorted(data["source_organization"].dropna().astype(str).unique())
retrieved = pd.to_datetime(data["retrieved_at_utc"], errors="coerce", utc=True).max()

# Header.
st.markdown(
    """
    <div class="hero">
      <div class="eyebrow">Digital connectivity · North Africa & Europe</div>
      <h1>MediDigital Pulse</h1>
      <p>Explore how internet access and digital infrastructure have evolved across Egypt, Italy, Libya, Morocco and Tunisia from 2000 to 2025.</p>
    </div>
    """,
    unsafe_allow_html=True,
)
st.caption(
    f"Selected indicator: **{indicator_name}** · Unit: **{unit or 'not specified'}** · "
    f"Source: **World Bank Indicators API**"
)

if not selected_countries:
    st.markdown("<div class='gold-notice'>Select at least one country in the sidebar to view the charts.</div>", unsafe_allow_html=True)
    st.stop()

# KPI values for the active country + indicator + year selection.
selected_total = len(filtered)
selected_available = int(filtered["value"].notna().sum())
selected_missing = int(filtered["value"].isna().sum())
selected_coverage = (selected_available / selected_total * 100) if selected_total else 0
all_panel_coverage = float(data["value"].notna().mean() * 100)

kpi_values = [
    ("Selected observations", f"{selected_total:,}", "Rows in the current selection"),
    ("Values available", f"{selected_available:,}", "Non-missing observations"),
    ("Missing observations", f"{selected_missing:,}", "Source values left blank"),
    ("Selected coverage", f"{selected_coverage:.1f}%", "Available values divided by selected rows"),
]
kpi_columns = st.columns(4)
for column, (label, value, help_text) in zip(kpi_columns, kpi_values):
    with column:
        st.markdown(
            f"<div class='kpi-card'><div class='kpi-label'>{label}</div>"
            f"<div class='kpi-value'>{value}</div><div class='kpi-help'>{help_text}</div></div>",
            unsafe_allow_html=True,
        )

# Main visual sections.
overview_tab, comparison_tab, quality_tab, data_tab = st.tabs(
    ["Trends", "Country comparison", "Data quality", "Data explorer"]
)

with overview_tab:
    st.subheader("Historical trend")
    st.markdown(
        f"<div class='section-note'>Annual observations for {indicator_name}. Blank source observations remain gaps; no values are imputed.</div>",
        unsafe_allow_html=True,
    )
    trend = filtered.sort_values(["country_label", "year"])
    if trend["value"].notna().any():
        fig = px.line(
            trend,
            x="year",
            y="value",
            color="country_label",
            markers=True,
            custom_data=["country_code", "indicator_code", "unit", "observation_status"],
            labels={"year": "Year", "value": unit or "Value", "country_label": "Country"},
            color_discrete_map=COUNTRY_COLORS,
        )
        fig.update_traces(
            connectgaps=False,
            hovertemplate=(
                "<b>%{fullData.name}</b><br>Year: %{x}<br>Value: %{y:,.4g}<br>"
                "Unit: %{customdata[2]}<extra></extra>"
            ),
            line={"width": 3},
            marker={"size": 7},
        )
        fig.update_layout(
            height=460,
            hovermode="x unified",
            legend_title_text="Country",
            margin={"l": 10, "r": 10, "t": 24, "b": 10},
            yaxis_title=unit or "Value",
            xaxis_title="Year",
        )
        fig.update_xaxes(dtick=2, showgrid=False)
        fig.update_yaxes(gridcolor="rgba(214,173,88,.12)", zeroline=False)
        style_figure(fig)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.warning("No non-missing observations exist for the current selection.")

    st.subheader("Latest available observation by country")
    latest = (
        filtered.dropna(subset=["value", "year"])
        .sort_values("year")
        .groupby(["country_code", "country_label"], as_index=False)
        .tail(1)
        .sort_values("value", ascending=True)
    )
    if not latest.empty:
        latest_chart = px.bar(
            latest,
            x="value",
            y="country_label",
            orientation="h",
            color="country_label",
            text=latest["value"].map(lambda v: f"{v:,.3g}"),
            hover_data={"year": True, "unit": True, "value": ":,.5f"},
            labels={"value": unit or "Latest value", "country_label": "Country"},
            color_discrete_map=COUNTRY_COLORS,
        )
        latest_chart.update_traces(textposition="outside", cliponaxis=False)
        latest_chart.update_layout(
            height=340,
            showlegend=False,
            margin={"l": 10, "r": 40, "t": 15, "b": 10},
            xaxis_title=unit or "Latest value",
            yaxis_title="",
        )
        style_figure(latest_chart)
        st.plotly_chart(latest_chart, use_container_width=True)
        years_used = ", ".join(str(int(y)) for y in sorted(latest["year"].dropna().unique()))
        st.caption(
            "Comparison uses each country's latest non-missing value inside the selected year range. "
            f"Latest years represented: {years_used}. Check the year in the table before interpreting rankings."
        )
        latest_display = (
            latest[["country_label", "year", "value", "unit"]]
            .rename(columns={"country_label": "Country", "year": "Latest year", "value": "Latest value", "unit": "Unit"})
            .sort_values("Latest value", ascending=False)
        )
        st.dataframe(gold_table(latest_display), use_container_width=True, hide_index=True)
    else:
        st.info("No latest values are available for this selection.")

with comparison_tab:
    st.subheader("Compare countries for the selected indicator")
    latest_all = (
        data[
            data["indicator_code"].eq(selected_indicator)
            & data["year"].between(year_range[0], year_range[1])
            & data["country_code"].isin(selected_countries)
        ]
        .dropna(subset=["value", "year"])
        .sort_values("year")
        .groupby(["country_code", "country_label"], as_index=False)
        .tail(1)
        .sort_values("value", ascending=False)
    )
    if not latest_all.empty:
        fig_compare = px.bar(
            latest_all,
            x="country_label",
            y="value",
            color="country_label",
            text=latest_all["value"].map(lambda v: f"{v:,.3g}"),
            hover_data={"year": True, "unit": True},
            labels={"country_label": "Country", "value": unit or "Latest value"},
            color_discrete_map=COUNTRY_COLORS,
        )
        fig_compare.update_traces(textposition="outside", cliponaxis=False)
        fig_compare.update_layout(
            height=430,
            showlegend=False,
            margin={"l": 10, "r": 10, "t": 20, "b": 10},
            xaxis_title="Country",
            yaxis_title=unit or "Latest value",
        )
        style_figure(fig_compare)
        st.plotly_chart(fig_compare, use_container_width=True)
        st.caption("Latest non-missing value per country within your selected year range. Years may differ by country.")
    else:
        st.info("No comparable non-missing values are available for the selected countries and years.")

    summary = make_summary(
        data[
            data["indicator_code"].eq(selected_indicator)
            & data["country_code"].isin(selected_countries)
            & data["year"].between(year_range[0], year_range[1])
        ]
    )
    st.subheader("Country-level statistics")
    if not summary.empty:
        display_summary = summary[
            ["country", "observations", "available", "missing", "coverage_pct", "minimum", "maximum", "average", "latest_year", "latest_value"]
        ].rename(
            columns={
                "country": "Country",
                "observations": "Observations",
                "available": "Available",
                "missing": "Missing",
                "coverage_pct": "Coverage (%)",
                "minimum": "Minimum",
                "maximum": "Maximum",
                "average": "Average",
                "latest_year": "Latest year",
                "latest_value": "Latest value",
            }
        )
        st.dataframe(gold_table(display_summary), use_container_width=True, hide_index=True)

with quality_tab:
    st.subheader("Dataset-wide quality checks")
    audit = audit_dataset(data)
    duplicates_ok = audit["duplicate_keys"] == 0
    years_ok = audit["invalid_years"] == 0
    negatives_ok = audit["negative_values"] == 0 and audit["non_finite_values"] == 0
    numeric_ok = audit["malformed_numeric_values"] == 0
    internet_ok = audit["internet_percent_out_of_range"] == 0
    panel_ok = bool(audit["panel_complete"])

    checks = [
        ("Unique observation keys", duplicates_ok, f"{audit['duplicate_keys']} duplicate keys"),
        ("Valid year fields", years_ok, f"{audit['invalid_years']} invalid years"),
        ("Numeric values are parseable", numeric_ok, f"{audit['malformed_numeric_values']} malformed nonblank values"),
        ("No negative or non-finite values", negatives_ok, f"{audit['negative_values']} negative; {audit['non_finite_values']} non-finite"),
        ("Internet-use percentage within 0–100", internet_ok, f"{audit['internet_percent_out_of_range']} values outside range"),
        ("Expected 5 × 4 × 26 panel present", panel_ok, f"{audit['observed_unique_keys']} / {audit['expected_panel_keys']} keys; {audit['missing_combinations']} missing combinations"),
    ]
    for label, passed, detail in checks:
        c1, c2 = st.columns([2, 3])
        badge_class = "quality-pass" if passed else "quality-fail"
        badge_text = "PASS" if passed else "REVIEW"
        c1.markdown(
            f"<span class='{badge_class}'>{badge_text}</span><strong>{label}</strong>",
            unsafe_allow_html=True,
        )
        c2.caption(detail)

    q1, q2, q3 = st.columns(3)
    q1.metric("Dataset coverage", f"{all_panel_coverage:.1f}%")
    q2.metric("Missing values", f"{int(data['value'].isna().sum()):,}")
    q3.metric("Distinct country-indicator pairs", f"{data.groupby(['country_code', 'indicator_code']).ngroups:,}")

    st.markdown(
        "<div class='gold-notice'>Missing observations are expected in the source and are not counted as "
        "invalid records. They remain blank/NaN throughout the dashboard; no zero-filling or "
        "interpolation is performed.</div>",
        unsafe_allow_html=True,
    )

    st.subheader("Completeness by country and indicator")
    completeness = (
        data.assign(is_available=data["value"].notna().astype(int))
        .groupby(["country_label", "indicator_label"], as_index=False)
        .agg(coverage_pct=("is_available", "mean"), observations=("is_available", "size"))
    )
    completeness["coverage_pct"] *= 100
    if not completeness.empty:
        heat = completeness.pivot(index="country_label", columns="indicator_label", values="coverage_pct")
        heat = heat.reindex([COUNTRY_LABELS.get(c, c) for c in all_countries if COUNTRY_LABELS.get(c, c) in heat.index])
        heat_fig = px.imshow(
            heat,
            text_auto=".0f",
            aspect="auto",
            zmin=0,
            zmax=100,
            color_continuous_scale=[
                [0.00, "#17130C"],
                [0.30, "#5A421D"],
                [0.65, "#B98731"],
                [1.00, "#F1D991"],
            ],
            labels={"x": "Indicator", "y": "Country", "color": "Coverage (%)"},
        )
        heat_fig.update_layout(height=370, margin={"l": 10, "r": 10, "t": 20, "b": 10})
        style_figure(heat_fig)
        st.plotly_chart(heat_fig, use_container_width=True)

    st.caption(
        "These checks are dashboard-level structural checks. The transformation and Lambda quality reports remain the authoritative pipeline validation artifacts."
    )

with data_tab:
    st.subheader("Filtered observations")
    table = filtered.copy()
    table["value"] = table["value"].round(6)
    observations_display = table[
        [
            "country_code", "country_name", "indicator_code", "indicator_name",
            "year", "value", "unit", "source_organization", "observation_status",
        ]
    ].sort_values(["country_code", "indicator_code", "year"])
    st.dataframe(gold_table(observations_display), use_container_width=True, hide_index=True)
    csv_bytes = filtered.drop(columns=["country_label", "indicator_label"], errors="ignore").to_csv(index=False).encode("utf-8")
    st.download_button(
        "Download filtered observations (CSV)",
        data=csv_bytes,
        file_name="medidigital_pulse_filtered_observations.csv",
        mime="text/csv",
    )

    st.subheader("Indicator reference")
    catalog = (
        data[["indicator_code", "indicator_name", "unit"]]
        .drop_duplicates()
        .sort_values("indicator_code")
        .rename(columns={"indicator_code": "Code", "indicator_name": "Indicator", "unit": "Unit"})
    )
    st.dataframe(gold_table(catalog), use_container_width=True, hide_index=True)

# Source transparency and refresh timestamp.
st.divider()
footer_left, footer_right = st.columns([3, 2])
with footer_left:
    st.markdown("**Data source:** [World Bank Indicators API · project countries and indicators](https://api.worldbank.org/v2/country/EGY;ITA;LBY;MAR;TUN/indicator/IT.NET.USER.ZS;IT.NET.BBND.P2;IT.CEL.SETS.P2;IT.NET.SECR.P6?source=2&date=2000:2025&format=json&per_page=1000) · Indicator metadata and source organizations are retained in the curated dataset.")
    if source_orgs:
        st.caption("Source organizations represented: " + ", ".join(source_orgs))
with footer_right:
    if pd.notna(retrieved):
        st.caption(f"Latest recorded retrieval timestamp: {retrieved.strftime('%Y-%m-%d %H:%M UTC')}")
    st.caption("MediDigital Pulse · Local portfolio dashboard · Not an official World Bank product")
