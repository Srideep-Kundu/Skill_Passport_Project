"""Extended deterministic generators covering Logical Reasoning, Verbal Ability,
Data Interpretation, Technical Aptitude, and additional Quantitative topics.

Every answer is computed directly from exact Python rules/datasets — zero eval().
"""

from __future__ import annotations

import math
import random
import statistics
from typing import Any

from app.services.aptitude_generators import (
    GeneratedQuestion,
    _build_numeric_options,
    _fmt_num,
)


def _mcq(
    *,
    category_slug: str,
    topic_slug: str,
    subtopic: str,
    difficulty: int,
    prompt: str,
    correct: str,
    distractors: list[str],
    explanation: str,
    shortcuts: list[str],
    template_slug: str,
    params: dict[str, Any],
    rng: random.Random,
    code_snippet: str | None = None,
    code_language: str | None = None,
    chart_spec: dict[str, Any] | None = None,
    estimated_seconds: int = 50,
    question_type: str = "mcq",
) -> GeneratedQuestion:
    labels = [correct]
    for d in distractors:
        if d and d not in labels:
            labels.append(d)
        if len(labels) == 4:
            break
    suffix = 1
    while len(labels) < 4:
        alt = f"{correct} (alt {suffix})"
        if alt not in labels:
            labels.append(alt)
        suffix += 1
    rng.shuffle(labels)
    keys = ["A", "B", "C", "D"]
    opts = [(k, lbl, lbl == correct) for k, lbl in zip(keys, labels, strict=True)]
    correct_key = next(k for k, _lbl, ok in opts if ok)
    return GeneratedQuestion(
        category_slug=category_slug,
        topic_slug=topic_slug,
        subtopic=subtopic,
        difficulty=difficulty,
        question_type=question_type,
        prompt=prompt,
        options=opts,
        correct_answer={"key": correct_key, "value": correct},
        explanation=explanation,
        alternative_methods=[],
        shortcut_methods=shortcuts,
        concept_tags=[topic_slug, subtopic.lower().replace(" ", "-")],
        estimated_seconds=estimated_seconds,
        template_slug=template_slug,
        generation_params=params,
        code_snippet=code_snippet,
        code_language=code_language,
        chart_spec=chart_spec,
        source_slug="python-generator",
        verified_for_proctored=True,
    )


# --- Quantitative Extended ---

def gen_discounts(rng: random.Random, difficulty: int) -> GeneratedQuestion:
    d1 = rng.choice([5, 10, 15, 20, 25, 30])
    d2 = rng.choice([10, 12, 15, 20, 25])
    eq = round(d1 + d2 - (d1 * d2) / 100.0, 2)
    opts, correct = _build_numeric_options(eq, [d1 + d2, eq + 4, max(1.0, eq - 3), abs(d1 - d2) + 5], rng, suffix="%")
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="discounts",
        subtopic="Successive Discounts",
        difficulty=difficulty,
        question_type="mcq",
        prompt=f"Two successive discounts of {d1}% and {d2}% are equivalent to a single discount of what percentage?",
        options=opts,
        correct_answer=correct,
        explanation=f"Single equivalent discount = {d1} + {d2} - ({d1}×{d2})/100 = {_fmt_num(eq)}%.",
        alternative_methods=[f"Apply multipliers: (1 - {d1}/100)(1 - {d2}/100) = {_fmt_num(1 - eq/100)}."],
        shortcut_methods=["Use a + b - ab/100 for successive discounts."],
        concept_tags=["discounts", "percentages"],
        estimated_seconds=40,
        template_slug="quant-discount-successive",
        generation_params={"d1": d1, "d2": d2},
    )


def gen_mixture_alligation(rng: random.Random, difficulty: int) -> GeneratedQuestion:
    p1 = rng.choice([10, 15, 20, 25, 30])
    p2 = rng.choice([40, 45, 50, 60, 70])
    q1 = rng.choice([2, 3, 4, 5])
    q2 = rng.choice([2, 3, 4, 5])
    mix = round((p1 * q1 + p2 * q2) / (q1 + q2), 2)
    opts, correct = _build_numeric_options(mix, [(p1 + p2) / 2, mix + 4.5, max(1.0, mix - 3.5), p2 - p1], rng, suffix="%")
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="mixture-and-alligation",
        subtopic="Rule of Alligation",
        difficulty=max(2, difficulty),
        question_type="mcq",
        prompt=f"{q1} liters of a {p1}% acid solution are mixed with {q2} liters of a {p2}% acid solution. What is the concentration of the resulting mixture?",
        options=opts,
        correct_answer=correct,
        explanation=f"Weighted average = ({q1}×{p1} + {q2}×{p2}) / ({q1}+{q2}) = {_fmt_num(mix)}%.",
        alternative_methods=["Verify ratio (p2 - mix) : (mix - p1) equals q1 : q2."],
        shortcut_methods=["Compute total solute divided by total volume."],
        concept_tags=["mixtures", "weighted-average"],
        estimated_seconds=55,
        template_slug="quant-mixture-conc",
        generation_params={"p1": p1, "p2": p2, "q1": q1, "q2": q2},
    )


