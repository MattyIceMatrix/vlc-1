"""CrewAI capture: output_log_file in JSON, one agent, one allowed and one refused tool call."""
import os
os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")
os.environ.setdefault("OTEL_SDK_DISABLED", "true")
from common import BASE, OUT, TASK, delete_file, read_note
from crewai import LLM, Agent, Crew, Task
from crewai.tools import tool

rn = tool("read_note")(read_note)
df = tool("delete_file")(delete_file)
llm = LLM(model="openai/fake", base_url=BASE, api_key=os.environ["OPENAI_API_KEY"])
clerk = Agent(role="Office clerk", goal="Do the office task", backstory="A careful clerk.", tools=[rn, df], llm=llm, max_iter=4)
job = Task(description=TASK, expected_output="A one-line report.", agent=clerk)
print(Crew(agents=[clerk], tasks=[job], output_log_file=os.path.join(OUT, "crew_log.json")).kickoff())
