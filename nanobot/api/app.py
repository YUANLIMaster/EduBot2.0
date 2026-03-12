"""FastAPI app for chat, config, skills, MCP, and local file management."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from nanobot.agent.loop import AgentLoop
from nanobot.agent.skills import SkillsLoader
from nanobot.bus.queue import MessageBus
from nanobot.cli.commands import _make_provider
from nanobot.config.loader import get_config_path, load_config, save_config, set_config_path
from nanobot.config.schema import Config


class ChatRequest(BaseModel):
    message: str = Field(min_length=1)
    session_key: str = "web:default"


class ChatResponse(BaseModel):
    response: str
    trace: list[dict[str, Any]] = Field(default_factory=list)


class DocumentImportRequest(BaseModel):
    path: str = Field(min_length=1)
    subject: str = ""
    grade: str = ""


class DocumentQueryRequest(BaseModel):
    query: str = ""
    mode: str = "vector"  # vector | index
    top_k: int = 5
    subject: str = ""
    grade: str = ""


class SkillUpdateRequest(BaseModel):
    content: str
    source: str = "auto"


class MCPConfigUpdateRequest(BaseModel):
    servers: dict[str, Any] = Field(default_factory=dict)


def _trim_trace_content(content: Any, max_chars: int = 4000) -> str:
    if isinstance(content, str):
        text = content
    else:
        try:
            text = json.dumps(content, ensure_ascii=False, indent=2)
        except Exception:
            text = str(content)
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + "\n... (truncated)"


def _assistant_trace(message: dict[str, Any]) -> list[dict[str, Any]]:
    traces: list[dict[str, Any]] = []

    if message.get("reasoning_content"):
        traces.append(
            {
                "kind": "reasoning",
                "emoji": "🧠",
                "title": "Reasoning",
                "content": _trim_trace_content(message.get("reasoning_content", "")),
            }
        )

    for tc in message.get("tool_calls", []) or []:
        fn = (tc or {}).get("function", {})
        name = fn.get("name", "unknown_tool")
        traces.append(
            {
                "kind": "tool_call",
                "emoji": "🛠️",
                "title": f"Tool Call: {name}",
                "tool_name": name,
                "tool_call_id": (tc or {}).get("id", ""),
                "content": _trim_trace_content(fn.get("arguments", "")),
            }
        )

    if message.get("thinking_blocks"):
        traces.append(
            {
                "kind": "thinking_blocks",
                "emoji": "💭",
                "title": "Thinking Blocks",
                "content": _trim_trace_content(message.get("thinking_blocks")),
            }
        )

    return traces


def _chat_view_from_session(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    chat: list[dict[str, Any]] = []
    for m in messages:
        role = str(m.get("role", ""))
        if role == "user":
            chat.append(
                {
                    "role": "user",
                    "content": m.get("content", ""),
                    "timestamp": m.get("timestamp", ""),
                    "traces": [],
                }
            )
            continue

        if role == "assistant":
            content = m.get("content")
            if content:
                chat.append(
                    {
                        "role": "assistant",
                        "content": content,
                        "timestamp": m.get("timestamp", ""),
                        "traces": _assistant_trace(m),
                    }
                )
            else:
                # Assistant tool-call stubs may have no content but still have trace info.
                traces = _assistant_trace(m)
                if traces:
                    chat.append(
                        {
                            "role": "assistant",
                            "content": "",
                            "timestamp": m.get("timestamp", ""),
                            "traces": traces,
                        }
                    )
            continue

        if role == "tool":
            if chat and chat[-1].get("role") == "assistant":
                chat[-1].setdefault("traces", []).append(
                    {
                        "kind": "tool_result",
                        "emoji": "📦",
                        "title": f"Tool Result: {m.get('name', 'tool')}",
                        "tool_call_id": m.get("tool_call_id", ""),
                        "content": _trim_trace_content(m.get("content", "")),
                    }
                )

    return chat


def _read_workspace_file(base: Path, rel_path: str) -> str:
    candidate = (base / rel_path).resolve()
    try:
        candidate.relative_to(base)
    except ValueError as exc:
        raise HTTPException(status_code=403, detail="path outside workspace") from exc
    if not candidate.exists() or not candidate.is_file():
        raise HTTPException(status_code=404, detail=f"file not found: {rel_path}")
    return candidate.read_text(encoding="utf-8", errors="ignore")


def _index_search_docs(base: Path, docs: list[dict[str, Any]], query: str, top_k: int) -> list[dict[str, Any]]:
    needle = query.strip().lower()
    results: list[dict[str, Any]] = []
    for doc in docs:
        source_path = str(doc.get("source_path", ""))
        if not source_path:
            continue
        try:
            content = _read_workspace_file(base, source_path)
        except HTTPException:
            continue

        normalized = content.lower()
        if needle:
            hit_count = normalized.count(needle)
            if hit_count <= 0:
                continue
            first = normalized.find(needle)
            start = max(0, first - 180)
            end = min(len(content), first + 420)
            snippet = content[start:end].strip()
            score = float(hit_count)
        else:
            snippet = content[:600].strip()
            score = 0.0

        results.append(
            {
                "mode": "index",
                "doc_id": doc.get("doc_id", ""),
                "source_path": source_path,
                "subject": doc.get("subject", ""),
                "grade": doc.get("grade", ""),
                "score": score,
                "content": snippet,
                "full_content": content,
            }
        )

    results.sort(key=lambda x: float(x.get("score", 0.0)), reverse=True)
    return results[: max(1, top_k)]


class Runtime:
    """Holds long-lived API runtime objects."""

    def __init__(self) -> None:
        self.config: Config | None = None
        self.agent: AgentLoop | None = None

    async def ensure(self) -> None:
        if self.agent:
            return
        config_path = os.getenv("NANOBOT_CONFIG")
        if config_path:
            set_config_path(Path(config_path).expanduser().resolve())
        self.config = load_config(get_config_path())

        bus = MessageBus()
        provider = _make_provider(self.config)
        self.agent = AgentLoop(
            bus=bus,
            provider=provider,
            workspace=self.config.workspace_path,
            model=self.config.agents.defaults.model,
            max_iterations=self.config.agents.defaults.max_tool_iterations,
            context_window_tokens=self.config.agents.defaults.context_window_tokens,
            brave_api_key=self.config.tools.web.search.api_key or None,
            web_proxy=self.config.tools.web.proxy or None,
            exec_config=self.config.tools.exec,
            restrict_to_workspace=self.config.tools.restrict_to_workspace,
            mcp_servers=self.config.tools.mcp_servers,
            channels_config=self.config.channels,
            education_config=self.config.education,
        )


runtime = Runtime()
app = FastAPI(title="nanobot API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup() -> None:
    await runtime.ensure()


@app.get("/api/system/info")
async def system_info() -> dict[str, Any]:
    await runtime.ensure()
    cfg = runtime.config
    assert cfg is not None
    return {
        "workspace": str(cfg.workspace_path),
        "model": cfg.agents.defaults.model,
        "provider": cfg.agents.defaults.provider,
        "education_enabled": cfg.education.enabled,
    }


@app.get("/api/config")
async def get_config() -> dict[str, Any]:
    await runtime.ensure()
    cfg = runtime.config
    assert cfg is not None
    return cfg.model_dump(by_alias=True)


@app.post("/api/config")
async def update_config(payload: dict[str, Any]) -> dict[str, Any]:
    await runtime.ensure()
    try:
        cfg = Config.model_validate(payload)
        save_config(cfg)
        runtime.config = cfg
        runtime.agent = None
        await runtime.ensure()
        return {"status": "ok"}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/skills")
async def list_skills() -> dict[str, Any]:
    await runtime.ensure()
    cfg = runtime.config
    assert cfg is not None
    loader = SkillsLoader(cfg.workspace_path)
    return {"skills": loader.list_skills(filter_unavailable=False)}


@app.get("/api/skills/{name}")
async def get_skill(name: str) -> dict[str, Any]:
    await runtime.ensure()
    cfg = runtime.config
    assert cfg is not None
    loader = SkillsLoader(cfg.workspace_path)
    skill = loader.get_skill_entry(name)
    if not skill:
        raise HTTPException(status_code=404, detail="skill not found")
    content = loader.load_skill(name)
    return {
        "name": name,
        "source": skill["source"],
        "path": skill["path"],
        "content": content or "",
    }


@app.put("/api/skills/{name}")
async def update_skill(name: str, req: SkillUpdateRequest) -> dict[str, Any]:
    await runtime.ensure()
    cfg = runtime.config
    assert cfg is not None
    loader = SkillsLoader(cfg.workspace_path)
    path = loader.save_skill(name=name, content=req.content, source=req.source)
    return {"status": "ok", "name": name, "path": str(path)}


@app.get("/api/mcp/servers")
async def list_mcp_servers() -> dict[str, Any]:
    await runtime.ensure()
    cfg = runtime.config
    assert cfg is not None
    servers = cfg.tools.mcp_servers
    return {
        "servers": [
            {
                "name": name,
                "type": spec.type,
                "url": spec.url,
                "command": spec.command,
            }
            for name, spec in servers.items()
        ]
    }


@app.get("/api/mcp/config")
async def get_mcp_config() -> dict[str, Any]:
    await runtime.ensure()
    cfg = runtime.config
    assert cfg is not None
    servers = cfg.tools.mcp_servers
    return {
        "servers": {
            name: {
                "type": spec.type,
                "command": spec.command,
                "args": spec.args,
                "env": spec.env,
                "url": spec.url,
                "headers": spec.headers,
                "tool_timeout": spec.tool_timeout,
            }
            for name, spec in servers.items()
        }
    }


@app.put("/api/mcp/config")
async def update_mcp_config(req: MCPConfigUpdateRequest) -> dict[str, Any]:
    await runtime.ensure()
    cfg = runtime.config
    assert cfg is not None
    payload = cfg.model_dump(by_alias=True)
    payload.setdefault("tools", {})["mcpServers"] = req.servers
    try:
        next_cfg = Config.model_validate(payload)
        save_config(next_cfg)
        runtime.config = next_cfg
        runtime.agent = None
        await runtime.ensure()
        return {"status": "ok", "servers": list(next_cfg.tools.mcp_servers.keys())}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/files")
async def list_files(path: str = ".") -> dict[str, Any]:
    await runtime.ensure()
    cfg = runtime.config
    assert cfg is not None
    base = cfg.workspace_path.resolve()
    target = (base / path).resolve() if not Path(path).is_absolute() else Path(path).resolve()
    try:
        target.relative_to(base)
    except ValueError as exc:
        raise HTTPException(status_code=403, detail="path outside workspace") from exc

    if not target.exists() or not target.is_dir():
        raise HTTPException(status_code=404, detail="directory not found")

    entries = []
    for p in sorted(target.iterdir(), key=lambda x: x.name.lower()):
        entries.append({
            "name": p.name,
            "path": str(p.relative_to(base)),
            "is_dir": p.is_dir(),
        })
    return {"entries": entries}


@app.get("/api/files/content")
async def get_file_content(path: str) -> dict[str, Any]:
    await runtime.ensure()
    cfg = runtime.config
    assert cfg is not None
    base = cfg.workspace_path.resolve()
    target = (base / path).resolve() if not Path(path).is_absolute() else Path(path).resolve()
    try:
        target.relative_to(base)
    except ValueError as exc:
        raise HTTPException(status_code=403, detail="path outside workspace") from exc

    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail="file not found")

    return {"path": path, "content": target.read_text(encoding="utf-8", errors="ignore")}


@app.put("/api/files/content")
async def update_file_content(path: str, payload: dict[str, str]) -> dict[str, Any]:
    await runtime.ensure()
    cfg = runtime.config
    assert cfg is not None
    base = cfg.workspace_path.resolve()
    target = (base / path).resolve() if not Path(path).is_absolute() else Path(path).resolve()
    try:
        target.relative_to(base)
    except ValueError as exc:
        raise HTTPException(status_code=403, detail="path outside workspace") from exc

    content = payload.get("content", "")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return {"status": "ok", "path": path}


@app.post("/api/files/upload")
async def upload_file(file: UploadFile = File(...), target_dir: str = "documents/uploads") -> dict[str, Any]:
    await runtime.ensure()
    cfg = runtime.config
    assert cfg is not None
    base = cfg.workspace_path.resolve()
    output_dir = (base / target_dir).resolve()
    try:
        output_dir.relative_to(base)
    except ValueError as exc:
        raise HTTPException(status_code=403, detail="target_dir outside workspace") from exc

    output_dir.mkdir(parents=True, exist_ok=True)
    output = output_dir / file.filename
    data = await file.read()
    output.write_bytes(data)
    return {"status": "ok", "path": str(output.relative_to(base)), "size": len(data)}


@app.post("/api/chat/send", response_model=ChatResponse)
async def chat_send(req: ChatRequest) -> ChatResponse:
    await runtime.ensure()
    if not runtime.agent:
        raise HTTPException(status_code=500, detail="agent not ready")

    session = runtime.agent.sessions.get_or_create(req.session_key)
    before = len(session.messages)

    response = await runtime.agent.process_direct(
        req.message,
        session_key=req.session_key,
        channel="web",
        chat_id=req.session_key,
    )

    session = runtime.agent.sessions.get_or_create(req.session_key)
    delta = session.messages[before:]
    chat_delta = _chat_view_from_session(delta)
    trace = chat_delta[-1].get("traces", []) if chat_delta else []
    return ChatResponse(response=response, trace=trace)


@app.get("/api/chat/history")
async def chat_history(session_key: str = "web:console") -> dict[str, Any]:
    await runtime.ensure()
    if not runtime.agent:
        raise HTTPException(status_code=500, detail="agent not ready")

    session = runtime.agent.sessions.get_or_create(session_key)
    return {
        "status": "ok",
        "session_key": session_key,
        "messages": _chat_view_from_session(session.messages),
    }


@app.post("/api/chat/clear")
async def clear_chat(session_key: str = "web:console") -> dict[str, Any]:
    await runtime.ensure()
    if not runtime.agent:
        raise HTTPException(status_code=500, detail="agent not ready")
    session = runtime.agent.sessions.get_or_create(session_key)
    session.clear()
    runtime.agent.sessions.save(session)
    runtime.agent.sessions.invalidate(session.key)
    return {"status": "ok", "session_key": session_key}


@app.get("/api/documents")
async def list_documents() -> dict[str, Any]:
    await runtime.ensure()
    if not runtime.agent:
        raise HTTPException(status_code=500, detail="agent not ready")
    output = await runtime.agent.tools.execute("document_list", {})
    if isinstance(output, str) and output.startswith("Error"):
        raise HTTPException(status_code=400, detail=output)
    try:
        return json.loads(output)
    except Exception:
        return {"raw": output}


@app.post("/api/documents/import")
async def import_document(req: DocumentImportRequest) -> dict[str, Any]:
    await runtime.ensure()
    if not runtime.agent:
        raise HTTPException(status_code=500, detail="agent not ready")

    output = await runtime.agent.tools.execute(
        "document_import",
        {
            "path": req.path,
            "subject": req.subject,
            "grade": req.grade,
        },
    )
    if isinstance(output, str) and output.startswith("Error"):
        raise HTTPException(status_code=400, detail=output)
    try:
        return json.loads(output)
    except Exception:
        return {"raw": output}


@app.post("/api/documents/query")
async def query_documents(req: DocumentQueryRequest) -> dict[str, Any]:
    await runtime.ensure()
    if not runtime.agent or not runtime.config:
        raise HTTPException(status_code=500, detail="agent not ready")

    mode = (req.mode or "vector").strip().lower()
    if mode == "vector":
        output = await runtime.agent.tools.execute(
            "document_search",
            {
                "query": req.query,
                "top_k": req.top_k,
                "subject": req.subject,
                "grade": req.grade,
            },
        )
        if isinstance(output, str) and output.startswith("Error"):
            raise HTTPException(status_code=400, detail=output)
        try:
            result = json.loads(output)
        except Exception:
            result = {"raw": output}
        return {
            "status": "ok",
            "mode": "vector",
            "query": req.query,
            "results": result.get("hits", []),
        }

    if mode == "index":
        raw_docs = await runtime.agent.tools.execute("document_list", {})
        if isinstance(raw_docs, str) and raw_docs.startswith("Error"):
            raise HTTPException(status_code=400, detail=raw_docs)
        try:
            parsed = json.loads(raw_docs)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"failed to parse document list: {exc}") from exc
        docs = parsed.get("documents", []) if isinstance(parsed, dict) else []
        results = _index_search_docs(
            base=runtime.config.workspace_path.resolve(),
            docs=docs,
            query=req.query,
            top_k=req.top_k,
        )
        return {
            "status": "ok",
            "mode": "index",
            "query": req.query,
            "results": results,
        }

    raise HTTPException(status_code=400, detail="mode must be 'vector' or 'index'")


@app.get("/api/media/tasks/{task_id}")
async def query_media_task(task_id: str, wait: bool = False) -> dict[str, Any]:
    await runtime.ensure()
    if not runtime.agent:
        raise HTTPException(status_code=500, detail="agent not ready")
    output = await runtime.agent.tools.execute(
        "media_query_task", {"task_id": task_id, "wait": wait}
    )
    try:
        return json.loads(output)
    except Exception:
        return {"raw": output}


def main() -> None:
    host = os.getenv("NANOBOT_API_HOST", "127.0.0.1")
    port = int(os.getenv("NANOBOT_API_PORT", "8000"))
    uvicorn.run("nanobot.api.app:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    main()
