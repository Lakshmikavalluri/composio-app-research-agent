import os
import json
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv
from composio import Composio


# --------------------------------------------------
# Environment
# --------------------------------------------------

load_dotenv()

USER_ID = "composio-research-agent"

SEARCH_VERSION = "20260618_00"


# --------------------------------------------------
# Paths
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent

OUTPUT_DIR = BASE_DIR / "output"

OUTPUT_DIR.mkdir(
    exist_ok=True
)


# --------------------------------------------------
# Composio client
# --------------------------------------------------

composio = Composio(
    api_key=os.getenv("COMPOSIO_API_KEY"),
    toolkit_versions={
        "COMPOSIO_SEARCH": SEARCH_VERSION
    }
)


# --------------------------------------------------
# Helpers
# --------------------------------------------------

def result_to_dict(result):
    """
    Convert Composio response to a normal Python dictionary.
    """

    if hasattr(result, "model_dump"):
        return result.model_dump()

    if isinstance(result, dict):
        return result

    return dict(result)


def get_domain(url):
    """
    Extract hostname from a URL.
    """

    try:
        hostname = urlparse(url).hostname

        if hostname:
            return hostname.lower()

    except Exception:
        pass

    return ""


def is_official_source(url, website):
    """
    Determine whether a URL belongs to the application's
    supplied official website domain.

    This does NOT guess an official domain from the application name.
    """

    source_domain = get_domain(url)
    official_domain = get_domain(website)

    if not source_domain or not official_domain:
        return False

    source_domain = source_domain.removeprefix("www.")
    official_domain = official_domain.removeprefix("www.")

    return (
        source_domain == official_domain
        or source_domain.endswith("." + official_domain)
    )


# --------------------------------------------------
# Search
# --------------------------------------------------

def search_web(query):
    """
    Search the web using Composio.
    """

    result = composio.tools.execute(
        slug="COMPOSIO_SEARCH_WEB",
        user_id=USER_ID,
        arguments={
            "query": query
        }
    )

    result_data = result_to_dict(result)

    if not result_data.get("successful", False):
        raise RuntimeError(
            f"Search failed:\n"
            f"{json.dumps(result_data, indent=2, default=str)}"
        )

    return result_data.get("data", {})


# --------------------------------------------------
# Fetch URL
# --------------------------------------------------

def fetch_url(url):
    """
    Fetch readable content from a public webpage.
    """

    result = composio.tools.execute(
        slug="COMPOSIO_SEARCH_FETCH_URL_CONTENT",
        user_id=USER_ID,
        arguments={
            "url": url
        }
    )

    result_data = result_to_dict(result)

    if not result_data.get("successful", False):
        raise RuntimeError(
            f"URL fetch failed:\n"
            f"{json.dumps(result_data, indent=2, default=str)}"
        )

    return result_data.get("data", {})


# --------------------------------------------------
# Research one application
# --------------------------------------------------

def research_app(app):

    name = app["name"]
    website = app["website"]
    category = app["category"]

    print("\n" + "=" * 60)
    print(f"Researching: {name}")
    print("=" * 60)

    # --------------------------------------------------
    # Search queries
    # --------------------------------------------------

    queries = [
        f"{name} official developer documentation API authentication OAuth",
        f"{name} official API documentation REST GraphQL SOAP",
        f"{name} official MCP server Model Context Protocol",
        f"{name} official API access developer credentials",
    ]

    all_citations = []

    # --------------------------------------------------
    # SEARCH
    # --------------------------------------------------

    for query in queries:

        print("\nSearching:")
        print(query)

        try:
            data = search_web(query)

        except Exception as error:

            print("\nSearch failed:")
            print(error)

            continue

        citations = data.get("citations", [])

        print(f"Found {len(citations)} sources")

        for citation in citations:

            url = citation.get("url")

            if not url:
                continue

            # Avoid duplicates
            already_exists = any(
                item["url"] == url
                for item in all_citations
            )

            if already_exists:
                continue

            all_citations.append(
                {
                    "title": citation.get("title"),
                    "url": url,
                    "author": citation.get("author"),
                    "publishedDate": citation.get("publishedDate"),
                }
            )

    # --------------------------------------------------
    # OFFICIAL SOURCES
    # --------------------------------------------------

    official_sources = []

    for citation in all_citations:

        url = citation["url"]

        if not is_official_source(
            url,
            website
        ):
            continue

        print("\nFetching:")
        print(url)

        try:

            content = fetch_url(url)

            official_sources.append(
                {
                    "title": citation.get("title"),
                    "url": url,
                    "author": citation.get("author"),
                    "publishedDate": citation.get(
                        "publishedDate"
                    ),
                    "content": content
                }
            )

        except Exception as error:

            print(f"Could not fetch {url}")
            print(error)

    # --------------------------------------------------
    # BUILD RESEARCH PACKAGE
    # --------------------------------------------------

    research_package = {
        "name": name,
        "category": category,
        "website": website,
        "search_queries": queries,
        "sources_found": len(all_citations),
        "official_sources_fetched": len(official_sources),
        "sources": official_sources
    }

    return research_package


# --------------------------------------------------
# Save research package
# --------------------------------------------------

def save_research(app, research_package):

    name = app["name"]

    # Make a filesystem-safe filename
    safe_name = "".join(
        character
        if character.isalnum() or character in "._-"
        else "_"
        for character in name
    )

    output_file = (
        OUTPUT_DIR /
        f"{safe_name}_research.json"
    )

    with open(
        output_file,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            research_package,
            file,
            indent=2,
            ensure_ascii=False
        )

    print("\nResearch package created:")
    print(output_file)

    return output_file


# --------------------------------------------------
# Main
# --------------------------------------------------

if __name__ == "__main__":

    apps_file = BASE_DIR / "apps.json"
    output_dir = BASE_DIR / "output"

    output_dir.mkdir(exist_ok=True)

    with open(apps_file, "r", encoding="utf-8") as file:
        apps = json.load(file)

    print(f"\nLoaded {len(apps)} applications.")

    successful = 0
    failed = 0

    for index, app in enumerate(apps, start=1):

        name = app["name"]

        print("\n" + "=" * 60)
        print(f"[{index}/{len(apps)}] Researching: {name}")
        print("=" * 60)

        try:

            result = research_app(app)

            safe_name = (
                name
                .replace("/", "_")
                .replace("\\", "_")
                .replace(" ", "_")
            )

            output_file = output_dir / f"{safe_name}_research.json"

            with open(
                output_file,
                "w",
                encoding="utf-8"
            ) as file:

                json.dump(
                    result,
                    file,
                    indent=2,
                    ensure_ascii=False
                )

            successful += 1

            print(f"\n✓ Completed: {name}")
            print(f"Saved: {output_file}")

        except Exception as error:

            failed += 1

            print(f"\n✗ Failed: {name}")
            print(f"Error: {error}")

    print("\n" + "=" * 60)
    print("RESEARCH COMPLETE")
    print("=" * 60)

    print(f"Total     : {len(apps)}")
    print(f"Successful: {successful}")
    print(f"Failed    : {failed}")