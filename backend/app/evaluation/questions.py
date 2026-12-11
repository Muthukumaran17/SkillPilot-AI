from dataclasses import dataclass
import re
from typing import Literal

SubjectArea = Literal[
    "quantitative_aptitude",
    "logical_reasoning",
    "verbal_ability",
    "programming_fundamentals",
]


@dataclass(frozen=True)
class QuestionTemplate:
    """Validated practice question template across aptitude, reasoning, verbal, and coding."""

    subject_area: SubjectArea
    topic: str
    category: Literal["aptitude", "programming"]
    difficulty: Literal["easy", "medium", "hard"]
    question_format: Literal["mcq", "numerical", "conceptual", "code"]
    question_text: str
    options: list[str] | None
    correct_answer: str
    explanation: str
    learning_objective: str
    hints: list[str]


class QuestionValidationError(ValueError):
    """Raised when a generated question fails structural or pedagogical validation."""


def validate_generated_question(question: QuestionTemplate) -> QuestionTemplate:
    """Validate generated question structure before persisting or presenting to a student."""
    if not question.question_text.strip() or len(question.question_text.strip()) < 10:
        raise QuestionValidationError("Question text must be descriptive (>= 10 chars).")
    if not question.topic.strip():
        raise QuestionValidationError("Question topic must not be empty.")
    if not question.correct_answer.strip():
        raise QuestionValidationError("Correct answer must not be empty.")
    if not question.explanation.strip():
        raise QuestionValidationError("Explanation must not be empty.")
    if not question.learning_objective.strip():
        raise QuestionValidationError("Learning objective must not be empty.")
    if question.question_format == "mcq":
        if not question.options or len(question.options) < 3:
            raise QuestionValidationError("MCQ questions must provide at least 3 options.")
        normalized_opts = [opt.strip().lower() for opt in question.options]
        if question.correct_answer.strip().lower() not in normalized_opts:
            raise QuestionValidationError(
                "MCQ correct_answer must match one of the provided options."
            )
    elif question.question_format == "numerical":
        if not re.search(r"-?\d+(?:\.\d+)?", question.correct_answer):
            raise QuestionValidationError(
                "Numerical questions must include a numeric value in correct_answer."
            )
    return question


def map_level_to_difficulty(level: str) -> Literal["easy", "medium", "hard"]:
    normalized = level.strip().lower()
    if normalized in {"beginner", "easy"}:
        return "easy"
    if normalized in {"advanced", "hard"}:
        return "hard"
    return "medium"


