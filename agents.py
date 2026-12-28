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
from config import revision_llm

llm = get_llm()



def llm_text(system: str, prompt: str) -> str:

    response = llm.invoke([
        SystemMessage(content=system),
        HumanMessage(content=prompt)
    ])

    return response.content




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
            aviation_mcp_call("list_airports")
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




BUDGET_RULES = """
BUDGET FORMAT (mandatory):
Where the budget breakdown belongs, output ONLY this block, with plain numbers
in rupees for the WHOLE trip and all travelers:

<budget>
LIMIT | 40000
Flights | 10000 | 14000
Hotels | 6000 | 9000
Food | 4000 | 6000
Transportation | 2000 | 3000
Sightseeing | 1500 | 2500
Other | 1000 | 2000
</budget>

The numbers above only show the format. Use your own estimates.
Each row is: category | lowest estimate | highest estimate.
LIMIT is the most the user is willing to spend. Write "LIMIT | none" if not given.
Never write a total, remaining amount or "within budget" verdict anywhere,
because the program calculates them.
"""

BUDGET_HEADING = "### Budget (calculated)"


def _number(text: str) -> int:

    return int(float(re.sub(r"[^\d.]", "", text)))


def _old_rows(itinerary: str) -> dict:

    section = itinerary.partition(BUDGET_HEADING)[2]
    rows = re.findall(
        r"^\| ([^|*]+?) \| ₹([\d,]+) \| ₹([\d,]+) \|$",
        section,
        flags=re.MULTILINE
    )
    return {name: (_number(low), _number(high)) for name, low, high in rows}


def apply_budget(text: str):
    """Replace the <budget> block with a table whose totals Python calculates."""

    match = re.search(r"<budget>(.*?)</budget>", text, re.DOTALL | re.IGNORECASE)

    if not match:
        raise ValueError("The model did not return a budget block.")

    limit = None
    rows = {}

    for line in match.group(1).strip().splitlines():

        parts = [part.strip() for part in line.strip().strip("|").split("|")]

        if parts[0].upper() == "LIMIT":
            if len(parts) > 1 and re.search(r"\d", parts[1]):
                limit = _number(parts[1])

        elif len(parts) == 3:
            low, high = sorted((_number(parts[1]), _number(parts[2])))
            rows[parts[0]] = (low, high)

    if not rows:
        raise ValueError("The budget block had no expense rows.")

    low_total = sum(low for low, _ in rows.values())
    high_total = sum(high for _, high in rows.values())

    table = [BUDGET_HEADING, "", "| Category | Low | High |", "|---|---|---|"]
    table += [f"| {name} | ₹{low:,} | ₹{high:,} |" for name, (low, high) in rows.items()]
    table.append(f"| **Total** | **₹{low_total:,}** | **₹{high_total:,}** |")

    if limit is not None:

        if high_total <= limit:
            verdict = "The estimate is within your limit."
        elif low_total > limit:
            verdict = "The estimate is over your limit."
        else:
            verdict = "The higher estimate goes over your limit."

        table += ["", f"Spending limit: ₹{limit:,}. {verdict}"]

    result = text[:match.start()] + "\n".join(table) + text[match.end():]

    return result, rows, limit


def describe_changes(old: dict, new: dict) -> str:

    lines = []

    for name in list(old) + [n for n in new if n not in old]:

        before = old.get(name, (0, 0))
        after = new.get(name, (0, 0))

        if before != after:
            lines.append(
                f"- {name}: ₹{before[0]:,} to ₹{before[1]:,} "
                f"is now ₹{after[0]:,} to ₹{after[1]:,}"
            )

    return "\n".join(lines) or "- No expense category changed."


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
   - Use the budget block described below.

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
    ) + BUDGET_RULES

    try:

        response = llm.invoke([
            SystemMessage(
                content="You are an expert AI travel planner. "
                        "Never fabricate specialist research."
            ),
            HumanMessage(content=prompt)
        ])

        itinerary = response.content

        try:
            itinerary = apply_budget(itinerary)[0]
        except ValueError as e:
            itinerary += f"\n\n> Budget total could not be verified: {e}"

    except Exception as e:

        itinerary = f"Itinerary generation failed: {str(e)}"

    return {
        "itinerary": itinerary,
        "messages": [
            AIMessage(content="Travel itinerary generated.")
        ],
        "llm_calls": state.get("llm_calls", 0) + 1
    }


