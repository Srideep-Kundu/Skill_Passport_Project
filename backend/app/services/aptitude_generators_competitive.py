"""Competitive Placement-Grade Multi-Step Algorithmic Generators.

Benchmark calibration (original questions only — never reproduced):
- TCS NQT Advanced, Infosys, Accenture, CAT, GRE, AMCAT, CoCubes.

Design guarantees:
- Difficulty reflects conceptual steps, combined operations, constraints, and
  interpretation load — NOT merely larger numerical values.
- Seating, scheduling, and attribute puzzles are verified via exhaustive
  constraint solving (`itertools.permutations`) to guarantee a unique solution.
- Distractors are derived from realistic student mistakes (wrong base denominator,
  omitted discount stage, simple vs. weighted average, off-by-one, inverted ratio).
- Zero `eval`; 100% deterministic given a `random.Random` seed.
"""

from __future__ import annotations

import itertools
import math
import random
from typing import Any

from app.services.aptitude_generators import GeneratedQuestion


def _mcq_from_numeric(
    rng: random.Random,
    correct_val: float,
    mistake_vals: list[float],
    *,
    fmt: str = "{:.2f}",
    suffix: str = "",
) -> tuple[list[tuple[str, str, bool]], dict[str, Any]]:
    """Build 4 unique, tightly plausible options from the exact answer + common mistakes."""
    def _render(v: float) -> str:
        rounded = round(v, 2)
        if abs(rounded - round(rounded)) < 1e-6:
            return f"{round(rounded)}{suffix}"
        return f"{fmt.format(rounded)}{suffix}"

    correct_lbl = _render(correct_val)
    distractors: list[str] = []
    seen = {correct_lbl}
    for m in mistake_vals:
        if not math.isfinite(m) or m < -1e9:
            continue
        lbl = _render(m)
        if lbl not in seen:
            seen.add(lbl)
            distractors.append(lbl)

    # Tight plausible fallback offsets only if mistake collisions shrink options below 3
    for factor in (0.92, 1.08, 0.85, 1.15, 0.95, 1.05):
        if len(distractors) >= 3:
            break
        cand = correct_val * factor if abs(correct_val) >= 5 else correct_val + (factor - 1.0) * 10
        lbl = _render(cand)
        if lbl not in seen:
            seen.add(lbl)
            distractors.append(lbl)
    for delta in (1, -1, 2, -2, 3, 4, 5):
        if len(distractors) >= 3:
            break
        cand = correct_val + delta
        if cand < 0 and correct_val >= 0:
            continue
        lbl = _render(cand)
        if lbl not in seen:
            seen.add(lbl)
            distractors.append(lbl)

    labels = [correct_lbl, *distractors[:3]]
    rng.shuffle(labels)
    keys = ["A", "B", "C", "D"]
    opts = [(k, lbl, lbl == correct_lbl) for k, lbl in zip(keys, labels, strict=True)]
    c_key = next(k for k, _l, ok in opts if ok)
    return opts, {"key": c_key, "value": correct_lbl}


def _mcq_from_texts(
    rng: random.Random,
    correct_text: str,
    distractors: list[str],
) -> tuple[list[tuple[str, str, bool]], dict[str, Any]]:
    uniq: list[str] = []
    seen = {correct_text.strip().casefold()}
    for d in distractors:
        dc = d.strip()
        if dc and dc.casefold() not in seen:
            seen.add(dc.casefold())
            uniq.append(dc)
    labels = [correct_text.strip(), *uniq[:3]]
    rng.shuffle(labels)
    keys = ["A", "B", "C", "D"]
    opts = [(k, lbl, lbl == correct_text.strip()) for k, lbl in zip(keys, labels, strict=True)]
    c_key = next(k for k, _l, ok in opts if ok)
    return opts, {"key": c_key, "value": correct_text.strip()}


# ============================================================================
# QUANTITATIVE APTITUDE (Multi-step, constrained, D3-D5)
# ============================================================================


def gen_comp_dishonest_markup_discount(rng: random.Random) -> GeneratedQuestion:
    markup = rng.choice([25, 30, 35, 40, 50, 60])
    disc1 = rng.choice([10, 12, 15, 20])
    disc2 = rng.choice([5, 8, 10])
    weight_g = rng.choice([750, 800, 850, 900])
    # Effective selling revenue per 1 kg cost:
    mp = 1.0 + markup / 100.0
    sp_nominal = mp * (1.0 - disc1 / 100.0) * (1.0 - disc2 / 100.0)
    effective_ratio = sp_nominal * (1000.0 / weight_g)
    net_pct = (effective_ratio - 1.0) * 100.0
    # Common mistakes: ignoring weight fraud, using additive discounts, forgetting 2nd discount
    m_no_weight = (sp_nominal - 1.0) * 100.0
    m_additive = ((mp * (1.0 - (disc1 + disc2) / 100.0)) * (1000.0 / weight_g) - 1.0) * 100.0
    m_one_disc = ((mp * (1.0 - disc1 / 100.0)) * (1000.0 / weight_g) - 1.0) * 100.0
    opts, ans = _mcq_from_numeric(rng, net_pct, [m_no_weight, m_additive, m_one_disc], suffix="%")
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="profit-and-loss",
        subtopic="Marked Price & Dishonest Dealer",
        difficulty=4,
        question_type="mcq",
        prompt=(
            f"A wholesaler marks goods {markup}% above cost price, then grants two successive "
            f"discounts of {disc1}% and {disc2}% to a retailer. In addition, the wholesaler uses "
            f"a faulty scale that delivers only {weight_g} g for every 1 kg billed. What is the "
            f"wholesaler's actual net profit/loss percentage (rounded to 2 decimal places)?"
        ),
        options=opts,
        correct_answer=ans,
        explanation=(
            f"1) Take CP of 1000 g = 100 units. Marked price = 100 × {mp:.2f} = {mp*100:.2f}. "
            f"2) After successive discounts {disc1}% and {disc2}%, billed SP = "
            f"{mp*100:.2f} × {1 - disc1/100:.2f} × {1 - disc2/100:.2f} = {sp_nominal*100:.2f}. "
            f"3) Because only {weight_g} g is actually delivered, actual CP = {weight_g/10:.1f} units. "
            f"4) Actual ratio = ({sp_nominal*100:.2f} / {weight_g/10:.1f}) = {effective_ratio:.4f}, "
            f"yielding net profit/loss = {net_pct:.2f}%."
        ),
        alternative_methods=[
            "Use multiplicative factor chain: (1 + markup)(1 - d1)(1 - d2)(1000 / delivered_g) - 1."
        ],
        shortcut_methods=["Never add successive discounts linearly; multiply their retention factors."],
        concept_tags=["successive-discounts", "marked-price", "faulty-weight", "multi-stage"],
        estimated_seconds=105,
        template_slug="comp-quant-markup-fraud-d4",
        generation_params={"markup": markup, "disc1": disc1, "disc2": disc2, "weight_g": weight_g},
    )


def gen_comp_variable_work_departure(rng: random.Random) -> GeneratedQuestion:
    a_days = rng.choice([12, 15, 16, 18, 20, 24])
    b_days = rng.choice([15, 18, 20, 24, 30, 36])
    while b_days == a_days:
        b_days = rng.choice([20, 24, 30, 36])
    c_days = rng.choice([24, 30, 36, 40, 45])
    while c_days in (a_days, b_days):
        c_days += 6
    x = rng.randint(2, 4)  # A leaves after x days
    y = rng.randint(2, 4)  # B leaves y days before completion
    # Total work = 1: A works x days, C works T days, B works (T - y) days
    # x/a + (T-y)/b + T/c = 1 => T*(1/b + 1/c) = 1 - x/a + y/b
    rhs = 1.0 - x / a_days + y / b_days
    rate_bc = 1.0 / b_days + 1.0 / c_days
    total_t = rhs / rate_bc
    if total_t <= max(x, y) + 1:
        x = 2
        y = 2
        rhs = 1.0 - x / a_days + y / b_days
        total_t = rhs / rate_bc
    # Common mistakes: subtracting y instead of adding, ignoring A's work, assuming all 3 work throughout
    m_sub_y = (1.0 - x / a_days - y / b_days) / rate_bc
    m_all_three = 1.0 / (1.0 / a_days + 1.0 / b_days + 1.0 / c_days)
    m_a_stay = (1.0 + y / b_days) / (1.0 / a_days + rate_bc)
    opts, ans = _mcq_from_numeric(rng, total_t, [m_sub_y, m_all_three, m_a_stay], suffix=" days")
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="time-and-work",
        subtopic="Variable Efficiency & Mid-Task Departure",
        difficulty=4,
        question_type="mcq",
        prompt=(
            f"Engineers A, B, and C can individually complete a migration in {a_days}, {b_days}, "
            f"and {c_days} days respectively. All three start together, but A leaves after {x} days, "
            f"and B leaves {y} days before the migration actually finishes, while C works until completion. "
            f"In how many total days is the migration completed (rounded to 2 decimal places)?"
        ),
        options=opts,
        correct_answer=ans,
        explanation=(
            f"1) Let total duration be T days. A works {x} days, B works (T - {y}) days, and C works T days. "
            f"2) Equation: {x}/{a_days} + (T - {y})/{b_days} + T/{c_days} = 1. "
            f"3) Rearranging: T × (1/{b_days} + 1/{c_days}) = 1 - {x}/{a_days} + {y}/{b_days} = {rhs:.4f}. "
            f"4) Dividing by {rate_bc:.5f} gives T = {total_t:.2f} days."
        ),
        alternative_methods=[
            "Assume total work = LCM(a, b, c) units; add B's missing y days of work to the target so B+C work all T days."
        ],
        shortcut_methods=["If someone leaves y days before completion, add y days of their work to the total work."],
        concept_tags=["variable-work-rate", "mid-task-departure", "linear-equation"],
        estimated_seconds=110,
        template_slug="comp-quant-work-departure-d4",
        generation_params={"a": a_days, "b": b_days, "c": c_days, "x": x, "y": y},
    )


