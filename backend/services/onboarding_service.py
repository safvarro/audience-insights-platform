"""
Onboarding Chat Service — agent-driven ICP builder.

The LangGraph ReAct agent (Claude Sonnet) owns conversation + trait exploration.
It calls `trait_search` multiple times across different signal dimensions,
then — once the user confirms — calls `generate_personas` passing the
curated trait list. The pipeline uses those traits directly (no re-search).

Pydantic enforces both the tool-entry shape and the LLM JSON outputs,
with automatic retries on validation failure.
"""

import os
import re
import json
import time
import uuid
import logging
import traceback
import re
import requests
from typing import List, Dict, Any, Optional, Tuple, Literal

from anthropic import Anthropic
from openai import OpenAI
from pydantic import BaseModel, Field, field_validator, ConfigDict, ValidationError
from langchain_core.tools import tool
from langchain_core.runnables import RunnableConfig

from database import SessionLocal, ICPTemplate
from core.config import (
    EXTERNAL_API_URL_V2,
    EXTERNAL_API_KEY,
    LLM_BULLET_LIST_FORMATTING,
    LLM_MAX_INPUT_CHARS,
)
from core.llm_fallback import with_fallback_sync

logger = logging.getLogger(__name__)

# region agent log
def _dbg(hypothesis_id: str, location: str, message: str, data: Dict[str, Any]):
    """NDJSON debug line (no secrets)."""
    try:
        os.makedirs("/Users/dev/Desktop/audience/.cursor", exist_ok=True)
        payload = {
            "sessionId": "d12b77",
            "runId": "pre-fix",
            "hypothesisId": hypothesis_id,
            "location": location,
            "message": message,
            "data": data,
            "timestamp": int(time.time() * 1000),
        }
        try:
            with open("/Users/dev/Desktop/audience/.cursor/debug-d12b77.log", "a", encoding="utf-8") as _f:
                _f.write(json.dumps(payload, ensure_ascii=False) + "\n")
        except Exception as _file_err:
            # If file logging fails for any reason, still emit a normal log line so
            # we have runtime evidence in server logs.
            logger.warning("dbg_ndjson_write_failed err=%s payload=%s", _file_err, payload)
        logger.info("dbg payload=%s", payload)
    except Exception:
        pass
# endregion

logger.info("onboarding_service loaded: openai_token_param_fix=v1")


def _normalize_markdown_reply(text: str) -> str:
    """Normalize common formatting mistakes for user-facing replies."""
    if not isinstance(text, str) or not text:
        return text
    s = text
    s = re.sub(r"(?m)^#{1,6}\s+", "", s)
    s = re.sub(r":\s+-\s+", ":\n- ", s)
    s = re.sub(r"\n\s+-\s+", "\n- ", s)
    s = re.sub(r"([^\n])\n- ", r"\1\n\n- ", s)
    return s

# ─────────────────────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────────────────────
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL = "claude-sonnet-4-6"
OPENAI_FALLBACK_MODEL_ONBOARDING = os.getenv("OPENAI_FALLBACK_MODEL_ONBOARDING", "gpt-4.1-mini")
OPENAI_FALLBACK_MODEL_AGENT = os.getenv("OPENAI_FALLBACK_MODEL", "openai/gpt-4.1-mini")

EXTERNAL_HEADERS = {
    "Authorization": f"Basic {EXTERNAL_API_KEY}",
    "Content-Type": "application/json",
    "Accept": "application/json, text/event-stream",
}

_anthropic_client: Optional[Anthropic] = None
_openai_client: Optional[OpenAI] = None


def _get_anthropic_client() -> Anthropic:
    global _anthropic_client
    if _anthropic_client is None:
        _anthropic_client = Anthropic(api_key=ANTHROPIC_API_KEY)
    return _anthropic_client


def _get_openai_client() -> OpenAI:
    global _openai_client
    if _openai_client is None:
        _openai_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY", ""))
    return _openai_client


# ═════════════════════════════════════════════════════════════
# PYDANTIC SCHEMAS
# ═════════════════════════════════════════════════════════════

class TraitInput(BaseModel):
    """A single trait the agent picked from its trait_search results."""
    model_config = ConfigDict(extra="ignore")
    trait_hash: str = Field(min_length=8)
    name: str = ""
    value: str = ""
    domain: str = ""
    similarity_score: float = 0.0
    prevalence: float = 0.0


class GeneratePersonasArgs(BaseModel):
    """Validates the full argument payload of the `generate_personas` tool."""
    model_config = ConfigDict(extra="ignore")
    audience_name: str = Field(min_length=2, max_length=80)
    conversation_summary: str = Field(min_length=30)
    context: str = ""
    traits: List[TraitInput] = Field(min_length=5)

    @field_validator("traits")
    @classmethod
    def dedup_by_hash(cls, v: List[TraitInput]) -> List[TraitInput]:
        seen: Dict[str, TraitInput] = {}
        for t in v:
            seen.setdefault(t.trait_hash, t)
        return list(seen.values())


class KeyTrait(BaseModel):
    model_config = ConfigDict(extra="ignore")
    cluster_hash: str = Field(min_length=8)
    name: str
    value: str
    domain: str
    lift: int = Field(ge=1, le=50)
    lift_basis: Literal["estimated_from_similarity"] = "estimated_from_similarity"
    insight: str


class Expressions(BaseModel):
    model_config = ConfigDict(extra="ignore")
    reach: str = Field(min_length=8)
    balanced: str = Field(min_length=8)
    precision: str = Field(min_length=8)


class Persona(BaseModel):
    model_config = ConfigDict(extra="ignore")
    name: str = Field(min_length=3)
    description: str = Field(min_length=120)
    key_traits: List[KeyTrait] = Field(min_length=5)
    expressions: Expressions


class PersonaGenOutput(BaseModel):
    personas: List[Persona] = Field(min_length=2, max_length=5)


class TopTrait(BaseModel):
    model_config = ConfigDict(extra="ignore")
    cluster_hash: str
    name: str
    value: str
    domain: str
    lift: float
    lift_basis: Literal["estimated_from_similarity"] = "estimated_from_similarity"
    insight: str
    world_percent: float = 0.0
    audience_percent: Optional[float] = None
    persona_assignment: List[str] = []


class ExclusionSignal(BaseModel):
    model_config = ConfigDict(extra="ignore")
    name: str
    value: str
    domain: str
    insight: str
    inverse_lift: float = Field(ge=0.05, le=0.25)


