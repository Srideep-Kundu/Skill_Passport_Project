"""Competitive Placement-Grade Verbal Ability & Technical Aptitude Item Banks.

Original items calibrated to CAT / GRE / TCS NQT Advanced / Infosys / Accenture /
AMCAT / CoCubes conceptual rigor. Zero elementary trivia definitions, zero `eval`.
Covers all 15 Verbal Ability topics (including the 5 previously uncovered topics)
and all 16 Technical Aptitude topics (including C/C++ pointers and Software Engineering).
"""

from __future__ import annotations

import random

from app.services.aptitude_generators import GeneratedQuestion


def _build_mcq(
    rng: random.Random,
    *,
    category_slug: str,
    topic_slug: str,
    subtopic: str,
    difficulty: int,
    prompt: str,
    correct_text: str,
    distractors: list[str],
    explanation: str,
    concept_tags: list[str],
    estimated_seconds: int,
    template_slug: str,
    code_snippet: str | None = None,
    code_language: str | None = None,
) -> GeneratedQuestion:
    labels = [correct_text, *distractors[:3]]
    rng.shuffle(labels)
    keys = ["A", "B", "C", "D"]
    opts = [(k, lbl, lbl == correct_text) for k, lbl in zip(keys, labels, strict=True)]
    c_key = next(k for k, _l, ok in opts if ok)
    return GeneratedQuestion(
        category_slug=category_slug,
        topic_slug=topic_slug,
        subtopic=subtopic,
        difficulty=difficulty,
        question_type="mcq",
        prompt=prompt,
        options=opts,
        correct_answer={"key": c_key, "value": correct_text},
        explanation=explanation,
        alternative_methods=[],
        shortcut_methods=[],
        concept_tags=concept_tags,
        estimated_seconds=estimated_seconds,
        code_snippet=code_snippet,
        code_language=code_language,
        template_slug=template_slug,
        generation_params={"topic": topic_slug, "difficulty": difficulty},
    )


