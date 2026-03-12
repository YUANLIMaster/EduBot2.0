"""Lesson-plan and media generation tools for education-focused workflows."""

from __future__ import annotations

import json
from typing import Any

import httpx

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

        plan = {
            "subject": subject,
            "grade": grade,
            "topic": topic,
            "duration_minutes": duration_minutes,
            "learning_objectives": objectives,
            "learner_analysis": "学生已具备相关先修知识，需要通过情境与任务强化迁移能力" if lang == "zh" else "Students have prerequisite knowledge and need contextual tasks for transfer.",
            "key_points": [
                "核心概念理解与应用" if lang == "zh" else "Core concept understanding and application",
                "易错点辨析与纠正" if lang == "zh" else "Misconception identification and correction",
            ],
            "teaching_process": [
                {
                    "phase": "导入" if lang == "zh" else "Warm-up",
                    "minutes": max(5, duration_minutes // 8),
                    "teacher_activity": "提出情境问题，引导学生回顾旧知" if lang == "zh" else "Pose contextual questions and activate prior knowledge.",
                    "student_activity": "观察、讨论并给出初步回答" if lang == "zh" else "Observe, discuss, and provide initial responses.",
                },
                {
                    "phase": "新授" if lang == "zh" else "Instruction",
                    "minutes": max(15, duration_minutes // 3),
                    "teacher_activity": "分层讲解概念，示范解题/操作步骤" if lang == "zh" else "Explain concepts progressively and model procedures.",
                    "student_activity": "记录要点，完成跟练任务" if lang == "zh" else "Take notes and complete guided practice.",
                },
                {
                    "phase": "实践" if lang == "zh" else "Practice",
                    "minutes": max(10, duration_minutes // 4),
                    "teacher_activity": "发布分组任务并巡视指导" if lang == "zh" else "Assign group tasks and provide scaffolding.",
                    "student_activity": "小组合作解决问题并汇报" if lang == "zh" else "Collaborate in groups and report outputs.",
                },
                {
                    "phase": "总结与评价" if lang == "zh" else "Wrap-up & Assessment",
                    "minutes": max(5, duration_minutes // 8),
                    "teacher_activity": "总结关键知识并进行形成性评价" if lang == "zh" else "Summarize key learning and run formative assessment.",
                    "student_activity": "完成自评/互评并提交退出卡" if lang == "zh" else "Complete self/peer assessment and exit ticket.",
                },
            ],
            "assessment": {
                "formative": "课堂提问、同伴互评、任务清单" if lang == "zh" else "Questioning, peer review, and task checklist",
                "summative": "课后作业与单元测评" if lang == "zh" else "Homework and unit assessment",
            },
            "homework": "分层作业：基础巩固 + 拓展挑战" if lang == "zh" else "Tiered homework: core practice + extension challenge",
            "board_plan": "标题-要点-示例-总结四区布局" if lang == "zh" else "Four-zone board layout: title, key points, examples, summary",
            "resources": [
                "课件/板书模板" if lang == "zh" else "Slides/board template",
                "练习单与评价量规" if lang == "zh" else "Worksheet and assessment rubric",
            ],
        }

        if self._include_citation and references:
            plan["references"] = references

        if fmt == "json":
            return json.dumps({"status": "ok", "lesson_plan": plan}, ensure_ascii=False)

        lines = [
            f"# 教案：{topic}" if lang == "zh" else f"# Lesson Plan: {topic}",
            "",
            f"- 学科：{subject}" if lang == "zh" else f"- Subject: {subject}",
            f"- 年级：{grade}" if lang == "zh" else f"- Grade: {grade}",
            f"- 时长：{duration_minutes} 分钟" if lang == "zh" else f"- Duration: {duration_minutes} minutes",
            "",
            "## 学习目标" if lang == "zh" else "## Learning Objectives",
        ]
        for idx, item in enumerate(plan["learning_objectives"], start=1):
            lines.append(f"{idx}. {item}")

        lines.extend([
            "",
            "## 学情分析" if lang == "zh" else "## Learner Analysis",
            plan["learner_analysis"],
            "",
            "## 教学重点与难点" if lang == "zh" else "## Key Points and Challenges",
        ])
        for item in plan["key_points"]:
            lines.append(f"- {item}")

        lines.extend(["", "## 教学流程" if lang == "zh" else "## Teaching Process"])
        for step in plan["teaching_process"]:
            lines.extend([
                f"### {step['phase']}（{step['minutes']} 分钟）" if lang == "zh" else f"### {step['phase']} ({step['minutes']} min)",
                f"- 教师活动：{step['teacher_activity']}" if lang == "zh" else f"- Teacher: {step['teacher_activity']}",
                f"- 学生活动：{step['student_activity']}" if lang == "zh" else f"- Students: {step['student_activity']}",
            ])

        lines.extend([
            "",
            "## 评价与作业" if lang == "zh" else "## Assessment and Homework",
            f"- 形成性评价：{plan['assessment']['formative']}" if lang == "zh" else f"- Formative: {plan['assessment']['formative']}",
            f"- 总结性评价：{plan['assessment']['summative']}" if lang == "zh" else f"- Summative: {plan['assessment']['summative']}",
            f"- 作业：{plan['homework']}" if lang == "zh" else f"- Homework: {plan['homework']}",
            "",
            "## 板书与资源" if lang == "zh" else "## Board Plan and Resources",
            f"- 板书设计：{plan['board_plan']}" if lang == "zh" else f"- Board Plan: {plan['board_plan']}",
        ])

        for item in plan["resources"]:
            lines.append(f"- {item}")

        if self._include_citation and references:
            lines.extend(["", "## 参考依据" if lang == "zh" else "## References"])
            for ref in references:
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
        prompt = {
            "video_goal": "Create an educational explainer video",
            "style": style,
            "duration_seconds": duration_seconds,
            "segments": [
                {
                    "segment": idx + 1,
                    "duration": max(6, duration_seconds // segments),
                    "camera": "medium shot with smooth dolly",
                    "scene": f"Storyboard segment {idx + 1} based on lesson content",
                    "voiceover": f"Explain key point {idx + 1} using student-friendly language",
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
