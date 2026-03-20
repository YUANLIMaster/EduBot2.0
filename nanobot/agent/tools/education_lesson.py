"""Lesson-plan and media generation tools for education-focused workflows."""

from __future__ import annotations

import json
from typing import Any

import httpx

from nanobot.agent.tools.teaching_modes import (
    allocate_mode_minutes,
    get_mode_activity_pack,
    get_mode_profile,
    normalize_mode,
)
from nanobot.agent.tools.base import Tool


class LessonPlanGenerateTool(Tool):
    """Generate lesson plans in a fixed and predictable format."""

    def __init__(
        self,
        default_language: str = "zh",
        output_format: str = "markdown",
        include_citation: bool = True,
    ) -> None:
        self._default_language = default_language
        self._output_format = output_format
        self._include_citation = include_citation

    @property
    def name(self) -> str:
        return "lesson_plan_generate"

    @property
    def description(self) -> str:
        return "Generate a structured lesson plan with fixed sections for classroom design."

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "subject": {"type": "string"},
                "grade": {"type": "string"},
                "topic": {"type": "string"},
                "duration_minutes": {"type": "integer", "minimum": 1, "maximum": 300},
                "teaching_objectives": {"type": "array", "items": {"type": "string"}},
                "prior_knowledge": {"type": "array", "items": {"type": "string"}},
                "learner_misconceptions": {"type": "array", "items": {"type": "string"}},
                "learner_interests": {"type": "array", "items": {"type": "string"}},
                "key_points": {"type": "array", "items": {"type": "string"}},
                "difficult_points": {"type": "array", "items": {"type": "string"}},
                "teaching_mode": {"type": "string"},
                "selected_activities": {"type": "array", "items": {"type": "string"}},
                "teacher_profile": {"type": "object"},
                "needs_quiz": {"type": "boolean"},
                "needs_rubric": {"type": "boolean"},
                "needs_differentiation": {"type": "boolean"},
                "references": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Optional retrieval evidence snippets or source lines",
                },
                "language": {"type": "string", "enum": ["zh", "en"]},
                "output_format": {"type": "string", "enum": ["markdown", "json"]},
            },
            "required": ["subject", "grade", "topic", "duration_minutes"],
        }

    async def execute(
        self,
        subject: str,
        grade: str,
        topic: str,
        duration_minutes: int,
        teaching_objectives: list[str] | None = None,
        prior_knowledge: list[str] | None = None,
        learner_misconceptions: list[str] | None = None,
        learner_interests: list[str] | None = None,
        key_points: list[str] | None = None,
        difficult_points: list[str] | None = None,
        teaching_mode: str | None = None,
        selected_activities: list[str] | None = None,
        teacher_profile: dict[str, Any] | None = None,
        needs_quiz: bool = False,
        needs_rubric: bool = False,
        needs_differentiation: bool = False,
        references: list[str] | None = None,
        language: str | None = None,
        output_format: str | None = None,
        **kwargs: Any,
    ) -> str:
        lang = language or self._default_language
        fmt = output_format or self._output_format
        objectives = teaching_objectives or [
            "理解核心概念并能复述关键定义" if lang == "zh" else "Understand and restate core concepts",
            "完成课堂任务并展示学习成果" if lang == "zh" else "Complete classroom activities and demonstrate outcomes",
            "通过评价反馈改进学习策略" if lang == "zh" else "Improve learning strategy through assessment feedback",
        ]
        mode = normalize_mode(teaching_mode)
        profile = get_mode_profile(mode)
        mode_allocations = allocate_mode_minutes(mode, duration_minutes)
        activities = selected_activities or get_mode_activity_pack(mode)[:3]

        inferred_key_points = key_points or [
            "核心概念理解与应用" if lang == "zh" else "Core concept understanding and application",
            "关键方法迁移与解释" if lang == "zh" else "Method transfer and explanation",
        ]
        inferred_difficult_points = difficult_points or [
            "抽象概念具体化" if lang == "zh" else "Concretize abstract concepts",
            "易错点纠偏" if lang == "zh" else "Correct common misconceptions",
        ]
        prior_knowledge = prior_knowledge or [
            "已掌握本课前置知识" if lang == "zh" else "Prerequisite knowledge has been introduced",
        ]
        learner_misconceptions = learner_misconceptions or [
            "容易记忆结论但忽略条件" if lang == "zh" else "Remembers conclusions but ignores constraints",
        ]
        learner_interests = learner_interests or [
            "对情境化任务和小组讨论更有兴趣" if lang == "zh" else "Shows stronger engagement in contextual and collaborative tasks",
        ]
        teacher_profile = teacher_profile or {}
        style_hint = str(teacher_profile.get("teaching_style", "")).strip()
        persona = teacher_profile.get("persona", {}) if isinstance(teacher_profile, dict) else {}
        basic_attrs = persona.get("basic_attributes", {}) if isinstance(persona, dict) else {}
        style_attrs = persona.get("teaching_style", {}) if isinstance(persona, dict) else {}
        prof_attrs = persona.get("professional_competence", {}) if isinstance(persona, dict) else {}
        implicit_attrs = persona.get("implicit_preferences", {}) if isinstance(persona, dict) else {}
        persona_summary = {
            "subject": str(basic_attrs.get("subject", "")).strip(),
            "grade_level": str(basic_attrs.get("grade_level", "")).strip(),
            "student_profile": str(basic_attrs.get("student_profile", "")).strip(),
            "class_atmosphere": str(basic_attrs.get("class_atmosphere", "")).strip(),
            "method_preference": str(style_attrs.get("method_preference", "")).strip() or style_hint,
            "interaction_pattern": str(style_attrs.get("interaction_pattern", "")).strip(),
            "assessment_preference": str(style_attrs.get("assessment_preference", "")).strip(),
            "experience_level": str(prof_attrs.get("experience_level", "")).strip(),
            "development_goals": prof_attrs.get("development_goals", []) if isinstance(prof_attrs.get("development_goals", []), list) else [],
            "education_philosophy": str(implicit_attrs.get("education_philosophy", "")).strip(),
            "good_lesson_definition": str(implicit_attrs.get("good_lesson_definition", "")).strip(),
            "personal_interests": implicit_attrs.get("personal_interests", []) if isinstance(implicit_attrs.get("personal_interests", []), list) else [],
        }

        professional_prompt = self._build_professional_prompt(
            lang=lang,
            subject=subject,
            grade=grade,
            topic=topic,
            duration_minutes=duration_minutes,
            mode=mode,
            objectives=objectives,
            prior_knowledge=prior_knowledge,
            misconceptions=learner_misconceptions,
            interests=learner_interests,
            key_points=inferred_key_points,
            difficult_points=inferred_difficult_points,
            selected_activities=activities,
            teacher_style=style_hint,
            teacher_persona=persona_summary,
            needs_quiz=needs_quiz,
            needs_rubric=needs_rubric,
            needs_differentiation=needs_differentiation,
        )

        is_zh = lang == "zh"
        knowledge_breakdown = [
            {
                "name": "核心定义" if is_zh else "Core Definition",
                "explain": (
                    "先给出定义和反例，帮助学生区分概念边界。"
                    if is_zh else
                    "Start from definition and non-examples to clarify boundaries."
                ),
                "examples": ["正例1", "反例1"] if is_zh else ["Example A", "Non-example A"],
            },
            {
                "name": "关键方法" if is_zh else "Key Method",
                "explain": (
                    "步骤化讲解并说明每一步为什么成立。"
                    if is_zh else
                    "Explain each step and why it works."
                ),
                "examples": ["基础题示范", "变式题示范"] if is_zh else ["Guided example", "Variant example"],
            },
            {
                "name": "迁移应用" if is_zh else "Transfer",
                "explain": (
                    "将知识点放入真实情境，训练迁移能力。"
                    if is_zh else
                    "Apply the concept to real contexts."
                ),
                "examples": ["生活场景应用", "跨学科问题"] if is_zh else ["Real-world case", "Cross-disciplinary task"],
            },
        ]
        misconceptions = [
            {
                "misconception": item,
                "correction": (
                    "通过反例、追问和同伴互评进行纠偏"
                    if is_zh else
                    "Address with counterexamples, probing questions, and peer feedback"
                ),
            }
            for item in learner_misconceptions
        ]
        teaching_script = [
            {
                "phase": "导入" if is_zh else "Warm-up",
                "teacher_script": (
                    "请先观察这个情境，想一想它和上节课知识有什么联系。"
                    if is_zh else
                    "Observe this context and connect it to prior learning."
                ),
            },
            {
                "phase": "新授" if is_zh else "Instruction",
                "teacher_script": (
                    "我们把内容拆成三个步骤：识别条件、选择方法、验证结果。"
                    if is_zh else
                    "We will break this into three moves: identify constraints, pick method, verify."
                ),
            },
            {
                "phase": "实践" if is_zh else "Practice",
                "teacher_script": (
                    "请小组完成任务并说明每一步依据。"
                    if is_zh else
                    "Work in teams and justify each step of your solution."
                ),
            },
            {
                "phase": "总结与评价" if is_zh else "Wrap-up & Assessment",
                "teacher_script": (
                    "请写下今天最有把握和最困惑的一个点。"
                    if is_zh else
                    "Write one thing you mastered and one thing still unclear."
                ),
            },
        ]
        differentiation = {
            "basic": "完成基础题并复述概念" if is_zh else "Complete core tasks and restate concepts",
            "proficient": "完成变式题并比较解法" if is_zh else "Solve variants and compare methods",
            "advanced": "设计真实情境并完整求解" if is_zh else "Design and solve an authentic scenario",
        }
        assessment_rubric = [
            {
                "criterion": "概念理解" if is_zh else "Conceptual Understanding",
                "excellent": "准确并能举例" if is_zh else "Accurate with examples",
                "good": "基本准确" if is_zh else "Mostly accurate",
                "needs_improvement": "表述模糊" if is_zh else "Ambiguous understanding",
            },
            {
                "criterion": "方法应用" if is_zh else "Method Application",
                "excellent": "步骤清晰且可迁移" if is_zh else "Clear and transferable steps",
                "good": "可完成常规题" if is_zh else "Can solve routine tasks",
                "needs_improvement": "步骤不完整" if is_zh else "Incomplete steps",
            },
            {
                "criterion": "表达反思" if is_zh else "Reflection and Explanation",
                "excellent": "解释有逻辑并有反思" if is_zh else "Logical explanation with reflection",
                "good": "能解释但不深入" if is_zh else "Basic explanation",
                "needs_improvement": "难以解释" if is_zh else "Cannot justify reasoning",
            },
        ]
        board_outline = [
            "左区：学习目标与达成标准" if is_zh else "Left: goals and success criteria",
            "中区：核心概念与步骤图" if is_zh else "Middle: concept map and method steps",
            "右区：典型例题与误区提醒" if is_zh else "Right: worked examples and misconceptions",
            "下区：课堂小结与作业" if is_zh else "Bottom: summary and homework",
        ]

        process_blocks = self._build_teaching_process(
            lang=lang,
            mode=mode,
            allocations=mode_allocations,
            key_points=inferred_key_points,
            difficult_points=inferred_difficult_points,
            activities=activities,
            needs_quiz=needs_quiz,
        )

        plan = {
            "subject": subject,
            "grade": grade,
            "topic": topic,
            "duration_minutes": duration_minutes,
            "teaching_mode": mode,
            "mode_profile": profile,
            "teacher_style_hint": style_hint,
            "generation_prompt": professional_prompt,
            "selected_activities": activities,
            "learning_objectives": objectives,
            "knowledge_breakdown": knowledge_breakdown,
            "learner_analysis": self._render_learner_analysis(
                lang=lang,
                prior_knowledge=prior_knowledge,
                misconceptions=learner_misconceptions,
                interests=learner_interests,
            ),
            "prior_knowledge": prior_knowledge,
            "learner_interests": learner_interests,
            "key_points": inferred_key_points,
            "difficult_points": inferred_difficult_points,
            "misconceptions": misconceptions,
            "teaching_script": teaching_script,
            "differentiation": differentiation,
            "teaching_process": process_blocks,
            "assessment": {
                "formative": (
                    "课堂追问、同伴互评、任务观察单"
                    if lang == "zh" else
                    "Probing questions, peer review, and task observation checklist"
                ),
                "summative": (
                    "课后作业与阶段测评"
                    if lang == "zh" else
                    "Homework and stage-based assessment"
                ),
                "needs_quiz": needs_quiz,
                "needs_rubric": needs_rubric,
            },
            "assessment_rubric": assessment_rubric if needs_rubric or True else [],
            "homework": "分层作业：基础巩固 + 拓展挑战" if lang == "zh" else "Tiered homework: core practice + extension challenge",
            "board_plan": "标题-要点-示例-总结四区布局" if lang == "zh" else "Four-zone board layout: title, key points, examples, summary",
            "board_outline": board_outline,
            "safety_notes": (
                "若涉及实验操作，教师先演示并提醒佩戴护具。"
                if is_zh else
                "For experiments, teacher demonstration and safety equipment reminders are mandatory."
            ),
            "resources": [
                "课件/板书模板" if lang == "zh" else "Slides/board template",
                "练习单与评价量规" if lang == "zh" else "Worksheet and assessment rubric",
            ],
        }

        if self._include_citation and references:
            plan["references"] = references

        markdown = self._render_markdown(plan=plan, lang=lang)

        if fmt == "json":
            return json.dumps(
                {
                    "status": "ok",
                    "lesson_plan": plan,
                    "lesson_markdown": markdown,
                    "generation_prompt": professional_prompt,
                },
                ensure_ascii=False,
            )

        return markdown

    def _render_learner_analysis(
        self,
        lang: str,
        prior_knowledge: list[str],
        misconceptions: list[str],
        interests: list[str],
    ) -> str:
        if lang != "zh":
            return (
                f"Prerequisite knowledge: {'; '.join(prior_knowledge)}. "
                f"Common misconceptions: {'; '.join(misconceptions)}. "
                f"Interests: {'; '.join(interests)}."
            )
        return (
            f"已有基础：{'；'.join(prior_knowledge)}。"
            f"常见误区：{'；'.join(misconceptions)}。"
            f"兴趣点：{'；'.join(interests)}。"
        )

    def _build_professional_prompt(
        self,
        *,
        lang: str,
        subject: str,
        grade: str,
        topic: str,
        duration_minutes: int,
        mode: str,
        objectives: list[str],
        prior_knowledge: list[str],
        misconceptions: list[str],
        interests: list[str],
        key_points: list[str],
        difficult_points: list[str],
        selected_activities: list[str],
        teacher_style: str,
        teacher_persona: dict[str, Any],
        needs_quiz: bool,
        needs_rubric: bool,
        needs_differentiation: bool,
    ) -> str:
        persona_lines = []
        for key, value in teacher_persona.items():
            if isinstance(value, list):
                if value:
                    persona_lines.append(f"{key}={'、'.join(str(x) for x in value)}")
            elif str(value).strip():
                persona_lines.append(f"{key}={value}")
        persona_text = "；".join(persona_lines) if persona_lines else "未提供"

        if lang != "zh":
            return (
                f"You are an expert {subject} curriculum specialist. Generate a detailed, classroom-ready lesson plan for {grade}. "
                f"Topic: {topic}; Duration: {duration_minutes} minutes; Teaching mode: {mode}. "
                f"Objectives: {' | '.join(objectives)}. Prior knowledge: {' | '.join(prior_knowledge)}. "
                f"Misconceptions: {' | '.join(misconceptions)}. Interests: {' | '.join(interests)}. "
                f"Key points: {' | '.join(key_points)}. Difficult points: {' | '.join(difficult_points)}. "
                f"Prioritize activities: {' | '.join(selected_activities)}. Teacher style preference: {teacher_style or 'N/A'}. "
                f"Teacher persona profile: {persona_text}. "
                "The process must include precise time allocation, teacher prompts, at least 3 progressive questions, "
                "student outputs, instructional intent, differentiated support, board plan, and homework."
            )

        evaluation_requirements = []
        if needs_quiz:
            evaluation_requirements.append("设计随堂测验题")
        if needs_rubric:
            evaluation_requirements.append("提供小组合作评价量表")
        if needs_differentiation:
            evaluation_requirements.append("提供差异化作业（必做+选做）")
        eval_text = "；".join(evaluation_requirements) if evaluation_requirements else "保持形成性与总结性评价平衡"

        return (
            f"你是一位经验丰富的{subject}教研员。请基于以下信息，生成一份可直接用于课堂的详细教案。\n"
            f"核心指令：教案需严格遵循【{mode}】核心理念，突出【{'、'.join(selected_activities)}】活动，"
            f"并自然融入对学情的应对策略。\n"
            f"具体信息：课题={topic}；学段/年级={grade}；课时={duration_minutes}分钟；"
            f"教师风格偏好={teacher_style or '未指定'}。\n"
            f"教师画像摘要：{persona_text}。\n"
            f"目标（学生能够）：{'；'.join(objectives)}。请扩展为可观测的三维目标。\n"
            f"学情：已有基础={'；'.join(prior_knowledge)}；常见误区={'；'.join(misconceptions)}；兴趣点={'；'.join(interests)}。\n"
            f"重难点：重点={'；'.join(key_points)}；难点={'；'.join(difficult_points)}。\n"
            f"评估要求：{eval_text}。\n"
            "生成要求：\n"
            "1) 教学过程必须提供精确时间分配（例如 导入-5分钟）。\n"
            "2) 每个环节需提供教师活动、学生活动、设计意图。\n"
            "3) 教师活动中必须包含至少3个递进式问题。\n"
            "4) 学生活动需明确可观察行为和产出。\n"
            "5) 必须给出差异化支持策略（基础/进阶/拓展）。\n"
            "6) 给出板书设计草图与课后作业。\n"
            "请以专业教案格式输出，语言严谨，步骤清晰。"
        )

    def _build_teaching_process(
        self,
        *,
        lang: str,
        mode: str,
        allocations: list[dict[str, Any]],
        key_points: list[str],
        difficult_points: list[str],
        activities: list[str],
        needs_quiz: bool,
    ) -> list[dict[str, Any]]:
        process: list[dict[str, Any]] = []
        for i, item in enumerate(allocations):
            phase = str(item.get("phase", "教学活动"))
            minutes = int(item.get("minutes", 0) or 0)
            focus = key_points[min(i, len(key_points) - 1)] if key_points else "核心知识"
            challenge = difficult_points[min(i, len(difficult_points) - 1)] if difficult_points else "难点突破"
            activity = activities[min(i, len(activities) - 1)] if activities else "课堂活动"

            if lang == "zh":
                guiding_questions = [
                    f"问题1：本环节与{focus}有什么直接关系？",
                    f"问题2：如果忽略关键条件，会出现什么错误？",
                    f"问题3：如何把{focus}迁移到一个新情境中？",
                ]
                student_output = f"完成{activity}任务单，并口头解释{focus}。"
                teacher_activity = f"围绕“{focus}”组织{activity}，通过追问突破“{challenge}”。"
                design_intent = f"服务于目标达成，并针对学情中的误区进行纠偏。"
                if needs_quiz and i == len(allocations) - 1:
                    teacher_activity += " 设计3-5道当堂测验题进行即时诊断。"
            else:
                guiding_questions = [
                    f"Q1: How does this phase connect to {focus}?",
                    "Q2: What error appears when a key condition is ignored?",
                    "Q3: How can this method transfer to a new context?",
                ]
                student_output = f"Complete the {activity} task sheet and explain reasoning."
                teacher_activity = f"Lead {activity} around {focus} and address {challenge}."
                design_intent = "Align activity with goals and fix likely misconceptions."

            process.append(
                {
                    "phase": phase,
                    "minutes": minutes,
                    "teacher_activity": teacher_activity,
                    "student_activity": student_output,
                    "design_intent": design_intent,
                    "guiding_questions": guiding_questions,
                    "student_output": student_output,
                    "mode": mode,
                    "activity": activity,
                }
            )
        return process

    def _render_markdown(self, plan: dict[str, Any], lang: str) -> str:
        topic = str(plan.get("topic", ""))
        subject = str(plan.get("subject", ""))
        grade = str(plan.get("grade", ""))
        duration_minutes = int(plan.get("duration_minutes", 0) or 0)

        lines = [
            f"# 教案：{topic}" if lang == "zh" else f"# Lesson Plan: {topic}",
            "",
            f"- 学科：{subject}" if lang == "zh" else f"- Subject: {subject}",
            f"- 年级：{grade}" if lang == "zh" else f"- Grade: {grade}",
            f"- 时长：{duration_minutes} 分钟" if lang == "zh" else f"- Duration: {duration_minutes} minutes",
            f"- 教学模式：{plan.get('teaching_mode', '')}" if lang == "zh" else f"- Teaching Mode: {plan.get('teaching_mode', '')}",
            "",
            "## 学习目标" if lang == "zh" else "## Learning Objectives",
        ]
        for idx, item in enumerate(plan.get("learning_objectives", []), start=1):
            lines.append(f"{idx}. {item}")

        lines.extend([
            "",
            "## 学情分析" if lang == "zh" else "## Learner Analysis",
            str(plan.get("learner_analysis", "")),
            "",
            "## 知识点拆解与讲解策略" if lang == "zh" else "## Knowledge Breakdown and Teaching Strategy",
        ])
        for item in plan.get("knowledge_breakdown", []):
            if not isinstance(item, dict):
                continue
            lines.append(f"- {item.get('name', '')}：{item.get('explain', '')}" if lang == "zh" else f"- {item.get('name', '')}: {item.get('explain', '')}")
            for example in item.get("examples", []):
                lines.append(f"  - {example}")

        lines.extend([
            "",
            "## 教学重点与难点" if lang == "zh" else "## Key Points and Challenges",
        ])
        for item in plan.get("key_points", []):
            lines.append(f"- 重点：{item}" if lang == "zh" else f"- Key Point: {item}")
        for item in plan.get("difficult_points", []):
            lines.append(f"- 难点：{item}" if lang == "zh" else f"- Challenge: {item}")

        lines.extend(["", "## 常见误区与纠偏" if lang == "zh" else "## Misconceptions and Corrections"])
        for item in plan.get("misconceptions", []):
            if not isinstance(item, dict):
                continue
            if lang == "zh":
                lines.append(f"- 误区：{item.get('misconception', '')}")
                lines.append(f"  - 纠偏：{item.get('correction', '')}")
            else:
                lines.append(f"- Misconception: {item.get('misconception', '')}")
                lines.append(f"  - Correction: {item.get('correction', '')}")

        lines.extend(["", "## 教学流程" if lang == "zh" else "## Teaching Process"])
        for step in plan.get("teaching_process", []):
            if not isinstance(step, dict):
                continue
            lines.extend([
                f"### {step.get('phase', '')}（{step.get('minutes', 0)} 分钟）" if lang == "zh" else f"### {step.get('phase', '')} ({step.get('minutes', 0)} min)",
                f"- 教师活动：{step.get('teacher_activity', '')}" if lang == "zh" else f"- Teacher: {step.get('teacher_activity', '')}",
                f"- 学生活动：{step.get('student_activity', '')}" if lang == "zh" else f"- Students: {step.get('student_activity', '')}",
                f"- 设计意图：{step.get('design_intent', '')}" if lang == "zh" else f"- Instructional Intent: {step.get('design_intent', '')}",
            ])
            if step.get("guiding_questions"):
                lines.append("- 递进式问题：" if lang == "zh" else "- Progressive Questions:")
                for q in step.get("guiding_questions", []):
                    lines.append(f"  - {q}")

        lines.extend(["", "## 课堂讲解脚本" if lang == "zh" else "## Classroom Script"])
        for item in plan.get("teaching_script", []):
            if not isinstance(item, dict):
                continue
            lines.append(f"- {item.get('phase', '')}：{item.get('teacher_script', '')}" if lang == "zh" else f"- {item.get('phase', '')}: {item.get('teacher_script', '')}")

        lines.extend([
            "",
            "## 分层活动" if lang == "zh" else "## Differentiated Activities",
            f"- 基础层：{plan.get('differentiation', {}).get('basic', '')}" if lang == "zh" else f"- Basic: {plan.get('differentiation', {}).get('basic', '')}",
            f"- 进阶层：{plan.get('differentiation', {}).get('proficient', '')}" if lang == "zh" else f"- Proficient: {plan.get('differentiation', {}).get('proficient', '')}",
            f"- 拓展层：{plan.get('differentiation', {}).get('advanced', '')}" if lang == "zh" else f"- Advanced: {plan.get('differentiation', {}).get('advanced', '')}",
        ])

        lines.extend([
            "",
            "## 评价与作业" if lang == "zh" else "## Assessment and Homework",
            f"- 形成性评价：{plan.get('assessment', {}).get('formative', '')}" if lang == "zh" else f"- Formative: {plan.get('assessment', {}).get('formative', '')}",
            f"- 总结性评价：{plan.get('assessment', {}).get('summative', '')}" if lang == "zh" else f"- Summative: {plan.get('assessment', {}).get('summative', '')}",
            f"- 作业：{plan.get('homework', '')}" if lang == "zh" else f"- Homework: {plan.get('homework', '')}",
        ])

        lines.extend(["", "## 评价量规" if lang == "zh" else "## Assessment Rubric"])
        for item in plan.get("assessment_rubric", []):
            if not isinstance(item, dict):
                continue
            if lang == "zh":
                lines.append(f"- {item.get('criterion', '')}")
                lines.append(f"  - 优秀：{item.get('excellent', '')}")
                lines.append(f"  - 良好：{item.get('good', '')}")
                lines.append(f"  - 待改进：{item.get('needs_improvement', '')}")
            else:
                lines.append(f"- {item.get('criterion', '')}")
                lines.append(f"  - Excellent: {item.get('excellent', '')}")
                lines.append(f"  - Good: {item.get('good', '')}")
                lines.append(f"  - Needs Improvement: {item.get('needs_improvement', '')}")

        lines.extend([
            "",
            "## 板书与资源" if lang == "zh" else "## Board Plan and Resources",
            f"- 板书设计：{plan.get('board_plan', '')}" if lang == "zh" else f"- Board Plan: {plan.get('board_plan', '')}",
        ])
        for item in plan.get("board_outline", []):
            lines.append(f"- {item}")
        for item in plan.get("resources", []):
            lines.append(f"- {item}")

        if self._include_citation and plan.get("references"):
            lines.extend(["", "## 参考依据" if lang == "zh" else "## References"])
            for ref in plan.get("references", []):
                lines.append(f"- {ref}")

        return "\n".join(lines)


