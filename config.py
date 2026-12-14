import os
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_community.document_loaders.notiondb import DATABASE_URL

load_dotenv()
TAVILY_API_KEY=os.getenv("TAVILY_API_KEY")
AVIATIONSTACK_API_KEY=os.getenv("AVIATIONSTACK_API_KEY")
OPENWEATHER_API_KEY=os.getenv("OPENWEATHER_API_KEY")
DATABASE_URL=os.getenv("DATABASE_URL")

def get_llm():
    return ChatGroq(
        model=os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
        temperature=0,
        max_tokens=6000
    )