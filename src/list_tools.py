import os
import json
from dotenv import load_dotenv
from composio import Composio

load_dotenv()

composio = Composio(
    api_key=os.getenv("COMPOSIO_API_KEY")
)

USER_ID = "composio-research-agent"

tools = composio.tools.get(
    user_id=USER_ID,
    toolkits=["COMPOSIO_SEARCH"],
    limit=100,
)

print(f"Total tools available: {len(tools)}\n")

for tool in tools:
    function = tool.get("function", {})
    name = function.get("name", "UNKNOWN")
    description = function.get("description", "")
    
    print(f"{name}")
    print(f"  {description[:150]}")
    print()