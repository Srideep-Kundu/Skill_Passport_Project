"""Configurable external aptitude question provider adapters.

Every external provider is disabled by default unless explicitly enabled through
settings. Circuit breakers, timeouts, exponential backoff, and license metadata
protect the question bank pipeline from provider outages or unverified content.
"""

from __future__ import annotations

import asyncio
import html
import logging
import random
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.aptitude import QuestionSource
from app.services.aptitude_difficulty import screen_external_question
from app.services.aptitude_generators import GeneratedQuestion, generate_batch

logger = logging.getLogger(__name__)

CIRCUIT_FAILURE_THRESHOLD = 3
CIRCUIT_COOLDOWN_MINUTES = 15


@dataclass(frozen=True)
class ProviderResult:
    source_slug: str
    questions: list[GeneratedQuestion]
    errors: list[str]
    skipped_reason: str | None = None


def _is_circuit_open(source: QuestionSource) -> bool:
    if source.circuit_open_until is None:
        return False
    now = datetime.now(UTC)
    open_until = source.circuit_open_until
    if open_until.tzinfo is None:
        open_until = open_until.replace(tzinfo=UTC)
    return open_until > now


async def _record_success(session: AsyncSession, source: QuestionSource) -> None:
    source.consecutive_failures = 0
    source.circuit_open_until = None
    source.last_synced_at = datetime.now(UTC)
    await session.flush()


async def _record_failure(session: AsyncSession, source: QuestionSource) -> None:
    source.consecutive_failures += 1
    if source.consecutive_failures >= CIRCUIT_FAILURE_THRESHOLD:
        source.circuit_open_until = datetime.now(UTC) + timedelta(minutes=CIRCUIT_COOLDOWN_MINUTES)
    await session.flush()


async def _fetch_json_with_retry(
    url: str,
    *,
    params: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    timeout_s: int = 12,
    attempts: int = 3,
) -> Any:
    last_exc: Exception | None = None
    for idx in range(attempts):
        try:
            async with httpx.AsyncClient(timeout=timeout_s) as client:
                resp = await client.get(url, params=params, headers=headers)
                if resp.status_code == 429 or resp.status_code >= 500:
                    raise httpx.HTTPStatusError(
                        f"Retryable status {resp.status_code}",
                        request=resp.request,
                        response=resp,
                    )
                resp.raise_for_status()
                return resp.json()
        except (httpx.HTTPError, ValueError) as exc:
            last_exc = exc
            if idx < attempts - 1:
                await asyncio.sleep(0.5 * (2**idx))
    if last_exc is not None:
        raise last_exc
    raise RuntimeError("Provider request failed without response")


