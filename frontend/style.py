import streamlit as st


def apply_style():
    st.markdown(
        """
<style>
:root { --ink:#203d35; --muted:#6b786f; }
.stApp { background:#f7f7f2; }
.block-container { max-width:1240px; padding-top:1.7rem; padding-bottom:4rem; }
[data-testid="stHeader"] { background:rgba(247,247,242,.96); }
[data-testid="stSidebar"] { background:#eeefe7; border-right:1px solid #dfe3d9; }
h1,h2,h3 { color:var(--ink); letter-spacing:-.035em; }
h1 { font-family:Georgia,serif; font-weight:500 !important; }
h3 { font-size:1.35rem !important; }
p,li { line-height:1.65; }
.brand { display:flex; align-items:center; gap:10px; margin:.2rem 0 1.4rem; color:var(--ink); }
.brand-icon { display:inline-flex; align-items:center; justify-content:center; width:36px; height:36px; background:var(--ink); color:white; border-radius:11px; font-size:21px; }
.brand-name { font-weight:750; font-size:21px; letter-spacing:-.7px; }
.brand-note { margin-left:auto; font-size:11px; letter-spacing:1.8px; color:var(--muted); }
.st-key-hero { background:#e6ecdf; padding:2rem 2.5rem; border-radius:22px; margin-bottom:1.6rem; border:1px solid #dde5d6; }
.eyebrow { font-size:11px; font-weight:700; letter-spacing:2.3px; color:#53705f; margin-bottom:.7rem; }
.hero-title { font-family:Georgia,serif; font-size:clamp(36px,4.2vw,58px); line-height:1.08; letter-spacing:-2px; color:var(--ink); margin:.1rem 0 1rem; }
.hero-sub { color:#52695b; font-size:15px; max-width:490px; }
.hero-side { font-family:Georgia,serif; font-size:22px; line-height:1.5; color:#536c59; padding:1.3rem 0 0 1.4rem; }
.hero-side span { font-family:Arial,sans-serif; font-size:10px; letter-spacing:1.8px; display:block; margin-top:15px; }
div[class*="st-key-card_"] { background:white; border-radius:17px; overflow:hidden; padding:.8rem; border-color:#e0e5db; }
div[class*="st-key-card_"] [data-testid="stImage"] img { border-radius:11px; height:190px; object-fit:cover; }
.listing-meta { color:#67766b; font-size:12px; margin:.25rem 0 .4rem; }
.price { color:var(--ink); font-size:28px; font-weight:750; letter-spacing:-1px; }
.price span { font-size:12px; font-weight:400; color:#738075; letter-spacing:0; }
.pill { display:inline-block; font-size:10px; color:#52655a; background:#eef2eb; padding:3px 8px; border-radius:5px; margin:2px 4px 2px 0; }
.fresh { color:#2f6851; background:#e9f2e8; font-size:11px; padding:4px 8px; border-radius:6px; display:inline-block; }
.stale { color:#916021; background:#fbefd9; }
.status { display:inline-block; padding:3px 9px; border-radius:5px; background:#edf1e8; font-size:11px; font-weight:600; color:#52644d; }
.footer { border-top:1px solid #dfe4d9; margin-top:3rem; padding-top:1rem; font-size:11px; color:#798478; display:flex; justify-content:space-between; }
[data-testid="stMetric"] { background:#eef1e8; border:1px solid #e0e5d9; border-radius:13px; padding:.8rem 1rem; }
button { border-radius:9px !important; }
[data-testid="stCaptionContainer"] { color:#718074; }
@media (max-width:700px) { .brand-note,.hero-side {display:none;} .st-key-hero {padding:1.5rem;} .hero-title {font-size:38px;} }
</style>
""",
        unsafe_allow_html=True,
    )