QUESTION_BANK: list[QuestionTemplate] = [
    # Quantitative Aptitude — Time and Work
    QuestionTemplate(
        subject_area="quantitative_aptitude",
        topic="Time and Work",
        category="aptitude",
        difficulty="easy",
        question_format="mcq",
        question_text=(
            "A can complete a task in 10 days and B can complete the same task in 15 days. "
            "How many days will they take to finish the task working together?"
        ),
        options=["5 days", "6 days", "8 days", "12.5 days"],
        correct_answer="6 days",
        explanation=(
            "Step 1: Let total work = LCM(10, 15) = 30 units.\n"
            "Step 2: A's rate = 30 / 10 = 3 units/day; B's rate = 30 / 15 = 2 units/day.\n"
            "Step 3: Combined rate = 3 + 2 = 5 units/day.\n"
            "Step 4: Total time = 30 / 5 = 6 days."
        ),
        learning_objective="Compute combined work rates using the LCM unit-work method.",
        hints=[
            "Assume total work equals the LCM of 10 and 15.",
            "Add individual daily work units before dividing total work.",
        ],
    ),
    QuestionTemplate(
        subject_area="quantitative_aptitude",
        topic="Time and Work",
        category="aptitude",
        difficulty="medium",
        question_format="mcq",
        question_text=(
            "A can finish a job in 12 days and B in 18 days. They work together for 4 days, "
            "and then A leaves. In how many more days will B finish the remaining work?"
        ),
        options=["6 days", "8 days", "10 days", "12 days"],
        correct_answer="8 days",
        explanation=(
            "Step 1: Total work = LCM(12, 18) = 36 units.\n"
            "Step 2: A's rate = 3 units/day; B's rate = 2 units/day; combined = 5 units/day.\n"
            "Step 3: Work done in 4 days = 4 * 5 = 20 units; remaining = 36 - 20 = 16 units.\n"
            "Step 4: Time for B alone = 16 / 2 = 8 days."
        ),
        learning_objective="Track partial multi-worker progress and remaining work cleanly.",
        hints=[
            "Find total work as LCM(12, 18) = 36 units.",
            "Subtract the 4 days of combined work before dividing by B's rate.",
        ],
    ),
    QuestionTemplate(
        subject_area="quantitative_aptitude",
        topic="Time and Work",
        category="aptitude",
        difficulty="hard",
        question_format="mcq",
        question_text=(
            "Pipes P and Q fill a tank in 20 minutes and 30 minutes respectively, while pipe R "
            "empties it in 60 minutes. If all three pipes are opened together, how long will it "
            "take to fill the tank?"
        ),
        options=["12 minutes", "15 minutes", "18 minutes", "20 minutes"],
        correct_answer="15 minutes",
        explanation=(
            "Step 1: Tank capacity = LCM(20, 30, 60) = 60 units.\n"
            "Step 2: P fills +3 units/min, Q fills +2 units/min, R empties -1 unit/min.\n"
            "Step 3: Net rate = 3 + 2 - 1 = 4 units/min.\n"
            "Step 4: Time = 60 / 4 = 15 minutes."
        ),
        learning_objective="Combine positive inlet rates and negative outlet rates.",
        hints=[
            "Treat the emptying pipe as negative work per minute.",
            "Use capacity = 60 units.",
        ],
    ),
    QuestionTemplate(
        subject_area="quantitative_aptitude",
        topic="Time and Work",
        category="aptitude",
        difficulty="easy",
        question_format="mcq",
        question_text=(
            "If 6 workers can build a wall in 12 days, how many days will 9 workers working "
            "at the same rate take to build the same wall?"
        ),
        options=["6 days", "8 days", "9 days", "18 days"],
        correct_answer="8 days",
        explanation=(
            "Step 1: Total effort = workers * days = 6 * 12 = 72 worker-days.\n"
            "Step 2: Time for 9 workers = 72 / 9 = 8 days."
        ),
        learning_objective="Apply inverse proportionality in men-days work problems.",
        hints=["Total worker-days stay constant: M1 * D1 = M2 * D2."],
    ),
    QuestionTemplate(
        subject_area="quantitative_aptitude",
        topic="Time and Work",
        category="aptitude",
        difficulty="medium",
        question_format="mcq",
        question_text=(
            "Ravi is twice as efficient as Mohan. Together they finish a piece of work in 14 days. "
            "In how many days can Ravi alone finish the work?"
        ),
        options=["18 days", "21 days", "28 days", "42 days"],
        correct_answer="21 days",
        explanation=(
            "Step 1: Let Mohan's rate = 1 unit/day and Ravi's rate = 2 units/day.\n"
            "Step 2: Combined rate = 3 units/day, so total work = 3 * 14 = 42 units.\n"
            "Step 3: Time for Ravi alone = 42 / 2 = 21 days."
        ),
        learning_objective="Translate efficiency ratios into daily work units.",
        hints=[
            "Assign efficiency 2 units/day to Ravi and 1 unit/day to Mohan.",
            "Multiply combined rate by 14 to get total work.",
        ],
    ),
    QuestionTemplate(
        subject_area="quantitative_aptitude",
        topic="Time and Work",
        category="aptitude",
        difficulty="medium",
        question_format="mcq",
        question_text=(
            "A and B together can finish a project in 8 days, B and C together in 12 days, and "
            "A, B, and C together in 6 days. How many days will A and C together take?"
        ),
        options=["6 days", "8 days", "10 days", "12 days"],
        correct_answer="8 days",
        explanation=(
            "Step 1: Total work = LCM(8, 12, 6) = 24 units.\n"
            "Step 2: (A+B) = 3 units/day, (B+C) = 2 units/day, (A+B+C) = 4 units/day.\n"
            "Step 3: C = (A+B+C) - (A+B) = 1 unit/day; A = (A+B+C) - (B+C) = 2 units/day.\n"
            "Step 4: (A+C) = 3 units/day, so time = 24 / 3 = 8 days."
        ),
        learning_objective="Isolate individual rates from pairwise and combined team rates.",
        hints=["Let total work = 24 units and subtract (A+B) and (B+C) from (A+B+C)."],
    ),
    QuestionTemplate(
        subject_area="quantitative_aptitude",
        topic="Time and Work",
        category="aptitude",
        difficulty="hard",
        question_format="mcq",
        question_text=(
            "A takes 16 days and B takes 24 days to complete a task. They work on alternate days "
            "starting with A on Day 1. In how many days is the work completed?"
        ),
        options=["18 days", "19 days", "19.5 days", "20 days"],
        correct_answer="19 days",
        explanation=(
            "Step 1: Total work = LCM(16, 24) = 48 units. A = 3 units/day, B = 2 units/day.\n"
            "Step 2: In 2 days (one cycle of A then B), work done = 3 + 2 = 5 units.\n"
            "Step 3: In 9 cycles (18 days), work done = 45 units; remaining = 3 units.\n"
            "Step 4: On Day 19, A works and completes 3 units in 1 day, so total time = 19 days."
        ),
        learning_objective="Calculate alternating-day work cycles carefully.",
        hints=["Compute work done in one 2-day cycle first."],
    ),
    QuestionTemplate(
        subject_area="quantitative_aptitude",
        topic="Time and Work",
        category="aptitude",
        difficulty="easy",
        question_format="mcq",
        question_text=(
            "X can paint a room in 6 hours and Y can paint the same room in 12 hours. "
            "Working together, how many hours will they take?"
        ),
        options=["3 hours", "4 hours", "5 hours", "9 hours"],
        correct_answer="4 hours",
        explanation=(
            "Step 1: Total work = LCM(6, 12) = 12 units.\n"
            "Step 2: X's rate = 2 units/hour; Y's rate = 1 unit/hour; combined = 3 units/hour.\n"
            "Step 3: Total time = 12 / 3 = 4 hours."
        ),
        learning_objective="Apply combined unit-rate addition for two-worker tasks.",
        hints=["Take total work = 12 units and add both hourly rates."],
    ),
    QuestionTemplate(
        subject_area="quantitative_aptitude",
        topic="Time and Work",
        category="aptitude",
        difficulty="easy",
        question_format="numerical",
        question_text=(
            "A machine produces 120 widgets in 4 hours. How many widgets will 3 identical "
            "machines produce in 5 hours? (Enter a number)"
        ),
        options=None,
        correct_answer="450",
        explanation=(
            "Step 1: Rate of 1 machine = 120 / 4 = 30 widgets/hour.\n"
            "Step 2: Rate of 3 machines = 3 * 30 = 90 widgets/hour.\n"
            "Step 3: Output in 5 hours = 90 * 5 = 450 widgets."
        ),
        learning_objective="Scale production output by unit rate, machine count, and duration.",
        hints=["Find the output of one machine in 1 hour first."],
    ),
    # Quantitative Aptitude — Percentages
    QuestionTemplate(
        subject_area="quantitative_aptitude",
        topic="Percentages",
        category="aptitude",
        difficulty="easy",
        question_format="mcq",
        question_text=(
            "A laptop priced at Rs. 40,000 is offered at a 15% discount. What is the selling price?"
        ),
        options=["Rs. 32,000", "Rs. 34,000", "Rs. 35,000", "Rs. 36,000"],
        correct_answer="Rs. 34,000",
        explanation=(
            "Step 1: Discount = 15% of 40,000 = (15 / 100) * 40,000 = 6,000.\n"
            "Step 2: Selling price = 40,000 - 6,000 = Rs. 34,000."
        ),
        learning_objective="Apply percentage discount multipliers accurately.",
        hints=["Multiply 40,000 by 0.85 (or subtract 15% from 100%)."],
    ),
    QuestionTemplate(
        subject_area="quantitative_aptitude",
        topic="Percentages",
        category="aptitude",
        difficulty="easy",
        question_format="mcq",
        question_text="What is 25% of 320?",
        options=["64", "75", "80", "96"],
        correct_answer="80",
        explanation=(
            "Step 1: 25% equals the fraction 1/4.\n"
            "Step 2: (1 / 4) * 320 = 80."
        ),
        learning_objective="Convert standard percentages into fractions for fast mental math.",
        hints=["25% is equivalent to dividing by 4."],
    ),
    QuestionTemplate(
        subject_area="quantitative_aptitude",
        topic="Percentages",
        category="aptitude",
        difficulty="medium",
        question_format="mcq",
        question_text=(
            "A candidate's score increases by 20% in Mock Test 2 and then decreases by 10% in "
            "Mock Test 3. What is the net percentage change from Mock Test 1?"
        ),
        options=["+8%", "+10%", "+12%", "-8%"],
        correct_answer="+8%",
        explanation=(
            "Step 1: Start with base score 100.\n"
            "Step 2: After +20%, score = 120.\n"
            "Step 3: After -10% of 120 (-12), final score = 108.\n"
            "Step 4: Net change = +8%."
        ),
        learning_objective="Compute successive percentage changes without adding percentages directly.",
        hints=["Use successive multiplier formula: a + b + (a*b)/100."],
    ),
    QuestionTemplate(
        subject_area="quantitative_aptitude",
        topic="Percentages",
        category="aptitude",
        difficulty="medium",
        question_format="mcq",
        question_text=(
            "If the price of a textbook rises from Rs. 200 to Rs. 250, what is the percentage increase?"
        ),
        options=["20%", "25%", "30%", "50%"],
        correct_answer="25%",
        explanation=(
            "Step 1: Price increase = 250 - 200 = Rs. 50.\n"
            "Step 2: Percentage increase = (50 / 200) * 100 = 25%."
        ),
        learning_objective="Divide absolute change by the original base value.",
        hints=["Always divide the change by the original price (200), not the new price."],
    ),
    QuestionTemplate(
        subject_area="quantitative_aptitude",
        topic="Percentages",
        category="aptitude",
        difficulty="medium",
        question_format="numerical",
        question_text=(
            "In an exam, a student scored 144 marks out of 180. What is the student's percentage score?"
        ),
        options=None,
        correct_answer="80%",
        explanation=(
            "Step 1: Ratio = 144 / 180 = 4 / 5 = 0.8.\n"
            "Step 2: Percentage = 0.8 * 100 = 80%."
        ),
        learning_objective="Express raw marks as a percentage of total marks.",
        hints=["Simplify 144 / 180 by dividing numerator and denominator by 36."],
    ),
    QuestionTemplate(
        subject_area="quantitative_aptitude",
        topic="Percentages",
        category="aptitude",
        difficulty="hard",
        question_format="mcq",
        question_text=(
            "A number is increased by 25%. By what percentage must the new number be reduced "
            "to restore the original value?"
        ),
        options=["15%", "20%", "25%", "33.3%"],
        correct_answer="20%",
        explanation=(
            "Step 1: Let original number = 100. After +25%, new number = 125.\n"
            "Step 2: Reduction needed = 125 - 100 = 25.\n"
            "Step 3: Percentage reduction on new value = (25 / 125) * 100 = 20%."
        ),
        learning_objective="Invert percentage increases using the updated denominator.",
        hints=["Use a starting value of 100 and compute the drop relative to 125."],
    ),
    # Logical Reasoning
    QuestionTemplate(
        subject_area="logical_reasoning",
        topic="Number Series",
        category="aptitude",
        difficulty="easy",
        question_format="mcq",
        question_text="Find the next number in the sequence: 3, 7, 13, 21, 31, ?",
        options=["41", "43", "45", "47"],
        correct_answer="43",
        explanation=(
            "Step 1: Compute consecutive differences: 7-3=4, 13-7=6, 21-13=8, 31-21=10.\n"
            "Step 2: Differences increase by +2 each step, so next difference is 12.\n"
            "Step 3: 31 + 12 = 43."
        ),
        learning_objective="Identify second-order arithmetic progressions in series problems.",
        hints=["Write down the difference between each adjacent pair of numbers."],
    ),
    QuestionTemplate(
        subject_area="logical_reasoning",
        topic="Number Series",
        category="aptitude",
        difficulty="medium",
        question_format="mcq",
        question_text="Find the missing number in the series: 2, 6, 12, 20, 30, ?",
        options=["38", "40", "42", "44"],
        correct_answer="42",
        explanation=(
            "Step 1: Consecutive differences are 4, 6, 8, 10.\n"
            "Step 2: Next difference is +12, so 30 + 12 = 42."
        ),
        learning_objective="Recognize n*(n+1) and increasing-difference number patterns.",
        hints=["Check the gaps between adjacent terms: 6-2, 12-6, 20-12, 30-20."],
    ),
    QuestionTemplate(
        subject_area="logical_reasoning",
        topic="Syllogisms & Deduction",
        category="aptitude",
        difficulty="medium",
        question_format="mcq",
        question_text=(
            "Statements: All compilers are translators. Some translators are optimizers. "
            "Which conclusion necessarily follows?\n"
            "I. Some compilers are optimizers.\n"
            "II. Some translators are compilers."
        ),
        options=[
            "Only I follows",
            "Only II follows",
            "Both I and II follow",
            "Neither I nor II follows",
        ],
        correct_answer="Only II follows",
        explanation=(
            "Step 1: 'All compilers are translators' guarantees every compiler is inside the "
            "translators set, so 'Some translators are compilers' (II) always holds.\n"
            "Step 2: 'Some translators are optimizers' does not force overlap with compilers, "
            "so (I) is not guaranteed."
        ),
        learning_objective="Distinguish necessary Venn-diagram deductions from possibilities.",
        hints=["Draw nested circles for Compilers inside Translators."],
    ),
    QuestionTemplate(
        subject_area="logical_reasoning",
        topic="Coding-Decoding",
        category="aptitude",
        difficulty="easy",
        question_format="mcq",
        question_text="If CODE is written as DPEF, how is WORK written?",
        options=["XPSL", "XPSM", "WQSL", "YPTL"],
        correct_answer="XPSL",
        explanation=(
            "Step 1: Each letter shifts +1: C->D, O->P, D->E, E->F.\n"
            "Step 2: Shift WORK by +1: W->X, O->P, R->S, K->L -> XPSL."
        ),
        learning_objective="Apply uniform +1 alphabetical shift decoding.",
        hints=["Compare each letter of CODE with the corresponding letter of DPEF."],
    ),
    QuestionTemplate(
        subject_area="logical_reasoning",
        topic="Coding-Decoding",
        category="aptitude",
        difficulty="hard",
        question_format="mcq",
        question_text=(
            "If in a certain code, PILOT is written as QJMPU, how is AGENT written?"
        ),
        options=["BHFOU", "BHFOV", "BGFOU", "CHFOU"],
        correct_answer="BHFOU",
        explanation=(
            "Step 1: Each letter in PILOT shifts forward by +1 in the alphabet: "
            "P->Q, I->J, L->M, O->P, T->U.\n"
            "Step 2: Applying +1 to AGENT: A->B, G->H, E->F, N->O, T->U -> BHFOU."
        ),
        learning_objective="Decode positional Caesar-shift letter transformations.",
        hints=["Compare the alphabet position of each letter in PILOT with QJMPU."],
    ),
    # Verbal Ability
    QuestionTemplate(
        subject_area="verbal_ability",
        topic="Grammar & Error Spotting",
        category="aptitude",
        difficulty="easy",
        question_format="mcq",
        question_text=(
            "Choose the grammatically correct sentence for a formal technical report:"
        ),
        options=[
            "Neither the cache nor the database servers was responding.",
            "Neither the cache nor the database servers were responding.",
            "Neither the cache or the database servers were responding.",
            "Neither the cache nor the database servers is responding.",
        ],
        correct_answer="Neither the cache nor the database servers were responding.",
        explanation=(
            "Step 1: 'Neither...nor' pairs properly (not 'neither...or').\n"
            "Step 2: With 'neither...nor', the verb agrees with the nearer subject "
            "('database servers', plural), requiring 'were'."
        ),
        learning_objective="Apply subject-verb proximity agreement with correlative conjunctions.",
        hints=["Look at the noun closest to the verb ('database servers')."],
    ),
    QuestionTemplate(
        subject_area="verbal_ability",
        topic="Grammar & Error Spotting",
        category="aptitude",
        difficulty="medium",
        question_format="mcq",
        question_text="Select the grammatically correct sentence:",
        options=[
            "Each of the candidates have submitted their resume.",
            "Each of the candidates has submitted a resume.",
            "Each of the candidate have submitted their resume.",
            "Each of the candidates are submitting a resume.",
        ],
        correct_answer="Each of the candidates has submitted a resume.",
        explanation=(
            "Step 1: 'Each' is an indefinite singular pronoun.\n"
            "Step 2: Therefore it takes the singular verb 'has' and singular noun 'a resume'."
        ),
        learning_objective="Ensure singular verb agreement with distributive pronouns like 'each'.",
        hints=["Identify the true subject ('Each'), not the prepositional object ('candidates')."],
    ),
    QuestionTemplate(
        subject_area="verbal_ability",
        topic="Reading Comprehension & Inference",
        category="aptitude",
        difficulty="easy",
        question_format="mcq",
        question_text=(
            "Passage: 'Caching database queries lowers response latency, though stale cache "
            "entries must be invalidated when underlying records change.' "
            "What is the main trade-off described?"
        ),
        options=[
            "Caching increases network bandwidth.",
            "Lower latency requires managing cache invalidation on updates.",
            "Databases cannot store updated records.",
            "Latency rises whenever records are read.",
        ],
        correct_answer="Lower latency requires managing cache invalidation on updates.",
        explanation=(
            "Step 1: The passage highlights lower latency as the benefit.\n"
            "Step 2: The clause after 'though' states the cost: invalidating stale entries on updates."
        ),
        learning_objective="Identify stated trade-offs in concise technical passages.",
        hints=["Look at the contrast introduced by 'though'."],
    ),
    QuestionTemplate(
        subject_area="verbal_ability",
        topic="Reading Comprehension & Inference",
        category="aptitude",
        difficulty="medium",
        question_format="mcq",
        question_text=(
            "Passage: 'Automated regression suites catch integration defects early, yet teams "
            "that skip unit tests still spend hours isolating root causes.' "
            "What does the author imply?"
        ),
        options=[
            "Integration suites eliminate the need for unit tests.",
            "Unit tests help pinpoint defect origins faster than integration tests alone.",
            "Automated testing slows down all software teams.",
            "Root causes can never be found in integration tests.",
        ],
        correct_answer="Unit tests help pinpoint defect origins faster than integration tests alone.",
        explanation=(
            "Step 1: The passage notes regression suites detect integration defects.\n"
            "Step 2: However, skipping unit tests increases root-cause isolation time, "
            "implying unit tests speed up defect localization."
        ),
        learning_objective="Infer logical implications directly supported by a short passage.",
        hints=["Focus on the contrast introduced by 'yet' in the sentence."],
    ),
    # Programming Fundamentals (Code-based, Numerical, and Conceptual)
    QuestionTemplate(
        subject_area="programming_fundamentals",
        topic="Python Loops & Control Flow",
        category="programming",
        difficulty="easy",
        question_format="code",
        question_text=(
            "What is the output of the following Python loop?\n"
            "```python\n"
            "total = 0\n"
            "for i in range(1, 6):\n"
            "    if i % 2 == 0:\n"
            "        total += i\n"
            "print(total)\n"
            "```"
        ),
        options=["4", "6", "9", "15"],
        correct_answer="6",
        explanation=(
            "Step 1: range(1, 6) yields 1, 2, 3, 4, 5.\n"
            "Step 2: Even values are 2 and 4.\n"
            "Step 3: total = 2 + 4 = 6."
        ),
        learning_objective="Trace Python for-loop ranges and conditional accumulation.",
        hints=["Check which integers in 1..5 satisfy i % 2 == 0."],
    ),
    QuestionTemplate(
        subject_area="programming_fundamentals",
        topic="Python Loops & Control Flow",
        category="programming",
        difficulty="medium",
        question_format="code",
        question_text=(
            "What does this Python snippet print?\n"
            "```python\n"
            "count = 0\n"
            "for x in [3, 6, 9, 12]:\n"
            "    if x > 5:\n"
            "        count += 1\n"
            "print(count)\n"
            "```"
        ),
        options=["1", "2", "3", "4"],
        correct_answer="3",
        explanation=(
            "Step 1: Values greater than 5 in [3, 6, 9, 12] are 6, 9, and 12.\n"
            "Step 2: count increments 3 times, printing 3."
        ),
        learning_objective="Count list elements matching a loop condition.",
        hints=["Test each element against x > 5."],
    ),
    QuestionTemplate(
        subject_area="programming_fundamentals",
        topic="Python Loops & Control Flow",
        category="programming",
        difficulty="easy",
        question_format="conceptual",
        question_text=(
            "Explain the difference between a Python `for` loop and a `while` loop, "
            "and state what the `break` keyword does."
        ),
        options=None,
        correct_answer=(
            "A for loop iterates over an iterable or sequence, whereas a while loop repeats "
            "while a boolean condition stays True; break terminates the loop immediately."
        ),
        explanation=(
            "Step 1: Use `for` when iterating over a known collection or range.\n"
            "Step 2: Use `while` when repeating until a condition changes dynamically.\n"
            "Step 3: `break` exits the innermost enclosing loop immediately."
        ),
        learning_objective="Choose the right Python loop construct and control-flow statement.",
        hints=["Contrast iterable-based repetition vs condition-based repetition and early exit."],
    ),
    QuestionTemplate(
        subject_area="programming_fundamentals",
        topic="Arrays & Complexity",
        category="programming",
        difficulty="easy",
        question_format="code",
        question_text=(
            "What is the output of the following Python snippet?\n"
            "```python\n"
            "nums = [2, 4, 6, 8]\n"
            "total = 0\n"
            "for i in range(1, len(nums)):\n"
            "    total += nums[i] - nums[i - 1]\n"
            "print(total)\n"
            "```"
        ),
        options=["4", "6", "8", "20"],
        correct_answer="6",
        explanation=(
            "Step 1: Iterations sum adjacent differences: (4-2) + (6-4) + (8-6) = 2 + 2 + 2 = 6.\n"
            "Step 2: Telescoping sum equals nums[-1] - nums[0] = 8 - 2 = 6."
        ),
        learning_objective="Trace loop index bounds and recognize telescoping array sums.",
        hints=["Trace i=1, i=2, and i=3 step by step."],
    ),
    QuestionTemplate(
        subject_area="programming_fundamentals",
        topic="Arrays & Complexity",
        category="programming",
        difficulty="medium",
        question_format="mcq",
        question_text=(
            "What is the worst-case time complexity of binary search on a sorted array of n elements?"
        ),
        options=["O(1)", "O(log n)", "O(n)", "O(n log n)"],
        correct_answer="O(log n)",
        explanation=(
            "Step 1: Each comparison halves the remaining search interval.\n"
            "Step 2: Halving n elements reaches size 1 in at most log2(n) steps -> O(log n)."
        ),
        learning_objective="Analyze logarithmic divide-and-conquer search complexity.",
        hints=["How many times can you divide n by 2 before reaching 1?"],
    ),
    QuestionTemplate(
        subject_area="programming_fundamentals",
        topic="Hash Maps & Lookup",
        category="programming",
        difficulty="medium",
        question_format="conceptual",
        question_text=(
            "Explain why using a hash map (dictionary/set) reduces the Two-Sum problem's "
            "average time complexity from O(n^2) to O(n), and state the space trade-off."
        ),
        options=None,
        correct_answer=(
            "Storing seen numbers in a hash map enables O(1) average-time complement lookup "
            "(target - x) per element across one O(n) pass, trading O(n) extra space."
        ),
        explanation=(
            "Step 1: Brute force checks every pair in O(n^2) time with O(1) space.\n"
            "Step 2: A hash map stores visited values so checking if (target - current) exists "
            "takes O(1) average time.\n"
            "Step 3: Single pass yields O(n) time complexity at the cost of O(n) auxiliary space."
        ),
        learning_objective="Analyze time-space trade-offs using hash-based complement lookup.",
        hints=[
            "Think about what value you search for at each element x: (target - x).",
            "Mention both time complexity O(n) and auxiliary space complexity O(n).",
        ],
    ),
    QuestionTemplate(
        subject_area="programming_fundamentals",
        topic="Recursion & Dynamic Programming",
        category="programming",
        difficulty="hard",
        question_format="code",
        question_text=(
            "What does the following function return for `solve(5)`?\n"
            "```python\n"
            "def solve(n, memo={}):\n"
            "    if n <= 1:\n"
            "        return n\n"
            "    if n not in memo:\n"
            "        memo[n] = solve(n - 1, memo) + solve(n - 2, memo)\n"
            "    return memo[n]\n"
            "```"
        ),
        options=["3", "5", "8", "13"],
        correct_answer="5",
        explanation=(
            "Step 1: Base cases: solve(0)=0, solve(1)=1.\n"
            "Step 2: Memoized Fibonacci sequence: solve(2)=1, solve(3)=2, solve(4)=3, solve(5)=5.\n"
            "Step 3: Memoization avoids redundant exponential subproblem calls, running in O(n)."
        ),
        learning_objective="Trace memoized recursive Fibonacci state transitions.",
        hints=["Compute solve(2), solve(3), solve(4), then solve(5)."],
    ),
]