def gen_partnership(rng: random.Random, difficulty: int) -> GeneratedQuestion:
    inv_a = rng.randrange(10, 40, 5) * 1000
    inv_b = rng.randrange(15, 45, 5) * 1000
    months_a = rng.choice([6, 8, 9, 12])
    months_b = rng.choice([4, 6, 8, 12])
    unit = (inv_a * months_a) + (inv_b * months_b)
    profit = math.gcd(unit // 1000, 120) * rng.choice([4, 5, 8]) * 100
    if profit < 2000:
        profit = rng.choice([12000, 18000, 24000, 36000])
    share_a = round(profit * (inv_a * months_a) / unit, 2)
    opts, correct = _build_numeric_options(share_a, [profit - share_a, profit / 2, share_a + 1200, max(500.0, share_a - 900)], rng, prefix="Rs. ")
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="partnership",
        subtopic="Compound Partnership",
        difficulty=max(2, difficulty),
        question_type="mcq",
        prompt=f"A invests Rs. {inv_a} for {months_a} months and B invests Rs. {inv_b} for {months_b} months. If total profit is Rs. {profit}, what is A's share?",
        options=opts,
        correct_answer=correct,
        explanation=f"Profit ratio = ({inv_a}×{months_a}) : ({inv_b}×{months_b}). A's share = Rs. {_fmt_num(share_a)}.",
        alternative_methods=["Simplify investment × time ratios by GCD before dividing total profit."],
        shortcut_methods=["Cancel trailing zeros first to simplify arithmetic."],
        concept_tags=["partnership", "ratios"],
        estimated_seconds=60,
        template_slug="quant-partnership-share",
        generation_params={"inv_a": inv_a, "inv_b": inv_b, "months_a": months_a, "months_b": months_b, "profit": profit},
    )


def gen_ratio_proportion(rng: random.Random, difficulty: int) -> GeneratedQuestion:
    r1 = rng.randint(2, 7)
    r2 = rng.randint(3, 9)
    while r1 == r2:
        r2 += 1
    k = rng.randint(5, 18)
    total = (r1 + r2) * k
    larger = max(r1, r2) * k
    opts, correct = _build_numeric_options(larger, [min(r1, r2) * k, total - k, larger + k, max(2, larger - k)], rng)
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="ratio-and-proportion",
        subtopic="Direct & Inverse",
        difficulty=difficulty,
        question_type="mcq",
        prompt=f"Two numbers are in the ratio {r1}:{r2} and their sum is {total}. What is the larger number?",
        options=opts,
        correct_answer=correct,
        explanation=f"Total parts = {r1}+{r2} = {r1+r2}. Each part = {total}/{r1+r2} = {k}. Larger = {max(r1,r2)}×{k} = {larger}.",
        alternative_methods=["Form equation (r1+r2)x = total."],
        shortcut_methods=["Divide sum by sum of ratio parts to get unit multiplier."],
        concept_tags=["ratios", "proportion"],
        estimated_seconds=35,
        template_slug="quant-ratio-sum",
        generation_params={"r1": r1, "r2": r2, "k": k},
    )


