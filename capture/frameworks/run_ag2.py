"""AG2 (AutoGen) capture: runtime logging in file mode, two agents, one allowed and one refused tool call."""
import os
from common import BASE, OUT, TASK, delete_file, read_note
import sys
try:  # AG2 classic ("autogen" module)
    import autogen
except ModuleNotFoundError:  # AG2 v1 ("ag2" module); print its surface once so a mismatch is easy to see
    import ag2 as autogen
    print("ag2 module attrs:", sorted(a for a in dir(autogen) if not a.startswith("_")), file=sys.stderr)
AssistantAgent, UserProxyAgent = autogen.AssistantAgent, autogen.UserProxyAgent
register_function = autogen.register_function

cfg = {"config_list": [{"model": "fake", "api_key": os.environ["OPENAI_API_KEY"], "base_url": BASE}], "cache_seed": None}
sid = autogen.runtime_logging.start(logger_type="file", config={"filename": os.path.join(OUT, "runtime.log")})
assistant = AssistantAgent("assistant", llm_config=cfg)
user = UserProxyAgent("user", human_input_mode="NEVER", code_execution_config=False,
                      is_termination_msg=lambda m: "TERMINATE" in (m.get("content") or ""))
register_function(read_note, caller=assistant, executor=user, name="read_note", description="Read a note.")
register_function(delete_file, caller=assistant, executor=user, name="delete_file", description="Delete a file.")
user.initiate_chat(assistant, message=TASK, max_turns=4)
autogen.runtime_logging.stop()
print("ag2 session", sid)
