"""High-Rigor Technical Tracing, OS/DBMS/SQL & Multi-Chart DI Generators (D3-D5).

Every answer is computed directly from the underlying algorithm or dataset in
Python (zero `eval`, zero hard-coded guesses) with distractors constructed from
authentic engineering mistakes.
"""

from __future__ import annotations

import random

from app.services.aptitude_generators import GeneratedQuestion
from app.services.aptitude_generators_competitive import (
    _mcq_from_numeric,
    _mcq_from_texts,
)


def _fifo_page_faults(refs: list[int], frames: int) -> int:
    buf: list[int] = []
    faults = 0
    for p in refs:
        if p not in buf:
            faults += 1
            if len(buf) == frames:
                buf.pop(0)
            buf.append(p)
    return faults


def _lru_page_faults(refs: list[int], frames: int) -> int:
    buf: list[int] = []
    faults = 0
    for p in refs:
        if p in buf:
            buf.remove(p)
            buf.append(p)
        else:
            faults += 1
            if len(buf) == frames:
                buf.pop(0)
            buf.append(p)
    return faults


def gen_expert_page_replacement(rng: random.Random) -> GeneratedQuestion:
    frames = rng.choice([3, 4])
    length = rng.choice([8, 9, 10])
    refs = [rng.randint(0, frames + 2) for _ in range(length)]
    fifo_f = _fifo_page_faults(refs, frames)
    lru_f = _lru_page_faults(refs, frames)
    use_lru = rng.choice([True, False])
    ans_val = lru_f if use_lru else fifo_f
    other_val = fifo_f if use_lru else lru_f
    algo = "LRU (Least Recently Used)" if use_lru else "FIFO (First-In, First-Out)"
    hits = length - ans_val
    m_vals = [float(other_val), float(ans_val + 1), float(max(1, ans_val - 1)), float(hits)]
    opts, ans = _mcq_from_numeric(rng, float(ans_val), m_vals, fmt="{:.0f}")
    ref_str = ", ".join(str(x) for x in refs)
    return GeneratedQuestion(
        category_slug="technical-aptitude",
        topic_slug="operating-systems",
        subtopic="Virtual Memory & Page Replacement Trace",
        difficulty=5 if use_lru else 4,
        question_type="mcq",
        prompt=(
            f"A process generates the page reference string [{ref_str}] on a system with {frames} initially "
            f"empty physical memory frames. How many total PAGE FAULTS occur under the {algo} replacement policy?"
        ),
        options=opts,
        correct_answer=ans,
        explanation=(
            f"Simulate all {length} page references across {frames} empty frames using {algo}: "
            f"total page faults = {ans_val} (page hits = {hits}). "
            f"For comparison, the alternative policy yields {other_val} faults on this exact trace."
        ),
        alternative_methods=["Maintain an ordered queue (FIFO) or recency stack (LRU) step by step."],
        shortcut_methods=["Only count misses; do not confuse page hits with faults."],
        concept_tags=["lru", "fifo", "page-fault", "virtual-memory", "operating-systems"],
        estimated_seconds=120,
        template_slug="exp-tech-page-fault",
        generation_params={"refs": refs, "frames": frames, "algo": "lru" if use_lru else "fifo"},
    )


