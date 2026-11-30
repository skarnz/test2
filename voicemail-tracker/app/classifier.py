import os
import json
import logging
from pydantic import BaseModel
from openai import OpenAI

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """
You are a voicemail classification assistant for a small business.
Given a voicemail transcription, return a JSON object with exactly two fields:

  "category": one of ["routine_question", "appointment_request",
              "complaint", "requires_judgment"]
  "reason": a single sentence explaining your classification

Definitions:
  routine_question    — caller asks a factual question (hours, price, location, etc.)
  appointment_request — caller wants to book, reschedule, or cancel an appointment
  complaint           — caller is expressing dissatisfaction about a product/service
  requires_judgment   — anything personal, legal, unusual, or that needs owner discretion

Return ONLY valid JSON. No markdown, no preamble.
"""

VALID_CATEGORIES = {
    "routine_question", "appointment_request", "complaint", "requires_judgment"
}
DELEGATABLE_CATEGORIES = {"routine_question", "appointment_request"}


class CategoryResult(BaseModel):
    category: str
    reason: str
    delegatable: bool


def classify(transcription: str) -> CategoryResult:
    try:
        client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=os.getenv("OPENROUTER_API_KEY", ""),
        )
        model = os.getenv("OPENROUTER_MODEL", "anthropic/claude-sonnet-4-6")

        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": transcription},
            ],
            temperature=0.0,
            max_tokens=200,
        )

        raw = response.choices[0].message.content.strip()
        parsed = json.loads(raw)
        category = parsed.get("category", "unclassified")
        reason = parsed.get("reason", "No reason provided")

        if category not in VALID_CATEGORIES:
            category = "unclassified"

        return CategoryResult(
            category=category,
            reason=reason,
            delegatable=category in DELEGATABLE_CATEGORIES,
        )

    except Exception as e:
        logger.error(f"Classification failed: {e}")
        return CategoryResult(
            category="unclassified",
            reason=f"Classification failed: {str(e)}",
            delegatable=False,
        )
