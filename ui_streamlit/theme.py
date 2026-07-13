from __future__ import annotations

import plotly.io as pio
import streamlit as st
from streamlit_option_menu import option_menu


THEME_KEY = "ui_theme"
NAV_DENSITY_KEY = "ui_nav_density"
DEFAULT_THEME = "light"
DEFAULT_DENSITY = "Comfort"

LIGHT_THEME = {
    "scheme": "light",
    "brand": "#2563eb",
    "brand_alt": "#60a5fa",
    "muted": "#64748b",
    "text": "#0f172a",
    "bg": "#f8fafd",
    "bg_soft": "#f0f6ff",
    "card_bg": "#ffffff",
    "card_border": "#e2e8f0",
    "panel_bg": "rgba(255, 255, 255, 0.84)",
    "sidebar_bg": "rgba(255, 255, 255, 0.62)",
    "sidebar_border": "#dbe5f0",
    "nav_hover": "rgba(37, 99, 235, 0.08)",
    "nav_active": "linear-gradient(135deg, rgba(37, 99, 235, 0.14), rgba(96, 165, 250, 0.08))",
    "nav_active_border": "rgba(37, 99, 235, 0.28)",
    "input_bg": "#ffffff",
    "input_border": "#d6e0eb",
    "metric_bg": "#ffffff",
    "metric_border": "#e2e8f0",
    "header_bg": "linear-gradient(135deg, #ffffff 0%, #eef4ff 100%)",
    "shadow": "0 18px 45px rgba(15, 23, 42, 0.08)",
    "shadow_soft": "0 8px 26px rgba(15, 23, 42, 0.06)",
    "grid": "#e6edf5",
    "line": "#d5dfeb",
}

DARK_THEME = {
    "scheme": "dark",
    "brand": "#60a5fa",
    "brand_alt": "#38bdf8",
    "muted": "#94a3b8",
    "text": "#e2e8f0",
    "bg": "#0b1120",
    "bg_soft": "#111b31",
    "card_bg": "#111827",
    "card_border": "#273449",
    "panel_bg": "rgba(15, 23, 42, 0.88)",
    "sidebar_bg": "rgba(11, 17, 32, 0.72)",
    "sidebar_border": "#1f2c42",
    "nav_hover": "rgba(96, 165, 250, 0.10)",
    "nav_active": "linear-gradient(135deg, rgba(96, 165, 250, 0.16), rgba(56, 189, 248, 0.10))",
    "nav_active_border": "rgba(96, 165, 250, 0.38)",
    "input_bg": "#0f172a",
    "input_border": "#334155",
    "metric_bg": "#111827",
    "metric_border": "#273449",
    "header_bg": "linear-gradient(135deg, #111827 0%, #17233a 100%)",
    "shadow": "0 22px 55px rgba(2, 6, 23, 0.42)",
    "shadow_soft": "0 12px 30px rgba(2, 6, 23, 0.32)",
    "grid": "#20314d",
    "line": "#334155",
}

NAV_SECTIONS = (
    (
        "MAIN",
        [
            {"label": "Overview", "icon": "🏠", "page": "Home.py"},
            {"label": "Ask Data", "icon": "🔍", "page": "pages/1_Ask_Data.py"},
            {"label": "Question History", "icon": "🕐", "page": "pages/9_Question_History.py"},
        ],
    ),
    (
        "ANALYTICS",
        [
            {"label": "Results & Charts", "icon": "📊", "page": "pages/2_Results_Charts.py"},
            {"label": "SQL Explorer", "icon": "🗄️", "page": "pages/3_SQL_Explorer.py"},
            {"label": "Logs & Trace", "icon": "📝", "page": "pages/5_Logs_Trace.py"},
            {"label": "Citations", "icon": "📚", "page": "pages/6_Citations.py"},
        ],
    ),
    (
        "SETTINGS",
        [
            {"label": "Validation", "icon": "✅", "page": "pages/4_Validation.py"},
            {"label": "HITL Review", "icon": "👤", "page": "pages/7_HITL_Review.py"},
            {"label": "Evaluation", "icon": "⚡", "page": "pages/8_Evaluation_Dashboard.py"},
        ],
    ),
)