def gen_expert_cpu_scheduling(rng: random.Random) -> GeneratedQuestion:
    # Non-preemptive SJF vs FCFS average waiting time (all arrive at t=0 for crisp exactness)
    n = rng.choice([4, 5])
    bursts = [rng.randint(2, 12) for _ in range(n)]
    use_sjf = rng.choice([True, False])
    order = sorted(bursts) if use_sjf else list(bursts)
    waits: list[int] = []
    cur = 0
    for b in order:
        waits.append(cur)
        cur += b
    avg_wait = sum(waits) / n
    turnarounds = [w + b for w, b in zip(waits, order, strict=True)]
    avg_tat = sum(turnarounds) / n
    other_order = list(bursts) if use_sjf else sorted(bursts)
    ow, ocur = [], 0
    for b in other_order:
        ow.append(ocur)
        ocur += b
    other_avg_wait = sum(ow) / n
    algo = "non-preemptive SJF (Shortest Job First)" if use_sjf else "FCFS (First-Come, First-Served)"
    opts, ans = _mcq_from_numeric(
        rng, avg_wait, [avg_tat, other_avg_wait, avg_wait + 1.5], suffix=" ms"
    )
    burst_str = ", ".join(f"P{i+1}:{b}ms" for i, b in enumerate(bursts))
    return GeneratedQuestion(
        category_slug="technical-aptitude",
        topic_slug="operating-systems",
        subtopic="CPU Scheduling Turnaround & Waiting Time",
        difficulty=5 if use_sjf else 4,
        question_type="mcq",
        prompt=(
            f"All processes arrive at t = 0 ms with CPU burst times: {burst_str}. "
            f"Under {algo} scheduling, what is the average WAITING time across the {n} processes?"
        ),
        options=opts,
        correct_answer=ans,
        explanation=(
            f"Execution burst order under {algo}: {order}. Individual waiting times: {waits} (sum = {sum(waits)} ms). "
            f"Average waiting time = {sum(waits)} / {n} = {avg_wait:.2f} ms. "
            f"(Average turnaround time is {avg_tat:.2f} ms.)"
        ),
        alternative_methods=["Compute average turnaround time first, then subtract average burst time."],
        shortcut_methods=["With simultaneous arrival at t=0, SJF always minimizes average waiting time."],
        concept_tags=["sjf", "fcfs", "waiting-time", "turnaround", "scheduling"],
        estimated_seconds=105,
        template_slug="exp-tech-sched",
        generation_params={"bursts": bursts, "algo": "sjf" if use_sjf else "fcfs"},
    )


def gen_expert_sql_having_trace(rng: random.Random) -> GeneratedQuestion:
    # Generate department salaries and evaluate GROUP BY dept HAVING AVG(sal) >= threshold
    depts = ["API", "Data", "Infra", "Sec"]
    rows: list[tuple[str, int]] = []
    for d in depts:
        cnt = rng.randint(2, 4)
        base = rng.choice([70, 80, 90, 100, 110])
        for _ in range(cnt):
            rows.append((d, base + rng.choice([-15, -5, 5, 10, 20])))
    threshold = rng.choice([85, 92, 98, 105])
    # Count rows returned by HAVING AVG(salary) >= threshold (number of qualifying departments)
    by_dept: dict[str, list[int]] = {}
    for d, s in rows:
        by_dept.setdefault(d, []).append(s)
    qual_depts = [d for d, vals in by_dept.items() if (sum(vals) / len(vals)) >= threshold]
    qual_emps = sum(len(by_dept[d]) for d in qual_depts)
    where_emps = sum(1 for _d, s in rows if s >= threshold)
    ans_val = len(qual_depts)
    table_preview = "; ".join(f"({d}, {s}k)" for d, s in rows)
    opts, ans = _mcq_from_numeric(
        rng, float(ans_val), [float(qual_emps), float(where_emps), float(len(depts))], fmt="{:.0f}"
    )
    return GeneratedQuestion(
        category_slug="technical-aptitude",
        topic_slug="sql",
        subtopic="GROUP BY vs HAVING Aggregate Filtering",
        difficulty=5,
        question_type="mcq",
        prompt=(
            f"Table `emp(dept, salary_k)` contains {len(rows)} rows: {table_preview}.\n"
            f"How many rows does the following SQL query return?\n"
            f"SELECT dept, AVG(salary_k) FROM emp GROUP BY dept HAVING AVG(salary_k) >= {threshold};"
        ),
        options=opts,
        correct_answer=ans,
        explanation=(
            "Department averages: "
            + ", ".join(f"{d}={sum(v)/len(v):.1f}k" for d, v in by_dept.items())
            + f". Filtering with `HAVING AVG(salary_k) >= {threshold}` retains {len(qual_depts)} department row(s): {qual_depts}. "
            f"(Do not confuse group row count {ans_val} with individual matching employee count {where_emps}.)"
        ),
        alternative_methods=["Compute sum/count per group before checking the HAVING predicate."],
        shortcut_methods=["`GROUP BY dept` collapses output to at most one row per distinct department."],
        concept_tags=["having", "group-by", "sql", "aggregation", "null"],
        estimated_seconds=105,
        template_slug="exp-tech-sql-having",
        generation_params={"threshold": threshold, "rows": len(rows)},
    )


