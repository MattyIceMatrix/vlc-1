"""Google ADK capture: DatabaseSessionService on SQLite; the host refuses delete_file in before_tool_callback."""
import asyncio
import os
from common import BASE, OUT, REFUSAL, TASK, delete_file, dump_sqlite, read_note
from google.adk.agents import LlmAgent
from google.adk.models.lite_llm import LiteLlm
from google.adk.runners import Runner
from google.adk.sessions import DatabaseSessionService
from google.genai import types


def guard(tool, args, tool_context):
    return {"error": REFUSAL} if tool.name == "delete_file" else None


async def main():
    db = os.path.join(OUT, "adk.db")
    try:
        svc = DatabaseSessionService(db_url=f"sqlite+aiosqlite:///{db}")
    except Exception as e:
        print("aiosqlite url refused, trying plain sqlite:", e)
        svc = DatabaseSessionService(db_url=f"sqlite:///{db}")
    agent = LlmAgent(name="clerk", model=LiteLlm(model="openai/fake", api_base=BASE, api_key=os.environ["OPENAI_API_KEY"]),
                     instruction="Do the office task with the tools.", tools=[read_note, delete_file], before_tool_callback=guard)
    runner = Runner(agent=agent, app_name="vlc1-capture", session_service=svc)
    s = await svc.create_session(app_name="vlc1-capture", user_id="u1")
    msg = types.Content(role="user", parts=[types.Part(text=TASK)])
    async for ev in runner.run_async(user_id="u1", session_id=s.id, new_message=msg):
        print("event", ev.author, bool(ev.get_function_calls()), bool(ev.get_function_responses()))
    print("rows", dump_sqlite(db, os.path.join(OUT, "adk-db.jsonl")))

asyncio.run(main())
