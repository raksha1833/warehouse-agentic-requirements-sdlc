"""Streamlit demo for IEEE 830 SRS generation and SDLC recommendation."""
import json
import os
import streamlit as st

from src.agents.requirement_agent import RequirementAgent
from src.agents.sdlc_agent import SDLCAgent
from src.document_generator import DocumentGenerator
from src.llm_client import LLMClient
from src.orchestrator import Orchestrator
from src.privacy_guard import PrivacyGuard
from src.retrieval import KnowledgeBase

st.set_page_config(page_title="Warehouse SRS & SDLC Studio", page_icon="📦", layout="wide")
st.title("Warehouse SRS & SDLC Studio")
st.caption("Turn warehouse and inventory scenarios, interview answers, or module descriptions into an IEEE 830 SRS and a grounded development approach.")

with st.sidebar:
    st.subheader("Model settings")
    provider = st.selectbox("LLM provider", ["mock", "gemini", "anthropic"], index=0)

st.text_area("Scenario / interview answers / module description", key="scenario", height=220,
    placeholder="Describe the users, warehouse workflow, interfaces, constraints, and operational goals...")

if st.button("Generate IEEE 830 SRS (.docx)", type="primary", use_container_width=True):
    if not st.session_state.get("scenario", "").strip():
        st.error("Enter a scenario or interview answers first.")
    else:
        for key in ("srs", "docx_bytes", "requirement_evidence", "sdlc", "privacy_report"):
            st.session_state.pop(key, None)
        try:
            with st.spinner("Generating the SRS..."):
                llm = LLMClient(provider)
                kb = KnowledgeBase("knowledge_base/documents.json")
                first = RequirementAgent(llm, kb).run(st.session_state.scenario)
                os.makedirs("output", exist_ok=True)
                preview_result = {"scenario": st.session_state.scenario, "srs": first["srs"]}
                docx_path = DocumentGenerator(preview_result).generate_ieee830_docx()
                with open(docx_path, "rb") as docx_file:
                    docx_bytes = docx_file.read()
                with open("output/SRS_IEEE830.json", "w", encoding="utf-8") as f:
                    json.dump(first["srs"], f, indent=2, ensure_ascii=False)
                st.session_state.srs = first["srs"]
                st.session_state.requirement_evidence = first["evidence_used"]
                st.session_state.docx_bytes = docx_bytes
                st.session_state.privacy_report = first["privacy_report"]
            st.success("IEEE 830 SRS generated.")
        except Exception as exc:
            st.error(f"SRS generation failed: {exc}")

if st.session_state.get("srs"):
    st.caption(PrivacyGuard.describe_report(st.session_state.get("privacy_report", {})))
    left, right = st.columns([1, 1])
    with left:
        st.subheader("SRS preview")
        st.json(st.session_state.srs, expanded=False)
    with right:
        st.subheader("Knowledge used")
        for d in st.session_state.get("requirement_evidence", []):
            st.markdown(f"- **{d['title']}** (`{d['id']}`)")
        if st.session_state.get("docx_bytes"):
            st.download_button("Download SRS_IEEE830.docx", st.session_state.docx_bytes,
                file_name="SRS_IEEE830.docx", mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document", use_container_width=True)
    if st.session_state.get("docx_bytes") and st.button("Recommend SDLC from SRS", type="primary", use_container_width=True):
        try:
            with st.spinner("Evaluating the generated SRS..."):
                llm = LLMClient(provider)
                kb = KnowledgeBase("knowledge_base/documents.json")
                out = SDLCAgent(llm, kb).run(st.session_state.srs)
                st.session_state.privacy_report = PrivacyGuard.merge_reports(
                    st.session_state.get("privacy_report", {}), out.get("privacy_report", {}))
                rec = out["recommendation"]
                result = {"srs": st.session_state.srs, "requirements": [], "sdlc_recommendation": {
                    "factors": rec.factors.__dict__, "ranked_options": [o.__dict__ for o in rec.ranked_options],
                    "justification": rec.justification, "phases": rec.phases, "advantages": rec.advantages,
                    "disadvantages": rec.disadvantages, "alternatives": rec.alternatives,
                    "missing_information": rec.missing_information, "grounding_evidence": rec.grounding_evidence}}
                result["sdlc_markdown"] = Orchestrator._sdlc_markdown(result["sdlc_recommendation"])
                st.session_state.sdlc = result
                DocumentGenerator(result).save("output")
            st.success("SDLC recommendation generated from the SRS sections.")
        except Exception as exc:
            st.error(f"SDLC recommendation failed: {exc}")

if st.session_state.get("sdlc"):
    rec = st.session_state.sdlc["sdlc_recommendation"]
    st.subheader("1. Recommended Development Approach")
    st.dataframe(rec["ranked_options"], use_container_width=True, hide_index=True)
    st.subheader("2. Reasons / Justification")
    st.write(rec["justification"])
    st.subheader("3. SDLC Phases")
    st.dataframe(rec["phases"], use_container_width=True, hide_index=True)
    a, b = st.columns(2)
    with a:
        st.subheader("4. Advantages")
        for x in rec["advantages"]: st.markdown(f"- {x}")
    with b:
        st.subheader("5. Disadvantages / Risks")
        for x in rec["disadvantages"]: st.markdown(f"- **{x['risk']}** — {x['mitigation']}")
    st.subheader("6. Alternatives Considered & Missing Information")
    for x in rec["alternatives"]: st.markdown(f"- **{x['name']} ({x['fit_percent']}%)**: {x['why_lower']}")
    for x in rec["missing_information"]: st.markdown(f"- Missing: {x}")
    st.download_button("Download SDLC_Recommendation.md", st.session_state.sdlc["sdlc_markdown"],
        file_name="SDLC_Recommendation.md", mime="text/markdown")
    st.download_button("Download SDLC_Recommendation.json", json.dumps(rec, indent=2),
        file_name="SDLC_Recommendation.json", mime="application/json")