async def sync_aptitude_api(session: AsyncSession, limit: int = 10) -> ProviderResult:
    settings = get_settings()
    source = await session.scalar(select(QuestionSource).where(QuestionSource.slug == "aptitude-api"))
    if not settings.aptitude_provider_aptitude_api_enabled or source is None or not source.is_enabled:
        return ProviderResult("aptitude-api", [], [], skipped_reason="disabled")
    if _is_circuit_open(source):
        return ProviderResult("aptitude-api", [], [], skipped_reason="circuit_open")

    endpoint_topic_map = [
        ("/ProfitAndLoss", "quantitative-aptitude", "profit-and-loss"),
        ("/SimpleInterest", "quantitative-aptitude", "simple-interest"),
        ("/SpeedTimeDistance", "quantitative-aptitude", "speed-time-and-distance"),
        ("/MixtureAndAlligation", "quantitative-aptitude", "mixture-and-alligation"),
        ("/PipesAndCistern", "quantitative-aptitude", "pipes-and-cisterns"),
        ("/Age", "quantitative-aptitude", "problems-on-ages"),
        ("/PermutationAndCombination", "quantitative-aptitude", "permutations-and-combinations"),
        ("/Calendar", "logical-reasoning", "calendar-problems"),
    ]
    base = settings.aptitude_provider_aptitude_api_url.rstrip("/")
    collected: list[GeneratedQuestion] = []
    errors: list[str] = []
    for endpoint, cat_slug, topic_slug in endpoint_topic_map:
        if len(collected) >= limit:
            break
        try:
            payload = await _fetch_json_with_retry(
                f"{base}{endpoint}", timeout_s=settings.aptitude_provider_timeout_seconds
            )
            if not isinstance(payload, dict):
                continue
            q_text = str(payload.get("question") or "").strip()
            raw_opts = payload.get("options")
            raw_ans = str(payload.get("answer") or "").strip()
            if not q_text or not isinstance(raw_opts, list) or len(raw_opts) < 2 or not raw_ans:
                continue
            unique_opts = list(dict.fromkeys(str(o).strip() for o in raw_opts if str(o).strip()))[:4]
            if raw_ans not in unique_opts or len(unique_opts) < 2:
                continue
            keys = ["A", "B", "C", "D"][: len(unique_opts)]
            opts = [(k, lbl, lbl == raw_ans) for k, lbl in zip(keys, unique_opts, strict=True)]
            correct_key = next(k for k, _lbl, ok in opts if ok)
            collected.append(
                GeneratedQuestion(
                    category_slug=cat_slug,
                    topic_slug=topic_slug,
                    subtopic="External Provider",
                    difficulty=2,
                    question_type="mcq",
                    prompt=q_text,
                    options=opts,
                    correct_answer={"key": correct_key, "value": raw_ans},
                    explanation=str(payload.get("explanation") or "").strip(),
                    alternative_methods=[],
                    shortcut_methods=[],
                    concept_tags=[topic_slug, "aptitude-api"],
                    estimated_seconds=60,
                    template_slug="provider-aptitude-api",
                    generation_params={"endpoint": endpoint},
                    source_slug="aptitude-api",
                    verified_for_proctored=False,
                    extra={"source_url": f"{base}{endpoint}"},
                )
            )
        except (httpx.HTTPError, ValueError, RuntimeError) as exc:
            errors.append(f"{endpoint}: {type(exc).__name__}")
            logger.warning("aptitude_api_endpoint_failed", extra={"endpoint": endpoint, "error": str(exc)})

    if collected:
        await _record_success(session, source)
    elif errors:
        await _record_failure(session, source)
    return ProviderResult("aptitude-api", collected, errors)


async def sync_gsm8k_dataset(session: AsyncSession, offset: int = 0, limit: int = 10) -> ProviderResult:
    settings = get_settings()
    source = await session.scalar(select(QuestionSource).where(QuestionSource.slug == "huggingface-gsm8k"))
    if not settings.aptitude_provider_gsm8k_enabled or source is None or not source.is_enabled:
        return ProviderResult("huggingface-gsm8k", [], [], skipped_reason="disabled")
    if _is_circuit_open(source):
        return ProviderResult("huggingface-gsm8k", [], [], skipped_reason="circuit_open")

    try:
        payload = await _fetch_json_with_retry(
            settings.aptitude_provider_gsm8k_url,
            params={
                "dataset": "openai/gsm8k",
                "config": "main",
                "split": "train",
                "offset": max(0, offset),
                "length": max(1, min(limit, 50)),
            },
            timeout_s=settings.aptitude_provider_timeout_seconds,
        )
        rows = payload.get("rows", []) if isinstance(payload, dict) else []
        collected: list[GeneratedQuestion] = []
        for item in rows:
            row = item.get("row", {}) if isinstance(item, dict) else {}
            q_text = str(row.get("question") or "").strip()
            a_text = str(row.get("answer") or "").strip()
            match = re.search(r"####\s*(-?\d+(?:\.\d+)?)", a_text.replace(",", ""))
            if not q_text or not match:
                continue
            final_val = float(match.group(1))
            explanation = a_text.split("####")[0].strip()
            screen = screen_external_question(
                source_slug="huggingface-gsm8k",
                category_slug="quantitative-aptitude",
                topic_slug="algebra",
                question_type="numerical",
                prompt=q_text,
                options=[],
                explanation=explanation,
                declared_difficulty=3,
                estimated_seconds=90,
                license_name=source.license_name or "MIT",
            )
            if not screen.accepted:
                continue
            collected.append(
                GeneratedQuestion(
                    category_slug="quantitative-aptitude",
                    topic_slug="algebra",
                    subtopic="Supplementary Word Problems",
                    difficulty=screen.capped_difficulty,
                    question_type="numerical",
                    prompt=q_text,
                    options=[],
                    correct_answer={"value": final_val},
                    explanation=explanation,
                    alternative_methods=[],
                    shortcut_methods=[],
                    concept_tags=["word-problems", "gsm8k", "supplementary-foundational"],
                    estimated_seconds=90,
                    template_slug="provider-gsm8k",
                    generation_params={
                        "offset": offset,
                        "row_idx": item.get("row_idx"),
                        "placement_relevance": screen.placement_relevance,
                        "supplementary_only": screen.supplementary_only,
                    },
                    source_slug="huggingface-gsm8k",
                    verified_for_proctored=False,
                    extra={"source_url": "https://huggingface.co/datasets/openai/gsm8k"},
                )
            )
        await _record_success(session, source)
        return ProviderResult("huggingface-gsm8k", collected, [])
    except (httpx.HTTPError, ValueError, RuntimeError) as exc:
        await _record_failure(session, source)
        return ProviderResult("huggingface-gsm8k", [], [type(exc).__name__])


