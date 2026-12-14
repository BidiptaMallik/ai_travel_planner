
import asyncio
import json
import re

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langgraph.types import interrupt

from config import get_llm
from mcp_client import (
    weather_mcp_search,
    forcast_mcp_search,
    tavily_mcp_search,
    aviation_mcp_call
)
from state import TravelState


llm = get_llm()


# --------------------------------------------------
# COMMON LLM FUNCTION
# --------------------------------------------------

def llm_text(system: str, prompt: str) -> str:

    response = llm.invoke([
        SystemMessage(content=system),
        HumanMessage(content=prompt)
    ])

    return response.content


# --------------------------------------------------
# JSON PARSER
# --------------------------------------------------

def _json_from_llm(text: str) -> dict:

    text = re.sub(
        r"```(?:json)?",
        "",
        text,
        flags=re.IGNORECASE
    ).replace("```", "").strip()

    start = text.find("{")
    end = text.rfind("}") + 1

    if start == -1 or end <= start:
        raise ValueError("Supervisor did not return valid JSON.")

    return json.loads(text[start:end])


# --------------------------------------------------
# SUPERVISOR AGENT
# --------------------------------------------------

AVAILABLE_AGENTS = [
    "flight_agent",
    "hotel_agent",
    "weather_agent",
    "budget_agent",
    "itinerary_agent"
]


def supervisor_agent(state: TravelState):

    query = state["user_query"]

    prompt = f"""
You are the supervisor of an AI Travel Planning System.

Understand the user's travel request, extract travel constraints,
and select the appropriate specialist agents.

AVAILABLE AGENTS:

1. flight_agent:
   Flights, airlines, airports and airfare.

2. hotel_agent:
   Hotels, accommodation and hotel prices.

3. weather_agent:
   Destination weather and forecasts.

4. budget_agent:
   Cost estimation, expense breakdown and budget feasibility.

5. itinerary_agent:
   Day-wise travel plans and sightseeing schedules.

INSTRUCTIONS:

- Extract every detail explicitly mentioned by the user.
- Never invent missing information.
- Select all relevant agents.
- If the user requests a complete trip plan, select ALL FIVE agents.
- If the user requests a day-wise itinerary, select itinerary_agent.
- If the destination is known, select weather_agent for a complete trip.
- If the user provides a budget, select budget_agent.
- Use exact agent names.
- Return valid JSON only.

USER REQUEST:
{query}

Return this JSON structure:

{{
    "selected_agents": [],
    "trip_constraints": {{
        "origin": "",
        "destination": "",
        "travel_style": "",
        "duration": "",
        "travel_dates": "",
        "budget": "",
        "travelers": "",
        "specific_preferences": ""
    }},
    "missing_information": [],
    "reasoning": ""
}}
"""

    try:

        raw = llm_text(
            "You are a precise travel planning supervisor. Return valid JSON only.",
            prompt
        )

        parsed = _json_from_llm(raw)

    except Exception as e:

        print("Supervisor error:", e)

        # Safe fallback for a complete trip request
        parsed = {
            "selected_agents": AVAILABLE_AGENTS.copy(),
            "trip_constraints": {
                "origin": "",
                "destination": "",
                "travel_style": "",
                "duration": "",
                "travel_dates": "",
                "budget": "",
                "travelers": "",
                "specific_preferences": ""
            },
            "missing_information": [],
            "reasoning": "Fallback selection because supervisor parsing failed."
        }

    selected = parsed.get("selected_agents", [])

    # Keep only valid agent names
    selected = [
        agent for agent in selected
        if agent in AVAILABLE_AGENTS
    ]

    constraints = parsed.get("trip_constraints", {})

    if not isinstance(constraints, dict):
        constraints = {}

    required_fields = [
        "origin",
        "destination",
        "travel_style",
        "duration",
        "travel_dates",
        "budget",
        "travelers",
        "specific_preferences"
    ]

    for field in required_fields:
        constraints.setdefault(field, "")

    # A complete itinerary requires specialist research.
    # Ensure all five agents execute for a complete trip plan.
    if "itinerary_agent" in selected:
        selected = AVAILABLE_AGENTS.copy()

    print("\n===== SUPERVISOR OUTPUT =====")
    print(json.dumps(parsed, indent=2, ensure_ascii=False))
    print("Final selected agents:", selected)

    return {
        "selected_agents": selected,
        "trip_constraints": constraints,
        "missing_information": parsed.get("missing_information", []),
        "supervisor_reasoning": parsed.get("reasoning", ""),
        "messages": [
            AIMessage(content="Supervisor created the agent plan.")
        ],
        "llm_calls": state.get("llm_calls", 0) + 1
    }


# --------------------------------------------------
# FLIGHT AGENT
# --------------------------------------------------

