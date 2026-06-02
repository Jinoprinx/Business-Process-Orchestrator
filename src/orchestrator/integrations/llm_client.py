"""Provider-agnostic LLM client for structured text data extraction and cost metrics."""

from __future__ import annotations

import json
from typing import Any, Optional
from pydantic import BaseModel, SecretStr
from tenacity import retry, stop_after_attempt, wait_exponential

from orchestrator.config import Settings, get_settings
from orchestrator.logging import get_logger

logger = get_logger(__name__)


class TokenUsage(BaseModel):
    """Logs token consumption and API pricing costs."""
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0
    cost_usd: float = 0.0


class LLMResponse(BaseModel):
    """Container for text response and telemetry usage metadata."""
    content: str
    usage: TokenUsage


class LLMClient:
    """Handles communication with OpenAI and Anthropic APIs with fallback routing."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()
        self.is_demo = self.settings.is_demo

    @retry(
        reraise=True,
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10)
    )
    async def extract_structured_json(
        self,
        prompt: str,
        system_instruction: str,
        response_schema: dict[str, Any],
        agent_name: str = "extractor"
    ) -> LLMResponse:
        """Call LLM API to extract structured JSON data. Automatically handles fallback and demo modes."""
        logger.info("llm_call_initiated", agent=agent_name, provider=self.settings.llm_primary_provider.value)
        
        # 1. Demo Mode: Return simulated extracted data immediately
        if self.is_demo:
            return self._get_mocked_response(prompt)

        primary = self.settings.llm_primary_provider
        
        try:
            if primary == "openai":
                return await self._call_openai(prompt, system_instruction, response_schema)
            else:
                return await self._call_anthropic(prompt, system_instruction, response_schema)
        except Exception as e:
            logger.warning("primary_llm_failed_initiating_fallback", error=str(e), provider=primary.value)
            
            fallback = self.settings.llm_fallback_provider
            try:
                if fallback == "openai":
                    return await self._call_openai(prompt, system_instruction, response_schema)
                else:
                    return await self._call_anthropic(prompt, system_instruction, response_schema)
            except Exception as fe:
                logger.error("fallback_llm_failed_throwing_exception", error=str(fe))
                raise RuntimeError(f"All configured LLM providers failed: {fe}") from fe

    async def _call_openai(
        self,
        prompt: str,
        system_instruction: str,
        response_schema: dict[str, Any]
    ) -> LLMResponse:
        """Make a structured output call to OpenAI (gpt-4o-mini)."""
        import openai
        
        api_key = self.settings.openai_api_key.get_secret_value()
        if not api_key:
            raise ValueError("OpenAI API key missing in settings")

        client = openai.AsyncOpenAI(api_key=api_key)
        
        model_name = "gpt-4o-mini"
        response = await client.chat.completions.create(
            model=model_name,
            messages=[
                {"role": "system", "content": system_instruction},
                {"role": "user", "content": prompt}
            ],
            response_format={"type": "json_object"},
            temperature=0.0
        )
        
        content = response.choices[0].message.content or "{}"
        
        # Estimate token usage and cost
        input_tokens = response.usage.prompt_tokens if response.usage else 1200
        output_tokens = response.usage.completion_tokens if response.usage else 300
        
        # gpt-4o-mini pricing: $0.150 per M input, $0.600 per M output
        input_cost = (input_tokens / 1_000_000) * 0.15
        output_cost = (output_tokens / 1_000_000) * 0.60
        total_cost = input_cost + output_cost
        
        usage = TokenUsage(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=input_tokens + output_tokens,
            cost_usd=round(total_cost, 6)
        )
        
        return LLMResponse(content=content, usage=usage)

    async def _call_anthropic(
        self,
        prompt: str,
        system_instruction: str,
        response_schema: dict[str, Any]
    ) -> LLMResponse:
        """Make a structured output call to Anthropic Claude."""
        import anthropic
        
        api_key = self.settings.anthropic_api_key.get_secret_value()
        if not api_key:
            raise ValueError("Anthropic API key missing in settings")
            
        client = anthropic.AsyncAnthropic(api_key=api_key)
        
        # claude-3-5-haiku for cheap extraction
        model_name = "claude-3-5-haiku-20241022"
        
        # Force JSON response instructions in prompt
        system_prompt = system_instruction + "\nReturn response ONLY as a valid JSON object matching the requested schema."
        
        response = await client.messages.create(
            model=model_name,
            max_tokens=1000,
            temperature=0.0,
            system=system_prompt,
            messages=[
                {"role": "user", "content": prompt}
            ]
        )
        
        content = response.content[0].text
        
        input_tokens = response.usage.input_tokens
        output_tokens = response.usage.output_tokens
        
        # claude-3-5-haiku pricing: $0.80 per M input, $4.00 per M output
        input_cost = (input_tokens / 1_000_000) * 0.80
        output_cost = (output_tokens / 1_000_000) * 4.00
        total_cost = input_cost + output_cost
        
        usage = TokenUsage(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=input_tokens + output_tokens,
            cost_usd=round(total_cost, 6)
        )
        
        return LLMResponse(content=content, usage=usage)

    def _get_mocked_response(self, prompt: str) -> LLMResponse:
        """Simulates high-fidelity mock extraction responses for recruiters."""
        import asyncio
        
        # Parse vendor details to generate realistic mocks
        vendor = "Unknown Vendor"
        amount = 450.00
        tax = 45.00
        date = "2026-06-01"
        
        # Fuzzy checks from prompt to adapt response
        prompt_lower = prompt.lower()
        if "acme" in prompt_lower:
            vendor = "Acme Corp"
            amount = 150.00
            tax = 15.00
            date = "2026-05-15"
        elif "apex" in prompt_lower:
            vendor = "Apex Global"
            amount = 1250.00
            tax = 125.00
            date = "2026-05-20"
        elif "cyber" in prompt_lower:
            vendor = "Cyber Systems"
            amount = 89.99
            tax = 9.00
            date = "2026-05-28"

        mock_json = {
            "vendor_name": vendor,
            "invoice_date": date,
            "total_amount": amount,
            "tax_amount": tax
        }
        
        # Simulate gpt-4o-mini pricing: $0.150 per M input, $0.600 per M output
        input_tokens = 1150
        output_tokens = 280
        input_cost = (input_tokens / 1_000_000) * 0.15
        output_cost = (output_tokens / 1_000_000) * 0.60
        
        usage = TokenUsage(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=input_tokens + output_tokens,
            cost_usd=round(input_cost + output_cost, 6)
        )
        
        return LLMResponse(content=json.dumps(mock_json), usage=usage)