def gen_comp_pipe_leak_delay(rng: random.Random) -> GeneratedQuestion:
    p1 = rng.choice([10, 12, 15, 16, 18, 20])
    p2 = rng.choice([15, 20, 24, 30, 36])
    while p2 == p1:
        p2 = rng.choice([24, 30, 36])
    leak = rng.choice([24, 30, 36, 40, 48])
    while leak <= min(p1, p2):
        leak += 12
    fill_rate = 1.0 / p1 + 1.0 / p2
    net_rate = fill_rate - 1.0 / leak
    if net_rate <= 0.01:
        leak = max(p1, p2) * 2
        net_rate = fill_rate - 1.0 / leak
    # Both inlets run until tank is 1/3 full; then leak activates!
    t1 = (1.0 / 3.0) / fill_rate
    t2 = (2.0 / 3.0) / net_rate
    total_h = t1 + t2
    m_leak_always = 1.0 / net_rate
    m_no_leak = 1.0 / fill_rate
    m_half = 0.5 / fill_rate + 0.5 / net_rate
    opts, ans = _mcq_from_numeric(rng, total_h, [m_leak_always, m_no_leak, m_half], suffix=" hrs")
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="pipes-and-cisterns",
        subtopic="Delayed Leak Activation",
        difficulty=3,
        question_type="mcq",
        prompt=(
            f"Two inlet pipes fill a reservoir in {p1} hours and {p2} hours respectively. Both start "
            f"filling the empty reservoir together, but a crack at one-third of the reservoir's height "
            f"begins leaking water once the level reaches 1/3 full. Alone, the crack can empty a full "
            f"reservoir in {leak} hours. What is the total time required to fill the reservoir completely?"
        ),
        options=opts,
        correct_answer=ans,
        explanation=(
            f"1) Combined inlet rate = 1/{p1} + 1/{p2} = {fill_rate:.5f}/hr. "
            f"2) Bottom 1/3 fills with no leak in t1 = (1/3) / {fill_rate:.5f} = {t1:.2f} hrs. "
            f"3) Above 1/3, net rate = {fill_rate:.5f} - 1/{leak} = {net_rate:.5f}/hr. "
            f"4) Remaining 2/3 takes t2 = (2/3) / {net_rate:.5f} = {t2:.2f} hrs. "
            f"5) Total time = {t1:.2f} + {t2:.2f} = {total_h:.2f} hrs."
        ),
        alternative_methods=["Split tank capacity into 3 equal zones (LCM-scaled units)."],
        shortcut_methods=["Always segment tank problems at the exact height where a leak or pipe toggles."],
        concept_tags=["delayed-leak", "segmented-rate", "pipes-and-cisterns"],
        estimated_seconds=95,
        template_slug="comp-quant-pipe-leak-d3",
        generation_params={"p1": p1, "p2": p2, "leak": leak},
    )


def gen_comp_conditional_bayes(rng: random.Random) -> GeneratedQuestion:
    # Two manufacturing lines A and B produce chips with defect rates
    share_a = rng.choice([40, 45, 55, 60, 65, 70])
    share_b = 100 - share_a
    def_a = rng.choice([2, 3, 4, 5])
    def_b = rng.choice([4, 5, 6, 8, 10])
    while def_b == def_a:
        def_b += 2
    p_a_def = (share_a / 100.0) * (def_a / 100.0)
    p_b_def = (share_b / 100.0) * (def_b / 100.0)
    p_def = p_a_def + p_b_def
    ans_pct = (p_a_def / p_def) * 100.0
    # Common mistakes: unweighted defect ratio, raw prior share_a, forgetting prior in denominator
    m_unweighted = (def_a / (def_a + def_b)) * 100.0
    m_prior = float(share_a)
    m_complement = 100.0 - ans_pct
    opts, ans = _mcq_from_numeric(rng, ans_pct, [m_unweighted, m_prior, m_complement], suffix="%")
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="probability",
        subtopic="Bayes Theorem & Conditional Probability",
        difficulty=5,
        question_type="mcq",
        prompt=(
            f"A semiconductor fab runs two lines: Line A produces {share_a}% of all chips with a "
            f"{def_a}% defect rate, while Line B produces the remaining {share_b}% with a {def_b}% "
            f"defect rate. If a randomly inspected chip is found to be defective, what is the "
            f"probability (in %) that it originated from Line A?"
        ),
        options=opts,
        correct_answer=ans,
        explanation=(
            f"1) Joint P(A ∩ D) = {share_a/100:.2f} × {def_a/100:.2f} = {p_a_def:.5f}. "
            f"2) Joint P(B ∩ D) = {share_b/100:.2f} × {def_b/100:.2f} = {p_b_def:.5f}. "
            f"3) Total P(D) = {p_def:.5f}. "
            f"4) By Bayes' rule, P(A | D) = P(A ∩ D) / P(D) = {ans_pct:.2f}%."
        ),
        alternative_methods=["Assume 10,000 chips: count defective chips from each line directly as integers."],
        shortcut_methods=["Use a 10,000-unit tree table to avoid decimal mistakes under exam pressure."],
        concept_tags=["bayes-theorem", "conditional-probability", "joint-probability"],
        estimated_seconds=110,
        template_slug="comp-quant-bayes-d5",
        generation_params={"share_a": share_a, "def_a": def_a, "def_b": def_b},
    )


def gen_comp_repeated_dilution(rng: random.Random) -> GeneratedQuestion:
    vol = rng.choice([40, 50, 60, 80, 100])
    removed = rng.choice([5, 8, 10, 12, 15, 20])
    while removed >= vol * 0.45:
        removed -= 5
    steps = rng.choice([2, 3, 4])
    rem_ratio = (1.0 - removed / vol) ** steps
    rem_pure = vol * rem_ratio
    pct_pure = rem_ratio * 100.0
    m_linear = max(1.0, (1.0 - (removed * steps) / vol) * 100.0)
    m_one_less = ((1.0 - removed / vol) ** (steps - 1)) * 100.0
    m_water = 100.0 - pct_pure
    opts, ans = _mcq_from_numeric(rng, pct_pure, [m_linear, m_one_less, m_water], suffix="%")
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="mixture-and-alligation",
        subtopic="Repeated Dilution",
        difficulty=4,
        question_type="mcq",
        prompt=(
            f"A reactor tank holds {vol} L of pure chemical solvent. In one cycle, {removed} L of the "
            f"solution is drawn out and replaced with water. This exact draw-and-replace cycle is "
            f"performed {steps} times in total. What percentage of the final mixture is still pure solvent?"
        ),
        options=opts,
        correct_answer=ans,
        explanation=(
            f"1) Each cycle retains a fraction (1 - {removed}/{vol}) = {1 - removed/vol:.4f} of the solvent. "
            f"2) After {steps} cycles, remaining fraction = ({1 - removed/vol:.4f})^{steps} = {rem_ratio:.5f}. "
            f"3) Pure solvent volume = {rem_pure:.2f} L out of {vol} L, which is {pct_pure:.2f}%."
        ),
        alternative_methods=["Iterate step by step tracking pure solvent left after each draw."],
        shortcut_methods=["Formula: Final Concentration = Initial × (1 - withdrawn / total)^n."],
        concept_tags=["repeated-dilution", "compound-decay", "mixture"],
        estimated_seconds=85,
        template_slug="comp-quant-dilution-d4",
        generation_params={"vol": vol, "removed": removed, "steps": steps},
    )


def gen_comp_pnc_restriction(rng: random.Random) -> GeneratedQuestion:
    # Men + Women in a row where NO two women sit together, OR specific committee with at least 2 women
    mode = rng.choice(["gap", "committee"])
    if mode == "gap":
        m = rng.randint(4, 6)
        w = rng.randint(2, min(4, m))
        # Arrange m men in m! ways, choose w gaps from (m+1) and arrange w women: P(m+1, w)
        ans_val = math.factorial(m) * math.perm(m + 1, w)
        m_all = math.factorial(m + w)
        m_together = math.factorial(m + 1) * math.factorial(w)
        m_no_order_w = math.factorial(m) * math.comb(m + 1, w)
        opts, ans = _mcq_from_numeric(rng, float(ans_val), [float(m_all), float(m_together), float(m_no_order_w)], fmt="{:.0f}")
        return GeneratedQuestion(
            category_slug="quantitative-aptitude",
            topic_slug="permutations-and-combinations",
            subtopic="Gap Method & Non-Adjacent Constraints",
            difficulty=4,
            question_type="mcq",
            prompt=(
                f"In how many distinct ways can {m} backend engineers and {w} security analysts be "
                f"seated in a single row of {m + w} chairs so that no two security analysts sit adjacent?"
            ),
            options=opts,
            correct_answer=ans,
            explanation=(
                f"1) Seat the {m} backend engineers first in {m}! = {math.factorial(m)} ways. "
                f"2) This creates {m + 1} gaps (including both ends). "
                f"3) Select and arrange the {w} security analysts in those gaps in P({m+1}, {w}) = {math.perm(m+1, w)} ways. "
                f"4) Total arrangements = {math.factorial(m)} × {math.perm(m+1, w)} = {ans_val}."
            ),
            alternative_methods=["For w = 2, verify via Total - Together = (m+2)! - (m+1)!×2!."],
            shortcut_methods=["Use the Gap Method whenever items must never be adjacent."],
            concept_tags=["gap-method", "non-adjacent", "permutations"],
            estimated_seconds=90,
            template_slug="comp-quant-pnc-gap-d4",
            generation_params={"m": m, "w": w},
        )
    men = rng.randint(4, 6)
    women = rng.randint(3, 5)
    k = rng.choice([4, 5])
    # Committee of size k with AT LEAST 2 women and AT LEAST 1 man
    total_valid = sum(
        math.comb(women, wi) * math.comb(men, k - wi)
        for wi in range(2, min(women, k - 1) + 1)
    )
    m_unrestricted = math.comb(men + women, k)
    m_exact_2 = math.comb(women, 2) * math.comb(men, k - 2)
    m_no_man_cap = sum(
        math.comb(women, wi) * math.comb(men, k - wi)
        for wi in range(2, min(women, k) + 1)
    )
    opts, ans = _mcq_from_numeric(rng, float(total_valid), [float(m_unrestricted), float(m_exact_2), float(m_no_man_cap)], fmt="{:.0f}")
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="permutations-and-combinations",
        subtopic="Restricted Selection",
        difficulty=4,
        question_type="mcq",
        prompt=(
            f"From a pool of {men} male and {women} female finalists, a panel of {k} members must be "
            f"selected containing at least 2 women and at least 1 man. How many distinct panels are possible?"
        ),
        options=opts,
        correct_answer=ans,
        explanation=(
            f"Partition valid counts of women w ∈ [2, min({women}, {k-1})]: "
            + " + ".join(
                f"C({women},{wi})×C({men},{k-wi})={math.comb(women, wi)*math.comb(men, k-wi)}"
                for wi in range(2, min(women, k - 1) + 1)
            )
            + f" = {total_valid} panels."
        ),
        alternative_methods=["Subtract forbidden cases (0 women, 1 woman, 0 men) from C(total, k)."],
        shortcut_methods=["Check if complement counting has fewer cases than direct summation."],
        concept_tags=["combinations", "at-least-constraint", "casework"],
        estimated_seconds=95,
        template_slug="comp-quant-pnc-committee-d4",
        generation_params={"men": men, "women": women, "k": k},
    )