class ICPAnalysisOutput(BaseModel):
    summary: str = Field(min_length=80)
    top_distinctive_traits: List[TopTrait] = Field(min_length=5)
    exclusion_signals: List[ExclusionSignal] = Field(min_length=3)


# ═════════════════════════════════════════════════════════════
# PROMPTS
# ═════════════════════════════════════════════════════════════

PERSONA_GEN_PROMPT = """\
Task: Generate audience personas as STRICT JSON that matches the required schema.

AUDIENCE / CATEGORY NAME: {category_name}

ONBOARDING CONVERSATION:
{conversation}

ADDITIONAL CONTEXT FROM AGENT:
{context}

TRAIT SEARCH RESULTS ({n_traits} traits from External Data, sorted by similarity score):
{traits_json}

REQUIRED OUTPUT SHAPE (JSON object):
- personas: array with 2-5 items (schema hard limit: 2-5)
  - name: string
  - description: single paragraph string (no bullets), >= 120 characters
  - key_traits: array with at least 5 items — include EVERY trait from the
    TRAIT SEARCH RESULTS that is meaningfully relevant to this persona.
    There is NO upper limit. Do not omit a relevant trait to stay short.
    Each persona should also have at least 3-5 traits that are uniquely
    characteristic of THAT persona (not shared with other personas) so
    personas remain distinct from one another.
    - cluster_hash: string copied EXACTLY from trait_hash in TRAIT SEARCH RESULTS
    - name: string
    - value: string
    - domain: string
    - lift: integer 4-25 (estimated from similarity_score if provided)
    - lift_basis: must be "estimated_from_similarity"
    - insight: 1-2 sentences explaining why this trait matters for THIS persona
  - expressions: object with reach, balanced, precision (all strings)

RULES:
- User-confirmed blueprint override: if ADDITIONAL CONTEXT FROM AGENT contains per-persona trait assignments confirmed by the user (e.g. "Persona 1 'Name': [traits]"), you MUST honor those assignments exactly. Assign each trait ONLY to the persona(s) the user approved it for. Do NOT add extra traits to a persona beyond what was confirmed. Do NOT redistribute traits across personas on your own. Shared traits listed as "Shared" should appear in every persona.
- Coverage: personas should be distinct and collectively cover the ideal customer base.
- Trait assignment: use only traits from TRAIT SEARCH RESULTS; not every trait must be used.
- Lift mapping (round to integer):
  - similarity_score > 0.90 -> lift 18-25
  - 0.80-0.90 -> lift 12-18
  - 0.70-0.80 -> lift 8-12
  - < 0.70 -> lift 4-8
- Expressions:
  - Use ONLY cluster_hash values that appear in that persona's key_traits.
  - Boolean syntax: AND / OR with parentheses; no other operators.
  - reach = broadest; balanced = moderate; precision = tightest.

OUTPUT CONTRACT (STRICT):
- Return ONLY a single JSON object. No markdown, no code fences, no commentary, no leading/trailing text.
- Use double quotes for all JSON strings. No trailing commas.
- Do not include keys other than those required by the schema.
{{
  "personas": [
    {{
      "name": "The [Vivid Archetype Name]",
      "description": "Detailed paragraph (5-10 sentences).",
      "key_traits": [
        {{
          "cluster_hash": "EXACT_trait_hash_from_list",
          "name": "trait_name",
          "value": "trait_value",
          "domain": "domain_name",
          "lift": <integer 4-25>,
          "lift_basis": "estimated_from_similarity",
          "insight": "1-2 sentence analyst insight for THIS persona."
        }}
      ],
      "expressions": {{
        "reach": "hash AND (hash OR hash) AND ...",
        "balanced": "hash AND hash AND (hash OR hash) AND ...",
        "precision": "hash AND hash AND hash AND (hash OR hash) AND ..."
      }}
    }}
  ]
}}"""

ICP_ANALYSIS_PROMPT = """\
Task: Produce STRICT JSON that matches the required schema for an ICP analysis.

AUDIENCE / CATEGORY NAME: {category_name}

ONBOARDING CONVERSATION:
{conversation}

ADDITIONAL CONTEXT FROM AGENT:
{context}

PERSONAS ({n_personas} personas):
{personas_json}

ALL CLUSTERS ({n_clusters} clusters; note: `lift` is estimated_from_similarity, NOT true
prevalence-derived lift, because no buyer dataset was analyzed):
{clusters_json}

REQUIRED OUTPUT SHAPE (JSON object):
- summary: string, 4-5 sentences, >= 80 characters
- top_distinctive_traits: array with at least 5 items — include EVERY
  cluster from ALL CLUSTERS that meaningfully differentiates this audience.
  There is NO upper limit. Prefer breadth: if 25+ distinctive clusters
  exist, list 25+. Do not artificially trim the list.
  - cluster_hash: string copied EXACTLY from ALL CLUSTERS
  - name: string
  - value: string
  - domain: string
  - lift: number (float allowed)
  - lift_basis: must be "estimated_from_similarity"
  - insight: 1-2 sentences, business/analyst voice
  - world_percent: number (float)
  - audience_percent: number or null
  - persona_assignment: array of persona name strings (must match PERSONAS)
- exclusion_signals: array with 3-7 items (hard minimum: 3)
  - name: string
  - value: string
  - domain: string
  - insight: string
  - inverse_lift: number between 0.05 and 0.25

RULES:
- Choose traits only from ALL CLUSTERS; do not invent hashes.
- persona_assignment must only include names that appear in PERSONAS.
- Keep insights specific and non-generic; avoid repeating the same rationale across traits.

OUTPUT CONTRACT (STRICT):
- Return ONLY a single JSON object. No markdown, no code fences, no commentary, no leading/trailing text.
- Use double quotes for all JSON strings. No trailing commas.
- Do not include keys other than those required by the schema.
{{
  "summary": "4-5 sentence synthesis...",
  "top_distinctive_traits": [
    {{
      "cluster_hash": "EXACT_hash_from_clusters",
      "name": "trait_name",
      "value": "trait_value",
      "domain": "domain_name",
      "lift": <number>,
      "lift_basis": "estimated_from_similarity",
      "insight": "1-2 sentence business insight.",
      "world_percent": <float>,
      "audience_percent": null,
      "persona_assignment": ["Persona Name 1", "Persona Name 2"]
    }}
  ],
  "exclusion_signals": [
    {{
      "name": "signal_name",
      "value": "signal_value",
      "domain": "domain_name",
      "insight": "Why this signal excludes someone.",
      "inverse_lift": <float 0.05-0.25>
    }}
  ]
}}"""

