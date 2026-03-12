"use client";

import {
  Button,
  Card,
  Col,
  Divider,
  Input,
  Layout,
  List,
  Segmented,
  Row,
  Space,
  Tag,
  Tooltip,
  Typography,
  Upload,
  message,
} from "antd";
import type { UploadFile, UploadProps } from "antd";
import type { ChangeEvent, KeyboardEvent } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { useEffect, useRef, useState } from "react";
import {
  clearChatHistory,
  getConfig,
  getMcpConfig,
  getSkill,
  getChatHistory,
  getSystemInfo,
  queryDocuments,
  listDocuments,
  listFiles,
  listMcpServers,
  listSkills,
  readFile,
  sendChat,
  updateMcpConfig,
  importDocument,
  updateSkill,
  updateConfig,
  uploadFile,
  writeFile,
} from "../lib/api";

const { Sider, Content } = Layout;
const { Paragraph, Text, Title } = Typography;

type ChatMessage = { role: "user" | "assistant"; content: string };
type ChatTrace = { kind: string; emoji: string; title: string; content: string };
type UIChatMessage = ChatMessage & { traces?: ChatTrace[]; timestamp?: string };
type SkillItem = { name: string; path: string; source: string };
type MCPItem = { name: string; type: string; url?: string; command?: string };
type NavKey = "chat" | "config" | "skills" | "files" | "docs";

const NAV_ITEMS: Array<{ key: NavKey; icon: string; label: string }> = [
  { key: "chat", icon: "💬", label: "对话" },
  { key: "config", icon: "⚙️", label: "API 配置" },
  { key: "skills", icon: "🧩", label: "Skills / MCP" },
  { key: "files", icon: "📁", label: "本地文件" },
  { key: "docs", icon: "📚", label: "文档库" },
];

