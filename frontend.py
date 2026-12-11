
import streamlit as st
from langchain_core.messages import HumanMessage
from main import app

st.set_page_config(
    page_title="AI Travel Booking System",
    page_icon="✈️",
    layout="wide"
)

# ---------------- CUSTOM CSS ----------------

st.markdown("""
<style>
.stApp {
    background-color: #080d1b;
    color: white;
}

[data-testid="stSidebar"] {
    background-color: #080e1c;
}

.main-title {
    text-align: center;
    font-size: 38px;
    font-weight: bold;
    color: white;
}

.subtitle {
    text-align: center;
    color: #aab7d0;
    font-size: 14px;
}

.destination-card {
    border-radius: 12px;
    height: 100px;
    background-size: cover;
    background-position: center;
    display: flex;
    align-items: end;
    justify-content: center;
    color: white;
    font-weight: bold;
    padding-bottom: 10px;
    text-shadow: 1px 1px 4px black;
}

.stButton > button {
    background: linear-gradient(90deg, #0875e1, #0750a9);
    color: white;
    border: none;
    border-radius: 10px;
    height: 48px;
    font-weight: bold;
    width: 100%;
}

.stTextArea textarea {
    background-color: #0b1425;
    color: white;
    border: 1px solid #59647b;
    border-radius: 10px;
}
</style>
""", unsafe_allow_html=True)


# ---------------- SIDEBAR ----------------

with st.sidebar:

    st.markdown("### 🌐 AI Travel Planner")

    user_id = st.text_input(
        "👤 User ID",
        value="aarohi_user"
    )

    st.markdown("---")
    st.markdown("### Powered by")

    st.info("🔗 LangGraph")
    st.info("🧠 Groq - LLaMA")
    st.info("🗄️ PostgreSQL")
    st.info("🔎 Tavily Search")
    st.info("✈️ AviationStack")

    st.markdown("---")
    st.markdown("### Agent Pipeline")

    st.info("✈️ Flight Agent")
    st.info("🏨 Hotel Agent")
    st.info("🗺️ Itinerary Agent")
    st.info("🤖 Final Agent")


# ---------------- MAIN HEADER ----------------

st.markdown(
    '<div class="main-title">✈️ AI Travel Booking System</div>',
    unsafe_allow_html=True
)

st.markdown(
    '<div class="subtitle">'
    'Four specialized agents work together — searching flights, hotels, '
    'building an itinerary, and delivering your perfect trip plan.'
    '</div>',
    unsafe_allow_html=True
)

st.write("")
st.write("")


# ---------------- DESTINATION CARDS ----------------

DESTINATIONS = [
    ("Tokyo", "https://images.unsplash.com/photo-1540959733332-eab4deabeeaf"),
    ("Paris", "https://images.unsplash.com/photo-1502602898657-3e91760cbb34"),
    ("Bangkok", "https://images.unsplash.com/photo-1508009603885-50cf7c579365"),
    ("Rome", "https://images.unsplash.com/photo-1552832230-c0197dd311b5"),
    ("Dubai", "https://images.unsplash.com/photo-1512453979798-5ea266f8880c")
]

cols = st.columns(5)

for col, (name, img_url) in zip(cols, DESTINATIONS):

    with col:
        st.markdown(f"""
        <div class="destination-card"
        style="background-image:
        linear-gradient(transparent,rgba(0,0,0,.7)),
        url('{img_url}');">
        {name}
        </div>
        """, unsafe_allow_html=True)


# ---------------- TRIP SUGGESTIONS ----------------

st.write("")
st.markdown("### 🗺️ DESCRIBE YOUR TRIP")

suggestions = [
    "7-day Japan under ₹2L",
    "Paris trip for 5 days",
    "Dubai weekend trip",
    "Bali backpacking 10 days"
]

cols = st.columns(4)

for i, col in enumerate(cols):

    with col:
        if st.button(suggestions[i], key=f"suggestion_{i}"):
            st.session_state.travel_request = suggestions[i]


# ---------------- TRAVEL INPUT ----------------

travel_request = st.text_area(
    "Describe your travel requirements",
    value=st.session_state.get("travel_request", ""),
    height=110,
    placeholder="Example: Make a 7-day travel plan for Kolkata..."
)


# ---------------- GENERATE TRAVEL PLAN ----------------

if st.button("🚀 Generate My Travel Plan"):

    if not user_id.strip():
        st.error("Please enter a User ID.")

    elif not travel_request.strip():
        st.warning("Please describe your trip first.")

    else:

        config = {
            "configurable": {
                "thread_id": user_id
            }
        }

        try:

            with st.spinner(
                "Your AI travel agents are planning your trip..."
            ):

                result = app.invoke(
                    {
                        "messages": [
                            HumanMessage(content=travel_request)
                        ],
                        "user_query": travel_request,
                        "flight_results": "",
                        "hotel_results": "",
                        "itinerary": "",
                        "llm_calls": 0
                    },
                    config=config
                )

            st.success("Your travel plan is ready!")

            st.markdown("---")
            st.markdown("## 🌍 Your Complete Travel Plan")

            # ---------------- FLIGHT AGENT ----------------

            with st.expander("✈️ Flight Agent", expanded=True):
                st.markdown("### Flight Information")
                st.write(result.get("flight_results", "No flight information available."))

            # ---------------- HOTEL AGENT ----------------

            with st.expander("🏨 Hotel Agent", expanded=True):
                st.markdown("### Hotel Information")
                st.write(result.get("hotel_results", "No hotel information available."))

            # ---------------- ITINERARY AGENT ----------------

            with st.expander("🗺️ Itinerary Agent", expanded=True):
                st.markdown("### Travel Itinerary")
                st.markdown(result.get("itinerary", "No itinerary available."))

            # ---------------- FINAL AGENT ----------------

            with st.expander("🤖 Final Agent", expanded=True):
                st.markdown("### Final Travel Response")

                messages = result.get("messages", [])

                if messages:
                    final_message = messages[-1]
                    content = getattr(final_message, "content", "")

                    if isinstance(content, str):
                        st.markdown(content)
                    else:
                        st.write(content)

                else:
                    st.warning("No final response was returned.")

        except Exception as e:
            st.error(f"Something went wrong: {e}")