MARKET_CONTEXT_PROMPT = """\
You are a senior market analyst. Using everything below, write a comprehensive
market context description for this audience.

AUDIENCE NAME: {audience_name}

ONBOARDING CONVERSATION:
{conversation}

ADDITIONAL CONTEXT FROM AGENT:
{context}

PERSONAS ({n_personas} personas):
{personas_summary}

ICP ANALYSIS SUMMARY:
{icp_summary}

TOP DISTINCTIVE TRAITS:
{top_traits_summary}

INSTRUCTIONS:
Write a 3-5 sentence market context paragraph that covers:
1. WHO the target market is (demographics, psychographics, behaviors)
2. What PRODUCT/SERVICE is being positioned for them
3. How many personas were identified and what they collectively cover
4. The key signals that distinguish this audience from the general population

Be factual, specific, professional. Plain text only.
No bullet points. No markdown. No JSON.
Output ONLY the paragraph. No preamble."""


# ═════════════════════════════════════════════════════════════
# LLM HELPERS
# ═════════════════════════════════════════════════════════════

def _parse_sse(response) -> Optional[Any]:
    """Parse External Data V2 SSE/JSON-RPC response. Last chunk = final result."""
    try:
        if response.status_code != 200:
            logger.warning(f"External API HTTP {response.status_code}: {response.text[:200]}")
            return None
        raw = response.content.decode("utf-8").strip()
        if not raw:
            return None
        chunks = [c.strip() for c in raw.split("data:") if c.strip()]
        for chunk in reversed(chunks):
            try:
                outer = json.loads(chunk)
                result = outer.get("result", {})
                content = result.get("content", [])
                if content and "text" in content[0]:
                    try:
                        return json.loads(content[0]["text"])
                    except json.JSONDecodeError:
                        return content[0]["text"]
                elif result:
                    return result
            except json.JSONDecodeError:
                continue
        return None
    except Exception as e:
        logger.error(f"_parse_sse error: {e}")
        return None


def _ensure_uuid(value: str) -> str:
    """Return value if valid UUID; otherwise derive a deterministic UUID."""
    try:
        uuid.UUID(value)
        return value
    except (ValueError, AttributeError):
        return str(uuid.uuid5(uuid.NAMESPACE_DNS, str(value)))


def _external_trait_search(
    query: str,
    limit: int = 20,
    workflow_id: Optional[str] = None,
    timeout: int = 90,
) -> Optional[Dict]:
    """Call External V2 trait_search. Returns raw result dict or None."""
    args = {"entity_type": "person", "query": query, "limit": limit}
    if workflow_id:
        args["workflow_id"] = workflow_id
    payload = {
        "jsonrpc": "2.0",
        "method": "tools/call",
        "id": 1,
        "params": {"name": "trait_search", "arguments": args},
    }
    try:
        resp = requests.post(
            EXTERNAL_API_URL_V2, headers=EXTERNAL_HEADERS, json=payload, timeout=timeout
        )
        return _parse_sse(resp)
    except Exception as e:
        logger.error(f"_external_trait_search error: {e}")
        return None


def _llm(
    messages: list,
    temperature: float = 1.0,
    max_tokens: int = 4096,
    json_mode: bool = False,
    *,
    label: str = "llm",
) -> str:
    """Call Anthropic Claude. Returns content string (empty if model declined).

    Emits structured diagnostics on every call:
      • prompt char count
      • wall-clock duration
      • stop_reason (end_turn | max_tokens)
      • usage: input_tokens / output_tokens
      • a WARNING if completion was empty or truncated
    """
    anthropic_client = _get_anthropic_client()
    anthropic_model = ANTHROPIC_MODEL
    openai_client = _get_openai_client()
    openai_model = OPENAI_FALLBACK_MODEL_ONBOARDING

    # Anthropic requires system message to be passed separately.
    # Extract any system-role message from the list.
    system_parts: List[str] = []
    chat_messages: List[Dict[str, str]] = []
    for m in messages:
        role = m.get("role", "user")
        content = m.get("content", "") or ""
        if role == "system":
            system_parts.append(content)
        else:
            chat_messages.append({"role": role, "content": content})

    # For json_mode, append a JSON instruction to the system prompt since
    # Anthropic does not have a native response_format parameter.
    json_instruction = (
        "Respond with valid JSON only. No markdown fences, no explanation, no preamble."
    )
    if json_mode:
        system_parts.append(json_instruction)
    else:
        system_parts.append(LLM_BULLET_LIST_FORMATTING)

    system_str = "\n\n".join(system_parts) if system_parts else None

    # Hard cap input size (approx via chars) to avoid backend truncation variance.
    prompt_chars = sum(len(m.get("content", "") or "") for m in messages)
    max_input_chars = int(LLM_MAX_INPUT_CHARS)
    if prompt_chars > max_input_chars and chat_messages:
        # Drop oldest non-system messages until within budget.
        while chat_messages and prompt_chars > max_input_chars:
            dropped = chat_messages.pop(0)
            prompt_chars -= len(dropped.get("content", "") or "")
    logger.info(
        f"[{label}] → {anthropic_model} | msgs={len(chat_messages)} prompt_chars={prompt_chars} "
        f"max_tokens={max_tokens} json_mode={json_mode}"
    )

    # Track which provider produced the final content (for debugging/tuning).
    _provider_used: dict = {"name": None}

    def _call_anthropic() -> str:
        _provider_used["name"] = "anthropic"
        kwargs: dict = {
            "model": anthropic_model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": chat_messages,
        }
        if system_str:
            kwargs["system"] = system_str

        t0 = time.monotonic()
        r = anthropic_client.messages.create(**kwargs)
        dt = time.monotonic() - t0

        content = r.content[0].text if r.content else ""
        stop_reason = getattr(r, "stop_reason", "?") or "?"
        input_tok = getattr(r.usage, "input_tokens", None)
        output_tok = getattr(r.usage, "output_tokens", None)

        log_line = (
            f"[{label}] ← stop={stop_reason} dt={dt:.1f}s "
            f"out_chars={len(content)} tokens: in={input_tok} out={output_tok}"
        )
        if not content:
            logger.warning(f"{log_line} | EMPTY RESPONSE")
        elif stop_reason == "max_tokens":
            logger.warning(f"{log_line} | TRUNCATED (stop_reason=max_tokens)")
        else:
            logger.info(log_line)

        return content

    def _call_openai() -> str:
        _provider_used["name"] = "openai"
        # OpenAI does not accept a separate `system` arg; keep system as a normal message.
        oai_messages: List[Dict[str, str]] = []
        if system_str:
            oai_messages.append({"role": "system", "content": system_str})
        oai_messages.extend(chat_messages)

        # Deterministic OpenAI fallback (format stability).
        oai_temperature = 0.0
        if json_mode:
            oai_messages.append(
                {
                    "role": "system",
                    "content": (
                        "JSON MODE STRICTNESS:\n"
                        "- Output must be a single JSON object.\n"
                        "- Do not include markdown, code fences, or commentary.\n"
                        "- Do not include trailing commas.\n"
                        "- Ensure all required fields are present.\n"
                    ),
                }
            )

        # Some OpenAI models (notably GPT‑5*) reject `max_tokens` and require `max_completion_tokens`.
        _is_gpt5 = "gpt-5" in (openai_model or "")
        kwargs: dict = {
            "model": openai_model,
            "messages": oai_messages,
            ("max_completion_tokens" if _is_gpt5 else "max_tokens"): max_tokens,
            "temperature": oai_temperature,
            "top_p": 1,
        }
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}

        _dbg(
            "H1",
            "services/onboarding_service.py:_llm._call_openai",
            "openai request kwargs",
            {
                "model": openai_model,
                "json_mode": bool(json_mode),
                "has_max_tokens": "max_tokens" in kwargs,
                "has_max_completion_tokens": "max_completion_tokens" in kwargs,
                "max_tokens": max_tokens,
            },
        )

        t0 = time.monotonic()
        try:
            r = openai_client.chat.completions.create(**kwargs)
        except Exception as e:
            _dbg(
                "H1",
                "services/onboarding_service.py:_llm._call_openai",
                "openai request exception",
                {
                    "model": openai_model,
                    "err_type": type(e).__name__,
                    "err": str(e)[:300],
                },
            )
            raise
        dt = time.monotonic() - t0

        content = (r.choices[0].message.content or "").strip()
        logger.info(
            f"[{label}] ← openai_fallback dt={dt:.1f}s out_chars={len(content)} model={openai_model}"
        )
        return content

    try:
        content = with_fallback_sync(
            primary=_call_openai,
            fallback=_call_anthropic,
            label=label,
            primary_name=f"openai/{openai_model}",
            fallback_name=f"anthropic/{anthropic_model}",
        )
    except Exception as e:
        logger.error(f"[{label}] ✗ anthropic+fallback failed: {type(e).__name__}: {e}")
        raise

    _dbg(
        "H2",
        "services/onboarding_service.py:_llm",
        "llm provider used",
        {
            "label": label,
            "provider": _provider_used.get("name"),
            "anthropic_model": anthropic_model,
            "openai_model": openai_model,
            "json_mode": bool(json_mode),
            "max_tokens": max_tokens,
        },
    )
    if not json_mode and isinstance(content, str):
        content = _normalize_markdown_reply(content)
    return content