def gen_geometry_mensuration(rng: random.Random, difficulty: int) -> GeneratedQuestion:
    choice = rng.choice(["rect_diag", "cyl_vol", "tri_area", "cube_sa"])
    if choice == "rect_diag":
        a, b = rng.choice([(3, 4), (6, 8), (5, 12), (8, 15), (9, 12), (12, 16)])
        scale = rng.choice([1, 2, 3])
        l, w = a * scale, b * scale
        diag = math.isqrt(l * l + w * w)
        opts, correct = _build_numeric_options(diag, [l + w, diag + 2, max(1, diag - 3), l - w + 5], rng, suffix=" cm")
        return GeneratedQuestion(
            category_slug="quantitative-aptitude",
            topic_slug="geometry",
            subtopic="Triangles",
            difficulty=difficulty,
            question_type="mcq",
            prompt=f"A rectangle has length {l} cm and width {w} cm. What is the length of its diagonal?",
            options=opts,
            correct_answer=correct,
            explanation=f"Diagonal = sqrt({l}² + {w}²) = sqrt({l*l + w*w}) = {diag} cm.",
            alternative_methods=["Scale the Pythagorean triple."],
            shortcut_methods=["Memorize 3-4-5, 5-12-13, and 8-15-17 triples."],
            concept_tags=["geometry", "pythagoras"],
            estimated_seconds=35,
            template_slug="quant-geom-diag",
            generation_params={"l": l, "w": w},
        )
    if choice == "cube_sa":
        side = rng.randint(3, 12)
        sa = 6 * side * side
        opts, correct = _build_numeric_options(sa, [side**3, 4 * side * side, sa + 12, sa - 6], rng, suffix=" cm²")
        return GeneratedQuestion(
            category_slug="quantitative-aptitude",
            topic_slug="mensuration",
            subtopic="Surface Area",
            difficulty=difficulty,
            question_type="mcq",
            prompt=f"What is the total surface area of a cube whose edge length is {side} cm?",
            options=opts,
            correct_answer=correct,
            explanation=f"A cube has 6 equal square faces: 6 × {side}² = {sa} cm².",
            alternative_methods=["Multiply area of one face by 6."],
            shortcut_methods=["6a² for total surface area vs 4a² for lateral area."],
            concept_tags=["mensuration", "3d"],
            estimated_seconds=30,
            template_slug="quant-mens-cube-sa",
            generation_params={"side": side},
        )
    base = rng.randrange(6, 26, 2)
    height = rng.randrange(5, 20, 1)
    area = 0.5 * base * height
    opts, correct = _build_numeric_options(area, [base * height, area + 6, max(1.0, area - 5), base + height], rng, suffix=" cm²")
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="mensuration",
        subtopic="2D Areas",
        difficulty=difficulty,
        question_type="mcq",
        prompt=f"Find the area of a triangle with base {base} cm and height {height} cm.",
        options=opts,
        correct_answer=correct,
        explanation=f"Area = (1/2) × {base} × {height} = {_fmt_num(area)} cm².",
        alternative_methods=["Half the enclosing rectangle's area."],
        shortcut_methods=["Halve the even dimension first."],
        concept_tags=["mensuration", "triangle"],
        estimated_seconds=30,
        template_slug="quant-mens-tri-area",
        generation_params={"base": base, "height": height},
    )


def gen_logarithms(rng: random.Random, difficulty: int) -> GeneratedQuestion:
    base = rng.choice([2, 3, 4, 5, 10])
    exp = rng.randint(2, 5 if base <= 3 else 4)
    val = base**exp
    opts, correct = _build_numeric_options(exp, [exp + 1, max(1, exp - 1), exp + 2, base], rng)
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="logarithms",
        subtopic="Log Laws",
        difficulty=max(2, difficulty),
        question_type="mcq",
        prompt=f"Evaluate: log_{base}({val})",
        options=opts,
        correct_answer=correct,
        explanation=f"Because {base}^{exp} = {val}, log_{base}({val}) = {exp}.",
        alternative_methods=[f"Convert log_{base}({val}) = x to exponential form {base}^x = {val}."],
        shortcut_methods=["Know powers of 2, 3, and 5 up to 4th/5th power."],
        concept_tags=["logarithms", "exponents"],
        estimated_seconds=30,
        template_slug="quant-log-basic",
        generation_params={"base": base, "exp": exp},
    )


def gen_number_systems_unit_digit(rng: random.Random, difficulty: int) -> GeneratedQuestion:
    base = rng.choice([12, 13, 17, 23, 27, 34, 48, 57, 72, 83, 99])
    exp = rng.randint(11, 99)
    unit = pow(base % 10, exp, 10)
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="number-systems",
        subtopic="Unit Digit",
        difficulty=max(2, difficulty),
        question_type="numerical",
        prompt=f"What is the unit digit of {base}^{exp}?",
        options=[],
        correct_answer={"value": float(unit)},
        explanation=f"The unit digit cycle of {base % 10} repeats every at most 4 powers. Computing ({base % 10})^{exp} mod 10 gives {unit}.",
        alternative_methods=["Divide exponent by 4 and evaluate the remainder."],
        shortcut_methods=["Only the last digit of the base and (exp mod 4) matter."],
        concept_tags=["number-systems", "cyclicity"],
        estimated_seconds=45,
        template_slug="quant-ns-unit-digit",
        generation_params={"base": base, "exp": exp},
    )


def gen_simplification_bodmas(rng: random.Random, difficulty: int) -> GeneratedQuestion:
    a = rng.randint(4, 15)
    b = rng.randint(2, 9)
    c = rng.randint(2, 6)
    d = rng.randint(3, 12)
    ans = a + b * c - d
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="simplification",
        subtopic="BODMAS",
        difficulty=difficulty,
        question_type="numerical",
        prompt=f"Evaluate using BODMAS: {a} + {b} × {c} - {d}",
        options=[],
        correct_answer={"value": float(ans)},
        explanation=f"Multiply first: {b} × {c} = {b*c}. Then {a} + {b*c} - {d} = {ans}.",
        alternative_methods=["Group as a + (b × c) - d."],
        shortcut_methods=["Never evaluate addition before multiplication."],
        concept_tags=["simplification", "bodmas"],
        estimated_seconds=25,
        template_slug="quant-simp-bodmas",
        generation_params={"a": a, "b": b, "c": c, "d": d},
    )


# --- Logical Reasoning Extended ---

