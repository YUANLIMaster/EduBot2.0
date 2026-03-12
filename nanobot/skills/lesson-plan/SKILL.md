---
name: lesson-plan
description: Generate lesson plans in a fixed structure for classroom design.
metadata: {"nanobot":{"emoji":"📚"}}
---

# Lesson Plan

Use this skill when the user asks for classroom teaching plans, syllabus-aligned sessions, or structured lesson outputs.

## Workflow

1. If local materials exist, call `document_search` first.
2. Call `lesson_plan_generate` with `subject`, `grade`, `topic`, and `duration_minutes`.
3. Return output in the requested format (`markdown` by default).

## Required Structure

The lesson plan should always include:
- learning objectives
- learner analysis
- key points/challenges
- teaching process with time split
- assessment and homework
- board plan/resources

## Quality Rules

- Keep language age-appropriate for the selected grade.
- Prefer measurable objectives (observable actions).
- Include references when retrieval evidence is available.
