import json
import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types

from composio import Composio
from composio_gemini import GeminiProvider


load_dotenv()


BASE_DIR = Path(__file__).resolve().parent.parent
APPS_FILE = BASE_DIR / "data" / "apps.json"
OUTPUT_DIR = BASE_DIR / "output"

OUTPUT_DIR.mkdir(exist_ok=True)


def load_apps():
    with open(APPS_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


def create_research_prompt(app):
    return f"""
You are an AI Product Operations research agent.

Your task is to research this application for possible integration
into an AI-agent toolkit.

APPLICATION:
Name: {app["name"]}
Category: {app["category"]}
Website: {app["website"]}

Research the application using reliable web sources.

You MUST investigate:

1. Category
2. What the application does in one clear sentence
3. Authentication methods
   - OAuth2
   - API key
   - Basic authentication
   - Bearer/token
   - Other
4. Self-serve vs gated access
   - Free self-serve
   - Trial
   - Paid plan required
   - Admin approval
   - Contact sales
   - Partnership required
   - Unknown
5. API surface
   - REST
   - GraphQL
   - SDK
   - Other
6. Approximate API breadth:
   - Narrow
   - Medium
   - Broad
7. MCP availability
   - Official MCP
   - Community MCP
   - No MCP found
   - Unknown
8. Buildability as an AI-agent toolkit:
   - Easy
   - Possible with limitations
   - Difficult
   - Not currently practical
9. Main blocker
10. Official documentation/evidence URLs

IMPORTANT RULES:

- Prefer official developer documentation.
- Do NOT invent information.
- If something cannot be verified, return "Unknown".
- Clearly distinguish official MCP from community MCP.
- Evidence URLs must support the corresponding claims.
- Prefer primary sources over blogs or third-party articles.
- Do not assume that having an API automatically means credentials
  are self-serve.
- Do not assume that an MCP server is official just because it exists.

Return ONLY valid JSON in this structure:

{{
  "name": "{app["name"]}",
  "category": "",
  "description": "",
  "auth_methods": [],
  "credential_access": "",
  "api_surface": {{
      "types": [],
      "breadth": ""
  }},
  "mcp": {{
      "status": "",
      "official": false,
      "evidence": []
  }},
  "buildability": "",
  "main_blocker": "",
  "evidence": []
}}
"""


def research_app(app):
    print(f"\nResearching: {app['name']}")

    composio = Composio(
        provider=GeminiProvider()
    )

    session = composio.sessions.create(
        user_id="composio-research-agent"
    )

    tools = session.tools()

    client = genai.Client()

    config = types.GenerateContentConfig(
        tools=tools
    )

    chat = client.chats.create(
        model="gemini-2.5-flash",
        config=config
    )

    prompt = create_research_prompt(app)

    response = chat.send_message(prompt)

    return response.text


def main():
    apps = load_apps()

    # Start with ONE app.
    app = apps[0]

    result = research_app(app)

    output_file = OUTPUT_DIR / f"{app['name'].replace(' ', '_')}.json"

    with open(output_file, "w", encoding="utf-8") as file:
        file.write(result)

    print("\nResearch completed!")
    print(f"Saved to: {output_file}")


if __name__ == "__main__":
    main()