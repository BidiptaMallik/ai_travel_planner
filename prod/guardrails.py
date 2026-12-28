"""Checks the user's text before it reaches your agents. Answers are not changed."""
import re

BAD = re.compile(r"ignore (all |your )?(previous|prior) instructions|system prompt|jailbreak|"
                 r"gsk_\w{20,}|tvly-[\w-]{20,}", re.I)


def check_input(text: str):
    if len(text) > 2000:
        return "Please keep the request under 2000 characters."
    if BAD.search(text):
        return "I can't process that request."
    return None
