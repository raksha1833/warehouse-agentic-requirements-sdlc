"""LLM access with an Anthropic provider and a transparent offline heuristic."""
import json
from . import config
from .privacy_guard import PrivacyGuard


class LLMClient:
    def __init__(self, provider=None):
        self.provider = provider or config.LLM_PROVIDER
        self.privacy_guard = PrivacyGuard()
        self.last_privacy_report = {}

    def complete(self, system_prompt, user_prompt):
        # This is the final safety boundary shared by every model provider.
        safe_system, system_report = self.privacy_guard.redact_text(system_prompt)
        safe_user, user_report = self.privacy_guard.redact_text(user_prompt)
        self.last_privacy_report = self.privacy_guard.merge_reports(system_report, user_report)
        if self.provider == "anthropic":
            return self._call_anthropic(safe_system, safe_user)
        if self.provider == "gemini":
            return self._call_gemini(safe_system, safe_user)
        if self.provider == "mock":
            return self._call_mock(safe_system, safe_user)
        raise ValueError(f"Unknown LLM provider: {self.provider!r} (expected 'anthropic' or 'mock')")

    def _call_anthropic(self, system_prompt, user_prompt):
        import anthropic
        if not config.ANTHROPIC_API_KEY:
            raise RuntimeError("LLM_PROVIDER is set to 'anthropic' but ANTHROPIC_API_KEY is empty. Configure it in .env.")
        client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
        response = client.messages.create(model=config.ANTHROPIC_MODEL, max_tokens=8000,
            system=system_prompt, messages=[{"role": "user", "content": user_prompt}])
        return response.content[0].text

    def _call_gemini(self, system_prompt, user_prompt):
        try:
            from google import genai
            from google.genai import types
        except ImportError as exc:
            raise RuntimeError("Gemini support requires google-genai. Install project dependencies with: python -m pip install -r requirements.txt") from exc
        if not config.GEMINI_API_KEY:
            raise RuntimeError("Gemini is selected but GEMINI_API_KEY is empty. Add it to the project .env file and restart Streamlit.")
        client = genai.Client(api_key=config.GEMINI_API_KEY)
        response = client.models.generate_content(
            model=config.GEMINI_MODEL,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                max_output_tokens=8000,
                temperature=0.2,
                response_mime_type="application/json",
            ),
        )
        if not response.text:
            raise RuntimeError("Gemini returned an empty response. Try again or choose another model in .env.")
        return response.text

    @staticmethod
    def _call_mock(system_prompt, user_prompt):
        prompt = system_prompt.lower()
        if "you are requirementagent" in prompt:
            material = user_prompt.split("\n\nEvidence:", 1)[0]
            scenario = material.split("Input material:", 1)[-1].strip()
            return json.dumps({"requirements": [{"id": "FR-01",
                "statement": "System shall support the workflow described by the supplied input: " + scenario,
                "category": "Functional", "subtype": "", "citation": "none", "confidence": 45,
                "needs_review": True}]})
        if "extract project characteristics" in prompt:
            return json.dumps({"requirement_stability":"moderate", "regulatory_criticality":"moderate",
                "complexity":"moderate", "frequency_of_change":"moderate", "safety_critical":False,
                "notes":"Offline heuristic defaults; confirm project factors with stakeholders."})
        return "{}"
