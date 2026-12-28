# TravelMate AI — Your Intelligent Travel Planning Agent

TravelMate AI is a Streamlit travel-planning chat application powered by a real CrewAI agent and Google Gemini. The agent can choose between three tools:

1. **Destination Search** — Tavily Search API for live travel research and source URLs.
2. **Weather Checker** — Open-Meteo geocoding and forecast APIs; no key required.
3. **Itinerary Generator** — a local Python tool that creates or modifies day-by-day schedules.

The UI keeps short-term conversation history in Streamlit session state, so follow-up requests can refer to earlier plans.

## Requirements

- Python 3.12
- Google Gemini API key
- Tavily API key (optional, but required for live web destination research)

CrewAI currently supports Python `>=3.10,<3.14`, so Python 3.12 is within its supported range. The pinned CrewAI release is `1.15.56`; Streamlit is pinned to `1.69.0`; Tavily Python is pinned to `0.8.5`; Folium is pinned to `1.0.0`. `streamlit-folium` is version-ranged to allow compatible patch/minor updates.

## Setup

### 1. Create and activate a virtual environment

**Windows PowerShell**
```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
```

**macOS / Linux**
```bash
python3.12 -m venv .venv
source .venv/bin/activate
```

### 2. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 3. Configure API keys

Copy `.env.example` to `.env` and fill in your keys:

```env
GEMINI_API_KEY=your_google_gemini_api_key
TAVILY_API_KEY=your_tavily_api_key
```

- Get a Gemini API key from [Google AI Studio](https://aistudio.google.com/app/apikey).
- Get a Tavily API key from [Tavily](https://tavily.com/).

You can also enter keys in the Streamlit sidebar for the current session. Do not commit `.env` or publish your API keys.

### 4. Run the application

```bash
streamlit run app.py
```

Streamlit will print a local URL, usually `http://localhost:8501`.

## How the agent works

`travelmate/agent.py` creates one `TravelPlannerAgent` CrewAI agent with a Gemini LLM and three registered CrewAI `BaseTool` implementations from `travelmate/tools.py`. CrewAI performs tool selection and execution. The app sends the latest user message plus recent chat history to a CrewAI task. The agent's instructions tell it to call only relevant tools.

Gemini is configured using CrewAI's LiteLLM integration with the model identifier `gemini/gemini-2.5-flash`. The `crewai[litellm]` extra installs the provider routing dependency.

## Tool details

### Destination Search
Calls Tavily's `TavilyClient.search()` and returns a short answer, result summaries, and URLs. Requires a Tavily key.

### Weather Checker
Resolves the city with Open-Meteo's geocoding endpoint and calls the forecast endpoint for current conditions and up to seven forecast days. No API key is needed.

### Itinerary Generator
Uses Python to distribute supplied attractions across trip days based on trip duration and pace. It accepts budget, currency, interests, hours per day, existing itinerary, and requested modifications. Budget guidance is explicitly an estimate, not a price quote.

## Project structure

```text
travelmate-ai/
├── app.py
├── requirements.txt
├── README.md
├── .env.example
├── .gitignore
└── travelmate/
    ├── __init__.py
    ├── agent.py
    └── tools.py
```

## Important notes

- Search results are web research, not endorsements. Verify information with official destination sources.
- Weather forecasts can change.
- The itinerary tool does not book accommodation, transport, restaurants or tickets.
- Costs, activity durations and schedules are planning estimates. Exact prices, reservations, ticket availability and opening hours are not verified.
- The map currently displays a geocoded destination/city marker, not turn-by-turn routing or exact attraction coordinates.
- Conversation memory is short-term and session-based; refreshing or ending the Streamlit session may clear it.
- This is a starter application intended for local development. Add authentication, rate limiting, monitoring and a secrets manager before public production deployment.

## Troubleshooting

**Gemini authentication/model errors**
- Confirm the key is active and has access to the Gemini API.
- Check the model name in `travelmate/agent.py`.
- Confirm `crewai[litellm]` installed successfully.

**Destination search says unavailable**
- Add `TAVILY_API_KEY` in `.env` or the sidebar.

**Map does not appear**
- Confirm the destination name is specific enough for Open-Meteo geocoding.
- The map requires network access to Open-Meteo and the map tile provider.

## Compatibility references

- [CrewAI installation and Python support](https://docs.crewai.com/en/installation)
- [CrewAI PyPI release](https://pypi.org/project/crewai/1.15.56/)
- [Streamlit 1.69.0](https://pypi.org/project/streamlit/1.69.0/)
- [Tavily Python SDK](https://docs.tavily.com/sdk/python/quick-start)
- [Open-Meteo forecast documentation](https://open-meteo.com/en/docs)
- [Folium on PyPI](https://pypi.org/project/folium/)
- [streamlit-folium on PyPI](https://pypi.org/project/streamlit-folium/)