def gen_comp_ci_si_3yr(rng: random.Random) -> GeneratedQuestion:
    rate = rng.choice([5, 8, 10, 12, 15, 20])
    principal = rng.choice([8000, 10000, 12500, 15000, 16000, 20000, 25000])
    r = rate / 100.0
    diff_3 = principal * (r**2) * (3.0 + r)
    diff_2 = principal * (r**2)
    # Ask for Principal given diff_3 (working backward!)
    m_2yr_back = diff_3 / (r**2)
    m_3_only = diff_3 / (3.0 * r**2)
    m_wrong_pow = diff_3 / (r * (3.0 + r))
    opts, ans = _mcq_from_numeric(rng, float(principal), [m_2yr_back, m_3_only, m_wrong_pow], fmt="{:.0f}")
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="compound-interest",
        subtopic="3-Year CI vs SI Difference (Reverse Solve)",
        difficulty=4,
        question_type="mcq",
        prompt=(
            f"The difference between compound interest (compounded annually) and simple interest "
            f"on a certain principal at {rate}% per annum for 3 years is ₹{diff_3:.2f}. Working backward, "
            f"what is the principal sum (in ₹)?"
        ),
        options=opts,
        correct_answer=ans,
        explanation=(
            f"1) For 3 years, CI - SI = P × (r/100)^2 × (3 + r/100). "
            f"2) With r = {rate}, (r/100)^2 × (3 + r/100) = {r**2 * (3 + r):.6f}. "
            f"3) Principal P = {diff_3:.2f} / {r**2 * (3 + r):.6f} = ₹{principal}. "
            f"(By contrast, the 2-year gap formula P×r² would give ₹{diff_2:.2f} for this principal.)"
        ),
        alternative_methods=["Set P = 100^3 units or expand (1+r)^3 - (1+3r) = 3r^2 + r^3."],
        shortcut_methods=["Memorize CI3 - SI3 = P·r²·(3 + r) where r = R/100."],
        concept_tags=["reverse-solve", "ci-vs-si", "compound-interest"],
        estimated_seconds=90,
        template_slug="comp-quant-ci-si-3yr-d4",
        generation_params={"rate": rate, "principal": principal},
    )


def gen_comp_relative_speed_meeting(rng: random.Random) -> GeneratedQuestion:
    s1 = rng.choice([40, 45, 50, 54, 60, 72])
    s2 = rng.choice([30, 36, 45, 50, 60])
    while s2 == s1:
        s2 += 10
    head_start_min = rng.choice([30, 45, 60, 90])
    head_start_hr = head_start_min / 60.0
    dist_gap = rng.choice([60, 90, 120, 150, 180])
    total_d = int(s1 * head_start_hr + dist_gap)
    # Train A leaves first; after head_start_hr, Train B leaves from opposite end
    t_after = (total_d - s1 * head_start_hr) / (s1 + s2)
    dist_from_a = s1 * (head_start_hr + t_after)
    m_no_head = total_d * s1 / (s1 + s2)
    m_from_b = total_d - dist_from_a
    m_time_only = (head_start_hr + t_after) * s2
    opts, ans = _mcq_from_numeric(rng, dist_from_a, [m_no_head, m_from_b, m_time_only], suffix=" km")
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="speed-time-and-distance",
        subtopic="Opposite Direction with Staggered Start",
        difficulty=3,
        question_type="mcq",
        prompt=(
            f"Station X and Station Y are {total_d} km apart. Train A departs X toward Y at {s1} km/h. "
            f"{head_start_min} minutes later, Train B departs Y toward X at {s2} km/h. At what distance "
            f"from Station X do the two trains meet?"
        ),
        options=opts,
        correct_answer=ans,
        explanation=(
            f"1) In the first {head_start_hr:.2f} hr, Train A covers {s1 * head_start_hr:.1f} km. "
            f"2) Remaining separation = {total_d - s1 * head_start_hr:.1f} km. "
            f"3) Relative speed = {s1} + {s2} = {s1 + s2} km/h, so they meet {t_after:.2f} hr after B departs. "
            f"4) Total distance from X = {s1} × ({head_start_hr:.2f} + {t_after:.2f}) = {dist_from_a:.2f} km."
        ),
        alternative_methods=["Set meeting time t from A's departure: s1·t + s2·(t - Δt) = D."],
        shortcut_methods=["Compute remaining gap at the moment the second train departs, then divide by s1 + s2."],
        concept_tags=["relative-speed", "staggered-start", "opposite-direction"],
        estimated_seconds=85,
        template_slug="comp-quant-staggered-meet-d3",
        generation_params={"s1": s1, "s2": s2, "head_start_min": head_start_min, "total_d": total_d},
    )


def gen_comp_recurring_decimal(rng: random.Random) -> GeneratedQuestion:
    # Convert 0.ab(c) recurring decimal to exact lowest fraction p/q and ask p + q
    a = rng.randint(1, 7)
    b = rng.randint(0, 8)
    c = rng.randint(1, 9)
    # 0.a(bc) repeating 2 digits: (100*a + 10*b + c - a) / 990
    num = (100 * a + 10 * b + c) - a
    den = 990
    g = math.gcd(num, den)
    p, q = num // g, den // g
    ans_sum = p + q
    m_999 = ((100 * a + 10 * b + c) // math.gcd(100 * a + 10 * b + c, 999)) + (999 // math.gcd(100 * a + 10 * b + c, 999))
    m_no_sub = (100 * a + 10 * b + c) // math.gcd(100 * a + 10 * b + c, 990) + 990 // math.gcd(100 * a + 10 * b + c, 990)
    opts, ans = _mcq_from_numeric(rng, float(ans_sum), [float(m_999), float(m_no_sub), float(ans_sum + 9)], fmt="{:.0f}")
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="fractions-and-decimals",
        subtopic="Mixed Recurring Decimals",
        difficulty=3,
        question_type="mcq",
        prompt=(
            f"Express the mixed recurring decimal 0.{a}{b}{c}{b}{c}{b}{c}... (where the block '{b}{c}' repeats indefinitely) "
            f"as a fraction p/q in lowest terms. What is the value of p + q?"
        ),
        options=opts,
        correct_answer=ans,
        explanation=(
            f"1) Let x = 0.{a}{b}{c}{b}{c}... Then 10x = {a}.{b}{c}{b}{c}... and 1000x = {a}{b}{c}.{b}{c}{b}{c}... "
            f"2) Subtracting gives 990x = {100*a + 10*b + c} - {a} = {num}. "
            f"3) Dividing numerator and denominator by gcd({num}, 990) = {g} gives {p}/{q}. "
            f"4) Therefore p + q = {p} + {q} = {ans_sum}."
        ),
        alternative_methods=["Formula: (full digits - non-repeating prefix) / (9 per repeating digit, 0 per non-repeating digit)."],
        shortcut_methods=["Always reduce by gcd before summing numerator and denominator."],
        concept_tags=["recurring-decimal", "gcd-reduction", "fractions"],
        estimated_seconds=75,
        template_slug="comp-quant-recurring-d3",
        generation_params={"a": a, "b": b, "c": c},
    )