FLIGHT_AGENT_PROMPT = """
You are an expert travel flight planner.

User Query:
{query}

Airport Information:
{airport_data}

Airline Information:
{airline_data}

Provide:

1. Likely departure airport.
2. Likely arrival airport.
3. Airlines serving the route, if supported by the available data.
4. Typical flight duration, if known.
5. Estimated airfare range, clearly labelled as an estimate.
6. Peak season pricing considerations.
7. Booking advice.

IMPORTANT:
The supplied airport and airline lists are reference information.
They are not live flight schedules, seat availability or live fares.
Do not claim that a flight or price is confirmed.

Return concise travel guidance.
"""


def flight_agent(state: TravelState):

    print("\n===== INSIDE FLIGHT AGENT =====")

    query = state["user_query"]

    try:

        airports = asyncio.run(
            aviation_mcp_call("list_airports        ")
        )

        airlines = asyncio.run(
            aviation_mcp_call("list_airlines")
        )

        prompt = FLIGHT_AGENT_PROMPT.format(
            query=query,
            airport_data=str(airports)[:3000],
            airline_data=str(airlines)[:3000]
        )

        flight_data = llm_text(
            "You are an expert travel flight planner.",
            prompt
        )

    except Exception as e:

        flight_data = f"Flight information unavailable: {str(e)}"

    return {
        "flight_results": flight_data,
        "messages": [
            AIMessage(content="Flight recommendations generated.")
        ],
        "llm_calls": state.get("llm_calls", 0) + 1
    }


# --------------------------------------------------
# HOTEL AGENT
# --------------------------------------------------

def hotel_agent(state: TravelState):

    print("\n===== INSIDE HOTEL AGENT =====")

    constraints = state.get("trip_constraints", {})

    destination = constraints.get("destination", "")

    query = (
        f"Recommended hotels and accommodation in {destination}. "
        f"Travel requirements: {state['user_query']}. "
        f"Include hotel names, locations, available price information "
        f"and sources where possible."
    )

    try:

        hotel_results = asyncio.run(
            tavily_mcp_search(query)
        )

        if not hotel_results:
            hotel_results = "No hotel information was returned by the search tool."

        hotel_results = str(hotel_results)

    except Exception as e:

        hotel_results = f"Hotel information unavailable: {str(e)}"

    print(hotel_results)

    return {
        "hotel_results": hotel_results,
        "messages": [
            AIMessage(content="Hotel research completed.")
        ],
        "llm_calls": state.get("llm_calls", 0) + 1
    }


# --------------------------------------------------
# WEATHER AGENT
# --------------------------------------------------

def weather_agent(state: TravelState):

    print("\n===== INSIDE WEATHER AGENT =====")

    constraints = state.get("trip_constraints", {})

    city = constraints.get("destination", "")

    if not city:

        return {
            "weather_results": "Weather unavailable: destination was not provided.",
            "messages": [
                AIMessage(content="Weather could not be retrieved.")
            ],
            "llm_calls": state.get("llm_calls", 0) + 1
        }

    try:

        weather_data = asyncio.run(
            weather_mcp_search(city)
        )

        forecast_data = asyncio.run(
            forcast_mcp_search(city)
        )

        weather_results = f"""
CURRENT WEATHER FOR {city}:

{weather_data}

WEATHER FORECAST:

{forecast_data}
"""

    except Exception as e:

        weather_results = f"Weather information unavailable: {str(e)}"

    print(weather_results)

    return {
        "weather_results": weather_results,
        "messages": [
            AIMessage(content=f"Weather research completed for {city}.")
        ],
        "llm_calls": state.get("llm_calls", 0) + 1
    }


# --------------------------------------------------
# BUDGET AGENT
# --------------------------------------------------


def budget_agent(state: TravelState):

    prompt = f"""
    Analyze whether this trip is realistic for the user's budget.

    User request:
    {state.get('user_query', '')}

    Constraints:
    {state.get('trip_constraints', {})}

    Flight results:
    {state.get('flight_results', '')}

    Hotel results:
    {str(state.get('hotel_results', ''))[:2000]}

    Weather results:
    {str(state.get('weather_results', ''))[:1000]}

    Provide:
    1. Estimated cost categories.
    2. Risk areas.
    3. Money-saving suggestions.
    4. Whether the plan is feasible.

    Clearly distinguish verified prices from estimates.
    Do not invent live booking prices.
    """

    result = llm_text(
        "You are a practical travel budget analyst.",
        prompt
    )

    return {
        "budget_results": result,
        "messages": [
            AIMessage(content="Budget agent completed.")
        ],
        "llm_calls": state.get("llm_calls", 0) + 1
    }



# --------------------------------------------------
# ITINERARY AGENT
# --------------------------------------------------

