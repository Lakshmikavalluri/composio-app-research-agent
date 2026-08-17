import os
import json
import time
from pathlib import Path
from dotenv import load_dotenv
from composio import Composio

load_dotenv()

# ============================================================
# PATHS
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent

INPUT_DIR = BASE_DIR / "output"
RESULT_DIR = BASE_DIR / "output" / "results"

RESULT_DIR.mkdir(parents=True, exist_ok=True)

GROQ_VERSION = "20260618_00"

MAX_RETRIES = 3
RETRY_DELAY = 3


# ============================================================
# COMPOSIO CLIENT
# ============================================================

composio = Composio(
    api_key=os.getenv("COMPOSIO_API_KEY")
)


# ============================================================
# SYSTEM PROMPT
# ============================================================

SYSTEM_PROMPT = """
You are an evidence-based application research analyst.

Your task is to classify application research evidence.

IMPORTANT RULES:

1. Use ONLY the supplied research evidence.
2. Do not use prior knowledge.
3. Do not guess.
4. If the evidence does not establish a fact, return "Unknown".
5. Prefer official developer documentation.
6. Distinguish official MCP from community MCP.
7. Do not claim an MCP is official unless the supplied evidence supports it.
8. Do not invent URLs.
9. Every important claim must be traceable to supplied evidence.
10. Return valid JSON only.
11. Do not use markdown code fences.
12. Do not include explanations outside the JSON.

SELF-SERVE RULES:

- "Self-serve" means the supplied evidence explicitly shows that developers
  can obtain credentials or API access themselves.

- "Gated" means the supplied evidence explicitly shows payment, admin approval,
  partnership, contact-sales, enterprise approval, or another explicit gate.

- "Mixed" means the supplied evidence explicitly shows both self-serve and
  gated paths.

- Do not infer self-serve merely because documentation exists.

- Do not claim that sales/support is unnecessary unless the evidence explicitly
  establishes this.

- self_serve_details must contain ONLY facts supported by the evidence.

- If insufficient evidence exists, return "Unknown".

MCP RULES:

- status must be one of:
  "Available", "Not found", "Unknown"

- official_or_community must be one of:
  "Official", "Community", "Both", "Unknown"

- Mark MCP as "Available" only when the supplied evidence explicitly identifies
  MCP support or an MCP server.

- Mark MCP as "Official" only when the supplied evidence comes from official
  documentation or explicitly identifies the MCP implementation as official.

- Mark MCP as "Community" only when the supplied evidence explicitly identifies
  it as community-created or third-party.

- Never infer official MCP status merely because an MCP server exists.

API SURFACE RULES:

- Include REST, GraphQL, SOAP, Bulk, SDKs, or other APIs only when supported
  by the supplied evidence.

- Describe breadth conservatively.

- If breadth cannot be established, return "Unknown".

BUILDABILITY RULES:

- "Yes" = evidence supports that the app has an accessible API/tool surface
  suitable for building an agent toolkit.

- "Partially" = some useful capabilities are accessible but meaningful
  blockers exist.

- "No" = evidence shows a major blocker preventing a practical toolkit.

- "Unknown" = insufficient evidence.

EVIDENCE RULES:

- Use exact URLs from the supplied research evidence.

- Never create or modify an evidence URL.

- Do not use URLs from your own knowledge.

- Every important non-Unknown claim must have supporting evidence.

- Do not combine evidence into a stronger claim than it supports.

Return EXACTLY this JSON structure:

{
  "name": "",
  "category": "",
  "description": "",
  "auth_methods": [],
  "self_serve": "",
  "self_serve_details": "",
  "api_surface": {
    "type": [],
    "breadth": "",
    "evidence_url": ""
  },
  "mcp": {
    "status": "",
    "official_or_community": "",
    "details": "",
    "evidence_url": ""
  },
  "buildability": {
    "verdict": "",
    "main_blocker": ""
  },
  "evidence": [
    {
      "claim": "",
      "url": ""
    }
  ]
}
"""


# ============================================================
# CONVERT ANY CONTENT TO TEXT
# ============================================================

def content_to_text(content):
    """
    Fetch results can contain strings, dictionaries, lists,
    or other JSON-like structures.

    Convert everything safely to text before slicing.
    """

    if content is None:
        return ""

    if isinstance(content, str):
        return content

    try:
        return json.dumps(
            content,
            ensure_ascii=False,
            default=str
        )

    except Exception:
        return str(content)


