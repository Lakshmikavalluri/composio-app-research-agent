import os
import json
import random
import time
from pathlib import Path
from dotenv import load_dotenv
from composio import Composio

load_dotenv()

# ============================================================
# CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent

RESULT_DIR = BASE_DIR / "output" / "results"
VERIFICATION_FILE = BASE_DIR / "output" / "verification_report.json"

USER_ID = "composio-research-agent"
SEARCH_VERSION = "20260618_00"

SAMPLE_SIZE = 10
RANDOM_SEED = 42


# ============================================================
# COMPOSIO
# ============================================================

composio = Composio(
    api_key=os.getenv("COMPOSIO_API_KEY"),
    toolkit_versions={
        "COMPOSIO_SEARCH": SEARCH_VERSION
    }
)


# ============================================================
# FETCH URL
# ============================================================

def fetch_url(url):
    """
    Fetch a public webpage using Composio Search.
    """

    try:
        result = composio.tools.execute(
            slug="COMPOSIO_SEARCH_FETCH_URL_CONTENT",
            user_id=USER_ID,
            arguments={
                "url": url
            }
        )

        # Convert SDK response to normal dict
        if hasattr(result, "model_dump"):
            result = result.model_dump()

        elif not isinstance(result, dict):
            result = dict(result)

        if not result.get("successful", False):
            return None

        data = result.get("data")

        if not data:
            return None

        # Some responses return a dictionary
        if isinstance(data, dict):

            # Try common content fields
            for key in [
                "content",
                "text",
                "markdown",
                "body"
            ]:
                value = data.get(key)

                if value:
                    return str(value)

            # Otherwise stringify the data
            return json.dumps(
                data,
                ensure_ascii=False
            )

        return str(data)

    except Exception as error:

        print(f"    Fetch error: {error}")

        return None


# ============================================================
# GROQ VERIFICATION
# ============================================================

def verify_claim_with_groq(
    app_name,
    claim,
    url,
    webpage_content
):
    """
    Ask Groq whether the supplied webpage supports the claim.
    """

    system_prompt = """
You are an evidence verification analyst.

Your job is to verify ONE classification claim against ONE supplied webpage.

STRICT RULES:

1. Use ONLY the supplied webpage content.
2. Do not use prior knowledge.
3. Do not guess.
4. Do not use information from the URL itself as evidence.
5. The claim is "Correct" only when the webpage clearly supports it.
6. The claim is "Incorrect" when the webpage clearly contradicts it.
7. If the webpage does not provide enough information, return "Unknown".
8. Do not assume missing information.
9. Return valid JSON only.
10. Do not use markdown code fences.

Return exactly:

{
  "verdict": "Correct",
  "reason": "",
  "evidence": ""
}

Allowed verdict values:

Correct
Incorrect
Unknown
"""

    user_prompt = f"""
APP:
{app_name}

CLASSIFICATION CLAIM:
{claim}

EVIDENCE URL:
{url}

SUPPLIED WEBPAGE CONTENT:
{webpage_content[:12000]}
"""

    try:

        result = composio.tools.execute(
            slug="COMPOSIO_SEARCH_GROQ_CHAT",
            version="20260618_00",
            user_id=USER_ID,
            arguments={
                "model": "openai/gpt-oss-120b",
                "temperature": 0.1,
                "max_tokens": 500,
                "messages": [
                    {
                        "role": "system",
                        "content": system_prompt
                    },
                    {
                        "role": "user",
                        "content": user_prompt
                    }
                ]
            }
        )

        if hasattr(result, "model_dump"):
            result = result.model_dump()

        elif not isinstance(result, dict):
            result = dict(result)

        if result.get("successful") is False:
            return {
                "verdict": "Unknown",
                "reason": "Groq verification failed.",
                "evidence": ""
            }

        data = result.get("data", {})

        if not isinstance(data, dict):
            return {
                "verdict": "Unknown",
                "reason": "Unexpected Groq response.",
                "evidence": ""
            }

        choices = data.get("choices", [])

        if not choices:
            return {
                "verdict": "Unknown",
                "reason": "Groq returned no choices.",
                "evidence": ""
            }

        message = choices[0].get("message", {})

        content = message.get("content", "")

        if not content:
            return {
                "verdict": "Unknown",
                "reason": "Groq returned empty content.",
                "evidence": ""
            }

        content = content.strip()

        # Remove markdown fences if model adds them
        if content.startswith("```json"):
            content = content[len("```json"):]

        elif content.startswith("```"):
            content = content[len("```"):]

        if content.endswith("```"):
            content = content[:-3]

        content = content.strip()

        try:
            verification = json.loads(content)

        except json.JSONDecodeError:

            return {
                "verdict": "Unknown",
                "reason": "Groq returned invalid JSON.",
                "evidence": ""
            }

        verdict = verification.get(
            "verdict",
            "Unknown"
        )

        if verdict not in [
            "Correct",
            "Incorrect",
            "Unknown"
        ]:
            verdict = "Unknown"

        return {
            "verdict": verdict,
            "reason": verification.get(
                "reason",
                ""
            ),
            "evidence": verification.get(
                "evidence",
                ""
            )
        }

    except Exception as error:

        return {
            "verdict": "Unknown",
            "reason": f"Verification error: {error}",
            "evidence": ""
        }