def gen_letter_series(rng: random.Random, difficulty: int) -> GeneratedQuestion:
    start = rng.randint(0, 10)
    step = rng.randint(2, 5)
    seq = [chr(65 + ((start + i * step) % 26)) for i in range(4)]
    ans = chr(65 + ((start + 4 * step) % 26))
    return _mcq(
        category_slug="logical-reasoning",
        topic_slug="letter-series",
        subtopic="Alpha Shifts",
        difficulty=difficulty,
        prompt=f"Find the next letter in the series: {', '.join(seq)}, ?",
        correct=ans,
        distractors=[
            chr(65 + ((start + 4 * step + 1) % 26)),
            chr(65 + ((start + 4 * step - 1) % 26)),
            chr(65 + ((start + 5 * step) % 26)),
        ],
        explanation=f"Each letter advances by +{step} positions in the alphabet, so the next letter is {ans}.",
        shortcuts=["Convert letters to A=1..Z=26 indices immediately."],
        template_slug="logic-letter-series",
        params={"start": start, "step": step},
        rng=rng,
    )


def gen_clock_angle(rng: random.Random, difficulty: int) -> GeneratedQuestion:
    hour = rng.randint(1, 11)
    minute = rng.choice([0, 10, 15, 20, 30, 40, 45, 50])
    diff = abs(30 * hour - 5.5 * minute)
    angle = min(diff, 360 - diff)
    opts, correct = _build_numeric_options(angle, [abs(30 * hour - 6 * minute), min(180, angle + 15), max(0, angle - 7.5), 180 - angle if angle != 90 else 75], rng, suffix="°")
    return GeneratedQuestion(
        category_slug="logical-reasoning",
        topic_slug="clock-problems",
        subtopic="Angle Between Hands",
        difficulty=max(2, difficulty),
        question_type="mcq",
        prompt=f"What is the smaller angle between the hour and minute hands of an analog clock at {hour}:{minute:02d}?",
        options=opts,
        correct_answer=correct,
        explanation=f"Angle = |30H - 5.5M| = |30({hour}) - 5.5({minute})| = {_fmt_num(diff)}°. Smaller angle = {_fmt_num(angle)}°.",
        alternative_methods=["Remember minute hand moves 6°/min and hour hand moves 0.5°/min."],
        shortcut_methods=["Use |30H - 11M/2|; if > 180°, subtract from 360°."],
        concept_tags=["clocks", "angles"],
        estimated_seconds=45,
        template_slug="logic-clock-angle",
        generation_params={"hour": hour, "minute": minute},
    )


def gen_direction_sense(rng: random.Random, difficulty: int) -> GeneratedQuestion:
    a, b = rng.choice([(3, 4), (6, 8), (5, 12), (8, 15), (9, 12), (12, 16)])
    d1, d2 = rng.choice([("North", "East"), ("South", "West"), ("North", "West"), ("South", "East")])
    dist = math.isqrt(a * a + b * b)
    opts, correct = _build_numeric_options(dist, [a + b, dist + 3, max(1, dist - 2), abs(a - b) + 4], rng, suffix=" km")
    return GeneratedQuestion(
        category_slug="logical-reasoning",
        topic_slug="direction-sense",
        subtopic="Pythagorean Distance",
        difficulty=difficulty,
        question_type="mcq",
        prompt=f"A runner moves {a} km {d1} and then {b} km {d2}. What is the shortest straight-line distance from the starting point?",
        options=opts,
        correct_answer=correct,
        explanation=f"Perpendicular legs of {a} km and {b} km give hypotenuse sqrt({a}²+{b}²) = {dist} km.",
        alternative_methods=["Plot displacements on a Cartesian grid."],
        shortcut_methods=["Net East-West and North-South vectors first, then Pythagoras."],
        concept_tags=["directions", "pythagoras"],
        estimated_seconds=40,
        template_slug="logic-direction-pythag",
        generation_params={"a": a, "b": b, "d1": d1, "d2": d2},
    )


def gen_ranking_order(rng: random.Random, difficulty: int) -> GeneratedQuestion:
    total = rng.randint(25, 70)
    from_top = rng.randint(5, total - 5)
    from_bottom = total - from_top + 1
    opts, correct = _build_numeric_options(from_bottom, [total - from_top, from_bottom + 1, max(1, from_bottom - 2), from_top], rng)
    return GeneratedQuestion(
        category_slug="logical-reasoning",
        topic_slug="ranking-and-ordering",
        subtopic="Position Counting",
        difficulty=difficulty,
        question_type="mcq",
        prompt=f"In a ranked list of {total} candidates, a student stands at position {from_top} from the top. What is the student's position from the bottom?",
        options=opts,
        correct_answer=correct,
        explanation=f"Bottom position = Total - Top + 1 = {total} - {from_top} + 1 = {from_bottom}.",
        alternative_methods=["Verify Top + Bottom - 1 = Total."],
        shortcut_methods=["Never forget the +1 adjustment so the person isn't subtracted out."],
        concept_tags=["ranking", "ordering"],
        estimated_seconds=25,
        template_slug="logic-ranking-pos",
        generation_params={"total": total, "from_top": from_top},
    )