export default function HomePage() {
  const [nav, setNav] = useState<NavKey>("chat");
  const [sidebarPinned, setSidebarPinned] = useState(false);
  const [sidebarHover, setSidebarHover] = useState(false);
  const [info, setInfo] = useState<{
    workspace: string;
    model: string;
    provider: string;
    education_enabled: boolean;
  } | null>(null);

  // Chat
  const [messages, setMessages] = useState<UIChatMessage[]>([]);
  const [chatInput, setChatInput] = useState("");
  const [sessionKey, setSessionKey] = useState("web:console");
  const [busy, setBusy] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);

  // Config
  const [configText, setConfigText] = useState("{}");

  // Skills
  const [skills, setSkills] = useState<SkillItem[]>([]);
  const [mcpServers, setMcpServers] = useState<MCPItem[]>([]);
  const [selectedSkill, setSelectedSkill] = useState<SkillItem | null>(null);
  const [skillContent, setSkillContent] = useState("");
  const [mcpConfigText, setMcpConfigText] = useState("{}");

  // Files
  const [filePath, setFilePath] = useState("notes/lesson.md");
  const [fileContent, setFileContent] = useState("");
  const [files, setFiles] = useState<Array<{ name: string; path: string; is_dir: boolean }>>([]);
  const [fileList, setFileList] = useState<UploadFile[]>([]);

  // Docs
  const [docsRaw, setDocsRaw] = useState("{}");
  const [docsQueryMode, setDocsQueryMode] = useState<"vector" | "index">("vector");
  const [docsQuery, setDocsQuery] = useState("");
  const [docsResults, setDocsResults] = useState<Array<Record<string, unknown>>>([]);

  useEffect(() => {
    void (async () => {
      try {
        const [sys, sk, mcp, cfg, fl, docs, hist] = await Promise.all([
          getSystemInfo(),
          listSkills(),
          listMcpServers(),
          getConfig(),
          listFiles("."),
          listDocuments(),
          getChatHistory(sessionKey),
        ]);
        setInfo(sys);
        setSkills(sk.skills || []);
        setMcpServers(mcp.servers || []);
        const mcpCfg = await getMcpConfig();
        setMcpConfigText(JSON.stringify(mcpCfg.servers || {}, null, 2));
        setConfigText(JSON.stringify(cfg, null, 2));
        setFiles(fl.entries || []);
        setDocsRaw(JSON.stringify(docs, null, 2));
        setMessages(hist.messages || []);
      } catch (err) {
        void message.error(String(err));
      }
    })();
  }, []);

  useEffect(() => {
    void (async () => {
      try {
        const hist = await getChatHistory(sessionKey);
        setMessages(hist.messages || []);
      } catch {
        // keep current UI when history fetch fails
      }
    })();
  }, [sessionKey]);

  // Auto-scroll chat to bottom
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function onSendChat() {
    const text = chatInput.trim();
    if (!text) return;
    const next: UIChatMessage[] = [...messages, { role: "user", content: text }];
    setMessages(next);
    setChatInput("");
    setBusy(true);
    try {
      const out = await sendChat(text, sessionKey);
      setMessages([
        ...next,
        {
          role: "assistant",
          content: out.response || "",
          traces: out.trace || [],
        },
      ]);
    } catch (err) {
      void message.error(String(err));
      setMessages([...next, { role: "assistant", content: "⚠️ " + String(err) }]);
    } finally {
      setBusy(false);
    }
  }

  async function onClearChat() {
    const ok = window.confirm("确认清空当前会话历史吗？该操作会删除当前 Session 的已保存对话。");
    if (!ok) return;
    setBusy(true);
    try {
      await clearChatHistory(sessionKey);
      setMessages([]);
      void message.success("当前会话已清空");
    } catch (err) {
      void message.error(String(err));
    } finally {
      setBusy(false);
    }
  }

  function onChatKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      void onSendChat();
    }
  }

  async function onSaveConfig() {
    setBusy(true);
    try {
      const data = JSON.parse(configText) as Record<string, unknown>;
      await updateConfig(data);
      void message.success("配置已保存并重新加载");
    } catch (err) {
      void message.error(String(err));
    } finally {
      setBusy(false);
    }
  }

  async function onLoadFile() {
    setBusy(true);
    try {
      const out = await readFile(filePath);
      setFileContent(out.content || "");
    } catch (err) {
      void message.error(String(err));
    } finally {
      setBusy(false);
    }
  }

  async function onSaveFile() {
    setBusy(true);
    try {
      await writeFile(filePath, fileContent);
      void message.success("文件已保存");
      const fl = await listFiles(".");
      setFiles(fl.entries || []);
    } catch (err) {
      void message.error(String(err));
    } finally {
      setBusy(false);
    }
  }

  async function refreshLists() {
    try {
      const [fl, docs] = await Promise.all([listFiles("."), listDocuments()]);
      setFiles(fl.entries || []);
      setDocsRaw(JSON.stringify(docs, null, 2));
    } catch {
      // silently ignore refresh errors
    }
  }

  async function onSelectSkill(item: SkillItem) {
    setBusy(true);
    try {
      const out = await getSkill(item.name);
      setSelectedSkill(item);
      setSkillContent(out.content || "");
    } catch (err) {
      void message.error(String(err));
    } finally {
      setBusy(false);
    }
  }

  async function onSaveSkill() {
    if (!selectedSkill) return;
    setBusy(true);
    try {
      await updateSkill(selectedSkill.name, skillContent, selectedSkill.source);
      const sk = await listSkills();
      setSkills(sk.skills || []);
      void message.success(`已保存 Skill：${selectedSkill.name}`);
    } catch (err) {
      void message.error(String(err));
    } finally {
      setBusy(false);
    }
  }

  async function onSaveMcp() {
    setBusy(true);
    try {
      const parsed = JSON.parse(mcpConfigText) as Record<string, unknown>;
      await updateMcpConfig(parsed);
      const mcp = await listMcpServers();
      setMcpServers(mcp.servers || []);
      void message.success("MCP 配置已保存");
    } catch (err) {
      void message.error(String(err));
    } finally {
      setBusy(false);
    }
  }

  async function onQueryDocuments() {
    setBusy(true);
    try {
      const out = await queryDocuments(docsQuery, docsQueryMode, 6);
      setDocsResults(out.results || []);
    } catch (err) {
      void message.error(String(err));
    } finally {
      setBusy(false);
    }
  }

  const uploadProps: UploadProps = {
    fileList,
    multiple: true,
    beforeUpload: () => false,
    onChange: ({ fileList: fl }) => setFileList(fl),
    onRemove: (f) => setFileList((prev) => prev.filter((x) => x.uid !== f.uid)),
  };

  async function onUploadFiles() {
    if (!fileList.length) return;
    setBusy(true);
    try {
      const uploads = await Promise.all(
        fileList.map((f) => {
          if (!f.originFileObj) return Promise.resolve();
          return uploadFile(f.originFileObj as File);
        })
      );

      const uploadedPaths = uploads
        .filter((x): x is { status: string; path: string; size: number } => Boolean(x && x.path))
        .map((x) => x.path);

      const indexed = await Promise.all(
        uploadedPaths.map(async (path) => {
          try {
            await importDocument(path);
            return { path, ok: true as const };
          } catch (err) {
            return { path, ok: false as const, err: String(err) };
          }
        })
      );

      const successCount = indexed.filter((x) => x.ok).length;
      const failCount = indexed.length - successCount;

      if (failCount === 0) {
        void message.success(`${uploadedPaths.length} 个文件已上传并建立索引`);
      } else {
        void message.warning(`上传完成；索引成功 ${successCount} 个，失败 ${failCount} 个`);
      }

      setFileList([]);
      await refreshLists();
    } catch (err) {
      void message.error(String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="app-shell">
      {/* Window bar */}
      <div className="window-bar">
        <span className="traffic traffic-close" />
        <span className="traffic traffic-min" />
        <span className="traffic traffic-max" />
        <span className="window-title">Nanobot Edu Console</span>
        {info && (
          <span className="window-tags">
            <Tag color="geekblue" style={{ margin: 0 }}>
              {info.model}
            </Tag>
            <Tag color="green" style={{ margin: 0 }}>
              {info.provider}
            </Tag>
          </span>
        )}
      </div>

      <Layout style={{ flex: 1, overflow: "hidden" }} className="app-layout">
        <div
          className="sidebar-hover-zone"
          onMouseEnter={() => setSidebarHover(true)}
          onMouseLeave={() => setSidebarHover(false)}
        />
        {/* Sidebar */}
        <Sider
          width={200}
          className={`app-sider ${sidebarPinned || sidebarHover ? "open" : "closed"}`}
          theme="light"
          onMouseEnter={() => setSidebarHover(true)}
          onMouseLeave={() => setSidebarHover(false)}
        >
          <nav className="sidebar-nav">
            {NAV_ITEMS.map((item) => (
              <Tooltip key={item.key} title="" placement="right">
                <button
                  className={`nav-item${nav === item.key ? " active" : ""}`}
                  onClick={() => setNav(item.key)}
                >
                  <span className="nav-icon">{item.icon}</span>
                  <span className="nav-label">{item.label}</span>
                </button>
              </Tooltip>
            ))}
          </nav>
          {info && (
            <div className="sidebar-footer">
              <Text type="secondary" style={{ fontSize: 11 }}>
                {info.workspace.split(/[\\/]/).pop()}
              </Text>
              <Button
                size="small"
                style={{ marginTop: 8 }}
                onClick={() => setSidebarPinned((x) => !x)}
              >
                {sidebarPinned ? "取消固定" : "固定面板"}
              </Button>
            </div>
          )}
        </Sider>

        {/* Main content */}
        <Content className="main-content">
          {nav === "chat" && (
            <div className="chat-shell">
              <div className="chat-header">
                <Input
                  size="small"
                  value={sessionKey}
                  onChange={(e: ChangeEvent<HTMLInputElement>) => setSessionKey(e.target.value)}
                  addonBefore="Session"
                  style={{ width: 280 }}
                />
                <Button
                  size="small"
                  onClick={() => void onClearChat()}
                  style={{ marginLeft: 8 }}
                >
                  清空
                </Button>
              </div>
              <div className="chat-messages">
                {messages.length === 0 && (
                  <div className="chat-empty">
                    <Text type="secondary">输入教学需求，例如：生成七年级一次函数教案</Text>
                  </div>
                )}
                {messages.map((msg, idx) => (
                  <div
                    key={idx}
                    className={`bubble-row ${msg.role === "user" ? "bubble-row-user" : "bubble-row-assistant"}`}
                  >
                    <div className={`bubble ${msg.role === "user" ? "bubble-user" : "bubble-assistant"}`}>
                      {msg.role === "assistant" ? (
                        <>
                          {!!msg.content && (
                            <div className="markdown-body">
                              <ReactMarkdown remarkPlugins={[remarkGfm]}>{msg.content}</ReactMarkdown>
                            </div>
                          )}
                          {!!msg.traces?.length && (
                            <div className="trace-panel">
                              {msg.traces.map((tr, tIdx) => (
                                <details key={`${idx}-trace-${tIdx}`} className="trace-details">
                                  <summary>{tr.emoji} {tr.title}</summary>
                                  <pre>{tr.content}</pre>
                                </details>
                              ))}
                            </div>
                          )}
                        </>
                      ) : (
                        <span style={{ whiteSpace: "pre-wrap" }}>{msg.content}</span>
                      )}
                    </div>
                  </div>
                ))}
                {busy && (
                  <div className="bubble-row bubble-row-assistant">
                    <div className="bubble bubble-assistant bubble-typing">
                      <span className="dot" /><span className="dot" /><span className="dot" />
                    </div>
                  </div>
                )}
                <div ref={bottomRef} />
              </div>
              <div className="chat-input-area">
                <Input.TextArea
                  rows={3}
                  value={chatInput}
                  onChange={(e: ChangeEvent<HTMLTextAreaElement>) => setChatInput(e.target.value)}
                  onKeyDown={onChatKeyDown}
                  placeholder="输入消息… Enter 发送，Shift+Enter 换行"
                  disabled={busy}
                />
                <Button
                  type="primary"
                  loading={busy}
                  onClick={() => void onSendChat()}
                  style={{ marginTop: 8, width: "100%" }}
                >
                  发送
                </Button>
              </div>
            </div>
          )}

          {nav === "config" && (
            <div className="page-section">
              <Title level={4}>API 配置</Title>
              <Paragraph type="secondary">
                编辑并保存完整配置（含 API、Skills、MCP、Education）。
              </Paragraph>
              <Input.TextArea
                rows={20}
                value={configText}
                onChange={(e: ChangeEvent<HTMLTextAreaElement>) => setConfigText(e.target.value)}
              />
              <Button
                type="primary"
                loading={busy}
                onClick={() => void onSaveConfig()}
                style={{ marginTop: 8 }}
              >
                保存配置
              </Button>
            </div>
          )}

          {nav === "skills" && (
            <div className="page-section">
              <Title level={4}>Skills / MCP</Title>
              <Row gutter={[16, 16]}>
                <Col xs={24} md={8}>
                  <Card title="Skills" size="small">
                    <List
                      size="small"
                      dataSource={skills}
                      renderItem={(item: SkillItem) => (
                        <List.Item
                          onClick={() => void onSelectSkill(item)}
                          style={{ cursor: "pointer" }}
                        >
                          <Space direction="vertical" size={0}>
                            <Text strong>{item.name}</Text>
                            <Text type="secondary">{item.source}</Text>
                          </Space>
                        </List.Item>
                      )}
                    />
                  </Card>
                </Col>
                <Col xs={24} md={16}>
                  <Card title="Skill 编辑器" size="small">
                    {!selectedSkill ? (
                      <Paragraph type="secondary">从左侧选择一个 Skill 后可查看与修改。</Paragraph>
                    ) : (
                      <Space direction="vertical" style={{ width: "100%" }}>
                        <Text>
                          当前: <Text code>{selectedSkill.name}</Text> ({selectedSkill.source})
                        </Text>
                        {selectedSkill.source === "builtin" && (
                          <Paragraph type="secondary" style={{ marginBottom: 0 }}>
                            内置 Skill 修改后会自动写入 workspace 覆盖目录：<code>skills/{selectedSkill.name}/SKILL.md</code>
                          </Paragraph>
                        )}
                        <Input.TextArea
                          rows={14}
                          value={skillContent}
                          onChange={(e: ChangeEvent<HTMLTextAreaElement>) => setSkillContent(e.target.value)}
                        />
                        <Button type="primary" loading={busy} onClick={() => void onSaveSkill()}>
                          保存 Skill
                        </Button>
                      </Space>
                    )}
                  </Card>
                </Col>
              </Row>

              <Divider />

              <Row gutter={[16, 16]}>
                <Col xs={24}>
                  <Card title="MCP Servers" size="small">
                    {mcpServers.length === 0 ? (
                      <Paragraph type="secondary">
                        当前没有 MCP 服务器。可在下方 JSON 中添加并保存。
                      </Paragraph>
                    ) : (
                      <List
                        size="small"
                        dataSource={mcpServers}
                        renderItem={(item: MCPItem) => (
                          <List.Item>
                            <Space direction="vertical" size={0}>
                              <Text strong>{item.name}</Text>
                              <Text type="secondary">{item.type}</Text>
                              {!!item.url && <Text code>{item.url}</Text>}
                              {!!item.command && <Text code>{item.command}</Text>}
                            </Space>
                          </List.Item>
                        )}
                      />
                    )}

                    <Divider style={{ margin: "12px 0" }} />
                    <Paragraph type="secondary">MCP JSON 配置（保存后会重载 API 配置）。</Paragraph>
                    <Input.TextArea
                      rows={10}
                      value={mcpConfigText}
                      onChange={(e: ChangeEvent<HTMLTextAreaElement>) => setMcpConfigText(e.target.value)}
                    />
                    <Button type="primary" style={{ marginTop: 8 }} onClick={() => void onSaveMcp()}>
                      保存 MCP 配置
                    </Button>
                  </Card>
                </Col>
              </Row>
            </div>
          )}

          {nav === "files" && (
            <div className="page-section">
              <Title level={4}>本地文件</Title>
              <Row gutter={[16, 16]}>
                <Col xs={24} md={8}>
                  <Card
                    title="Workspace"
                    size="small"
                    extra={
                      <Button size="small" onClick={() => void refreshLists()}>
                        刷新
                      </Button>
                    }
                  >
                    <List
                      size="small"
                      dataSource={files}
                      renderItem={(item: { name: string; path: string; is_dir: boolean }) => (
                        <List.Item
                          onClick={() => setFilePath(item.path)}
                          style={{ cursor: "pointer" }}
                        >
                          <Text>{item.is_dir ? `📁 ${item.name}` : `📄 ${item.name}`}</Text>
                        </List.Item>
                      )}
                    />
                  </Card>
                  <Card title="上传文件" size="small" style={{ marginTop: 12 }}>
                    <Space direction="vertical" style={{ width: "100%" }}>
                      <Upload {...uploadProps}>
                        <Button>选择文件</Button>
                      </Upload>
                      <Button
                        type="primary"
                        loading={busy}
                        disabled={!fileList.length}
                        onClick={() => void onUploadFiles()}
                        block
                      >
                        上传到 documents/uploads
                      </Button>
                    </Space>
                  </Card>
                </Col>
                <Col xs={24} md={16}>
                  <Card title="文件编辑" size="small">
                    <Space direction="vertical" style={{ width: "100%" }}>
                      <Input
                        value={filePath}
                        onChange={(e: ChangeEvent<HTMLInputElement>) =>
                          setFilePath(e.target.value)
                        }
                      />
                      <Space>
                        <Button onClick={() => void onLoadFile()} loading={busy}>
                          读取
                        </Button>
                        <Button
                          type="primary"
                          onClick={() => void onSaveFile()}
                          loading={busy}
                        >
                          保存
                        </Button>
                      </Space>
                      <Input.TextArea
                        rows={16}
                        value={fileContent}
                        onChange={(e: ChangeEvent<HTMLTextAreaElement>) =>
                          setFileContent(e.target.value)
                        }
                      />
                    </Space>
                  </Card>
                </Col>
              </Row>
            </div>
          )}

          {nav === "docs" && (
            <div className="page-section">
              <Title level={4}>文档库</Title>
              <Paragraph type="secondary">
                支持向量检索与索引检索；可直接查看命中的文档内容。
              </Paragraph>

              <Space wrap style={{ marginBottom: 12 }}>
                <Segmented
                  options={[
                    { label: "向量检索", value: "vector" },
                    { label: "索引检索", value: "index" },
                  ]}
                  value={docsQueryMode}
                  onChange={(val) => setDocsQueryMode(val as "vector" | "index")}
                />
                <Input
                  value={docsQuery}
                  onChange={(e: ChangeEvent<HTMLInputElement>) => setDocsQuery(e.target.value)}
                  placeholder="输入关键词或问题"
                  style={{ width: 320 }}
                />
                <Button type="primary" loading={busy} onClick={() => void onQueryDocuments()}>
                  查询
                </Button>
              </Space>

              <Row gutter={[16, 16]}>
                <Col xs={24} lg={10}>
                  <Card title="已导入文档索引" size="small">
                    <Input.TextArea rows={20} value={docsRaw} readOnly />
                  </Card>
                </Col>
                <Col xs={24} lg={14}>
                  <Card title="检索结果" size="small">
                    {docsResults.length === 0 ? (
                      <Paragraph type="secondary">暂无结果，先输入查询条件后点击“查询”。</Paragraph>
                    ) : (
                      <List
                        dataSource={docsResults}
                        renderItem={(item) => (
                          <List.Item>
                            <Space direction="vertical" style={{ width: "100%" }}>
                              <Text strong>{String(item.source_path || item.doc_id || "unknown")}</Text>
                              {item.score !== undefined && <Text type="secondary">score: {String(item.score)}</Text>}
                              <Input.TextArea
                                rows={6}
                                readOnly
                                value={String(item.text || item.content || item.full_content || "")}
                              />
                            </Space>
                          </List.Item>
                        )}
                      />
                    )}
                  </Card>
                </Col>
              </Row>
            </div>
          )}
        </Content>
      </Layout>
    </div>
  );
}
