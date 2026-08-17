import os
import json
from dotenv import load_dotenv
from composio import Composio

load_dotenv()

USER_ID = "composio-research-agent"

composio = Composio(
    api_key=os.getenv("COMPOSIO_API_KEY"),
    toolkit_versions={
        "COMPOSIO_SEARCH": "20260618_00"
    }
)

result = composio.tools.execute(
    slug="COMPOSIO_SEARCH_FETCH_URL_CONTENT",
    user_id=USER_ID,
    arguments={
        "url": "https://developer.salesforce.com/docs/platform/connect-rest-api/guide/quickstart.html"
    }
)

print(json.dumps(result, indent=2, default=str))