def _normalize_topic_text(value: str) -> str:
    """Normalize topic strings so spacing, punctuation, and '&' variants compare uniformly."""
    replaced = value.replace("&", " and ").replace("-", " ").replace("_", " ")
    return " ".join(replaced.strip().lower().split())


def _topic_matches(requested_topic: str | None, candidate_topic: str) -> bool:
    """Return True when candidate_topic strictly matches requested_topic (no cross-topic fallback)."""
    if not requested_topic:
        return True
    req = _normalize_topic_text(requested_topic)
    cand = _normalize_topic_text(candidate_topic)
    if not req:
        return True
    if req == cand:
        return True
    if req in {"dp", "dynamic programming"} and "dynamic programming" in cand:
        return True
    if len(req) >= 4 and req in cand:
        return True
    if len(cand) >= 4 and cand in req:
        return True
    return False


def infer_subject_area_for_topic(topic: str | None) -> SubjectArea | None:
    """Infer the authoritative SubjectArea for a requested topic from QUESTION_BANK or keywords."""
    if not topic or not topic.strip():
        return None
    bank_areas = {
        q.subject_area for q in QUESTION_BANK if _topic_matches(topic, q.topic)
    }
    if len(bank_areas) == 1:
        return next(iter(bank_areas))

    lowered = _normalize_topic_text(topic)
    if any(k in lowered for k in ("coding decoding", "syllogism", "number series", "logical", "reasoning", "puzzle")):
        return "logical_reasoning"
    if any(k in lowered for k in ("time and work", "percent", "profit", "ratio", "quant")):
        return "quantitative_aptitude"
    if any(k in lowered for k in ("verbal", "grammar", "comprehension", "reading", "vocabulary")):
        return "verbal_ability"
    if any(
        k in lowered
        for k in (
            "array",
            "hash",
            "dp",
            "dynamic programming",
            "recursion",
            "program",
            "python",
            "loop",
            "sql",
            "java",
            "c++",
            "oop",
            "polymorphism",
            "interview",
        )
    ):
        return "programming_fundamentals"
    return None


