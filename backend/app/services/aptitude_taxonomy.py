"""Canonical Aptitude Taxonomy, Source Registry, and Company-Style Pattern Registry.

Explicitly excludes Psychometric Practice and personality assessments.
"""

from __future__ import annotations

from typing import Any

# (slug, name, description, display_order, [(topic_slug, topic_name, subtopics)])
APTITUDE_TAXONOMY: list[tuple[str, str, str, int, list[tuple[str, str, list[str]]]]] = [
    (
        "quantitative-aptitude",
        "Quantitative Aptitude",
        "Numerical reasoning, arithmetic, algebra, geometry, combinatorics, and data sufficiency.",
        1,
        [
            ("number-systems", "Number Systems", ["Divisibility", "Remainders", "Unit Digit", "Factors"]),
            ("hcf-and-lcm", "HCF and LCM", ["Prime Factorization", "Word Problems", "Coprime Numbers"]),
            ("simplification", "Simplification", ["BODMAS", "Surds and Indices", "Approximation"]),
            ("fractions-and-decimals", "Fractions and Decimals", ["Recurring Decimals", "Comparison"]),
            ("percentages", "Percentages", ["Successive Change", "Population Growth", "Base Change"]),
            ("ratio-and-proportion", "Ratio and Proportion", ["Direct & Inverse", "Compounded Ratio"]),
            ("averages", "Averages", ["Weighted Average", "Replacement", "Running Average"]),
            ("profit-and-loss", "Profit and Loss", ["Cost & Selling Price", "Marked Price", "Dishonest Dealer"]),
            ("discounts", "Discounts", ["Successive Discounts", "Equivalent Discount"]),
            ("simple-interest", "Simple Interest", ["Principal & Rate", "Installments"]),
            ("compound-interest", "Compound Interest", ["Annual & Half-Yearly", "SI vs CI Difference"]),
            ("time-and-work", "Time and Work", ["Efficiency", "Alternate Days", "Work & Wages"]),
            ("pipes-and-cisterns", "Pipes and Cisterns", ["Inlet & Outlet", "Leaks"]),
            ("speed-time-and-distance", "Speed, Time and Distance", ["Average Speed", "Relative Speed"]),
            ("problems-on-trains", "Problems on Trains", ["Crossing Objects", "Opposite & Same Direction"]),
            ("boats-and-streams", "Boats and Streams", ["Upstream & Downstream", "Still Water Speed"]),
            ("problems-on-ages", "Problems on Ages", ["Linear Equations", "Age Ratios"]),
            ("mixture-and-alligation", "Mixture and Alligation", ["Rule of Alligation", "Repeated Dilution"]),
            ("partnership", "Partnership", ["Simple Partnership", "Compound Partnership"]),
            ("probability", "Probability", ["Basic Events", "Conditional", "Bayes Intuition"]),
            ("permutations-and-combinations", "Permutations and Combinations", ["Arrangements", "Selections", "Circular"]),
            ("algebra", "Algebra", ["Linear Equations", "Quadratic Equations", "Inequalities"]),
            ("geometry", "Geometry", ["Triangles", "Circles", "Lines and Angles", "Polygons"]),
            ("mensuration", "Mensuration", ["2D Areas", "3D Volumes", "Surface Area"]),
            ("progressions", "Progressions", ["Arithmetic Progression", "Geometric Progression", "Harmonic"]),
            ("logarithms", "Logarithms", ["Log Laws", "Change of Base", "Equations"]),
            ("data-sufficiency", "Data Sufficiency", ["Two-Statement Analysis", "Uniqueness Check"]),
        ],
    ),
    (
        "logical-reasoning",
        "Logical Reasoning",
        "Deductive, inductive, analytical, sequential, spatial, and pattern-based reasoning.",
        2,
        [
            ("number-series", "Number Series", ["Arithmetic", "Difference", "Alternating", "Wrong Term"]),
            ("letter-series", "Letter Series", ["Alpha Shifts", "Skipping Patterns"]),
            ("coding-and-decoding", "Coding and Decoding", ["Letter Shift", "Substitution", "Symbol Coding"]),
            ("blood-relations", "Blood Relations", ["Family Tree", "Coded Relations"]),
            ("direction-sense", "Direction Sense", ["Turns", "Pythagorean Distance", "Shadows"]),
            ("linear-seating-arrangements", "Linear Seating Arrangements", ["Single Row", "Dual Row"]),
            ("circular-seating-arrangements", "Circular Seating Arrangements", ["Facing Center", "Outward Facing"]),
            ("logical-puzzles", "Logical Puzzles", ["Grid Puzzles", "Attribute Matching"]),
            ("syllogisms", "Syllogisms", ["All/Some/No", "Possibility Cases"]),
            ("analogies", "Analogies", ["Word Pairs", "Number Analogies"]),
            ("classification", "Classification", ["Odd One Out", "Semantic Grouping"]),
            ("statement-and-conclusion", "Statement and Conclusion", ["Valid Inference", "Definite Deduction"]),
            ("statement-and-assumption", "Statement and Assumption", ["Implicit Assumptions"]),
            ("cause-and-effect", "Cause and Effect", ["Causal Links", "Common Cause"]),
            ("ranking-and-ordering", "Ranking and Ordering", ["Position Counting", "Comparison Chains"]),
            ("calendar-problems", "Calendar Problems", ["Odd Days", "Leap Years", "Day Lookup"]),
            ("clock-problems", "Clock Problems", ["Angle Between Hands", "Coincidence", "Faulty Clocks"]),
            ("venn-diagrams", "Venn Diagrams", ["Set Overlap", "Two & Three Sets"]),
            ("logical-deductions", "Logical Deductions", ["If-Then Rules", "Contrapositive"]),
            ("analytical-reasoning", "Analytical Reasoning", ["Scheduling", "Grouping"]),
            ("non-verbal-reasoning", "Non-Verbal Reasoning", ["Mirror/Water Image", "Paper Folding"]),
            ("pattern-recognition", "Pattern Recognition", ["Matrices", "Sequence Rules"]),
        ],
    ),
    (
        "verbal-ability",
        "Verbal Ability",
        "Grammar, vocabulary, comprehension, sentence structure, and critical reading.",
        3,
        [
            ("grammar", "Grammar", ["Subject-Verb Agreement", "Tenses", "Modifiers", "Articles"]),
            ("vocabulary", "Vocabulary", ["Contextual Usage", "Roots & Prefixes"]),
            ("synonyms", "Synonyms", ["Nuance & Register"]),
            ("antonyms", "Antonyms", ["Direct Opposites", "Contextual Contrast"]),
            ("sentence-correction", "Sentence Correction", ["Parallelism", "Concision"]),
            ("error-identification", "Error Identification", ["Spotting Errors", "Prepositions"]),
            ("fill-in-the-blanks", "Fill in the Blanks", ["Single Blank", "Double Blank"]),
            ("reading-comprehension", "Reading Comprehension", ["Main Idea", "Inference", "Tone"]),
            ("para-jumbles", "Para Jumbles", ["Coherence", "Pronoun Links"]),
            ("sentence-completion", "Sentence Completion", ["Logical Transitions"]),
            ("sentence-improvement", "Sentence Improvement", ["Phrasal Precision"]),
            ("idioms-and-phrases", "Idioms and Phrases", ["Common Idioms", "Contextual Meaning"]),
            ("one-word-substitution", "One-Word Substitution", ["Academic & Formal Terms"]),
            ("verbal-analogies", "Verbal Analogies", ["Relationship Mapping"]),
            ("critical-reading", "Critical Reading", ["Strengthen & Weaken", "Flaw Identification"]),
        ],
    ),
    (
        "data-interpretation",
        "Data Interpretation",
        "Interactive chart, table, caselet, growth-rate, and statistical analysis computed from real datasets.",
        4,
        [
            ("tables", "Tables", ["Multi-Column Totals", "Row Ratios", "Cross-Tabulation"]),
            ("bar-graphs", "Bar Graphs", ["Grouped Bars", "Category Comparison"]),
            ("line-graphs", "Line Graphs", ["Trend Analysis", "Peak & Trough"]),
            ("pie-charts", "Pie Charts", ["Sector Share", "Central Angle"]),
            ("mixed-graphical-datasets", "Mixed Graphical Datasets", ["Bar + Line", "Table + Chart"]),
            ("caselet-based-interpretation", "Caselet-Based Interpretation", ["Text to Matrix"]),
            ("percentage-comparisons", "Percentage Comparisons", ["Percent More/Less", "Share Shift"]),
            ("growth-rate-analysis", "Growth-Rate Analysis", ["YoY Growth", "CAGR Approximation"]),
            ("ratio-comparisons", "Ratio Comparisons", ["Simplified Ratios", "Difference of Ratios"]),
            ("statistical-interpretation", "Statistical Interpretation", ["Mean, Median, Range"]),
        ],
    ),
    (
        "technical-aptitude",
        "Technical Aptitude",
        "Objective conceptual reasoning, code-output tracing, CS fundamentals, and systems knowledge.",
        5,
        [
            ("programming-fundamentals", "Programming Fundamentals", ["Control Flow", "Recursion", "Scope"]),
            ("pseudocode", "Pseudocode", ["Loop Tracing", "Bitwise Logic"]),
            ("java", "Java", ["Collections", "JVM & Memory", "Strings"]),
            ("python", "Python", ["Mutability", "Comprehensions", "Generators"]),
            ("c-and-cpp", "C and C++", ["Pointers", "Output Tracing", "Memory Layout"]),
            ("object-oriented-programming", "Object-Oriented Programming", ["Inheritance", "Polymorphism", "SOLID"]),
            ("data-structures", "Data Structures", ["Arrays", "Trees", "Graphs", "Heaps", "Hashing"]),
            ("algorithms", "Algorithms", ["Sorting", "Searching", "Greedy", "DP", "BFS/DFS"]),
            ("time-and-space-complexity", "Time and Space Complexity", ["Big-O", "Recurrence Relations"]),
            ("dbms", "DBMS", ["Normalization", "ACID", "Indexing", "Transactions"]),
            ("sql", "SQL", ["Joins", "Aggregations", "Subqueries", "Window Functions"]),
            ("operating-systems", "Operating Systems", ["Scheduling", "Deadlocks", "Paging", "Threads"]),
            ("computer-networks", "Computer Networks", ["OSI/TCP-IP", "HTTP", "Subnetting", "DNS"]),
            ("computer-organization", "Computer Organization", ["Cache", "Pipelining", "Number Representation"]),
            ("software-engineering", "Software Engineering", ["SDLC", "Testing", "Version Control"]),
            ("web-fundamentals", "Web Fundamentals", ["REST", "Browser Security", "CORS", "Caching"]),
        ],
    ),
]

