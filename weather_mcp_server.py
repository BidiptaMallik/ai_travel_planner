from botocore import response
from mcp.server.fastmcp import FastMCP
import requests
import os
from dotenv import load_dotenv
from botocore import response
load_dotenv()

mcp=FastMCP("Weather Server")
OPENWEATHER_API_KEY=os.getenv("OPENWEATHER_API_KEY")
@mcp.tool()
@mcp.tool()
def get_current_weather(city: str):

    try:
        reponse = requests.get(
            "https://api.openweathermap.org/data/2.5/weather",
            params={
                "q": city,
                "appid": OPENWEATHER_API_KEY,
                "units": "metric"
            },
            timeout=15
        )

        data = reponse.json()

        if reponse.status_code != 200:
            return {"error": data.get("message", "Weather API error")}

        return {
            "city": data["name"],
            "temperature_c": data["main"]["temp"],
            "feels_like_c": data["main"]["feels_like"],
            "humidity": data["main"]["humidity"],
            "condition": data["weather"][0]["description"],
            "wind_speed": data["wind"]["speed"]
        }

    except Exception as e:
        return {"error": str(e)}

@mcp.tool()
def get_forecast(city:str):
    url=(
        "https://api.openweathermap.org/data/2.5/forecast"
    )
    params={
        "q":city,
        "appid":OPENWEATHER_API_KEY,
        "units":"metric"
    }
    response=requests.get(
        url,
        params=params
    )
    data=response.json()
    forecast=[]
    for item in data["list"][:5]:
        forecast.append({
            "datetime": item["dt_txt"],
            "temperature":item["main"]["temp"],
            "weather":item["weather"][0]["description"]
        }
        
        )
    return{
        "city":city,
        "forecast":forecast
    }

if __name__=="__main__":
    mcp.run()