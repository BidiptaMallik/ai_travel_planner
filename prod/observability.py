"""Logs always; Langfuse traces when its keys are set."""
import logging
from .settings import env

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


def run_config(user, thread):
    config = {"configurable": {"thread_id": f"{user}:{thread}"}, "recursion_limit": 25,
              "metadata": {"langfuse_user_id": user, "langfuse_session_id": thread}}
    if env("LANGFUSE_PUBLIC_KEY"):
        from langfuse.langchain import CallbackHandler
        config["callbacks"] = [CallbackHandler()]
    return config