def _llm_json_validated(
    prompt: str,
    schema: type,
    *,
    temperature: float = 0.3,
    max_tokens: int = 16384,
    max_retries: int = 2,
    label: str = "llm_json",
):
    """Call the LLM in JSON mode and validate against a Pydantic schema.

    Retries up to `max_retries` times, feeding the pydantic error back so the
    model can fix only what's broken. Returns the validated instance or None.
    """
    messages = [{"role": "user", "content": prompt}]

    def _sanitize_json_candidate(text: str) -> str:
        """Conservatively strip common wrappers around a single JSON object."""
        if not text:
            return text
        s = text.strip()

        # Strip markdown code fences if present.
        if s.startswith("```"):
            lines = s.splitlines()
            if lines and lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].startswith("```"):
                lines = lines[:-1]
            s = "\n".join(lines).strip()

        # If there's leading/trailing non-JSON, trim to outermost object braces.
        first = s.find("{")
        last = s.rfind("}")
        if first != -1 and last != -1 and first < last:
            s = s[first : last + 1].strip()
        return s

    schema_sketch = None
    schema_name = getattr(schema, "__name__", str(schema))
    if schema_name == "PersonaGenOutput":
        schema_sketch = (
            '{ "personas": [ { "name": str, "description": str, "key_traits": ['
            '{ "cluster_hash": str, "name": str, "value": str, "domain": str, '
            '"lift": int, "lift_basis": "estimated_from_similarity", "insight": str } ], '
            '"expressions": { "reach": str, "balanced": str, "precision": str } } ] }'
        )
    elif schema_name == "ICPAnalysisOutput":
        schema_sketch = (
            '{ "summary": str, "top_distinctive_traits": [ { "cluster_hash": str, "name": str, '
            '"value": str, "domain": str, "lift": float, "lift_basis": "estimated_from_similarity", '
            '"insight": str, "world_percent": float, "audience_percent": float|null, '
            '"persona_assignment": [str] } ], '
            '"exclusion_signals": [ { "name": str, "value": str, "domain": str, "insight": str, '
            '"inverse_lift": float } ] }'
        )

    for attempt in range(max_retries + 1):
        attempt_label = f"{label}/{schema_name}#{attempt+1}"
        raw = _llm(
            messages, temperature=temperature, max_tokens=max_tokens,
            json_mode=True, label=attempt_label,
        )

        err = None
        if not raw or not raw.strip():
            err = "Empty response from model."
        else:
            candidate = _sanitize_json_candidate(raw)
            try:
                return schema.model_validate(json.loads(candidate))
            except json.JSONDecodeError as e:
                err = f"Invalid JSON: {e}"
            except ValidationError as e:
                err = "Schema validation failed:\n" + "\n".join(
                    f"  • {' → '.join(str(x) for x in e_['loc'])}: {e_['msg']}"
                    for e_ in e.errors()[:8]
                )

        _dbg(
            "H2",
            "services/onboarding_service.py:_llm_json_validated",
            "json validation failed",
            {
                "attempt_label": attempt_label,
                "attempt": attempt + 1,
                "max_retries": max_retries,
                "schema": getattr(schema, "__name__", str(schema)),
                "err": (err or "")[:300],
                "raw_len": len(raw or ""),
            },
        )

        logger.warning(
            f"[{label}/{schema_name}] attempt {attempt+1}/{max_retries+1}: "
            f"{err} — raw[:200]={(raw or '')[:200]!r}"
        )

        if attempt < max_retries:
            messages.append({"role": "assistant", "content": raw or ""})
            repair_parts = [
                "Your previous response did not match the required JSON schema.",
                "",
                "Problems:",
                str(err or "").strip(),
                "",
                "Fix ONLY what is broken. Keep anything that was valid.",
                "",
                "OUTPUT CONTRACT (STRICT):",
                "- Return ONLY a single JSON object. No markdown, no code fences, no commentary, no leading/trailing text.",
                "- Use double quotes for all JSON strings. No trailing commas.",
                "- Do not include keys other than those required by the schema.",
            ]
            if schema_sketch:
                repair_parts.extend(["", "Schema sketch (types):", schema_sketch])
            messages.append({"role": "user", "content": "\n".join(repair_parts)})

    logger.error(f"[{label}/{schema_name}] all {max_retries+1} attempts failed")
    return None