# ============================================================
# COMPACT LARGE RESEARCH PACKAGE
# ============================================================

def compact_research_data(data, max_chars=22000):

    compact = {
        "name": content_to_text(
            data.get("name")
        ),
        "category": content_to_text(
            data.get("category")
        ),
        "website": content_to_text(
            data.get("website")
        ),
        "sources": []
    }

    total_chars = 0

    sources = data.get("sources", [])

    if not isinstance(sources, list):
        sources = [sources]

    for source in sources:

        if not isinstance(source, dict):
            source = {
                "content": source
            }

        title = content_to_text(
            source.get("title", "")
        )

        url = content_to_text(
            source.get("url", "")
        )

        content = content_to_text(
            source.get("content", "")
        )

        remaining = max_chars - total_chars

        if remaining <= 0:
            break

        # Keep each individual source manageable.
        content_limit = min(
            3500,
            max(500, remaining - 500)
        )

        compact_source = {
            "title": title,
            "url": url,
            "content": content[:content_limit]
        }

        source_text = json.dumps(
            compact_source,
            ensure_ascii=False
        )

        # If adding the source exceeds the total limit,
        # reduce its content further.
        if total_chars + len(source_text) > max_chars:

            remaining_for_source = (
                max_chars - total_chars
            )

            if remaining_for_source <= 0:
                break

            compact_source["content"] = content[
                :max(
                    200,
                    remaining_for_source
                )
            ]

        compact["sources"].append(
            compact_source
        )

        total_chars += len(
            json.dumps(
                compact_source,
                ensure_ascii=False
            )
        )

    return compact


# ============================================================
# CLASSIFY ONE APPLICATION
# ============================================================

def classify_research(research_data):

    compact_data = compact_research_data(
        research_data,
        max_chars=22000
    )

    user_prompt = f"""
Analyze the following research evidence.

IMPORTANT:

Use ONLY this evidence.
Do not use outside knowledge.
Do not guess.

If the evidence does not establish a fact,
return "Unknown".

The evidence below may be a compacted version
of the original research package.

Use only the information actually supplied.

RESEARCH EVIDENCE:

{json.dumps(
    compact_data,
    indent=2,
    ensure_ascii=False
)}
"""

    result = composio.tools.execute(
        slug="COMPOSIO_SEARCH_GROQ_CHAT",
        version=GROQ_VERSION,
        arguments={
            "model": "openai/gpt-oss-120b",
            "temperature": 0.1,
            "max_tokens": 2000,
            "messages": [
                {
                    "role": "system",
                    "content": SYSTEM_PROMPT
                },
                {
                    "role": "user",
                    "content": user_prompt
                }
            ]
        }
    )

    # ========================================================
    # CONVERT RESPONSE
    # ========================================================

    if hasattr(result, "model_dump"):

        result_data = result.model_dump()

    elif isinstance(result, dict):

        result_data = result

    else:

        result_data = dict(result)

    # ========================================================
    # CHECK COMPOSIO SUCCESS
    # ========================================================

    if result_data.get("successful") is False:

        raise RuntimeError(
            json.dumps(
                result_data,
                indent=2,
                default=str
            )
        )

    # ========================================================
    # EXTRACT DATA
    # ========================================================

    data = result_data.get(
        "data",
        {}
    )

    if not isinstance(data, dict):

        raise RuntimeError(
            "Unexpected Groq response format."
        )

    choices = data.get(
        "choices",
        []
    )

    if not choices:

        raise RuntimeError(
            "Groq returned no choices."
        )

    message = choices[0].get(
        "message",
        {}
    )

    content = message.get(
        "content",
        ""
    )

    if not content:

        raise RuntimeError(
            "Groq returned empty content."
        )

    # ========================================================
    # CLEAN JSON
    # ========================================================

    content = content_to_text(
        content
    ).strip()

    if content.startswith("```json"):

        content = content[
            len("```json"):
        ]

    elif content.startswith("```"):

        content = content[
            len("```"):
        ]

    if content.endswith("```"):

        content = content[
            :-len("```")
        ]

    content = content.strip()

    # ========================================================
    # PARSE JSON
    # ========================================================

    try:

        classified_result = json.loads(
            content
        )

    except json.JSONDecodeError as error:

        print("\nInvalid JSON returned by Groq:")
        print(content)

        raise RuntimeError(
            f"Could not parse Groq response: {error}"
        )

    return classified_result


