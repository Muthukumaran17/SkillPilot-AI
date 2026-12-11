from dataclasses import dataclass
from difflib import get_close_matches
import re

from pydantic import BaseModel, Field

from app.memory.manager import StudentContext
from app.schemas.student import TeachingStyle
from app.services.llm_provider import LLMProvider

_VOCAB_FOR_TYPOS = (
    "aptitude",
    "quantitative",
    "percentages",
    "percentage",
    "reasoning",
    "logical",
    "verbal",
    "programming",
    "placement",
    "placements",
    "preparation",
    "prepare",
    "explain",
    "example",
    "question",
    "questions",
    "progress",
    "easier",
    "harder",
    "roadmap",
    "practice",
    "recursion",
    "python",
    "arrays",
    "syllogism",
)


def normalize_natural_text(text: str) -> str:
    """Normalize casual text and correct minor spelling typos cleanly without changing identifiers."""
    cleaned = re.sub(r"\s+", " ", text.strip())
    lowered = cleaned.lower()
    tokens = re.findall(r"[a-z0-9&'-]+|[^\w\s]", lowered)
    fixed: list[str] = []
    for tok in tokens:
        if tok.isalpha() and len(tok) >= 4 and tok not in _VOCAB_FOR_TYPOS:
            match = get_close_matches(tok, _VOCAB_FOR_TYPOS, n=1, cutoff=0.82)
            fixed.append(match[0] if match else tok)
        else:
            fixed.append(tok)
    return " ".join(fixed)


