"""LLM Provider abstraction layer."""

from __future__ import annotations

import json
import logging
from abc import ABC, abstractmethod
from typing import Any, Optional

from src.config import settings

logger = logging.getLogger(__name__)


class LLMProvider(ABC):
    """Abstract base class for LLM providers."""

    def __init__(self, model: str | None = None) -> None:
        self.model = model or self.default_model

    @property
    @abstractmethod
    def default_model(self) -> str:
        pass

    @abstractmethod
    async def _call(self, prompt: str, system_prompt: str | None = None, max_tokens: int = 2000) -> str:
        pass

    async def parse_query(self, natural_language_query: str) -> dict[str, Any]:
        """Parse a natural language query into structured filters."""
        system = """You are a scholarship search query parser. Convert the user's natural language query into a structured JSON filter object.

Available filter fields:
- levels: list of academic levels (bachelor, master, phd, postdoc, short_course)
- fields: list of academic field tags (e.g. computer_science, data_science, medicine)
- countries_of_study: list of ISO-3166 alpha-2 country codes (e.g. DE, US, JP, GB)
- funding_type: one of (full, partial, tuition_only, stipend_only, travel)
- min_funding_usd: minimum funding amount in USD
- deadline_within_days: number of days until deadline
- gpa_min: minimum GPA requirement (4.0 scale)
- ielts_min: minimum IELTS score
- toefl_min: minimum TOEFL iBT score

Respond with ONLY a JSON object, no markdown, no explanation."""

        response = await self._call(natural_language_query, system_prompt=system)
        try:
            # Try to extract JSON from response
            json_str = response.strip()
            if json_str.startswith("```"):
                json_str = json_str.split("\n", 1)[1] if "\n" in json_str else json_str[3:]
                json_str = json_str.rsplit("```", 1)[0] if "```" in json_str else json_str
            return json.loads(json_str)
        except json.JSONDecodeError:
            logger.warning(f"Failed to parse LLM query response as JSON: {response[:200]}")
            return {"query": natural_language_query}

    async def check_eligibility(self, profile: dict, scholarship: dict) -> dict[str, Any]:
        """Check eligibility of a user profile against a scholarship."""
        system = """You are a scholarship eligibility checker. Given a user profile and a scholarship, determine eligibility.

Respond with a JSON object containing:
- eligible: boolean (true/false)
- score: float (0-100, how well the profile matches)
- missing_requirements: list of strings describing what the user lacks
- tips: list of strings with actionable advice
- reasoning: string explaining the assessment"""

        prompt = f"""User Profile:
{json.dumps(profile, indent=2)}

Scholarship:
{json.dumps(scholarship, indent=2)}

Is this user eligible for this scholarship?"""

        response = await self._call(prompt, system_prompt=system)
        try:
            json_str = response.strip()
            if json_str.startswith("```"):
                json_str = json_str.split("\n", 1)[1] if "\n" in json_str else json_str[3:]
                json_str = json_str.rsplit("```", 1)[0] if "```" in json_str else json_str
            return json.loads(json_str)
        except json.JSONDecodeError:
            return {"eligible": None, "score": 0, "missing_requirements": [], "tips": [], "reasoning": f"Failed to parse: {response[:200]}"}

    async def rank_results(self, profile: dict, scholarships: list[dict], query: str = "") -> list[dict]:
        """Rank scholarship results by fit for a user profile."""
        if not scholarships:
            return []

        system = """You are a scholarship ranking assistant. Given a user profile and a list of scholarships, rank them by relevance and fit.

Respond with ONLY a JSON array where each element has:
- id: the scholarship id
- fit_score: float (0-100)
- reason: brief explanation of why this scholarship fits or doesn't fit"""

        scholarships_brief = [
            {"id": s.get("id", "")[:16], "title": s.get("title", ""), "level": s.get("levels", ""),
             "funding": s.get("funding_type", ""), "country": s.get("countries_of_study", ""),
             "deadline": s.get("deadline", ""), "gpa": s.get("gpa_requirement", ""), "ielts": s.get("ielts_min", "")}
            for s in scholarships[:20]  # Limit to top 20
        ]

        prompt = f"""User Profile:
{json.dumps(profile, indent=2)}

Query: {query}

Scholarships to rank:
{json.dumps(scholarships_brief, indent=2)}

Rank these scholarships by fit for this user."""

        response = await self._call(prompt, system_prompt=system)
        try:
            json_str = response.strip()
            if json_str.startswith("```"):
                json_str = json_str.split("\n", 1)[1] if "\n" in json_str else json_str[3:]
                json_str = json_str.rsplit("```", 1)[0] if "```" in json_str else json_str
            rankings = json.loads(json_str)
            # Merge scores back into scholarships
            score_map = {r.get("id", ""): r.get("fit_score", 50) for r in rankings if isinstance(r, dict)}
            for s in scholarships:
                s["fit_score"] = score_map.get(s.get("id", "")[:16], 50)
            scholarships.sort(key=lambda x: x.get("fit_score", 0), reverse=True)
            return scholarships
        except json.JSONDecodeError:
            return scholarships

    async def summarize(self, scholarship: dict) -> str:
        """Generate a 3-sentence summary of a scholarship."""
        system = "You are a scholarship summarizer. Provide exactly 3 concise sentences describing this scholarship."
        prompt = f"""Summarize this scholarship in 3 sentences:
{json.dumps(scholarship, indent=2, default=str)}"""
        return await self._call(prompt, system_prompt=system, max_tokens=300)