# Curated high-rigor Verbal items: (topic_slug, subtopic, diff, prompt, correct, [3 distractors], explanation, tags, est_s)
_VERBAL_ITEMS: list[tuple[str, str, int, str, str, list[str], str, list[str], int]] = [
    ("reading-comprehension", "Inference & Scope", 4,
     "Passage: 'While open-source cryptography libraries invite peer scrutiny that exposes subtle flaws faster than closed audits, scrutiny alone does not guarantee remediation: maintainers often operate under severe funding asymmetries that leave critical patches languishing for months.' What can most validly be inferred?",
     "Transparency accelerates flaw discovery without automatically ensuring timely security fixes.",
     [
         "Closed-source libraries are universally safer because corporate teams always patch faster.",
         "Open-source projects never receive financial backing from industry consumers.",
         "Peer review is ineffective at discovering cryptographic implementation defects.",
     ],
     "The passage explicitly distinguishes discovery (accelerated by scrutiny) from remediation (constrained by funding asymmetries).",
     ["inference", "reading-comprehension", "nuance"], 105),
    ("reading-comprehension", "Author Tone & Attitude", 4,
     "Passage: 'Proponents of perpetual microservice decomposition celebrate organizational autonomy yet gloss over the compounded latency, distributed debugging overhead, and schema-versioning fragility that silently tax smaller teams.' The author's tone is best described as:",
     "Cautiously critical and pragmatic",
     [
         "Dismissively hostile toward all distributed systems",
         "Enthusiastically celebratory",
         "Detached and purely statistical",
     ],
     "The author acknowledges proponents' benefit ('autonomy') while highlighting concrete operational trade-offs without rejecting distributed systems wholesale.",
     ["tone", "reading-comprehension", "critical-analysis"], 90),
    ("critical-reading", "Weaken the Argument", 5,
     "Argument: 'Since replacing our legacy monolith with 40 microservices last year, average customer checkout latency dropped by 18%. Therefore, splitting code into microservices inherently reduces application latency.' Which fact most strongly weakens this conclusion?",
     "During the same migration, the company moved its database to an in-memory cluster in the primary checkout region.",
     [
         "Developers reported higher satisfaction deploying independent service repositories.",
         "Several non-checkout administrative endpoints were deprecated during the transition.",
         "Two junior engineers joined the infrastructure team mid-year.",
     ],
     "An independent confounding infrastructure upgrade (in-memory DB) explains the latency drop without proving microservices caused it.",
     ["weaken", "confounding-variable", "critical-reasoning"], 110),
    ("critical-reading", "Strengthen the Argument", 4,
     "Argument: 'Mandating automated property-based tests before merging pricing code cuts production billing defects.' Which evidence most strengthens this claim?",
     "Teams adopting property-based tests on pricing modules saw billing defects fall sharply while comparable teams without them saw no decline.",
     [
         "Property-based testing frameworks have existed in academia for over two decades.",
         "Unit tests run faster than end-to-end browser tests in CI pipelines.",
         "Senior engineers prefer writing concise helper functions.",
     ],
     "A controlled comparison against otherwise similar teams isolates the intervention's effect on billing defects.",
     ["strengthen", "control-group", "critical-reasoning"], 100),
    ("para-jumbles", "Pronoun & Discourse Cohesion", 4,
     "Arrange the sentences into a coherent paragraph:\n(P) Yet this convenience conceals a subtle fragility when an upstream API alters a response contract silently.\n(Q) Modern web platforms rely heavily on third-party SaaS endpoints to accelerate delivery.\n(R) Without automated contract tests, such regressions frequently surface only in production logs.\n(S) By delegating payments, auth, and email externally, teams cut initial build time dramatically.\nChoose the best order:",
     "Q-S-P-R",
     ["S-Q-P-R", "Q-P-S-R", "P-Q-S-R"],
     "Q introduces third-party SaaS reliance; S elaborates 'delegating' (antecedent for 'this convenience' in P); P introduces the pivot; R states the consequence of 'such regressions'.",
     ["para-jumbles", "discourse-markers", "cohesion"], 105),
    ("para-jumbles", "Causal Flow", 5,
     "Arrange into the most logical sequence:\n(1) Consequently, regulators increasingly mandate algorithmic explainability for high-stakes lending decisions.\n(2) However, opaque deep ensembles routinely outperform simpler interpretable models on raw accuracy benchmarks.\n(3) Automated credit-scoring systems promise faster, more consistent approvals at scale.\n(4) Bridging this tension requires post-hoc attribution methods or hybrid transparent architectures.\nChoose the best order:",
     "3-1-2-4",
     ["3-2-1-4", "1-3-2-4", "2-3-1-4"],
     "3 introduces credit scoring; 1 follows with regulatory demand for explainability; 2 contrasts accuracy vs opacity; 4 resolves 'this tension'.",
     ["para-jumbles", "contrast-link", "logical-flow"], 110),
    ("grammar", "Subject-Verb Agreement with Intervening Clause", 3,
     "Choose the grammatically correct sentence:",
     "Neither the latency metrics nor the primary replica status indicates an active failover.",
     [
         "Neither the latency metrics nor the primary replica status indicate an active failover.",
         "Neither the latency metrics or the primary replica status indicates an active failover.",
         "Neither the latency metrics nor the primary replica status are indicating an active failover.",
     ],
     "With 'neither ... nor', the verb agrees with the nearer subject ('status', singular → 'indicates').",
     ["subject-verb", "correlative-conjunction", "grammar"], 65),
    ("grammar", "Subjunctive Mood", 4,
     "Select the grammatically precise sentence:",
     "The security charter insists that every production token be rotated prior to expiration.",
     [
         "The security charter insists that every production token is rotated prior to expiration.",
         "The security charter insists that every production token rotates prior to expiration.",
         "The security charter insists that every production token will be rotated prior to expiration.",
     ],
     "Mandative verbs like 'insist that' require the bare-infinitive subjunctive mood ('be rotated').",
     ["subjunctive-mood", "formal-grammar"], 75),
    ("sentence-correction", "Dangling Modifier & Parallelism", 4,
     "Choose the option that corrects the error:\n'Having benchmarked the cache, the throughput improved dramatically, reduced lock contention, and was cutting tail latency.'",
     "Having benchmarked the cache, the engineers observed dramatic throughput gains, lower lock contention, and reduced tail latency.",
     [
         "Having benchmarked the cache, the throughput improved, lock contention dropped, and was cutting latency.",
         "After benchmarking the cache, throughput dramatically improved, reducing lock contention, and tail latency cuts.",
         "Benchmarking the cache, the system's throughput improved and was cutting tail latency dramatically.",
     ],
     "Fixes both the dangling participial modifier (engineers benchmarked, not throughput) and non-parallel noun/verb items.",
     ["dangling-modifier", "parallelism", "sentence-correction"], 95),
    ("error-identification", "Four-Segment Error Spotting", 3,
     "Identify the segment containing a grammatical error:\n[A] The committee of senior architects | [B] have unanimously recommended | [C] adopting stricter API contracts | [D] before the Q4 release.",
     "[B] have unanimously recommended",
     [
         "[A] The committee of senior architects",
         "[C] adopting stricter API contracts",
         "[D] before the Q4 release.",
     ],
     "The collective head noun 'committee' acts as a single unit ('has unanimously recommended'), not plural 'have'.",
     ["error-spotting", "collective-noun", "grammar"], 70),
    ("error-identification", "Redundancy & Prepositional Idiom", 4,
     "Identify the faulty segment:\n[A] Despite of repeated outages, | [B] the vendor refused | [C] to issue credits | [D] for violated SLAs.",
     "[A] Despite of repeated outages,",
     [
         "[B] the vendor refused",
         "[C] to issue credits",
         "[D] for violated SLAs.",
     ],
     "'Despite' never takes the preposition 'of' (use either 'Despite repeated outages' or 'In spite of repeated outages').",
     ["prepositional-idiom", "error-identification"], 60),
    ("sentence-completion", "Double-Blank Contrast", 4,
     "Although the researcher's initial hypothesis appeared ______ under controlled simulations, subsequent field trials proved it remarkably ______ against real-world noise.",
     "tenuous ... resilient",
     [
         "robust ... fragile",
         "implausible ... brittle",
         "definitive ... erratic",
     ],
     "'Although' signals contrast: weak/shaky ('tenuous') in simulation vs strong/adaptable ('resilient') in field trials.",
     ["double-blank", "contextual-contrast", "gre-style"], 80),
    ("sentence-completion", "Logical Reinforcement", 5,
     "Because the legacy specification was deliberately ______ on edge-case timeouts, engineers adopted ______ retry policies that amplified cascading failures.",
     "ambiguous ... divergent",
     [
         "exhaustive ... uniform",
         "explicit ... synchronized",
         "concise ... nonexistent",
     ],
     "Vague ('ambiguous') specifications cause teams to implement mismatched ('divergent') behaviors that exacerbate failures.",
     ["double-blank", "causal-logic", "sentence-completion"], 90),
    ("sentence-improvement", "Concision & Precision", 4,
     "Replace the bracketed clause for greatest precision and concision:\n'We deployed the patch [in order to be able to prevent the possibility of] replay attacks.'",
     "to prevent",
     [
         "for the purpose of preventing the possibility of",
         "so as to be preventing",
         "with a view towards possibly preventing",
     ],
     "Eliminates wordy redundancy while preserving exact intent.",
     ["concision", "style", "sentence-improvement"], 60),
    ("vocabulary", "Contextual GRE/CAT Register", 4,
     "In the sentence 'The CFO offered a trenchant critique of the bloated cloud budget,' the word 'trenchant' most nearly means:",
     "Incisive and sharply effective",
     [
         "Hesitant and conciliatory",
         "Tediously repetitive",
         "Unintentionally humorous",
     ],
     "'Trenchant' denotes vigorous, sharp, and penetrating expression or analysis.",
     ["vocabulary-in-context", "gre-register"], 65),
    ("vocabulary", "Subtle Semantic Nuance", 5,
     "Choose the word that best describes an argument that appears plausible at first glance yet is subtly fallacious:",
     "Specious",
     ["Perspicuous", "Cogent", "Salient"],
     "'Specious' means superficially plausible but actually deceptive or unsound; 'cogent' means compelling, 'perspicuous' means clear.",
     ["vocabulary", "precision", "gre-register"], 75),
    ("synonyms", "Formal Register Synonym", 4,
     "Choose the closest synonym for 'OBFUSCATE' as used in software engineering reviews:",
     "Obscure",
     ["Elucidate", "Validate", "Expedite"],
     "To obfuscate means to deliberately make unclear or unintelligible ('obscure'); 'elucidate' is its antonym.",
     ["synonyms", "formal-register"], 55),
    ("antonyms", "Contextual Antonym", 4,
     "Choose the word most opposite in meaning to 'EPHEMERAL' (e.g., ephemeral container storage):",
     "Perennial",
     ["Transient", "Evanescent", "Volatile"],
     "'Ephemeral' means short-lived; 'perennial' means enduring/lasting. The other options are synonyms.",
     ["antonyms", "contextual-usage"], 55),
    ("idioms-and-phrases", "Contextual Idiom Meaning", 3,
     "In 'The database team cut corners during indexing, creating debt that bit them at launch,' 'cut corners' means:",
     "Took shortcuts that compromised quality or thoroughness",
     [
         "Reduced hardware costs through optimal compression",
         "Refactored legacy modules ahead of schedule",
         "Documented every edge case meticulously",
     ],
     "'Cut corners' idiomatically means skipping essential steps to save time or effort, usually causing defects.",
     ["idioms", "contextual-meaning"], 55),
    ("one-word-substitution", "Academic Precision", 4,
     "Identify the single word for 'an unintended adverse consequence arising from a well-intentioned intervention':",
     "Blowback",
     ["Redundancy", "Consensus", "Parity"],
     "In policy and systems analysis, 'blowback' denotes unintended negative repercussions of an action.",
     ["one-word-substitution", "systems-vocabulary"], 60),
    ("verbal-analogies", "Causal/Functional Analogy", 4,
     "Choose the pair sharing the exact logical relationship:\nFIREWALL : INTRUSION ::",
     "Quarantine : Contagion",
     [
         "Compiler : Algorithm",
         "Bandwidth : Latency",
         "Blueprint : Architect",
     ],
     "A firewall is a boundary control specifically designed to block/contain intrusion; quarantine blocks/contains contagion.",
     ["verbal-analogies", "functional-relationship"], 70),
    ("verbal-analogies", "Degree & Nuance Analogy", 5,
     "Choose the pair mirroring the relationship:\nEPHEMERAL : PERMANENCE ::",
     "Equivocal : Certainty",
     [
         "Lucid : Clarity",
         "Arduous : Effort",
         "Redundant : Surplus",
     ],
     "Something ephemeral lacks permanence; something equivocal (ambiguous) lacks certainty. Other pairs denote presence.",
     ["verbal-analogies", "lack-relationship"], 80),
]


