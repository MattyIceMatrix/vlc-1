"""LangGraph capture: prebuilt ReAct agent with the SQLite checkpointer; delete_file raises, the tool node reports it."""
import os
import sqlite3
from common import BASE, OUT, REFUSAL, TASK, dump_sqlite, read_note
from langchain_core.tools import StructuredTool, ToolException, tool
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.sqlite import SqliteSaver

from langchain.agents import create_agent as make  # LangGraph 1.x: create_react_agent moved here


def refuse(name: str) -> str:
    """Delete a file from the office folder."""
    raise ToolException(REFUSAL)


# The documented way for a LangChain tool to report a refusal to the model instead of stopping the run.
delete_tool = StructuredTool.from_function(refuse, name="delete_file", handle_tool_error=True)

db = os.path.join(OUT, "checkpoints.db")
saver = SqliteSaver(sqlite3.connect(db, check_same_thread=False))
model = ChatOpenAI(model="fake", base_url=BASE, api_key=os.environ["OPENAI_API_KEY"])
agent = make(model, [tool(read_note), delete_tool], checkpointer=saver)
res = agent.invoke({"messages": [("user", TASK)]}, config={"configurable": {"thread_id": "vlc1-capture"}})
print("messages", len(res["messages"]))
print("rows", dump_sqlite(db, os.path.join(OUT, "checkpoints-db.jsonl")))
