# Warehouse Requirements Engineering & SDLC Selection Platform

A two-agent requirements engineering workbench for warehouse and inventory management. It converts a scenario, module description, or pasted stakeholder interview notes into an IEEE 830-1998-style Software Requirements Specification (SRS), then evaluates that SRS to recommend a development approach.

## Overview

The platform is designed to make early requirements and SDLC decisions easier to review. Agent 1 structures source material into an SRS and flags unspecified details instead of silently treating them as confirmed. Agent 2 receives the complete SRS, retrieves SDLC profile guidance, and ranks approaches using a deterministic rules engine.

## Core Capabilities

- **IEEE 830 SRS Generation:** Produces the outline from Introduction and Overall Description through Specific Requirements, including roles, constraints, assumptions, interfaces, functional and non-functional requirements, and an RTM.
- **Warehouse Knowledge Retrieval:** Uses metadata-filtered knowledge for IEEE 830 structure, warehouse practices, SDLC profiles, and illustrative quality-management guidance.
- **Requirement Extraction:** Accepts a scenario, module description, or interview notes. Gemini or Anthropic can generate input-specific drafts; the offline mock mode is a basic heuristic and should be treated as a review draft.
- **SDLC Evaluation:** Evaluates requirement stability, regulatory criticality, complexity, frequency of change, and safety criticality. Deterministic rules rank six approaches: Agile Scrum, Incremental/Iterative, Waterfall, V-Model, Spiral, and Agile-DevSecOps Hybrid.
- **Recommendation Details:** Provides a ranked fit, SRS-based reasons, phases and gates, advantages, risks and mitigations, alternatives, and missing information.
- **Reviewable Artifacts:** Downloads an IEEE 830-style SRS as DOCX, plus Markdown; SDLC results are available as Markdown and JSON.
- **Optional CLI:** Supports a command-line run in addition to the Streamlit frontend.

## Architecture

```text
Scenario / stakeholder notes
          |
          v
RequirementAgent ----> IEEE 830 + warehouse knowledge base
          |
          v
Structured SRS -----> SRS_IEEE830.docx / .md
          |
          v
SDLCAgent ----------> SDLC profiles + deterministic scoring
          |
          v
SDLC recommendation (.md / .json)
```

The SDLC ranking is produced by explicit Python rules, not selected directly by the LLM. The selected LLM provider is used to extract project factors from the SRS. Offline mock mode uses fixed heuristic factors and is not suitable for comparing different scenarios.

## Tech Stack

- **Frontend:** Python and Streamlit
- **Agents and rules:** Python modules with a two-agent orchestrator
- **Knowledge retrieval:** Sentence Transformers embeddings with TF-IDF fallback and strict `doc_type` filtering
- **Document export:** `python-docx` and Markdown
- **Optional LLMs:** Google Gemini API or Anthropic API
- **Offline mode:** Built-in mock heuristic; no API key required

## Getting Started

### Prerequisites

- Python 3.11 or newer
- A Gemini or Anthropic API key for input-specific LLM generation

### Installation (Windows PowerShell)

From this project directory:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Add the relevant API key to `.env`. For Gemini:

```dotenv
LLM_PROVIDER=gemini
GEMINI_API_KEY=your_gemini_api_key
```

For Anthropic:

```dotenv
LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=your_anthropic_api_key
```

Keep `.env` private. It is excluded from Git by `.gitignore`; never publish API keys.

### Run the Frontend

```powershell
streamlit run streamlit_app.py
```

Select the provider in the sidebar, enter a scenario or stakeholder notes, and choose **Generate IEEE 830 SRS (.docx)**. After reviewing the SRS, choose **Recommend SDLC from SRS**. Generated files are saved in `output/` and can be downloaded in the app.

### Optional CLI

```powershell
python main.py --scenario "Warehouse staff need to receive, locate, and pick temperature-controlled stock."
```

## Knowledge Base

`knowledge_base/documents.json` has four metadata categories:

- `ieee830_template`
- `warehouse_domain`
- `sdlc_profiles`
- `quality_management`

Sentence Transformers is used when its embedding model is available. Retrieval falls back to TF-IDF if the model cannot be loaded. The first embedding-model use may download model files.

Knowledge entries are illustrative summaries, not licensed copies of IEEE, ISO, GS1, OSHA, or other standards and not legal advice. Confirm applicable regulations, safety rules, thresholds, retention periods, and integration details with qualified stakeholders.

## Project Structure

```text
streamlit_app.py                 Streamlit frontend
main.py                          Optional CLI entry point
src/orchestrator.py              Requirement-to-SRS-to-SDLC flow
src/agents/requirement_agent.py  Agent 1: SRS extraction and completion
src/agents/sdlc_agent.py         Agent 2: SRS-based SDLC evaluation
src/sdlc_rules.py                Deterministic SDLC scoring
src/retrieval.py                 Semantic retrieval with TF-IDF fallback
src/document_generator.py        DOCX and Markdown exports
knowledge_base/documents.json    Retrieval corpus
output/                          Generated artifacts (excluded from Git)
```

## Scope and Privacy

This is a prototype. It does not include interactive stakeholder interviews, user authentication, approval workflows, automatic PII masking, persistent audit logging, or a standalone risk-register artifact. In Gemini or Anthropic mode, scenario/SRS content is sent to the selected provider. Avoid submitting confidential data unless that use is approved by your organization.