DEFAULT_QUESTION_SOURCES: list[dict[str, Any]] = [
    {
        "slug": "python-generator",
        "name": "Lumina Deterministic Python Generators",
        "source_type": "python_generator",
        "base_url": None,
        "license_name": "Internal / MIT-compatible",
        "attribution_text": "Generated deterministically by Lumina Intel algorithmic templates.",
        "is_enabled": True,
        "target_weight_pct": 30,
    },
    {
        "slug": "deepmind-math-local",
        "name": "DeepMind Mathematics Local Generator Adapter",
        "source_type": "python_generator",
        "base_url": "https://github.com/google-deepmind/mathematics_dataset",
        "license_name": "Apache-2.0",
        "attribution_text": "Adapted algebra/arithmetic generation patterns inspired by DeepMind Mathematics Dataset (Apache-2.0).",
        "is_enabled": True,
        "target_weight_pct": 10,
    },
    {
        "slug": "curated-internal",
        "name": "Lumina Verified Curated Seed Bank",
        "source_type": "curated",
        "base_url": None,
        "license_name": "Internal",
        "attribution_text": "Original Lumina Intel conceptual, verbal, reasoning, and technical items.",
        "is_enabled": True,
        "target_weight_pct": 10,
    },
    {
        "slug": "llm-generator",
        "name": "Lumina AI Question Generator (Pydantic Validated)",
        "source_type": "llm_generator",
        "base_url": None,
        "license_name": "Internal Generated",
        "attribution_text": "Generated via configured LLM provider and gated by validation pipeline.",
        "is_enabled": False,
        "target_weight_pct": 20,
    },
    {
        "slug": "aptitude-api",
        "name": "Aptitude API (Community)",
        "source_type": "external_api",
        "base_url": "https://aptitude-gold.vercel.app",
        "license_name": "Unverified Community — Review Required",
        "attribution_text": "Source: https://github.com/Thiru-kumaran-R/Aptitude-API (verify licensing before enabling in production).",
        "is_enabled": False,
        "target_weight_pct": 10,
    },
    {
        "slug": "huggingface-gsm8k",
        "name": "Hugging Face GSM8K (openai/gsm8k)",
        "source_type": "dataset",
        "base_url": "https://datasets-server.huggingface.co/rows",
        "license_name": "MIT",
        "attribution_text": "Dataset: openai/gsm8k via Hugging Face Datasets Server (MIT License).",
        "is_enabled": True,
        "target_weight_pct": 10,
    },
    {
        "slug": "open-trivia-db",
        "name": "Open Trivia DB (Supplementary CS/Math)",
        "source_type": "external_api",
        "base_url": "https://opentdb.com/api.php",
        "license_name": "CC BY-SA 4.0",
        "attribution_text": "Questions provided by Open Trivia Database (opentdb.com, CC BY-SA 4.0).",
        "is_enabled": True,
        "target_weight_pct": 5,
    },
    {
        "slug": "quizapi",
        "name": "QuizAPI (Technical Supplementary)",
        "source_type": "external_api",
        "base_url": "https://quizapi.io/api/v1/questions",
        "license_name": "QuizAPI Free-Tier Terms",
        "attribution_text": "Source: https://quizapi.io (requires configured APTITUDE_QUIZAPI_KEY).",
        "is_enabled": False,
        "target_weight_pct": 5,
    },
    {
        "slug": "faculty-author",
        "name": "Faculty & Authorized Admin Authors",
        "source_type": "faculty",
        "base_url": None,
        "license_name": "Institutional Internal",
        "attribution_text": "Authored and verified by authorized faculty or platform administrators.",
        "is_enabled": True,
        "target_weight_pct": 10,
    },
]