# ============================================================
# LOAD CLASSIFICATION RESULTS
# ============================================================

def load_results():

    if not RESULT_DIR.exists():

        raise RuntimeError(
            f"Results directory does not exist:\n{RESULT_DIR}"
        )

    files = sorted(
        RESULT_DIR.glob("*.json")
    )

    results = []

    for file in files:

        try:

            with open(
                file,
                "r",
                encoding="utf-8"
            ) as f:

                data = json.load(f)

            if isinstance(data, dict):

                results.append(data)

        except Exception as error:

            print(
                f"Could not read {file.name}: {error}"
            )

    return results


# ============================================================
# VERIFY ONE APP
# ============================================================

def verify_app(app):

    app_name = app.get(
        "name",
        "Unknown"
    )

    evidence = app.get(
        "evidence",
        []
    )

    if not isinstance(evidence, list):

        return {
            "app": app_name,
            "overall_verdict": "Unknown",
            "verified_fields": {},
            "issues": [
                {
                    "field": "evidence",
                    "classification": "",
                    "verification": "Unknown",
                    "reason": "Evidence field is missing or invalid."
                }
            ],
            "verified_claims": [],
            "accuracy_score": 0
        }

    print(
        f"\nVerifying: {app_name}"
    )

    verified_claims = []
    issues = []

    correct = 0
    incorrect = 0
    unknown = 0

    # --------------------------------------------------------
    # Check first 5 evidence claims
    # --------------------------------------------------------

    for item in evidence[:5]:

        claim = item.get(
            "claim",
            ""
        )

        url = item.get(
            "url",
            ""
        )

        if not claim or not url:

            unknown += 1

            issues.append(
                {
                    "field": "evidence",
                    "classification": claim,
                    "verification": "Unknown",
                    "reason": "Claim or URL missing."
                }
            )

            continue

        print(
            f"  Fetching: {url}"
        )

        webpage_content = fetch_url(url)

        if not webpage_content:

            print(
                "    ⚠ Could not fetch"
            )

            unknown += 1

            issues.append(
                {
                    "field": "evidence",
                    "classification": claim,
                    "verification": "Unknown",
                    "reason": "Evidence URL could not be fetched."
                }
            )

            continue

        print(
            "    ✓ Fetched"
        )

        verification = verify_claim_with_groq(
            app_name,
            claim,
            url,
            webpage_content
        )

        verdict = verification["verdict"]

        print(
            f"    Verdict: {verdict}"
        )

        if verdict == "Correct":
            correct += 1

        elif verdict == "Incorrect":
            incorrect += 1

            issues.append(
                {
                    "field": "evidence",
                    "classification": claim,
                    "verification": "Incorrect",
                    "reason": verification["reason"],
                    "url": url
                }
            )

        else:
            unknown += 1

            issues.append(
                {
                    "field": "evidence",
                    "classification": claim,
                    "verification": "Unknown",
                    "reason": verification["reason"],
                    "url": url
                }
            )

        verified_claims.append(
            {
                "claim": claim,
                "url": url,
                "verdict": verdict,
                "reason": verification["reason"],
                "supporting_evidence": verification["evidence"]
            }
        )

        # Small delay to avoid rate limits
        time.sleep(0.5)

    # --------------------------------------------------------
    # Accuracy
    # --------------------------------------------------------

    total_decidable = correct + incorrect

    if total_decidable > 0:

        accuracy = (
            correct / total_decidable
        )

    else:

        accuracy = 0

    # --------------------------------------------------------
    # Overall verdict
    # --------------------------------------------------------

    if incorrect > 0:

        overall_verdict = "Incorrect"

    elif correct > 0 and unknown == 0:

        overall_verdict = "Correct"

    elif correct > 0:

        overall_verdict = "Partially verified"

    else:

        overall_verdict = "Unknown"

    return {
        "app": app_name,
        "overall_verdict": overall_verdict,
        "verified_fields": {
            "evidence_claims_checked": len(
                verified_claims
            ),
            "correct": correct,
            "incorrect": incorrect,
            "unknown": unknown
        },
        "issues": issues,
        "verified_claims": verified_claims,
        "accuracy_score": round(
            accuracy,
            4
        )
    }