def _ensure_ui_state() -> None:
    st.session_state.setdefault(THEME_KEY, DEFAULT_THEME)
    st.session_state.setdefault(NAV_DENSITY_KEY, DEFAULT_DENSITY)


def is_dark_mode() -> bool:
    _ensure_ui_state()
    return st.session_state.get(THEME_KEY, DEFAULT_THEME) == "dark"


def theme_palette() -> dict[str, str]:
    return DARK_THEME if is_dark_mode() else LIGHT_THEME


def plotly_template() -> str:
    return "plotly_dark" if is_dark_mode() else "plotly_white"


def is_compact_nav() -> bool:
    _ensure_ui_state()
    return st.session_state.get(NAV_DENSITY_KEY, DEFAULT_DENSITY) == "Compact"


def _inject_global_css(palette: dict[str, str], compact_nav: bool) -> None:
    nav_padding_y = "0.46rem" if compact_nav else "0.62rem"
    nav_padding_x = "0.66rem" if compact_nav else "0.84rem"
    nav_gap = "0.42rem" if compact_nav else "0.65rem"
    section_gap = "0.62rem" if compact_nav else "0.88rem"
    card_padding = "0.78rem 0.9rem" if compact_nav else "0.92rem 1rem"

    st.markdown(
        f"""
        <style>
          @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
          #MainMenu, footer, [data-testid="stToolbar"] {{ display: none !important; }}
          :root {{
            --brand: {palette['brand']};
            --brand-alt: {palette['brand_alt']};
            --muted: {palette['muted']};
            --text: {palette['text']};
            --bg: {palette['bg']};
            --bg-soft: {palette['bg_soft']};
            --card-bg: {palette['card_bg']};
            --card-br: {palette['card_border']};
            --panel-bg: {palette['panel_bg']};
            --sidebar-bg: {palette['sidebar_bg']};
            --sidebar-br: {palette['sidebar_border']};
            --nav-hover: {palette['nav_hover']};
            --nav-active: {palette['nav_active']};
            --nav-active-border: {palette['nav_active_border']};
            --shadow: {palette['shadow']};
            --shadow-soft: {palette['shadow_soft']};
          }}
          html, body, [data-testid="stAppViewContainer"] {{
            background: radial-gradient(circle at top left, var(--bg-soft) 0%, var(--bg) 38%, var(--bg) 100%);
            color-scheme: {palette['scheme']};
          }}
          .stApp {{ background: transparent; color: var(--text); font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; }}
          [data-testid="stHeader"] {{ background: transparent; }}
          .block-container {{ max-width: 1320px; padding-top: 1rem; padding-bottom: 1.55rem; padding-left: 1.05rem; padding-right: 1.05rem; }}
          @media (max-width: 900px) {{ .block-container {{ padding-left: 0.95rem; padding-right: 0.95rem; }} }}
          hr {{ border: none; border-top: 1px solid rgba(148, 163, 184, 0.22); margin: 0.9rem 0; }}
          h1, h2, h3, h4, h5, h6, p, li, label, span {{ color: var(--text); }}
          [data-testid="stCaptionContainer"] p {{ color: var(--muted) !important; }}
          .app-subtitle {{ color: var(--muted); margin-top: -0.16rem; margin-bottom: 0.9rem; font-size: 0.96rem; }}
          .header-bar {{ background: {palette['header_bg']}; border: 1px solid var(--card-br); border-radius: 22px; padding: 1.25rem 1.3rem; margin-bottom: 1rem; box-shadow: var(--shadow); overflow: hidden; position: relative; }}
          .header-bar::after {{ content: ""; position: absolute; inset: auto -40px -60px auto; width: 180px; height: 180px; border-radius: 999px; background: radial-gradient(circle, rgba(96, 165, 250, 0.14), transparent 68%); pointer-events: none; }}
          .header-title {{ font-size: 1.4rem; font-weight: 800; line-height: 1.25; margin-bottom: 0.32rem; }}
          .header-subtitle {{ color: var(--muted); font-size: 0.95rem; max-width: 72ch; line-height: 1.55; }}
                      .ui-card {{ background: linear-gradient(180deg, rgba(255,255,255,0.02), rgba(255,255,255,0.0)), var(--card-bg); border: 1px solid var(--card-br); border-radius: 16px; padding: {card_padding}; box-shadow: var(--shadow-soft); transition: transform 0.18s ease, box-shadow 0.18s ease, border-color 0.18s ease; margin-bottom: 0.66rem; }}
          .ui-card:hover {{ transform: translateY(-1px); border-color: var(--nav-active-border); box-shadow: 0 18px 30px rgba(37, 99, 235, 0.12); }}
          .ui-card-title {{ color: var(--muted); font-size: 0.82rem; margin-bottom: 0.26rem; letter-spacing: 0.02em; text-transform: uppercase; }}
          .ui-card-value {{ font-size: 1.08rem; font-weight: 700; }}
                    .section-shell {{ background: var(--panel-bg); border: 1px solid var(--card-br); border-radius: 18px; padding: 1rem 1rem 0.86rem 1rem; margin-bottom: 0.84rem; box-shadow: var(--shadow-soft); backdrop-filter: blur(12px); }}
          .section-title {{ font-size: 1rem; font-weight: 700; margin-bottom: 0.24rem; }}
          .section-copy {{ color: var(--muted); font-size: 0.92rem; margin-bottom: 0.95rem; }}
          .section-divider {{ margin: 0.75rem 0 1rem 0; border-top: 1px solid rgba(148, 163, 184, 0.2); }}
                    [data-testid="stSidebar"] {{
                        background:
                            radial-gradient(circle at top right, rgba(96, 165, 250, 0.14), transparent 52%),
                            radial-gradient(circle at bottom left, rgba(37, 99, 235, 0.08), transparent 48%),
                            var(--sidebar-bg);
                        border-right: 1px solid var(--sidebar-br);
                        box-shadow: inset -1px 0 0 rgba(255,255,255,0.06), 8px 0 28px rgba(2, 6, 23, 0.12);
                        backdrop-filter: blur(14px) saturate(1.16);
                    }}
          [data-testid="stSidebar"] > div:first-child {{ background: transparent; }}
                    [data-testid="stSidebar"] .block-container {{ padding-top: 0.8rem; padding-left: 0.66rem; padding-right: 0.66rem; }}
          [data-testid="stSidebarNav"] {{ display: none; }}
          .nav-brand-title {{ font-weight: 800; font-size: 1rem; margin-bottom: 0.15rem; }}
          .nav-brand-copy {{ color: var(--muted); font-size: 0.84rem; line-height: 1.45; }}
          .nav-brand-badge {{ display: inline-flex; align-items: center; gap: 0.38rem; padding: 0.28rem 0.52rem; border-radius: 999px; font-size: 0.74rem; font-weight: 700; color: var(--brand); background: rgba(37, 99, 235, 0.09); margin-bottom: 0.7rem; }}
          .nav-section-label {{ color: var(--muted); font-size: 0.73rem; font-weight: 800; letter-spacing: 0.12em; margin: {section_gap} 0 0.42rem 0.2rem; }}
          [data-testid="stSidebar"] [data-testid="stPageLink"] a {{ position: relative; display: flex; align-items: center; gap: {nav_gap}; padding: {nav_padding_y} {nav_padding_x}; border-radius: 16px; border: 1px solid transparent; color: var(--text); text-decoration: none; transition: all 0.18s ease; font-weight: 600; background: transparent; }}
          [data-testid="stSidebar"] [data-testid="stPageLink"] a:hover {{ background: var(--nav-hover); border-color: rgba(148, 163, 184, 0.16); transform: translateX(2px); }}
          [data-testid="stSidebar"] [data-testid="stPageLink"] a[aria-current="page"] {{ background: var(--nav-active); border-color: var(--nav-active-border); box-shadow: 0 14px 26px rgba(37, 99, 235, 0.12); }}
          [data-testid="stSidebar"] [data-testid="stPageLink"] a[aria-current="page"]::before {{ content: ""; position: absolute; left: 0.38rem; top: 0.42rem; bottom: 0.42rem; width: 4px; border-radius: 999px; background: linear-gradient(180deg, var(--brand), var(--brand-alt)); }}
          [data-testid="stSidebar"] [data-testid="stPageLink"] p {{ color: var(--text); margin: 0; }}
          .nav-pref-label {{ color: var(--muted); font-size: 0.78rem; margin-bottom: 0.28rem; }}
          div[data-testid="stVerticalBlockBorderWrapper"] {{ background: var(--card-bg); border: 1px solid var(--card-br) !important; border-radius: 16px; padding: 0.82rem 0.9rem; box-shadow: var(--shadow-soft); }}
          div[data-testid="stVerticalBlockBorderWrapper"] h4,
          div[data-testid="stVerticalBlockBorderWrapper"] h5 {{ letter-spacing: 0.01em; margin-bottom: 0.5rem; }}
          .stRadio label, .stToggle label {{ color: var(--text) !important; }}
          div[data-testid="stTextArea"] textarea, div[data-testid="stTextInput"] input, div[data-baseweb="select"] > div, div[data-baseweb="base-input"] {{ background: {palette['input_bg']} !important; border: 1px solid {palette['input_border']} !important; border-radius: 14px !important; color: var(--text) !important; }}
          div[data-testid="stTextArea"] textarea:focus, div[data-testid="stTextInput"] input:focus {{ border-color: var(--brand) !important; box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.16) !important; }}
          div[data-testid="stMetric"] {{ background: {palette['metric_bg']}; border: 1px solid {palette['metric_border']}; border-radius: 14px; padding: 0.6rem 0.72rem; box-shadow: var(--shadow-soft); }}
          div[data-testid="stMetricLabel"] p {{ font-weight: 600; color: var(--muted) !important; letter-spacing: 0.01em; }}
          div[data-testid="stMetricValue"] {{ font-size: 1.95rem; }}
          div[data-testid="stButton"] > button {{ min-height: 2.65rem; border-radius: 14px !important; font-weight: 700; border: 1px solid {palette['input_border']} !important; transition: transform 0.16s ease, box-shadow 0.16s ease, border-color 0.16s ease; }}
          div[data-testid="stButton"] > button:hover {{ transform: translateY(-1px); box-shadow: 0 14px 22px rgba(37, 99, 235, 0.14); border-color: var(--nav-active-border) !important; }}
          button[kind="primary"] {{ background: linear-gradient(135deg, var(--brand), var(--brand-alt)) !important; color: white !important; border: none !important; }}
          [data-baseweb="tab-list"] {{ gap: 0.45rem; background: transparent; }}
          [data-baseweb="tab"] {{ background: rgba(148, 163, 184, 0.08); border-radius: 14px 14px 0 0; color: var(--muted); padding-left: 0.9rem; padding-right: 0.9rem; }}
          [data-baseweb="tab"][aria-selected="true"] {{ color: var(--text); background: var(--card-bg); border: 1px solid var(--card-br); border-bottom-color: transparent; }}
          div[data-testid="stDataFrame"], div[data-testid="stTable"] {{ background: var(--card-bg); border: 1px solid var(--card-br); border-radius: 18px; overflow: hidden; box-shadow: var(--shadow-soft); }}
          [data-testid="stExpander"] {{ border: 1px solid var(--card-br) !important; border-radius: 16px !important; background: rgba(255,255,255,0.02); }}
          .stAlert {{ border-radius: 16px; border: 1px solid var(--card-br); }}
                    .chart-panel-header {{ display: flex; flex-direction: column; gap: 0.2rem; margin-bottom: 0.56rem; }}
                    .chart-panel-title {{ font-size: 0.96rem; font-weight: 700; letter-spacing: 0.01em; }}
                    .chart-panel-subtitle {{ font-size: 0.82rem; color: var(--muted); line-height: 1.4; }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def _render_sidebar_brand() -> None:
    st.markdown(
        """
        <div style="background: linear-gradient(180deg, rgba(37,99,235,0.08), rgba(37,99,235,0.02)); border: 1px solid rgba(148,163,184,0.18); border-radius: 22px; padding: 0.95rem; box-shadow: 0 14px 28px rgba(15, 23, 42, 0.08); margin-bottom: 0.9rem;">
            <div class="nav-brand-badge">⭐ Enterprise UI</div>
            <div class="nav-brand-title">Talk-to-Your-Data</div>
            <div class="nav-brand-copy">Governed analytics workspace with charts, traces, validation, and review flows.</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_sidebar_navigation() -> None:
    for section_name, items in NAV_SECTIONS:
        st.markdown(f"<div class='nav-section-label'>{section_name}</div>", unsafe_allow_html=True)
        for item in items:
            st.page_link(item["page"], label=item["label"], icon=item["icon"])


def _render_sidebar_controls() -> None:
    st.markdown("<div class='nav-pref-label'>Density</div>", unsafe_allow_html=True)
    density_index = 0 if st.session_state.get(NAV_DENSITY_KEY, DEFAULT_DENSITY) == "Comfort" else 1
    density_choice = option_menu(
        menu_title=None,
        options=["Comfort", "Compact"],
        icons=["arrows-angle-expand", "grid-3x3-gap"],
        default_index=density_index,
        orientation="horizontal",
        key="nav_density_menu",
        styles={
            "container": {"padding": "0", "background-color": "transparent"},
            "icon": {"font-size": "14px"},
            "nav-link": {"font-size": "12px", "font-weight": "700", "text-align": "center", "margin": "0px", "--hover-color": "rgba(37, 99, 235, 0.08)", "border-radius": "12px", "padding": "0.42rem 0.5rem"},
            "nav-link-selected": {"background": "linear-gradient(135deg, rgba(37, 99, 235, 0.16), rgba(96, 165, 250, 0.10))", "color": "#2563eb"},
        },
    )
    st.session_state[NAV_DENSITY_KEY] = density_choice
    st.markdown("<div class='nav-pref-label'>Theme</div>", unsafe_allow_html=True)
    st.radio("Theme mode", ["light", "dark"], key=THEME_KEY, horizontal=True, format_func=lambda value: value.title(), label_visibility="collapsed", help="Switch between light and dark interface themes.")


def apply_theme() -> None:
    _ensure_ui_state()
    palette = theme_palette()
    compact_nav = is_compact_nav()
    pio.templates.default = plotly_template()
    _inject_global_css(palette, compact_nav)
    with st.sidebar:
        _render_sidebar_brand()
        _render_sidebar_navigation()
        st.markdown("<div class='nav-section-label'>PREFERENCES</div>", unsafe_allow_html=True)
        _render_sidebar_controls()


def subtitle(text: str) -> None:
    st.markdown(f"<div class='app-subtitle'>{text}</div>", unsafe_allow_html=True)


def card(title: str, value: str) -> None:
    st.markdown(("<div class='ui-card'>" f"<div class='ui-card-title'>{title}</div>" f"<div class='ui-card-value'>{value}</div>" "</div>"), unsafe_allow_html=True)


def divider() -> None:
    st.markdown("<div class='section-divider'></div>", unsafe_allow_html=True)


def section_shell(title: str, description: str | None = None) -> None:
    desc_html = f"<div class='section-copy'>{description}</div>" if description else ""
    st.markdown(("<div class='section-shell'>" f"<div class='section-title'>{title}</div>" f"{desc_html}"), unsafe_allow_html=True)


def end_section_shell() -> None:
    st.markdown("</div>", unsafe_allow_html=True)


def header_bar(title: str, description: str) -> None:
    st.markdown(("<div class='header-bar'>" f"<div class='header-title'>{title}</div>" f"<div class='header-subtitle'>{description}</div>" "</div>"), unsafe_allow_html=True)


def chart_panel_header(title: str, subtitle: str | None = None) -> None:
    subtitle_html = f"<div class='chart-panel-subtitle'>{subtitle}</div>" if subtitle else ""
    st.markdown(
        (
            "<div class='chart-panel-header'>"
            f"<div class='chart-panel-title'>{title}</div>"
            f"{subtitle_html}"
            "</div>"
        ),
        unsafe_allow_html=True,
    )


def apply_density_mode(compact: bool = False) -> None:
    if not compact:
        return
    st.markdown("""
        <style>
          .block-container { padding-top: 0.85rem; padding-bottom: 1.05rem; }
          .ui-card { padding: 0.72rem 0.82rem; }
          .header-bar { padding: 1rem 1.05rem; }
          .section-shell { padding: 1rem 1rem 0.9rem 1rem; }
        </style>
        """, unsafe_allow_html=True)