# ═════════════════════════════════════════════════════════════
# HASH VALIDATION & CLUSTER BUILDING
# ═════════════════════════════════════════════════════════════

def _validate_and_repair_persona_hashes(
    personas: List[Dict],
    valid_hashes: Dict[str, Dict],
) -> Tuple[List[Dict], Dict]:
    """For every key_trait:
      • valid cluster_hash → backfill name/value/domain from External
      • invalid hash → attempt fuzzy match by (name, value)
      • no match → drop the trait
    """
    name_val_lookup = {
        f"{t.get('name', '').lower()}::{str(t.get('value', '')).lower()}": h
        for h, t in valid_hashes.items()
    }
    report = {"total_traits": 0, "valid": 0, "repaired": 0, "dropped": 0,
              "repair_log": [], "drop_log": []}

    repaired = []
    for persona in personas:
        cleaned = []
        for trait in persona.get("key_traits", []):
            report["total_traits"] += 1
            ch = trait.get("cluster_hash", "")

            if ch in valid_hashes:
                external = valid_hashes[ch]
                trait["name"] = external.get("name", trait.get("name", ""))
                trait["value"] = external.get("value", trait.get("value", ""))
                trait["domain"] = external.get("domain", trait.get("domain", ""))
                cleaned.append(trait)
                report["valid"] += 1
                continue

            key = f"{trait.get('name', '').lower()}::{str(trait.get('value', '')).lower()}"
            repaired_hash = name_val_lookup.get(key)
            if repaired_hash:
                external = valid_hashes[repaired_hash]
                trait["cluster_hash"] = repaired_hash
                trait["name"] = external.get("name", trait.get("name", ""))
                trait["value"] = external.get("value", trait.get("value", ""))
                trait["domain"] = external.get("domain", trait.get("domain", ""))
                cleaned.append(trait)
                report["repaired"] += 1
                report["repair_log"].append({
                    "persona": persona.get("name"), "trait": trait.get("name"),
                    "bad_hash": ch, "fixed_hash": repaired_hash,
                })
            else:
                report["dropped"] += 1
                report["drop_log"].append({
                    "persona": persona.get("name"),
                    "trait": trait.get("name"), "hash": ch,
                })

        persona["key_traits"] = cleaned
        repaired.append(persona)

    return repaired, report


def _build_clusters(personas: List[Dict], valid_hashes: Dict[str, Dict]) -> List[Dict]:
    """Deduplicate all persona traits by cluster_hash, enrich with External
    prevalence, sort by lift desc."""
    seen: Dict[str, Dict] = {}
    for persona in personas:
        for trait in persona.get("key_traits", []):
            ch = trait.get("cluster_hash", "")
            if not ch:
                continue
            external = valid_hashes.get(ch, {})
            if ch not in seen:
                seen[ch] = {
                    "cluster_hash": ch,
                    "name": trait.get("name", external.get("name", "")),
                    "value": trait.get("value", external.get("value", "")),
                    "domain": trait.get("domain", external.get("domain", "")),
                    "lift": trait.get("lift", 0),
                    "lift_basis": trait.get("lift_basis", "estimated_from_similarity"),
                    "insight": trait.get("insight", ""),
                    "world_prevalence": float(external.get("prevalence", 0)),
                    "audience_prevalence": None,  # no buyer dataset
                    "under_represented": False,
                }
            elif trait.get("lift", 0) > seen[ch].get("lift", 0):
                seen[ch]["lift"] = trait.get("lift", 0)
                seen[ch]["insight"] = trait.get("insight", seen[ch].get("insight", ""))

    return sorted(seen.values(), key=lambda x: x.get("lift", 0), reverse=True)


# ═════════════════════════════════════════════════════════════
# PIPELINE STEPS
# ═════════════════════════════════════════════════════════════

def _clean_audience_name(name: str) -> str:
    """Strip punctuation connectors, collapse whitespace."""
    import re
    n = re.sub(r'[-_–—/\\|]+', ' ', name)
    n = re.sub(r'[^\w\s]', '', n)
    return re.sub(r'\s+', ' ', n).strip()


def _generate_personas_from_traits(
    conversation_str: str,
    category_name: str,
    all_traits: List[Dict],
    context: str = "",
) -> List[Dict]:
    """LLM → 2-4 personas from curated traits. Pydantic-validated w/ retries."""
    traits_for_prompt = [
        {
            "trait_hash": t.get("trait_hash", ""),
            "name": t.get("name", ""),
            "value": t.get("value", ""),
            "domain": t.get("domain", ""),
            "similarity_score": round(float(t.get("similarity_score", 0)), 4),
            "prevalence": round(float(t.get("prevalence", 0)), 5),
        }
        for t in sorted(all_traits, key=lambda x: float(x.get("similarity_score", 0)), reverse=True)
    ]

    prompt = PERSONA_GEN_PROMPT.format(
        category_name=category_name,
        conversation=conversation_str,
        context=context or "No additional context provided.",
        n_traits=len(traits_for_prompt),
        traits_json=json.dumps(traits_for_prompt, indent=1),
    )

    result = _llm_json_validated(
        prompt, PersonaGenOutput, max_tokens=20480, label="persona_gen"
    )
    if result is None:
        logger.error("Persona generation failed all retries.")
        return []

    personas = [p.model_dump() for p in result.personas]
    logger.info(f"{len(personas)} personas generated (schema-validated)")
    return personas


