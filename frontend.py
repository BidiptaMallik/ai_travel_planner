
import streamlit as st
import uuid
import json
import ast
import re
from prod import memory
from langchain_core.messages import HumanMessage
from langgraph.types import Command
from graph import app


# =========================================================
# PAGE CONFIGURATION
# =========================================================

st.set_page_config(
    page_title="NEXUS AI | Travel Planner",
    page_icon="✈️",
    layout="wide",
    initial_sidebar_state="expanded",
)


# =========================================================
# SESSION STATE
# =========================================================

DEFAULTS = {
    "travel_input": "",
    "thread_id": str(uuid.uuid4()),
    "graph_config": None,
    "graph_result": None,
    "pending_approval": None,
    "user_id": "traveller",
    "approval_feedback": "",
}

for key, value in DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = value


# =========================================================
# CUSTOM CSS — ORIGINAL NEXUS DESIGN
# =========================================================

st.markdown(
    """
    <style>
    .stApp {
        background:
            radial-gradient(circle at 10% 10%, #172554 0%, transparent 35%),
            radial-gradient(circle at 90% 20%, #3b0764 0%, transparent 30%),
            linear-gradient(135deg, #070b18, #0b1020 55%, #10152b);
        color: #f8fafc;
    }

    .block-container {
        padding-top: 2rem;
        padding-bottom: 3rem;
        max-width: 1450px;
    }

    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #080e20, #11152c);
        border-right: 1px solid #26345a;
    }

    [data-testid="stSidebar"] * {
        color: #e2e8f0;
    }

    .hero {
        padding: 35px 25px;
        border-radius: 22px;
        background: linear-gradient(
            115deg,
            rgba(30, 64, 175, 0.35),
            rgba(109, 40, 217, 0.30),
            rgba(8, 145, 178, 0.20)
        );
        border: 1px solid rgba(129, 140, 248, 0.35);
        text-align: center;
        box-shadow: 0 10px 45px rgba(0,0,0,0.25);
        margin-bottom: 25px;
    }

    .hero h1 {
        font-size: 43px;
        font-weight: 900;
        letter-spacing: 1px;
        background: linear-gradient(90deg, #60a5fa, #c084fc, #22d3ee);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
    }

    .hero p {
        color: #cbd5e1;
        font-size: 15px;
    }

    .metric-card {
        background: linear-gradient(145deg, #151f3b, #10182d);
        border: 1px solid #33446e;
        border-radius: 15px;
        padding: 18px;
        text-align: center;
        min-height: 100px;
    }

    .metric-card h2 {
        font-size: 27px;
        margin: 0;
        color: #67e8f9;
    }

    .metric-card p {
        color: #a5b4fc;
        margin: 5px 0 0 0;
        font-size: 13px;
    }

    .destination-card {
        height: 145px;
        border-radius: 16px;
        background-size: cover;
        background-position: center;
        display: flex;
        align-items: end;
        justify-content: center;
        padding-bottom: 14px;
        color: white;
        font-size: 17px;
        font-weight: 800;
        text-shadow: 2px 2px 5px black;
        border: 1px solid rgba(255,255,255,0.2);
        transition: all 0.3s ease;
    }

    .stButton > button {
        width: 100%;
        min-height: 45px;
        border-radius: 11px;
        border: 1px solid #5368bc;
        background: linear-gradient(90deg, #2563eb, #7c3aed);
        color: white;
        font-weight: 750;
        transition: all 0.25s ease;
    }

    .stButton > button:hover {
        border: 1px solid #67e8f9;
        background: linear-gradient(90deg, #0891b2, #6366f1);
        transform: translateY(-2px);
        color: white;
    }

    .stTextArea textarea,
    .stTextInput input {
        background-color: #101a31 !important;
        color: #f8fafc !important;
        border: 1px solid #46577f !important;
        border-radius: 12px !important;
    }

    .stTextArea textarea:focus,
    .stTextInput input:focus {
        border: 1px solid #38bdf8 !important;
        box-shadow: 0 0 10px rgba(56,189,248,0.2);
    }

    [data-testid="stExpander"] {
        background: rgba(17, 27, 51, 0.85);
        border: 1px solid #34466f;
        border-radius: 13px;
        margin-bottom: 12px;
    }

    .agent-pill {
        display: inline-block;
        padding: 9px 13px;
        border-radius: 30px;
        margin: 5px;
        font-size: 13px;
        font-weight: 700;
        border: 1px solid;
    }

    .agent-active {
        color: #67e8f9;
        background: rgba(8,145,178,0.15);
        border-color: #0891b2;
    }

    .agent-inactive {
        color: #94a3b8;
        background: rgba(71,85,105,0.15);
        border-color: #475569;
    }

    .approval-panel {
        padding: 22px;
        border-radius: 17px;
        background: linear-gradient(120deg, #172554, #312e81);
        border: 1px solid #6366f1;
    }

    .footer {
        text-align: center;
        color: #64748b;
        padding: 30px 0 10px 0;
        font-size: 12px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# =========================================================
# HELPER FUNCTIONS
# =========================================================

def get_interrupt_data(result):
    """Extract the first LangGraph interrupt payload."""

    interruptions = (
        result.get("__interrupt__", [])
        if isinstance(result, dict)
        else []
    )

    if interruptions:
        first = interruptions[0]
        return getattr(first, "value", first)

    return {}


def has_content(value):
    if value is None:
        return False

    if isinstance(value, str):
        return bool(value.strip())

    if isinstance(value, (dict, list, tuple, set)):
        return bool(value)

    return True


def normalize_mcp_output(value):
    """
    Convert MCP text wrappers and JSON strings into
    normal Python dictionaries/lists.
    """

    if isinstance(value, list):
        return [
            normalize_mcp_output(item)
            for item in value
        ]

    if isinstance(value, dict):

        if value.get("type") == "text" and "text" in value:
            return normalize_mcp_output(value["text"])

        return {
            key: normalize_mcp_output(item)
            for key, item in value.items()
        }

    if isinstance(value, str):
        cleaned = value.strip()

        if cleaned.startswith("{") or cleaned.startswith("["):

            try:
                return normalize_mcp_output(json.loads(cleaned))
            except (json.JSONDecodeError, TypeError):
                pass

            # Some MCP responses appear as Python representations
            # instead of valid JSON.
            try:
                parsed = ast.literal_eval(cleaned)

                if isinstance(parsed, (dict, list)):
                    return normalize_mcp_output(parsed)

            except (ValueError, SyntaxError):
                pass

    return value

def clean_markdown(text):
    """Clean broken HTML line breaks from LLM Markdown output."""

    import html

    text = html.unescape(str(text))

    # Process each line separately so Markdown tables remain valid.
    cleaned_lines = []

    for line in text.splitlines():

        if "|" in line:
            # Inside a table cell, use separators instead of new lines.
            line = re.sub(
                r"\\?\s*<br\s*/?>",
                " • ",
                line,
                flags=re.IGNORECASE
            )
        else:
            # Outside tables, convert HTML breaks into real new lines.
            line = re.sub(
                r"\\?\s*<br\s*/?>",
                "\n",
                line,
                flags=re.IGNORECASE
            )

        cleaned_lines.append(line)

    return "\n".join(cleaned_lines)

def display_result(value):
    """General Markdown and structured-data renderer."""

    value = normalize_mcp_output(value)

    if not has_content(value):
        st.info("No information returned by this agent.")
        return

    if isinstance(value, str):

        cleaned_text = clean_markdown(value)
        st.markdown(cleaned_text)

    elif isinstance(value, dict):

        if value.get("results"):
            display_search_results(value["results"])

            if value.get("answer"):
                st.markdown(clean_markdown(value["answer"]))

        elif value.get("answer"):
            st.markdown(clean_markdown(value["answer"]))

        else:
            st.json(value)

    elif isinstance(value, list):

        for item in value:
            display_result(item)

    else:
        st.write(value)


def display_search_results(results):
    """Display Tavily-style search results."""

    if not results:
        st.info("No search results were returned.")
        return

    for index, item in enumerate(results, start=1):

        if not isinstance(item, dict):
            st.write(item)
            continue

        title = item.get("title") or f"Research result {index}"
        content = item.get("content") or item.get("snippet") or ""
        url = item.get("url", "")
        score = item.get("score")

        with st.container(border=True):

            st.markdown(f"#### {index}. {title}")

            if content:
                st.write(content)

            if score is not None:
                st.caption(f"Search relevance score: {score}")

            if isinstance(url, str) and url.startswith(("https://", "http://")):
                st.markdown(f"[Read original source]({url})")


def get_agent_value(result, *keys):
    """Return the first populated value among alternative state keys."""

    for key in keys:
        value = result.get(key)

        if has_content(value):
            return value

    return None


# =========================================================
# AGENT-SPECIFIC RENDERERS
# =========================================================

def render_supervisor_results(result):

    st.markdown("### 🧠 Supervisor Analysis")

    selected_agents = result.get("selected_agents", [])

    if not isinstance(selected_agents, list):
        selected_agents = []

    constraints = result.get("trip_constraints", {})

    st.markdown("#### Selected Specialist Agents")

    if selected_agents:
        for agent in selected_agents:
            st.success(str(agent).replace("_", " ").title())
    else:
        st.warning("No selected agents were returned.")

    st.markdown("#### Extracted Travel Requirements")

    if isinstance(constraints, dict) and constraints:

        display_constraints = {
            key.replace("_", " ").title(): value
            for key, value in constraints.items()
        }

        st.table(display_constraints)

    else:
        st.info("No travel constraints were returned.")

    reasoning = result.get("supervisor_reasoning", "")

    if has_content(reasoning):
        st.markdown("#### Supervisor Reasoning")
        display_result(reasoning)

    missing = result.get("missing_information", [])

    if missing:
        st.warning("Missing information")

        for item in missing:
            st.write(f"• {item}")


def render_flight_results(value, constraints=None):

    st.markdown("### ✈️ Flight Research Dashboard")

    if not has_content(value):
        st.info("No flight information was returned.")
        return

    constraints = constraints or {}

    origin = constraints.get("origin", "Not provided")
    destination = constraints.get("destination", "Not provided")
    duration = constraints.get("duration", "Not specified")
    budget = constraints.get("budget", "Not specified")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Departure", str(origin))
    col2.metric("Destination", str(destination))
    col3.metric("Duration", str(duration))
    col4.metric("Budget", str(budget))

    if origin == "Not provided":
        st.warning(
            "Departure city was not extracted. "
            "The flight report may contain general airport suggestions "
            "rather than a confirmed route."
        )

    st.markdown("---")
    st.markdown("#### 🛫 Flight Information")

    with st.container(border=True):
        display_result(value)

    st.markdown("---")

    status_col1, status_col2 = st.columns(2)

    with status_col1:
        st.info(
            "Flight research: Displaying the recommendations "
            "returned by the Flight Agent."
        )

    with status_col2:
        st.warning(
            "Booking status: No confirmed booking or live fare "
            "should be assumed unless the agent explicitly returned it."
        )

    st.caption(
        "Verify schedules, prices and seat availability with the airline "
        "or booking provider before purchasing."
    )


def render_hotel_results(value):

    st.markdown("### 🏨 Hotel & Accommodation Research")

    if not has_content(value):
        st.info("No hotel information was returned.")
        return

    value = normalize_mcp_output(value)

    if isinstance(value, list):

        # MCP responses may be a list containing one JSON response.
        for item in value:

            if isinstance(item, dict) and item.get("results"):

                if item.get("query"):
                    st.caption(f"Research query: {item['query']}")

                display_search_results(item["results"])

                if item.get("answer"):
                    st.markdown("#### Research Summary")
                    st.markdown(item["answer"])

            else:
                display_result(item)

    elif isinstance(value, dict):

        if value.get("query"):
            st.caption(f"Research query: {value['query']}")

        if value.get("results"):
            display_search_results(value["results"])

        if value.get("answer"):
            st.markdown("#### Research Summary")
            st.markdown(value["answer"])

        if not value.get("results") and not value.get("answer"):
            display_result(value)

    else:
        display_result(value)


def render_weather_results(value):

    st.markdown("### 🌤️ Destination Weather Dashboard")

    value = normalize_mcp_output(value)

    # Extract the MCP response from the weather agent's text output.
    def extract_weather_data(section):

        if not section:
            return None

        section = str(section).strip()

        try:
            parsed = ast.literal_eval(section)

            if isinstance(parsed, (dict, list)):
                return normalize_mcp_output(parsed)

        except (ValueError, SyntaxError):
            pass

        try:
            return normalize_mcp_output(json.loads(section))
        except (json.JSONDecodeError, TypeError):
            return None

    # Handle the current format returned by your Weather Agent.
    if isinstance(value, str):

        current_match = re.search(
            r"CURRENT WEATHER FOR.*?:\s*(.*?)(?=WEATHER FORECAST:|$)",
            value,
            re.IGNORECASE | re.DOTALL
        )

        forecast_match = re.search(
            r"WEATHER FORECAST:\s*(.*)$",
            value,
            re.IGNORECASE | re.DOTALL
        )

        current_data = extract_weather_data(
            current_match.group(1) if current_match else ""
        )

        forecast_data = extract_weather_data(
            forecast_match.group(1) if forecast_match else ""
        )

    else:
        current_data = None
        forecast_data = None

    # Also support already structured weather responses.
    if isinstance(value, dict):

        current_data = value.get("current") or value.get("current_weather")
        forecast_data = value.get("forecast") or value.get("forecast_data")

    # Handle MCP wrappers.
    def unwrap(data):

        data = normalize_mcp_output(data)

        if isinstance(data, list):

            for item in data:
                if isinstance(item, dict):
                    if "temperature_c" in item or "forecast" in item:
                        return item

        return data

    current_data = unwrap(current_data)
    forecast_data = unwrap(forecast_data)

    # CURRENT WEATHER
    st.markdown("---")
    st.markdown("#### 🌡️ Current Weather")

    if isinstance(current_data, dict):

        city = current_data.get("city", "Unknown location")
        temperature = current_data.get("temperature_c")
        feels_like = current_data.get("feels_like_c")
        humidity = current_data.get("humidity")
        condition = current_data.get("condition", "Unavailable")
        wind = current_data.get("wind_speed")

        st.markdown(f"### 📍 {city}")

        col1, col2, col3, col4 = st.columns(4)

        col1.metric(
            "Temperature",
            f"{temperature} °C" if temperature is not None else "N/A"
        )

        col2.metric(
            "Feels Like",
            f"{feels_like} °C" if feels_like is not None else "N/A"
        )

        col3.metric(
            "Humidity",
            f"{humidity}%" if humidity is not None else "N/A"
        )

        col4.metric(
            "Wind Speed",
            f"{wind} m/s" if wind is not None else "N/A"
        )

        st.info(f"🌦️ Current Condition: **{condition.title()}**")

    else:
        st.warning("Current weather data could not be extracted.")
        if has_content(value):
            display_result(value)

    # WEATHER FORECAST
    st.markdown("---")
    st.markdown("#### 📅 Upcoming Weather Forecast")

    forecast_rows = []

    if isinstance(forecast_data, dict):

        forecast_rows = forecast_data.get("forecast", [])

    elif isinstance(forecast_data, list):

        forecast_rows = forecast_data

    if forecast_rows:

        import pandas as pd

        forecast_df = pd.DataFrame(forecast_rows)

        if "datetime" in forecast_df.columns:
            forecast_df["datetime"] = pd.to_datetime(
                forecast_df["datetime"],
                errors="coerce"
            ).dt.strftime("%d %b %Y, %I:%M %p")

        forecast_df = forecast_df.rename(columns={
            "datetime": "Date & Time",
            "temperature": "Temperature (°C)",
            "weather": "Weather Condition"
        })

        st.dataframe(
            forecast_df,
            use_container_width=True,
            hide_index=True
        )

        st.caption(
            "Forecast information is based on the data returned by your Weather MCP."
        )

    else:
        st.warning("No forecast information was available.")



def render_budget_results(value):

    st.markdown("### 💰 Budget & Cost Analysis")

    if not has_content(value):
        st.info("No budget assessment was returned.")
        return

    with st.container(border=True):
        display_result(value)



def render_itinerary_results(value):

    st.markdown("### 🗺️ Complete Travel Itinerary")

    if not has_content(value):
        st.info("No itinerary was returned.")
        return

    value = normalize_mcp_output(value)

    # Handle normal Markdown responses
    if isinstance(value, str):
        with st.container(border=True):
            st.markdown(clean_markdown(value))
        return

    # Handle structured itinerary responses
    if isinstance(value, dict):

        with st.container(border=True):

            st.markdown("#### 📌 Trip Overview")

            overview = value.get("trip_overview", {})

            if isinstance(overview, dict):
                cols = st.columns(4)

                fields = [
                    ("Destination", overview.get("destination")),
                    ("Duration", overview.get("duration")),
                    ("Travellers", overview.get("travelers")),
                    ("Budget", overview.get("total_budget")),
                ]

                for col, (label, item) in zip(cols, fields):
                    with col:
                        st.metric(label, str(item or "N/A"))

            else:
                st.write(overview)

            # DAY-WISE SCHEDULE
            days = value.get("days", value.get("daily_itinerary", []))

            st.markdown("---")
            st.markdown("#### 📅 Day-wise Schedule")

            if isinstance(days, list) and days:

                for index, day in enumerate(days, start=1):

                    if not isinstance(day, dict):
                        with st.expander(f"Day {index}", expanded=True):
                            display_result(day)
                        continue

                    day_number = day.get("day", index)
                    title = day.get("title", day.get("theme", "Daily Exploration"))
                    date = day.get("date", "")

                    heading = f"Day {day_number} — {title}"

                    if date:
                        heading += f" ({date})"

                    with st.expander(heading, expanded=True):

                        for period in ["morning", "afternoon", "evening"]:

                            activity = day.get(period)

                            if activity:
                                st.markdown(f"##### {period.title()}")

                                if isinstance(activity, dict):
                                    st.write(
                                        activity.get("activity", "")
                                        or activity.get("description", "")
                                    )

                                    if activity.get("location"):
                                        st.write(
                                            f"📍 Location: {activity['location']}"
                                        )

                                    if activity.get("transport"):
                                        st.write(
                                            f"🚆 Transport: {activity['transport']}"
                                        )

                                    if activity.get("duration"):
                                        st.write(
                                            f"⏱️ Duration: {activity['duration']}"
                                        )

                                else:
                                    display_result(activity)

                        if day.get("attractions"):
                            st.markdown("##### 📍 Attractions")
                            display_result(day["attractions"])

                        if day.get("food"):
                            st.markdown("##### 🍜 Food Recommendations")
                            display_result(day["food"])

                        if day.get("transport"):
                            st.markdown("##### 🚆 Transportation")
                            display_result(day["transport"])

                        if day.get("estimated_cost") is not None:
                            st.markdown("##### 💰 Estimated Daily Cost")
                            st.write(day["estimated_cost"])

                        if day.get("tips"):
                            st.markdown("##### 💡 Travel Tips")
                            display_result(day["tips"])

            else:
                st.warning(
                    "The itinerary response does not contain "
                    "a structured day-wise schedule."
                )

                display_result(value)

            # ALTERNATIVE ACTIVITIES
            alternatives = value.get("alternative_activities")

            if alternatives:
                st.markdown("---")
                st.markdown("#### 🌧️ Alternative Activities")
                display_result(alternatives)

            # GENERAL TRAVEL TIPS
            tips = value.get("travel_tips")

            if tips:
                st.markdown("---")
                st.markdown("#### 💡 Important Travel Tips")
                display_result(tips)

            st.success("Your itinerary has been displayed.")

    elif isinstance(value, list):
        for index, item in enumerate(value, start=1):
            with st.expander(f"Itinerary Section {index}", expanded=True):
                display_result(item)

    else:
        display_result(value)

# =========================================================
# AGENT PIPELINE
# =========================================================

def render_agent_pipeline(selected_agents, result):

    selected = {
        str(agent).lower().replace(" ", "_")
        for agent in (selected_agents or [])
    }

    # Also mark agents active when their results exist.
    agent_data = [
        ("🧠", "Supervisor", True, True),
        ("✈️", "Flight Agent", "flight_agent",
         has_content(result.get("flight_results"))),
        ("🏨", "Hotel Agent", "hotel_agent",
         has_content(result.get("hotel_results"))),
        ("🌤️", "Weather Agent", "weather_agent",
         has_content(result.get("weather_results"))),
        ("💰", "Budget Agent", "budget_agent",
         has_content(get_agent_value(
             result, "budget_results", "busget_results"
         ))),
        ("🗺️", "Itinerary Agent", "itinerary_agent",
         has_content(result.get("itinerary"))),
        ("🤖", "Final Agent", True,
         has_content(result.get("final_response"))),
    ]

    html = ""

    for icon, name, agent_key, has_result in agent_data:

        if agent_key is True:
            active = True
        else:
            active = (
                agent_key in selected
                or has_result
            )

        css_class = (
            "agent-active"
            if active
            else "agent-inactive"
        )

        status = (
            "RESULT AVAILABLE"
            if has_result
            else "SELECTED"
            if active
            else "NOT SELECTED"
        )

        html += (
            f'<span class="agent-pill {css_class}">'
            f"{icon} {name} · {status}</span>"
        )

    st.html(html)


def render_final_response(result):

    st.markdown("---")
    st.markdown("## 🌍 Your Complete Travel Plan")

    # Final response may be a Markdown string
    if isinstance(result, str):
        with st.container(border=True):
            st.markdown(clean_markdown(result))
        return

    # Handle dictionary responses
    if isinstance(result, dict):

        constraints = result.get("trip_constraints", {})

        if not isinstance(constraints, dict):
            constraints = {}

        with st.container(border=True):

            st.markdown("### 📌 Trip Overview")

            if constraints:
                display_constraints = {
                    key.replace("_", " ").title(): value
                    for key, value in constraints.items()
                }
                st.table(display_constraints)

            sections = [
                ("✈️ Flight Details", "flight_results"),
                ("🏨 Hotel & Accommodation", "hotel_results"),
                ("🌤️ Weather Report", "weather_results"),
                ("💰 Budget Breakdown", "budget_results"),
                ("🗺️ Travel Itinerary", "itinerary"),
            ]

            for heading, key in sections:

                value = result.get(key)

                if key == "budget_results" and not has_content(value):
                    value = result.get("busget_results")

                if key == "itinerary" and not has_content(value):
                    value = result.get("itinerary_results")

                st.markdown("---")
                st.markdown(f"### {heading}")

                if has_content(value):
                    display_result(value)
                else:
                    st.info("No information returned by this agent.")

    else:
        st.warning("The final response has an unsupported format.")
        display_result(result)


# =========================================================
# COMPLETE TRIP RESULTS
# =========================================================

def render_trip_results(result):

    if not isinstance(result, dict):
        st.error("Invalid graph result. Expected a dictionary from LangGraph.")
        st.write(result)
        return

    selected_agents = result.get("selected_agents", [])

    if not isinstance(selected_agents, list):
        selected_agents = []

    constraints = result.get("trip_constraints", {})

    if not isinstance(constraints, dict):
        constraints = {}

    st.markdown("### ⚡ AI Agent Pipeline")

    render_agent_pipeline(selected_agents, result)

    with st.expander("🧠 Supervisor Agent — Travel Analysis", expanded=True):
        render_supervisor_results(result)

    flight_value = get_agent_value(result, "flight_results")

    if "flight_agent" in selected_agents or has_content(flight_value):
        with st.expander("✈️ Flight Agent — Flight Information", expanded=True):
            render_flight_results(flight_value, constraints)

    hotel_value = get_agent_value(result, "hotel_results")

    if "hotel_agent" in selected_agents or has_content(hotel_value):
        with st.expander("🏨 Hotel Agent — Accommodation", expanded=True):
            render_hotel_results(hotel_value)

    weather_value = get_agent_value(result, "weather_results")

    if "weather_agent" in selected_agents or has_content(weather_value):
        with st.expander("🌤️ Weather Agent — Destination Weather", expanded=False):
            render_weather_results(weather_value)

    budget_value = get_agent_value(
        result, "budget_results", "busget_results"
    )

    if "budget_agent" in selected_agents or has_content(budget_value):
        with st.expander("💰 Budget Agent — Cost Estimation", expanded=True):
            render_budget_results(budget_value)

    itinerary_value = get_agent_value(
        result, "itinerary", "itinerary_results"
    )

    if "itinerary_agent" in selected_agents or has_content(itinerary_value):
        with st.expander("🗺️ Itinerary Agent — Day-wise Travel Plan", expanded=True):
            render_itinerary_results(itinerary_value)

    final_response = result.get("final_response")

    if has_content(final_response):
        render_final_response(final_response)
    else:
        st.info(
            "The graph has not returned a final_response field yet. "
            "The available specialist-agent results are displayed above."
        )
# =========================================================
# RESUME GRAPH AFTER HUMAN APPROVAL
# =========================================================

def resume_graph(approved, feedback=""):

    if not st.session_state.graph_config:
        st.error(
            "No active trip session was found. "
            "Please generate the trip again."
        )
        return

    result = app.invoke(
        Command(
            resume={
                "approved": approved,
                "feedback": feedback,
            }
        ),
        config=st.session_state.graph_config,
    )

    st.session_state.graph_result = result

    if "__interrupt__" in result:
        st.session_state.pending_approval = get_interrupt_data(result)
    else:
        st.session_state.pending_approval = None

    # Do not modify approval_feedback here.
    # Streamlit has already instantiated its text-area widget.
    # Clear feedback on the next Streamlit rerun.
    st.session_state.clear_approval_feedback = True

    st.rerun()


# =========================================================
# SIDEBAR
# =========================================================

with st.sidebar:

    st.markdown("## 🌐 NEXUS AI")

    st.caption("INTELLIGENT TRAVEL ORCHESTRATION")

    st.markdown("---")

    st.markdown("### 👤 Traveller Profile")

    user_id = st.text_input(
        "User ID",
        value=st.session_state.user_id,
        key="sidebar_user_id",
    )

    st.session_state.user_id = user_id.strip()

    
    # ---------------- SAVED CHATS ----------------
    st.markdown("---")
    st.markdown("### 💬 Saved Chats")

    user = st.session_state.user_id

    if user:
        saved = list(memory.chats(user))
        current = (st.session_state.graph_config or {}).get(
            "configurable", {}
        ).get("thread_id")

        # Save the current trip once
        if current and st.session_state.graph_result:
            if current not in [c["thread_id"] for c in saved]:
                title = st.session_state.graph_result.get("user_query") or "My trip"
                memory.save_chat(user, current, title)
                saved = list(memory.chats(user))

        # Show saved trips, newest first
        for item in reversed(saved):
            tid = item["thread_id"]
            icon = "🟢" if tid == current else "💬"

            if st.button(f"{icon} {item['title'][:35]}", key=f"chat_{tid}"):
                config = {"configurable": {"thread_id": tid}}
                state = app.get_state(config)

                if not state.values:
                    st.warning("This trip's data is no longer available.")
                else:
                    result = dict(state.values)
                    waiting = [i for task in state.tasks for i in task.interrupts]

                    if waiting:
                        result["__interrupt__"] = waiting

                    st.session_state.graph_config = config
                    st.session_state.graph_result = result
                    st.session_state.pending_approval = (
                        get_interrupt_data(result) if waiting else None
                    )
                    st.session_state.thread_id = tid
                    st.session_state.travel_input = result.get("user_query", "")
                    st.session_state.approval_feedback = ""
                    st.rerun()

    st.markdown("---")

    st.markdown("### ⚙️ AI TECHNOLOGY")

    st.info("🧠 LangGraph — Multi-Agent System")
    st.info("⚡ Groq — LLM")
    st.info("🗄️ PostgreSQL — Checkpointing")
    st.info("🔎 Tavily — Web Research")
    st.info("✈️ AviationStack — Flight Data")
    st.info("🌤️ Weather MCP — Forecasts")

    st.markdown("---")

    st.markdown("### 🤖 SPECIALIST AGENTS")

    st.write("🧠 Supervisor Agent")
    st.write("✈️ Flight Agent")
    st.write("🏨 Hotel Agent")
    st.write("🌤️ Weather Agent")
    st.write("💰 Budget Agent")
    st.write("🗺️ Itinerary Agent")
    st.write("🤖 Final Response Agent")

    st.markdown("---")

    if st.button("🗑️ Start New Trip", key="new_trip_button"):

        st.session_state.graph_result = None
        st.session_state.pending_approval = None
        st.session_state.graph_config = None
        st.session_state.travel_input = ""
        st.session_state.approval_feedback = ""
        st.session_state.thread_id = str(uuid.uuid4())

        st.rerun()


# =========================================================
# MAIN HEADER
# =========================================================

st.html(
    """
    <div class="hero">
        <h1>✈️ NEXUS AI TRAVEL PLANNER</h1>
        <p>
            Your intelligent multi-agent travel companion.
            Research destinations, discover flights, compare hotels,
            calculate budgets and build personalized itineraries.
        </p>
    </div>
    """
)


# =========================================================
# DASHBOARD METRICS
# =========================================================

metric_cols = st.columns(4)

metrics = [
    ("07", "AI Components"),
    ("05", "Specialist Agents"),
    ("24/7", "AI Assistance"),
    ("100%", "Personalized Planning"),
]

for col, (number, label) in zip(metric_cols, metrics):

    with col:
        st.html(
            f"""
            <div class="metric-card">
                <h2>{number}</h2>
                <p>{label}</p>
            </div>
            """
        )


# =========================================================
# DESTINATION CARDS
# =========================================================

st.markdown("### 🌍 Explore Popular Destinations")

DESTINATIONS = [
    ("Tokyo", "https://images.unsplash.com/photo-1540959733332-eab4deabeeaf"),
    ("Paris", "https://images.unsplash.com/photo-1502602898657-3e91760cbb34"),
    ("Bangkok", "https://images.unsplash.com/photo-1508009603885-50cf7c579365"),
    ("Rome", "https://images.unsplash.com/photo-1552832230-c0197dd311b5"),
    ("Dubai", "https://images.unsplash.com/photo-1512453979798-5ea266f8880c"),
]

destination_cols = st.columns(5)

for col, (name, image_url) in zip(destination_cols, DESTINATIONS):

    with col:
        st.html(
            f"""
            <div class="destination-card"
                 style="background-image:
                 linear-gradient(transparent,rgba(0,0,0,.8)),
                 url('{image_url}');">
                {name}
            </div>
            """
        )


# =========================================================
# QUICK TRIP IDEAS
# =========================================================

st.markdown("### 💡 Quick Trip Ideas")

suggestions = [
    "Plan a 7-day Japan trip under ₹2 lakh.",
    "Plan a 5-day Paris trip for two adults.",
    "Plan a weekend trip to Dubai.",
    "Plan a 10-day Bali backpacking trip.",
]

suggestion_cols = st.columns(4)

for index, col in enumerate(suggestion_cols):

    with col:

        if st.button(
            suggestions[index],
            key=f"suggestion_{index}",
        ):
            st.session_state.travel_input = suggestions[index]
            st.rerun()


# =========================================================
# TRAVEL INPUT
# =========================================================

st.markdown("---")

st.markdown("### 🗺️ Design Your Journey")

travel_request = st.text_area(
    "Describe your travel requirements",
    height=140,
    placeholder=(
        "Example: Plan a 6-day trip to Delhi from Kolkata "
        "for 2 adults. Budget ₹35,000 per person. "
        "Find flights, comfortable hotels, weather, "
        "sightseeing, local food and transportation."
    ),
    key="travel_input",
)


# =========================================================
# GENERATE TRAVEL PLAN
# =========================================================

if st.button(
    "🚀 GENERATE MY TRAVEL PLAN",
    use_container_width=True,
):

    if not st.session_state.user_id:

        st.error("Please enter a valid User ID.")

    elif not travel_request.strip():

        st.warning("Please describe your trip first.")

    else:

        

        st.session_state.graph_config = {
            "configurable": {
                "thread_id": st.session_state.thread_id,
            }
        }

        initial_state = {
            "user_query": travel_request.strip(),
            "messages": [
                HumanMessage(content=travel_request.strip())
            ],
            "llm_calls": 0,
        }

        try:

            with st.spinner(
                "🧠 Supervisor is coordinating your specialist agents..."
            ):

                result = app.invoke(
                    initial_state,
                    config=st.session_state.graph_config,
                )

            st.session_state.graph_result = result

            if "__interrupt__" in result:
                st.session_state.pending_approval = get_interrupt_data(result)
            else:
                st.session_state.pending_approval = None

            st.rerun()

        except Exception as error:
            st.error(f"Travel planning failed: {error}")


# =========================================================
# HUMAN APPROVAL
# =========================================================

if st.session_state.pending_approval is not None:

    interrupt_data = st.session_state.pending_approval or {}

    graph_result = st.session_state.graph_result or {}

    draft_itinerary = interrupt_data.get(
        "draft_itinerary",
        graph_result.get("itinerary", ""),
    )

    st.markdown("---")

    st.html(
        """
        <div class="approval-panel">
            <h2>🛡️ Human Approval Required</h2>
            <p>
                Your AI agents have prepared a draft itinerary.
                Review it before approving the final travel plan.
            </p>
        </div>
        """
    )

    st.markdown("### 🗺️ Draft Travel Itinerary")

    display_result(draft_itinerary)

    # Supporting specialist results
    with st.expander(
        "Review specialist-agent results",
        expanded=False,
    ):

        for key, heading, renderer in [
            ("flight_results", "✈️ Flight Agent", render_flight_results),
            ("hotel_results", "🏨 Hotel Agent", render_hotel_results),
            ("weather_results", "🌤️ Weather Agent", render_weather_results),
            ("budget_results", "💰 Budget Agent", render_budget_results),
        ]:

            st.markdown(f"#### {heading}")

            value = graph_result.get(key)

            if key == "budget_results" and not has_content(value):
                value = graph_result.get("busget_results")

            if key == "flight_results":
                renderer(value, graph_result.get("trip_constraints", {}))
            else:
                renderer(value)

    if st.session_state.pop("clear_approval_feedback", False):
        st.session_state.approval_feedback = ""

    feedback = st.text_area(
        "Your feedback (if changes are required)",
        placeholder=(
            "Example: Reduce hotel expenses, add more sightseeing, "
            "or change transportation options."
        ),
        key="approval_feedback",
    )

    approval_cols = st.columns(2)

    with approval_cols[0]:

        if st.button(
            "✅ Approve My Itinerary",
            key="approve_itinerary",
        ):

            try:
                with st.spinner("Finalizing your travel plan..."):
                    resume_graph(True, "")

            except Exception as error:
                st.error(f"Approval failed: {error}")

    with approval_cols[1]:

        if st.button(
            "🔄 Request Changes",
            key="request_changes",
        ):

            if not feedback.strip():

                st.warning("Please describe the changes you want.")

            else:

                try:
                    with st.spinner("Updating your travel itinerary..."):
                        resume_graph(False, feedback.strip())

                except Exception as error:
                    st.error(f"Could not update itinerary: {error}")


# =========================================================
# DISPLAY RESULTS
# =========================================================

elif st.session_state.graph_result is not None:

    result = st.session_state.graph_result

    st.markdown("---")
    st.markdown("## 📊 Your AI Travel Dashboard")

    if isinstance(result, dict):
        render_trip_results(result)

        if has_content(result.get("final_response")):
            st.success("🎉 Your travel plan has been finalized!")
    else:
        st.error("Unexpected response received from LangGraph.")
        display_result(result)

# =========================================================
# FOOTER
# =========================================================

st.html(
    """
    <div class="footer">
        NEXUS AI · MULTI-AGENT TRAVEL PLANNING SYSTEM
        <br>
        Powered by LangGraph · Groq · MCP · Tavily · AviationStack
    </div>
    """
)