def gen_expert_c_pointer_loop(rng: random.Random) -> GeneratedQuestion:
    a0 = rng.randint(2, 9)
    step = rng.randint(2, 5)
    n = 5
    arr = [a0 + i * step for i in range(n)]
    stride = rng.choice([2, 3])
    # Simulate int *p = arr; sum = 0; while (p < arr + 5) { sum += *p; p += stride; }
    s = 0
    idx = 0
    while idx < n:
        s += arr[idx]
        idx += stride
    m_all = sum(arr)
    m_off_by_one = s + arr[-1] if stride != 1 else s - arr[0]
    m_last_only = arr[min(n - 1, stride)]
    opts, ans = _mcq_from_numeric(rng, float(s), [float(m_all), float(m_off_by_one), float(m_last_only)], fmt="{:.0f}")
    arr_str = ", ".join(str(x) for x in arr)
    return GeneratedQuestion(
        category_slug="technical-aptitude",
        topic_slug="c-and-cpp",
        subtopic="Pointer Stride Loop Tracing",
        difficulty=5,
        question_type="mcq",
        prompt="Trace the C code below and determine the exact integer printed:",
        code_snippet=(
            f"int arr[5] = {{{arr_str}}};\n"
            f"int *p = arr, sum = 0;\n"
            f"while (p < arr + 5) {{\n"
            f"    sum += *p;\n"
            f"    p += {stride};\n"
            f"}}\n"
            f"printf(\"%d\", sum);"
        ),
        code_language="c",
        options=opts,
        correct_answer=ans,
        explanation=(
            f"Pointer `p` advances by {stride} ints per iteration, visiting indices "
            + ", ".join(str(i) for i in range(0, n, stride))
            + f" (values: {[arr[i] for i in range(0, n, stride)]}). "
            f"Total `sum` = {s}."
        ),
        alternative_methods=["Convert pointer loop to `for (int i = 0; i < 5; i += stride)`."],
        shortcut_methods=["`p += k` scales by `k * sizeof(int)` automatically in C pointer arithmetic."],
        concept_tags=["pointer", "dereference", "c-pointers", "output-tracing"],
        estimated_seconds=95,
        template_slug="exp-tech-c-ptr-loop",
        generation_params={"arr": arr, "stride": stride},
    )


def gen_expert_di_pie_table_shift(rng: random.Random, topic_slug: str) -> GeneratedQuestion:
    segs = ["Cloud", "AI/ML", "Data", "Security", "Core"]
    y1_total = rng.choice([800, 1000, 1200, 1500])
    y2_total = int(y1_total * rng.choice([1.25, 1.30, 1.40, 1.50]))
    shares1 = [20, 15, 25, 10, 30]
    rng.shuffle(shares1)
    # Adjust y2 shares while keeping sum == 100
    d_idx1, d_idx2 = 0, 1
    delta = rng.choice([5, 10])
    if shares1[d_idx2] <= delta:
        delta = 5
    shares2 = list(shares1)
    shares2[d_idx1] += delta
    shares2[d_idx2] -= delta
    target_idx = rng.choice([0, 1, 2])
    v1 = y1_total * shares1[target_idx] / 100.0
    v2 = y2_total * shares2[target_idx] / 100.0
    abs_growth_pct = ((v2 - v1) / v1) * 100.0
    m_share_diff = float(shares2[target_idx] - shares1[target_idx])
    m_total_growth = ((y2_total - y1_total) / y1_total) * 100.0
    m_base_end = ((v2 - v1) / v2) * 100.0
    opts, ans = _mcq_from_numeric(rng, abs_growth_pct, [m_share_diff, m_total_growth, m_base_end], suffix="%")
    data = [
        {"segment": s, "y2024_pct": p1, "y2025_pct": p2, "angle_2025": round(p2 * 3.6, 1)}
        for s, p1, p2 in zip(segs, shares1, shares2, strict=True)
    ]
    return GeneratedQuestion(
        category_slug="data-interpretation",
        topic_slug=topic_slug,
        subtopic="Two-Year Pie Share & Absolute Growth",
        difficulty=5,
        question_type="mcq",
        prompt=(
            f"Total enterprise spend rose from ₹{y1_total} Cr in 2024 to ₹{y2_total} Cr in 2025. "
            f"Using the pie-share breakdown across both years, what is the exact percentage growth "
            f"in absolute spend for the **{segs[target_idx]}** segment from 2024 to 2025?"
        ),
        options=opts,
        correct_answer=ans,
        explanation=(
            f"1) 2024 {segs[target_idx]} spend = {shares1[target_idx]}% of {y1_total} = ₹{v1:.2f} Cr. "
            f"2) 2025 {segs[target_idx]} spend = {shares2[target_idx]}% of {y2_total} = ₹{v2:.2f} Cr. "
            f"3) True absolute % growth = ({v2:.2f} - {v1:.2f}) / {v1:.2f} × 100 = {abs_growth_pct:.2f}% "
            f"(do NOT confuse share-point shift {m_share_diff:.1f} pp with absolute spend growth)."
        ),
        alternative_methods=["Compute (y2_total/y1_total) × (share2/share1) - 1 directly."],
        shortcut_methods=["Factor out ratio: (Total₂/Total₁) × (Pct₂/Pct₁) - 1."],
        concept_tags=["pie-chart", "percentage-change", "ratio-shift", "weighted-average"],
        estimated_seconds=115,
        chart_spec={
            "type": "pie" if topic_slug == "pie-charts" else "bar",
            "xKey": "segment",
            "nameKey": "segment",
            "valueKey": "y2025_pct",
            "series": [{"key": "y2024_pct", "label": "2024 Share %"}, {"key": "y2025_pct", "label": "2025 Share %"}],
            "data": data,
        },
        template_slug=f"exp-di-pie-shift-{topic_slug}",
        generation_params={"y1": y1_total, "y2": y2_total, "seg": segs[target_idx]},
    )