class ClaudeProvider(LLMProvider):
    """Anthropic Claude LLM provider."""

    @property
    def default_model(self) -> str:
        return settings.claude_model

    async def _call(self, prompt: str, system_prompt: str | None = None, max_tokens: int = 2000) -> str:
        import anthropic
        client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)
        kwargs = {"model": self.model, "max_tokens": max_tokens, "messages": [{"role": "user", "content": prompt}]}
        if system_prompt:
            kwargs["system"] = system_prompt
        response = await client.messages.create(**kwargs)
        return response.content[0].text


class OpenAIProvider(LLMProvider):
    """OpenAI GPT provider."""

    @property
    def default_model(self) -> str:
        return settings.openai_model

    async def _call(self, prompt: str, system_prompt: str | None = None, max_tokens: int = 2000) -> str:
        from openai import AsyncOpenAI
        client = AsyncOpenAI(api_key=settings.openai_api_key)
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        response = await client.chat.completions.create(model=self.model, max_tokens=max_tokens, messages=messages)
        return response.choices[0].message.content or ""


class GeminiProvider(LLMProvider):
    """Google Gemini provider."""

    @property
    def default_model(self) -> str:
        return settings.gemini_model

    async def _call(self, prompt: str, system_prompt: str | None = None, max_tokens: int = 2000) -> str:
        import google.generativeai as genai
        genai.configure(api_key=settings.google_api_key)
        model = genai.GenerativeModel(self.model)
        full_prompt = f"{system_prompt}\n\n{prompt}" if system_prompt else prompt
        response = await model.generate_content_async(full_prompt)
        return response.text or ""


class OllamaProvider(LLMProvider):
    """Local Ollama provider (no API key required)."""

    @property
    def default_model(self) -> str:
        return settings.ollama_model

    async def _call(self, prompt: str, system_prompt: str | None = None, max_tokens: int = 2000) -> str:
        import ollama
        client = ollama.AsyncClient(host=settings.ollama_base_url)
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        response = await client.chat(model=self.model, messages=messages)
        return response["message"]["content"]


def get_provider(provider_name: str | None = None) -> LLMProvider:
    """Get the configured LLM provider."""
    name = provider_name or settings.llm_provider
    providers = {
        "claude": ClaudeProvider,
        "openai": OpenAIProvider,
        "gemini": GeminiProvider,
        "ollama": OllamaProvider,
    }
    provider_class = providers.get(name.lower())
    if provider_class is None:
        raise ValueError(f"Unknown LLM provider: {name}. Available: {list(providers.keys())}")
    return provider_class()