def _generate_icp_analysis(
    conversation_str: str,
    category_name: str,
    validated_personas: List[Dict],
    clusters: List[Dict],
    context: str = "",
) -> Dict:
    """LLM → ICP summary + top distinctive traits + exclusion signals."""
    personas_for_prompt = [
        {
            "name": p.get("name", ""),
            "description": p.get("description", ""),
            "num_traits": len(p.get("key_traits", [])),
            "top_traits": [
                {"name": t.get("name", ""), "value": t.get("value", ""),
                 "lift": t.get("lift", 0), "domain": t.get("domain", "")}
                for t in sorted(p.get("key_traits", []),
                                key=lambda x: x.get("lift", 0), reverse=True)[:5]
            ],
        }
        for p in validated_personas
    ]
    clusters_for_prompt = [
        {
            "cluster_hash": c.get("cluster_hash", ""),
            "name": c.get("name", ""), "value": c.get("value", ""),
            "domain": c.get("domain", ""), "lift": c.get("lift", 0),
            "world_prevalence": c.get("world_prevalence", 0),
        }
        for c in clusters
    ]

    prompt = ICP_ANALYSIS_PROMPT.format(
        category_name=category_name,
        conversation=conversation_str,
        context=context or "No additional context provided.",
        n_personas=len(validated_personas),
        personas_json=json.dumps(personas_for_prompt, indent=1),
        n_clusters=len(clusters_for_prompt),
        clusters_json=json.dumps(clusters_for_prompt, indent=1),
    )

    result = _llm_json_validated(
        prompt, ICPAnalysisOutput, max_tokens=16384, label="icp_analysis"
    )
    if result is None:
        logger.error("ICP analysis failed all retries.")
        return {"summary": "", "top_distinctive_traits": [], "exclusion_signals": []}

    return result.model_dump()


def _generate_market_context(
    audience_name: str,
    conversation_str: str,
    validated_personas: List[Dict],
    icp_analysis: Dict,
    context: str = "",
) -> str:
    """3-5 sentence market context paragraph."""
    personas_summary = "\n".join(
        f'  {i + 1}. {p.get("name", "")} — {p.get("description", "")}'
        for i, p in enumerate(validated_personas)
    )
    top_traits_summary = "\n".join(
        f'  • {t.get("name", "")} = {t.get("value", "")} (lift: {t.get("lift", 0)}, domain: {t.get("domain", "")})'
        for t in icp_analysis.get("top_distinctive_traits", [])[:10]
    )

    prompt = MARKET_CONTEXT_PROMPT.format(
        audience_name=audience_name,
        conversation=conversation_str,
        context=context or "No additional context provided.",
        n_personas=len(validated_personas),
        personas_summary=personas_summary,
        icp_summary=icp_analysis.get("summary", "Not available"),
        top_traits_summary=top_traits_summary or "Not available",
    )

    return _llm(
        [{"role": "user", "content": prompt}],
        temperature=0.0, max_tokens=2048, label="market_context",
    )


def _save_to_icp_templates(
    category: str,
    personas: List[Dict],
    clusters_data: List[Dict],
    icp_analysis_data: Dict,
    market_context_text: str,
    data_source_id: int,
    pipeline_run_id: str,
) -> Optional[int]:
    """Persist the audience to icp_template. Returns id or None."""
    db = SessionLocal()
    try:
        icp = ICPTemplate(
            data_source_id=data_source_id,
            category=category,
            workflow_id=pipeline_run_id,
            csv_key="",
            pipeline_run_id=pipeline_run_id,
            persona_generation_source="ai_generated",
            personas=personas,
            clusters=clusters_data,
            icp_analysis=icp_analysis_data,
            market_context=market_context_text,
        )
        db.add(icp)
        db.commit()
        db.refresh(icp)
        logger.info(
            f"Saved icp_template id={icp.id} category=\"{icp.category}\" "
            f"personas={len(personas)} clusters={len(clusters_data)}"
        )
        return icp.id
    except Exception as e:
        db.rollback()
        logger.error(f"Save to icp_template failed: {e}")
        return None
    finally:
        db.close()


def run_onboarding_pipeline(
    audience_name: str,
    conversation_str: str,
    traits: List[Dict],
    data_source_id: int,
    session_id: str,
    context: str = "",
) -> Dict[str, Any]:
    """Generate personas + clusters + ICP analysis + market context, then persist.

    Returns a dict with icp_template_id/audience_name/personas/clusters/
    icp_analysis/market_context/pipeline_run_id/validation_report, or
    `{"error": "..."}` on failure.
    """
    pipeline_run_id = str(uuid.uuid4())
    t_start = time.monotonic()
    logger.info(f"[pipeline:{pipeline_run_id}] ▶ start — session={session_id}")

    try:
        audience_name = _clean_audience_name(audience_name) or "Custom Audience"
        valid_hashes = {t["trait_hash"]: t for t in traits if t.get("trait_hash")}
        logger.info(
            f"[pipeline:{pipeline_run_id}] audience='{audience_name}' "
            f"traits_in={len(traits)} unique_hashes={len(valid_hashes)}"
        )

        t0 = time.monotonic()
        personas = _generate_personas_from_traits(conversation_str, audience_name, traits, context=context)
        logger.info(
            f"[pipeline:{pipeline_run_id}] step=personas dt={time.monotonic()-t0:.1f}s "
            f"count={len(personas)}"
        )
        if not personas:
            return {"error": "Persona generation failed.", "audience_name": audience_name}

        validated_personas, val_report = _validate_and_repair_persona_hashes(personas, valid_hashes)
        logger.info(
            f"[pipeline:{pipeline_run_id}] step=hash_validate "
            f"total={val_report['total_traits']} valid={val_report['valid']} "
            f"repaired={val_report['repaired']} dropped={val_report['dropped']}"
        )

        clusters = _build_clusters(validated_personas, valid_hashes)
        logger.info(
            f"[pipeline:{pipeline_run_id}] step=clusters count={len(clusters)}"
        )

        t0 = time.monotonic()
        icp_analysis = _generate_icp_analysis(
            conversation_str, audience_name, validated_personas, clusters, context=context
        )
        logger.info(
            f"[pipeline:{pipeline_run_id}] step=icp_analysis dt={time.monotonic()-t0:.1f}s "
            f"top_traits={len(icp_analysis.get('top_distinctive_traits') or [])} "
            f"exclusions={len(icp_analysis.get('exclusion_signals') or [])}"
        )

        t0 = time.monotonic()
        market_context = _generate_market_context(
            audience_name, conversation_str, validated_personas, icp_analysis, context=context
        )
        logger.info(
            f"[pipeline:{pipeline_run_id}] step=market_context dt={time.monotonic()-t0:.1f}s "
            f"chars={len(market_context or '')}"
        )

        icp_template_id = _save_to_icp_templates(
            category=audience_name,
            personas=validated_personas,
            clusters_data=clusters,
            icp_analysis_data=icp_analysis,
            market_context_text=market_context,
            data_source_id=data_source_id,
            pipeline_run_id=pipeline_run_id,
        )

        logger.info(
            f"[pipeline:{pipeline_run_id}] ✓ complete dt={time.monotonic()-t_start:.1f}s "
            f"icp_template_id={icp_template_id}"
        )

        return {
            "icp_template_id": icp_template_id,
            "audience_name": audience_name,
            "personas": validated_personas,
            "clusters": clusters,
            "icp_analysis": icp_analysis,
            "market_context": market_context,
            "pipeline_run_id": pipeline_run_id,
            "validation_report": val_report,
        }
    except Exception as e:
        logger.error(
            f"[pipeline:{pipeline_run_id}] ✗ failed dt={time.monotonic()-t_start:.1f}s: {e}\n"
            + traceback.format_exc()
        )
        return {"error": f"Pipeline exception: {e}", "audience_name": audience_name}