# Configurable company-pattern registry. All start unverified/disabled so speculative patterns
# are never served as official exam blueprints until verified by an authorized admin.
DEFAULT_COMPANY_PATTERNS: list[dict[str, Any]] = [
    {"slug": "tcs", "company_name": "TCS", "assessment_type": "Company-Style Mock Test"},
    {"slug": "infosys", "company_name": "Infosys", "assessment_type": "Company-Style Mock Test"},
    {"slug": "wipro", "company_name": "Wipro", "assessment_type": "Company-Style Mock Test"},
    {"slug": "accenture", "company_name": "Accenture", "assessment_type": "Company-Style Mock Test"},
    {"slug": "cognizant", "company_name": "Cognizant", "assessment_type": "Company-Style Mock Test"},
    {"slug": "capgemini", "company_name": "Capgemini", "assessment_type": "Company-Style Mock Test"},
    {"slug": "hcltech", "company_name": "HCLTech", "assessment_type": "Company-Style Mock Test"},
    {"slug": "tech-mahindra", "company_name": "Tech Mahindra", "assessment_type": "Company-Style Mock Test"},
    {"slug": "ibm", "company_name": "IBM", "assessment_type": "Company-Style Mock Test"},
    {"slug": "deloitte", "company_name": "Deloitte", "assessment_type": "Company-Style Mock Test"},
]

DIFFICULTY_LABELS: dict[int, str] = {
    1: "Beginner",
    2: "Easy",
    3: "Medium",
    4: "Hard",
    5: "Expert",
}

DIFFICULTY_FROM_LABEL: dict[str, int] = {v.casefold(): k for k, v in DIFFICULTY_LABELS.items()}

FORBIDDEN_PSYCHOMETRIC_TERMS: tuple[str, ...] = (
    "mbti",
    "myers-briggs",
    "big five",
    "ocean personality",
    "enneagram",
    "personality trait",
    "psychometric",
    "introvert vs extrovert",
)


def topic_lookup_map() -> dict[str, str]:
    """Return topic_slug -> category_slug mapping."""
    mapping: dict[str, str] = {}
    for cat_slug, _cat_name, _desc, _order, topics in APTITUDE_TAXONOMY:
        for topic_slug, _topic_name, _subs in topics:
            mapping[topic_slug] = cat_slug
    return mapping
