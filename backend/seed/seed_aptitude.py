"""Idempotent seed for the Intelligent Aptitude Preparation & Assessment Platform.

Seeds taxonomy (5 categories, 90 topics), source registry, unverified company-pattern
registry, curated verbal/logical/technical items, and deterministic Python-generated
questions so the platform operates fully offline with zero live API dependency.
Never seeds fake student attempts, scores, rankings, or verified badges.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import SessionLocal
from app.models.aptitude import (
    AptitudeDailyChallenge,
    AptitudeQuestion,
    AptitudeTestConfig,
    AptitudeTestSection,
    AptitudeTournament,
)
from app.services.aptitude_generators import GeneratedQuestion
from app.services.aptitude_generators_extended import generate_balanced_batch
from app.services.aptitude_question_bank_service import (
    ensure_taxonomy_and_registries,
    ingest_generated_question,
)


def _curated_mcq(
    *,
    category_slug: str,
    topic_slug: str,
    subtopic: str,
    difficulty: int,
    prompt: str,
    options: list[str],
    correct_idx: int,
    explanation: str,
    shortcuts: list[str] | None = None,
    code_snippet: str | None = None,
    code_language: str | None = None,
    concept_tags: list[str] | None = None,
    estimated_seconds: int = 50,
    template_slug: str = "curated-seed",
) -> GeneratedQuestion:
    keys = ["A", "B", "C", "D"]
    opt_tuples = [(keys[i], lbl, i == correct_idx) for i, lbl in enumerate(options)]
    return GeneratedQuestion(
        category_slug=category_slug,
        topic_slug=topic_slug,
        subtopic=subtopic,
        difficulty=difficulty,
        question_type="mcq",
        prompt=prompt,
        options=opt_tuples,
        correct_answer={"key": keys[correct_idx], "value": options[correct_idx]},
        explanation=explanation,
        alternative_methods=[],
        shortcut_methods=shortcuts or [],
        concept_tags=concept_tags or [topic_slug],
        estimated_seconds=estimated_seconds,
        template_slug=template_slug,
        generation_params={"curated": True},
        code_snippet=code_snippet,
        code_language=code_language,
        source_slug="curated-internal",
        verified_for_proctored=True,
    )


CURATED_QUESTIONS: list[GeneratedQuestion] = [
    # --- Logical Reasoning ---
    _curated_mcq(
        category_slug="logical-reasoning",
        topic_slug="blood-relations",
        subtopic="Family Tree",
        difficulty=2,
        prompt="Pointing to a photograph, Maya says, 'He is the only son of my father's only daughter.' How is the person in the photograph related to Maya?",
        options=["Brother", "Son", "Nephew", "Cousin"],
        correct_idx=1,
        explanation="'My father's only daughter' refers to Maya herself. The only son of Maya is her son.",
        shortcuts=["Replace nested possessive phrases from the speaker outward."],
    ),
    _curated_mcq(
        category_slug="logical-reasoning",
        topic_slug="direction-sense",
        subtopic="Pythagorean Distance",
        difficulty=2,
        prompt="Rohan walks 6 km North, then turns right and walks 8 km East. How far is he from his starting point in a straight line?",
        options=["10 km", "12 km", "14 km", "9 km"],
        correct_idx=0,
        explanation="By the Pythagorean theorem, distance = sqrt(6² + 8²) = sqrt(36 + 64) = sqrt(100) = 10 km.",
        shortcuts=["Recognize the 3-4-5 Pythagorean triple scaled by 2 → 6-8-10."],
    ),
    _curated_mcq(
        category_slug="logical-reasoning",
        topic_slug="syllogisms",
        subtopic="All/Some/No",
        difficulty=3,
        prompt="Statements: (1) All servers are computers. (2) Some computers are laptops. Which conclusion definitely follows?",
        options=[
            "All servers are laptops",
            "Some laptops are computers",
            "No server is a laptop",
            "All computers are servers",
        ],
        correct_idx=1,
        explanation="Because 'Some computers are laptops' is symmetric, 'Some laptops are computers' definitely follows. No direct link between servers and laptops is guaranteed.",
        shortcuts=["Convert 'Some A are B' directly to 'Some B are A'."],
    ),
    _curated_mcq(
        category_slug="logical-reasoning",
        topic_slug="clock-problems",
        subtopic="Angle Between Hands",
        difficulty=3,
        prompt="What is the acute angle between the hour and minute hands of a clock at 3:30?",
        options=["75°", "90°", "60°", "82.5°"],
        correct_idx=0,
        explanation="Angle = |30H - 5.5M| = |30(3) - 5.5(30)| = |90 - 165| = 75°.",
        shortcuts=["Use |30H - 11M/2|."],
    ),
    _curated_mcq(
        category_slug="logical-reasoning",
        topic_slug="ranking-and-ordering",
        subtopic="Position Counting",
        difficulty=1,
        prompt="In a queue of 35 students, Priya ranks 14th from the top. What is her rank from the bottom?",
        options=["21st", "22nd", "20th", "23rd"],
        correct_idx=1,
        explanation="Rank from bottom = Total - Rank from top + 1 = 35 - 14 + 1 = 22nd.",
        shortcuts=["Always add 1 when switching between top and bottom ranks."],
    ),
    _curated_mcq(
        category_slug="logical-reasoning",
        topic_slug="circular-seating-arrangements",
        subtopic="Facing Center",
        difficulty=3,
        prompt="Six friends A, B, C, D, E, F sit around a circular table facing the center. A sits opposite D. B sits immediately to A's left. C sits opposite B. Who sits immediately to D's left?",
        options=["A", "C", "F", "E"],
        correct_idx=1,
        explanation="Facing the center around a circle of 6: if A is at position 0, D is at 3. B is at A's left (clockwise 1), so C (opposite B) is at 4, which is immediately to D's left.",
        shortcuts=["Index seats 0..5 mod 6; opposite of seat i is (i+3) mod 6."],
    ),
    _curated_mcq(
        category_slug="logical-reasoning",
        topic_slug="calendar-problems",
        subtopic="Odd Days",
        difficulty=3,
        prompt="If January 1 of a non-leap year is a Wednesday, what day of the week is January 1 of the next year?",
        options=["Wednesday", "Thursday", "Friday", "Tuesday"],
        correct_idx=1,
        explanation="A non-leap year has 365 days = 52 weeks + 1 odd day, so the day shifts forward by 1 to Thursday.",
        shortcuts=["Add +1 day for ordinary years, +2 days when crossing Feb 29."],
    ),
    _curated_mcq(
        category_slug="logical-reasoning",
        topic_slug="statement-and-conclusion",
        subtopic="Valid Inference",
        difficulty=3,
        prompt="Statement: 'All microservices using Redis caching reduced median API latency below 50 ms.' Which conclusion is definitely true?",
        options=[
            "Every API in the company is under 50 ms",
            "Any microservice with median latency of 120 ms is not using Redis caching",
            "Redis is the only way to achieve under 50 ms latency",
            "Adding Redis eliminates all database load",
        ],
        correct_idx=1,
        explanation="The contrapositive of 'If P then Q' is 'If not Q then not P'. Latency >= 50 ms implies it is not using Redis caching.",
        shortcuts=["Use the contrapositive rule to test necessity vs sufficiency."],
    ),
    _curated_mcq(
        category_slug="logical-reasoning",
        topic_slug="venn-diagrams",
        subtopic="Set Overlap",
        difficulty=2,
        prompt="Among 60 students, 35 know Python, 28 know Java, and 12 know both. How many know neither language?",
        options=["9", "11", "15", "7"],
        correct_idx=0,
        explanation="At least one = 35 + 28 - 12 = 51. Neither = 60 - 51 = 9.",
        shortcuts=["n(A ∪ B) = n(A) + n(B) - n(A ∩ B)."],
    ),
    _curated_mcq(
        category_slug="logical-reasoning",
        topic_slug="analogies",
        subtopic="Word Pairs",
        difficulty=1,
        prompt="Compiler : Source Code :: Interpreter : ?",
        options=["Machine code", "Bytecode", "Source code (line by line)", "Database schema"],
        correct_idx=2,
        explanation="Both compilers and interpreters process source code, with interpreters executing it directly line by line.",
    ),
    # --- Verbal Ability ---
    _curated_mcq(
        category_slug="verbal-ability",
        topic_slug="grammar",
        subtopic="Subject-Verb Agreement",
        difficulty=2,
        prompt="Choose the grammatically correct sentence.",
        options=[
            "Neither the manager nor the engineers was notified.",
            "Neither the manager nor the engineers were notified.",
            "Neither the manager nor the engineers is notified.",
            "Neither the manager or the engineers were notified.",
        ],
        correct_idx=1,
        explanation="With 'neither...nor', the verb agrees with the nearer subject ('engineers', plural), requiring 'were'.",
        shortcuts=["Match verb number to the subject closest to the verb."],
    ),
    _curated_mcq(
        category_slug="verbal-ability",
        topic_slug="synonyms",
        subtopic="Nuance & Register",
        difficulty=2,
        prompt="Select the word closest in meaning to 'PRAGMATIC'.",
        options=["Idealistic", "Practical", "Ambiguous", "Hostile"],
        correct_idx=1,
        explanation="'Pragmatic' describes dealing with things sensibly and realistically, making 'practical' the closest synonym.",
    ),
    _curated_mcq(
        category_slug="verbal-ability",
        topic_slug="antonyms",
        subtopic="Direct Opposites",
        difficulty=2,
        prompt="Select the word most opposite in meaning to 'MITIGATE'.",
        options=["Alleviate", "Aggravate", "Soften", "Resolve"],
        correct_idx=1,
        explanation="'Mitigate' means to make less severe; its opposite is 'aggravate' (make worse).",
    ),
    _curated_mcq(
        category_slug="verbal-ability",
        topic_slug="sentence-correction",
        subtopic="Parallelism",
        difficulty=3,
        prompt="Choose the best replacement for the underlined phrase: 'She enjoys coding, testing, and to deploy microservices.'",
        options=[
            "and deploying microservices",
            "and deploy microservices",
            "and deployment of microservices",
            "No correction needed",
        ],
        correct_idx=0,
        explanation="Parallel structure requires matching gerund forms: 'coding, testing, and deploying'.",
        shortcuts=["Ensure every item in a list uses the same grammatical form."],
    ),
    _curated_mcq(
        category_slug="verbal-ability",
        topic_slug="idioms-and-phrases",
        subtopic="Common Idioms",
        difficulty=2,
        prompt="What does the idiom 'hit the nail on the head' mean?",
        options=[
            "Cause an accidental mistake",
            "Identify the exact point or solution",
            "Postpone a difficult decision",
            "Start working overtime",
        ],
        correct_idx=1,
        explanation="To 'hit the nail on the head' means to describe or identify something with exact accuracy.",
    ),
    _curated_mcq(
        category_slug="verbal-ability",
        topic_slug="one-word-substitution",
        subtopic="Academic & Formal Terms",
        difficulty=2,
        prompt="One word for 'a person who can speak two languages fluently':",
        options=["Polyglot", "Bilingual", "Linguist", "Eloquence"],
        correct_idx=1,
        explanation="'Bilingual' specifically denotes fluency in two languages; 'polyglot' denotes many.",
    ),
    _curated_mcq(
        category_slug="verbal-ability",
        topic_slug="fill-in-the-blanks",
        subtopic="Double Blank",
        difficulty=3,
        prompt="Although the initial rollout looked ______, subsequent load tests revealed a ______ memory leak under peak concurrency.",
        options=[
            "unstable ... trivial",
            "promising ... critical",
            "flawed ... benign",
            "delayed ... negligible",
        ],
        correct_idx=1,
        explanation="'Although' signals contrast: a positive initial impression ('promising') contrasts with a serious flaw ('critical').",
        shortcuts=["Look for contrast markers ('although', 'despite', 'however') first."],
    ),
    _curated_mcq(
        category_slug="verbal-ability",
        topic_slug="reading-comprehension",
        subtopic="Inference",
        difficulty=3,
        prompt="Passage: 'Automated tests catch regressions rapidly, yet they verify only the behaviors explicitly encoded by engineers. Exploratory testing uncovers unanticipated edge cases.' What can be inferred?",
        options=[
            "Automated tests should be replaced completely",
            "Automated and exploratory testing serve complementary roles",
            "Exploratory testing runs faster than automation",
            "Engineers never miss requirements",
        ],
        correct_idx=1,
        explanation="The passage highlights distinct strengths of both approaches, supporting that they complement each other.",
    ),
    _curated_mcq(
        category_slug="verbal-ability",
        topic_slug="para-jumbles",
        subtopic="Coherence",
        difficulty=4,
        prompt="Order the sentences coherently: (P) As a result, query latency dropped 60%. (Q) The team analyzed slow SQL plans. (R) They added a composite index on the join columns.",
        options=["Q-R-P", "P-Q-R", "R-Q-P", "Q-P-R"],
        correct_idx=0,
        explanation="Diagnosis (Q) leads to action (R), which produces the outcome signaled by 'As a result' (P).",
        shortcuts=["Anchor transition phrases like 'As a result' after their cause."],
    ),
    _curated_mcq(
        category_slug="verbal-ability",
        topic_slug="critical-reading",
        subtopic="Strengthen & Weaken",
        difficulty=4,
        prompt="Claim: 'Moving our batch job to Redis queues cut processing time in half.' Which finding most weakens this claim?",
        options=[
            "Engineers used the same Python version",
            "The batch job dataset was cut to half its size during the same week",
            "Memory utilization increased by 10%",
            "Queue monitoring dashboards were added",
        ],
        correct_idx=1,
        explanation="Halving the input size provides an alternative explanation for the speed improvement, weakening causal attribution to Redis.",
    ),
    # --- Technical Aptitude ---
    _curated_mcq(
        category_slug="technical-aptitude",
        topic_slug="python",
        subtopic="Mutability",
        difficulty=2,
        prompt="What does the following Python code output?",
        code_snippet="a = [1, 2, 3]\nb = a\nb.append(4)\nprint(len(a), len(b))",
        code_language="python",
        options=["3 4", "4 4", "3 3", "TypeError"],
        correct_idx=1,
        explanation="Assignment binds 'b' to the same mutable list object as 'a'. Appending through 'b' mutates both references, so both have length 4.",
        shortcuts=["Use b = a.copy() or list(a) when an independent shallow copy is needed."],
    ),
    _curated_mcq(
        category_slug="technical-aptitude",
        topic_slug="pseudocode",
        subtopic="Loop Tracing",
        difficulty=2,
        prompt="What is the final value of 'total'?",
        code_snippet="total = 0\nfor i from 1 to 5:\n    if i % 2 == 1:\n        total = total + i * 2\nprint(total)",
        code_language="text",
        options=["12", "18", "15", "30"],
        correct_idx=1,
        explanation="Odd values are 1, 3, 5. total = 2 + 6 + 10 = 18.",
    ),
    _curated_mcq(
        category_slug="technical-aptitude",
        topic_slug="time-and-space-complexity",
        subtopic="Big-O",
        difficulty=2,
        prompt="What is the worst-case time complexity of binary search on a sorted array of n elements?",
        options=["O(n)", "O(log n)", "O(n log n)", "O(1)"],
        correct_idx=1,
        explanation="Binary search halves the search interval on each comparison, yielding O(log n) worst-case time.",
    ),
    _curated_mcq(
        category_slug="technical-aptitude",
        topic_slug="data-structures",
        subtopic="Trees",
        difficulty=3,
        prompt="Which traversal of a Binary Search Tree (BST) visits all node keys in non-decreasing sorted order?",
        options=["Preorder", "Postorder", "Inorder", "Level-order"],
        correct_idx=2,
        explanation="Inorder traversal (Left, Root, Right) visits smaller left subtrees, the root, then larger right subtrees.",
    ),
    _curated_mcq(
        category_slug="technical-aptitude",
        topic_slug="dbms",
        subtopic="ACID",
        difficulty=2,
        prompt="Which ACID property ensures that committed database changes survive a sudden power failure?",
        options=["Atomicity", "Consistency", "Isolation", "Durability"],
        correct_idx=3,
        explanation="Durability guarantees committed transactions persist on non-volatile storage despite crashes.",
    ),
    _curated_mcq(
        category_slug="technical-aptitude",
        topic_slug="sql",
        subtopic="Joins",
        difficulty=2,
        prompt="Which SQL join returns all rows from the left table and matched rows from the right table, filling unmatched right columns with NULL?",
        options=["INNER JOIN", "LEFT JOIN", "RIGHT JOIN", "CROSS JOIN"],
        correct_idx=1,
        explanation="LEFT (OUTER) JOIN preserves every row from the left table regardless of right-table matches.",
    ),
    _curated_mcq(
        category_slug="technical-aptitude",
        topic_slug="operating-systems",
        subtopic="Deadlocks",
        difficulty=3,
        prompt="Which of the following is NOT one of the four Coffman conditions necessary for a deadlock?",
        options=["Mutual exclusion", "Hold and wait", "Preemption", "Circular wait"],
        correct_idx=2,
        explanation="Deadlock requires NO preemption. Allowing preemption breaks deadlock.",
    ),
    _curated_mcq(
        category_slug="technical-aptitude",
        topic_slug="computer-networks",
        subtopic="HTTP",
        difficulty=2,
        prompt="Which HTTP status code indicates that authentication succeeded, yet the user lacks permission to access the requested resource?",
        options=["400 Bad Request", "401 Unauthorized", "403 Forbidden", "404 Not Found"],
        correct_idx=2,
        explanation="401 indicates missing/invalid authentication, while 403 indicates valid authentication without sufficient authorization.",
    ),
    _curated_mcq(
        category_slug="technical-aptitude",
        topic_slug="object-oriented-programming",
        subtopic="SOLID",
        difficulty=3,
        prompt="In object-oriented design, what does the 'L' in SOLID stand for?",
        options=["Lazy Initialization", "Liskov Substitution Principle", "Loose Coupling", "Layered Abstraction"],
        correct_idx=1,
        explanation="Liskov Substitution Principle states that subclasses must be substitutable for their base classes without altering correctness.",
    ),
    _curated_mcq(
        category_slug="technical-aptitude",
        topic_slug="algorithms",
        subtopic="Sorting",
        difficulty=3,
        prompt="Which sorting algorithm guarantees O(n log n) worst-case time complexity AND stability?",
        options=["Quick Sort", "Heap Sort", "Merge Sort", "Selection Sort"],
        correct_idx=2,
        explanation="Merge Sort runs in O(n log n) in best, average, and worst cases and preserves relative order of equal keys.",
    ),
    _curated_mcq(
        category_slug="technical-aptitude",
        topic_slug="java",
        subtopic="JVM & Memory",
        difficulty=3,
        prompt="Which statement about Java String objects is accurate?",
        options=[
            "Strings are mutable arrays of chars",
            "String objects are immutable; operations create new instances",
            "Strings cannot be stored in HashMap keys",
            "The == operator always compares string contents",
        ],
        correct_idx=1,
        explanation="Java Strings are immutable, enabling safe string pooling and reliable hashCode caching. Use .equals() for content comparison.",
    ),
    _curated_mcq(
        category_slug="technical-aptitude",
        topic_slug="web-fundamentals",
        subtopic="Browser Security",
        difficulty=3,
        prompt="Which security mechanism protects web browsers from making unauthorized cross-origin JavaScript reads of API responses?",
        options=["CORS (Cross-Origin Resource Sharing)", "Gzip Compression", "HTTP/2 Multiplexing", "WebSockets Ping"],
        correct_idx=0,
        explanation="CORS works with the Same-Origin Policy to allow servers to explicitly declare permitted browser origins.",
    ),
]


async def seed_aptitude(session: AsyncSession | None = None) -> dict[str, int]:
    owns_session = session is None
    db = session or SessionLocal()
    try:
        cat_map, topic_map, source_map = await ensure_taxonomy_and_registries(db)
        created = duplicates = rejected = 0

        for cand in CURATED_QUESTIONS:
            _q, tag = await ingest_generated_question(
                db, cand, cat_map=cat_map, topic_map=topic_map, source_map=source_map
            )
            if tag == "created":
                created += 1
            elif tag == "duplicate":
                duplicates += 1
            else:
                rejected += 1

        # Always iterate the exact deterministic batch so repeated seed runs report full idempotency
        # (created=0, duplicates=len(CURATED_QUESTIONS)+len(generated), rejected=0).
        generated = generate_balanced_batch(per_category=120, seed=20261227)
        for cand in generated:
            _q, tag = await ingest_generated_question(
                db, cand, cat_map=cat_map, topic_map=topic_map, source_map=source_map
            )
            if tag == "created":
                created += 1
            elif tag == "duplicate":
                duplicates += 1
            else:
                rejected += 1

        # Seed today's daily challenge if missing
        today = datetime.now(UTC).date()
        existing_daily = await db.scalar(
            select(AptitudeDailyChallenge).where(AptitudeDailyChallenge.challenge_date == today)
        )
        if existing_daily is None:
            sample_q = await db.scalar(
                select(AptitudeQuestion)
                .where(AptitudeQuestion.status == "approved")
                .order_by(AptitudeQuestion.created_at)
                .limit(1)
            )
            if sample_q is not None:
                db.add(AptitudeDailyChallenge(challenge_date=today, question_id=sample_q.id, bonus_xp=25))

        # Seed baseline mock test configs (never fake student attempts!)
        existing_configs = int(
            (await db.scalar(select(func.count(AptitudeTestConfig.id)))) or 0
        )
        if existing_configs == 0:
            quant = cat_map["quantitative-aptitude"]
            logic = cat_map["logical-reasoning"]
            verbal = cat_map["verbal-ability"]
            di = cat_map["data-interpretation"]
            tech = cat_map["technical-aptitude"]

            full_mock = AptitudeTestConfig(
                title="Placement Readiness Full-Length Mock",
                description="Balanced 25-question timed assessment covering all 5 aptitude categories.",
                test_type="full_length",
                duration_minutes=30,
                total_questions=25,
                positive_marks=1.0,
                negative_marks=0.25,
                shuffle_questions=True,
                shuffle_options=True,
                requires_proctoring=False,
                is_verified_assessment=False,
                passing_percentage=60.0,
            )
            db.add(full_mock)
            await db.flush()
            for idx, (sec_name, cat_id, q_count) in enumerate(
                [
                    ("Quantitative Aptitude", quant.id, 6),
                    ("Logical Reasoning", logic.id, 5),
                    ("Verbal Ability", verbal.id, 5),
                    ("Data Interpretation", di.id, 4),
                    ("Technical Aptitude", tech.id, 5),
                ]
            ):
                db.add(
                    AptitudeTestSection(
                        test_config_id=full_mock.id,
                        name=sec_name,
                        category_id=cat_id,
                        question_count=q_count,
                        display_order=idx,
                    )
                )

            verified_mock = AptitudeTestConfig(
                title="Verified Proctored Aptitude Assessment",
                description=(
                    "Standardized proctored aptitude test. Passing results attach verified evidence "
                    "to your Skill Passport (manual integrity review applies if flags occur)."
                ),
                test_type="verified",
                duration_minutes=25,
                total_questions=20,
                positive_marks=1.0,
                negative_marks=0.25,
                shuffle_questions=True,
                shuffle_options=True,
                requires_proctoring=True,
                is_verified_assessment=True,
                passing_percentage=60.0,
            )
            db.add(verified_mock)
            await db.flush()
            for idx, (sec_name, cat_id, q_count) in enumerate(
                [
                    ("Quantitative Aptitude", quant.id, 5),
                    ("Logical Reasoning", logic.id, 4),
                    ("Verbal Ability", verbal.id, 4),
                    ("Data Interpretation", di.id, 3),
                    ("Technical Aptitude", tech.id, 4),
                ]
            ):
                db.add(
                    AptitudeTestSection(
                        test_config_id=verified_mock.id,
                        name=sec_name,
                        category_id=cat_id,
                        question_count=q_count,
                        display_order=idx,
                    )
                )

        # Seed one scheduled upcoming tournament if none exist
        existing_tourns = int(
            (await db.scalar(select(func.count(AptitudeTournament.id)))) or 0
        )
        if existing_tourns == 0:
            now = datetime.now(UTC)
            q_ids = [
                str(qid)
                for qid in (
                    await db.scalars(
                        select(AptitudeQuestion.id)
                        .where(AptitudeQuestion.status == "approved")
                        .limit(10)
                    )
                ).all()
            ]
            if len(q_ids) >= 5:
                db.add(
                    AptitudeTournament(
                        title="Daily Placement Sprint Tournament",
                        description="Timed competitive aptitude sprint across core placement categories.",
                        difficulty_min=2,
                        difficulty_max=4,
                        question_count=len(q_ids),
                        duration_minutes=15,
                        question_ids=q_ids,
                        starts_at=now - timedelta(minutes=5),
                        ends_at=now + timedelta(hours=24),
                        status="active",
                    )
                )

        await db.commit()
        return {"created": created, "duplicates": duplicates, "rejected": rejected}
    finally:
        if owns_session:
            await db.close()


if __name__ == "__main__":
    print(asyncio.run(seed_aptitude()))