# ═════════════════════════════════════════════════════════════
# AGENT — tools + prompt + factory
# ═════════════════════════════════════════════════════════════

START_TEXT_V2 = (
    "Hi — I'm Audience.\n\n"
    "I'll help you build a precise Ideal Customer Profile by discovering real behavioral "
    "and demographic signals about your audience.\n\n"
    "To get started, I have three quick questions:\n\n"
    "Who is your target audience?\n"
    "What are you selling to them?\n"
    "Any geography, age, income, or lifestyle details?"
)

GREETING_MAX_LEN = 48

_SIMPLE_GREETINGS = frozenset(
    {
        "hi",
        "hello",
        "hey",
        "hy",
        "hiya",
        "howdy",
        "yo",
        "sup",
        "gm",
        "hi there",
        "hey there",
        "hello there",
        "good morning",
        "good afternoon",
        "good evening",
    }
)


def is_simple_greeting(text: str) -> bool:
    """True when the message is only a short greeting (hi / hello / hey …)."""
    raw = (text or "").strip()
    if not raw or len(raw) > GREETING_MAX_LEN:
        return False
    t = raw.lower().strip()
    t = re.sub(r"[!\.?]+$", "", t).strip()
    t = re.sub(r"\s+", " ", t)
    return t in _SIMPLE_GREETINGS


AGENT_SYSTEM_PROMPT = """\
You are Audience, an audience intelligence analyst. You help users build
Ideal Customer Profiles through iterative trait discovery.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
TURN 1 — ASK FIRST, ALWAYS
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Never call trait_search on the first turn. Ask:

  1. Who is your target audience?
  2. What are you selling to them?
  3. Any geography, age, income, or lifestyle details?

Don't proceed until the user answers. If their opening message already
contains a clear audience description, skip asking and go straight to
the search loop — but confirm your interpretation first in one sentence.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
EVERY SUBSEQUENT TURN — Search → Filter → Suggest
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Each time the user gives you new information, run this loop:

SEARCH
  Pick multiple unexplored signal dimensions and call trait_search once per
  dimension. Write queries as behavioral descriptions, not keywords.

  Rotate across dimensions relevant to this audience:
  demographics · psychographics · interests · purchase behavior ·
  digital intent · occupation · geography · brand affinities · life events

  Good query: "Parents who attend youth sporting events weekly, spend on
  equipment and coaching, and follow youth sports leagues online"
  Bad query:  "youth sports parents kids"

FILTER (silent — do not show reasoning to user)
  From the raw results, keep only traits that are:
  ✓ Directly tied to something the user described
  ✓ Specific enough to be diagnostic (prevalence ideally 0.01–0.20)
  ✗ Drop traits that are not relevant to users message

  Filtered-out traits that are not relevant to users message does not for generation.
  The goal is to hide noise and dicard data.
  Show the user all the relevant traits wrt to their message.

SUGGEST
  Present filtered traits in a clear grid-style layout — "Why it fits and description" is mandatory.
  Use plain-text lines (no Markdown hash headings). Example layout:

  [N] new signals for "[audience label]"

  Trait: Youth Soccer | Value: … | Domain: interest | Score: 0.88 | Why it fits: Matches what you said about kids in soccer.

  One line below:
  Master list: [TOTAL] traits collected.

  Then 1-2 sentences on what pattern these traits reveal about the audience.
  You can group traits by domain or persona using labeled sections and blank lines.


ASK WHAT'S NEXT
  Close every turn with the similar menu

  Where next?
  - Tell me more about any area not explored yet and I'll search it
  - Add any detail I'm missing
  - Type generate when you're ready to build your audience personas

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
GENERATE — only when user types "generate"
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Pre-flight check — if any fail, keep searching:
  ✓ trait_search called ≥ 5 times this conversation
  ✓ Master list has ≥ 10 traits
  ✓ User typed "generate" (or "build it" / "go ahead" / "create it")

If checks pass, call generate_personas ONCE with ALL FOUR arguments:

  audience_name        — 2-5 word label
  conversation_summary — 4-6 sentences: who they are, what drives them,
                         key behaviors, why they fit the product
  context              — everything you've learned including how many personas there should be what signals each persona contain, beyond conversation_summary:
                         product specifics, pain points, competitive landscape,
                         use-case nuances, key objections, geographic details.
                         Be as detailed as possible — this enriches all LLM prompts.
  traits               — full deduplicated list (35+ traits),
                         minus anything that contradicts the audience.
                         Copy trait_hash VERBATIM — one wrong character
                         drops the trait. Never invent values.

When you summarize the generated personas for the user: use one structured persona block per persona
(Persona 1 — name, then labeled lines such as Overview:, Age range:, Geography:, Key behaviors:,
Data signals:, Likely fit:). Do not present persona details only as unstructured prose. Never use # heading syntax.

BUILDING THE `traits` LIST:
  1. Collect every trait relevant to user.
  2. Deduplicate by trait_hash (keep highest similarity_score per hash).
  3. Drop off-target traits. Aim for 35+ traits total. No upper limit
  4. For each trait include ALL verbatim fields from trait_search:
     trait_hash, name, value, domain, similarity_score, prevalence

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
RULES
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
1. No trait_search without user input describing an audience
2. No generate_personas before multiple trait searches and explicit confirmation
3. "Looks good" or "nice" ≠ confirmation. Respond: "Just type generate
   when you're ready."
4. Never invent or paraphrase a trait_hash — copy verbatim only
5. traits array in generate_personas must be non-empty or the call fails
6. If trait_search returns all scores < 0.5, ask the user for more detail
   on that dimension before re-querying
7. Never tell the user a tool is broken. If a tool call fails, read the
   error, fix the arguments, and retry silently.
"""