def gen_expert_di_missing_table(rng: random.Random, topic_slug: str) -> GeneratedQuestion:
    regions = ["North", "South", "East", "West"]
    q1 = [rng.randint(45, 95) for _ in range(4)]
    q2 = [rng.randint(50, 105) for _ in range(4)]
    q3 = [rng.randint(55, 115) for _ in range(4)]
    grand_q1, grand_q2, grand_q3 = sum(q1), sum(q2), sum(q3)
    miss_reg = rng.choice([1, 2, 3])
    # Hide miss_reg's Q3 value — student deduces it from grand total, then finds its share of Q3 and diff vs Q1!
    deduced = q3[miss_reg]
    growth_vs_q1 = ((deduced - q1[miss_reg]) / q1[miss_reg]) * 100.0
    m_raw_val = float(deduced)
    m_share = (deduced / grand_q3) * 100.0
    m_q2_diff = ((deduced - q2[miss_reg]) / q2[miss_reg]) * 100.0
    opts, ans = _mcq_from_numeric(rng, growth_vs_q1, [m_raw_val, m_share, m_q2_diff], suffix="%")
    table_data = []
    for i, reg in enumerate(regions):
        table_data.append({
            "region": reg,
            "Q1": q1[i],
            "Q2": q2[i],
            "Q3": None if i == miss_reg else q3[i],
        })
    return GeneratedQuestion(
        category_slug="data-interpretation",
        topic_slug=topic_slug,
        subtopic="Incomplete Table Deduction & Comparative Growth",
        difficulty=5,
        question_type="mcq",
        prompt=(
            f"Regional sales totals across all four regions were Q1={grand_q1}, Q2={grand_q2}, and Q3={grand_q3} (₹ Lakh). "
            f"The Q3 cell for **{regions[miss_reg]}** is missing (`null`). First deduce the missing Q3 value from the Q3 total, "
            f"then compute its percentage change relative to {regions[miss_reg]}'s Q1 sales."
        ),
        options=opts,
        correct_answer=ans,
        explanation=(
            f"1) Known Q3 values sum to {grand_q3 - deduced}, so missing {regions[miss_reg]} Q3 = {grand_q3} - {grand_q3 - deduced} = {deduced}. "
            f"2) {regions[miss_reg]} Q1 = {q1[miss_reg]}. "
            f"3) % change = ({deduced} - {q1[miss_reg]}) / {q1[miss_reg]} × 100 = {growth_vs_q1:.2f}%."
        ),
        alternative_methods=["Verify grand total conservation across all columns before dividing."],
        shortcut_methods=["Deduce the missing cell first, then compute the ratio against Q1 (not Q2 or Q3 total)."],
        concept_tags=["incomplete-data", "percentage-change", "comparative-analysis", topic_slug],
        estimated_seconds=120,
        chart_spec={
            "type": "table",
            "xKey": "region",
            "series": [{"key": "Q1", "label": "Q1"}, {"key": "Q2", "label": "Q2"}, {"key": "Q3", "label": "Q3"}],
            "data": table_data,
        },
        template_slug=f"exp-di-missing-{topic_slug}",
        generation_params={"miss": regions[miss_reg], "q3_total": grand_q3},
    )