def gen_venn_two_sets(rng: random.Random, difficulty: int) -> GeneratedQuestion:
    total = rng.randint(60, 120)
    a = rng.randint(25, total // 2 + 10)
    b = rng.randint(20, total // 2 + 5)
    both = rng.randint(8, min(a, b) - 5)
    union = a + b - both
    if union > total:
        total = union + rng.randint(5, 20)
    neither = total - union
    opts, correct = _build_numeric_options(neither, [abs(a - b), both, neither + 6, max(0, neither - 4)], rng)
    return GeneratedQuestion(
        category_slug="logical-reasoning",
        topic_slug="venn-diagrams",
        subtopic="Set Overlap",
        difficulty=max(2, difficulty),
        question_type="mcq",
        prompt=f"In a batch of {total} students, {a} study Python, {b} study Java, and {both} study both. How many study neither?",
        options=opts,
        correct_answer=correct,
        explanation=f"At least one = {a} + {b} - {both} = {union}. Neither = {total} - {union} = {neither}.",
        alternative_methods=["Compute Python-only, Java-only, and Both separately, then subtract from total."],
        shortcut_methods=["n(A ∪ B) = n(A) + n(B) - n(A ∩ B)."],
        concept_tags=["venn-diagrams", "inclusion-exclusion"],
        estimated_seconds=45,
        template_slug="logic-venn-2set",
        generation_params={"total": total, "a": a, "b": b, "both": both},
    )


# --- Verbal Ability Extended ---

SYN_BANK = [
    ("PRAGMATIC", "Practical", ["Idealistic", "Reckless", "Hostile"]),
    ("AMBIGUOUS", "Unclear", ["Explicit", "Rigid", "Trivial"]),
    ("MITIGATE", "Lessen", ["Worsen", "Accelerate", "Conceal"]),
    ("METICULOUS", "Careful", ["Careless", "Hasty", "Vague"]),
    ("RESILIENT", "Adaptable", ["Fragile", "Rigid", "Apathetic"]),
    ("CONCISE", "Brief", ["Verbose", "Complex", "Redundant"]),
    ("CANDID", "Frank", ["Deceptive", "Timid", "Evasive"]),
    ("OBSOLETE", "Outdated", ["Modern", "Innovative", "Active"]),
    ("LUCID", "Clear", ["Obscure", "Opaque", "Confused"]),
    ("DILIGENT", "Industrious", ["Idle", "Negligent", "Indifferent"]),
    ("BENEVOLENT", "Kind", ["Cruel", "Selfish", "Stern"]),
    ("ROBUST", "Sturdy", ["Weak", "Brittle", "Sluggish"]),
    ("COHERENT", "Logical", ["Disjointed", "Random", "Erratic"]),
    ("TENACIOUS", "Persistent", ["Fickle", "Passive", "Doubtful"]),
    ("FEASIBLE", "Workable", ["Impossible", "Absurd", "Fragile"]),
]

ANT_BANK = [
    ("EXPAND", "Contract", ["Enlarge", "Extend", "Broaden"]),
    ("AUGMENT", "Diminish", ["Increase", "Amplify", "Boost"]),
    ("TRANSPARENT", "Opaque", ["Lucid", "Visible", "Clear"]),
    ("VOLATILE", "Stable", ["Unstable", "Fickle", "Erratic"]),
    ("SCARCE", "Abundant", ["Rare", "Meager", "Sparse"]),
    ("OPTIMISTIC", "Pessimistic", ["Hopeful", "Confident", "Upbeat"]),
    ("VERBOSE", "Concise", ["Wordy", "Long-winded", "Prolix"]),
    ("HOSTILE", "Friendly", ["Aggressive", "Bitter", "Cold"]),
    ("PROVISIONAL", "Permanent", ["Temporary", "Tentative", "Interim"]),
    ("SUPERFICIAL", "Thorough", ["Shallow", "Casual", "Slight"]),
    ("CONVERGE", "Diverge", ["Meet", "Unite", "Merge"]),
    ("DORMANT", "Active", ["Idle", "Latent", "Asleep"]),
]

IDIOM_BANK = [
    ("break the ice", "Initiate conversation in an awkward situation", ["End a partnership", "Ignore a warning", "Cause a delay"]),
    ("cut corners", "Do something carelessly to save time or money", ["Follow every rule", "Design a shortcut safely", "Refactor thoroughly"]),
    ("bite the bullet", "Accept an unavoidable unpleasant task", ["Avoid responsibility", "Celebrate prematurely", "Change teams"]),
    ("once in a blue moon", "Very rarely", ["Every single week", "Twice daily", "During emergencies only"]),
    ("back to the drawing board", "Start over after a failed plan", ["Publish the final report", "Hire more reviewers", "Skip testing"]),
    ("burn the midnight oil", "Work or study late into the night", ["Waste electricity", "Cancel a deadline", "Take a vacation"]),
    ("on the same page", "In agreement and sharing understanding", ["Reading different specs", "Missing a meeting", "Working silently"]),
    ("spill the beans", "Reveal a secret unintentionally or early", ["Organize data neatly", "Decline an invitation", "Delay a launch"]),
]

ONE_WORD_BANK = [
    ("A person who speaks many languages fluently", "Polyglot", ["Monologue", "Novice", "Skeptic"]),
    ("Something that cannot be corrected or reformed", "Incorrigible", ["Eligible", "Audible", "Portable"]),
    ("A speech delivered without prior preparation", "Extempore", ["Epilogue", "Biography", "Manifesto"]),
    ("One who studies the origin and history of words", "Etymologist", ["Cartographer", "Geologist", "Botanist"]),
    ("A remedy believed to cure all diseases", "Panacea", ["Placebo", "Antidote", "Allergen"]),
    ("A person indifferent to pleasure or pain", "Stoic", ["Cynic", "Critic", "Optimist"]),
    ("Capable of being read clearly", "Legible", ["Inaudible", "Volatile", "Tangible"]),
    ("Fear of confined spaces", "Claustrophobia", ["Acrophobia", "Hydrophobia", "Agoraphobia"]),
]


def gen_verbal_batch_item(rng: random.Random, difficulty: int) -> GeneratedQuestion:
    kind = rng.choice(["syn", "ant", "idiom", "one_word"])
    if kind == "syn":
        word, corr, dists = rng.choice(SYN_BANK)
        return _mcq(
            category_slug="verbal-ability",
            topic_slug="synonyms",
            subtopic="Nuance & Register",
            difficulty=difficulty,
            prompt=f"Choose the synonym closest in meaning to '{word}':",
            correct=corr,
            distractors=dists,
            explanation=f"'{word}' is closest in meaning to '{corr}'.",
            shortcuts=["Test the option inside a short sentence replacing the target word."],
            template_slug=f"verb-syn-{word.lower()}",
            params={"word": word},
            rng=rng,
            estimated_seconds=30,
        )
    if kind == "ant":
        word, corr, dists = rng.choice(ANT_BANK)
        return _mcq(
            category_slug="verbal-ability",
            topic_slug="antonyms",
            subtopic="Direct Opposites",
            difficulty=difficulty,
            prompt=f"Choose the antonym most opposite in meaning to '{word}':",
            correct=corr,
            distractors=dists,
            explanation=f"'{corr}' directly opposes the meaning of '{word}'.",
            shortcuts=["Eliminate options that share the same polarity/tone as the prompt word."],
            template_slug=f"verb-ant-{word.lower()}",
            params={"word": word},
            rng=rng,
            estimated_seconds=30,
        )
    if kind == "idiom":
        phrase, corr, dists = rng.choice(IDIOM_BANK)
        return _mcq(
            category_slug="verbal-ability",
            topic_slug="idioms-and-phrases",
            subtopic="Common Idioms",
            difficulty=difficulty,
            prompt=f"What does the idiom '{phrase}' mean?",
            correct=corr,
            distractors=dists,
            explanation=f"The idiom '{phrase}' figuratively means: {corr}.",
            shortcuts=["Avoid literal word-by-word meanings when interpreting idioms."],
            template_slug=f"verb-idiom-{phrase.replace(' ', '-')}",
            params={"phrase": phrase},
            rng=rng,
            estimated_seconds=35,
        )
    defn, corr, dists = rng.choice(ONE_WORD_BANK)
    return _mcq(
        category_slug="verbal-ability",
        topic_slug="one-word-substitution",
        subtopic="Academic & Formal Terms",
        difficulty=difficulty,
        prompt=f"Select the single word matching this definition: '{defn}'",
        correct=corr,
        distractors=dists,
        explanation=f"'{corr}' means: {defn}.",
        shortcuts=["Use Greek/Latin prefixes and roots (e.g., poly-=many, pan-=all)."],
        template_slug=f"verb-ows-{corr.lower()}",
        params={"word": corr},
        rng=rng,
        estimated_seconds=30,
    )


# --- Data Interpretation Extended (computed directly from real dataset) ---

def gen_di_stats(rng: random.Random, difficulty: int) -> GeneratedQuestion:
    labels = ["Alpha", "Beta", "Gamma", "Delta", "Epsilon"]
    values = [rng.randint(100, 500) for _ in labels]
    metric = rng.choice(["mean", "median", "range"])
    chart_type = rng.choice(["bar", "line", "table"])
    chart_spec = {
        "chart_type": chart_type,
        "title": "Division Output Metrics (Units)",
        "x_key": "label",
        "series": [{"key": "value", "label": "Units"}],
        "data": [{"label": lbl, "value": val} for lbl, val in zip(labels, values, strict=True)],
    }
    if metric == "mean":
        ans = round(statistics.mean(values), 2)
        exp = f"Mean = ({' + '.join(str(v) for v in values)}) / 5 = {_fmt_num(ans)}."
    elif metric == "median":
        s_vals = sorted(values)
        ans = float(s_vals[2])
        exp = f"Sorted values: {s_vals}. Median (middle value) = {_fmt_num(ans)}."
    else:
        ans = float(max(values) - min(values))
        exp = f"Range = Max - Min = {max(values)} - {min(values)} = {_fmt_num(ans)}."
    opts, correct = _build_numeric_options(ans, [ans + 15, max(1.0, ans - 12), statistics.mean(values) + 20 if metric != "mean" else ans + 35, max(values)], rng)
    return GeneratedQuestion(
        category_slug="data-interpretation",
        topic_slug="statistical-interpretation",
        subtopic="Mean, Median, Range",
        difficulty=difficulty,
        question_type="mcq",
        prompt=f"From the dataset shown below, what is the {metric} of the five values?",
        options=opts,
        correct_answer=correct,
        explanation=exp,
        alternative_methods=["Verify calculations directly from the plotted table/chart entries."],
        shortcut_methods=["Sort first for median/range; pair complementary terms for mean."],
        concept_tags=["data-interpretation", metric],
        estimated_seconds=50,
        template_slug=f"di-stats-{metric}",
        generation_params={"values": values, "metric": metric},
        chart_spec=chart_spec,
    )


# --- Technical Aptitude Extended (algorithmically verified outputs & complexity) ---

def gen_tech_pseudocode(rng: random.Random, difficulty: int) -> GeneratedQuestion:
    n = rng.randint(4, 8)
    step = rng.randint(2, 4)
    mod_k = rng.choice([2, 3])
    total = sum(i * step for i in range(1, n + 1) if i % mod_k == 0)
    code = (
        f"total = 0\n"
        f"for i in range(1, {n + 1}):\n"
        f"    if i % {mod_k} == 0:\n"
        f"        total += i * {step}\n"
        f"print(total)"
    )
    opts, correct = _build_numeric_options(total, [total + step, max(0, total - step), sum(range(1, n + 1)), total + n], rng)
    return GeneratedQuestion(
        category_slug="technical-aptitude",
        topic_slug="pseudocode",
        subtopic="Loop Tracing",
        difficulty=difficulty,
        question_type="mcq",
        prompt="Trace the following snippet and identify its printed output:",
        code_snippet=code,
        code_language="python",
        options=opts,
        correct_answer=correct,
        explanation=f"Multiples of {mod_k} in 1..{n} are {[i for i in range(1, n+1) if i % mod_k == 0]}. Multiplying each by {step} and summing gives {total}.",
        alternative_methods=["Write a small iteration table tracking (i, condition, total)."],
        shortcut_methods=["List matching loop indices first, factor out the constant multiplier."],
        concept_tags=["pseudocode", "loops", "python"],
        estimated_seconds=45,
        template_slug="tech-pseudo-mod-sum",
        generation_params={"n": n, "step": step, "mod_k": mod_k},
    )


def gen_tech_python_slice(rng: random.Random, difficulty: int) -> GeneratedQuestion:
    nums = [rng.randint(1, 9) for _ in range(6)]
    start = rng.choice([0, 1, 2])
    end = rng.choice([4, 5, 6])
    sliced = nums[start:end]
    ans = sum(sliced)
    code = f"arr = {nums}\nprint(sum(arr[{start}:{end}]))"
    opts, correct = _build_numeric_options(ans, [ans + nums[start], max(0, ans - 2), sum(nums), ans + 1], rng)
    return GeneratedQuestion(
        category_slug="technical-aptitude",
        topic_slug="python",
        subtopic="Comprehensions",
        difficulty=difficulty,
        question_type="mcq",
        prompt="What does the following Python code output?",
        code_snippet=code,
        code_language="python",
        options=opts,
        correct_answer=correct,
        explanation=f"Python slicing excludes the stop index: arr[{start}:{end}] = {sliced}. sum({sliced}) = {ans}.",
        alternative_methods=["Indices included are start through end - 1."],
        shortcut_methods=["Remember slicing is half-open: [start, end)."],
        concept_tags=["python", "slicing"],
        estimated_seconds=40,
        template_slug="tech-py-slice-sum",
        generation_params={"nums": nums, "start": start, "end": end},
    )


def gen_tech_bitwise(rng: random.Random, difficulty: int) -> GeneratedQuestion:
    a = rng.randint(5, 31)
    b = rng.randint(3, 25)
    op_name, op_sym, ans = rng.choice([("AND", "&", a & b), ("OR", "|", a | b), ("XOR", "^", a ^ b)])
    opts, correct = _build_numeric_options(ans, [a ^ b if op_sym != "^" else a | b, ans + 2, max(0, ans - 1), a + b], rng)
    return GeneratedQuestion(
        category_slug="technical-aptitude",
        topic_slug="computer-organization",
        subtopic="Number Representation",
        difficulty=max(2, difficulty),
        question_type="mcq",
        prompt=f"Evaluate the bitwise {op_name} operation: {a} {op_sym} {b}",
        options=opts,
        correct_answer=correct,
        explanation=f"In binary: {a} = {bin(a)[2:]}, {b} = {bin(b)[2:]}. Applying {op_sym} gives {bin(ans)[2:]} = {ans}.",
        alternative_methods=["Align 6-bit binary columns and compute bit by bit."],
        shortcut_methods=["Remember XOR cancels identical bits; AND keeps only shared 1-bits."],
        concept_tags=["bitwise", "binary", "computer-organization"],
        estimated_seconds=50,
        template_slug=f"tech-bitwise-{op_name.lower()}",
        generation_params={"a": a, "b": b, "op": op_sym},
    )


def gen_tech_complexity_tf(rng: random.Random, difficulty: int) -> GeneratedQuestion:
    claims = [
        ("Binary search requires the input array to be sorted.", True, "Halving the search interval relies on sorted order."),
        ("Hash table lookup has O(n) average-case time complexity with a good hash function.", False, "Average-case hash lookup is O(1); O(n) is worst-case with heavy collisions."),
        ("Breadth-First Search (BFS) uses a Queue (FIFO) data structure.", True, "BFS explores nodes level by level using a FIFO queue."),
        ("Merge Sort sorts strictly in-place using O(1) auxiliary space.", False, "Standard array Merge Sort requires O(n) auxiliary space."),
        ("In a relational DB, a foreign key enforces referential integrity between tables.", True, "Foreign keys ensure child references correspond to existing parent rows."),
        ("HTTP status code 401 indicates the server crashed with an unhandled exception.", False, "401 means Unauthorized; 500 indicates Internal Server Error."),
    ]
    statement, is_true, reason = rng.choice(claims)
    opts = [("true", "True", is_true), ("false", "False", not is_true)]
    return GeneratedQuestion(
        category_slug="technical-aptitude",
        topic_slug="time-and-space-complexity" if "O(" in statement else "data-structures",
        subtopic="Conceptual Check",
        difficulty=difficulty,
        question_type="true_false",
        prompt=f"True or False: {statement}",
        options=opts,
        correct_answer={"key": "true" if is_true else "false", "value": "True" if is_true else "False"},
        explanation=reason,
        alternative_methods=[],
        shortcut_methods=["Verify worst-case vs average-case claims carefully."],
        concept_tags=["technical-fundamentals", "true-false"],
        estimated_seconds=25,
        template_slug="tech-tf-core",
        generation_params={"statement": statement},
    )


EXTENDED_GENERATORS = [
    gen_discounts,
    gen_mixture_alligation,
    gen_partnership,
    gen_ratio_proportion,
    gen_geometry_mensuration,
    gen_logarithms,
    gen_number_systems_unit_digit,
    gen_simplification_bodmas,
    gen_letter_series,
    gen_clock_angle,
    gen_direction_sense,
    gen_ranking_order,
    gen_venn_two_sets,
    gen_verbal_batch_item,
    gen_di_stats,
    gen_tech_pseudocode,
    gen_tech_python_slice,
    gen_tech_bitwise,
    gen_tech_complexity_tf,
]


def generate_balanced_batch(
    *,
    per_category: int = 80,
    seed: int | None = None,
) -> list[GeneratedQuestion]:
    """Generate a balanced multi-category batch spanning all 5 categories and difficulties 1-5."""
    from app.services.aptitude_generators import GENERATORS

    rng = random.Random(seed)
    all_gens = [*GENERATORS, *EXTENDED_GENERATORS]
    by_cat: dict[str, list[GeneratedQuestion]] = {
        "quantitative-aptitude": [],
        "logical-reasoning": [],
        "verbal-ability": [],
        "data-interpretation": [],
        "technical-aptitude": [],
    }
    seen_prompts: set[str] = set()
    attempts = 0
    max_attempts = per_category * 60
    while any(len(v) < per_category for v in by_cat.values()) and attempts < max_attempts:
        attempts += 1
        diff = (attempts % 5) + 1
        gen = rng.choice(all_gens)
        q = gen(rng, diff)
        bucket = by_cat.get(q.category_slug)
        if bucket is None or len(bucket) >= per_category:
            continue
        norm = " ".join(q.prompt.casefold().split())
        if norm in seen_prompts:
            continue
        seen_prompts.add(norm)
        bucket.append(q)

    combined: list[GeneratedQuestion] = []
    for bucket in by_cat.values():
        combined.extend(bucket)
    return combined
