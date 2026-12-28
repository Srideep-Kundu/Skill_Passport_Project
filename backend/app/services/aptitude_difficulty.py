"""Intelligent Difficulty Classification, External Screening & Empirical Recalibration.

Classifies aptitude questions strictly by conceptual complexity, reasoning depth,
logical dependencies, interpretation load, and distractor quality — never by raw
numerical magnitude alone.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Final

DEFAULT_PRACTICE_DIFFICULTY: Final[int] = 3  # Medium default for new learners

DIFFICULTY_TARGET_DISTRIBUTION: Final[dict[int, float]] = {
    1: 0.05,  # Beginner
    2: 0.10,  # Easy
    3: 0.35,  # Medium
    4: 0.35,  # Hard
    5: 0.15,  # Expert
}

MIN_EMPIRICAL_SAMPLE_FOR_RECALIBRATION: Final[int] = 20

_MATH_COMPLEXITY_PATTERNS: tuple[tuple[str, int], ...] = (
    (r"\b(conditional|given that|bayes|at least one|without replacement)\b", 12),
    (r"\b(permutation|combination|arrang|circular|identical|restrict)\b", 10),
    (r"\b(compound interest|half[- ]yearly|quarterly|difference between ci and si)\b", 9),
    (r"\b(successive|marked price|dishonest|faulty weight|effective discount)\b", 9),
    (r"\b(alligation|repeated dilution|replaced with water|concentration)\b", 10),
    (r"\b(efficiency|alternate days|left after|before completion|leak)\b", 9),
    (r"\b(relative speed|opposite direction|overtake|stoppage|upstream|downstream)\b", 8),
    (r"\b(quadratic|simultaneous|system of|inequalit|modulo|remainder|cyclicity)\b", 10),
    (r"\b(logarithm|log_|change of base|progression|harmonic|geometric series)\b", 9),
    (r"\b(weighted average|cagr|growth rate|percentage point|ratio shift|median|variance)\b", 8),
    (r"\b(data sufficiency|statement i|statement ii|alone is sufficient)\b", 11),
)

_LOGIC_DEPENDENCY_PATTERNS: tuple[tuple[str, int], ...] = (
    (r"\b(neither|nor|unless|only if|if and only if|at most|at least|not adjacent)\b", 9),
    (r"\b(immediately to the left|immediately to the right|opposite to|facing outward|facing center)\b", 10),
    (r"\b(dual row|two parallel rows|circular table|seated around)\b", 10),
    (r"\b(possibility|definitely false|definitely true|follows|implicit assumption)\b", 8),
    (r"\b(strengthen|weaken|logical flaw|assumption|most strongly supported|inference)\b", 9),
    (r"\b(contrapositive|schedule|constraint|exactly one|mutually exclusive)\b", 9),
    (r"\b(gains|loses|faulty clock|odd days|leap year)\b", 8),
    (r"\b(venn|inclusion|both .* and|none of the three|only two)\b", 8),
)

_TECHNICAL_DEPTH_PATTERNS: tuple[tuple[str, int], ...] = (
    (r"\b(recursion|recurrence|master theorem|amortized|memoiz|dynamic programming)\b", 11),
    (r"\b(pointer|dereference|dangling|static variable|closure|default mutable|generator)\b", 11),
    (r"\b(deadlock|banker|lru|belady|page fault|turnaround|waiting time|semaphore|race condition)\b", 11),
    (r"\b(bcnf|3nf|conflict serializ|b\+\s*tree|phantom read|repeatable read|isolation)\b", 10),
    (r"\b(left join|having|correlated subquery|dense_rank|row_number|window function|null)\b", 10),
    (r"\b(cidr|subnet|usable host|congestion window|go-back-n|selective repeat|rtt|tls)\b", 10),
    (r"\b(amat|cache hit|pipeline|hazard|cpi|two's complement|ieee[- ]?754|virtual dispatch)\b", 10),
    (r"\b(solid|liskov|dependency inversion|csrf|cors|xss|idempoten|o\(n log n\)|o\(v \+ e\))\b", 9),
)

_VERBAL_DEPTH_PATTERNS: tuple[tuple[str, int], ...] = (
    (r"\b(inferred|inference|most validly|author's tone|attitude|most strongly supported)\b", 13),
    (r"\b(weakens|strengthens|confounding|flaw|implicit assumption|least warranted)\b", 14),
    (r"\b(coherent paragraph|para[- ]?jumble|best order|logical sequence|antecedent)\b", 13),
    (r"\b(dangling|parallelism|subjunctive|correlative|intervening|collective noun|prepositional idiom)\b", 12),
    (r"\b(double[- ]?blank|contrast|causal[- ]?logic|concision|redundancy|segment containing)\b", 10),
    (r"\b(trenchant|specious|obfuscate|ephemeral|perennial|equivocal|tenuous|resilient|ambiguous|divergent)\b", 11),
    (r"\b(exact logical relationship|analogy|mirroring the relationship|single word for)\b", 10),
)

_TRIVIAL_EXPLANATION_PATTERNS: tuple[str, ...] = (
    "verified supplementary answer from open trivia db",
    "basic fact",
    "by definition",
)

_LOW_RELEVANCE_TRIVIA_PATTERNS: tuple[str, ...] = (
    r"\b(video game|minecraft|mario|nintendo|pokemon|xbox|playstation|fortnite)\b",
    r"\b(movie|actor|actress|singer|band|album|harry potter|star wars|marvel)\b",
    r"\b(founder of|invented in what year|who created|which year was .* released)\b",
    r"\b(capital city|football|soccer|basketball|olympics|cooking|recipe)\b",
    r"\b(stands for\?|what does .* stand for)\b",
)

_WEAK_OPTION_MARKERS: tuple[str, ...] = (
    "all of the above",
    "none of the above",
    "both a and b",
    "obviously",
)


@dataclass(frozen=True)
class DifficultyAssessment:
    provisional_difficulty: int
    complexity_score: float
    reasoning_steps: int
    concept_count: int
    math_complexity: int
    logical_dependencies: int
    distractor_strength: int
    interpretation_load: int
    estimated_seconds: int
    justification: str
    quality_flags: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ExternalScreeningResult:
    accepted: bool
    reason: str
    capped_difficulty: int
    placement_relevance: float
    supplementary_only: bool
    quality_flags: list[str] = field(default_factory=list)


def _estimate_reasoning_steps(prompt: str, explanation: str, code_snippet: str | None) -> int:
    exp_text = explanation or ""
    # Count numbered steps, equations/arrows, semicolons, and newline steps
    step_markers = len(re.findall(r"(?:^|\s)(?:step\s*\d+|\d+\)|[;→⇒])", exp_text, re.IGNORECASE))
    sentence_steps = len([s for s in re.split(r"[.\n]+", exp_text) if len(s.strip()) >= 14])
    eq_ops = len(re.findall(r"[=]", exp_text))
    code_lines = len([ln for ln in (code_snippet or "").splitlines() if ln.strip()]) // 3
    prompt_clauses = len(re.findall(r"\b(then|after|before|if|while|whereas|assuming|given|subsequently)\b", prompt, re.IGNORECASE))
    raw = max(1, min(8, 1 + max(step_markers, sentence_steps // 2, eq_ops // 2) + code_lines + (prompt_clauses // 2)))
    return raw


def _score_distractors(
    question_type: str,
    options: list[tuple[str, str, bool]],
) -> tuple[int, list[str]]:
    flags: list[str] = []
    if question_type == "numerical":
        return 12, flags  # Open-ended numerical prevents guessing
    if question_type == "true_false":
        return 6, flags
    if len(options) < 4:
        flags.append("fewer_than_4_options")
        return 4, flags

    labels = [lbl.strip() for _k, lbl, _ok in options]
    lower_labels = [lbl.casefold() for lbl in labels]
    if any(any(marker in ll for marker in _WEAK_OPTION_MARKERS) for ll in lower_labels):
        flags.append("weak_generic_option")
        base = 7
    else:
        base = 11

    # Check if options are purely numeric and absurdly far apart (easy elimination)
    nums: list[float] = []
    for lbl in labels:
        cleaned = re.sub(r"[^0-9.\-]", "", lbl)
        if cleaned and re.fullmatch(r"-?\d+(?:\.\d+)?", cleaned):
            try:
                nums.append(float(cleaned))
            except ValueError:
                pass
    if len(nums) == len(labels) and len(set(nums)) == len(nums):
        sorted_nums = sorted(nums)
        if sorted_nums[-1] > 0 and sorted_nums[0] >= 0:
            ratio = sorted_nums[-1] / max(sorted_nums[0], 0.001)
            if ratio <= 2.2:
                base += 4  # Plausible tight numerical distractors
            elif ratio >= 25.0:
                base -= 3
                flags.append("wide_spread_distractors")
    else:
        # Verbal/code options: similar lengths make guessing harder
        lengths = [len(lbl) for lbl in labels]
        avg_len = sum(lengths) / len(lengths)
        if avg_len >= 6 and max(lengths) <= max(2.2 * avg_len, avg_len + 18):
            base += 4
        elif max(lengths) > 3.5 * max(avg_len, 1):
            base -= 2
            flags.append("unbalanced_option_length")

    return max(2, min(15, base)), flags


def classify_question_difficulty(
    *,
    category_slug: str,
    topic_slug: str,
    question_type: str,
    prompt: str,
    options: list[tuple[str, str, bool]],
    explanation: str,
    estimated_seconds: int = 60,
    concept_tags: list[str] | None = None,
    code_snippet: str | None = None,
    chart_spec: dict | None = None,
    declared_difficulty: int | None = None,
) -> DifficultyAssessment:
    """Deterministically evaluate reasoning complexity across 7 quality dimensions."""
    combined = f"{prompt} {explanation} {code_snippet or ''}".casefold()
    flags: list[str] = []

    reasoning_steps = _estimate_reasoning_steps(prompt, explanation, code_snippet)

    matched_math = [pts for pat, pts in _MATH_COMPLEXITY_PATTERNS if re.search(pat, combined)]
    matched_logic = [pts for pat, pts in _LOGIC_DEPENDENCY_PATTERNS if re.search(pat, combined)]
    matched_tech = [pts for pat, pts in _TECHNICAL_DEPTH_PATTERNS if re.search(pat, combined)]
    matched_verbal = [pts for pat, pts in _VERBAL_DEPTH_PATTERNS if re.search(pat, combined)]

    math_complexity = min(28, sum(matched_math))
    logical_dependencies = min(26, sum(matched_logic))
    tech_complexity = min(28, sum(matched_tech))
    verbal_complexity = min(28, sum(matched_verbal))

    # Concept count combines distinct matched conceptual domains + supplied tags (excluding generic tags)
    generic_tags = {"gsm8k", "opentdb", "aptitude-api", "word-problems", topic_slug, category_slug}
    explicit_concepts = {t.casefold() for t in (concept_tags or []) if t.casefold() not in generic_tags}
    concept_count = max(
        1,
        len(matched_math)
        + len(matched_logic)
        + len(matched_tech)
        + len(matched_verbal)
        + min(3, len(explicit_concepts)),
    )

    # Interpretation load (reading passages, caselets, charts, SQL/code blocks)
    word_count = len(prompt.split())
    interpretation_load = 3
    if word_count >= 30:
        interpretation_load += 4
    if word_count >= 65:
        interpretation_load += 5
    if word_count >= 110:
        interpretation_load += 5
    if chart_spec:
        interpretation_load += 8
    if code_snippet and len(code_snippet.strip()) >= 20:
        interpretation_load += 9
    if category_slug == "verbal-ability" and topic_slug in (
        "reading-comprehension",
        "critical-reading",
        "para-jumbles",
    ):
        interpretation_load += 7
    interpretation_load = min(24, interpretation_load)

    distractor_strength, dist_flags = _score_distractors(question_type, options)
    flags.extend(dist_flags)

    # Quality warnings
    exp_lower = (explanation or "").casefold()
    if len((explanation or "").strip()) < 35 or any(p in exp_lower for p in _TRIVIAL_EXPLANATION_PATTERNS):
        flags.append("weak_explanation")
    if word_count < 10 and not code_snippet:
        flags.append("short_elementary_prompt")

    # Aggregate complexity score (0..100). Large raw numbers contribute ZERO points!
    step_pts = min(24, reasoning_steps * 4)
    concept_pts = min(20, concept_count * 4)
    domain_pts = min(30, max(math_complexity, tech_complexity, verbal_complexity) + (logical_dependencies // 2))
    pace_pts = min(10, max(0, (estimated_seconds - 30) // 12))

    raw_score = (
        step_pts
        + concept_pts
        + domain_pts
        + (logical_dependencies if domain_pts < 20 else logical_dependencies // 3)
        + interpretation_load
        + distractor_strength
        + pace_pts
    )
    score = round(max(0.0, min(100.0, raw_score)), 1)

    # Provisional difficulty band (calibrated against competitive placement benchmarks)
    if score < 32:
        provisional = 1
    elif score < 50:
        provisional = 2
    elif score < 68:
        provisional = 3
    elif score < 84:
        provisional = 4
    else:
        provisional = 5

    # If a template author declared a higher difficulty with zero supporting complexity, cap it honestly
    if "short_elementary_prompt" in flags and provisional > 2:
        provisional = 2
    if "weak_explanation" in flags and provisional >= 4:
        provisional = 3

    # Flag large mismatch against declared difficulty
    if declared_difficulty is not None and abs(declared_difficulty - provisional) >= 2:
        flags.append(f"difficulty_mismatch:declared={declared_difficulty},inferred={provisional}")

    justification = (
        f"Score {score}/100: {reasoning_steps} steps, {concept_count} concept(s), "
        f"math={math_complexity}, logic={logical_dependencies}, tech={tech_complexity}, "
        f"interpretation={interpretation_load}, distractors={distractor_strength}, "
        f"est={estimated_seconds}s"
    )
    return DifficultyAssessment(
        provisional_difficulty=provisional,
        complexity_score=score,
        reasoning_steps=reasoning_steps,
        concept_count=concept_count,
        math_complexity=math_complexity,
        logical_dependencies=logical_dependencies,
        distractor_strength=distractor_strength,
        interpretation_load=interpretation_load,
        estimated_seconds=estimated_seconds,
        justification=justification,
        quality_flags=flags,
    )


def screen_external_question(
    *,
    source_slug: str,
    category_slug: str,
    topic_slug: str,
    question_type: str,
    prompt: str,
    options: list[tuple[str, str, bool]],
    explanation: str,
    declared_difficulty: int,
    estimated_seconds: int = 60,
    license_name: str = "",
) -> ExternalScreeningResult:
    """Evaluate external provider items for placement relevance, rigor, and licensing."""
    flags: list[str] = []
    if not license_name.strip() or "unverified" in license_name.casefold():
        return ExternalScreeningResult(
            accepted=False,
            reason="license_unverified",
            capped_difficulty=1,
            placement_relevance=0.0,
            supplementary_only=True,
            quality_flags=["license_unverified"],
        )

    prompt_lower = prompt.casefold()
    if any(re.search(pat, prompt_lower) for pat in _LOW_RELEVANCE_TRIVIA_PATTERNS):
        return ExternalScreeningResult(
            accepted=False,
            reason="low_placement_relevance_trivia",
            capped_difficulty=1,
            placement_relevance=0.1,
            supplementary_only=True,
            quality_flags=["trivia_rejected"],
        )

    if len(explanation.strip()) < 25:
        flags.append("thin_explanation")

    assessment = classify_question_difficulty(
        category_slug=category_slug,
        topic_slug=topic_slug,
        question_type=question_type,
        prompt=prompt,
        options=options,
        explanation=explanation,
        estimated_seconds=estimated_seconds,
        declared_difficulty=declared_difficulty,
    )
    flags.extend(assessment.quality_flags)

    # Supplementary datasets must NOT dominate Medium/Hard/Expert pools
    supplementary_only = source_slug in ("huggingface-gsm8k", "open-trivia-db", "aptitude-api")
    if source_slug == "open-trivia-db":
        if "weak_explanation" in assessment.quality_flags or assessment.complexity_score < 26:
            return ExternalScreeningResult(
                accepted=False,
                reason="elementary_trivia_below_standard",
                capped_difficulty=1,
                placement_relevance=0.25,
                supplementary_only=True,
                quality_flags=flags,
            )
        capped = min(2, assessment.provisional_difficulty)
        relevance = 0.45
    elif source_slug == "huggingface-gsm8k":
        # Elementary school math word problems: keep as foundational (D1/D2), max D3 only if multi-step
        if assessment.reasoning_steps >= 4 and assessment.complexity_score >= 52:
            capped = 3
        elif assessment.complexity_score >= 34:
            capped = 2
        else:
            capped = 1
        relevance = 0.55
        if len(prompt.strip()) < 35:
            return ExternalScreeningResult(
                accepted=False,
                reason="gsm8k_too_elementary",
                capped_difficulty=1,
                placement_relevance=0.3,
                supplementary_only=True,
                quality_flags=flags,
            )
    else:
        capped = assessment.provisional_difficulty
        relevance = 0.85

    return ExternalScreeningResult(
        accepted=True,
        reason="accepted_supplementary" if supplementary_only else "accepted_standard",
        capped_difficulty=capped,
        placement_relevance=relevance,
        supplementary_only=supplementary_only,
        quality_flags=flags,
    )


def recalibrate_difficulty_from_responses(
    *,
    current_difficulty: int,
    total_attempts: int,
    accuracy: float,
    avg_time_seconds: float,
    estimated_seconds: int,
) -> int:
    """Empirical difficulty recalibration hook (activates only after >= 20 real responses)."""
    if total_attempts < MIN_EMPIRICAL_SAMPLE_FOR_RECALIBRATION:
        return current_difficulty
    pace_ratio = avg_time_seconds / max(15.0, float(estimated_seconds))
    target = current_difficulty
    if accuracy >= 0.85 and pace_ratio <= 0.85 and current_difficulty > 1:
        target -= 1
    elif accuracy <= 0.30 and pace_ratio >= 1.15 and current_difficulty < 5 or accuracy <= 0.22 and current_difficulty < 5:
        target += 1
    return target
