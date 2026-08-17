import os
from dotenv import load_dotenv
from composio import Composio

load_dotenv()

composio = Composio(
    api_key=os.getenv("COMPOSIO_API_KEY")
)

tools = composio.tools.get(
    user_id="composio-research-agent",
    tools=["COMPOSIO_SEARCH_WEB"],
)

tool = tools[0]

print("Top-level keys:")
print(tool.keys())

print("\nComplete tool:")
print(tool)