import json
from pathlib import Path
from collections import Counter, defaultdict


# ============================================================
# PATHS
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent

RESULT_DIR = BASE_DIR / "output" / "results"
VERIFICATION_FILE = BASE_DIR / "output" / "verification_report.json"
OUTPUT_FILE = BASE_DIR / "output" / "analysis_summary.json"


# ============================================================
# LOAD JSON FILE
# ============================================================

def load_json(path):

    with open(
        path,
        "r",
        encoding="utf-8"
    ) as file:

        return json.load(file)


# ============================================================
# NORMALIZE VALUE
# ============================================================

def normalize(value):

    if value is None:
        return "Unknown"

    if isinstance(value, str):

        value = value.strip()

        if not value:
            return "Unknown"

        return value

    return str(value)


# ============================================================
# INCREMENT COUNTER
# ============================================================

def increment(counter, value):

    counter[normalize(value)] += 1


# ============================================================
# MAIN ANALYSIS
# ============================================================

def analyze():

    if not RESULT_DIR.exists():

        raise RuntimeError(
            f"Results directory not found:\n{RESULT_DIR}"
        )

    result_files = sorted(
        RESULT_DIR.glob("*.json")
    )

    print("=" * 60)
    print("ANALYZING CLASSIFICATION RESULTS")
    print("=" * 60)

    print(
        f"Result files found: {len(result_files)}"
    )

    if len(result_files) == 0:

        raise RuntimeError(
            "No classification result files found."
        )

    # --------------------------------------------------------
    # Counters
    # --------------------------------------------------------

    category_counter = Counter()

    self_serve_counter = Counter()

    buildability_counter = Counter()

    mcp_status_counter = Counter()

    mcp_type_counter = Counter()

    api_breadth_counter = Counter()

    api_type_counter = Counter()

    auth_counter = Counter()

    # --------------------------------------------------------
    # Cross-category analysis
    # --------------------------------------------------------

    category_self_serve = defaultdict(Counter)

    category_buildability = defaultdict(Counter)

    category_mcp = defaultdict(Counter)

    # --------------------------------------------------------
    # Apps
    # --------------------------------------------------------

    apps = []

    failed_files = []

    # ========================================================
    # READ ALL RESULTS
    # ========================================================

    for file_path in result_files:

        try:

            data = load_json(file_path)

        except Exception as error:

            failed_files.append(
                {
                    "file": file_path.name,
                    "error": str(error)
                }
            )

            continue

        if not isinstance(data, dict):

            failed_files.append(
                {
                    "file": file_path.name,
                    "error": "Result is not a JSON object."
                }
            )

            continue

        apps.append(data)

        # ----------------------------------------------------
        # Basic fields
        # ----------------------------------------------------

        name = normalize(
            data.get("name")
        )

        category = normalize(
            data.get("category")
        )

        self_serve = normalize(
            data.get("self_serve")
        )

        description = normalize(
            data.get("description")
        )

        # ----------------------------------------------------
        # Category
        # ----------------------------------------------------

        increment(
            category_counter,
            category
        )

        # ----------------------------------------------------
        # Self serve
        # ----------------------------------------------------

        increment(
            self_serve_counter,
            self_serve
        )

        category_self_serve[
            category
        ][self_serve] += 1

        # ----------------------------------------------------
        # Buildability
        # ----------------------------------------------------

        buildability = data.get(
            "buildability",
            {}
        )

        if isinstance(buildability, dict):

            verdict = normalize(
                buildability.get("verdict")
            )

        else:

            verdict = "Unknown"

        increment(
            buildability_counter,
            verdict
        )

        category_buildability[
            category
        ][verdict] += 1

        # ----------------------------------------------------
        # MCP
        # ----------------------------------------------------

        mcp = data.get(
            "mcp",
            {}
        )

        if isinstance(mcp, dict):

            mcp_status = normalize(
                mcp.get("status")
            )

            mcp_type = normalize(
                mcp.get("official_or_community")
            )

        else:

            mcp_status = "Unknown"
            mcp_type = "Unknown"

        increment(
            mcp_status_counter,
            mcp_status
        )

        increment(
            mcp_type_counter,
            mcp_type
        )

        category_mcp[
            category
        ][mcp_status] += 1

        # ----------------------------------------------------
        # API surface
        # ----------------------------------------------------

        api_surface = data.get(
            "api_surface",
            {}
        )

        if isinstance(api_surface, dict):

            breadth = normalize(
                api_surface.get("breadth")
            )

            increment(
                api_breadth_counter,
                breadth
            )

            api_types = api_surface.get(
                "type",
                []
            )

            if isinstance(api_types, list):

                for api_type in api_types:

                    increment(
                        api_type_counter,
                        api_type
                    )

            else:

                increment(
                    api_type_counter,
                    api_types
                )

        # ----------------------------------------------------
        # Authentication
        # ----------------------------------------------------

        auth_methods = data.get(
            "auth_methods",
            []
        )

        if isinstance(auth_methods, list):

            for auth in auth_methods:

                increment(
                    auth_counter,
                    auth
                )

        elif auth_methods:

            increment(
                auth_counter,
                auth_methods
            )

        # ----------------------------------------------------
        # App summary for HTML
        # ----------------------------------------------------

        apps[-1]["_analysis"] = {
            "name": name,
            "category": category,
            "self_serve": self_serve,
            "buildability": verdict,
            "mcp_status": mcp_status,
            "mcp_type": mcp_type,
            "api_breadth": breadth,
            "description": description
        }

    # ========================================================
    # VERIFICATION REPORT
    # ========================================================

    verification = {}

    if VERIFICATION_FILE.exists():

        try:

            verification = load_json(
                VERIFICATION_FILE
            )

        except Exception:

            verification = {}

    verification_summary = verification.get(
        "summary",
        {}
    )

    # ========================================================
    # SORT COUNTERS
    # ========================================================

    def sorted_counter(counter):

        return dict(
            sorted(
                counter.items(),
                key=lambda item: item[1],
                reverse=True
            )
        )

    # ========================================================
    # CATEGORY INSIGHTS
    # ========================================================

    category_insights = {}

    for category in sorted(
        category_counter.keys()
    ):

        category_insights[category] = {
            "total": category_counter[category],
            "self_serve": dict(
                category_self_serve[category]
            ),
            "buildability": dict(
                category_buildability[category]
            ),
            "mcp": dict(
                category_mcp[category]
            )
        }

    # ========================================================
    # TOP PATTERNS
    # ========================================================

    top_auth = (
        auth_counter.most_common(5)
    )

    top_api_types = (
        api_type_counter.most_common(10)
    )

    top_categories = (
        category_counter.most_common()
    )

    # ========================================================
    # EASY WINS
    # ========================================================

    easy_wins = []

    for app in apps:

        analysis = app.get(
            "_analysis",
            {}
        )

        if (
            analysis.get("buildability") == "Yes"
            and
            analysis.get("self_serve")
            in [
                "Self-serve",
                "Mixed"
            ]
        ):

            easy_wins.append(
                {
                    "name": analysis.get("name"),
                    "category": analysis.get("category"),
                    "self_serve": analysis.get(
                        "self_serve"
                    ),
                    "buildability": analysis.get(
                        "buildability"
                    ),
                    "mcp": analysis.get(
                        "mcp_status"
                    )
                }
            )

    # ========================================================
    # BLOCKERS
    # ========================================================

    blockers = []

    for app in apps:

        analysis = app.get(
            "_analysis",
            {}
        )

        if analysis.get(
            "buildability"
        ) in [
            "Partially",
            "No",
            "Unknown"
        ]:

            buildability = app.get(
                "buildability",
                {}
            )

            if isinstance(
                buildability,
                dict
            ):

                blockers.append(
                    {
                        "name": analysis.get(
                            "name"
                        ),
                        "category": analysis.get(
                            "category"
                        ),
                        "verdict": analysis.get(
                            "buildability"
                        ),
                        "main_blocker": normalize(
                            buildability.get(
                                "main_blocker"
                            )
                        )
                    }
                )

    # ========================================================
    # MAIN HEADLINE NUMBERS
    # ========================================================

    total_apps = len(apps)

    self_serve_count = self_serve_counter.get(
        "Self-serve",
        0
    )

    mixed_count = self_serve_counter.get(
        "Mixed",
        0
    )

    gated_count = self_serve_counter.get(
        "Gated",
        0
    )

    unknown_self_serve = self_serve_counter.get(
        "Unknown",
        0
    )

    buildable_count = buildability_counter.get(
        "Yes",
        0
    )

    partial_count = buildability_counter.get(
        "Partially",
        0
    )

    no_count = buildability_counter.get(
        "No",
        0
    )

    unknown_buildability = buildability_counter.get(
        "Unknown",
        0
    )

    mcp_available = mcp_status_counter.get(
        "Available",
        0
    )

    mcp_not_found = mcp_status_counter.get(
        "Not found",
        0
    )

    mcp_unknown = mcp_status_counter.get(
        "Unknown",
        0
    )

    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    summary = {

        "project": {
            "name": "AI Product Ops App Research Agent",
            "total_apps": total_apps,
            "research_files": len(result_files),
            "successful_files": len(apps),
            "failed_files": len(failed_files)
        },

        "headline_metrics": {

            "total_apps": total_apps,

            "self_serve": {
                "Self-serve": self_serve_count,
                "Mixed": mixed_count,
                "Gated": gated_count,
                "Unknown": unknown_self_serve
            },

            "buildability": {
                "Yes": buildable_count,
                "Partially": partial_count,
                "No": no_count,
                "Unknown": unknown_buildability
            },

            "mcp": {
                "Available": mcp_available,
                "Not found": mcp_not_found,
                "Unknown": mcp_unknown
            }
        },

        "patterns": {

            "categories": sorted_counter(
                category_counter
            ),

            "authentication": sorted_counter(
                auth_counter
            ),

            "api_types": sorted_counter(
                api_type_counter
            ),

            "api_breadth": sorted_counter(
                api_breadth_counter
            ),

            "mcp_status": sorted_counter(
                mcp_status_counter
            ),

            "mcp_ownership": sorted_counter(
                mcp_type_counter
            )
        },

        "category_analysis": category_insights,

        "top_authentication_patterns": [
            {
                "method": method,
                "count": count
            }
            for method, count in top_auth
        ],

        "top_api_patterns": [
            {
                "api": api,
                "count": count
            }
            for api, count in top_api_types
        ],

        "easy_wins": {
            "count": len(easy_wins),
            "apps": easy_wins
        },

        "potential_blockers": {
            "count": len(blockers),
            "apps": blockers
        },

        "verification": verification_summary,

        "failed_files": failed_files,

        "apps": apps
    }

    return summary


