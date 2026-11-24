"""
Evaluation harness (step 19).

Runs the Requirement Identification agent and the SDLC Identification agent
directly across the hand-authored scenarios in scenarios.py, and computes:

  - Requirement extraction precision, recall, and F1 against a gold-standard
    set of requirement THEMES, using TF-IDF cosine similarity as the match
    criterion (a produced requirement statement "covers" a gold theme if
    their similarity is at or above MATCH_THRESHOLD).
  - SDLC recommendation agreement: whether the top-ranked SDLC option falls
    within the scenario's hand-authored "acceptable_sdlc" list.

Scope note, stated plainly: this evaluates Agent 1 and Agent 2 directly,
not the full 5-agent pipeline. The Quality Check / Clarification /
Compliance mock fixtures (in src/llm_client.py) are tuned only to the
default warehouse scenario's requirement IDs and aren't scenario-specific,
so running the full pipeline (main.py) against one of the other three
scenarios would produce mismatched, if harmless, flavor text from those
agents. Agent 1 and Agent 2 ARE scenario-aware in mock mode, which is what
makes this specific evaluation meaningful without a live API key.

Run with: python -m evaluation.evaluate
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from evaluation.scenarios import SCENARIOS
from src.agents.requirement_agent import RequirementAgent
from src.agents.sdlc_agent import SDLCAgent
from src.llm_client import LLMClient
from src.retrieval import KnowledgeBase

MATCH_THRESHOLD = 0.15


def score_extraction(gold_themes: list[str], produced_statements: list[str]):
    if not produced_statements or not gold_themes:
        return 0.0, 0.0, 0.0, []

    texts = gold_themes + produced_statements
    vectorizer = TfidfVectorizer(stop_words="english")
    matrix = vectorizer.fit_transform(texts)
    n_gold = len(gold_themes)
    sims = cosine_similarity(matrix[:n_gold], matrix[n_gold:])

    theme_hits = sims.max(axis=1) >= MATCH_THRESHOLD
    requirement_hits = sims.max(axis=0) >= MATCH_THRESHOLD

    recall = float(theme_hits.sum()) / len(gold_themes)
    precision = float(requirement_hits.sum()) / len(produced_statements)
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0

    per_theme = [
        {"theme": t, "covered": bool(hit), "best_score": round(float(sims[i].max()), 3)}
        for i, (t, hit) in enumerate(zip(gold_themes, theme_hits))
    ]
    return precision, recall, f1, per_theme


def run_evaluation() -> list[dict]:
    llm = LLMClient(provider="mock")  # deliberate: reproducible, no API key needed
    kb = KnowledgeBase("knowledge_base/documents.json")
    requirement_agent = RequirementAgent(llm, kb)
    sdlc_agent = SDLCAgent(llm, kb)

    rows = []
    for case in SCENARIOS:
        req_result = requirement_agent.run(case["scenario"])
        statements = [r.statement for r in req_result["requirements"]]
        precision, recall, f1, per_theme = score_extraction(case["gold_themes"], statements)

        sdlc_result = sdlc_agent.run(req_result["requirements"])
        options = sdlc_result["recommendation"].ranked_options
        top_option = options[0].name if options else "none"
        sdlc_agreement = top_option in case["acceptable_sdlc"]

        rows.append(
            {
                "name": case["name"],
                "precision": precision,
                "recall": recall,
                "f1": f1,
                "per_theme": per_theme,
                "produced_count": len(statements),
                "top_sdlc": top_option,
                "acceptable_sdlc": case["acceptable_sdlc"],
                "sdlc_agreement": sdlc_agreement,
            }
        )
    return rows


def print_report(rows: list[dict]) -> None:
    print("\n=== EVALUATION REPORT (mock LLM, offline, reproducible) ===\n")
    for r in rows:
        print(r["name"])
        print(f"  Requirements produced: {r['produced_count']}")
        print(f"  Precision: {r['precision']:.2f}  Recall: {r['recall']:.2f}  F1: {r['f1']:.2f}")
        agreement_label = "OK" if r["sdlc_agreement"] else "MISMATCH"
        print(f"  SDLC recommended: {r['top_sdlc']} (acceptable: {r['acceptable_sdlc']}) -> {agreement_label}")
        for t in r["per_theme"]:
            mark = "x" if t["covered"] else " "
            print(f"    [{mark}] {t['theme']}  (best match score: {t['best_score']})")
        print()

    n = len(rows)
    avg_p = sum(r["precision"] for r in rows) / n
    avg_r = sum(r["recall"] for r in rows) / n
    avg_f1 = sum(r["f1"] for r in rows) / n
    agreement_rate = sum(r["sdlc_agreement"] for r in rows) / n
    print("=== SUMMARY ===")
    print(f"Average precision: {avg_p:.2f}")
    print(f"Average recall: {avg_r:.2f}")
    print(f"Average F1: {avg_f1:.2f}")
    print(f"SDLC agreement rate: {agreement_rate:.2f}")


def save_report(rows: list[dict], output_dir: str = "output") -> None:
    os.makedirs(output_dir, exist_ok=True)

    with open(os.path.join(output_dir, "evaluation_results.json"), "w") as f:
        json.dump(rows, f, indent=2)

    n = len(rows)
    avg_p = sum(r["precision"] for r in rows) / n
    avg_r = sum(r["recall"] for r in rows) / n
    avg_f1 = sum(r["f1"] for r in rows) / n
    agreement_rate = sum(r["sdlc_agreement"] for r in rows) / n

    lines = [
        "# Evaluation Report",
        "",
        f"Run with the offline mock LLM for reproducibility (`LLM_PROVIDER=mock`). "
        f"Requirement extraction is scored against hand-authored gold-standard requirement "
        f"themes using TF-IDF cosine similarity (match threshold: {MATCH_THRESHOLD}), not "
        f"exact string matching.",
        "",
        "| Scenario | Requirements Produced | Precision | Recall | F1 | SDLC Recommended | Agreement |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            f"| {r['name']} | {r['produced_count']} | {r['precision']:.2f} | {r['recall']:.2f} | "
            f"{r['f1']:.2f} | {r['top_sdlc']} | {'Yes' if r['sdlc_agreement'] else 'No'} |"
        )
    lines += [
        "",
        f"**Average precision:** {avg_p:.2f}  ",
        f"**Average recall:** {avg_r:.2f}  ",
        f"**Average F1:** {avg_f1:.2f}  ",
        f"**SDLC agreement rate:** {agreement_rate:.2f}",
    ]

    with open(os.path.join(output_dir, "evaluation_report.md"), "w") as f:
        f.write("\n".join(lines))


if __name__ == "__main__":
    results = run_evaluation()
    print_report(results)
    save_report(results)
    print("\nSaved to output/evaluation_results.json and output/evaluation_report.md")