def validate_question_selection(
    question: object,
    *,
    expected_subject_area: str | None = None,
    expected_topic: str | None = None,
    expected_difficulty: str | None = None,
    strict_difficulty: bool = False,
) -> None:
    """Validate that a selected question matches the requested subject, topic, and difficulty."""
    if isinstance(question, QuestionTemplate):
        validate_generated_question(question)

    q_subject = getattr(question, "subject_area", "")
    q_topic = getattr(question, "topic", "")
    q_difficulty = getattr(question, "difficulty", "")

    if expected_subject_area and q_subject != expected_subject_area:
        raise QuestionValidationError(
            f"Subject mismatch: requested '{expected_subject_area}', got '{q_subject}'."
        )
    if expected_topic and not _topic_matches(expected_topic, q_topic):
        raise QuestionValidationError(
            f"Topic mismatch: requested '{expected_topic}', got '{q_topic}'."
        )
    if q_difficulty not in {"easy", "medium", "hard"}:
        raise QuestionValidationError(f"Invalid question difficulty '{q_difficulty}'.")
    if strict_difficulty and expected_difficulty and q_difficulty != expected_difficulty:
        raise QuestionValidationError(
            f"Difficulty mismatch: requested '{expected_difficulty}', got '{q_difficulty}'."
        )


