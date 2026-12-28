from __future__ import annotations

import os
import re
from crewai import Agent, Crew, LLM, Process, Task
from travelmate.tools import build_tools


def _sources_from_text(text: str) -> list[dict]:
    """Extract source URLs surfaced by the search tool output for clickable UI references."""
    urls = list(dict.fromkeys(re.findall(r"https?://[^\s\]\)\"']+", text or "")))
    return [{"title": url.split("//", 1)[-1].split("/", 1)[0], "url": url.rstrip(".,")} for url in urls[:10]]


def run_travel_agent(
    user_message: str,
    history: list[dict],
    gemini_api_key: str,
    tavily_api_key: str = "",
    currency: str = "PKR",
    pace: str = "Balanced",
) -> dict:
    if not gemini_api_key:
        raise ValueError("GEMINI_API_KEY is required.")

    os.environ["GEMINI_API_KEY"] = gemini_api_key
    if tavily_api_key:
        os.environ["TAVILY_API_KEY"] = tavily_api_key

    # CrewAI routes Gemini through LiteLLM. The litellm extra is included in requirements.
    llm = LLM(
        model="gemini/gemini-2.5-flash",
        api_key=gemini_api_key,
        temperature=0.25,
    )
    tools = build_tools(tavily_api_key)

    context_lines = []
    for item in history[-10:]:
        role = "User" if item.get("role") == "user" else "TravelMate"
        context_lines.append(f"{role}: {item.get('content', '')[:1800]}")
    conversation_context = "\n".join(context_lines) if context_lines else "No earlier conversation."

    agent = Agent(
        role="Intelligent Travel Planning Assistant",
        goal=(
            "Understand the traveler's request, choose only relevant tools, use returned evidence "
            "accurately, and provide a useful, practical and transparent travel answer."
        ),
        backstory=(
            "You are TravelPlannerAgent, an experienced travel research and itinerary assistant. "
            "You can research destinations with Tavily, retrieve weather from Open-Meteo, and build "
            "or revise schedules with a local Python itinerary tool. You never fabricate live data."
        ),
        llm=llm,
        tools=tools,
        verbose=False,
        allow_delegation=False,
        max_iter=6,
    )

    task = Task(
        description=f"""
Respond to the latest user request using the conversation context.

LATEST USER MESSAGE:
{user_message}

RECENT CONVERSATION (short-term memory):
{conversation_context}

SESSION PREFERENCES:
- Preferred currency: {currency}
- Preferred pace: {pace}

TOOL-SELECTION RULES:
- Use destination_search only when destination facts, attractions, restaurants, historical places,
  or current travel research would materially help. If Tavily is not configured, say so.
- Use weather_checker only for weather, forecast, weather-dependent timing or packing questions.
- Use itinerary_generator when the user asks to create, organize, optimize or modify a schedule.
- A trip-planning request may need destination_search first and itinerary_generator second.
- Do not call every tool automatically. Select only tools relevant to the request.
- For follow-up modifications, use the conversation context and existing itinerary where relevant.
- If a required detail is missing, make a reasonable low-risk assumption and clearly state it,
  or ask one concise clarification if planning cannot proceed.
- Distinguish sourced facts from estimates. Never claim exact costs, bookings, opening hours,
  or availability have been verified unless a tool explicitly returned that information.
- Use readable headings, concise bullets and day-by-day formatting where helpful.
- Include source URLs when search results are used. Explain when live search could not run.
- If the itinerary tool returns generic attraction placeholders, do not present them as verified
  named attractions; recommend a destination search or label them as categories.
- Avoid unsafe or age-inappropriate suggestions. Recommend ordinary public travel activities.
""",
        expected_output=(
            "A clear, helpful answer to the travel request. Include a practical itinerary when asked, "
            "weather summary when asked, and source links when live search is used. Clearly label estimates."
        ),
        agent=agent,
    )
    crew = Crew(
        agents=[agent],
        tasks=[task],
        process=Process.sequential,
        verbose=False,
    )
    result = crew.kickoff()
    answer = str(result)
    return {
        "answer": answer,
        "sources": _sources_from_text(answer),
        "map_query": _guess_destination(user_message),
    }


def _guess_destination(message: str) -> str:
    patterns = [
        r"\b(?:to|in|around|near|for)\s+([A-Z][A-Za-z .'-]{2,40})",
        r"\b(?:visit|visiting)\s+([A-Z][A-Za-z .'-]{2,40})",
    ]
    for pattern in patterns:
        match = re.search(pattern, message)
        if match:
            return match.group(1).strip(" .,!?:;")
    return ""