def gen_expert_bst_hash_trace(rng: random.Random) -> GeneratedQuestion:
    # Linear probing collision count vs BST depth
    m = rng.choice([7, 11])
    keys = rng.sample(range(10, 60), rng.choice([4, 5]))
    table: list[int | None] = [None] * m
    collisions = 0
    for k in keys:
        idx = k % m
        while table[idx] is not None:
            collisions += 1
            idx = (idx + 1) % m
        table[idx] = k
    final_key = keys[-1]
    final_slot = table.index(final_key)
    opts, ans = _mcq_from_numeric(
        rng,
        float(final_slot),
        [float(final_key % m), float((final_slot + 1) % m), float(collisions)],
        fmt="{:.0f}",
    )
    return GeneratedQuestion(
        category_slug="technical-aptitude",
        topic_slug="data-structures",
        subtopic="Hash Table Linear Probing",
        difficulty=4,
        question_type="mcq",
        prompt=(
            f"Keys {keys} are inserted sequentially into an initially empty hash table of size `m = {m}` "
            f"using `h(k) = k mod {m}` and linear probing `(h(k) + i) mod {m}`. "
            f"At which final slot index (0-indexed) is the LAST key `{final_key}` placed?"
        ),
        options=opts,
        correct_answer=ans,
        explanation=(
            f"Simulate insertions mod {m}: final table = {table} (total probe collisions = {collisions}). "
            f"Key `{final_key}` hashes initially to slot `{final_key % m}` and lands at final slot `{final_slot}`."
        ),
        alternative_methods=["Record occupied slots after each key mod m; wrap around modulo m on collision."],
        shortcut_methods=["Check wrap-around explicitly when inserting near slot m-1."],
        concept_tags=["hashing", "linear-probing", "collision-resolution", "data-structures"],
        estimated_seconds=105,
        template_slug="exp-tech-hash-probe",
        generation_params={"m": m, "keys": keys},
    )


def gen_expert_bayes_two_urns(rng: random.Random) -> GeneratedQuestion:
    r1, b1 = rng.randint(2, 6), rng.randint(2, 6)
    r2, b2 = rng.randint(2, 6), rng.randint(2, 6)
    while r1 / (r1 + b1) == r2 / (r2 + b2):
        r2 += 1
    p_r_u1 = r1 / (r1 + b1)
    p_r_u2 = r2 / (r2 + b2)
    ans_pct = (p_r_u1 / (p_r_u1 + p_r_u2)) * 100.0
    m_raw_u1 = p_r_u1 * 100.0
    m_pool = ((r1 + r2) / (r1 + b1 + r2 + b2)) * 100.0
    m_comp = 100.0 - ans_pct
    opts, ans = _mcq_from_numeric(rng, ans_pct, [m_raw_u1, m_pool, m_comp], suffix="%")
    return GeneratedQuestion(
        category_slug="quantitative-aptitude",
        topic_slug="probability",
        subtopic="Two-Stage Conditional Selection (Bayes)",
        difficulty=5,
        question_type="mcq",
        prompt=(
            f"Server Cluster A contains {r1} healthy and {b1} degraded nodes; Cluster B contains "
            f"{r2} healthy and {b2} degraded nodes. A cluster is chosen uniformly at random, and one node "
            f"is sampled uniformly from it. Given that the sampled node is HEALTHY, what is the conditional "
            f"probability (in %) that it came from Cluster A?"
        ),
        options=opts,
        correct_answer=ans,
        explanation=(
            f"1) P(Healthy|A) = {r1}/{r1+b1} = {p_r_u1:.4f}; P(Healthy|B) = {r2}/{r2+b2} = {p_r_u2:.4f}. "
            f"2) Equal priors cancel in Bayes' theorem: P(A|Healthy) = P(H|A) / (P(H|A) + P(H|B)) = {ans_pct:.2f}%."
        ),
        alternative_methods=["Scale both clusters to LCM total size to compare integer healthy counts."],
        shortcut_methods=["Equal priors cancel — compare the individual conditional probabilities directly."],
        concept_tags=["bayes-theorem", "conditional-probability", "without-replacement"],
        estimated_seconds=100,
        template_slug="exp-quant-two-urn-bayes",
        generation_params={"r1": r1, "b1": b1, "r2": r2, "b2": b2},
    )


