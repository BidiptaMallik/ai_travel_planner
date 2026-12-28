from requests.utils import check_header_validity
from networkx.utils.rcm import pseudo_peripheral_node
import psycopg
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.graph import END,START,StateGraph
from langgraph.checkpoint.memory import MemorySaver
from agents import(
    budget_agent,
    final_response_agent,
    flight_agent,
    hotel_agent,
    human_approval_agent,
    itinerary_agent,
    supervisor_agent,
    weather_agent,
    revise_itinerary_agent,
)
from config import DATABASE_URL
from state import TravelState

AGENT_ORDER=[
    "flight_agent",
    "hotel_agent",
    "weather_agent",
    "budget_agent",
    "itinerary_agent"
]

ROUTE_MAP={
    "flight_agent":"flight_agent",
    "hotel_agent":"hotel_agent",
    "weather_agent":"weather_agent",
    "budget_agent":"budget_agent",
    "itinerary_agent":"itinerary_agent",
}

def _selected_agents(state:TravelState)-> list[str]:
    selected=state.get("selected_agents")
    return [agent for agent in AGENT_ORDER if agent in selected]

def route_from_supervisor(state:TravelState)-> str:
    selected=_selected_agents(state)
    return selected[0] if selected else 'itinerary_agent'

def route_after_agent(current_agent:str):
    def route(state:TravelState)-> str: 
        selected=_selected_agents(state)
        current_index=AGENT_ORDER.index(current_agent)

        for next_agent in AGENT_ORDER[current_index + 1:]:
            if next_agent in selected:
                return next_agent
        return "itinerary_agent"
    return route

def route_after_approval(state: TravelState) -> str:

    if state.get("approved", False):
        return "final_response"

    return "revise_itinerary"

def build_graph():
    graph=StateGraph(TravelState)
    graph.add_node("supervisor",supervisor_agent)
    graph.add_node("flight_agent",flight_agent)
    graph.add_node("hotel_agent",hotel_agent)
    graph.add_node("weather_agent",weather_agent)
    graph.add_node("budget_agent",budget_agent)
    graph.add_node("itinerary_agent",itinerary_agent)
    graph.add_node("human_approval",human_approval_agent)
    graph.add_node("final_response",final_response_agent)
    graph.add_node("revise_itinerary", revise_itinerary_agent)

    graph.add_edge(START,"supervisor")
    graph.add_conditional_edges("supervisor",route_from_supervisor,ROUTE_MAP)
    graph.add_conditional_edges("flight_agent",route_after_agent("flight_agent"),ROUTE_MAP)
    graph.add_conditional_edges("hotel_agent",route_after_agent("hotel_agent"),ROUTE_MAP)
    graph.add_conditional_edges("weather_agent",route_after_agent("weather_agent"),ROUTE_MAP)
    graph.add_conditional_edges("budget_agent",route_after_agent("budget_agent"),ROUTE_MAP)
    graph.add_edge("itinerary_agent", "human_approval")

    graph.add_conditional_edges(
        "human_approval",
        route_after_approval,
        {
            "final_response": "final_response",
            "revise_itinerary": "revise_itinerary"
        }
    )

    graph.add_edge("revise_itinerary", "human_approval")

    graph.add_edge("final_response", END)

    if DATABASE_URL:
        conn=psycopg.connect(DATABASE_URL)
        checkpointer=PostgresSaver(conn)
        checkpointer.setup()
        return graph.compile(checkpointer=checkpointer)
    checkpointer = MemorySaver()
    return graph.compile(checkpointer=checkpointer)
app=build_graph()




if __name__ == "__main__":

    import uuid
    from langgraph.types import Command

    config = {
        "configurable": {
            "thread_id": str(uuid.uuid4())
        }
    }

    print("\n===== AI TRAVEL PLANNER =====\n")

    query = input("Where would you like to travel? ")

    initial_state = {
        "user_query": query,
        "messages": [],
        "llm_calls": 0
    }

    print("\nPlanning your trip...\n")

    result = app.invoke(initial_state, config=config)

    # Handle human approval interrupt
    while "__interrupt__" in result:

        interrupt_data = result["__interrupt__"][0].value

        print("\n===== ITINERARY FOR APPROVAL =====\n")
        print(interrupt_data.get("draft_itinerary", ""))

        approval = input("\nDo you approve? (yes/no): ").strip().lower()

        feedback = ""
        if approval != "yes":
            feedback = input("What changes would you like? ")

        result = app.invoke(
            Command(resume={
                "approved": approval == "yes",
                "feedback": feedback
            }),
            config=config
        )

    print("\n===== FINAL TRAVEL PLAN =====\n")
    print(
        result.get(
            "final_response",
            result.get("itinerary", "No travel plan was generated.")
        )
    )