def gen_comp_data_sufficiency(rng: random.Random) -> GeneratedQuestion:
    scenarios: list[dict[str, Any]] = [
        {
            "prompt": (
                "Is integer n divisible by 6?\n"
                "Statement I: n is divisible by 18.\n"
                "Statement II: n + 3 is an odd integer."
            ),
            "correct": "Statement I alone is sufficient, but Statement II alone is not.",
            "explanation": (
                "Statement I: Every multiple of 18 is divisible by 2 and 3, hence by 6 (sufficient). "
                "Statement II: n + 3 is odd ⇒ n is even, which does not ensure divisibility by 3 (e.g., n=4 fails, n=6 passes). "
                "Therefore Statement I alone is sufficient."
            ),
            "diff": 3,
        },
        {
            "prompt": (
                "What is the unique value of x + y?\n"
                "Statement I: 2x + 3y = 19, where x and y are positive integers.\n"
                "Statement II: x > y."
            ),
            "correct": "Both statements together are NOT sufficient.",
            "explanation": (
                "Statement I over positive integers yields (x, y) ∈ {(2, 5), (5, 3), (8, 1)}, giving sums {7, 8, 9} (not unique). "
                "Statement II (x > y) narrows to {(5, 3), (8, 1)}, which still yields two distinct sums (8 and 9). "
                "Therefore even both statements together are NOT sufficient."
            ),
            "diff": 4,
        },
        {
            "prompt": (
                "What is the exact value of real number x?\n"
                "Statement I: x² - 7x + 12 = 0.\n"
                "Statement II: |x - 4| = 1."
            ),
            "correct": "Both statements together are sufficient, but neither alone is sufficient.",
            "explanation": (
                "Statement I gives x ∈ {3, 4} (two values, not sufficient). "
                "Statement II gives x ∈ {3, 5} (two values, not sufficient). "
                "Together, their intersection is {3, 4} ∩ {3, 5} = {3}, determining x uniquely."
            ),
            "diff": 5,
        },
        {
            "prompt": (
                "Is the average of five distinct positive integers greater than 12?\n"
                "Statement I: The median of the five integers is 15.\n"
                "Statement II: The smallest of the five integers is 10."
            ),
            "correct": "Both statements together are sufficient, but neither alone is sufficient.",
            "explanation": (
                "Statement I: Smallest valid set is {1, 2, 15, 16, 17} (avg 10.2 < 12); largest exceeds 12 (not sufficient). "
                "Statement II: {10, 11, 12, 13, 14} has avg 12 (not > 12); {10, 11, 12, 13, 20} has avg 13.2 > 12 (not sufficient). "
                "Together, the minimum possible set is {10, 11, 15, 16, 17} (sum = 69, avg = 13.8 > 12), which is strictly > 12."
            ),
            "diff": 5,
        },
        {
            "prompt": (
                "What is the profit percentage earned on selling a laptop?\n"
                "Statement I: The marked price is 40% above the cost price.\n"
                "Statement II: A discount of 20% is offered on the marked price."
            ),
            "correct": "Both statements together are sufficient, but neither alone is sufficient.",
            "explanation": (
                "Statement I gives MP = 1.40·CP (no SP). Statement II gives SP = 0.80·MP (no CP). "
                "Together, SP = 0.80 × 1.40 × CP = 1.12·CP ⇒ exact profit = 12% regardless of absolute CP."
            ),
            "diff": 3,
        },
        {
            "prompt": (
                "Are positive integers a and b coprime (gcd(a, b) = 1)?\n"
                "Statement I: a - b = 1.\n"
                "Statement II: a × b is divisible by 6."
            ),
            "correct": "Statement I alone is sufficient, but Statement II alone is not.",
            "explanation": (
                "Statement I: Any two consecutive integers share no common divisor > 1, so gcd(a, b) = 1 always (sufficient). "
                "Statement II: (2, 3) are coprime while (2, 6) are not (not sufficient)."
            ),
            "diff": 4,
        },
        {
            "prompt": (
                "What is the length of Train A?\n"
                "Statement I: Train A crosses a signal pole in 12 seconds.\n"
                "Statement II: Train A crosses a 240 m platform in 24 seconds."
            ),
            "correct": "Both statements together are sufficient, but neither alone is sufficient.",
            "explanation": (
                "Statement I: L/v = 12 (two unknowns). Statement II: (L + 240)/v = 24 (two unknowns). "
                "Together: subtracting gives 240/v = 12 ⇒ v = 20 m/s ⇒ L = 240 m (sufficient)."
            ),
            "diff": 3,
        },
    ]
    sc = rng.choice(scenarios)
    correct_text = sc["correct"]
    all_opts = [
        "Statement I alone is sufficient, but Statement II alone is not.",
        "Statement II alone is sufficient, but Statement I alone is not.",
        "Both statements together are sufficient, but neither alone is sufficient.",
        "Each statement alone is sufficient.",
        "Both statements together are NOT sufficient.",
    ]
    distractors = [o for o in all_opts if o != correct_text]
    rng.shuffle(distractors)
    opts, ans = _mcq_from_texts(rng, correct_text, distractors[:3])
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="data-sufficiency",
        subtopic="Two-Statement Sufficiency Analysis",
        difficulty=int(sc["diff"]),
        question_type="mcq",
        prompt=sc["prompt"],
        options=opts,
        correct_answer=ans,
        explanation=sc["explanation"],
        alternative_methods=["Always test counterexamples before marking a statement sufficient."],
        shortcut_methods=["Check each statement in complete isolation — never carry over assumptions from I to II."],
        concept_tags=["data-sufficiency", "uniqueness-check", "constraint-analysis"],
        estimated_seconds=105,
        template_slug=f"comp-quant-ds-{scenarios.index(sc)}",
        generation_params={"scenario_idx": scenarios.index(sc)},
    )


def gen_comp_algebra_system(rng: random.Random) -> GeneratedQuestion:
    # Parametric quadratic / sum of roots / constraint problem
    r1 = rng.randint(2, 9)
    r2 = rng.randint(r1 + 1, 14)
    k = rng.choice([2, 3])
    # x^2 - (r1+r2)x + r1*r2 = 0 -> ask value of (r1^k + r2^k) / (r1 + r2) or r1^2 + r2^2 - r1*r2
    b = -(r1 + r2)
    c = r1 * r2
    s1 = r1 + r2
    p = r1 * r2
    if k == 2:
        val = r1**2 + r2**2 - p
        ask = "α² + β² - αβ"
        formula = "(α + β)² - 3αβ"
        m1 = s1**2 - 2 * p
        m2 = s1**2 + p
        m3 = s1**2 - p
    else:
        val = r1**3 + r2**3
        ask = "α³ + β³"
        formula = "(α + β)³ - 3αβ(α + β)"
        m1 = s1**3 - 2 * p * s1
        m2 = s1**3 + 3 * p * s1
        m3 = s1**3 - p * s1
    opts, ans = _mcq_from_numeric(rng, float(val), [float(m1), float(m2), float(m3)], fmt="{:.0f}")
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="algebra",
        subtopic="Vieta Relations & Symmetric Expressions",
        difficulty=4,
        question_type="mcq",
        prompt=(
            f"If α and β are the roots of the quadratic equation x² - {-b}x + {c} = 0, "
            f"what is the exact value of {ask}?"
        ),
        options=opts,
        correct_answer=ans,
        explanation=(
            f"1) By Vieta's formulas, α + β = {s1} and αβ = {p}. "
            f"2) Rewrite {ask} = {formula}. "
            f"3) Substituting α + β = {s1} and αβ = {p} yields {val}."
        ),
        alternative_methods=[f"Directly factoring gives roots {r1} and {r2}, verifying {ask} = {val}."],
        shortcut_methods=["Use symmetric identities instead of solving the quadratic formula."],
        concept_tags=["vieta-formulas", "symmetric-roots", "quadratic"],
        estimated_seconds=80,
        template_slug="comp-quant-vieta-d4",
        generation_params={"r1": r1, "r2": r2, "k": k},
    )


def gen_comp_geometry_composite(rng: random.Random) -> GeneratedQuestion:
    # Circle inscribed inside square / shaded corner area / frustum-style ratio
    side = rng.choice([14, 21, 28, 35, 42])
    r = side / 2.0
    # Use pi = 22/7 so exact clean arithmetic!
    sq_area = side * side
    circle_area = (22.0 / 7.0) * r * r
    shaded = sq_area - circle_area
    # Common mistakes: using r = side, using circumference, half area
    m_wrong_r = sq_area - (22.0 / 7.0) * side * side
    m_circ = sq_area - 2 * (22.0 / 7.0) * r
    m_half = circle_area / 2.0
    opts, ans = _mcq_from_numeric(rng, shaded, [abs(m_wrong_r), abs(m_circ), m_half], suffix=" cm²")
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="mensuration",
        subtopic="Inscribed Shapes & Shaded Area",
        difficulty=3,
        question_type="mcq",
        prompt=(
            f"A circular metal disc of maximum possible radius is cut out from a square steel plate "
            f"of side {side} cm. Taking π = 22/7, what is the combined area of the four remaining corner scraps?"
        ),
        options=opts,
        correct_answer=ans,
        explanation=(
            f"1) Maximum inscribed radius r = side/2 = {r:.1f} cm. "
            f"2) Square area = {side}² = {sq_area:.2f} cm². "
            f"3) Disc area = (22/7) × {r:.1f}² = {circle_area:.2f} cm². "
            f"4) Remaining scrap area = {sq_area:.2f} - {circle_area:.2f} = {shaded:.2f} cm²."
        ),
        alternative_methods=["Fraction left un-cut is always (1 - π/4) ≈ 21.43% of the square."],
        shortcut_methods=["Use the constant 3/14 × side² when π = 22/7."],
        concept_tags=["inscribed-circle", "composite-area", "mensuration"],
        estimated_seconds=70,
        template_slug="comp-quant-inscribed-d3",
        generation_params={"side": side},
    )