class LessonToVideoPromptTool(Tool):
    """Convert lesson-plan text into a storyboard-style video prompt."""

    @property
    def name(self) -> str:
        return "lesson_to_video_prompt"

    @property
    def description(self) -> str:
        return "Transform a lesson plan into storyboard prompts for educational videos."

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "lesson_plan": {"type": "string", "description": "Lesson plan content"},
                "style": {"type": "string", "description": "Video style, e.g., realistic/cartoon"},
                "duration_seconds": {"type": "integer", "minimum": 5, "maximum": 600},
            },
            "required": ["lesson_plan"],
        }

    async def execute(
        self,
        lesson_plan: str,
        style: str = "educational cinematic",
        duration_seconds: int = 60,
        **kwargs: Any,
    ) -> str:
        cleaned = " ".join(lesson_plan.split())
        core = cleaned[:1200]
        segments = max(3, min(8, duration_seconds // 10))
        phase_tags = ["导入", "新授", "实践", "总结与评价"]
        prompt = {
            "video_goal": "Create an educational explainer video",
            "style": style,
            "duration_seconds": duration_seconds,
            "segments": [
                {
                    "segment": idx + 1,
                    "shot_id": f"shot-{idx + 1}",
                    "duration": max(6, duration_seconds // segments),
                    "duration_sec": max(6, duration_seconds // segments),
                    "camera": "medium shot with smooth dolly",
                    "scene": f"Storyboard segment {idx + 1} based on lesson content",
                    "scene_text": f"Storyboard segment {idx + 1} based on lesson content",
                    "voiceover": f"Explain key point {idx + 1} using student-friendly language",
                    "voiceover_full": f"Explain key point {idx + 1} using student-friendly language and one concrete example.",
                    "on_screen_text": f"Key Point {idx + 1}",
                    "assets_hint": "Use simple diagrams and high-contrast labels",
                    "transition": "smooth dissolve",
                    "stage_tag": phase_tags[idx % len(phase_tags)],
                    "selected": True,
                }
                for idx in range(segments)
            ],
            "source_excerpt": core,
        }
        return json.dumps({"status": "ok", "video_prompt": prompt}, ensure_ascii=False)


class MediaGenerateTool(Tool):
    """Call ARK (Volcano Engine) image/video generation APIs."""

    def __init__(
        self,
        base_url: str = "",
        api_key: str = "",
        image_model: str = "doubao-seedream-5-0-260128",
        video_model: str = "doubao-seedance-1-0-pro-250528",
        timeout_seconds: int = 60,
        task_poll_interval_seconds: int = 5,
        task_max_wait_seconds: int = 300,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._image_model = image_model
        self._video_model = video_model
        self._timeout = timeout_seconds
        self._poll_interval = task_poll_interval_seconds
        self._max_wait = task_max_wait_seconds

    @property
    def name(self) -> str:
        return "media_generate"

    @property
    def description(self) -> str:
        return (
            "Generate image or video assets via ARK (Volcano Engine) APIs. "
            "Images are returned synchronously. Videos are submitted as async tasks — "
            "the tool returns a task_id; use media_query_task to poll for completion."
        )

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "media_type": {"type": "string", "enum": ["image", "video"]},
                "prompt": {"type": "string"},
                "size": {
                    "type": "string",
                    "description": "Image size/resolution, e.g. '2K', '1024x1024'",
                    "default": "2K",
                },
                "ratio": {
                    "type": "string",
                    "description": "Video aspect ratio, e.g. '16:9', '9:16', '1:1'",
                    "default": "16:9",
                },
                "duration": {
                    "type": "integer",
                    "minimum": 2,
                    "maximum": 10,
                    "description": "Video duration in seconds (ARK accepts 2–10)",
                    "default": 5,
                },
                "output_format": {
                    "type": "string",
                    "enum": ["png", "jpg", "webp"],
                    "default": "png",
                },
                "watermark": {"type": "boolean", "default": False},
                "model": {"type": "string", "description": "Optional model override"},
            },
            "required": ["media_type", "prompt"],
        }

    async def execute(
        self,
        media_type: str,
        prompt: str,
        size: str = "2K",
        ratio: str = "16:9",
        duration: int = 5,
        output_format: str = "png",
        watermark: bool = False,
        model: str = "",
        **kwargs: Any,
    ) -> str:
        if not self._base_url:
            return "Error: media API is not configured. Set education.media.baseUrl and apiKey."
        if not self._api_key:
            return "Error: media API key missing. Set education.media.apiKey."

        target_model = model or (self._image_model if media_type == "image" else self._video_model)
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                if media_type == "image":
                    endpoint = f"{self._base_url}/api/v3/images/generations"
                    payload: dict[str, Any] = {
                        "model": target_model,
                        "prompt": prompt,
                        "size": size,
                        "output_format": output_format,
                        "watermark": watermark,
                    }
                    resp = await client.post(endpoint, headers=headers, json=payload)
                    if resp.status_code >= 400:
                        return f"Error: ARK image API failed ({resp.status_code}): {resp.text[:500]}"
                    data = resp.json()
                    return json.dumps({"status": "ok", "media_type": "image", "result": data}, ensure_ascii=False)
                else:
                    endpoint = f"{self._base_url}/api/v3/contents/generations/tasks"
                    payload = {
                        "model": target_model,
                        "content": [{"type": "text", "text": prompt}],
                        "ratio": ratio,
                        "duration": duration,
                        "watermark": watermark,
                    }
                    resp = await client.post(endpoint, headers=headers, json=payload)
                    if resp.status_code >= 400:
                        return f"Error: ARK video task submit failed ({resp.status_code}): {resp.text[:500]}"
                    data = resp.json()
                    task_id = data.get("id") or data.get("task_id") or ""
                    return json.dumps({
                        "status": "submitted",
                        "media_type": "video",
                        "task_id": task_id,
                        "message": f"Video task submitted. Use media_query_task(task_id='{task_id}') to check status.",
                        "raw": data,
                    }, ensure_ascii=False)
        except Exception as exc:
            return f"Error: media generation failed: {exc}"


class MediaQueryTaskTool(Tool):
    """Query the status and result of an ARK async video generation task."""

    def __init__(
        self,
        base_url: str = "",
        api_key: str = "",
        task_poll_interval_seconds: int = 5,
        task_max_wait_seconds: int = 300,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._poll_interval = task_poll_interval_seconds
        self._max_wait = task_max_wait_seconds

    @property
    def name(self) -> str:
        return "media_query_task"

    @property
    def description(self) -> str:
        return (
            "Query the status of an ARK async video generation task. "
            "Set wait=true to poll until completion (up to task_max_wait_seconds)."
        )

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "task_id": {"type": "string", "description": "Task ID returned by media_generate"},
                "wait": {
                    "type": "boolean",
                    "description": "If true, poll until task completes or times out",
                    "default": False,
                },
            },
            "required": ["task_id"],
        }

    async def execute(self, task_id: str, wait: bool = False, **kwargs: Any) -> str:
        import asyncio

        if not self._base_url:
            return "Error: media API is not configured."
        if not self._api_key:
            return "Error: media API key missing."

        endpoint = f"{self._base_url}/api/v3/contents/generations/tasks/{task_id}"
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }

        elapsed = 0
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                while True:
                    resp = await client.get(endpoint, headers=headers)
                    if resp.status_code >= 400:
                        return f"Error: task query failed ({resp.status_code}): {resp.text[:500]}"
                    data = resp.json()
                    status = data.get("status", "")
                    if not wait or status in ("succeeded", "failed", "cancelled"):
                        return json.dumps({"status": status, "task_id": task_id, "result": data}, ensure_ascii=False)
                    if elapsed >= self._max_wait:
                        return json.dumps({
                            "status": "timeout",
                            "task_id": task_id,
                            "message": f"Task not completed after {self._max_wait}s",
                            "last_status": status,
                        }, ensure_ascii=False)
                    await asyncio.sleep(self._poll_interval)
                    elapsed += self._poll_interval
        except Exception as exc:
            return f"Error: task query failed: {exc}"