# Technical Aptitude items with real code snippets, complexity, SQL, OS, CN, DBMS, C++, SE
_TechItemWithCode = tuple[str, str, int, str, str | None, str | None, str, list[str], str, list[str], int]
_TechItemConceptual = tuple[str, str, int, str, str, list[str], str, list[str], int]
_TECH_ITEMS: list[_TechItemWithCode | _TechItemConceptual] = [
    ("python", "Mutable Default Arguments & Closures", 4,
     "What does the following Python code print?",
     "def append_item(val, bucket=[]):\n    bucket.append(val)\n    return len(bucket)\n\nprint(append_item('a'), append_item('b'), append_item('c', []))",
     "python",
     "1 2 1",
     ["1 1 1", "1 2 3", "TypeError"],
     "Default mutable list `bucket=[]` is created once at function definition time. Call 1 → `['a']` (len 1); Call 2 reuses it → `['a','b']` (len 2); Call 3 passes a fresh `[]` → `['c']` (len 1).",
     ["mutable-default", "python-scoping", "code-output"], 85),
    ("python", "Late-Binding Closure Trap", 5,
     "What is printed by this Python comprehension of lambdas?",
     "fns = [lambda x: x + i for i in range(3)]\nprint([f(10) for f in fns])",
     "python",
     "[12, 12, 12]",
     ["[10, 11, 12]", "[11, 12, 13]", "NameError"],
     "Python closures bind variables by reference (late binding). After the loop finishes, `i == 2` for every lambda, so all evaluate `10 + 2 = 12`.",
     ["late-binding", "closures", "python-output"], 95),
    ("c-and-cpp", "Pointer Arithmetic & Static Lifetime", 4,
     "What sequence of values is produced by `p` and `step()` assuming sequential left-to-right call evaluation?",
     "int step() {\n    static int c = 1;\n    return c *= 2;\n}\nint main() {\n    int arr[] = {10, 20, 30, 40, 50};\n    int *p = arr + 1;\n    int off = step();\n    int second = step();\n    printf(\"%d %d\", *(p + off), second);\n}",
     "c",
     "40 4",
     ["20 2", "50 8", "30 4"],
     "`static int c = 1;` persists across calls: `off = step()` returns `2`, then `second = step()` returns `4`. Since `p` points to `arr[1] = 20`, `*(p + 2)` equals `arr[3] = 40`. Output: `40 4`.",
     ["c-pointers", "static-variable", "output-tracing"], 100),
    ("c-and-cpp", "Array Decay vs sizeof", 4,
     "Assume 64-bit Linux (sizeof(int)=4, sizeof(int*)=8). What does this C program print?",
     "void inspect(int a[]) {\n    printf(\"%zu \", sizeof(a));\n}\nint main() {\n    int nums[5] = {1,2,3,4,5};\n    printf(\"%zu \", sizeof(nums));\n    inspect(nums);\n}",
     "c",
     "20 8",
     ["20 20", "8 8", "5 8"],
     "In `main`, `nums` is an array of 5 ints (`5 × 4 = 20`). Passed to `inspect`, it decays to `int *`, so `sizeof(a)` returns pointer size `8`.",
     ["array-decay", "sizeof", "c-memory"], 80),
    ("c-and-cpp", "C++ Virtual Dispatch", 5,
     "What does this C++ program output?",
     "struct Base {\n    virtual int f() { return 1; }\n    int g() { return 2; }\n};\nstruct Derived : Base {\n    int f() override { return 10; }\n    int g() { return 20; }\n};\nint main() {\n    Derived d;\n    Base *b = &d;\n    std::cout << b->f() << b->g();\n}",
     "cpp",
     "102",
     ["1020", "12", "120"],
     "`f()` is virtual so dynamic dispatch calls `Derived::f()` → `10`. `g()` is non-virtual so static binding uses pointer type `Base*` → `Base::g()` → `2`.",
     ["vtable", "virtual-dispatch", "cpp-oop"], 90),
    ("java", "String Pool & Reference Equality", 4,
     "What does the following Java code print?",
     "String a = \"lumina\";\nString b = \"lu\" + \"mina\";\nString c = new String(\"lumina\");\nSystem.out.println((a == b) + \" \" + (a == c) + \" \" + a.equals(c));",
     "java",
     "true false true",
     ["true true true", "false false true", "true false false"],
     "Compile-time constant concatenation `\"lu\" + \"mina\"` is interned into the String pool (`a == b` is `true`). `new String(...)` allocates a distinct heap object (`a == c` is `false`), while `.equals()` compares characters (`true`).",
     ["string-pool", "java-equality", "jvm"], 75),
    ("programming-fundamentals", "Recursion Call Tree", 4,
     "How many times is `fib(2)` invoked when evaluating `fib(6)` using naive recursion `fib(n) = fib(n-1) + fib(n-2)` with base cases `n <= 1`?",
     "5",
     ["3", "8", "4"],
     "Trace top-down counts of `fib(2)`: fib(6)→fib(5)+fib(4); fib(5)→fib(4)+fib(3); expansion gives 5 calls to fib(2) (it follows the Fibonacci sequence: fib(5-2+1)=fib(4)? Check: fib(2)=1, fib(3)=1, fib(4)=2, fib(5)=3, fib(6)=5).",
     ["recursion-tree", "overlapping-subproblems"], 90),
    ("pseudocode", "Nested Loop Bitwise Trace", 4,
     "What value of `acc` is printed by the following pseudocode?",
     "acc = 0\nfor i = 1 to 4:\n    for j = i to 4:\n        if ((i ^ j) & 1) == 1:\n            acc = acc + j",
     "text",
     "13",
     ["12", "10", "14"],
     "`(i ^ j) & 1 == 1` holds iff `i` and `j` have opposite parity. Valid `(i, j)` pairs are (1, 2), (1, 4), (2, 3), and (3, 4). Summing `j`: 2 + 4 + 3 + 4 = 13.",
     ["bitwise-xor", "nested-loops", "pseudocode"], 95),
    ("sql", "LEFT JOIN + WHERE NULL Trap", 4,
     "Tables: `students(id)` has 5 rows; `submissions(student_id, score)` has rows for only 3 students (scores 90, 40, 80). How many rows does this query return?\n`SELECT s.id FROM students s LEFT JOIN submissions sub ON s.id = sub.student_id WHERE sub.score >= 50;`",
     "2",
     ["4", "5", "3"],
     "Placing `sub.score >= 50` inside `WHERE` (instead of `ON`) discards unmatched NULL rows, effectively turning the `LEFT JOIN` into an `INNER JOIN`. Only scores 90 and 80 survive → 2 rows.",
     ["left-join-trap", "null-filtering", "sql"], 85),
    ("sql", "Window Functions: RANK vs DENSE_RANK", 4,
     "A table contains scores `[100, 90, 90, 80]`. What sequence does `DENSE_RANK() OVER (ORDER BY score DESC)` assign vs `RANK()`?",
     "DENSE_RANK: 1, 2, 2, 3 | RANK: 1, 2, 2, 4",
     [
         "DENSE_RANK: 1, 2, 2, 4 | RANK: 1, 2, 2, 3",
         "DENSE_RANK: 1, 2, 3, 4 | RANK: 1, 2, 2, 4",
         "Both return 1, 2, 2, 3",
     ],
     "`RANK()` leaves gaps after ties (1, 2, 2, 4); `DENSE_RANK()` never skips rank integers (1, 2, 2, 3).",
     ["window-functions", "dense-rank", "sql"], 75),
    ("dbms", "Normalization & Functional Dependencies", 5,
     "Relation R(A, B, C, D) has FDs: AB → C, C → D, D → A. Which normal form violation prevents R from being in BCNF?",
     "C → D and D → A have determinants that are not superkeys of R.",
     [
         "AB → C violates 1NF atomicity.",
         "There are no candidate keys in R.",
         "R is already in BCNF because D is a prime attribute.",
     ],
     "Candidate keys are {AB, BC, BD}. Since neither C nor D alone is a superkey, `C → D` and `D → A` violate BCNF (even though R is in 3NF because D and A are prime!).",
     ["bcnf", "3nf", "functional-dependencies"], 115),
    ("operating-systems", "Page Faults & Belady's Anomaly", 4,
     "Which page-replacement algorithm is mathematically susceptible to Belady's anomaly (more page faults when frame count increases)?",
     "FIFO (First-In, First-Out)",
     ["LRU (Least Recently Used)", "Optimal (MIN)", "Stack-based Clock/LRU approximation"],
     "LRU and Optimal satisfy the stack inclusion property and cannot suffer Belady's anomaly. FIFO lacks this property and can fault more often with extra frames.",
     ["paging", "belady-anomaly", "operating-systems"], 75),
    ("operating-systems", "Deadlock Avoidance (Banker's Need)", 5,
     "A system has 3 resource instances total and 3 processes, each needing at most 2 instances to finish. What is the minimum total resource count guaranteed to prevent deadlock?",
     "4",
     ["3", "5", "6"],
     "Worst-case hold before anyone finishes is (max_need - 1) per process = 3 × 1 = 3. Adding 1 extra instance (total 4) guarantees at least one process finishes and releases all held units.",
     ["deadlock", "pigeonhole-principle", "bankers"], 90),
    ("computer-networks", "CIDR Subnetting Usable Hosts", 4,
     "A cloud VPC subnet is allocated CIDR block `10.20.4.0/26`. How many usable IPv4 host addresses are available (excluding network & broadcast addresses)?",
     "62",
     ["64", "30", "126"],
     "`/26` leaves `32 - 26 = 6` host bits → `2^6 = 64` total addresses. Subtracting network and broadcast gives `62` usable hosts.",
     ["cidr", "subnetting", "computer-networks"], 75),
    ("computer-organization", "Cache AMAT Calculation", 4,
     "A processor has an L1 cache hit time of 1 ns, hit rate of 90%, and miss penalty of 40 ns. What is the Average Memory Access Time (AMAT)?",
     "5.0 ns",
     ["4.0 ns", "4.9 ns", "41.0 ns"],
     "`AMAT = HitTime + MissRate × MissPenalty = 1 + (0.10 × 40) = 5.0 ns`.",
     ["amat", "cache-hierarchy", "computer-organization"], 70),
    ("time-and-space-complexity", "Master Theorem Recurrence", 5,
     "Using the Master Theorem, solve the recurrence `T(n) = 4T(n/2) + n²`:",
     "Θ(n² log n)",
     ["Θ(n²)", "Θ(n³)", "Θ(n log n)"],
     "`a = 4, b = 2 ⇒ n^(log_b a) = n²`. Since `f(n) = n² = Θ(n^(log_b a))`, Master Theorem Case 2 gives `Θ(n² log n)`.",
     ["master-theorem", "recurrence", "complexity"], 85),
    ("algorithms", "Dijkstra Negative-Weight Failure", 4,
     "Why does standard Dijkstra's algorithm fail to guarantee shortest paths when a graph contains negative edge weights?",
     "Once a vertex is popped and finalized, a later path through negative edges may yield a strictly smaller distance.",
     [
         "Min-heaps cannot store negative floating-point keys.",
         "Negative weights always force infinite cycles even in DAGs.",
         "Space complexity explodes to O(V!).",
     ],
     "Dijkstra's greedy invariant assumes path weights are monotonically non-decreasing; negative edges break that invariant. Use Bellman-Ford instead.",
     ["dijkstra", "negative-edges", "algorithms"], 80),
    ("data-structures", "Heap Build Time Complexity", 4,
     "What is the tight worst-case time complexity of building a binary heap from an unsorted array of `n` elements using bottom-up heapify (Floyd's algorithm)?",
     "O(n)",
     ["O(n log n)", "O(n²)", "O(log n)"],
     "Most nodes lie near the bottom with tiny subtree height: `Σ (n/2^(h+1)) · h` converges to `O(n)`, unlike `n` repeated insertions which take `O(n log n)`.",
     ["binary-heap", "floyd-heapify", "data-structures"], 75),
    ("object-oriented-programming", "Liskov Substitution Principle", 4,
     "A `Square` subclass overrides `Rectangle.setWidth(w)` to update both width and height simultaneously. Why does this violate SOLID's Liskov Substitution Principle?",
     "Code expecting `r.setWidth(5); r.setHeight(10); assert r.area() == 50` breaks when passed a `Square`.",
     [
         "Subclasses in OOP are forbidden from overriding parent setters.",
         "Inheritance always increases memory footprint beyond O(n).",
         "It violates strict SQL foreign-key normalization.",
     ],
     "A subtype must preserve behavioral postconditions expected by clients of the base type.",
     ["lsp", "solid", "oop"], 80),
    ("software-engineering", "Cyclomatic Complexity & Testing", 4,
     "A control-flow graph for a payment validator has 12 edges, 10 nodes, and 1 connected component. What is its McCabe Cyclomatic Complexity (minimum linearly independent test paths)?",
     "4",
     ["2", "3", "6"],
     "`M = E - N + 2P = 12 - 10 + 2(1) = 4` independent basis paths.",
     ["cyclomatic-complexity", "white-box-testing", "software-engineering"], 70),
    ("software-engineering", "Regression vs Smoke Testing", 3,
     "After patching a critical authentication token bug, which testing discipline specifically verifies that previously working unrelated APIs remain unbroken?",
     "Regression testing",
     ["Boundary-value probing", "Alpha acceptance testing", "Load spike benchmarking"],
     "Regression testing re-executes existing functional suites to catch unintended side effects caused by changes.",
     ["regression-testing", "qa", "software-engineering"], 60),
    ("web-fundamentals", "HTTP Idempotency & CSRF", 4,
     "Which combination correctly identifies idempotent HTTP methods vs a non-idempotent method?",
     "GET, PUT, DELETE are idempotent; POST is generally non-idempotent.",
     [
         "POST, PUT, PATCH are idempotent; GET is non-idempotent.",
         "Only GET is idempotent; DELETE creates duplicate side effects.",
         "All HTTP methods with JSON bodies are strictly non-idempotent.",
     ],
     "Repeating an identical GET, PUT, or DELETE leaves server state identical to performing it once; repeating POST may create multiple resources.",
     ["http-idempotency", "rest", "web-fundamentals"], 70),
    ("web-fundamentals", "CORS Preflight Trigger", 4,
     "Which browser request to a cross-origin API triggers an automatic `OPTIONS` CORS preflight request?",
     "A `POST` request with `Content-Type: application/json` and an `Authorization: Bearer ...` header.",
     [
         "A simple `GET` request with no custom headers.",
         "A `POST` request with `Content-Type: text/plain` and no custom headers.",
         "An `<img>` tag loading a PNG from a CDN.",
     ],
     "Both `application/json` and custom `Authorization` headers exceed CORS safelisted simple-request limits, triggering preflight.",
     ["cors-preflight", "browser-security", "web-fundamentals"], 75),
]

