# AI Application Research Agent

I built this project to automate the research process for evaluating applications before building AI agent toolkits for them.

The project researches 100 applications and collects information such as authentication methods, self-serve access, API availability, MCP support, buildability, and supporting documentation.

Instead of manually researching each application, I built a pipeline that searches for the relevant documentation, collects the evidence, uses an LLM to classify the results, verifies a sample of the results, and then summarizes the overall patterns.

---

## What the project does

For each application, the system tries to answer:

- What category does the application belong to?
- What does it do?
- How can an application authenticate with it?
- Can developers get API access themselves?
- Does it have a public API?
- How broad is the API?
- Does it have an MCP server?
- Is the MCP official or community-built?
- Could we build an AI agent toolkit for it?
- If not, what is the main blocker?
- What documentation supports the answer?

The important part is that the system does not simply ask an LLM to answer these questions from its own knowledge. It first collects documentation and then gives that evidence to the classifier.

---

## How I built it

The project is split into four main stages:

### 1. Research

`researcher.py` takes the list of applications from `apps.json`.

For each application, it searches for relevant information about:

- API documentation
- Authentication
- API capabilities
- MCP support

It then fetches useful documentation pages and stores the research for each application as a JSON file.

### 2. Classification

`classifier.py` takes the collected research and uses an LLM through Composio to turn the evidence into structured results.

I specifically instructed the classifier to:

- use only the supplied evidence
- avoid guessing
- preserve the original evidence URLs
- return `Unknown` when the evidence is not sufficient
- distinguish official and community MCP implementations

This was important because an incorrect confident answer is more dangerous for product research than an explicit unknown.

### 3. Verification

`verifier.py` checks a random sample of the generated results against the available documentation.

The purpose of this step is to catch unsupported classifications rather than assuming that everything produced by the model is correct.

During development, the first verification run had a URL-fetching problem and returned unknown results. I fixed the verification path and reran the process.

The final verification run checked 36 claims from the sample and found:

- 36 supported
- 0 contradicted
- 4 applications partially verified
- 2 applications still had some unknown fields

I therefore do not treat the verification result as "100% accuracy across all 100 applications." The 100% figure applies only to the 36 claims that were successfully decidable in that verification run.

### 4. Analysis

`analyzer.py` combines the 100 classification results and looks for patterns across the dataset.

It summarizes:

- self-serve vs gated access
- buildability
- MCP availability
- authentication methods
- API types
- easy wins and potential blockers

---

## Results

The pipeline successfully processed all 100 applications.

### Self-serve access

| Status | Apps |
|---|---:|
| Self-serve | 72 |
| Mixed | 11 |
| Gated | 3 |
| Unknown | 11 |

The main pattern is that self-serve access is much more common than gated access in this research set.

### Buildability

| Verdict | Apps |
|---|---:|
| Yes | 85 |
| Partially | 4 |
| No | 0 |
| Unknown | 11 |

This suggests that most of the applications in the research set have enough accessible API/tooling surface to be considered potential toolkit candidates.

### MCP

| MCP status | Apps |
|---|---:|
| Available | 64 |
| Not found | 25 |
| Unknown | 11 |

MCP availability is already significant across the applications researched, although the classifier was deliberately conservative about determining whether an MCP implementation was official.

### API surface

The most common API types found were:

| API type | Occurrences |
|---|---:|
| REST | 84 |
| GraphQL | 17 |
| SDKs | 7 |
| SDK | 6 |
| Webhooks | 4 |
| CLI | 4 |
| Bulk | 4 |
| SOAP | 3 |

REST clearly dominates the API landscape in this dataset.

---

## Main patterns I found

### REST is the easiest common starting point

REST APIs appeared in most of the applications, so REST support is a strong first indicator when evaluating whether an application can become an agent toolkit.

### Self-serve applications are the easiest opportunities

Applications with self-serve API access generally require less coordination before development can begin.

Applications classified as mixed or gated may require additional investigation, paid plans, administrator approval, or contact with the vendor.

### MCP is becoming an important integration path

A significant number of applications already have MCP support.

However, I treated MCP classification conservatively. The system was not allowed to call an MCP implementation official simply because an MCP server existed.

### Unknown is useful

One of the design choices I made was to keep `Unknown` as a valid result.

For example, if the documentation did not clearly explain whether API access was self-serve, I did not want the model to guess.

This makes the results more useful for deciding which applications need additional human research.

---

## Where a human was needed

The process is automated, but I still kept a human review step.

Human review is useful when:

- documentation is unclear
- pages cannot be fetched
- multiple sources disagree
- MCP ownership is unclear
- an application has unusual authentication requirements
- the automated verification cannot establish a claim

The idea is not to completely remove humans from the process. The goal is to reduce repetitive research and allow humans to focus on ambiguous cases.

---

## Project structure

```text
composio-app-research-agent/
│
├── apps.json
├── case-study.html
├── README.md
├── requirements.txt
│
├── src/
│   ├── researcher.py
│   ├── classifier.py
│   ├── verifier.py
│   ├── analyzer.py
│   └── supporting scripts
│
└── output/
    ├── analysis_summary.json
    ├── verification_report.json
    └── results/
        ├── Salesforce_result.json
        ├── HubSpot_result.json
        └── ...