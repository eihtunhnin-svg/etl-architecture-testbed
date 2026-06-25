"""CSS skin for the Streamlit controller."""

DESIGN_SYSTEM_CSS = """
<style>
:root {
    --espresso-ink: #26251e;
    --page-parchment: #f7f7f4;
    --card-stone: #e6e5e0;
    --border-sand: #d9d5cf;
    --muted-clay: #7a7974;
    --edge-ash: #8f8e89;
    --trace-smoke: #a1a19f;
    --deep-charcoal: #141414;
    --ember-orange: #f54e00;
    --signal-green: #34785c;
}

html, body, [data-testid="stAppViewContainer"] {
    background: var(--page-parchment);
    color: var(--espresso-ink);
    font-family: "Inter Tight", "IBM Plex Sans", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    letter-spacing: 0.005em;
}

[data-testid="stHeader"] {
    background: rgba(247, 247, 244, 0.88);
    border-bottom: 1px solid var(--border-sand);
    backdrop-filter: blur(10px);
}

[data-testid="stSidebar"] {
    background: var(--card-stone);
    border-right: 1px solid var(--border-sand);
}

[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] h2,
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] h3 {
    color: var(--espresso-ink);
    font-size: 0.86rem;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
}

.block-container {
    max-width: 1200px;
    padding-top: 4rem;
    padding-bottom: 4rem;
}

h1, h2, h3, h4 {
    color: var(--espresso-ink);
    font-weight: 400;
    letter-spacing: -0.012em;
}

h1 {
    font-size: clamp(2.2rem, 5vw, 4.5rem);
    line-height: 1;
    max-width: 880px;
    margin-bottom: 0.45rem;
}

h2, h3 {
    line-height: 1.15;
}

p, li, label, [data-testid="stMarkdownContainer"] {
    color: var(--espresso-ink);
}

[data-testid="stCaptionContainer"],
[data-testid="stMarkdownContainer"] small {
    color: var(--muted-clay);
}

div[data-testid="stMetric"],
div[data-testid="stAlert"],
div[data-testid="stExpander"],
div[data-testid="stDataFrame"],
div[data-testid="stTabs"] {
    border-radius: 8px;
}

div[data-testid="stMetric"] {
    background: var(--card-stone);
    border: 1px solid var(--border-sand);
    padding: 1rem 1rem 0.85rem;
    box-shadow: rgba(38, 37, 30, 0.10) 0 18px 36px -24px;
}

div[data-testid="stMetric"] label,
div[data-testid="stMetricLabel"] {
    color: var(--muted-clay) !important;
    font-size: 0.78rem;
    letter-spacing: 0.04em;
    text-transform: uppercase;
}

div[data-testid="stMetricValue"] {
    color: var(--espresso-ink);
    font-size: 1.8rem;
    letter-spacing: -0.012em;
}

div[data-testid="stMetricDelta"] {
    color: var(--muted-clay);
}

div[data-testid="stAlert"] {
    background: var(--card-stone);
    border: 1px solid var(--border-sand);
    color: var(--espresso-ink);
    margin-top: 0.95rem;
}

div[data-testid="stAlert"] > div,
div[data-testid="stAlert"] [data-testid="stMarkdownContainer"] {
    background: transparent !important;
    color: var(--espresso-ink);
}

div[data-testid="stAlert"] svg {
    fill: var(--muted-clay);
}

div[data-testid="stAlert"] a,
a {
    color: var(--espresso-ink);
    text-decoration-color: var(--ember-orange);
    text-underline-offset: 3px;
}

a:hover {
    color: var(--ember-orange);
}

.stButton > button,
[data-testid="stBaseButton-primary"],
[data-testid="stBaseButton-secondary"] {
    border-radius: 9999px !important;
    border: 1px solid var(--espresso-ink) !important;
    padding: 0.58rem 1rem !important;
    font-weight: 400 !important;
    letter-spacing: 0.01em !important;
    box-shadow: none !important;
}

[data-testid="stBaseButton-primary"] {
    background: var(--espresso-ink) !important;
    color: var(--page-parchment) !important;
}

[data-testid="stBaseButton-primary"] *,
[data-testid="stBaseButton-primary"] p {
    color: var(--page-parchment) !important;
}

[data-testid="stBaseButton-secondary"] {
    background: transparent !important;
    color: var(--espresso-ink) !important;
}

.stButton > button:hover,
[data-testid="stBaseButton-secondary"]:hover {
    background: var(--card-stone) !important;
    color: var(--espresso-ink) !important;
    border-color: var(--espresso-ink) !important;
}

[data-testid="stBaseButton-primary"]:hover {
    background: var(--deep-charcoal) !important;
    color: var(--page-parchment) !important;
}

[data-testid="stSelectbox"] div[data-baseweb="select"] > div,
[data-testid="stNumberInput"] input {
    background: var(--page-parchment);
    border-color: var(--border-sand);
    border-radius: 4px;
    color: var(--espresso-ink);
}

[data-testid="stCodeBlock"],
pre, code {
    background: var(--card-stone) !important;
    color: var(--espresso-ink) !important;
    border-radius: 4px !important;
    font-family: "JetBrains Mono", "IBM Plex Mono", ui-monospace, SFMono-Regular, Menlo, monospace !important;
}

hr {
    border-color: var(--border-sand);
}

button[role="tab"] {
    color: var(--muted-clay);
    border-radius: 0;
}

button[role="tab"][aria-selected="true"] {
    color: var(--espresso-ink);
    border-bottom: 2px solid var(--ember-orange);
}

.etl-hero-kicker {
    color: var(--muted-clay);
    font-size: 0.78rem;
    letter-spacing: 0.13em;
    text-transform: uppercase;
    margin-top: 0.35rem;
    margin-bottom: 0.8rem;
}

.etl-hero-copy {
    color: var(--muted-clay);
    font-size: 1rem;
    line-height: 1.5;
    max-width: 720px;
    margin-bottom: 1.4rem;
}

.etl-knob-card {
    min-height: 132px;
    background: var(--card-stone);
    border: 1px solid var(--border-sand);
    border-radius: 8px;
    padding: 1rem;
    box-shadow: rgba(38, 37, 30, 0.10) 0 18px 36px -24px;
}

.etl-knob-card[data-study="true"] {
    border-color: var(--espresso-ink);
    box-shadow: inset 0 -2px 0 var(--ember-orange), rgba(38, 37, 30, 0.10) 0 18px 36px -24px;
}

.etl-knob-label {
    color: var(--muted-clay);
    font-size: 0.75rem;
    letter-spacing: 0.08em;
    text-transform: uppercase;
}

.etl-knob-value {
    color: var(--espresso-ink);
    font-size: 1.05rem;
    line-height: 1.25;
    margin: 0.55rem 0 0.8rem;
}

.etl-tag {
    display: inline-flex;
    align-items: center;
    border: 1px solid var(--muted-clay);
    border-radius: 4px;
    color: var(--muted-clay);
    font-size: 0.72rem;
    line-height: 1;
    padding: 0.32rem 0.45rem;
}

.etl-tag-study {
    border-color: var(--signal-green);
    color: var(--signal-green);
}
</style>
"""