def gen_comp_remainder_cyclicity(rng: random.Random) -> GeneratedQuestion:
    base = rng.choice([7, 13, 17, 19, 23, 29])
    mod = rng.choice([5, 6, 7, 8, 9, 11])
    while base % mod in (0, 1):
        mod = rng.choice([5, 7, 9, 11])
    exp = rng.randint(43, 189)
    ans_val = pow(base, exp, mod)
    rem_base = base % mod
    # Distractors from common off-by-one exponent errors
    wrong_vals = [
        (pow(base, exp - 1, mod)),
        (pow(base, exp + 1, mod)),
        ((rem_base * exp) % mod),
        ((ans_val + 1) % mod),
        ((ans_val + 2) % mod),
    ]
    opts, ans = _mcq_from_numeric(rng, float(ans_val), [float(w) for w in wrong_vals], fmt="{:.0f}")
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="number-systems",
        subtopic="Modular Arithmetic & Cyclicity",
        difficulty=4,
        question_type="mcq",
        prompt=f"What is the remainder when {base}^{exp} is divided by {mod}?",
        options=opts,
        correct_answer=ans,
        explanation=(
            f"1) Reduce base modulo {mod}: {base} ≡ {rem_base} (mod {mod}). "
            f"2) Find the multiplicative cycle of powers of {rem_base} mod {mod} (Euler's totient theorem). "
            f"3) Reducing exponent {exp} modulo the cycle length gives remainder {ans_val}."
        ),
        alternative_methods=["Apply repeated squaring in binary modulo the divisor."],
        shortcut_methods=["Use a^(p-1) ≡ 1 (mod p) for prime p when gcd(a, p) = 1."],
        concept_tags=["modular-arithmetic", "fermat-euler", "cyclicity"],
        estimated_seconds=85,
        template_slug="comp-quant-mod-d4",
        generation_params={"base": base, "exp": exp, "mod": mod},
    )