async def sync_opentdb(session: AsyncSession, limit: int = 10) -> ProviderResult:
    settings = get_settings()
    source = await session.scalar(select(QuestionSource).where(QuestionSource.slug == "open-trivia-db"))
    if not settings.aptitude_provider_opentdb_enabled or source is None or not source.is_enabled:
        return ProviderResult("open-trivia-db", [], [], skipped_reason="disabled")
    if _is_circuit_open(source):
        return ProviderResult("open-trivia-db", [], [], skipped_reason="circuit_open")

    diff_map = {"easy": 2, "medium": 3, "hard": 4}
    collected: list[GeneratedQuestion] = []
    errors: list[str] = []
    rng = random.Random()
    for cat_id, cat_slug, topic_slug in [
        (19, "quantitative-aptitude", "number-systems"),
        (18, "technical-aptitude", "programming-fundamentals"),
    ]:
        try:
            payload = await _fetch_json_with_retry(
                settings.aptitude_provider_opentdb_url,
                params={"amount": max(1, min(limit // 2 or 1, 10)), "category": cat_id, "type": "multiple"},
                timeout_s=settings.aptitude_provider_timeout_seconds,
            )
            for item in payload.get("results", []) if isinstance(payload, dict) else []:
                q_text = html.unescape(str(item.get("question") or "")).strip()
                correct = html.unescape(str(item.get("correct_answer") or "")).strip()
                incorrect = [html.unescape(str(x)).strip() for x in item.get("incorrect_answers", []) if str(x).strip()]
                if not q_text or not correct or len(incorrect) < 3:
                    continue
                labels = list(dict.fromkeys([correct, *incorrect]))[:4]
                if len(labels) < 4:
                    continue
                rng.shuffle(labels)
                keys = ["A", "B", "C", "D"]
                opts = [(k, lbl, lbl == correct) for k, lbl in zip(keys, labels, strict=True)]
                correct_key = next(k for k, _lbl, ok in opts if ok)
                declared = diff_map.get(str(item.get("difficulty") or "medium").lower(), 2)
                expl = f"Supplementary computing/math reference answer: {correct}."
                screen = screen_external_question(
                    source_slug="open-trivia-db",
                    category_slug=cat_slug,
                    topic_slug=topic_slug,
                    question_type="mcq",
                    prompt=q_text,
                    options=opts,
                    explanation=expl,
                    declared_difficulty=declared,
                    estimated_seconds=45,
                    license_name=source.license_name or "CC BY-SA 4.0",
                )
                if not screen.accepted:
                    continue
                collected.append(
                    GeneratedQuestion(
                        category_slug=cat_slug,
                        topic_slug=topic_slug,
                        subtopic="Supplementary",
                        difficulty=screen.capped_difficulty,
                        question_type="mcq",
                        prompt=q_text,
                        options=opts,
                        correct_answer={"key": correct_key, "value": correct},
                        explanation=expl,
                        alternative_methods=[],
                        shortcut_methods=[],
                        concept_tags=[topic_slug, "opentdb", "supplementary-foundational"],
                        estimated_seconds=45,
                        template_slug="provider-opentdb",
                        generation_params={
                            "opentdb_category": cat_id,
                            "placement_relevance": screen.placement_relevance,
                            "supplementary_only": screen.supplementary_only,
                        },
                        source_slug="open-trivia-db",
                        verified_for_proctored=False,
                        extra={"source_url": "https://opentdb.com"},
                    )
                )
        except (httpx.HTTPError, ValueError, RuntimeError) as exc:
            errors.append(f"cat={cat_id}:{type(exc).__name__}")

    if collected:
        await _record_success(session, source)
    elif errors:
        await _record_failure(session, source)
    return ProviderResult("open-trivia-db", collected, errors)


async def sync_quizapi(session: AsyncSession, limit: int = 10) -> ProviderResult:
    settings = get_settings()
    source = await session.scalar(select(QuestionSource).where(QuestionSource.slug == "quizapi"))
    if (
        not settings.aptitude_provider_quizapi_enabled
        or not settings.aptitude_quizapi_key
        or source is None
        or not source.is_enabled
    ):
        return ProviderResult("quizapi", [], [], skipped_reason="disabled_or_missing_key")
    if _is_circuit_open(source):
        return ProviderResult("quizapi", [], [], skipped_reason="circuit_open")

    try:
        payload = await _fetch_json_with_retry(
            settings.aptitude_provider_quizapi_url,
            params={"limit": max(1, min(limit, 20))},
            headers={"X-Api-Key": settings.aptitude_quizapi_key},
            timeout_s=settings.aptitude_provider_timeout_seconds,
        )
        rows = payload if isinstance(payload, list) else []
        collected: list[GeneratedQuestion] = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            q_text = str(row.get("question") or "").strip()
            answers = row.get("answers") or {}
            correct_map = row.get("correct_answers") or {}
            if not q_text or not isinstance(answers, dict) or not isinstance(correct_map, dict):
                continue
            entries = [(k, str(v).strip()) for k, v in answers.items() if v and str(v).strip()]
            if len(entries) < 2:
                continue
            correct_keys = [k for k, _v in entries if str(correct_map.get(f"{k}_correct")).lower() == "true"]
            if len(correct_keys) != 1:
                continue
            keys = ["A", "B", "C", "D"][: len(entries[:4])]
            opts = [
                (short_k, lbl, orig_k == correct_keys[0])
                for short_k, (orig_k, lbl) in zip(keys, entries[:4], strict=True)
            ]
            if not any(ok for _k, _l, ok in opts):
                continue
            correct_short = next(k for k, _l, ok in opts if ok)
            collected.append(
                GeneratedQuestion(
                    category_slug="technical-aptitude",
                    topic_slug="programming-fundamentals",
                    subtopic=str(row.get("category") or "General CS")[:120],
                    difficulty=3,
                    question_type="mcq",
                    prompt=q_text,
                    options=opts,
                    correct_answer={"key": correct_short},
                    explanation=str(row.get("explanation") or "").strip(),
                    alternative_methods=[],
                    shortcut_methods=[],
                    concept_tags=["technical-aptitude", "quizapi"],
                    estimated_seconds=50,
                    template_slug="provider-quizapi",
                    generation_params={"external_id": row.get("id")},
                    source_slug="quizapi",
                    verified_for_proctored=False,
                    extra={"source_url": "https://quizapi.io"},
                )
            )
        await _record_success(session, source)
        return ProviderResult("quizapi", collected, [])
    except (httpx.HTTPError, ValueError, RuntimeError) as exc:
        await _record_failure(session, source)
        return ProviderResult("quizapi", [], [type(exc).__name__])


def sync_deepmind_math_local(count: int = 10, seed: int | None = None) -> ProviderResult:
    items = [
        q for q in generate_batch(count=count * 3, seed=seed) if q.source_slug == "deepmind-math-local"
    ][:count]
    return ProviderResult("deepmind-math-local", items, [])