def validate_budget_feedback(feedback, old_rows, new_rows):
    match = re.search(
        r"(?:reduce|decrease|lower|cut)\D{0,40}(?:₹|rs\.?|inr)?\s*([\d,]+)",
        feedback,
        re.IGNORECASE
    )

    if not match:
        return

    amount = int(match.group(1).replace(",", ""))

    old_low = sum(low for low, high in old_rows.values())
    old_high = sum(high for low, high in old_rows.values())

    new_low = sum(low for low, high in new_rows.values())
    new_high = sum(high for low, high in new_rows.values())

    if old_low - new_low != amount:
        raise ValueError(
            f"Budget validation failed: low estimate must decrease by "
            f"₹{amount:,}. Actual decrease: ₹{old_low - new_low:,}."
        )

    if old_high - new_high != amount:
        raise ValueError(
            f"Budget validation failed: high estimate must decrease by "
            f"₹{amount:,}. Actual decrease: ₹{old_high - new_high:,}."
        )

def revise_itinerary_agent(state: TravelState):

    print("\n===== REVISING ITINERARY =====")

    original_itinerary = state.get("itinerary", "")
    feedback = state.get("human_feedback", "")
    constraints = dict(state.get("trip_constraints", {}))

    # Remove the notes added by an earlier revision
    current = original_itinerary.split("\n\n## What changed")[0]
    current = re.sub(r"^> Your change was not applied.*\n\n", "", current)

    prompt = f"""
Revise the travel itinerary according to the user's feedback.

ORIGINAL USER REQUEST:
{state.get("user_query", "")}

TRAVEL CONSTRAINTS:
{constraints}

CURRENT ITINERARY:
{current}

USER FEEDBACK:
{feedback}

HOTEL RESEARCH:
{str(state.get("hotel_results", ""))[:800]}

RULES:
1. Do exactly what the feedback asks, and nothing more.
2. "I can spend more" or "increase my budget to X" changes LIMIT only.
   Do not raise any expense because the limit went up.
3. "Upgrade the hotel", "add an activity" or "use the extra money" changes the
   planned expenses in the affected categories.
4. If the feedback does not say which of these it means, change LIMIT only
   and say so under CHANGES.
5. Keep unaffected expense rows exactly as they are, with the same names.
6. Keep the same number of days, travelers and preferences.
7. Do not invent confirmed bookings or live prices.
8. Be concise. Use short table cells and drop repeated tips.
9. If the user asks to reduce expenses by ₹X, reduce BOTH the total low
   estimate and total high estimate by exactly ₹X. Reduce actual expense
   categories, not the spending limit. Never increase any expense category.
   Make sure the arithmetic is correct before returning the budget block.

Return the complete revised itinerary in Markdown, including the budget block.
After it, write a line containing only ---CHANGES--- followed by short bullet
points saying what you changed and why. Do not mention totals there.
""" + BUDGET_RULES
    revision_succeeded = False
    try:

        response = revision_llm.invoke([
            SystemMessage(content="You are a precise travel planner."),
            HumanMessage(content=prompt)
        ])

        if response.response_metadata.get("finish_reason") == "length":
            raise ValueError("The reply was cut off by the token limit.")

        body, _, changes = response.content.partition("---CHANGES---")

        revised, rows, limit = apply_budget(body.strip())

        old = _old_rows(current)

        if old:
            validate_budget_feedback(feedback, old, rows)

        if limit is not None:
            constraints["budget"] = str(limit)

        
        budget_changes = (
            describe_changes(old, rows) if old
            else "- The earlier budget could not be compared."
        )

        revised += (
            "\n\n## What changed\n\n"
            + (changes.strip() or "- No explanation was given.")
            + "\n\n**Expense changes (calculated):**\n\n"
            + budget_changes
        )
        revision_succeeded = True
        
    

    except Exception as e:

        print("Itinerary revision error:", e)
        revised = f"> Your change was not applied: {e}\n\n{current}"

    return {
        "itinerary": revised,
        "trip_constraints": constraints,
        "final_response": "",
        "approved": False,
        "messages": [
        AIMessage(
            content=(
                "Itinerary revision completed successfully."
                if revision_succeeded
                else "Itinerary revision failed. Original itinerary preserved."
            )
        )
    ],
        "llm_calls": state.get("llm_calls", 0) + 1
    }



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
        AIMessage(content="Human approval response received.")
    ]
}






def final_response_agent(state: TravelState):

    print("\n===== FINAL RESPONSE AGENT =====")

    itinerary = state.get("itinerary", "")

    return {
        "final_response": itinerary,
        "messages": [
            AIMessage(content="Final travel plan approved and prepared.")
        ]
    }