_CONCEPT_LIBRARY: dict[str, dict[str, str]] = {
    "percentages": {
        "title": "Percentages",
        "concept": (
            "A percentage expresses a fraction out of 100 (`x% = x / 100`). In campus placement "
            "aptitude tests, percentages anchor profit/loss, discounts, data interpretation, and growth problems."
        ),
        "formulas": (
            "- **Basic Percentage:** `(Part / Whole) * 100`\n"
            "- **Percentage Change:** `((New - Original) / Original) * 100`\n"
            "- **Increase / Decrease Multiplier:** `Value * (1 + r/100)` or `Value * (1 - r/100)`\n"
            "- **Successive Change (`a%` then `b%`):** `a + b + (a * b) / 100`%"
        ),
        "example": (
            "**Easy Worked Example:** A backpack costs Rs. 800 and has a 25% discount.\n"
            "1. Notice `25% = 1/4`, so discount = `800 * (1/4) = Rs. 200`.\n"
            "2. Selling price = `800 - 200 = Rs. 600` (or `800 * 0.75 = Rs. 600`)."
        ),
        "application": "Practical tip: Convert common percentages (`12.5% = 1/8`, `20% = 1/5`, `25% = 1/4`, `33.33% = 1/3`) into fractions to halve calculation time.",
    },
    "time and work": {
        "title": "Time and Work",
        "concept": (
            "Time and Work measures how fast individuals or machines complete a fixed job. "
            "Because work rate is inversely proportional to time taken, adding **daily work units** via the **LCM method** eliminates messy fractions."
        ),
        "formulas": (
            "- **Fundamental Relation:** `Total Work = Rate * Time`\n"
            "- **Combined Rate:** `Combined Daily Work = Rate_A + Rate_B` (subtract outlet pipes as negative rates)\n"
            "- **Man-Days Invariant:** `M1 * D1 * H1 = M2 * D2 * H2`"
        ),
        "example": (
            "**Easy Worked Example:** A finishes a task in 10 days and B in 15 days. How long together?\n"
            "1. Pick Total Work = `LCM(10, 15) = 30 units`.\n"
            "2. A's rate = `30 / 10 = 3 units/day`; B's rate = `30 / 15 = 2 units/day`.\n"
            "3. Combined rate = `3 + 2 = 5 units/day`, so time = `30 / 5 = 6 days`."
        ),
        "application": "Practical tip: Always assume total work equals the LCM of the given days before computing leaving/joining workers.",
    },
    "number series": {
        "title": "Number Series",
        "concept": (
            "Number series questions test pattern recognition across consecutive terms—often arithmetic differences, second-order differences, squares/cubes, or alternating sequences."
        ),
        "formulas": (
            "- **First-order difference:** Check `a[i+1] - a[i]`\n"
            "- **Second-order difference:** Check differences of differences (`+2, +4, +6, ...`)\n"
            "- **Quadratic / Product pattern:** Test `n^2`, `n^3`, or `n * (n + 1)`"
        ),
        "example": (
            "**Easy Worked Example:** Find the next term in `3, 7, 13, 21, 31, ?`\n"
            "1. Consecutive gaps are `4, 6, 8, 10` (increasing by `+2`).\n"
            "2. Next gap is `12`, so `31 + 12 = 43`."
        ),
        "application": "Practical tip: Write differences under the series first—over 60% of placement series problems reveal themselves within one difference row.",
    },
    "syllogisms & deduction": {
        "title": "Syllogisms & Deduction",
        "concept": (
            "Syllogisms evaluate whether conclusions *necessarily* follow from given statements under all valid Venn diagrams—never rely on mere possibility."
        ),
        "formulas": (
            "- `'All A are B'` implies `'Some B are A'` (necessarily true), **not** `'All B are A'`.\n"
            "- `'Some A are B'` is symmetric (`'Some B are A'`).\n"
            "- If a counterexample diagram breaks a conclusion, that conclusion does not necessarily follow."
        ),
        "example": (
            "**Easy Worked Example:** *All compilers are translators. Some translators are optimizers.*\n"
            "Because Compilers sit inside Translators, `'Some translators are compilers'` is always true, while overlap with optimizers is only a possibility."
        ),
        "application": "Practical tip: Draw two quick nested/overlapping circles before picking `'Both follow'` traps.",
    },
    "coding-decoding": {
        "title": "Coding-Decoding",
        "concept": (
            "Coding-Decoding maps letters or words to encrypted forms via alphabetical shifts, reversals, opposite pairs (`A<->Z`), or positional swaps."
        ),
        "formulas": (
            "- Track 1-based letter positions (`A=1 ... Z=26`).\n"
            "- Check uniform shift (`+k`), alternating shift (`+1, -1, ...`), or reverse-order shift."
        ),
        "example": (
            "**Easy Worked Example:** If `CODE` -> `DPEF`, each letter shifts `+1` (`C->D, O->P, D->E, E->F`). Applying `+1` to `TEAM` gives `UFBN`."
        ),
        "application": "Practical tip: Verify the rule on at least the first, middle, and last letters before choosing an option.",
    },
    "grammar & error spotting": {
        "title": "Grammar & Error Spotting",
        "concept": (
            "Placement verbal error-spotting focuses heavily on subject-verb agreement, correlative conjunctions, pronouns, and tense consistency."
        ),
        "formulas": (
            "- **`Neither...nor` / `Either...or`:** Verb agrees with the *nearer* subject.\n"
            "- **`Each` / `Every` / `Everyone`:** Always take a **singular** verb (`has`, `is`)."
        ),
        "example": (
            "**Easy Worked Example:** `'Each of the candidates has submitted a resume.'` (`Each` is singular, ignoring the plural `'candidates'` inside the prepositional phrase)."
        ),
        "application": "Practical tip: Cross out prepositional phrases (`of the ...`) mentally to spot the true subject immediately.",
    },
    "reading comprehension & inference": {
        "title": "Reading Comprehension & Inference",
        "concept": (
            "Inference questions ask what must be true directly from the stated facts without jumping to extreme (`always`, `never`) or outside assumptions."
        ),
        "formulas": (
            "- Watch contrast pivots (`though`, `yet`, `however`, `although`)—they usually carry the core trade-off.\n"
            "- Reject options using unsupported absolutes."
        ),
        "example": (
            "**Easy Worked Example:** *'Caching lowers latency, though stale entries must be invalidated on updates.'* -> Benefit is lower latency; trade-off is managing cache invalidation."
        ),
        "application": "Practical tip: Read the question stem first on short passages so you scan purposefully.",
    },
    "python loops & control flow": {
        "title": "Python Loops & Control Flow",
        "concept": (
            "Loops repeat work cleanly in Python: `for` iterates across sequences or `range(...)`, while `while` repeats as long as a boolean condition stays `True`."
        ),
        "formulas": (
            "- `range(start, stop)` includes `start` and stops **before** `stop`.\n"
            "- `break` exits the innermost loop immediately; `continue` skips to the next iteration."
        ),
        "example": (
            "**Code Example & Step-by-Step Trace:**\n"
            "```python\n"
            "even_sum = 0\n"
            "for i in range(1, 6):  # yields 1, 2, 3, 4, 5\n"
            "    if i % 2 == 0:\n"
            "        even_sum += i\n"
            "print(even_sum)  # Output: 6 (2 + 4)\n"
            "```"
        ),
        "application": "Practical tip: Check off-by-one bounds on `range(1, n)` vs `range(1, n + 1)` carefully in coding rounds.",
    },
    "arrays & complexity": {
        "title": "Arrays & Time Complexity",
        "concept": (
            "Arrays give `O(1)` index lookup in contiguous memory. Interview problems center on two pointers, prefix sums, sliding windows, and binary search (`O(log n)`)."
        ),
        "formulas": (
            "- Indexing: `O(1)` | Linear scan: `O(n)` | Binary search (sorted): `O(log n)` | Comparison sort: `O(n log n)`"
        ),
        "example": (
            "**Code Example (Binary Search):**\n"
            "```python\n"
            "def binary_search(arr, target):\n"
            "    lo, hi = 0, len(arr) - 1\n"
            "    while lo <= hi:\n"
            "        mid = (lo + hi) // 2\n"
            "        if arr[mid] == target:\n"
            "            return mid\n"
            "        if arr[mid] < target:\n"
            "            lo = mid + 1\n"
            "        else:\n"
            "            hi = mid - 1\n"
            "    return -1\n"
            "```"
        ),
        "application": "Practical tip: Whenever input size `n <= 10^5`, avoid `O(n^2)` nested loops and aim for `O(n)` or `O(n log n)`.",
    },
    "hash maps & lookup": {
        "title": "Hash Maps & Lookup",
        "concept": (
            "Hash tables (`dict` / `set` in Python) map keys to buckets via a hash function, enabling `O(1)` average lookup/insertion at the cost of `O(n)` extra memory."
        ),
        "formulas": (
            "- Average Lookup / Insert: `O(1)` | Worst-case collision: `O(n)` | Auxiliary Space: `O(n)`"
        ),
        "example": (
            "**Code Example (Two-Sum in `O(n)`):**\n"
            "```python\n"
            "def two_sum(nums, target):\n"
            "    seen = {}  # value -> index\n"
            "    for idx, val in enumerate(nums):\n"
            "        need = target - val\n"
            "        if need in seen:\n"
            "            return [seen[need], idx]\n"
            "        seen[val] = idx\n"
            "```"
        ),
        "application": "Practical tip: Anytime an inner loop searches `'does complement exist?'`, replace it with a hash set or dict.",
    },
    "recursion & dynamic programming": {
        "title": "Recursion & Dynamic Programming",
        "concept": (
            "Recursion solves a problem by reducing it to smaller base cases. Dynamic Programming stores subproblem solutions (memoization or tabulation) so overlapping subproblems are computed once."
        ),
        "formulas": (
            "- Recursion essentials: **Base case** + **Recursive state transition**\n"
            "- Memoization turns exponential `O(2^n)` overlapping recursion into `O(n)` time and space."
        ),
        "example": (
            "**Code Example (Memoized Fibonacci):**\n"
            "```python\n"
            "def fib(n, memo=None):\n"
            "    memo = {} if memo is None else memo\n"
            "    if n <= 1:\n"
            "        return n\n"
            "    if n not in memo:\n"
            "        memo[n] = fib(n - 1, memo) + fib(n - 2, memo)\n"
            "    return memo[n]\n"
            "```"
        ),
        "application": "Practical tip: Always define your state (`dp[i]`), base case, and transition before writing code.",
    },
    "sql": {
        "title": "SQL Queries, Joins & Indexing",
        "concept": (
            "SQL queries relational tables declaratively. Placement interviews test `SELECT ... JOIN ... WHERE ... GROUP BY ... HAVING`, `INNER` vs `LEFT` joins, normalization (`1NF`–`3NF`), and B-tree indexes."
        ),
        "formulas": (
            "- Execution order: `FROM/JOIN` -> `WHERE` -> `GROUP BY` -> `HAVING` -> `SELECT` -> `ORDER BY` -> `LIMIT`\n"
            "- `INNER JOIN`: matching rows in both tables | `LEFT JOIN`: all left rows + matching right rows (`NULL` otherwise)"
        ),
        "example": (
            "**SQL Example (Top Students With Attempt Counts):**\n"
            "```sql\n"
            "SELECT s.name, COUNT(a.id) AS total_attempts, AVG(a.score) AS avg_score\n"
            "FROM students s\n"
            "LEFT JOIN question_attempts a ON a.student_id = s.id\n"
            "GROUP BY s.id, s.name\n"
            "HAVING COUNT(a.id) > 0\n"
            "ORDER BY avg_score DESC;\n"
            "```"
        ),
        "application": "Practical tip: Filter individual rows with `WHERE` before grouping, and filter aggregated groups with `HAVING`.",
    },
    "java c c++ oop": {
        "title": "OOP & Systems Fundamentals (Java, C, C++)",
        "concept": (
            "Object-Oriented Programming (Java/C++/Python) organizes state and behavior via Encapsulation, Abstraction, Inheritance, and Polymorphism, while C/C++ highlight manual pointers, stack vs heap allocation, and memory safety."
        ),
        "formulas": (
            "- **Polymorphism:** Compile-time (method overloading) vs Runtime (virtual methods / overriding)\n"
            "- **Memory (C/C++):** Stack (automatic local frames) vs Heap (`malloc`/`new` requiring `free`/`delete` or RAII smart pointers)"
        ),
        "example": (
            "**Example (Runtime Polymorphism in Java & C++):**\n"
            "```java\n"
            "class Shape { double area() { return 0; } }\n"
            "class Circle extends Shape {\n"
            "    double r; Circle(double r) { this.r = r; }\n"
            "    @Override double area() { return Math.PI * r * r; }\n"
            "}\n"
            "Shape s = new Circle(5); // Calls Circle.area() at runtime\n"
            "```"
        ),
        "application": "Practical tip: In C++, prefer `std::unique_ptr` / RAII over raw `new`/`delete`, and explain virtual vtables clearly in interviews.",
    },
    "technical interview": {
        "title": "Technical Interview Preparation",
        "concept": (
            "Technical placement interviews assess problem-solving clarity, coding accuracy, CS fundamentals (DBMS/SQL, OS, OOP, Networks), and concise project walkthroughs."
        ),
        "formulas": (
            "- **Coding Framework:** Clarify constraints -> Brute force -> Optimize time/space -> Dry-run edge cases\n"
            "- **Project Pitch:** Problem -> Architecture -> Your ownership -> Measurable result"
        ),
        "example": (
            "**Example Approach:** Before writing code for Two-Sum, confirm duplicates, negative numbers, and sorted vs unsorted input, then state why a hash map improves `O(n^2)` to `O(n)`."
        ),
        "application": "Practical tip: Think out loud cleanly while coding so the interviewer can follow your trade-offs.",
    },
}


