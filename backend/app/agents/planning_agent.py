from dataclasses import dataclass

from pydantic import BaseModel, Field

from app.agents.tools import AgentToolbox
from app.memory.manager import StudentContext
from app.schemas.agent import DailyStudyTask, PlanPayload
from app.schemas.roadmap import RoadmapCategory, RoadmapItemCreate, RoadmapItemRead
from app.services.llm_provider import LLMProvider


@dataclass
class PlanningOutcome:
    """Result from PlanningAgent execution."""

    message: str
    payload: PlanPayload
    decision: str
    rationale: str
    provider_used: str
    used_fallback: bool
    fallback_reason: str | None


class _LLMPlanItem(BaseModel):
    day_range: str
    subject_area: str
    topic: str
    category: RoadmapCategory
    duration_minutes: int = Field(ge=15, le=240)
    objective: str
    priority: int = Field(ge=1, le=10)


class _LLMPlanOutput(BaseModel):
    goal_summary: str
    prioritized_subjects: list[str]
    daily_tasks: list[_LLMPlanItem]


class PlanningAgent:
    """Generates personalized campus placement roadmaps and daily study tasks."""

    name = "PlanningAgent"

    def __init__(self, llm_provider: LLMProvider | None = None) -> None:
        self.llm_provider = llm_provider or LLMProvider()

    def execute(
        self,
        *,
        toolbox: AgentToolbox,
        context: StudentContext,
        goal: str | None,
        study_hours_per_day: float = 2.0,
        timeline_days: int = 30,
    ) -> PlanningOutcome:
        effective_goal = (
            (goal or "").strip()
            or context.student.learning_goal
            or "Prepare for campus placements"
        )
        weak_names = [m.topic for m in context.weak_topics]
        strong_names = [m.topic for m in context.strong_topics]
        daily_minutes = int(round(study_hours_per_day * 60))

        def _deterministic_plan() -> _LLMPlanOutput:
            focus_aptitude_topic = weak_names[0] if weak_names else "Time and Work"
            tasks: list[_LLMPlanItem] = [
                _LLMPlanItem(
                    day_range=f"Days 1-{max(5, timeline_days // 4)}",
                    subject_area="Quantitative Aptitude",
                    topic=focus_aptitude_topic,
                    category="aptitude",
                    duration_minutes=max(30, int(daily_minutes * 0.4)),
                    objective=(
                        f"Strengthen {focus_aptitude_topic} fundamentals using LCM/ratio drills "
                        "and timed practice."
                    ),
                    priority=1 if weak_names else 2,
                ),
                _LLMPlanItem(
                    day_range=f"Days {max(6, timeline_days // 4 + 1)}-{max(12, timeline_days // 2)}",
                    subject_area="Logical Reasoning",
                    topic="Number Series & Syllogisms",
                    category="aptitude",
                    duration_minutes=max(25, int(daily_minutes * 0.25)),
                    objective="Practice pattern recognition, deduction, and coding-decoding sets.",
                    priority=2,
                ),
                _LLMPlanItem(
                    day_range=f"Days {max(13, timeline_days // 2 + 1)}-{max(20, (timeline_days * 3) // 4)}",
                    subject_area="Verbal Ability",
                    topic="Grammar & Reading Comprehension",
                    category="aptitude",
                    duration_minutes=max(20, int(daily_minutes * 0.15)),
                    objective="Improve error spotting, sentence correction, and passage inference.",
                    priority=3,
                ),
                _LLMPlanItem(
                    day_range=f"Days {max(21, (timeline_days * 3) // 4 + 1)}-Day {timeline_days}",
                    subject_area="Programming Fundamentals",
                    topic="Arrays, Hashing & Recursion",
                    category="dsa",
                    duration_minutes=max(35, int(daily_minutes * 0.35)),
                    objective="Solve core placement coding problems and trace time/space complexity.",
                    priority=1,
                ),
            ]
            if "Percentages" not in strong_names and focus_aptitude_topic != "Percentages":
                tasks.append(
                    _LLMPlanItem(
                        day_range="Weekly Review",
                        subject_area="Quantitative Aptitude",
                        topic="Percentages",
                        category="aptitude",
                        duration_minutes=30,
                        objective="Maintain speed on percentage and profit-loss mixed problems.",
                        priority=4,
                    )
                )

            prioritized = [
                "Quantitative Aptitude"
                + (f" (Priority: {', '.join(weak_names)})" if weak_names else ""),
                "Programming Fundamentals",
                "Logical Reasoning",
                "Verbal Ability",
            ]
            return _LLMPlanOutput(
                goal_summary=(
                    f"{effective_goal} — {timeline_days}-day structured plan at "
                    f"{study_hours_per_day:.1f} hrs/day ({daily_minutes} mins/day) tailored for "
                    f"{context.student.current_level} level."
                ),
                prioritized_subjects=prioritized,
                daily_tasks=tasks,
            )

        llm_result = self.llm_provider.generate_structured(
            system_prompt=(
                "You are SkillPilot's Planning Agent for placement prep. Return concise JSON: "
                "{goal_summary, prioritized_subjects (list[str]), daily_tasks (4 items of "
                "{day_range, subject_area, topic, category in [aptitude, dsa, core_cs, coding], "
                "duration_minutes, objective, priority 1-10})} covering Quantitative Aptitude, "
                "Logical Reasoning, Verbal Ability, and Programming Fundamentals."
            ),
            user_prompt=(
                f"Goal: {effective_goal} | Hrs/day: {study_hours_per_day} | Days: {timeline_days} | "
                f"Level: {context.student.current_level} | Weak: {weak_names[:4]} | Strong: {strong_names[:4]}"
            ),
            response_model=_LLMPlanOutput,
            fallback_builder=_deterministic_plan,
            max_tokens=620,
        )
        plan_output = llm_result.data
        assert isinstance(plan_output, _LLMPlanOutput)

        # Ensure complete 4-pillar placement coverage even when compact 1.5B models return 2-3 tasks
        if len(plan_output.daily_tasks) < 4:
            fallback_tasks = _deterministic_plan().daily_tasks
            seen_topics = {t.topic.strip().lower() for t in plan_output.daily_tasks}
            seen_areas = {t.subject_area.strip().lower() for t in plan_output.daily_tasks}
            for candidate in fallback_tasks:
                if (
                    candidate.subject_area.strip().lower() not in seen_areas
                    and candidate.topic.strip().lower() not in seen_topics
                ):
                    plan_output.daily_tasks.append(candidate)
                    seen_areas.add(candidate.subject_area.strip().lower())
                    seen_topics.add(candidate.topic.strip().lower())

        roadmap_creates = [
            RoadmapItemCreate(
                topic=task.topic,
                category=task.category,
                priority=task.priority,
                status="in_progress" if task.priority == 1 else "pending",
                mastery_score=next(
                    (
                        m.mastery_score
                        for m in context.topic_masteries
                        if m.topic.lower() == task.topic.lower()
                    ),
                    0.0,
                ),
                notes=f"[{task.day_range} · {task.duration_minutes}m/day] {task.objective}",
            )
            for task in plan_output.daily_tasks
        ]
        toolbox.create_roadmap_tasks(roadmap_creates)
        all_roadmap = toolbox.get_roadmap()

        toolbox.save_memory(
            memory_type="milestone",
            topic="Placement Plan",
            content=(
                f"Active {timeline_days}-day plan ({study_hours_per_day:.1f}h/day): "
                f"{effective_goal}. Weak priorities: {', '.join(weak_names) or 'Diagnostic needed'}."
            ),
            session_id=context.active_session.id if context.active_session else None,
            confidence=0.95,
        )

        daily_tasks = [
            DailyStudyTask(
                day_range=task.day_range,
                subject_area=task.subject_area,
                topic=task.topic,
                duration_minutes=task.duration_minutes,
                objective=task.objective,
                priority=task.priority,
            )
            for task in plan_output.daily_tasks
        ]
        persisted_reads = [RoadmapItemRead.model_validate(item) for item in all_roadmap]

        payload = PlanPayload(
            goal_summary=plan_output.goal_summary,
            study_hours_per_day=study_hours_per_day,
            timeline_days=timeline_days,
            prioritized_subjects=plan_output.prioritized_subjects,
            daily_tasks=daily_tasks,
            persisted_roadmap_items=persisted_reads,
        )
        decision = (
            f"Generated {len(daily_tasks)}-module placement plan across Quantitative Aptitude, "
            "Logical Reasoning, Verbal Ability, and Programming Fundamentals."
        )
        rationale = (
            f"Prioritized weak topics ({', '.join(weak_names) or 'baseline diagnostic'}) and "
            f"allocated {daily_minutes} mins/day across a {timeline_days}-day horizon."
        )
        message = (
            f"Created your personalized {timeline_days}-day placement plan ({study_hours_per_day:.1f} hrs/day). "
            f"Top priority: {daily_tasks[0].topic} ({daily_tasks[0].subject_area})."
        )
        return PlanningOutcome(
            message=message,
            payload=payload,
            decision=decision,
            rationale=rationale,
            provider_used=llm_result.provider_used,
            used_fallback=llm_result.used_fallback,
            fallback_reason=llm_result.fallback_reason,
        )