# ============================================================
# MAIN
# ============================================================

if __name__ == "__main__":

    print("=" * 60)
    print("EVIDENCE VERIFICATION")
    print("=" * 60)

    all_results = load_results()

    print(
        f"Classification results found: {len(all_results)}"
    )

    if len(all_results) < SAMPLE_SIZE:

        raise RuntimeError(
            f"Need at least {SAMPLE_SIZE} classification results."
        )

    # --------------------------------------------------------
    # Random sample
    # --------------------------------------------------------

    random.seed(RANDOM_SEED)

    sample = random.sample(
        all_results,
        SAMPLE_SIZE
    )

    print(
        f"Random sample selected: {SAMPLE_SIZE}"
    )

    print(
        "Random seed:",
        RANDOM_SEED
    )

    # --------------------------------------------------------
    # Verify sample
    # --------------------------------------------------------

    verification_results = []

    for index, app in enumerate(
        sample,
        start=1
    ):

        print()
        print(
            "=" * 60
        )

        print(
            f"[{index}/{SAMPLE_SIZE}] "
            f"{app.get('name', 'Unknown')}"
        )

        print(
            "=" * 60
        )

        result = verify_app(app)

        verification_results.append(
            result
        )

    # ========================================================
    # SUMMARY
    # ========================================================

    total_correct = sum(
        1
        for item in verification_results
        if item["overall_verdict"] == "Correct"
    )

    total_incorrect = sum(
        1
        for item in verification_results
        if item["overall_verdict"] == "Incorrect"
    )

    total_unknown = sum(
        1
        for item in verification_results
        if item["overall_verdict"] == "Unknown"
    )

    total_partial = sum(
        1
        for item in verification_results
        if item["overall_verdict"] == "Partially verified"
    )

    all_correct_claims = 0
    all_incorrect_claims = 0

    for item in verification_results:

        fields = item.get(
            "verified_fields",
            {}
        )

        all_correct_claims += fields.get(
            "correct",
            0
        )

        all_incorrect_claims += fields.get(
            "incorrect",
            0
        )

    claim_total = (
        all_correct_claims +
        all_incorrect_claims
    )

    if claim_total > 0:

        average_accuracy = (
            all_correct_claims /
            claim_total
        )

    else:

        average_accuracy = 0

    # ========================================================
    # REPORT
    # ========================================================

    report = {
        "verification_method": {
            "sample_size": SAMPLE_SIZE,
            "random_seed": RANDOM_SEED,
            "method": (
                "Random sample of classification results "
                "was cross-checked against the supplied "
                "evidence URLs. Each fetched claim was "
                "then evaluated against the fetched "
                "document content."
            )
        },

        "summary": {
            "total_classified": len(all_results),
            "sample_verified": SAMPLE_SIZE,
            "correct": total_correct,
            "incorrect": total_incorrect,
            "partially_verified": total_partial,
            "unknown": total_unknown,
            "claims_correct": all_correct_claims,
            "claims_incorrect": all_incorrect_claims,
            "average_accuracy": round(
                average_accuracy,
                4
            )
        },

        "results": verification_results
    }

    # ========================================================
    # SAVE
    # ========================================================

    with open(
        VERIFICATION_FILE,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            report,
            file,
            indent=2,
            ensure_ascii=False
        )

    # ========================================================
    # PRINT
    # ========================================================

    print()
    print("=" * 60)
    print("VERIFICATION COMPLETE")
    print("=" * 60)

    print(
        f"Sample verified:      {SAMPLE_SIZE}"
    )

    print(
        f"Correct:              {total_correct}"
    )

    print(
        f"Incorrect:            {total_incorrect}"
    )

    print(
        f"Partially verified:   {total_partial}"
    )

    print(
        f"Unknown:              {total_unknown}"
    )

    print(
        f"Claims correct:       {all_correct_claims}"
    )

    print(
        f"Claims incorrect:     {all_incorrect_claims}"
    )

    print(
        f"Claim accuracy:       {average_accuracy:.1%}"
    )

    print()
    print(
        f"Saved to: {VERIFICATION_FILE}"
    )

    print("=" * 60)