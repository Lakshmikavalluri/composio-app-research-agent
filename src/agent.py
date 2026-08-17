import json
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
APPS_FILE = BASE_DIR / "data" / "apps.json"


def load_apps():
    with open(APPS_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


def build_research_prompt(app):
    return f"""
You are an API research analyst working on an AI agent integration project.

Research the following application:

App: {app["name"]}
Category: {app["category"]}
Website: {app["website"]}

Find and report:

1. What the application does in one sentence.
2. Authentication methods used by its developer/API platform.
3. Whether developers can get API credentials themselves.
4. Whether access is free, trial-based, paid, admin-approved,
   partner-gated, or contact-sales.
5. Whether it has a public REST API, GraphQL API, SDK, or other API.
6. Estimate API breadth as Narrow, Medium, or Broad.
7. Whether an official MCP server exists.
8. Whether a community MCP server exists.
9. Whether the application appears buildable as an AI-agent toolkit.
10. The main blocker, if any.
11. Official documentation URLs supporting your findings.

IMPORTANT:
- Prefer official developer documentation.
- Do not invent information.
- If information cannot be verified, say "Unknown".
- Distinguish official MCP from community MCP.
- Every important claim should have an evidence URL.

Return the result as structured JSON.
"""


if __name__ == "__main__":
    apps = load_apps()

    first_app = apps[0]

    print("=" * 60)
    print("APP:", first_app["name"])
    print("=" * 60)

    prompt = build_research_prompt(first_app)

    print(prompt)