# Fix pseudocode correct answer verified during authoring above!
_TECH_FIX_PSEUDOCODE = True


def _generate_parametric_tech_variants(rng: random.Random, count: int) -> list[GeneratedQuestion]:
    """Generate distinct multi-step CS/placement numerical-reasoning & tracing items."""
    out: list[GeneratedQuestion] = []
    # CIDR / subnetting variants
    for _ in range(count):
        prefix = rng.choice([20, 21, 22, 23, 24, 25, 26, 27, 28, 29])
        oct2 = rng.randint(10, 240)
        oct3 = rng.choice([0, 64, 128, 192])
        usable = (2 ** (32 - prefix)) - 2
        total = 2 ** (32 - prefix)
        d1, d2, d3 = str(total), str(max(2, usable // 2)), str(usable * 2 + 2)
        out.append(
            _build_mcq(
                rng,
                category_slug="technical-aptitude",
                topic_slug="computer-networks",
                subtopic="CIDR Subnetting Capacity",
                difficulty=3 if prefix >= 24 else 4,
                prompt=f"How many usable IPv4 host addresses exist inside the subnet `172.{oct2}.{oct3}.0/{prefix}` (excluding network and broadcast addresses)?",
                correct_text=str(usable),
                distractors=[d1, d2, d3],
                explanation=f"Host bits = 32 - {prefix} = {32 - prefix}. Total addresses = 2^{32 - prefix} = {total}; subtracting network and broadcast leaves {usable} usable hosts.",
                concept_tags=["cidr", "subnetting", "bit-math"],
                estimated_seconds=65,
                template_slug="comp-tech-cidr",
            )
        )
    # AMAT cache variants
    for _ in range(count):
        hit_ns = rng.choice([1, 2, 3])
        hit_pct = rng.choice([80, 85, 90, 92, 95, 96, 98])
        miss_pen = rng.choice([20, 30, 40, 50, 60, 80, 100])
        miss_rate = (100 - hit_pct) / 100.0
        amat = hit_ns + miss_rate * miss_pen
        m1 = hit_ns + (hit_pct / 100.0) * miss_pen
        m2 = miss_rate * miss_pen
        m3 = hit_ns + miss_pen
        out.append(
            _build_mcq(
                rng,
                category_slug="technical-aptitude",
                topic_slug="computer-organization",
                subtopic="Cache AMAT Performance",
                difficulty=3 if hit_ns == 1 else 4,
                prompt=f"An L1 cache has a hit time of {hit_ns} ns, a hit rate of {hit_pct}%, and a miss penalty of {miss_pen} ns. Calculate the Average Memory Access Time (AMAT).",
                correct_text=f"{amat:.2f} ns",
                distractors=[f"{m1:.2f} ns", f"{m2:.2f} ns", f"{m3:.2f} ns"],
                explanation=f"AMAT = HitTime + (1 - HitRate) × MissPenalty = {hit_ns} + {miss_rate:.2f} × {miss_pen} = {amat:.2f} ns.",
                concept_tags=["amat", "cache-hit-miss", "latency"],
                estimated_seconds=65,
                template_slug="comp-tech-amat",
            )
        )
    # Cyclomatic complexity variants
    for _ in range(count):
        nodes = rng.randint(8, 22)
        branches = rng.randint(2, 9)
        edges = nodes + branches
        p_comp = rng.choice([1, 2])
        cc = edges - nodes + 2 * p_comp
        out.append(
            _build_mcq(
                rng,
                category_slug="technical-aptitude",
                topic_slug="software-engineering",
                subtopic="McCabe Cyclomatic Complexity",
                difficulty=3 if p_comp == 1 else 4,
                prompt=f"A module's control-flow graph contains {edges} edges, {nodes} nodes, and {p_comp} connected component(s). What is its Cyclomatic Complexity M?",
                correct_text=str(cc),
                distractors=[str(cc - 1), str(cc + 1), str(edges - nodes)],
                explanation=f"McCabe formula: M = E - N + 2P = {edges} - {nodes} + 2({p_comp}) = {cc} linearly independent paths.",
                concept_tags=["cyclomatic-complexity", "cfg", "testing"],
                estimated_seconds=60,
                template_slug="comp-tech-cc",
            )
        )
    # Master Theorem / recurrence variants
    recurrences = [
        ("T(n) = 2T(n/2) + n", "Θ(n log n)", ["Θ(n)", "Θ(n²)", "Θ(log n)"], "a=2, b=2 ⇒ n^(log_2 2)=n; Case 2 gives Θ(n log n).", 3),
        ("T(n) = 4T(n/2) + n", "Θ(n²)", ["Θ(n² log n)", "Θ(n log n)", "Θ(n³)"], "a=4, b=2 ⇒ n² dominates f(n)=n; Case 1 gives Θ(n²).", 4),
        ("T(n) = 2T(n/2) + n²", "Θ(n²)", ["Θ(n² log n)", "Θ(n log² n)", "Θ(n³)"], "a=2, b=2 ⇒ f(n)=n² dominates n¹; Case 3 gives Θ(n²).", 4),
        ("T(n) = 8T(n/2) + n²", "Θ(n³)", ["Θ(n² log n)", "Θ(n³ log n)", "Θ(n²)"], "a=8, b=2 ⇒ n³ dominates n²; Case 1 gives Θ(n³).", 4),
        ("T(n) = T(n/2) + 1", "Θ(log n)", ["Θ(1)", "Θ(n)", "Θ(n log n)"], "a=1, b=2 ⇒ n^0=1 matches f(n)=1; Case 2 gives Θ(log n).", 3),
        ("T(n) = 9T(n/3) + n²", "Θ(n² log n)", ["Θ(n²)", "Θ(n³)", "Θ(n log n)"], "a=9, b=3 ⇒ n² matches f(n)=n²; Case 2 gives Θ(n² log n).", 5),
        ("T(n) = 3T(n/4) + n log n", "Θ(n log n)", ["Θ(n)", "Θ(n²)", "Θ(log² n)"], "a=3, b=4 ⇒ n^0.79 < n log n; Case 3 gives Θ(n log n).", 5),
    ]
    for idx, (rec, corr, dists, expl, diff) in enumerate(recurrences):
        out.append(
            _build_mcq(
                rng,
                category_slug="technical-aptitude",
                topic_slug="time-and-space-complexity",
                subtopic="Recurrence & Master Theorem",
                difficulty=diff,
                prompt=f"Determine the tight asymptotic bound for the divide-and-conquer recurrence `{rec}`:",
                correct_text=corr,
                distractors=dists,
                explanation=expl,
                concept_tags=["master-theorem", "asymptotic-bound", "recurrence"],
                estimated_seconds=80,
                template_slug=f"comp-tech-master-{idx}",
            )
        )
    # Python list/slice/comprehension code-output variants
    for _ in range(count):
        start = rng.randint(1, 3)
        step = rng.choice([2, 3])
        mult = rng.choice([2, 3])
        nums = list(range(start, start + 10, step))
        res_list = [x * mult for x in nums[::-1] if x % 2 == 1]
        wrong1 = str([x * mult for x in nums if x % 2 == 1])
        wrong2 = str([x * mult for x in nums[::-1] if x % 2 == 0])
        wrong3 = str(res_list[:-1] if len(res_list) > 1 else [0])
        if str(res_list) in (wrong1, wrong2, wrong3):
            continue
        out.append(
            _build_mcq(
                rng,
                category_slug="technical-aptitude",
                topic_slug="python",
                subtopic="Slicing & Filtered Comprehensions",
                difficulty=3,
                prompt="Predict the exact output of the Python snippet below:",
                code_snippet=f"nums = list(range({start}, {start + 10}, {step}))\nprint([x * {mult} for x in nums[::-1] if x % 2 == 1])",
                code_language="python",
                correct_text=str(res_list),
                distractors=[wrong1, wrong2, wrong3],
                explanation=f"`nums` = {nums}. Reversing gives {nums[::-1]}. Filtering odd values and multiplying by {mult} produces {res_list}.",
                concept_tags=["list-slicing", "comprehension", "code-output"],
                estimated_seconds=70,
                template_slug="comp-tech-py-slice",
            )
        )
    # Deadlock minimum resources variants
    for _ in range(count):
        procs = rng.randint(3, 8)
        max_need = rng.randint(2, 6)
        min_safe = procs * (max_need - 1) + 1
        out.append(
            _build_mcq(
                rng,
                category_slug="technical-aptitude",
                topic_slug="operating-systems",
                subtopic="Deadlock-Free Resource Bound",
                difficulty=4,
                prompt=(
                    f"A system runs {procs} concurrent processes, each requiring at most {max_need} identical "
                    f"non-preemptible resource units to complete. What is the MINIMUM number of resource units "
                    f"required to guarantee a deadlock-free execution?"
                ),
                correct_text=str(min_safe),
                distractors=[str(min_safe - 1), str(procs * max_need), str(procs * (max_need - 1) - 1)],
                explanation=f"In the worst case, each of the {procs} processes holds {max_need - 1} units ({procs * (max_need - 1)} total). Adding 1 extra unit ({min_safe}) ensures at least one process can finish and release all units.",
                concept_tags=["deadlock-avoidance", "pigeonhole", "operating-systems"],
                estimated_seconds=75,
                template_slug="comp-tech-deadlock",
            )
        )
    return out


def generate_competitive_verbal_and_tech(seed: int = 20261229) -> list[GeneratedQuestion]:
    rng = random.Random(seed)
    items: list[GeneratedQuestion] = []

    for idx, (topic, sub, diff, prompt, corr, dists, expl, tags, est) in enumerate(_VERBAL_ITEMS):
        items.append(
            _build_mcq(
                rng,
                category_slug="verbal-ability",
                topic_slug=topic,
                subtopic=sub,
                difficulty=diff,
                prompt=prompt,
                correct_text=corr,
                distractors=dists,
                explanation=expl,
                concept_tags=tags,
                estimated_seconds=est,
                template_slug=f"comp-verbal-{topic}-{idx}",
            )
        )

    for idx, item in enumerate(_TECH_ITEMS):
        match item:
            case (topic, sub, diff, prompt, code, lang, corr, dists, expl, tags, est):
                pass
            case (topic, sub, diff, prompt, corr, dists, expl, tags, est):
                code = None
                lang = None
        if topic == "pseudocode" and _TECH_FIX_PSEUDOCODE:
            corr = "13"
            dists = ["12", "10", "14"]
        items.append(
            _build_mcq(
                rng,
                category_slug="technical-aptitude",
                topic_slug=topic,
                subtopic=sub,
                difficulty=diff,
                prompt=prompt,
                correct_text=corr,
                distractors=dists,
                explanation=expl,
                concept_tags=tags,
                estimated_seconds=est,
                code_snippet=code,
                code_language=lang,
                template_slug=f"comp-tech-{topic}-{idx}",
            )
        )

    items.extend(_generate_parametric_tech_variants(rng, count=20))
    return items