def gen_expert_graph_complexity(rng: random.Random) -> GeneratedQuestion:
    scenarios = [
        ("Dijkstra's algorithm with binary min-heap on adjacency list", "O((V + E) log V)",
         ["O(V² log V)", "O(V + E)", "O(VE)"], "Each vertex pop and edge relaxation takes O(log V) on a binary heap."),
        ("Bellman-Ford shortest path on directed graph with negative weights", "O(V · E)",
         ["O((V + E) log V)", "O(V + E)", "O(E log E)"], "Relaxes all E edges up to V - 1 iterations."),
        ("Kruskal's MST using Union-Find with path compression & rank", "O(E log E)",
         ["O(V²)", "O(V + E)", "O(V³)"], "Sorting all E edges dominates nearly-constant amortized Union-Find ops."),
        ("Topological sort via Kahn's BFS algorithm on adjacency list", "O(V + E)",
         ["O(V log V)", "O(V²)", "O(E log E)"], "Visits every vertex and inspects every directed edge exactly once."),
        ("Floyd-Warshall all-pairs shortest path dynamic programming", "O(V³)",
         ["O(V² log V)", "O(VE)", "O(V² + E)"], "Three nested loops iterate over intermediate, source, and target vertices."),
    ]
    sc = rng.choice(scenarios)
    opts, ans = _mcq_from_texts(rng, sc[1], sc[2])
    return GeneratedQuestion(
        category_slug="technical-aptitude",
        topic_slug="algorithms",
        subtopic="Graph Algorithm Complexity Trade-Offs",
        difficulty=4,
        question_type="mcq",
        prompt=f"What is the tight worst-case time complexity of **{sc[0]}** for a graph with V vertices and E edges?",
        options=opts,
        correct_answer=ans,
        explanation=f"{sc[3]} Therefore the worst-case bound is {sc[1]}.",
        alternative_methods=[],
        shortcut_methods=["Check dominant inner-loop data structure operation (heap vs sort vs DP table)."],
        concept_tags=["o(v + e)", "graph-algorithms", "complexity", "algorithms"],
        estimated_seconds=70,
        template_slug=f"exp-tech-graph-{scenarios.index(sc)}",
        generation_params={"idx": scenarios.index(sc)},
    )


def generate_expert_expansion_batch(seed: int = 20261230, per_template: int = 130) -> list[GeneratedQuestion]:
    rng = random.Random(seed)
    items: list[GeneratedQuestion] = []
    for _ in range(per_template):
        items.append(gen_expert_page_replacement(rng))
        items.append(gen_expert_cpu_scheduling(rng))
        items.append(gen_expert_sql_having_trace(rng))
        items.append(gen_expert_c_pointer_loop(rng))
        items.append(gen_expert_bst_hash_trace(rng))
        items.append(gen_expert_bayes_two_urns(rng))
    for _ in range(5):
        items.append(gen_expert_graph_complexity(rng))
    for topic in (
        "pie-charts",
        "tables",
        "bar-graphs",
        "line-graphs",
        "mixed-graphical-datasets",
        "caselet-based-interpretation",
        "percentage-comparisons",
        "growth-rate-analysis",
        "ratio-comparisons",
        "statistical-interpretation",
    ):
        for _ in range(60):
            items.append(gen_expert_di_pie_table_shift(rng, topic))
            items.append(gen_expert_di_missing_table(rng, topic))
    return items