# ============================================================
# RUN
# ============================================================

if __name__ == "__main__":

    summary = analyze()

    # --------------------------------------------------------
    # SAVE
    # --------------------------------------------------------

    with open(
        OUTPUT_FILE,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            summary,
            file,
            indent=2,
            ensure_ascii=False
        )

    # ========================================================
    # PRINT RESULTS
    # ========================================================

    metrics = summary["headline_metrics"]

    print()
    print("=" * 60)
    print("ANALYSIS COMPLETE")
    print("=" * 60)

    print(
        f"Total apps:       "
        f"{summary['project']['total_apps']}"
    )

    print()
    print("SELF-SERVE")
    print("-" * 30)

    for key, value in metrics["self_serve"].items():

        print(
            f"{key:<15} {value}"
        )

    print()
    print("BUILDABILITY")
    print("-" * 30)

    for key, value in metrics["buildability"].items():

        print(
            f"{key:<15} {value}"
        )

    print()
    print("MCP")
    print("-" * 30)

    for key, value in metrics["mcp"].items():

        print(
            f"{key:<15} {value}"
        )

    print()
    print("TOP AUTHENTICATION METHODS")
    print("-" * 30)

    for item in summary[
        "top_authentication_patterns"
    ]:

        print(
            f"{item['method']}: "
            f"{item['count']}"
        )

    print()
    print("TOP API TYPES")
    print("-" * 30)

    for item in summary[
        "top_api_patterns"
    ]:

        print(
            f"{item['api']}: "
            f"{item['count']}"
        )

    print()
    print(
        f"Easy wins: "
        f"{summary['easy_wins']['count']}"
    )

    print(
        f"Potential blockers: "
        f"{summary['potential_blockers']['count']}"
    )

    print()
    print(
        f"Saved to:\n{OUTPUT_FILE}"
    )

    print("=" * 60)