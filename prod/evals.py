"""Golden questions for your real agents. Run: python -m prod.evals"""
import sys
import uuid
from prod.features import install

install()
from graph import app

GOLDEN = [("Plan a 3 day trip to Goa under 20000 rupees", ["goa"]),
          ("Plan 2 days in Jaipur", ["jaipur"])]

if __name__ == "__main__":
    failed = 0
    for question, expected in GOLDEN:
        out = app.invoke({"user_query": question, "messages": [], "llm_calls": 0},
                         {"configurable": {"thread_id": str(uuid.uuid4())}})
        answer = out.get("itinerary", "").lower()
        ok = all(word in answer for word in expected)
        failed += not ok
        print("PASS" if ok else "FAIL", question)
    sys.exit(1 if failed else 0)