def build_educational_guide(
    topic: str,
    *,
    difficulty: str = "medium",
    teaching_style: TeachingStyle = "balanced",
) -> str:
    """Return a structured, domain-accurate concept guide with formulas and worked examples."""
    key = topic.strip().lower().replace("&", "and")
    key = " ".join(key.split())
    entry = _CONCEPT_LIBRARY.get(key)
    if entry is None:
        for k, val in _CONCEPT_LIBRARY.items():
            if k in key or key in k:
                entry = val
                break

    if entry is None:
        return (
            f"**{topic} ({difficulty} level · {teaching_style.replace('_', ' ')} style)**\n"
            "1. Identify the core invariant, input constraints, and desired output units.\n"
            "2. Work through a small concrete example manually before generalizing.\n"
            "3. Verify boundary cases and check time/calculation shortcuts."
        )

    if teaching_style == "concise":
        return (
            f"**{entry['title']} — Quick Refresher ({difficulty})**\n"
            f"{entry['concept']}\n\n"
            f"**Key Formulas / Rules:**\n{entry['formulas']}\n\n"
            f"{entry['application']}"
        )

    if teaching_style == "example_driven":
        return (
            f"**{entry['title']} — Example-Driven Guide ({difficulty})**\n"
            f"{entry['example']}\n\n"
            f"**Core Concept:** {entry['concept']}\n"
            f"**Key Formulas / Rules:**\n{entry['formulas']}"
        )

    return (
        f"**{entry['title']} — Concept & Step-by-Step Guide ({difficulty})**\n"
        f"{entry['concept']}\n\n"
        f"**Key Formulas / Rules:**\n{entry['formulas']}\n\n"
        f"{entry['example']}\n\n"
        f"*{entry['application']}*"
    )