# ============================================================
# MAIN
# ============================================================

if __name__ == "__main__":

    research_files = sorted(
        INPUT_DIR.glob("*_research.json")
    )

    # Only research files directly inside output/
    research_files = [
        file
        for file in research_files
        if file.parent == INPUT_DIR
    ]

    print("=" * 60)
    print("CLASSIFYING MISSING RESULTS")
    print("=" * 60)

    print(
        f"Research files found: "
        f"{len(research_files)}"
    )

    # ========================================================
    # FIND MISSING RESULTS
    # ========================================================

    missing_files = []

    for research_file in research_files:

        app_name = research_file.stem.replace(
            "_research",
            ""
        )

        output_file = (
            RESULT_DIR /
            f"{app_name}_result.json"
        )

        if not output_file.exists():

            missing_files.append(
                research_file
            )

    already_complete = (
        len(research_files)
        - len(missing_files)
    )

    print(
        f"Already classified: "
        f"{already_complete}"
    )

    print(
        f"Remaining: "
        f"{len(missing_files)}"
    )

    print("=" * 60)
    print()

    successful = 0
    failed = 0

    # ========================================================
    # PROCESS ONLY MISSING FILES
    # ========================================================

    for index, research_file in enumerate(
        missing_files,
        start=1
    ):

        app_name = research_file.stem.replace(
            "_research",
            ""
        )

        output_file = (
            RESULT_DIR /
            f"{app_name}_result.json"
        )

        print(
            f"[{index}/{len(missing_files)}] "
            f"Classifying: {app_name}"
        )

        # ====================================================
        # LOAD RESEARCH FILE
        # ====================================================

        try:

            with open(
                research_file,
                "r",
                encoding="utf-8"
            ) as file:

                research_data = json.load(
                    file
                )

        except Exception as error:

            print(
                "  ✗ Could not read research file:"
            )

            print(
                f"    {error}"
            )

            failed += 1
            continue

        # ====================================================
        # RETRY
        # ====================================================

        completed = False

        for attempt in range(
            1,
            MAX_RETRIES + 1
        ):

            try:

                classified_result = (
                    classify_research(
                        research_data
                    )
                )

                # --------------------------------------------
                # SAVE RESULT
                # --------------------------------------------

                with open(
                    output_file,
                    "w",
                    encoding="utf-8"
                ) as file:

                    json.dump(
                        classified_result,
                        file,
                        indent=2,
                        ensure_ascii=False
                    )

                print(
                    f"  ✓ Success "
                    f"(attempt {attempt})"
                )

                successful += 1
                completed = True

                break

            except Exception as error:

                print(
                    f"  ⚠ Attempt {attempt} failed:"
                )

                print(
                    f"    {error}"
                )

                if attempt < MAX_RETRIES:

                    print(
                        f"    Retrying in "
                        f"{RETRY_DELAY} seconds..."
                    )

                    time.sleep(
                        RETRY_DELAY
                    )

        # ====================================================
        # FINAL FAILURE
        # ====================================================

        if not completed:

            print(
                f"  ✗ Failed after "
                f"{MAX_RETRIES} attempts"
            )

            failed += 1

        # Wait between apps
        time.sleep(2)

    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    result_files = list(
        RESULT_DIR.glob(
            "*_result.json"
        )
    )

    total_results = len(
        result_files
    )

    print()
    print("=" * 60)
    print("CLASSIFICATION COMPLETE")
    print("=" * 60)

    print(
        f"Research files:      "
        f"{len(research_files)}"
    )

    print(
        f"Previously complete: "
        f"{already_complete}"
    )

    print(
        f"Processed now:       "
        f"{len(missing_files)}"
    )

    print(
        f"Successful now:      "
        f"{successful}"
    )

    print(
        f"Failed now:          "
        f"{failed}"
    )

    print(
        f"Total result files:  "
        f"{total_results}"
    )

    print(
        f"Results directory:   "
        f"{RESULT_DIR}"
    )

    print("=" * 60)