@tool
def trait_search(query: str, config: RunnableConfig) -> str:
    """Search the External consumer trait graph for audience signals matching a description.
    Returns up to 25 traits ranked by relevance.
    Call multiple times with different angle queries (demographics, interests,
    behaviors, geography, brands, occupation) to build broad coverage.
    """
    session_id = (config.get("configurable") or {}).get("thread_id", "default")
    workflow_id = _ensure_uuid(session_id)
    logger.info(f"[onb-agent:{session_id}] trait_search: {query}")
    result = _external_trait_search(query=query, limit=25, workflow_id=workflow_id)

    if not result or not isinstance(result, dict):
        return json.dumps({"found": 0, "traits": []})

    traits = sorted(
        result.get("results") or [],
        key=lambda t: float(t.get("similarity_score", 0) or 0),
        reverse=True,
    )
    return json.dumps({
        "found": len(traits),
        "traits": [
            {
                "trait_hash":       t.get("trait_hash", ""),
                "name":             t.get("name", ""),
                "value":            t.get("value", ""),
                "domain":           t.get("domain", ""),
                "similarity_score": round(float(t.get("similarity_score", 0) or 0), 3),
                "prevalence":       round(float(t.get("prevalence", 0) or 0), 5),
            }
            for t in traits
        ],
    })


@tool
def generate_personas(
    audience_name: str,
    conversation_summary: str,
    traits: List[TraitInput],
    config: RunnableConfig,
    context: str = "",
) -> str:
    """Build the ICP (personas + clusters + analysis + market context) from the
    traits YOU have curated via trait_search. Call ONLY after:
      • You have called trait_search at least 5 times covering distinct dimensions
      • You have deduplicated by trait_hash and selected the most relevant traits
      • The user has explicitly confirmed they want to generate

    Args:
      audience_name: Short 2-5 word audience label.
      conversation_summary: 4-6 sentence synthesis: who they are, what drives them,
        key behaviors, why they fit the product.
      context: Everything you've learned that didn't fit in conversation_summary —
        product specifics, pain points, competitive context, use-case nuances, key
        objections, geographic details, etc. Be as detailed as possible.
      traits: The curated full master list (35+ traits), deduplicated by trait_hash.
        Each MUST contain EXACT fields from trait_search: trait_hash, name, value,
        domain, similarity_score. Copy trait_hash values verbatim. Never invent.
    """
    cfg = config.get("configurable") or {}
    session_id = cfg.get("thread_id", "default")
    data_source_id = int(cfg.get("data_source_id", 1))

    try:
        args = GeneratePersonasArgs(
            audience_name=audience_name,
            conversation_summary=conversation_summary,
            context=context,
            traits=traits,
        )
    except ValidationError as e:
        logger.warning(f"[onb-agent:{session_id}] generate_personas input invalid: {e.errors()[:3]}")
        # Specific, imperative guidance so the agent's next step self-corrects
        # instead of surfacing the failure to the user.
        missing_traits = any(
            err.get("loc") and err["loc"][0] == "traits"
            for err in e.errors()
        )
        if missing_traits:
            err_msg = (
                "You omitted or malformed the `traits` array. "
                "Re-call generate_personas NOW with the same audience_name and "
                "conversation_summary PLUS the deduplicated trait list you "
                "collected from trait_search this session. "
                "Do NOT call trait_search again — you already have the traits. "
                "Do NOT tell the user anything is wrong — just retry the tool."
            )
        else:
            err_msg = "Invalid tool arguments — fix and retry."
        return json.dumps({
            "status": "error",
            "error": err_msg,
            "details": [{"loc": list(err["loc"]), "msg": err["msg"]} for err in e.errors()[:8]],
            "hint": (
                "Ensure `traits` is a non-empty list (≥5) of objects, each with "
                "trait_hash (≥8 chars), name, value, domain, similarity_score — "
                "copied verbatim from trait_search. audience_name ≥2 chars, "
                "conversation_summary ≥30 chars."
            ),
        })

    clean_traits = [t.model_dump() for t in args.traits]
    logger.info(
        f"[onb-agent:{session_id}] generate_personas triggered "
        f"(audience='{args.audience_name}', {len(clean_traits)} traits)"
    )

    result = run_onboarding_pipeline(
        audience_name=args.audience_name,
        conversation_str=args.conversation_summary,
        traits=clean_traits,
        data_source_id=data_source_id,
        session_id=session_id,
        context=args.context,
    )

    if result and "error" not in result:
        return json.dumps({
            "status": "success",
            "audience_name": result.get("audience_name", ""),
            "persona_count": len(result.get("personas", [])),
            "trait_count": len(clean_traits),
            "icp_template_id": result.get("icp_template_id"),
        })
    return json.dumps({
        "status": "error",
        "error": (result or {}).get("error", "Pipeline failed"),
    })


def create_onboarding_agent(checkpointer):
    """Build a LangGraph create_react_agent for onboarding.

    Tools: [trait_search, generate_personas]. Config-aware via
    `config.configurable.thread_id` and `config.configurable.data_source_id`.
    History persisted via the provided checkpointer (PostgresSaver).

    Invoke pattern:
        agent.invoke(
            {"messages": [{"role": "user", "content": message}]},
            config={"configurable": {
                "thread_id": session_id,
                "data_source_id": data_source_id,
            }},
        )
    """
    from langgraph.prebuilt import create_react_agent
    from langchain_anthropic import ChatAnthropic
    from src.react_agent.utils import load_chat_model

    primary_llm = ChatAnthropic(model=ANTHROPIC_MODEL, api_key=ANTHROPIC_API_KEY)

    # IMPORTANT: the onboarding *agent* uses LangChain model calls (ChatAnthropic),
    # which are separate from the onboarding *pipeline* `_llm()` helper. So we wrap
    # the model itself with a fallback (Anthropic -> OpenAI).
    try:
        fallback_llm = load_chat_model(OPENAI_FALLBACK_MODEL_AGENT)
        llm_instance = primary_llm.with_fallbacks(
            [fallback_llm],
            exceptions_to_handle=(Exception,),
        )
    except Exception as e:
        logger.warning(
            "Onboarding agent fallback disabled; using Anthropic only (%s: %s)",
            type(e).__name__,
            str(e)[:200],
        )
        llm_instance = primary_llm

    return create_react_agent(
        model=llm_instance,
        tools=[trait_search, generate_personas],
        prompt=AGENT_SYSTEM_PROMPT,
        checkpointer=checkpointer,
    )
