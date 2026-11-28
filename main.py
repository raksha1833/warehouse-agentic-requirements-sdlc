"""Optional CLI entry point; the primary interface is streamlit_app.py."""
import argparse
import json
import os
from src.orchestrator import Orchestrator
from src.document_generator import DocumentGenerator

def main():
    parser = argparse.ArgumentParser(description="Generate an IEEE 830 SRS and SDLC recommendation.")
    parser.add_argument("--scenario", required=True, help="Scenario, interview answers, or module description")
    parser.add_argument("--provider", choices=["mock", "gemini", "anthropic"], default=None)
    parser.add_argument("--out", default="output")
    args = parser.parse_args()
    result = Orchestrator(provider=args.provider).run(args.scenario)
    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "demo_run.json"), "w", encoding="utf-8") as f: json.dump(result, f, indent=2)
    paths = DocumentGenerator(result).save(args.out)
    print(f"Generated {paths[0]} and {os.path.join(args.out, 'SDLC_Recommendation.md')}")

if __name__ == "__main__": main()
