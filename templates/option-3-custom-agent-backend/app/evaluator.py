"""LLM-as-a-Judge Evaluator for Conversational Analytics Agent Responses."""

from __future__ import annotations

import json
from typing import Any
import google.auth
import google.auth.transport.requests
import httpx


class GeminiEvaluator:
    """Evaluates agent responses against expected criteria using Vertex AI Gemini models."""

    def __init__(self) -> None:
        try:
            self.creds, self.project = google.auth.default()
            self.auth_req = google.auth.transport.requests.Request()
        except Exception:
            self.creds, self.project = None, None
            self.auth_req = None

    def _get_token(self) -> str:
        if not self.creds:
            raise RuntimeError("Google Application Default Credentials are not configured.")
        if not self.creds.valid:
            self.creds.refresh(self.auth_req)
        return self.creds.token

    def evaluate(
        self,
        question: str,
        response: str,
        expected_criteria: str,
    ) -> dict[str, Any]:
        """Use Gemini to score an agent response (0-10) against expected criteria."""
        prompt = (
            "You are an objective enterprise analytics evaluator.\n"
            f"User Question: {question}\n"
            f"Agent Response: {response}\n"
            f"Expected Criteria: {expected_criteria}\n\n"
            "Return a JSON object with keys:\n"
            '- "pass" (boolean)\n'
            '- "score" (integer 0 to 10)\n'
            '- "reasoning" (string explanation)\n'
            '- "suggestions" (string improvement advice)'
        )

        try:
            token = self._get_token()
        except Exception as exc:
            return {
                "pass": False,
                "score": 0,
                "reasoning": f"Auth initialization error: {exc}",
                "suggestions": "Configure Application Default Credentials (gcloud auth application-default login).",
            }

        regions = ["us-central1", "us-east1", "europe-west1"]
        model_ids = ["gemini-2.5-flash", "gemini-2.5-pro"]
        last_error = None

        with httpx.Client(timeout=30.0) as client:
            for location in regions:
                for model_id in model_ids:
                    url = (
                        f"https://{location}-aiplatform.googleapis.com/v1/"
                        f"projects/{self.project}/locations/{location}/"
                        f"publishers/google/models/{model_id}:generateContent"
                    )
                    headers = {
                        "Authorization": f"Bearer {token}",
                        "Content-Type": "application/json",
                    }
                    payload = {
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {"response_mime_type": "application/json"},
                    }
                    try:
                        res = client.post(url, headers=headers, json=payload)
                        if res.status_code == 200:
                            result = res.json()
                            eval_text = result["candidates"][0]["content"]["parts"][0]["text"]
                            return json.loads(eval_text)
                        last_error = f"{res.status_code}: {res.text}"
                    except Exception as exc:
                        last_error = str(exc)

        return {
            "pass": False,
            "score": 0,
            "reasoning": f"Evaluation error after trying multiple regions: {last_error}",
            "suggestions": "Ensure Vertex AI API is enabled and Gemini 2.5 models are available in your region.",
        }


evaluator = GeminiEvaluator()
