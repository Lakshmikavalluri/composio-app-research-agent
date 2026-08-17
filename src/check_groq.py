import os
import json
from dotenv import load_dotenv
from composio import Composio

load_dotenv()

composio = Composio(
    api_key=os.getenv("COMPOSIO_API_KEY")
)

tools = composio.tools.get_raw_composio_tools(
    tools=["COMPOSIO_SEARCH_GROQ_CHAT"]
)

print("Found:", len(tools), "tool(s)")

if tools:
    print(json.dumps(tools[0], indent=2, default=str))