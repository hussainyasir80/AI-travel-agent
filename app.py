from __future__ import annotations

import os
key = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
print(f"Key exists: {bool(key)}, prefix: {key[:4] if key else 'NONE'}")

import re
import streamlit as st
from dotenv import load_dotenv
import folium
from streamlit_folium import st_folium

from travelmate.agent import run_travel_agent
from travelmate.tools import geocode_location

load_dotenv()

st.set_page_config(
    page_title="TravelMate AI",
    page_icon="✈️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------- Visual system ----------
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@500;600;700;800&display=swap');
:root { --tm-ink:#15243a; --tm-muted:#6b7a90; --tm-teal:#0e9f91; --tm-bg:#f5f8fc; }
html, body, [class*="css"] { font-family:'DM Sans',sans-serif; }
.stApp { background:linear-gradient(180deg,#f7fbff 0%,#f4f7fb 100%); color:var(--tm-ink); }
[data-testid="stSidebar"] { background:#101f33; border-right:1px solid #20334b; }
[data-testid="stSidebar"] * { color:#e8f0fa !important; }
[data-testid="stSidebar"] .stCaption { color:#9db0c7 !important; }
.brand { display:flex; gap:12px; align-items:center; padding:8px 2px 24px; }
.brand-mark { width:42px;height:42px;border-radius:14px;background:linear-gradient(135deg,#20c6ad,#087d9a);display:flex;align-items:center;justify-content:center;font-size:22px;box-shadow:0 8px 24px #00bfa633; }
.brand-name { font:800 19px Manrope,sans-serif; letter-spacing:-.6px; color:#fff; }
.brand-sub { font-size:11px; color:#9db0c7; margin-top:2px; }
.hero { background:linear-gradient(115deg,#10283f 0%,#135b69 55%,#16a38f 100%); color:white; padding:28px 30px; border-radius:22px; margin:4px 0 22px; box-shadow:0 16px 40px #163e5d22; }
.hero h1 { font:800 clamp(25px,3vw,36px) Manrope,sans-serif; margin:0 0 8px; letter-spacing:-1px; color:white; }
.hero p { margin:0; color:#d9f2f0; font-size:14px; }
.hero-chip { display:inline-block; margin-top:16px; padding:6px 11px; border:1px solid #ffffff44; border-radius:99px; font-size:11px; color:#eafffb; }
.section-label { color:#7890a6; text-transform:uppercase; letter-spacing:1.4px; font-size:10px; font-weight:700; margin:16px 0 8px; }
div[data-testid="stChatMessage"] { background:white; border:1px solid #e7edf4; border-radius:18px; padding:14px 16px; box-shadow:0 4px 16px #193b5b08; }
.stChatInput > div { border-radius:16px !important; border:1px solid #dce6ef !important; box-shadow:0 8px 28px #173a5a10; }
.stButton > button { border-radius:12px; font-weight:600; }
div.stButton > button[kind="primary"] { background:linear-gradient(100deg,#0d9488,#087e91); border:0; }
div[data-testid="stMetric"] { background:white; border:1px solid #e7edf4; border-radius:14px; padding:12px 14px; }
div[data-testid="stExpander"] { background:white; border-radius:12px; border:1px solid #e7edf4; }
.small-note { color:#7a8ba0; font-size:12px; }
footer {visibility:hidden;}
</style>
""", unsafe_allow_html=True)

def init_state():
    st.session_state.setdefault("messages", [])
    st.session_state.setdefault("chat_id", 1)
    st.session_state.setdefault("last_destination", "")
    st.session_state.setdefault("map_enabled", True)
    st.session_state.setdefault("api_gemini", os.getenv("GEMINI_API_KEY", ""))
    st.session_state.setdefault("api_tavily", os.getenv("TAVILY_API_KEY", ""))

init_state()

# ---------- Sidebar ----------
with st.sidebar:
    st.markdown("""
    <div class="brand">
      <div class="brand-mark">✈</div>
      <div><div class="brand-name">TravelMate AI</div><div class="brand-sub">YOUR INTELLIGENT TRAVEL COMPANION</div></div>
    </div>
    """, unsafe_allow_html=True)

    if st.button("＋  New chat", use_container_width=True, type="primary"):
        st.session_state.messages = []
        st.session_state.chat_id += 1
        st.session_state.last_destination = ""
        st.rerun()

    st.markdown('<div class="section-label">Workspace</div>', unsafe_allow_html=True)
    st.caption("Plan a trip, explore a destination, or ask a travel question.")
    st.markdown('<div class="section-label">API configuration</div>', unsafe_allow_html=True)
    with st.expander("Connect your API keys", expanded=not bool(st.session_state.api_gemini)):
        st.text_input("Google Gemini API key", type="password", key="api_gemini",
                      help="Required for the CrewAI agent.")
        st.text_input("Tavily API key", type="password", key="api_tavily",
                      help="Required for live destination search.")
        st.caption("Keys stay in this Streamlit session. For deployment, use environment variables or Streamlit secrets.")
        if st.session_state.api_gemini and st.session_state.api_tavily:
            st.success("API keys entered for this session.")
        else:
            st.info("Gemini is required. Tavily enables live web search.")
    st.markdown('<div class="section-label">Travel preferences</div>', unsafe_allow_html=True)
    currency = st.selectbox("Preferred currency", ["PKR", "USD", "EUR", "GBP", "AED"], index=0)
    pace = st.select_slider("Trip pace", options=["Relaxed", "Balanced", "Packed"], value="Balanced")
    st.session_state["currency"] = currency
    st.session_state["pace"] = pace
    st.checkbox("Show destination map when available", key="map_enabled")
    st.divider()
    st.markdown("**Tools online**")
    st.markdown("🟢 CrewAI agent · Gemini")
    st.markdown("🟡 Tavily search · API key required")
    st.markdown("🟢 Open-Meteo weather · Free API")
    st.markdown("🟢 Python itinerary planner")
    st.markdown('<div class="small-note">Travel information can change. Confirm opening hours, local rules, prices and bookings with official providers.</div>', unsafe_allow_html=True)

# ---------- Main content ----------
st.markdown("""
<div class="hero">
  <h1>Where would you like to go?</h1>
  <p>Your AI travel planner for discovering places, checking the weather and building thoughtful itineraries.</p>
  <span class="hero-chip">✦ Powered by CrewAI + Google Gemini</span>
  <span class="hero-chip">⌁ Live search & weather tools</span>
</div>
""", unsafe_allow_html=True)

if not st.session_state.messages:
    st.markdown("### Start with an idea")
    suggestions = [
        "Plan a 3-day Islamabad trip for history and nature.",
        "What is the weather like in Murree this week?",
        "Find the best historical places to visit in Lahore.",
        "Adjust my itinerary to a relaxed pace and lower budget.",
    ]
    cols = st.columns(2)
    for i, prompt in enumerate(suggestions):
        with cols[i % 2]:
            if st.button(prompt, key=f"suggest_{i}", use_container_width=True):
                st.session_state.pending_prompt = prompt
                st.rerun()

# Display chat history
for message in st.session_state.messages:
    with st.chat_message(message["role"], avatar="🧭" if message["role"] == "assistant" else "🙂"):
        st.markdown(message["content"])
        if message.get("sources"):
            with st.expander("Sources and references"):
                for source in message["sources"]:
                    st.markdown(f"- [{source.get('title') or source.get('url')}]({source.get('url')})")
        if message.get("map_query") and st.session_state.map_enabled:
            loc = geocode_location(message["map_query"])
            if loc:
                m = folium.Map(location=[loc["latitude"], loc["longitude"]], zoom_start=11, control_scale=True)
                folium.Marker(
                    [loc["latitude"], loc["longitude"]],
                    tooltip=loc["name"],
                    popup=loc["name"],
                    icon=folium.Icon(color="green", icon="plane", prefix="fa"),
                ).add_to(m)
                st_folium(m, use_container_width=True, height=280, returned_objects=[])


def _extract_destination(text: str) -> str:
    match = re.search(r"\\b(?:to|in|around|near)\\s+([A-Z][A-Za-z .'-]{2,35})", text)
    return match.group(1).strip(" .,!?:;") if match else ""

prompt = st.chat_input("Ask TravelMate anything about your next trip…")
if not prompt and st.session_state.get("pending_prompt"):
    prompt = st.session_state.pop("pending_prompt")

if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user", avatar="🙂"):
        st.markdown(prompt)

    with st.chat_message("assistant", avatar="🧭"):
        if not st.session_state.api_gemini:
            answer = "To start planning, add your **Google Gemini API key** in the sidebar. You can also add a Tavily key to enable live destination research."
            st.markdown(answer)
            st.session_state.messages.append({"role": "assistant", "content": answer})
        else:
            with st.spinner("TravelMate is thinking and selecting the right tools…"):
                try:
                    result = run_travel_agent(
                        user_message=prompt,
                        history=st.session_state.messages[-12:-1],
                        gemini_api_key=st.session_state.api_gemini,
                        tavily_api_key=st.session_state.api_tavily,
                        currency=st.session_state.get("currency", "PKR"),
                        pace=st.session_state.get("pace", "Balanced"),
                    )
                    answer = result["answer"]
                    st.markdown(answer)
                    sources = result.get("sources", [])
                    if sources:
                        with st.expander("Sources and references"):
                            for source in sources:
                                st.markdown(f"- [{source.get('title') or source.get('url')}]({source.get('url')})")
                    map_query = result.get("map_query") or _extract_destination(prompt)
                    if map_query and st.session_state.map_enabled:
                        location = geocode_location(map_query)
                        if location:
                            m = folium.Map(location=[location["latitude"], location["longitude"]], zoom_start=11, control_scale=True)
                            folium.Marker(
                                [location["latitude"], location["longitude"]],
                                tooltip=location["name"],
                                popup=location["name"],
                                icon=folium.Icon(color="green", icon="plane", prefix="fa"),
                            ).add_to(m)
                            st_folium(m, use_container_width=True, height=300, returned_objects=[])
                    st.session_state.messages.append({
                        "role": "assistant", "content": answer, "sources": sources, "map_query": map_query
                    })
                except Exception as exc:
                    answer = (
                        "I couldn't complete that request. Please check your Gemini/Tavily API configuration "
                        "and try again.\n\n"
                        f"**Technical detail:** `{type(exc).__name__}: {exc}`"
                    )
                    st.error(answer)
                    st.session_state.messages.append({"role": "assistant", "content": answer})