def _filter_candidates(
    *,
    subject_area: str | None,
    topic: str | None,
    difficulty: Literal["easy", "medium", "hard"] | None = None,
    prefer_mcq: bool = False,
) -> tuple[list[QuestionTemplate], bool]:
    """Strictly filter QUESTION_BANK by subject_area and topic without cross-topic fallback."""
    candidates = list(QUESTION_BANK)
    if subject_area:
        candidates = [q for q in candidates if q.subject_area == subject_area]

    topic_matched = False
    if topic and topic.strip():
        candidates = [q for q in candidates if _topic_matches(topic, q.topic)]
        topic_matched = len(candidates) > 0

    if difficulty:
        candidates = [q for q in candidates if q.difficulty == difficulty]

    if prefer_mcq:
        mcq_matches = [q for q in candidates if q.question_format == "mcq"]
        if mcq_matches:
            candidates = mcq_matches

    return candidates, topic_matched


def select_non_repetitive_question(
    *,
    subject_area: str | None,
    topic: str | None,
    difficulty: Literal["easy", "medium", "hard"],
    seen_question_texts: set[str],
    prefer_mcq: bool = False,
    strict_difficulty: bool = False,
) -> QuestionTemplate:
    """Select an unseen validated question matching exact subject/topic without cross-topic substitution."""
    exact_diff_candidates, _ = _filter_candidates(
        subject_area=subject_area,
        topic=topic,
        difficulty=difficulty,
        prefer_mcq=prefer_mcq,
    )
    unseen_diff = [
        q for q in exact_diff_candidates if q.question_text.strip() not in seen_question_texts
    ]
    if unseen_diff:
        selected = validate_generated_question(unseen_diff[0])
        validate_question_selection(
            selected,
            expected_subject_area=subject_area,
            expected_topic=topic,
            expected_difficulty=difficulty,
            strict_difficulty=strict_difficulty,
        )
        return selected

    if not strict_difficulty:
        same_topic_candidates, _ = _filter_candidates(
            subject_area=subject_area, topic=topic, prefer_mcq=prefer_mcq
        )
        unseen_same_topic = [
            q for q in same_topic_candidates if q.question_text.strip() not in seen_question_texts
        ]
        if unseen_same_topic:
            selected = validate_generated_question(unseen_same_topic[0])
            validate_question_selection(
                selected,
                expected_subject_area=subject_area,
                expected_topic=topic,
            )
            return selected

    scope = topic or subject_area or "requested curriculum"
    raise QuestionValidationError(
        f"No matching unseen question is available for '{scope}' without repeating or substituting another topic."
    )


