"""LangGraph capture: prebuilt ReAct agent with the SQLite checkpointer; delete_file raises, the tool node reports it."""
import os
import sqlite3
from common import BASE, OUT, TASK, delete_file, dump_sqlite, read_note
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.sqlite import SqliteSaver

try:
    from langgraph.prebuilt import create_react_agent as make  # its tool node reports tool errors to the model
except Exception:
    from langchain.agents import create_agent as make

db = os.path.join(OUT, "checkpoints.db")
saver = SqliteSaver(sqlite3.connect(db, check_same_thread=False))
model = ChatOpenAI(model="fake", base_url=BASE, api_key=os.environ["OPENAI_API_KEY"])
agent = make(model, [tool(read_note), tool(delete_file)], checkpointer=saver)
res = agent.invoke({"messages": [("user", TASK)]}, config={"configurable": {"thread_id": "vlc1-capture"}})
print("messages", len(res["messages"]))
print("rows", dump_sqlite(db, os.path.join(OUT, "checkpoints-db.jsonl")))