def gen_comp_logarithm_eq(rng: random.Random) -> GeneratedQuestion:
    # Solve log_b(x + a) + log_b(x - a) = k  => x^2 - a^2 = b^k
    b = rng.choice([2, 3, 4])
    x = rng.choice([5, 7, 9, 11, 13])
    # Pick a such that x^2 - a^2 is an exact power of b? Simpler: solve log_b(x) + log_b(x - d) = k
    p1 = rng.choice([2, 3, 4, 8, 9])
    # Guarantee positive integer roots via b^k = r * (r - d)
    k = rng.choice([2, 3, 4])
    target = b**k
    divisors = [d for d in range(1, target) if target % d == 0 and target // d > d]
    pair_r = rng.choice(divisors)
    r_high = max(pair_r, target // pair_r)
    r_low = min(pair_r, target // pair_r)
    diff = r_high - r_low
    del p1, x
    m_neg = -r_low
    m_both = r_high + r_low
    m_half = r_high - 1 if r_high > 2 else r_high + 2
    opts, ans = _mcq_from_numeric(rng, float(r_high), [float(abs(m_neg)), float(m_both), float(m_half)], fmt="{:.0f}")
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="logarithms",
        subtopic="Logarithmic Equations & Domain Constraints",
        difficulty=4,
        question_type="mcq",
        prompt=(
            f"Find the valid real value of x satisfying log_{b}(x) + log_{b}(x - {diff}) = {k}."
        ),
        options=opts,
        correct_answer=ans,
        explanation=(
            f"1) Combine logs: log_{b}(x(x - {diff})) = {k} ⇒ x(x - {diff}) = {b}^{k} = {target}. "
            f"2) Factoring gives x = {r_high} or x = -{r_low}. "
            f"3) Domain constraint requires x > {diff} (positive arguments inside log), rejecting -{r_low}. "
            f"4) Therefore x = {r_high}."
        ),
        alternative_methods=["Verify by direct substitution: log_{b}({r_high}) + log_{b}({r_low}) = log_{b}({target}) = {k}."],
        shortcut_methods=["Always check extraneous negative roots against logarithm domain constraints."],
        concept_tags=["logarithm-laws", "domain-constraint", "quadratic"],
        estimated_seconds=80,
        template_slug="comp-quant-log-d4",
        generation_params={"b": b, "k": k, "diff": diff, "r_high": r_high},
    )


# ============================================================================
# LOGICAL REASONING (Constraint-Solved Puzzles, Missing Topics, D3-D5)
# ============================================================================


def gen_comp_linear_seating_solved(rng: random.Random) -> GeneratedQuestion:
    names = ["Aarav", "Bhavna", "Chirag", "Divya", "Eshan", "Farah"]
    rng.shuffle(names)
    a, b, c, d, e, f = names
    # Pick a random valid layout and enforce constraints so solution is unique!
    perm = list(names)
    rng.shuffle(perm)
    # Build exact clues from perm
    pos = {person: idx for idx, person in enumerate(perm)}
    left_of_c = perm[pos[c] - 1] if pos[c] > 0 else None
    right_of_a = perm[pos[a] + 1] if pos[a] < 5 else None
    clues = [
        f"{perm[0]} sits at one of the extreme ends (specifically the left end, Seat 1).",
        f"{perm[2]} sits exactly in Seat 3.",
        f"{perm[4]} sits immediately to the right of {perm[3]}.",
        f"{perm[5]} is seated at the extreme right end (Seat 6).",
    ]
    if left_of_c:
        clues.append(f"{left_of_c} sits immediately to the left of {c}.")
    if right_of_a:
        clues.append(f"{a} sits immediately to the left of {right_of_a}.")
    # Verify uniqueness via exhaustive permutation solver
    valid = []
    for p in itertools.permutations(names):
        mp = {person: i for i, person in enumerate(p)}
        if mp[perm[0]] != 0 or mp[perm[2]] != 2 or mp[perm[4]] != mp[perm[3]] + 1 or mp[perm[5]] != 5:
            continue
        if left_of_c and mp[left_of_c] != mp[c] - 1:
            continue
        if right_of_a and mp[a] != mp[right_of_a] - 1:
            continue
        valid.append(p)
    assert len(valid) == 1, f"Expected unique linear seating solution, got {len(valid)}"
    ask_seat = rng.choice([1, 3, 4])  # 0-indexed Seat 2, 4, or 5
    correct_person = valid[0][ask_seat]
    distractors = [p for p in names if p != correct_person]
    rng.shuffle(distractors)
    opts, ans = _mcq_from_texts(rng, correct_person, distractors[:3])
    del b, d, e, f
    return GeneratedQuestion(
        category_slug="logical-reasoning",
        topic_slug="linear-seating-arrangements",
        subtopic="Single Row Facing North (Constraint-Solved)",
        difficulty=4,
        question_type="mcq",
        prompt=(
            "Six analysts — " + ", ".join(names) + " — sit in a straight row facing North (Seats 1 to 6, left to right):\n"
            + "\n".join(f"• {cl}" for cl in clues)
            + f"\nWho sits in Seat {ask_seat + 1}?"
        ),
        options=opts,
        correct_answer=ans,
        explanation=(
            "Solving the constraint system uniquely fixes the row from Seat 1 to Seat 6 as: "
            + " → ".join(f"{i+1}:{person}" for i, person in enumerate(valid[0]))
            + f". Therefore Seat {ask_seat + 1} is occupied by {correct_person}."
        ),
        alternative_methods=["Fix extreme-end anchors first, then slot adjacent pairs into remaining seats."],
        shortcut_methods=["Anchor fixed seat positions before testing relative adjacency clues."],
        concept_tags=["linear-seating", "constraint-solving", "unique-deduction"],
        estimated_seconds=120,
        template_slug="comp-logic-linear-d4",
        generation_params={"ask_seat": ask_seat + 1, "layout": list(valid[0])},
    )


def gen_comp_circular_seating_solved(rng: random.Random) -> GeneratedQuestion:
    names = ["Kabir", "Leela", "Mohan", "Neha", "Omar", "Priya"]
    layout = list(names)
    rng.shuffle(layout)
    # Fix layout[0] at position 0 (12 o'clock) to factor out rotational symmetry;
    # "immediately right" when facing center = counter-clockwise (+1 mod 6)
    clues = [
        f"{layout[0]} is seated facing the center.",
        f"{layout[2]} sits second to the right of {layout[0]}.",
        f"{layout[3]} sits directly opposite {layout[0]}.",
        f"{layout[1]} sits immediately between {layout[0]} and {layout[2]}.",
        f"{layout[4]} sits immediately to the right of {layout[3]}.",
    ]
    # Constraint-solve with rotational symmetry fixed at layout[0]=0
    valid = []
    for rest in itertools.permutations(layout[1:]):
        p = (layout[0], *rest)
        mp = {person: i for i, person in enumerate(p)}
        if mp[layout[2]] != (mp[layout[0]] + 2) % 6:
            continue
        if mp[layout[3]] != (mp[layout[0]] + 3) % 6:
            continue
        if {mp[layout[0]], mp[layout[2]]} != {(mp[layout[1]] - 1) % 6, (mp[layout[1]] + 1) % 6}:
            continue
        if mp[layout[4]] != (mp[layout[3]] + 1) % 6:
            continue
        valid.append(p)
    assert len(valid) == 1, f"Expected unique circular solution, got {len(valid)}"
    target = rng.choice([layout[1], layout[2], layout[4], layout[5]])
    opp_person = valid[0][(valid[0].index(target) + 3) % 6]
    distractors = [p for p in names if p not in (target, opp_person)]
    rng.shuffle(distractors)
    opts, ans = _mcq_from_texts(rng, opp_person, distractors[:3])
    return GeneratedQuestion(
        category_slug="logical-reasoning",
        topic_slug="circular-seating-arrangements",
        subtopic="Circular Facing Center (Opposite Deduction)",
        difficulty=4,
        question_type="mcq",
        prompt=(
            "Six engineers — " + ", ".join(names) + " — sit around a circular table facing the center:\n"
            + "\n".join(f"• {cl}" for cl in clues)
            + f"\nWho sits directly opposite {target}?"
        ),
        options=opts,
        correct_answer=ans,
        explanation=(
            "Fixing rotational symmetry places the seats clockwise/index-ordered (0..5) as: "
            + ", ".join(f"{i}:{p}" for i, p in enumerate(valid[0]))
            + f". Opposite pairs differ by 3 seats, so directly opposite {target} sits {opp_person}."
        ),
        alternative_methods=["Draw a 6-node clock face and mark opposite diameters immediately."],
        shortcut_methods=["Anchor one person at 12 o'clock; opposite seat is always +3 steps away."],
        concept_tags=["circular-seating", "rotational-symmetry", "constraint-solving"],
        estimated_seconds=120,
        template_slug="comp-logic-circular-d4",
        generation_params={"target": target, "layout": list(valid[0])},
    )


def gen_comp_logical_puzzle_scheduling(rng: random.Random) -> GeneratedQuestion:
    # 5 tasks assigned to Mon-Fri under exact constraints (unique solution verified)
    tasks = ["API", "DB", "ML", "SEC", "UI"]
    days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
    perm = list(tasks)
    rng.shuffle(perm)
    clues = [
        f"{perm[0]} is scheduled on Monday.",
        f"{perm[2]} is scheduled immediately after {perm[1]}.",
        f"{perm[4]} is scheduled after {perm[2]}.",
        f"{perm[3]} is NOT scheduled on Tuesday.",
    ]
    valid = []
    for p in itertools.permutations(tasks):
        mp = {t: i for i, t in enumerate(p)}
        if mp[perm[0]] != 0 or mp[perm[2]] != mp[perm[1]] + 1 or mp[perm[4]] <= mp[perm[2]] or mp[perm[3]] == 1:
            continue
        valid.append(p)
    # If more than 1 solution (possible for perm[3] != 1), add direct anchor clue
    if len(valid) != 1:
        clues.append(f"{perm[3]} is scheduled immediately before {perm[4]}.")
        valid = []
        for p in itertools.permutations(tasks):
            mp = {t: i for i, t in enumerate(p)}
            if (
                mp[perm[0]] != 0
                or mp[perm[2]] != mp[perm[1]] + 1
                or mp[perm[4]] <= mp[perm[2]]
                or mp[perm[3]] == 1
                or mp[perm[3]] != mp[perm[4]] - 1
            ):
                continue
            valid.append(p)
    assert len(valid) == 1
    ask_day_idx = rng.choice([1, 2, 3])
    correct_task = valid[0][ask_day_idx]
    distractors = [t for t in tasks if t != correct_task]
    rng.shuffle(distractors)
    opts, ans = _mcq_from_texts(rng, correct_task, distractors[:3])
    return GeneratedQuestion(
        category_slug="logical-reasoning",
        topic_slug=rng.choice(["logical-puzzles", "analytical-reasoning"]),
        subtopic="Sprint Scheduling Constraints",
        difficulty=5,
        question_type="mcq",
        prompt=(
            "Five engineering tracks (API, DB, ML, SEC, UI) are deployed one per day from Monday to Friday:\n"
            + "\n".join(f"• {cl}" for cl in clues)
            + f"\nWhich track is deployed on {days[ask_day_idx]}?"
        ),
        options=opts,
        correct_answer=ans,
        explanation=(
            "Exhaustive elimination yields a single valid schedule: "
            + " → ".join(f"{days[i]}: {t}" for i, t in enumerate(valid[0]))
            + f". Thus {correct_task} deploys on {days[ask_day_idx]}."
        ),
        alternative_methods=["Group adjacent blocks as single composite tokens before slotting remaining days."],
        shortcut_methods=["Start from negative exclusions after locking fixed endpoints."],
        concept_tags=["scheduling-puzzle", "constraint-solving", "elimination"],
        estimated_seconds=125,
        template_slug="comp-logic-schedule-d5",
        generation_params={"ask_day": days[ask_day_idx], "layout": list(valid[0])},
    )


def gen_comp_missing_logic_curated(rng: random.Random) -> GeneratedQuestion:
    bank = [
        ("statement-and-assumption", 4,
         "Statement: 'To reduce urban traffic congestion by 30%, the city will double parking fees in central business districts starting next quarter.'\nWhich of the following is an implicit assumption?",
         "Higher parking costs will deter a meaningful share of commuters from driving private vehicles into central districts.",
         [
             "Public transit ridership will double immediately before the fee increase takes effect.",
             "No commercial deliveries occur inside central business districts.",
             "All residents support the municipal pricing policy unconditionally.",
         ],
         "For doubling parking fees to reduce congestion, price elasticity must exist: commuters must respond to higher fees by reducing private car trips."),
        ("cause-and-effect", 3,
         "Event I: Cloud egress costs for the company spiked by 42% last month.\nEvent II: Engineering enabled uncompressed debug logging to external storage across production microservices.",
         "Event II is the likely cause and Event I is the likely effect.",
         [
             "Event I is the likely cause and Event II is the likely effect.",
             "Both events are independent with no plausible link.",
             "Both events are effects of a common unrelated marketing campaign.",
         ],
         "Streaming uncompressed debug logs outward directly inflates outbound network transfer (egress) volume and billing."),
        ("classification", 3,
         "Four system components are listed below. Three share a fundamental concurrency/consistency property, while one does not. Identify the odd one out:",
         "Eventual consistency cache replica",
         [
             "Two-phase commit coordinator",
             "Serializable SQL transaction lock",
             "Linearizable Raft consensus log",
         ],
         "Two-phase commit, serializable locking, and Raft consensus enforce strong consistency/ordering; an eventually consistent cache replica permits temporary divergence."),
        ("logical-deductions", 4,
         "Rules:\n1) If the build fails security scan, the deployment is blocked.\n2) If the deployment is blocked, the on-call engineer is paged.\n3) The on-call engineer was NOT paged today.\nWhich statement must be definitely true?",
         "The build did not fail the security scan.",
         [
             "The security scan was skipped entirely.",
             "The deployment occurred yesterday instead.",
             "The on-call engineer disabled notifications.",
         ],
         "By contrapositive chaining: NOT paged ⇒ NOT blocked ⇒ NOT failed security scan. All other choices introduce unwarranted assumptions."),
        ("non-verbal-reasoning", 4,
         "An asymmetric L-shaped arrow originally points North-East (1st quadrant). It is rotated 90° clockwise, then reflected across the vertical Y-axis, and finally rotated 180°. Which direction does it now point?",
         "North-East",
         [
             "North-West",
             "South-East",
             "South-West",
         ],
         "Trace direction vector (1, 1): 90° CW → (1, -1) [SE]; reflect across Y-axis (negate x) → (-1, -1) [SW]; rotate 180° (negate both) → (1, 1) [NE]."),
        ("pattern-recognition", 4,
         "In a 3×3 matrix, Row 1 = [4, 7, 13], Row 2 = [6, 9, 17], Row 3 = [8, 12, ?]. Determine the missing value following the consistent row rule.",
         "22",
         ["20", "24", "19"],
         "Check rule: (col1 + col2) + 2? Row 1: 4+7+2=13; Row 2: 6+9+2=17; Row 3: 8+12+2 = 22. Verified across all three rows!"),
        ("pattern-recognition", 5,
         "Examine the sequence of pairs generated by a dual-interleaved rule: (2, 3), (3, 8), (5, 24), (7, 48), (11, ?). Find the missing second term.",
         "120",
         ["121", "99", "143"],
         "First term lists consecutive primes p = 2, 3, 5, 7, 11. Second term equals p² - 1: 4-1=3, 9-1=8, 25-1=24, 49-1=48, 121-1 = 120."),
        ("syllogisms", 4,
         "Statements:\nAll microservices are containerized.\nSome containerized apps are stateless.\nNo stateless app stores local sessions.\nConclusions:\nI. Some containerized apps do not store local sessions.\nII. All microservices are stateless.",
         "Only Conclusion I definitely follows.",
         [
             "Only Conclusion II definitely follows.",
             "Both Conclusions I and II follow.",
             "Neither Conclusion I nor II follows.",
         ],
         "Some containerized apps are stateless, and no stateless app stores local sessions ⇒ those same apps do not store local sessions (I follows). Nothing forces microservices to overlap stateless apps (II does not follow)."),
        ("statement-and-assumption", 5,
         "Statement: 'A hospital replaced its manual triage spreadsheet with an AI queue optimizer after audits showed missed priority alerts during night shifts.'\nWhich assumption is LEAST warranted?",
         "AI optimization guarantees zero patient waiting time regardless of staffing shortages.",
         [
             "Night-shift fatigue or volume contributed to manual alert misses.",
             "Digital alert rules can surface priority cases more reliably than manual scans.",
             "Audit findings reflect a real workflow bottleneck worth addressing.",
         ],
         "Automated triage can reduce missed alerts, not eliminate physical capacity constraints or guarantee zero wait time."),
    ]
    item = rng.choice(bank)
    topic_slug, diff, prompt, correct_text, dists, expl = item
    opts, ans = _mcq_from_texts(rng, correct_text, dists)
    return GeneratedQuestion(
        category_slug="logical-reasoning",
        topic_slug=topic_slug,
        subtopic="Critical & Analytical Reasoning",
        difficulty=diff,
        question_type="mcq",
        prompt=prompt,
        options=opts,
        correct_answer=ans,
        explanation=expl,
        alternative_methods=["Translate prose claims into symbolic sets/vectors to test edge cases cleanly."],
        shortcut_methods=["Check exact logical necessity: a conclusion must hold in ALL valid diagrams."],
        concept_tags=[topic_slug, "multi-step-deduction", "analytical"],
        estimated_seconds=95 if diff <= 4 else 115,
        template_slug=f"comp-logic-bank-{topic_slug}-{bank.index(item)}",
        generation_params={"idx": bank.index(item)},
    )


def gen_comp_faulty_clock(rng: random.Random) -> GeneratedQuestion:
    # A clock gains k minutes every h hours; true elapsed hours vs clock shown
    gain_min = rng.choice([3, 4, 5, 6, 8])
    every_hr = rng.choice([1, 2])
    elapsed_true = rng.choice([12, 18, 24, 30, 36])
    gain_per_hr = gain_min / every_hr
    total_gain_min = gain_per_hr * elapsed_true
    # Ask: If set right at 8:00 AM, what is the TRUE time when clock reads 8:00 AM next day (24 clock hrs)?
    clock_rate = 60.0 + gain_per_hr  # clock mins per true hr
    shown_hrs = elapsed_true
    true_mins_elapsed = (shown_hrs * 60.0) * (60.0 / clock_rate)
    lag_behind_min = shown_hrs * 60.0 - true_mins_elapsed
    m_naive = total_gain_min
    m_half = lag_behind_min / 2.0
    m_double = lag_behind_min * 1.5
    opts, ans = _mcq_from_numeric(rng, lag_behind_min, [m_naive, m_half, m_double], suffix=" min")
    return GeneratedQuestion(
        category_slug="logical-reasoning",
        topic_slug="clock-problems",
        subtopic="Faulty Clock Rate Calibration",
        difficulty=5,
        question_type="mcq",
        prompt=(
            f"A faulty wall clock gains {gain_min} minutes every {every_hr} hour(s) of true time. "
            f"It is synchronized accurately at 08:00 AM. When the faulty clock has elapsed exactly "
            f"{shown_hrs} hours on its dial, by how many minutes is the clock ahead of the TRUE time "
            f"(rounded to 2 decimal places)?"
        ),
        options=opts,
        correct_answer=ans,
        explanation=(
            f"1) Clock advances {clock_rate:.2f} dial-minutes per 60 true minutes. "
            f"2) Dial shows {shown_hrs * 60} minutes, so true elapsed minutes = "
            f"{shown_hrs * 60} × (60 / {clock_rate:.2f}) = {true_mins_elapsed:.2f} min. "
            f"3) Difference (ahead of true time) = {shown_hrs * 60} - {true_mins_elapsed:.2f} = {lag_behind_min:.2f} min."
        ),
        alternative_methods=["Set proportion: True / Shown = 60 / (60 + gain_per_hr)."],
        shortcut_methods=["Do NOT multiply elapsed dial hours by gain directly; scale by 60 / (60 + gain)."],
        concept_tags=["faulty-clock", "proportion", "rate-calibration"],
        estimated_seconds=105,
        template_slug="comp-logic-clock-faulty-d5",
        generation_params={"gain_min": gain_min, "every_hr": every_hr, "shown_hrs": shown_hrs},
    )


def gen_comp_venn_3set(rng: random.Random) -> GeneratedQuestion:
    # Exact 3-set region counts generated bottom-up so zero contradictions!
    only_a = rng.randint(12, 28)
    only_b = rng.randint(10, 25)
    only_c = rng.randint(10, 22)
    ab_only = rng.randint(5, 14)
    bc_only = rng.randint(4, 12)
    ac_only = rng.randint(4, 11)
    abc = rng.randint(3, 9)
    none_val = rng.randint(4, 15)
    n_a = only_a + ab_only + ac_only + abc
    n_b = only_b + ab_only + bc_only + abc
    n_c = only_c + bc_only + ac_only + abc
    n_ab = ab_only + abc
    n_bc = bc_only + abc
    n_ac = ac_only + abc
    total = only_a + only_b + only_c + ab_only + bc_only + ac_only + abc + none_val
    exactly_two = ab_only + bc_only + ac_only
    m_incl_abc = n_ab + n_bc + n_ac
    m_minus_one = m_incl_abc - abc
    m_only_one = only_a + only_b + only_c
    opts, ans = _mcq_from_numeric(rng, float(exactly_two), [float(m_incl_abc), float(m_minus_one), float(m_only_one)], fmt="{:.0f}")
    return GeneratedQuestion(
        category_slug="logical-reasoning",
        topic_slug="venn-diagrams",
        subtopic="Three-Set Inclusion-Exclusion",
        difficulty=4,
        question_type="mcq",
        prompt=(
            f"In a survey of {total} engineering students: {n_a} know Python, {n_b} know SQL, and {n_c} know Docker. "
            f"Additionally, {n_ab} know Python & SQL, {n_bc} know SQL & Docker, {n_ac} know Python & Docker, "
            f"and {none_val} know none of the three. How many students know EXACTLY TWO of these skills?"
        ),
        options=opts,
        correct_answer=ans,
        explanation=(
            f"1) Union = {total} - {none_val} = {total - none_val}. "
            f"2) By inclusion-exclusion: Union = {n_a}+{n_b}+{n_c} - ({n_ab}+{n_bc}+{n_ac}) + |A∩B∩C| ⇒ |A∩B∩C| = {abc}. "
            f"3) Exactly two = ({n_ab}+{n_bc}+{n_ac}) - 3×|A∩B∩C| = {m_incl_abc} - {3*abc} = {exactly_two}."
        ),
        alternative_methods=["Draw 3 overlapping circles and label the core intersection x first."],
        shortcut_methods=["Exactly-two count = (sum of pairwise overlaps) - 3 × (triple intersection)."],
        concept_tags=["inclusion-exclusion", "three-set-venn", "set-theory"],
        estimated_seconds=105,
        template_slug="comp-logic-venn3-d4",
        generation_params={"total": total, "abc": abc, "exactly_two": exactly_two},
    )


# ============================================================================
# DATA INTERPRETATION (Programmatic Multi-Chart, Caselets, All 10 Topics)
# ============================================================================


def gen_comp_di_multi_topic(rng: random.Random, topic_slug: str) -> GeneratedQuestion:
    years = ["2022", "2023", "2024", "2025"]
    rev = [rng.randint(120, 240)]
    for _ in range(3):
        rev.append(int(rev[-1] * rng.choice([1.12, 1.18, 1.25, 0.94, 1.20])))
    cost = [int(r * rng.uniform(0.62, 0.80)) for r in rev]
    headcount = [rng.randint(80, 140), rng.randint(110, 170), rng.randint(140, 210), rng.randint(160, 250)]
    data = [
        {"year": y, "revenue": r, "cost": c, "profit": r - c, "headcount": h}
        for y, r, c, h in zip(years, rev, cost, headcount, strict=True)
    ]

    if topic_slug == "caselet-based-interpretation":
        # Text-to-matrix caselet with hidden totals!
        total_s = rng.choice([400, 500, 600])
        cs_pct = rng.choice([35, 40, 45])
        ec_pct = rng.choice([30, 35])
        cs = total_s * cs_pct // 100
        ec = total_s * ec_pct // 100
        me = total_s - cs - ec
        cs_placed_pct = rng.choice([80, 85, 90])
        ec_placed_pct = rng.choice([60, 70, 75])
        me_placed_pct = rng.choice([50, 60])
        placed = round(cs * cs_placed_pct / 100) + round(ec * ec_placed_pct / 100) + round(me * me_placed_pct / 100)
        unplaced = total_s - placed
        weighted_pct = (placed / total_s) * 100.0
        m_simple_avg = (cs_placed_pct + ec_placed_pct + me_placed_pct) / 3.0
        opts, ans = _mcq_from_numeric(rng, weighted_pct, [m_simple_avg, 100.0 - weighted_pct, weighted_pct + 4.5], suffix="%")
        return GeneratedQuestion(
            category_slug="data-interpretation",
            topic_slug="caselet-based-interpretation",
            subtopic="Text-to-Matrix Weighted Placement Rate",
            difficulty=4,
            question_type="mcq",
            prompt=(
                f"Caselet: Out of {total_s} graduating students across CS, ECE, and ME departments, "
                f"{cs_pct}% are in CS, {ec_pct}% are in ECE, and the remainder are in ME. "
                f"Campus placement rates were {cs_placed_pct}% in CS, {ec_placed_pct}% in ECE, and {me_placed_pct}% in ME. "
                f"What is the overall weighted placement percentage for the entire graduating cohort?"
            ),
            options=opts,
            correct_answer=ans,
            explanation=(
                f"1) Headcounts: CS={cs}, ECE={ec}, ME={me}. "
                f"2) Placed counts: CS={round(cs*cs_placed_pct/100)}, ECE={round(ec*ec_placed_pct/100)}, ME={round(me*me_placed_pct/100)}; Total placed={placed}, unplaced={unplaced}. "
                f"3) Weighted placement % = ({placed}/{total_s})×100 = {weighted_pct:.2f}% (unlike simple average {m_simple_avg:.2f}%)."
            ),
            alternative_methods=["Compute directly as 0.01 × (cs_pct×r1 + ec_pct×r2 + me_pct×r3)."],
            shortcut_methods=["Never take the unweighted mean of percentages across unequal groups."],
            concept_tags=["caselet", "weighted-average", "data-interpretation"],
            estimated_seconds=95,
            template_slug="comp-di-caselet-d4",
            generation_params={"total": total_s, "cs_pct": cs_pct, "ec_pct": ec_pct},
        )

    if topic_slug == "mixed-graphical-datasets":
        # Bar (revenue) + Line (headcount) -> highest revenue per employee vs 2022 change
        rpe = [r / h for r, h in zip(rev, headcount, strict=True)]
        pct_change = ((rpe[-1] - rpe[0]) / rpe[0]) * 100.0
        m_rev_only = ((rev[-1] - rev[0]) / rev[0]) * 100.0
        m_base_end = ((rpe[-1] - rpe[0]) / rpe[-1]) * 100.0
        m_hc_only = ((headcount[-1] - headcount[0]) / headcount[0]) * 100.0
        opts, ans = _mcq_from_numeric(rng, pct_change, [m_rev_only, m_base_end, m_hc_only], suffix="%")
        return GeneratedQuestion(
            category_slug="data-interpretation",
            topic_slug="mixed-graphical-datasets",
            subtopic="Bar + Line Efficiency Change",
            difficulty=4,
            question_type="mcq",
            prompt=(
                "The combined dataset tracks annual Revenue (₹ Cr) and Headcount (engineers) from 2022 to 2025. "
                "What is the percentage change in Revenue per Engineer from 2022 to 2025?"
            ),
            options=opts,
            correct_answer=ans,
            explanation=(
                f"1) 2022 Revenue/Engineer = {rev[0]}/{headcount[0]} = {rpe[0]:.3f} Cr. "
                f"2) 2025 Revenue/Engineer = {rev[-1]}/{headcount[-1]} = {rpe[-1]:.3f} Cr. "
                f"3) Percentage change = ({rpe[-1]:.3f} - {rpe[0]:.3f}) / {rpe[0]:.3f} × 100 = {pct_change:.2f}%."
            ),
            alternative_methods=["Use (1 + g_rev) / (1 + g_headcount) - 1."],
            shortcut_methods=["Always divide numerator change ratio by denominator change ratio for per-unit metrics."],
            concept_tags=["mixed-chart", "percentage-change", "per-capita-ratio"],
            estimated_seconds=100,
            chart_spec={"type": "bar", "xKey": "year", "series": [{"key": "revenue", "label": "Revenue (Cr)"}, {"key": "headcount", "label": "Headcount"}], "data": data},
            template_slug="comp-di-mixed-d4",
            generation_params={"rev": rev, "headcount": headcount},
        )

    if topic_slug == "percentage-comparisons":
        # Profit margin shift in percentage points vs relative %
        pm0 = ((rev[0] - cost[0]) / rev[0]) * 100.0
        pm3 = ((rev[-1] - cost[-1]) / rev[-1]) * 100.0
        abs_shift = abs(pm3 - pm0)
        m_rel = abs(((pm3 - pm0) / max(pm0, 0.1)) * 100.0)
        m_cost_base = abs(((rev[-1] - cost[-1]) / cost[-1] - (rev[0] - cost[0]) / cost[0]) * 100.0)
        opts, ans = _mcq_from_numeric(rng, abs_shift, [m_rel, m_cost_base, abs_shift + 3.2], suffix=" pp")
        return GeneratedQuestion(
            category_slug="data-interpretation",
            topic_slug="percentage-comparisons",
            subtopic="Profit Margin Percentage-Point Shift",
            difficulty=4,
            question_type="mcq",
            prompt=(
                "Using the revenue and cost chart, compute the absolute shift in Profit Margin "
                "((Revenue - Cost) / Revenue × 100) between 2022 and 2025, expressed in percentage points (pp)."
            ),
            options=opts,
            correct_answer=ans,
            explanation=(
                f"1) 2022 margin = ({rev[0]}-{cost[0]})/{rev[0]} × 100 = {pm0:.2f}%. "
                f"2) 2025 margin = ({rev[-1]}-{cost[-1]})/{rev[-1]} × 100 = {pm3:.2f}%. "
                f"3) Absolute shift = |{pm3:.2f} - {pm0:.2f}| = {abs_shift:.2f} pp."
            ),
            alternative_methods=["Equivalently compute |Cost%/Rev in 2025 - Cost%/Rev in 2022|."],
            shortcut_methods=["Distinguish percentage points (pp) from relative percent change."],
            concept_tags=["percentage-points", "margin-shift", "comparative-analysis"],
            estimated_seconds=95,
            chart_spec={"type": "bar", "xKey": "year", "series": [{"key": "revenue", "label": "Revenue"}, {"key": "cost", "label": "Cost"}], "data": data},
            template_slug="comp-di-pct-shift-d4",
            generation_params={"rev": rev, "cost": cost},
        )

    if topic_slug == "ratio-comparisons":
        # Difference between 2025 Profit:Cost ratio and 2022 Profit:Cost ratio
        rat0 = (rev[0] - cost[0]) / cost[0]
        rat3 = (rev[-1] - cost[-1]) / cost[-1]
        diff = rat3 - rat0
        m_rev_base = ((rev[-1] - cost[-1]) / rev[-1]) - ((rev[0] - cost[0]) / rev[0])
        m_rev_ratio = (rev[-1] / cost[-1]) - (rev[0] / cost[0]) + 0.15
        opts, ans = _mcq_from_numeric(rng, diff, [m_rev_base, m_rev_ratio, -diff if abs(diff) > 0.05 else diff + 0.22])
        return GeneratedQuestion(
            category_slug="data-interpretation",
            topic_slug="ratio-comparisons",
            subtopic="Profit-to-Cost Ratio Shift",
            difficulty=4,
            question_type="mcq",
            prompt=(
                "Based on the chart, what is the value of (Profit / Cost in 2025) minus (Profit / Cost in 2022), "
                "rounded to 2 decimal places?"
            ),
            options=opts,
            correct_answer=ans,
            explanation=(
                f"1) 2022 Profit/Cost = ({rev[0]}-{cost[0]})/{cost[0]} = {rat0:.3f}. "
                f"2) 2025 Profit/Cost = ({rev[-1]}-{cost[-1]})/{cost[-1]} = {rat3:.3f}. "
                f"3) Difference = {rat3:.3f} - {rat0:.3f} = {diff:.2f}."
            ),
            alternative_methods=["Profit/Cost = (Revenue/Cost) - 1, so the -1 terms cancel when subtracting."],
            shortcut_methods=["Compute (Rev25/Cost25) - (Rev22/Cost22) directly."],
            concept_tags=["ratio-shift", "profit-to-cost", "data-interpretation"],
            estimated_seconds=90,
            chart_spec={"type": "bar", "xKey": "year", "series": [{"key": "revenue", "label": "Revenue"}, {"key": "cost", "label": "Cost"}], "data": data},
            template_slug="comp-di-ratio-d4",
            generation_params={"rev": rev, "cost": cost},
        )

    # Growth-rate / CAGR / Tables / Bar / Line / Pie / Statistical
    cagr = ((rev[-1] / rev[0]) ** (1.0 / 3.0) - 1.0) * 100.0
    m_avg_yoy = sum(((rev[i] - rev[i - 1]) / rev[i - 1]) * 100.0 for i in range(1, 4)) / 3.0
    m_total_div3 = (((rev[-1] - rev[0]) / rev[0]) * 100.0) / 3.0
    opts, ans = _mcq_from_numeric(rng, cagr, [m_avg_yoy, m_total_div3, cagr + 4.8], suffix="%")
    chart_type = "line" if topic_slug in ("line-graphs", "growth-rate-analysis") else "bar"
    return GeneratedQuestion(
        category_slug="data-interpretation",
        topic_slug=topic_slug,
        subtopic="CAGR & Compounded Growth Analysis",
        difficulty=5 if topic_slug == "growth-rate-analysis" else 4,
        question_type="mcq",
        prompt=(
            "The dataset displays annual Revenue (₹ Cr) across 2022–2025 (3 compounding intervals). "
            "Calculate the Compound Annual Growth Rate (CAGR) of Revenue from 2022 to 2025."
        ),
        options=opts,
        correct_answer=ans,
        explanation=(
            f"1) CAGR = (Ending / Beginning)^(1/n) - 1 with n = 3 intervals. "
            f"2) ({rev[-1]} / {rev[0]})^(1/3) - 1 = {(rev[-1]/rev[0])**(1/3) - 1:.4f} = {cagr:.2f}%. "
            f"(By contrast, simple total growth ÷ 3 gives {m_total_div3:.2f}% and overstates compounding.)"
        ),
        alternative_methods=["Verify by compounding {rev[0]} × (1 + {cagr/100:.4f})^3 ≈ {rev[-1]}."],
        shortcut_methods=["Always count intervals (2022→2025 = 3), not number of bars (4)."],
        concept_tags=["cagr", "compounded-growth", topic_slug],
        estimated_seconds=110,
        chart_spec={"type": chart_type, "xKey": "year", "series": [{"key": "revenue", "label": "Revenue (Cr)"}], "data": data},
        template_slug=f"comp-di-cagr-{topic_slug}",
        generation_params={"rev": rev},
    )


def generate_competitive_quant_logic_di(seed: int = 20261228, per_template: int = 45) -> list[GeneratedQuestion]:
    """Generate a high-depth competitive batch across Quant, Logic, and DI."""
    rng = random.Random(seed)
    items: list[GeneratedQuestion] = []

    quant_gens = [
        gen_comp_dishonest_markup_discount,
        gen_comp_variable_work_departure,
        gen_comp_pipe_leak_delay,
        gen_comp_conditional_bayes,
        gen_comp_repeated_dilution,
        gen_comp_pnc_restriction,
        gen_comp_ci_si_3yr,
        gen_comp_relative_speed_meeting,
        gen_comp_recurring_decimal,
        gen_comp_algebra_system,
        gen_comp_geometry_composite,
        gen_comp_remainder_cyclicity,
        gen_comp_logarithm_eq,
    ]
    for fn in quant_gens:
        for _ in range(per_template):
            items.append(fn(rng))
    for _ in range(14):
        items.append(gen_comp_data_sufficiency(rng))

    logic_gens = [
        gen_comp_linear_seating_solved,
        gen_comp_circular_seating_solved,
        gen_comp_logical_puzzle_scheduling,
        gen_comp_faulty_clock,
        gen_comp_venn_3set,
    ]
    for fn in logic_gens:
        for _ in range(per_template):
            items.append(fn(rng))
    for _ in range(25):
        items.append(gen_comp_missing_logic_curated(rng))

    di_topics = [
        "tables",
        "bar-graphs",
        "line-graphs",
        "pie-charts",
        "mixed-graphical-datasets",
        "caselet-based-interpretation",
        "percentage-comparisons",
        "growth-rate-analysis",
        "ratio-comparisons",
        "statistical-interpretation",
    ]
    for topic in di_topics:
        for _ in range(max(30, per_template)):
            items.append(gen_comp_di_multi_topic(rng, topic))

    return items
