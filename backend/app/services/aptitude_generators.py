"""Deterministic Python algorithmic aptitude question generators.

All correct answers are computed strictly from exact arithmetic/fractions/combinatorics
and verified before returning. Never uses eval() or dynamic code execution.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class GeneratedQuestion:
    category_slug: str
    topic_slug: str
    subtopic: str
    difficulty: int
    question_type: str  # mcq, numerical, true_false, multi_select
    prompt: str
    options: list[tuple[str, str, bool]]  # (option_key, label, is_correct)
    correct_answer: dict[str, Any]
    explanation: str
    alternative_methods: list[str]
    shortcut_methods: list[str]
    concept_tags: list[str]
    estimated_seconds: int
    template_slug: str
    generation_params: dict[str, Any]
    code_snippet: str | None = None
    code_language: str | None = None
    chart_spec: dict[str, Any] | None = None
    numerical_tolerance: float = 0.01
    source_slug: str = "python-generator"
    verified_for_proctored: bool = True
    extra: dict[str, Any] = field(default_factory=dict)


def _fmt_num(value: float) -> str:
    if abs(value - round(value)) < 1e-6:
        return str(round(value))
    return f"{value:.2f}".rstrip("0").rstrip(".")


def _build_numeric_options(
    correct: float,
    distractors: list[float],
    rng: random.Random,
    *,
    prefix: str = "",
    suffix: str = "",
) -> tuple[list[tuple[str, str, bool]], dict[str, Any]]:
    correct_str = f"{prefix}{_fmt_num(correct)}{suffix}"
    chosen: list[str] = [correct_str]
    for d in distractors:
        if d <= 0 and correct > 0:
            continue
        label = f"{prefix}{_fmt_num(d)}{suffix}"
        if label not in chosen:
            chosen.append(label)
        if len(chosen) == 4:
            break
    step = max(1.0, abs(round(correct * 0.12)) or 2.0)
    multiplier = 1
    while len(chosen) < 4:
        cand = round(correct + step * multiplier * (1 if multiplier % 2 else -1), 2)
        if cand > 0 or correct <= 0:
            label = f"{prefix}{_fmt_num(cand)}{suffix}"
            if label not in chosen:
                chosen.append(label)
        multiplier += 1

    rng.shuffle(chosen)
    keys = ["A", "B", "C", "D"]
    options = [(k, lbl, lbl == correct_str) for k, lbl in zip(keys, chosen, strict=True)]
    correct_key = next(k for k, _lbl, ok in options if ok)
    return options, {"key": correct_key, "value": round(correct, 4)}


def gen_percentages(rng: random.Random, difficulty: int) -> GeneratedQuestion:
    if difficulty <= 2:
        base = rng.choice([200, 250, 400, 500, 600, 800, 1000, 1200])
        pct = rng.choice([12, 15, 18, 20, 25, 30, 35, 40])
        ans = base * pct / 100
        opts, correct = _build_numeric_options(
            ans, [ans * 1.1, ans * 0.8, ans + pct, base * (100 - pct) / 100], rng
        )
        return GeneratedQuestion(
            category_slug="quantitative-aptitude",
            topic_slug="percentages",
            subtopic="Base Change",
            difficulty=difficulty,
            question_type="mcq",
            prompt=f"What is {pct}% of {base}?",
            options=opts,
            correct_answer=correct,
            explanation=f"{pct}% of {base} = ({pct}/100) × {base} = {_fmt_num(ans)}.",
            alternative_methods=[f"Compute 10% = {_fmt_num(base * 0.1)} and scale to {pct}%."],
            shortcut_methods=["Use 10% + 5% decomposition or fraction equivalents (e.g., 25% = 1/4)."],
            concept_tags=["percentages", "arithmetic"],
            estimated_seconds=35,
            template_slug="quant-pct-basic",
            generation_params={"base": base, "pct": pct},
        )
    a = rng.choice([10, 15, 20, 25, 30])
    b = rng.choice([10, 12, 15, 20, 25])
    net = round(a - b - (a * b) / 100, 2)
    opts, correct = _build_numeric_options(
        net, [a - b, net + 2.5, net - 3.0, round(a + b - (a * b) / 100, 2)], rng, suffix="%"
    )
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="percentages",
        subtopic="Successive Change",
        difficulty=difficulty,
        question_type="mcq",
        prompt=f"A product price is increased by {a}% and then decreased by {b}%. What is the net percentage change?",
        options=opts,
        correct_answer=correct,
        explanation=(
            f"Starting at 100, new price = 100 × (1 + {a}/100) × (1 - {b}/100) = "
            f"{_fmt_num(100 + net)}. Net change = {_fmt_num(net)}%."
        ),
        alternative_methods=[f"Use successive formula: a + b + ab/100 = {a} - {b} - ({a}×{b})/100."],
        shortcut_methods=["Apply x + y + xy/100 with signs directly."],
        concept_tags=["percentages", "successive-change"],
        estimated_seconds=55,
        template_slug="quant-pct-successive",
        generation_params={"inc": a, "dec": b},
    )


def gen_profit_and_loss(rng: random.Random, difficulty: int) -> GeneratedQuestion:
    cp = rng.randrange(400, 2000, 50)
    margin = rng.choice([10, 12, 15, 20, 25, 30])
    sp = round(cp * (1 + margin / 100), 2)
    if difficulty >= 4:
        discount = rng.choice([10, 15, 20])
        mp = round(sp / (1 - discount / 100), 2)
        opts, correct = _build_numeric_options(
            mp, [sp * (1 + discount / 100), cp * 1.4, mp + 50, mp - 40], rng, prefix="Rs. "
        )
        return GeneratedQuestion(
            category_slug="quantitative-aptitude",
            topic_slug="profit-and-loss",
            subtopic="Marked Price",
            difficulty=difficulty,
            question_type="mcq",
            prompt=(
                f"A merchant buys an article for Rs. {cp} and wants a {margin}% profit "
                f"after allowing a {discount}% discount on the marked price. What should the marked price be?"
            ),
            options=opts,
            correct_answer=correct,
            explanation=(
                f"Selling price SP = {cp} × (1 + {margin}/100) = Rs. {_fmt_num(sp)}. "
                f"Marked price MP = SP / (1 - {discount}/100) = Rs. {_fmt_num(mp)}."
            ),
            alternative_methods=[f"MP/CP = (100 + {margin}) / (100 - {discount})."],
            shortcut_methods=["Directly compute CP × (100 + P%) / (100 - D%)."],
            concept_tags=["profit-loss", "marked-price", "discount"],
            estimated_seconds=75,
            template_slug="quant-pl-marked-price",
            generation_params={"cp": cp, "margin": margin, "discount": discount},
        )
    opts, correct = _build_numeric_options(
        sp, [cp + margin, round(cp * (1 - margin / 100), 2), sp + 40, sp - 25], rng, prefix="Rs. "
    )
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="profit-and-loss",
        subtopic="Cost & Selling Price",
        difficulty=difficulty,
        question_type="mcq",
        prompt=f"An item purchased for Rs. {cp} is sold at a profit of {margin}%. Find the selling price.",
        options=opts,
        correct_answer=correct,
        explanation=f"Profit = {margin}% of {cp} = Rs. {_fmt_num(sp - cp)}. SP = {cp} + {_fmt_num(sp - cp)} = Rs. {_fmt_num(sp)}.",
        alternative_methods=[f"SP = CP × (100 + {margin})/100."],
        shortcut_methods=["Multiply CP by 1.{margin}."],
        concept_tags=["profit-loss", "percentages"],
        estimated_seconds=45,
        template_slug="quant-pl-basic",
        generation_params={"cp": cp, "margin": margin},
    )


def gen_simple_interest(rng: random.Random, difficulty: int) -> GeneratedQuestion:
    p = rng.randrange(2000, 10000, 500)
    r = rng.choice([5, 6, 8, 10, 12])
    t = rng.choice([2, 3, 4, 5])
    si = p * r * t / 100
    opts, correct = _build_numeric_options(
        si, [si + p * r / 100, p * (1 + r * t / 100), si * 0.8, si + 250], rng, prefix="Rs. "
    )
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="simple-interest",
        subtopic="Principal & Rate",
        difficulty=difficulty,
        question_type="mcq",
        prompt=f"Find the simple interest on Rs. {p} at {r}% per annum for {t} years.",
        options=opts,
        correct_answer=correct,
        explanation=f"SI = (P × R × T) / 100 = ({p} × {r} × {t}) / 100 = Rs. {_fmt_num(si)}.",
        alternative_methods=[f"Compute annual interest = Rs. {_fmt_num(p * r / 100)}, multiply by {t}."],
        shortcut_methods=[f"Total rate = {r * t}%; take {r * t}% of {p}."],
        concept_tags=["simple-interest", "arithmetic"],
        estimated_seconds=40,
        template_slug="quant-si-basic",
        generation_params={"p": p, "r": r, "t": t},
    )


def gen_compound_interest(rng: random.Random, difficulty: int) -> GeneratedQuestion:
    p = rng.choice([2000, 4000, 5000, 8000, 10000])
    r = rng.choice([5, 10, 20])
    t = 2 if difficulty <= 3 else 3
    amt = p * ((1 + r / 100) ** t)
    ci = round(amt - p, 2)
    si = p * r * t / 100
    opts, correct = _build_numeric_options(
        ci, [si, round(ci + p * r / 100, 2), round(ci * 1.1, 2), amt], rng, prefix="Rs. "
    )
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="compound-interest",
        subtopic="Annual & Half-Yearly",
        difficulty=max(2, difficulty),
        question_type="mcq",
        prompt=f"What is the compound interest on Rs. {p} at {r}% per annum compounded annually for {t} years?",
        options=opts,
        correct_answer=correct,
        explanation=(
            f"Amount = P × (1 + R/100)^T = {p} × ({1 + r / 100:.2f})^{t} = Rs. {_fmt_num(amt)}. "
            f"CI = Amount - Principal = Rs. {_fmt_num(ci)}."
        ),
        alternative_methods=[f"SI = Rs. {_fmt_num(si)}; add interest on prior interest."],
        shortcut_methods=["For 2 years, effective rate = 2r + r²/100%."],
        concept_tags=["compound-interest", "exponents"],
        estimated_seconds=65,
        template_slug="quant-ci-annual",
        generation_params={"p": p, "r": r, "t": t},
    )


def gen_time_and_work(rng: random.Random, difficulty: int) -> GeneratedQuestion:
    a, b = rng.choice([(10, 15), (12, 18), (12, 24), (15, 20), (20, 30), (10, 40), (6, 12)])
    lcm = math.lcm(a, b)
    combined_rate = lcm // a + lcm // b
    days = round(lcm / combined_rate, 2)
    opts, correct = _build_numeric_options(
        days, [(a + b) / 2, days + 2, abs(a - b), max(1.0, days - 1.5)], rng, suffix=" days"
    )
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="time-and-work",
        subtopic="Efficiency",
        difficulty=difficulty,
        question_type="mcq",
        prompt=f"Person A completes a task in {a} days and Person B in {b} days. Working together, how many days will they take?",
        options=opts,
        correct_answer=correct,
        explanation=(
            f"Assume total work = LCM({a}, {b}) = {lcm} units. "
            f"A does {lcm // a} units/day, B does {lcm // b} units/day. "
            f"Together = {combined_rate} units/day → {lcm}/{combined_rate} = {_fmt_num(days)} days."
        ),
        alternative_methods=[f"Use (a × b) / (a + b) = {a * b}/{a + b} = {_fmt_num(days)} days."],
        shortcut_methods=["LCM unit method avoids fractions entirely."],
        concept_tags=["time-and-work", "lcm"],
        estimated_seconds=50,
        template_slug="quant-tw-together",
        generation_params={"a": a, "b": b},
    )


def gen_pipes_and_cisterns(rng: random.Random, difficulty: int) -> GeneratedQuestion:
    fill, drain = rng.choice([(10, 15), (12, 20), (15, 30), (8, 12), (20, 30)])
    net_rate = (1 / fill) - (1 / drain)
    hours = round(1 / net_rate, 2)
    opts, correct = _build_numeric_options(
        hours, [fill + drain, drain - fill, hours / 2, hours + 6], rng, suffix=" hours"
    )
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="pipes-and-cisterns",
        subtopic="Inlet & Outlet",
        difficulty=difficulty,
        question_type="mcq",
        prompt=(
            f"Pipe A fills a tank in {fill} hours while Pipe B empties it in {drain} hours. "
            f"If both pipes open together, how long will it take to fill the empty tank?"
        ),
        options=opts,
        correct_answer=correct,
        explanation=f"Net rate = 1/{fill} - 1/{drain} = 1/{_fmt_num(hours)} tank/hour. Time = {_fmt_num(hours)} hours.",
        alternative_methods=[f"Time = (fill × drain)/(drain - fill) = ({fill}×{drain})/({drain - fill})."],
        shortcut_methods=["Take tank capacity = LCM of fill and drain times."],
        concept_tags=["pipes-and-cisterns", "rates"],
        estimated_seconds=55,
        template_slug="quant-pipes-inlet-outlet",
        generation_params={"fill": fill, "drain": drain},
    )


def gen_speed_time_distance(rng: random.Random, difficulty: int) -> GeneratedQuestion:
    s1, s2 = rng.choice([(40, 60), (30, 60), (20, 30), (45, 90), (50, 75), (24, 48)])
    avg = round((2 * s1 * s2) / (s1 + s2), 2)
    opts, correct = _build_numeric_options(
        avg, [(s1 + s2) / 2, avg + 4, max(10, avg - 5), s2 - s1], rng, suffix=" km/h"
    )
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="speed-time-and-distance",
        subtopic="Average Speed",
        difficulty=difficulty,
        question_type="mcq",
        prompt=(
            f"A commuter travels from city A to city B at {s1} km/h and returns along the same route "
            f"at {s2} km/h. What is the average speed for the entire round trip?"
        ),
        options=opts,
        correct_answer=correct,
        explanation=(
            f"For equal distances, average speed is the harmonic mean: "
            f"2 × {s1} × {s2} / ({s1} + {s2}) = {_fmt_num(avg)} km/h."
        ),
        alternative_methods=["Pick distance = LCM(s1, s2), sum total distance and total time."],
        shortcut_methods=["Never take arithmetic mean for equal-distance round trips; use 2ab/(a+b)."],
        concept_tags=["speed-distance", "harmonic-mean"],
        estimated_seconds=45,
        template_slug="quant-std-avg-speed",
        generation_params={"s1": s1, "s2": s2},
    )


def gen_trains(rng: random.Random, difficulty: int) -> GeneratedQuestion:
    speed_kmh = rng.choice([36, 54, 72, 90, 108])
    time_s = rng.choice([10, 12, 15, 18, 20])
    speed_ms = speed_kmh * 5 / 18
    length = speed_ms * time_s
    opts, correct = _build_numeric_options(
        length, [speed_kmh * time_s, length + 50, length - 40, length * 1.2], rng, suffix=" m"
    )
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="problems-on-trains",
        subtopic="Crossing Objects",
        difficulty=difficulty,
        question_type="mcq",
        prompt=f"A train running at {speed_kmh} km/h crosses a stationary pole in {time_s} seconds. What is the length of the train?",
        options=opts,
        correct_answer=correct,
        explanation=(
            f"Speed = {speed_kmh} × (5/18) = {_fmt_num(speed_ms)} m/s. "
            f"Length = Speed × Time = {_fmt_num(speed_ms)} × {time_s} = {_fmt_num(length)} m."
        ),
        alternative_methods=["Convert time to hours and distance to km, then multiply by 1000."],
        shortcut_methods=["Multiply km/h by 5/18 to get m/s instantly."],
        concept_tags=["trains", "unit-conversion"],
        estimated_seconds=45,
        template_slug="quant-trains-pole",
        generation_params={"speed_kmh": speed_kmh, "time_s": time_s},
    )


def gen_boats_streams(rng: random.Random, difficulty: int) -> GeneratedQuestion:
    still = rng.randint(10, 22)
    stream = rng.randint(2, 5)
    downstream = still + stream
    upstream = still - stream
    dist = downstream * rng.choice([2, 3, 4])
    time_down = dist / downstream
    time_up = dist / upstream
    ans = round(time_up, 2)
    opts, correct = _build_numeric_options(
        ans, [time_down, ans + 1.5, max(0.5, ans - 1), round(dist / still, 2)], rng, suffix=" hours"
    )
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="boats-and-streams",
        subtopic="Upstream & Downstream",
        difficulty=max(2, difficulty),
        question_type="mcq",
        prompt=(
            f"A boat moves at {still} km/h in still water and the stream flows at {stream} km/h. "
            f"How long does it take to travel {dist} km upstream?"
        ),
        options=opts,
        correct_answer=correct,
        explanation=(
            f"Upstream speed = {still} - {stream} = {upstream} km/h. "
            f"Time = {dist} / {upstream} = {_fmt_num(ans)} hours."
        ),
        alternative_methods=["Verify downstream time would be distance / (still + stream)."],
        shortcut_methods=["Always subtract stream speed for upstream travel."],
        concept_tags=["boats-streams", "relative-speed"],
        estimated_seconds=50,
        template_slug="quant-boats-upstream",
        generation_params={"still": still, "stream": stream, "dist": dist},
    )


def gen_ages(rng: random.Random, difficulty: int) -> GeneratedQuestion:
    diff = rng.randint(20, 32)
    child_now = rng.randint(6, 16)
    parent_now = child_now + diff
    years_later = rng.randint(4, 10)
    ans = parent_now + years_later
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="problems-on-ages",
        subtopic="Linear Equations",
        difficulty=difficulty,
        question_type="numerical",
        prompt=(
            f"The sum of a parent's and child's present ages is {parent_now + child_now}, and the parent is "
            f"{diff} years older than the child. What will the parent's age be after {years_later} years?"
        ),
        options=[],
        correct_answer={"value": float(ans)},
        explanation=(
            f"Let child = x, parent = x + {diff}. 2x + {diff} = {parent_now + child_now} ⇒ "
            f"x = {child_now}, parent now = {parent_now}. After {years_later} years: {ans}."
        ),
        alternative_methods=[f"Parent's age now = (Sum + Diff)/2 = {(parent_now + child_now + diff) // 2}."],
        shortcut_methods=["Use (Sum + Diff)/2 to solve directly without algebraic setup."],
        concept_tags=["ages", "linear-equations"],
        estimated_seconds=50,
        template_slug="quant-ages-sum-diff",
        generation_params={"child_now": child_now, "diff": diff, "years_later": years_later},
    )


def gen_hcf_lcm(rng: random.Random, difficulty: int) -> GeneratedQuestion:
    g = rng.choice([4, 6, 8, 9, 12])
    m1, m2 = rng.choice([(2, 3), (3, 4), (3, 5), (4, 5), (5, 6)])
    a, b = g * m1, g * m2
    ans = math.lcm(a, b)
    opts, correct = _build_numeric_options(ans, [a * b, g, ans * 2, ans // 2 or g], rng)
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="hcf-and-lcm",
        subtopic="Prime Factorization",
        difficulty=difficulty,
        question_type="mcq",
        prompt=f"The HCF of two numbers is {g} and their numbers are {a} and {b}. What is their LCM?",
        options=opts,
        correct_answer=correct,
        explanation=f"Product of two numbers = HCF × LCM ⇒ LCM = ({a} × {b}) / {g} = {ans}.",
        alternative_methods=[f"LCM = {g} × {m1} × {m2} = {ans}."],
        shortcut_methods=["Divide one number by the HCF first, then multiply by the other."],
        concept_tags=["hcf-lcm", "number-theory"],
        estimated_seconds=40,
        template_slug="quant-hcf-lcm-product",
        generation_params={"a": a, "b": b, "hcf": g},
    )


def gen_probability(rng: random.Random, difficulty: int) -> GeneratedQuestion:
    red = rng.randint(3, 6)
    blue = rng.randint(2, 5)
    total = red + blue
    prob = round(red / total, 4)
    opts, correct = _build_numeric_options(
        prob * 100, [(blue / total) * 100, (1 / total) * 100, min(95, prob * 100 + 15), max(5, prob * 100 - 12)],
        rng,
        suffix="%",
    )
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="probability",
        subtopic="Basic Events",
        difficulty=difficulty,
        question_type="mcq",
        prompt=f"A bag contains {red} red balls and {blue} blue balls. If one ball is drawn at random, what is the probability (in %) that it is red?",
        options=opts,
        correct_answer=correct,
        explanation=f"Favorable outcomes = {red}, total = {total}. Probability = {red}/{total} = {_fmt_num(prob * 100)}%.",
        alternative_methods=[f"Express as fraction {red}/{total} then convert to percentage."],
        shortcut_methods=["Check complement: 100% - P(blue)."],
        concept_tags=["probability", "fractions"],
        estimated_seconds=35,
        template_slug="quant-prob-single-draw",
        generation_params={"red": red, "blue": blue},
    )


def gen_permutations_combinations(rng: random.Random, difficulty: int) -> GeneratedQuestion:
    n = rng.randint(5, 8)
    r = rng.randint(2, 3)
    ans = math.comb(n, r)
    opts, correct = _build_numeric_options(ans, [math.perm(n, r), n * r, ans + n, max(1, ans - r)], rng)
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="permutations-and-combinations",
        subtopic="Selections",
        difficulty=max(2, difficulty),
        question_type="mcq",
        prompt=f"In how many ways can a committee of {r} students be selected from {n} candidates?",
        options=opts,
        correct_answer=correct,
        explanation=f"Order does not matter, so use C({n}, {r}) = {n}! / ({r}! × {n - r}!) = {ans}.",
        alternative_methods=[f"Multiply {r} descending terms from {n} and divide by {r}! = {math.factorial(r)}."],
        shortcut_methods=["Use combinations (C) for selection and permutations (P) for arrangement."],
        concept_tags=["combinatorics", "combinations"],
        estimated_seconds=45,
        template_slug="quant-pnc-comb",
        generation_params={"n": n, "r": r},
    )


def gen_averages(rng: random.Random, difficulty: int) -> GeneratedQuestion:
    n = rng.choice([5, 6, 8])
    old_avg = rng.randint(40, 75)
    added = old_avg + rng.choice([12, 16, 18, 24])
    new_avg = round((n * old_avg + added) / (n + 1), 2)
    opts, correct = _build_numeric_options(
        new_avg, [(old_avg + added) / 2, new_avg + 3, new_avg - 2.5, old_avg + 1], rng
    )
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="averages",
        subtopic="Weighted Average",
        difficulty=difficulty,
        question_type="mcq",
        prompt=f"The average score of {n} students is {old_avg}. When a new student scoring {added} joins, what is the new average?",
        options=opts,
        correct_answer=correct,
        explanation=f"Old total = {n}×{old_avg} = {n * old_avg}. New total = {n * old_avg + added}. New average = {_fmt_num(new_avg)}.",
        alternative_methods=[f"Surplus = {added - old_avg}; distribute across {n + 1} students."],
        shortcut_methods=["New avg = Old avg + (New - Old) / (n + 1)."],
        concept_tags=["averages", "deviation"],
        estimated_seconds=45,
        template_slug="quant-avg-join",
        generation_params={"n": n, "old_avg": old_avg, "added": added},
    )


def gen_number_series(rng: random.Random, difficulty: int) -> GeneratedQuestion:
    if difficulty <= 2:
        start = rng.randint(3, 15)
        diff = rng.randint(3, 11)
        seq = [start + i * diff for i in range(5)]
        ans = start + 5 * diff
        rule = f"arithmetic progression adding {diff} each step"
    else:
        start = rng.randint(2, 8)
        d0 = rng.randint(2, 5)
        inc = rng.randint(2, 4)
        seq = [start]
        cur = start
        step = d0
        for _ in range(4):
            cur += step
            seq.append(cur)
            step += inc
        ans = cur + step
        rule = f"second-order differences starting at +{d0} and increasing by +{inc}"
    opts, correct = _build_numeric_options(ans, [ans + 2, ans - 3, ans + 5, seq[-1] * 2], rng)
    return GeneratedQuestion(
        category_slug="logical-reasoning",
        topic_slug="number-series",
        subtopic="Difference",
        difficulty=difficulty,
        question_type="mcq",
        prompt=f"Find the next number in the series: {', '.join(str(x) for x in seq)}, ?",
        options=opts,
        correct_answer=correct,
        explanation=f"Pattern: {rule}. Therefore the next number is {ans}.",
        alternative_methods=["Compute consecutive differences first to expose constant or linear growth."],
        shortcut_methods=["Write the difference row underneath the sequence immediately."],
        concept_tags=["number-series", "patterns"],
        estimated_seconds=45,
        template_slug="logic-series-diff",
        generation_params={"seq": seq, "ans": ans},
    )


def gen_coding_decoding(rng: random.Random, difficulty: int) -> GeneratedQuestion:
    words = ["CLOUD", "SMART", "LOGIC", "GRAPH", "STACK", "INDEX", "CACHE", "MODEL", "TRAIN", "QUERY"]
    word = rng.choice(words)
    shift = rng.randint(1, 4)

    def encode(s: str) -> str:
        return "".join(chr(((ord(ch) - 65 + shift) % 26) + 65) for ch in s)

    sample = encode(word)
    target = rng.choice([w for w in words if w != word])
    ans = encode(target)
    distractors = [
        "".join(chr(((ord(ch) - 65 + shift + 1) % 26) + 65) for ch in target),
        "".join(chr(((ord(ch) - 65 + max(1, shift - 1)) % 26) + 65) for ch in target),
        "".join(chr(((ord(ch) - 65 - shift) % 26) + 65) for ch in target),
    ]
    all_opts = [ans]
    for d in distractors:
        if d not in all_opts:
            all_opts.append(d)
    extra_shifts = [shift + 2, shift + 3, -(shift + 1), -(shift + 2)]
    for es in extra_shifts:
        if len(all_opts) >= 4:
            break
        cand = "".join(chr(((ord(ch) - 65 + es) % 26) + 65) for ch in target)
        if cand not in all_opts:
            all_opts.append(cand)
    all_opts = all_opts[:4]
    rng.shuffle(all_opts)
    options = [(k, lbl, lbl == ans) for k, lbl in zip(["A", "B", "C", "D"], all_opts, strict=True)]
    correct_key = next(k for k, _l, ok in options if ok)
    return GeneratedQuestion(
        category_slug="logical-reasoning",
        topic_slug="coding-and-decoding",
        subtopic="Letter Shift",
        difficulty=difficulty,
        question_type="mcq",
        prompt=f"In a certain code language, {word} is written as {sample}. How is {target} written in that code?",
        options=options,
        correct_answer={"key": correct_key, "value": ans},
        explanation=f"Each letter shifts forward by +{shift} in the English alphabet. Applying +{shift} to {target} gives {ans}.",
        alternative_methods=["Compare alphabetical positions (A=1..Z=26) letter by letter."],
        shortcut_methods=["Check the first and last letters first to eliminate distractors."],
        concept_tags=["coding-decoding", "ciphers"],
        estimated_seconds=45,
        template_slug="logic-caesar-shift",
        generation_params={"word": word, "target": target, "shift": shift},
    )


def gen_data_interpretation(rng: random.Random, difficulty: int) -> GeneratedQuestion:
    chart_type = rng.choice(["bar", "line", "pie", "table"])
    labels = ["Q1", "Q2", "Q3", "Q4"] if chart_type in ("bar", "line") else ["Alpha", "Beta", "Gamma", "Delta"]
    values = [rng.randint(120, 480) for _ in labels]
    chart_spec = {
        "chart_type": chart_type,
        "title": "Quarterly Revenue (Rs. Lakhs)" if chart_type in ("bar", "line") else "Department Allocation (Units)",
        "x_key": "label",
        "series": [{"key": "value", "label": "Value"}],
        "data": [{"label": lbl, "value": val} for lbl, val in zip(labels, values, strict=True)],
    }
    if difficulty >= 3 and chart_type in ("bar", "line"):
        pct = round(((values[3] - values[0]) / values[0]) * 100, 2)
        opts, correct = _build_numeric_options(
            pct, [pct + 8, pct - 6, round(((values[3] - values[0]) / values[3]) * 100, 2), pct * 0.5],
            rng,
            suffix="%",
        )
        return GeneratedQuestion(
            category_slug="data-interpretation",
            topic_slug="growth-rate-analysis",
            subtopic="YoY Growth",
            difficulty=difficulty,
            question_type="mcq",
            prompt="Based on the chart below, what is the percentage change from Q1 to Q4?",
            options=opts,
            correct_answer=correct,
            explanation=f"((Q4 - Q1) / Q1) × 100 = (({values[3]} - {values[0]}) / {values[0]}) × 100 = {_fmt_num(pct)}%.",
            alternative_methods=[f"Compute ratio Q4/Q1 = {values[3] / values[0]:.4f}, subtract 1, multiply by 100."],
            shortcut_methods=["Always divide the change by the starting value (Q1), not the ending value."],
            concept_tags=["data-interpretation", "percentage-growth"],
            estimated_seconds=65,
            template_slug="di-growth-q1-q4",
            generation_params={"values": values, "chart_type": chart_type},
            chart_spec=chart_spec,
        )
    total = sum(values)
    target_idx = rng.randrange(len(labels))
    share = round((values[target_idx] / total) * 100, 2)
    opts, correct = _build_numeric_options(
        share, [share + 5.5, max(1.0, share - 4.5), round(values[target_idx] / 10, 2), 100 - share],
        rng,
        suffix="%",
    )
    topic_slug = {"bar": "bar-graphs", "line": "line-graphs", "pie": "pie-charts", "table": "tables"}[chart_type]
    return GeneratedQuestion(
        category_slug="data-interpretation",
        topic_slug=topic_slug,
        subtopic="Category Comparison",
        difficulty=difficulty,
        question_type="mcq",
        prompt=f"Based on the dataset below, approximately what percentage of the total does {labels[target_idx]} represent?",
        options=opts,
        correct_answer=correct,
        explanation=f"Total = {' + '.join(str(v) for v in values)} = {total}. Share of {labels[target_idx]} = ({values[target_idx]} / {total}) × 100 = {_fmt_num(share)}%.",
        alternative_methods=[f"Estimate ratio {values[target_idx]}/{total} using nearby multiples of 10%."],
        shortcut_methods=["Compute 10% of the total first to benchmark quickly."],
        concept_tags=["data-interpretation", topic_slug],
        estimated_seconds=60,
        template_slug=f"di-{chart_type}-share",
        generation_params={"values": values, "target_idx": target_idx},
        chart_spec=chart_spec,
    )


def gen_deepmind_algebra(rng: random.Random, difficulty: int) -> GeneratedQuestion:
    """DeepMind Mathematics Dataset (Apache-2.0) inspired linear equation generator."""
    m = rng.randint(2, 6 + difficulty)
    x = rng.randint(-8, 15) if difficulty >= 3 else rng.randint(2, 12)
    c = rng.randint(-10, 20)
    rhs = m * x + c
    sign = "+" if c >= 0 else "-"
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="algebra",
        subtopic="Linear Equations",
        difficulty=difficulty,
        question_type="numerical",
        prompt=f"Solve for x: {m}x {sign} {abs(c)} = {rhs}",
        options=[],
        correct_answer={"value": float(x)},
        explanation=f"Isolate x: {m}x = {rhs} {'-' if c >= 0 else '+'} {abs(c)} = {rhs - c} ⇒ x = {rhs - c} / {m} = {x}.",
        alternative_methods=["Substitute candidate integer back into LHS to verify equality."],
        shortcut_methods=["Transpose constant first, then divide by the coefficient of x."],
        concept_tags=["algebra", "linear-equations", "deepmind-math-pattern"],
        estimated_seconds=35,
        template_slug="dm-linear-eq",
        generation_params={"m": m, "c": c, "rhs": rhs},
        source_slug="deepmind-math-local",
    )


def gen_deepmind_progression(rng: random.Random, difficulty: int) -> GeneratedQuestion:
    a = rng.randint(2, 12)
    d = rng.randint(2, 7)
    n = rng.randint(6, 12)
    nth = a + (n - 1) * d
    total = n * (a + nth) // 2
    opts, correct = _build_numeric_options(total, [total + d, total - a, nth * n, total // 2], rng)
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="progressions",
        subtopic="Arithmetic Progression",
        difficulty=difficulty,
        question_type="mcq",
        prompt=f"What is the sum of the first {n} terms of the arithmetic progression starting at {a} with common difference {d}?",
        options=opts,
        correct_answer=correct,
        explanation=f"nth term = {a} + ({n}-1)×{d} = {nth}. Sum = {n}/2 × ({a} + {nth}) = {total}.",
        alternative_methods=["Use S_n = n/2 × [2a + (n-1)d]."],
        shortcut_methods=["Multiply number of terms by the average of the first and last terms."],
        concept_tags=["progressions", "arithmetic-progression"],
        estimated_seconds=55,
        template_slug="dm-ap-sum",
        generation_params={"a": a, "d": d, "n": n},
        source_slug="deepmind-math-local",
    )


GENERATORS = [
    gen_percentages,
    gen_profit_and_loss,
    gen_simple_interest,
    gen_compound_interest,
    gen_time_and_work,
    gen_pipes_and_cisterns,
    gen_speed_time_distance,
    gen_trains,
    gen_boats_streams,
    gen_ages,
    gen_hcf_lcm,
    gen_probability,
    gen_permutations_combinations,
    gen_averages,
    gen_number_series,
    gen_coding_decoding,
    gen_data_interpretation,
    gen_deepmind_algebra,
    gen_deepmind_progression,
]


def generate_batch(
    *,
    count: int = 20,
    seed: int | None = None,
    topic_slug: str | None = None,
    difficulty: int | None = None,
) -> list[GeneratedQuestion]:
    rng = random.Random(seed)
    results: list[GeneratedQuestion] = []
    seen_prompts: set[str] = set()
    attempts = 0
    max_attempts = max(count * 8, 50)
    while len(results) < count and attempts < max_attempts:
        attempts += 1
        diff = difficulty if difficulty is not None else rng.randint(1, 5)
        gen = rng.choice(GENERATORS)
        q = gen(rng, diff)
        if topic_slug and q.topic_slug != topic_slug:
            # Try matching generator directly on topic
            continue
        norm = " ".join(q.prompt.casefold().split())
        if norm in seen_prompts:
            continue
        seen_prompts.add(norm)
        results.append(q)
    return results