ITINERARY_AGENT_PROMPT = """
You are an expert AI Travel Planner.

Create a complete, practical and personalized travel itinerary
using the information provided by the specialist agents.

USER TRAVEL REQUEST:
{user_query}

TRAVEL CONSTRAINTS:
{trip_constraints}

FLIGHT INFORMATION:
{flight_results}

HOTEL INFORMATION:
{hotel_results}

WEATHER INFORMATION:
{weather_results}

BUDGET ANALYSIS:
{budget_results}

CREATE THESE SECTIONS:

1. TRIP OVERVIEW
   - Destination
   - Duration
   - Travel style
   - Number of travelers, if known
   - Estimated overall cost, if supportable

2. FLIGHT PLAN
   - Available flight recommendations
   - Airports and airlines, if known
   - Estimated airfare, if available
   - Booking advice

3. HOTEL RECOMMENDATIONS
   - Hotels returned by research
   - Locations and prices, if available
   - Suitable alternatives

4. DAY-WISE ITINERARY
   - Plan every travel day.
   - Organize sightseeing geographically.
   - Suggest meals and transportation.
   - Consider the available weather information.

5. WEATHER AND TRAVEL TIPS
   - Report available weather and forecasts.
   - Suggest appropriate clothing and precautions.

6. BUDGET BREAKDOWN
   - Flights
   - Hotels
   - Food
   - Transportation
   - Sightseeing
   - Other expenses
   - Approximate total

7. FINAL TRAVEL ADVICE
   - Booking advice
   - Money-saving suggestions
   - Important precautions

IMPORTANT RULES:

- Respect the user's budget and travel constraints.
- Do not invent confirmed flight schedules or hotel prices.
- Do not invent weather information.
- Do not claim that unavailable research was supplied.
- Label estimates clearly.
- If the origin, dates or number of travelers are missing,
  mention that the estimate is provisional.
- If a specialist agent reports an error or unavailable data,
  clearly disclose this.
- Do not silently replace missing specialist research with invented facts.
- Keep the itinerary realistic and easy to follow.

Return a well-structured Markdown travel plan.
"""


def itinerary_agent(state: TravelState):

    print("\n===== INSIDE ITINERARY AGENT =====")

    prompt = ITINERARY_AGENT_PROMPT.format(
        user_query=state.get("user_query", ""),
        trip_constraints=json.dumps(
            state.get("trip_constraints", {}),
            ensure_ascii=False
        ),
        flight_results=str(
            state.get("flight_results", "No flight research available.")
        )[:3000],
        hotel_results=str(
            state.get("hotel_results", "No hotel research available.")
        )[:3000],
        weather_results=str(
            state.get("weather_results", "No weather research available.")
        )[:2000],
        budget_results=str(
            state.get("budget_results", "No budget analysis available.")
        )[:2500]
    )

    try:

        response = llm.invoke([
            SystemMessage(
                content="You are an expert AI travel planner. "
                        "Never fabricate specialist research."
            ),
            HumanMessage(content=prompt)
        ])

        itinerary = response.content

    except Exception as e:

        itinerary = f"Itinerary generation failed: {str(e)}"

    return {
        "itinerary": itinerary,
        "messages": [
            AIMessage(content="Travel itinerary generated.")
        ],
        "llm_calls": state.get("llm_calls", 0) + 1
    }


# --------------------------------------------------
# HUMAN APPROVAL AGENT
# --------------------------------------------------

def human_approval_agent(state: TravelState):

    feedback = interrupt({
        "question": "Do you approve this itinerary?",
        "draft_itinerary": state.get("itinerary", ""),
        "approval_request": state.get("approval_request", ""),
        "expected_response": {
            "approved": True,
            "feedback": "Optional feedback for revision."
        }
    })

    approved = feedback.get("approved", False)

    human_feedback = feedback.get("feedback", "")

    return {
        "approved": approved,
        "human_feedback": human_feedback,
        "messages": [
            AIMessage(content="Human approval step completed.")
        ]
    }


# --------------------------------------------------
# FINAL RESPONSE AGENT
# --------------------------------------------------



def final_response_agent(state: TravelState):

    itinerary = str(state.get("itinerary", ""))
    budget = str(state.get("budget_results", ""))
    feedback = str(state.get("human_feedback", ""))

    # If approved, preserve the complete itinerary.
    # Do not ask another LLM to rewrite and shorten it.
    if state.get("approved", False):

        result = itinerary

    else:

        prompt = f"""
You are a professional travel planner.

Revise the COMPLETE itinerary using the user's feedback.

ORIGINAL USER REQUEST:
{state.get('user_query', '')}

COMPLETE ORIGINAL ITINERARY:
{itinerary}

USER FEEDBACK:
{feedback}

BUDGET ANALYSIS:
{budget}

INSTRUCTIONS:
- Preserve all seven days of the itinerary.
- Do not remove important activities or travel details.
- Apply the user's feedback.
- Do not invent confirmed prices or bookings.
- Return the complete revised itinerary.
"""

        try:
            result = llm_text(
                "You are a professional travel planner. "
                "Preserve the complete travel plan.",
                prompt
            )

        except Exception as e:
            print("Final response error:", e)
            result = itinerary

    return {
        "final_response": result,
        "messages": [AIMessage(content="Final travel plan prepared.")],
        "llm_calls": state.get("llm_calls", 0) + 1
    }
