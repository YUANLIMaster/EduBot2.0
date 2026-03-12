import asyncio
from pathlib import Path

from nanobot.agent.tools.education_document import DocumentImportTool, DocumentSearchTool
from nanobot.agent.tools.education_lesson import LessonPlanGenerateTool


class _FakeCollection:
    def __init__(self):
        self._rows = []

    def add(self, ids, documents, metadatas):
        for i, d, m in zip(ids, documents, metadatas, strict=False):
            self._rows.append({"id": i, "document": d, "metadata": m})

    def delete(self, where):
        key, value = next(iter(where.items()))
        self._rows = [r for r in self._rows if r["metadata"].get(key) != value]

    def query(self, query_texts, n_results, where=None, include=None):
        rows = self._rows
        if where:
            for key, value in where.items():
                rows = [r for r in rows if r["metadata"].get(key) == value]
        rows = rows[:n_results]
        return {
            "documents": [[r["document"] for r in rows]],
            "metadatas": [[r["metadata"] for r in rows]],
            "distances": [[0.1 for _ in rows]],
        }


def test_document_import_and_search(monkeypatch, tmp_path: Path):
    fake = _FakeCollection()
    sample = tmp_path / "math.md"
    sample.write_text("一次函数 斜率 截距 图像 性质 应用", encoding="utf-8")

    import_tool = DocumentImportTool(workspace=tmp_path)
    search_tool = DocumentSearchTool(workspace=tmp_path)

    monkeypatch.setattr(import_tool, "_get_collection", lambda: fake)
    monkeypatch.setattr(search_tool, "_get_collection", lambda: fake)

    out = asyncio.run(import_tool.execute(path="math.md", subject="math", grade="7"))
    assert '"status": "ok"' in out

    result = asyncio.run(search_tool.execute(query="一次函数", top_k=3, subject="math"))
    assert '"hits"' in result
    assert "一次函数" in result


def test_lesson_plan_generate_has_required_sections():
    tool = LessonPlanGenerateTool(default_language="zh", output_format="markdown")
    out = asyncio.run(tool.execute(
        subject="初中数学",
        grade="七年级",
        topic="一次函数",
        duration_minutes=45,
    ))

    assert "## 学习目标" in out
    assert "## 教学流程" in out
    assert "## 评价与作业" in out