class _LLMConversationalReply(BaseModel):
    reply: str
    suggested_next_actions: list[str] = Field(default_factory=list)
    active_topic_hint: str | None = None


@dataclass
class ConversationOutcome:
    """Result returned by ConversationAgent."""

    message: str
    recommended_next_actions: list[str]
    resolved_topic_hint: str | None
    decision: str
    rationale: str
    provider_used: str
    used_fallback: bool
    fallback_reason: str | None


class ConversationAgent:
    """Handles natural conversation, educational explanations, placement tips, and follow-ups."""

    name = "ConversationAgent"

    def __init__(self, llm_provider: LLMProvider | None = None) -> None:
        self.llm_provider = llm_provider or LLMProvider()

    @staticmethod
    def _recent_assistant_text(history: list[dict[str, str]]) -> str:
        for msg in reversed(history):
            if msg.get("role") == "assistant":
                return (msg.get("content") or "").lower()
        return ""

    @staticmethod
    def _recent_topic_from_history(history: list[dict[str, str]]) -> str | None:
        topic_keywords = [
            ("sql", "SQL"),
            ("inner join", "SQL"),
            ("left join", "SQL"),
            ("polymorphism", "Java C C++ OOP"),
            ("java", "Java C C++ OOP"),
            ("c++", "Java C C++ OOP"),
            ("object-oriented", "Java C C++ OOP"),
            ("oop", "Java C C++ OOP"),
            ("technical interview", "Technical Interview"),
            ("time and work", "Time and Work"),
            ("time & work", "Time and Work"),
            ("percentage", "Percentages"),
            ("number series", "Number Series"),
            ("syllogism", "Syllogisms & Deduction"),
            ("coding-decoding", "Coding-Decoding"),
            ("coding decoding", "Coding-Decoding"),
            ("grammar", "Grammar & Error Spotting"),
            ("reading comprehension", "Reading Comprehension & Inference"),
            ("python loop", "Python Loops & Control Flow"),
            ("arrays", "Arrays & Complexity"),
            ("hash map", "Hash Maps & Lookup"),
            ("recursion", "Recursion & Dynamic Programming"),
            ("dynamic programming", "Recursion & Dynamic Programming"),
        ]
        for msg in reversed(history):
            low = (msg.get("content") or "").lower()
            for needle, canonical in topic_keywords:
                if needle in low:
                    return canonical
        return None

    @staticmethod
    def detect_general_cs_topic(low_text: str) -> str | None:
        padded = f" {low_text.strip().lower()} "
        if any(k in padded for k in ("sql", "join", "query", "database", "dbms", "normaliz")):
            return "SQL"
        if any(k in padded for k in ("java", "c++", "oop", "polymorphism", "inheritance", "pointer", " c ")):
            return "Java C C++ OOP"
        if "technical interview" in padded or "coding interview" in padded:
            return "Technical Interview"
        if "python" in padded and not any(k in padded for k in ("loop", "array", "hash", "recursion")):
            return "Python Loops & Control Flow"
        return None

    def respond(
        self,
        *,
        context: StudentContext,
        user_message: str,
        conversation_history: list[dict[str, str]],
        inferred_topic: str | None = None,
        is_general_fallback_query: bool = False,
    ) -> ConversationOutcome:
        student = context.student
        weak_str = ", ".join(f"{m.topic} ({m.mastery_score:.0f}%)" for m in context.weak_topics) or "None identified yet"
        strong_str = ", ".join(f"{m.topic} ({m.mastery_score:.0f}%)" for m in context.strong_topics) or "None yet"
        recent_attempts_str = (
            "; ".join(
                f"{a.topic}: {'correct' if a.is_correct else 'incorrect'} ({a.score:.0f}%)"
                for a in context.recent_attempts[:4]
            )
            or "No submitted attempts yet"
        )
        memories_str = "; ".join(m.content for m in context.relevant_memories[:5]) or "None"
        detected_in_msg = self.detect_general_cs_topic(user_message)
        history_topic = self._recent_topic_from_history(conversation_history)
        active_topic = (
            inferred_topic
            or detected_in_msg
            or history_topic
            or (context.active_session.focus_topic if context.active_session else None)
        )
        first_name = (student.name or "Student").split()[0]

        def _detect_general_cs_topic(low_text: str) -> str | None:
            return self.detect_general_cs_topic(low_text)

        def _deterministic_reply() -> _LLMConversationalReply:
            normalized = normalize_natural_text(user_message)
            low = normalized.lower()
            last_assistant = self._recent_assistant_text(conversation_history)

            # 1. Greetings
            if re.fullmatch(
                r"(hi+|hello+|hey+|hlo+|good\s+(morning|afternoon|evening)|namaste|yo|hola)[!.,?\s]*",
                low,
            ):
                focus_note = (
                    f" We also noted '{weak_str}' as an area to strengthen."
                    if context.weak_topics
                    else ""
                )
                return _LLMConversationalReply(
                    reply=(
                        f"Hello {student.name}! Welcome back to SkillPilot AI.{focus_note} "
                        "What would you like to learn or practice today?"
                    ),
                    suggested_next_actions=[
                        "Tell me what you're preparing for (e.g. 'Explain percentages' or 'Give me a Time and Work question')",
                        "Ask for a 30-day placement preparation plan",
                    ],
                )

            # 2. How are you / casual check-ins / thanks
            if any(
                p in low
                for p in (
                    "how are you",
                    "how r u",
                    "how's it going",
                    "how are things",
                    "are you there",
                )
            ):
                return _LLMConversationalReply(
                    reply=(
                        f"I'm doing great and ready to help you, {student.name}! "
                        "Whether you want to review concepts, solve placement practice questions, or build a study plan, what are you working on today?"
                    ),
                    suggested_next_actions=[
                        "Practice Quantitative Aptitude or Programming Fundamentals",
                        "Check your learning progress",
                    ],
                )

            if re.fullmatch(r"(thanks|thank you|thx|ty|cool|great|awesome|ok|okay)[!.\s]*", low):
                follow = (
                    f" Ready whenever you'd like a practice question or follow-up on {active_topic}!"
                    if active_topic
                    else " Let me know what topic or goal you want to tackle next!"
                )
                return _LLMConversationalReply(
                    reply=f"You're welcome, {student.name}!{follow}",
                    suggested_next_actions=[
                        f"Ask for a question on {active_topic}" if active_topic else "Ask for a study plan or practice drill",
                    ],
                    active_topic_hint=active_topic,
                )

            # 3. Capabilities
            if any(
                p in low
                for p in (
                    "what can you do",
                    "who are you",
                    "how do you work",
                    "what do you do",
                    "your capabilities",
                    "help me",
                )
            ):
                return _LLMConversationalReply(
                    reply=(
                        f"I'm SkillPilot AI, your adaptive learning companion for {student.learning_goal or 'campus placements'}. Here is what I can do with you:\n"
                        "• **Explain concepts clearly** with formulas, worked examples, and Python code samples\n"
                        "• **Generate non-repetitive practice questions** across Quantitative Aptitude, Logical Reasoning, Verbal Ability, and Programming Fundamentals\n"
                        "• **Evaluate your answers** step by step, track topic mastery, and detect weak areas\n"
                        "• **Build personalized study plans** saved to your roadmap and **adapt difficulty/style** across sessions based on your performance and feedback"
                    ),
                    suggested_next_actions=[
                        "Try: 'Explain percentages' or 'Give me a Time and Work MCQ'",
                        "Try: 'Create a 30-day placement preparation plan'",
                    ],
                )

            # 4. Placement prep tips (before generic onboarding)
            if any(
                p in low
                for p in (
                    "placement tip",
                    "preparation tip",
                    "study tip",
                    "tips for placement",
                    "interview tip",
                    "how to prepare for placement",
                    "how should i prepare",
                )
            ):
                companies = (
                    f" tailored toward {', '.join(student.target_companies)}"
                    if student.target_companies
                    else ""
                )
                return _LLMConversationalReply(
                    reply=(
                        f"Here is a practical campus placement preparation blueprint{companies}:\n"
                        "1. **Daily Quant & Reasoning Speed (45 min):** Master high-frequency topics first (Percentages, Time & Work, Ratios, Number Series, Syllogisms) using mental fraction/LCM shortcuts and a 60–90 second timer.\n"
                        "2. **Core Coding & DSA Patterns (60 min):** Drill Arrays, Hash Maps, Two Pointers, Loops, and Recursion on paper and in Python—always state time/space complexity.\n"
                        "3. **Error Log Review (20 min):** Every wrong question is gold; review *why* you missed it (formula vs careless step) before moving on.\n"
                        "4. **Targeted Weak-Area Fix:** Right now your profile weak topics: "
                        f"**{weak_str}**.\n\n"
                        "Would you like me to turn this into a **30-day personalized roadmap** or start with an easy warm-up question?"
                    ),
                    suggested_next_actions=[
                        "Say: 'Create a 30-day placement preparation plan'",
                        "Ask: 'Give me an easy Time and Work MCQ'",
                    ],
                )

            # 5. Placement goal onboarding ("I am preparing for campus placements.")
            if (
                any(
                    p in low
                    for p in (
                        "preparing for campus placement",
                        "preparing for placement",
                        "campus placement",
                        "getting ready for placement",
                        "placement prep",
                    )
                )
                and "plan" not in low
                and "roadmap" not in low
                and "tip" not in low
            ):
                return _LLMConversationalReply(
                    reply=(
                        f"That's a great focus, {student.name}! Let's structure your preparation step by step.\n"
                        "Which area would you like to improve first?\n"
                        "• **Quantitative Aptitude** (e.g., Percentages, Time and Work)\n"
                        "• **Logical Reasoning** (Number Series, Syllogisms, Coding-Decoding)\n"
                        "• **Verbal Ability** (Grammar, Reading Comprehension)\n"
                        "• **Programming Fundamentals** (Python Loops, Arrays, Hash Maps, Recursion)\n\n"
                        "Or tell me if you want a full 30-day roadmap."
                    ),
                    suggested_next_actions=[
                        "Reply with an area (e.g., 'Aptitude' or 'Programming')",
                        "Or ask: 'Create a 30-day placement plan'",
                    ],
                )

            # 6. Weak-area statement ("I am weak in aptitude.")
            if any(
                p in low
                for p in (
                    "weak in",
                    "bad at",
                    "struggle with",
                    "struggling with",
                    "difficult for me",
                    "hard for me",
                    "not good at",
                )
            ):
                area_label = "Quantitative Aptitude"
                choices = "Time and Work, Percentages, Ratios, or Number Series"
                if any(k in low for k in ("program", "coding", "python", "dsa")):
                    area_label = "Programming Fundamentals"
                    choices = "Python Loops & Control Flow, Arrays & Complexity, Hash Maps, or Recursion"
                elif any(k in low for k in ("logic", "reasoning")):
                    area_label = "Logical Reasoning"
                    choices = "Number Series, Syllogisms & Deduction, or Coding-Decoding"
                elif any(k in low for k in ("verbal", "english", "grammar")):
                    area_label = "Verbal Ability"
                    choices = "Grammar & Error Spotting or Reading Comprehension"

                return _LLMConversationalReply(
                    reply=(
                        f"You're not alone—building confidence in **{area_label}** starts with easy, step-by-step patterns rather than jumping straight into timed tests.\n"
                        f"Which topic in {area_label} feels hardest right now ({choices})?\n"
                        "Once you name one, I can explain it simply with an easy example and give you a gentle starter question (or create a daily practice plan)."
                    ),
                    suggested_next_actions=[
                        "Name a topic like 'Time and Work' or 'Percentages'",
                        "Say: 'Create a 30-day placement preparation plan'",
                    ],
                )

            # 7. Conversational follow-up selecting a broad area (e.g. "Aptitude.")
            area_only = low.strip(" .!?")
            if area_only in {"aptitude", "quantitative", "quantitative aptitude", "quant", "math"}:
                return _LLMConversationalReply(
                    reply=(
                        "Great choice! Which Quantitative Aptitude topic would you like to work on?\n"
                        "• **Time and Work** (combined rates, LCM method, workers & pipes)\n"
                        "• **Percentages** (discounts, percentage change, successive growth)\n\n"
                        "Just type a topic name to start with a clear explanation, or ask directly for practice questions!"
                    ),
                    suggested_next_actions=[
                        "Type: 'Time and Work' or 'Percentages'",
                    ],
                )
            if area_only in {"logical", "reasoning", "logical reasoning"}:
                return _LLMConversationalReply(
                    reply=(
                        "Sounds good! Which Logical Reasoning topic would you like to explore—**Number Series**, **Syllogisms & Deduction**, or **Coding-Decoding**?"
                    ),
                    suggested_next_actions=[
                        "Type: 'Number Series', 'Syllogisms', or 'Coding-Decoding'",
                    ],
                )
            if area_only in {"verbal", "verbal ability", "english"}:
                return _LLMConversationalReply(
                    reply=(
                        "Great! Inside Verbal Ability, would you like **Grammar & Error Spotting** or **Reading Comprehension & Inference**?"
                    ),
                    suggested_next_actions=[
                        "Type: 'Grammar' or 'Reading Comprehension'",
                    ],
                )
            if area_only in {"programming", "coding", "dsa", "programming fundamentals", "python"}:
                return _LLMConversationalReply(
                    reply=(
                        "Awesome! Which Programming Fundamentals topic should we tackle first—**Python Loops & Control Flow**, **Arrays & Complexity**, **Hash Maps & Lookup**, or **Recursion & Dynamic Programming**?"
                    ),
                    suggested_next_actions=[
                        "Type: 'Python Loops', 'Arrays', 'Hash Maps', or 'Recursion'",
                    ],
                )

            # 8. Educational explanation of a requested or contextual topic (including SQL/Java/C++/Python/Interviews)
            general_cs = _detect_general_cs_topic(f" {low} ")
            target_topic = inferred_topic or general_cs or active_topic
            wants_explanation = any(
                w in low
                for w in ("explain", "what is", "how does", "how do", "concept", "example", "formula", "teach", "difference")
            )
            if target_topic and (wants_explanation or general_cs is not None or (len(low.split()) <= 4 and (inferred_topic is not None or "which" in last_assistant))):
                style: TeachingStyle = student.preferred_style  # type: ignore[assignment]
                if "example" in low:
                    style = "example_driven"
                elif "step" in low:
                    style = "step_by_step"
                guide = build_educational_guide(
                    target_topic,
                    difficulty="easy" if "easy" in low or "simple" in low else "medium",
                    teaching_style=style,
                )
                return _LLMConversationalReply(
                    reply=(
                        f"{guide}\n\n"
                        f"Would you like me to give you an **easy {target_topic} practice question** to try next?"
                    ),
                    suggested_next_actions=[
                        f"Say: 'Give me one easy {target_topic} question'",
                        "Say: 'Explain it with an example' or 'Give me another topic'",
                    ],
                    active_topic_hint=target_topic,
                )

            # 9. Ambiguous or open-ended general question in fallback mode
            if is_general_fallback_query:
                return _LLMConversationalReply(
                    reply=(
                        "I'm currently running in **Deterministic Fallback** mode (local offline engine), so I don't have access to local generative Q&A when Ollama is offline or deselected.\n\n"
                        "I *can* help you right away with placement study plans, concept explanations with formulas/code (Percentages, Time & Work, SQL, Java, C, C++, Python Loops, Arrays, Hash Maps, Recursion, Reasoning, Verbal), practice MCQs, answer evaluation, and progress tracking. "
                        "Make sure local **Ollama** is running with `qwen2.5:1.5b` and test it in Settings."
                    ),
                    suggested_next_actions=[
                        "Ask: 'Explain SQL joins with an example' or 'Explain percentages'",
                        "Ask: 'Create a 30-day placement preparation plan'",
                    ],
                )

            return _LLMConversationalReply(
                reply=(
                    f"Got it, {student.name}! What would you like to focus on right now—explaining a concept, solving practice questions, checking your weak areas, or building a placement plan?"
                ),
                suggested_next_actions=[
                    "Ask to explain a topic (e.g. 'Explain Time and Work')",
                    "Request practice questions (e.g. 'Give me an easy Percentages question')",
                ],
                active_topic_hint=active_topic,
            )

        # Keep concise history (last 6 messages / 3 turns) for fast Qwen 2.5 1.5B inference
        history_messages: list[dict[str, str]] = [
            {"role": item["role"], "content": item["content"]}
            for item in conversation_history[-6:]
            if item.get("content", "").strip()
        ]
        if not history_messages or history_messages[-1].get("content") != user_message:
            history_messages.append({"role": "user", "content": user_message})

        system_prompt = (
            "You are SkillPilot AI, a concise, helpful college placement and technical tutor.\n"
            f"Student: {first_name} | Level: {student.current_level} | Style: {student.preferred_style}\n"
            f"Goal: {student.learning_goal or 'Campus placement prep'} | Weak: {weak_str} | Strong: {strong_str}\n"
            f"Recent scores: {recent_attempts_str} | Topic focus: {active_topic or 'General'}\n"
            f"Memories: {memories_str}\n"
            "Rules:\n"
            "- Answer naturally in clear Markdown with concise examples/code for SQL, Python, Java, C, C++, OOP, Aptitude, Interviews, and follow-ups.\n"
            "- Respect the latest user topic and follow-ups ('explain that', 'show an example'); never force unrelated topics.\n"
            "- Never invent MySQL scores, mastery %, or completed tasks beyond what is shown above.\n"
            "- Never request or output emails, passwords, or keys."
        )

        text_result = self.llm_provider.generate_chat_text(
            system_prompt=system_prompt,
            messages=history_messages,
            fallback_builder=lambda: _deterministic_reply().reply,
            max_tokens=360,
        )
        fallback_preview = _deterministic_reply() if text_result.used_fallback else None
        resolved_hint = (
            inferred_topic
            or detected_in_msg
            or (fallback_preview.active_topic_hint if fallback_preview else None)
            or history_topic
        )
        next_actions = (
            fallback_preview.suggested_next_actions[:3]
            if fallback_preview is not None
            else (
                [
                    f"Say: 'Give me an easy {resolved_hint} question'",
                    "Ask: 'Show an example' or 'Make it harder'",
                ]
                if resolved_hint
                else [
                    "Ask to explain SQL, Java OOP, C++, Python, or Aptitude",
                    "Say: 'Create a personalized study plan'",
                ]
            )
        )
        return ConversationOutcome(
            message=text_result.text,
            recommended_next_actions=next_actions,
            resolved_topic_hint=resolved_hint,
            decision=(
                f"Handled conversational request naturally ({'Qwen 2.5 Local (Ollama)' if not text_result.used_fallback else 'deterministic conversational engine'})"
                + (f" with topic context '{resolved_hint}'." if resolved_hint else ".")
            ),
            rationale=(
                f"Recognized conversational/educational context using recent conversation history ({len(history_messages)} turns) and student profile."
            ),
            provider_used=text_result.provider_used,
            used_fallback=text_result.used_fallback,
            fallback_reason=text_result.fallback_reason,
        )
