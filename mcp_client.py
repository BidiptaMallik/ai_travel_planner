from langchain_community.embeddings import awa
from weather_mcp_server import OPENWEATHER_API_KEY
from os import getenv
from testmcp import AVIATIONSTACK_API_KEY
from langchain_community.utilities.tavily_search import TAVILY_API_URL
import os
import asyncio
from langchain_groq import ChatGroq
from dotenv import load_dotenv
from langchain_mcp_adapters.client import MultiServerMCPClient
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

load_dotenv()
from config import(
    AVIATIONSTACK_API_KEY,
    OPENWEATHER_API_KEY,
    TAVILY_API_KEY
)


##Mcp client
client=MultiServerMCPClient(
    {
        "tavily":{ ## MCP server name
            "transport":"streamable_http",
            "url":f"https://mcp.tavily.com/mcp/?tavilyApiKey={TAVILY_API_KEY}"
        },
    
"aviationstack": {
        "transport": "stdio",
        "command": r"C:\TravelPlannerProject\aviationstack-mcp\.venv\Scripts\python.exe",
        "args": [
            "-m",
            "aviationstack_mcp",
            "mcp",
            "run"
        ],
        "env": {
            "AVIATION_STACK_API_KEY": AVIATIONSTACK_API_KEY
        }
    },
    "weather": {
    "transport": "stdio",
    "command": r"C:\TravelPlannerProject\langgraph_env2\Scripts\python.exe",
    "args": [
        r"C:\TravelPlannerProject\weather_mcp_server.py"
    ],
    "env": {
        "OPENWEATHER_API_KEY": OPENWEATHER_API_KEY
    }
}
    }
)

llm = ChatGroq(
     model="openai/gpt-oss-120b",
    temperature=0
)

async def main():
    tools=await client.get_tools()
    print("\nAvailable MCP Tools:\n")

    for tool in tools:
        print(tool.name)

# async def main():
#     tools=await client.get_tools()
#     print("\nAvailable MCP Tools:\n")
#     search_tool=next(
#         tool
#         for tool in tools
#         if tool.name=="tavily_search"
#     )
#     result=await search_tool.ainvoke(
#         {
#             "query":"Best hotels in Delhi"
#         }
#     )
#     print(result)

# asyncio.run(main())

search_tool=None
aviation_tools={}
async def initialize_mcp():

    global search_tool
    global aviation_tools

    tools = await client.get_tools()

    print("\nAvailable MCP Tools:\n")

    for tool in tools:
        print(tool.name)

    search_tool = next(
        (tool for tool in tools if tool.name == "tavily_search"),
        None
    )

    aviation_tools = {
        tool.name: tool
        for tool in tools
        if "aviationstack" in tool.name.lower()
        or tool.name in ["list_airports", "list_airlines"]
    }

    print("\nAviation Tools:", list(aviation_tools.keys()))

    if search_tool is None:
        print("WARNING: Tavily search tool not found.")


async def tavily_mcp_search(query:str):
    await initialize_mcp()
    result=await search_tool.ainvoke({
        "query":query
    })
    return result

async def aviation_mcp_call(
    tool_name: str,
    tool_args: dict = None
):
    await initialize_mcp()

    tool = aviation_tools.get(tool_name)

    if tool is None:
        return {
            "error": f"Tool {tool_name} not found",
            "available_tools": list(aviation_tools.keys())
        }

    try:
        result = await tool.ainvoke(tool_args or {})
        return result

    except Exception as e:
        return {"error": str(e)}

async def get_airports():
    await initialize_mcp()
    tool=aviation_tools.get("list_airports")
    if not tool:
        return "Airport tool unavailable"

    result=await tool.ainvoke({})

    return result

async def get_airlines():
    await initialize_mcp()
    tool=aviation_tools.get("list_airlines")
    if not tool:
        return "Airline tool unavailable"

    result=await tool.ainvoke({})
    return result

def extract_destination(query:str):
    prompt=f"""
    Extract only the destination city or country.

    Query:
    {query}

    Return only the destination name.
    """
    response=llm.invoke(prompt)
    return response.content.strip()

weather_tool = None
forecast_tool = None


async def initialize_weather_tools():
    global weather_tool, forecast_tool

    if weather_tool is not None:
        return

    tools = await client.get_tools()

    weather_tool = next(
        t for t in tools
        if t.name == "get_current_weather"
    )

    forecast_tool = next(
        t for t in tools
        if t.name == "get_forecast"
    )

async def weather_mcp_search(city:str):
    await initialize_weather_tools()

    return await weather_tool.ainvoke(
        {
            "city":city
        }
    )
async def forcast_mcp_search(city:str):
    await initialize_weather_tools()

    return await forecast_tool.ainvoke(
        {
        "city":city
    })

if __name__=="__main__":
    asyncio.run(main())