def select_non_repetitive_questions_batch(
    *,
    subject_area: str | None,
    topic: str | None,
    difficulty: Literal["easy", "medium", "hard"],
    count: int,
    seen_question_texts: set[str],
    session_seen_texts: set[str] | None = None,
    prefer_mcq: bool = False,
    strict_difficulty: bool = False,
) -> tuple[list[QuestionTemplate], str | None]:
    """Select up to `count` unseen questions strictly matching requested subject and topic.

    Never silently substitutes questions from another topic or subject.
    When fewer than `count` (or 0) unseen matching questions exist, returns only valid
    matches along with a clear limitation message.
    """
    requested = max(1, min(count, 5))
    strict_base, _ = _filter_candidates(
        subject_area=subject_area,
        topic=topic,
        difficulty=difficulty if strict_difficulty else None,
        prefer_mcq=False,
    )
    session_seen = session_seen_texts or set()
    working_seen = set(seen_question_texts) | session_seen
    selected: list[QuestionTemplate] = []
    batch_texts: set[str] = set()

    ordered_pool: list[QuestionTemplate] = []
    seen_in_pool: set[str] = set()

    def _append_pool(items: list[QuestionTemplate]) -> None:
        for q in items:
            key = q.question_text.strip()
            if key not in seen_in_pool:
                seen_in_pool.add(key)
                ordered_pool.append(q)

    # Prioritized order strictly within matched (subject_area, topic):
    # 1. Target difficulty + preferred format (MCQ if requested)
    # 2. Other difficulties with preferred format (MCQ) when difficulty is not strictly forced
    # 3. Target difficulty (any format in exact topic)
    # 4. Remaining items within exact same (subject_area, topic) when difficulty is not strictly forced
    if prefer_mcq:
        _append_pool(
            [q for q in strict_base if q.difficulty == difficulty and q.question_format == "mcq"]
        )
        if not strict_difficulty:
            _append_pool([q for q in strict_base if q.question_format == "mcq"])

    _append_pool([q for q in strict_base if q.difficulty == difficulty])

    if not strict_difficulty:
        _append_pool(strict_base)

    for q in ordered_pool:
        if len(selected) >= requested:
            break
        key = q.question_text.strip()
        if key not in working_seen and key not in batch_texts:
            validated = validate_generated_question(q)
            validate_question_selection(
                validated,
                expected_subject_area=subject_area,
                expected_topic=topic,
                expected_difficulty=difficulty,
                strict_difficulty=strict_difficulty,
            )
            selected.append(validated)
            batch_texts.add(key)
            working_seen.add(key)

    limitation_note: str | None = None
    scope_parts: list[str] = []
    if topic and topic.strip():
        scope_parts.append(f"topic '{topic.strip()}'")
    if subject_area:
        scope_parts.append(f"subject '{subject_area}'")
    if strict_difficulty:
        scope_parts.append(f"difficulty '{difficulty}'")
    scope_desc = ", ".join(scope_parts) if scope_parts else "the requested criteria"

    if not strict_base:
        limitation_note = f"No matching question is available in the question bank for {scope_desc}."
    elif len(selected) == 0:
        limitation_note = (
            f"No matching unseen question is available for {scope_desc}; "
            f"all {len(strict_base)} matching question(s) in the bank have already been used without repetition."
        )
    elif len(selected) < requested:
        limitation_note = (
            f"Requested {requested} question(s) for {scope_desc}, "
            f"but only {len(selected)} unseen matching question(s) remain without repeating prior items or substituting another topic."
        )

    return selected, limitation_note
