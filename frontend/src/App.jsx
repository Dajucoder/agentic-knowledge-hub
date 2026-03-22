import { startTransition, useDeferredValue, useEffect, useState } from "react";
import {
  Alert,
  Avatar,
  Badge,
  Button,
  Card,
  Col,
  ConfigProvider,
  Empty,
  FloatButton,
  Input,
  Layout,
  List,
  Progress,
  Row,
  Select,
  Space,
  Statistic,
  Tabs,
  Tag,
  Timeline,
  Tooltip,
  Typography,
  Upload,
  message
} from "antd";
import {
  AppstoreAddOutlined,
  ArrowUpOutlined,
  AuditOutlined,
  BranchesOutlined,
  CloudUploadOutlined,
  DatabaseOutlined,
  FileSearchOutlined,
  FolderOpenOutlined,
  MessageOutlined,
  RadarChartOutlined,
  ReloadOutlined,
  RobotOutlined,
  SearchOutlined,
  SendOutlined,
  StarFilled,
  ThunderboltOutlined
} from "@ant-design/icons";
import {
  askQuestion,
  bootstrapSamples,
  createSession,
  deleteDocument,
  deleteSession,
  getAgents,
  getDocumentChunks,
  getOverview,
  getPolicyOverview,
  getSession,
  listDocuments,
  listSessions,
  reindexDocument,
  searchKnowledge,
  submitChatFeedback,
  uploadDocument
} from "./api";

const { Header, Content } = Layout;
const { Title, Paragraph, Text } = Typography;
const { TextArea } = Input;

const defaultMessages = [
  {
    role: "assistant",
    content:
      "你好，我是企业知识中台的多智能体知识助手。你可以直接提问制度流程、产品资料、运营分析，也可以先检索知识片段再发起问答。"
  }
];

const scopeOptions = [
  { label: "公共域", value: "public" },
  { label: "财务域", value: "finance" },
  { label: "人事域", value: "hr" },
  { label: "运营域", value: "ops" }
];

const agentOrder = [
  "supervisor_agent",
  "understand_agent",
  "decompose_agent",
  "retrieve_agent",
  "rerank_agent",
  "answer_agent",
  "validate_agent",
  "follow_up_agent"
];

function formatScore(score) {
  return Number(score || 0).toFixed(2);
}

export default function App() {
  const [userId] = useState("demo-user");
  const [permissionScope, setPermissionScope] = useState("public");
  const [overview, setOverview] = useState(null);
  const [agents, setAgents] = useState([]);
  const [policy, setPolicy] = useState({ route_stats: [], feedback_count: 0 });
  const [documents, setDocuments] = useState([]);
  const [sessions, setSessions] = useState([]);
  const [sessionId, setSessionId] = useState("");
  const [messages, setMessages] = useState(defaultMessages);
  const [question, setQuestion] = useState("");
  const [lastQuestion, setLastQuestion] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState([]);
  const [activeDoc, setActiveDoc] = useState(null);
  const [docChunks, setDocChunks] = useState([]);
  const [activeResult, setActiveResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [seeding, setSeeding] = useState(false);
  const [searching, setSearching] = useState(false);
  const [feedbacking, setFeedbacking] = useState(false);
  const [error, setError] = useState("");

  const deferredMessages = useDeferredValue(messages);
  const deferredSearchResults = useDeferredValue(searchResults);

  useEffect(() => {
    initialize();
  }, []);

  async function initialize() {
    setError("");
    try {
      const [overviewData, documentsData] = await Promise.all([
        refreshOverview(),
        refreshDocuments(),
        refreshSessions(),
        refreshAgents(),
        refreshPolicy()
      ]);
      if ((overviewData?.knowledge?.total_documents ?? documentsData?.length ?? 0) === 0) {
        await bootstrapSamples();
        await Promise.all([refreshOverview(), refreshDocuments()]);
      }
      const session = await createSession(userId, permissionScope, "默认演示会话");
      setSessionId(session.session_id);
      setMessages(defaultMessages);
      await refreshSessions();
    } catch (err) {
      setError(err.message);
    }
  }

  async function refreshOverview() {
    const data = await getOverview(userId);
    startTransition(() => setOverview(data));
    return data;
  }

  async function refreshAgents() {
    const data = await getAgents();
    startTransition(() => setAgents(data));
  }

  async function refreshPolicy() {
    const data = await getPolicyOverview();
    startTransition(() => setPolicy(data));
  }

  async function refreshDocuments() {
    const data = await listDocuments();
    startTransition(() => setDocuments(data));
    return data;
  }

  async function refreshSessions() {
    const data = await listSessions(userId);
    startTransition(() => setSessions(data));
  }

  async function openSession(targetSessionId) {
    setError("");
    try {
      const session = await getSession(targetSessionId);
      setSessionId(session.session_id);
      setMessages(session.messages.length ? session.messages : defaultMessages);
      setPermissionScope(session.permission_scope || "public");
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleCreateSession() {
    setError("");
    try {
      const session = await createSession(userId, permissionScope);
      setSessionId(session.session_id);
      setMessages(defaultMessages);
      setActiveResult(null);
      setLastQuestion("");
      await Promise.all([refreshSessions(), refreshOverview()]);
      message.success("已创建新会话");
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleAsk(nextQuestion = question) {
    if (!nextQuestion.trim() || !sessionId) return;
    const currentQuestion = nextQuestion.trim();
    setLoading(true);
    setError("");
    setLastQuestion(currentQuestion);
    setMessages((prev) => [...prev, { role: "user", content: currentQuestion }]);
    setQuestion("");
    try {
      const result = await askQuestion({
        session_id: sessionId,
        user_id: userId,
        question: currentQuestion,
        permission_scope: permissionScope
      });
      setActiveResult(result);
      setMessages((prev) => [...prev, { role: "assistant", content: result.answer }]);
      await Promise.all([refreshSessions(), refreshOverview(), refreshPolicy()]);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleFeedback(score) {
    if (!activeResult || !lastQuestion || !sessionId) return;
    setFeedbacking(true);
    setError("");
    try {
      await submitChatFeedback({
        session_id: sessionId,
        question: lastQuestion,
        answer: activeResult.answer,
        route: activeResult.route,
        score,
        comment: score >= 4 ? "用户正向反馈" : "用户建议优化"
      });
      await refreshPolicy();
      message.success(score >= 4 ? "已记录正向反馈" : "已记录改进反馈");
    } catch (err) {
      setError(err.message);
    } finally {
      setFeedbacking(false);
    }
  }

  async function handleBootstrapSamples() {
    setSeeding(true);
    setError("");
    try {
      await bootstrapSamples();
      await Promise.all([refreshDocuments(), refreshOverview()]);
      message.success("样例知识已导入");
    } catch (err) {
      setError(err.message);
    } finally {
      setSeeding(false);
    }
  }

  async function handleUploadFile(file) {
    setUploading(true);
    setError("");
    try {
      await uploadDocument(file, permissionScope);
      await Promise.all([refreshDocuments(), refreshOverview()]);
      message.success(`${file.name} 已上传并建立索引`);
    } catch (err) {
      setError(err.message);
      throw err;
    } finally {
      setUploading(false);
    }
  }

  async function handleOpenDocument(document) {
    setActiveDoc(document);
    setError("");
    try {
      const chunks = await getDocumentChunks(document.document_id);
      setDocChunks(chunks);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDeleteDocument(documentId) {
    setError("");
    try {
      await deleteDocument(documentId);
      if (activeDoc?.document_id === documentId) {
        setActiveDoc(null);
        setDocChunks([]);
      }
      await Promise.all([refreshDocuments(), refreshOverview()]);
      message.success("文档已删除");
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleReindexDocument(documentId) {
    setError("");
    try {
      const updated = await reindexDocument(documentId);
      await Promise.all([refreshDocuments(), refreshOverview()]);
      await handleOpenDocument(updated);
      message.success("文档已重建索引");
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDeleteSession(sessionToDelete) {
    setError("");
    try {
      await deleteSession(sessionToDelete);
      if (sessionId === sessionToDelete) {
        const newSession = await createSession(userId, permissionScope, "新会话");
        setSessionId(newSession.session_id);
        setMessages(defaultMessages);
        setActiveResult(null);
      }
      await Promise.all([refreshSessions(), refreshOverview()]);
      message.success("会话已删除");
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleSearchKnowledge() {
    if (!searchQuery.trim()) return;
    setSearching(true);
    setError("");
    try {
      const results = await searchKnowledge({
        query: searchQuery,
        permission_scope: permissionScope,
        top_k: 8
      });
      setSearchResults(results);
    } catch (err) {
      setError(err.message);
    } finally {
      setSearching(false);
    }
  }

  const heroMetrics = [
    {
      title: "知识文档",
      value: overview?.knowledge.total_documents ?? 0,
      prefix: <DatabaseOutlined />
    },
    {
      title: "知识片段",
      value: overview?.knowledge.total_chunks ?? 0,
      prefix: <FileSearchOutlined />
    },
    {
      title: "多 Agent",
      value: agents.length,
      prefix: <BranchesOutlined />
    },
    {
      title: "反馈样本",
      value: policy?.feedback_count ?? 0,
      prefix: <RadarChartOutlined />
    }
  ];

  const topologyAgents = agentOrder
    .map((key) => agents.find((item) => item.key === key))
    .filter(Boolean);
  const scopeStats = Object.entries(overview?.knowledge?.scopes || {});
  const sourceStats = Object.entries(overview?.knowledge?.source_types || {});
  const indexedFiles = overview?.knowledge?.indexed_files || [];
  const leadingPolicy = policy?.route_stats?.[0] || null;

  const uploadProps = {
    showUploadList: false,
    accept: ".pdf,.txt,.md,.csv,.png,.jpg,.jpeg",
    customRequest: async ({ file, onSuccess, onError }) => {
      try {
        await handleUploadFile(file);
        onSuccess?.("ok");
      } catch (err) {
        onError?.(err);
      }
    }
  };

  return (
    <ConfigProvider
      theme={{
        token: {
          colorPrimary: "#135847",
          colorInfo: "#135847",
          colorSuccess: "#0e9f6e",
          colorWarning: "#f59e0b",
          colorError: "#d14343",
          borderRadius: 22,
          fontFamily: "'Noto Sans SC', 'PingFang SC', sans-serif"
        }
      }}
    >
      <Layout className="app-shell">
        <div className="mesh mesh-one" />
        <div className="mesh mesh-two" />
        <Header className="hero-header">
          <Card bordered={false} className="hero-card">
            <Row gutter={[24, 24]} align="middle">
              <Col xs={24} xl={14}>
                <Space direction="vertical" size={16}>
                  <Badge count="Supervisor + LangGraph + Feedback RL" color="#102f2b" />
                  <Title level={1} className="hero-title">
                    企业知识中台问答系统
                  </Title>
                  <Paragraph className="hero-copy">
                    面向制度文档、产品资料、运营报表和图文说明，构建多智能体、多模态、
                    混合检索和反馈强化一体化的企业知识工作台。
                  </Paragraph>
                  <Space wrap>
                    <Select
                      value={permissionScope}
                      onChange={setPermissionScope}
                      options={scopeOptions}
                      className="scope-select"
                    />
                    <Button type="primary" icon={<AppstoreAddOutlined />} onClick={handleCreateSession}>
                      新建会话
                    </Button>
                    <Button icon={<ArrowUpOutlined />} onClick={handleBootstrapSamples} loading={seeding}>
                      导入样例知识
                    </Button>
                    <Upload {...uploadProps}>
                      <Button icon={<CloudUploadOutlined />} loading={uploading}>
                        上传知识文档
                      </Button>
                    </Upload>
                  </Space>
                </Space>
              </Col>
              <Col xs={24} xl={10}>
                <Row gutter={[16, 16]}>
                  {heroMetrics.map((item) => (
                    <Col span={12} key={item.title}>
                      <Card bordered={false} className="metric-card">
                        <Statistic title={item.title} value={item.value} prefix={item.prefix} />
                      </Card>
                    </Col>
                  ))}
                </Row>
              </Col>
            </Row>
          </Card>
        </Header>

        <Content className="main-content">
          {error ? (
            <Alert
              className="top-alert"
              type="error"
              showIcon
              message="系统提示"
              description={error}
            />
          ) : null}

          <Row gutter={[22, 22]} className="insight-row">
            <Col xs={24} xl={14}>
              <Card bordered={false} className="glass-card topology-card">
                <div className="section-head">
                  <div>
                    <Text type="secondary">Workflow Topology</Text>
                    <Title level={3}>总控驱动的多 Agent 执行图</Title>
                  </div>
                  <Space wrap>
                    <Tag color="green">Supervisor Orchestrated</Tag>
                    <Tag color="blue">{topologyAgents.length} Nodes</Tag>
                  </Space>
                </div>
                <Paragraph className="compact-copy">
                  当前链路会先由总控 Agent 综合用户问题、历史上下文和反馈策略，再决定是否拆解、是否重排，以及最终执行路径。
                </Paragraph>
                <div className="topology-flow">
                  {topologyAgents.map((agent, index) => (
                    <div key={agent.key} className="topology-step">
                      <div className={`topology-node ${agent.key === "supervisor_agent" ? "is-supervisor" : ""}`}>
                        <span className="topology-index">{index + 1}</span>
                        <strong>{agent.name}</strong>
                        <small>{agent.outputs.join(" / ")}</small>
                      </div>
                      {index < topologyAgents.length - 1 ? <div className="topology-arrow">→</div> : null}
                    </div>
                  ))}
                </div>
                <div className="topology-legend">
                  <div className="legend-card">
                    <Text type="secondary">当前最优策略</Text>
                    <Text strong>{leadingPolicy ? leadingPolicy.route : "等待反馈形成偏好"}</Text>
                  </div>
                  <div className="legend-card">
                    <Text type="secondary">最近问答路径</Text>
                    <Text strong>{activeResult?.route || "尚未执行"}</Text>
                  </div>
                </div>
              </Card>
            </Col>

            <Col xs={24} xl={10}>
              <Card bordered={false} className="glass-card insight-card">
                <div className="section-head">
                  <div>
                    <Text type="secondary">Knowledge Portrait</Text>
                    <Title level={3}>知识画像与权限分布</Title>
                  </div>
                  <Tag color="gold">{indexedFiles.length} indexed files</Tag>
                </div>
                <div className="dual-metrics">
                  <div>
                    <Text strong>权限域分布</Text>
                    <div className="bar-list">
                      {scopeStats.length ? (
                        scopeStats.map(([name, value]) => (
                          <div key={name} className="bar-row">
                            <div className="bar-meta">
                              <span>{name}</span>
                              <strong>{value}</strong>
                            </div>
                            <div className="bar-track">
                              <div
                                className="bar-fill emerald"
                                style={{
                                  width: `${Math.max(
                                    12,
                                    (Number(value) / Math.max(...scopeStats.map(([, count]) => Number(count)), 1)) * 100
                                  )}%`
                                }}
                              />
                            </div>
                          </div>
                        ))
                      ) : (
                        <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="暂无权限域统计" />
                      )}
                    </div>
                  </div>
                  <div>
                    <Text strong>文档类型分布</Text>
                    <div className="bar-list">
                      {sourceStats.length ? (
                        sourceStats.map(([name, value]) => (
                          <div key={name} className="bar-row">
                            <div className="bar-meta">
                              <span>{name}</span>
                              <strong>{value}</strong>
                            </div>
                            <div className="bar-track">
                              <div
                                className="bar-fill amber"
                                style={{
                                  width: `${Math.max(
                                    12,
                                    (Number(value) / Math.max(...sourceStats.map(([, count]) => Number(count)), 1)) * 100
                                  )}%`
                                }}
                              />
                            </div>
                          </div>
                        ))
                      ) : (
                        <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="暂无类型统计" />
                      )}
                    </div>
                  </div>
                </div>
                <div className="file-cloud">
                  {indexedFiles.length ? (
                    indexedFiles.map((file) => (
                      <Tag key={file} className="file-tag">
                        {file}
                      </Tag>
                    ))
                  ) : (
                    <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="暂无已索引文件" />
                  )}
                </div>
              </Card>
            </Col>
          </Row>

          <Row gutter={[22, 22]}>
            <Col xs={24} xl={6}>
              <Space direction="vertical" size={22} className="column-stack">
                <Card bordered={false} className="glass-card">
                  <Space direction="vertical" size={16} className="full-width">
                    <div className="section-head">
                      <div>
                        <Text type="secondary">会话总览</Text>
                        <Title level={4}>最近会话</Title>
                      </div>
                      <Tag color="green">{sessions.length} sessions</Tag>
                    </div>
                    <List
                      dataSource={sessions}
                      locale={{ emptyText: <Empty description="暂无会话" image={Empty.PRESENTED_IMAGE_SIMPLE} /> }}
                      renderItem={(session) => (
                        <List.Item
                          className="session-item"
                          actions={[
                            <Button key="open" type="link" onClick={() => openSession(session.session_id)}>
                              打开
                            </Button>,
                            <Button
                              key="delete"
                              type="link"
                              danger
                              onClick={() => handleDeleteSession(session.session_id)}
                            >
                              删除
                            </Button>
                          ]}
                        >
                          <List.Item.Meta
                            avatar={<Avatar icon={<MessageOutlined />} className="avatar-glow" />}
                            title={session.title}
                            description={`${session.permission_scope} · ${session.message_count} 条消息`}
                          />
                        </List.Item>
                      )}
                    />
                  </Space>
                </Card>

                <Card bordered={false} className="glass-card">
                  <Space direction="vertical" size={16} className="full-width">
                    <div className="section-head">
                      <div>
                        <Text type="secondary">策略偏好</Text>
                        <Title level={4}>RL 风格反馈优化</Title>
                      </div>
                      <Tag color="blue">{policy?.feedback_count ?? 0} 条反馈</Tag>
                    </div>
                    <Paragraph className="compact-copy">
                      当前不是训练级 RLHF，而是接入了在线反馈奖励统计，供总控 Agent 在路由与策略选择时参考。
                    </Paragraph>
                    {(policy?.route_stats || []).length ? (
                      (policy.route_stats || []).map((item) => (
                        <div key={item.route} className="policy-row">
                          <div className="policy-head">
                            <Text strong>{item.route}</Text>
                            <Text type="secondary">
                              {item.feedback_count} 条 · 平均 {formatScore(item.avg_score)}
                            </Text>
                          </div>
                          <Progress
                            percent={Math.round((item.avg_score / 5) * 100)}
                            strokeColor={{ from: "#144d46", to: "#e7893b" }}
                            showInfo={false}
                          />
                        </div>
                      ))
                    ) : (
                      <Empty description="先进行问答并提交反馈，策略面板会逐渐形成偏好" image={Empty.PRESENTED_IMAGE_SIMPLE} />
                    )}
                  </Space>
                </Card>

                <Card bordered={false} className="glass-card">
                  <Space direction="vertical" size={16} className="full-width">
                    <div className="section-head">
                      <div>
                        <Text type="secondary">推荐问题</Text>
                        <Title level={4}>样例提问</Title>
                      </div>
                    </div>
                    <Space wrap>
                      {(overview?.sample_questions || []).map((item) => (
                        <Button key={item} className="prompt-pill" onClick={() => handleAsk(item)}>
                          {item}
                        </Button>
                      ))}
                    </Space>
                  </Space>
                </Card>
              </Space>
            </Col>

            <Col xs={24} xl={10}>
              <Space direction="vertical" size={22} className="column-stack">
                <Card bordered={false} className="chat-card">
                  <div className="section-head">
                    <div>
                      <Text type="secondary">Knowledge Copilot</Text>
                      <Title level={3}>多智能体问答工作台</Title>
                    </div>
                    <Tag color="purple">Session {sessionId ? sessionId.slice(0, 8) : "init"}</Tag>
                  </div>

                  <div className="message-board">
                    {deferredMessages.map((item, index) => (
                      <div key={`${item.role}-${index}`} className={`message-bubble ${item.role}`}>
                        <div className="message-role">{item.role === "assistant" ? "AI" : "你"}</div>
                        <div className="message-content">{item.content}</div>
                      </div>
                    ))}
                  </div>

                  <div className="composer-card">
                    <TextArea
                      value={question}
                      onChange={(event) => setQuestion(event.target.value)}
                      placeholder="例如：请总结员工报销制度中的审批链路、住宿标准，以及需要注意的异常场景。"
                      autoSize={{ minRows: 4, maxRows: 8 }}
                    />
                    <div className="composer-actions">
                      <Space>
                        <Tag icon={<AuditOutlined />}>权限域 {permissionScope}</Tag>
                        <Tag icon={<ThunderboltOutlined />}>Qwen + LangGraph</Tag>
                      </Space>
                      <Button
                        type="primary"
                        icon={<SendOutlined />}
                        loading={loading}
                        disabled={!question.trim()}
                        onClick={() => handleAsk()}
                      >
                        发起问答
                      </Button>
                    </div>
                  </div>
                </Card>

                <Card bordered={false} className="glass-card">
                  <Tabs
                    defaultActiveKey="trace"
                    items={[
                      {
                        key: "trace",
                        label: "答案溯源",
                        children: activeResult ? (
                          <Space direction="vertical" size={18} className="full-width">
                            <Space wrap>
                              <Tag color="green">route {activeResult.route}</Tag>
                              <Tag color="blue">confidence {formatScore(activeResult.confidence)}</Tag>
                              <Tag color="gold">history {activeResult.used_history}</Tag>
                              <Tag color={activeResult.cache_hit ? "purple" : "default"}>
                                cache {activeResult.cache_hit ? "hit" : "miss"}
                              </Tag>
                            </Space>
                            {activeResult.warning ? (
                              <Alert type="warning" showIcon message={activeResult.warning} />
                            ) : null}
                            <div className="feedback-strip">
                              <Text strong>这次回答质量如何？</Text>
                              <Space>
                                <Button loading={feedbacking} onClick={() => handleFeedback(5)}>
                                  <StarFilled /> 很好
                                </Button>
                                <Button loading={feedbacking} onClick={() => handleFeedback(2)}>
                                  需要优化
                                </Button>
                              </Space>
                            </div>
                            <List
                              dataSource={activeResult.citations || []}
                              locale={{
                                emptyText: <Empty description="暂无引用片段" image={Empty.PRESENTED_IMAGE_SIMPLE} />
                              }}
                              renderItem={(citation) => (
                                <List.Item className="citation-item">
                                  <List.Item.Meta
                                    title={
                                      <Space wrap>
                                        <Text strong>{citation.document_name}</Text>
                                        <Tag>{citation.source_type}</Tag>
                                        <Tag color="cyan">score {formatScore(citation.score)}</Tag>
                                      </Space>
                                    }
                                    description={citation.content}
                                  />
                                </List.Item>
                              )}
                            />
                            <Space wrap>
                              {(activeResult.follow_up_questions || []).map((item) => (
                                <Button key={item} className="prompt-pill" onClick={() => handleAsk(item)}>
                                  {item}
                                </Button>
                              ))}
                            </Space>
                          </Space>
                        ) : (
                          <Empty description="提问后这里会展示引用片段、警告和推荐追问" />
                        )
                      },
                      {
                        key: "agents",
                        label: "Agent Trace",
                        children: activeResult?.agent_trace?.length ? (
                          <Timeline
                            items={activeResult.agent_trace.map((item) => ({
                              color: item.agent === "supervisor_agent" ? "green" : "blue",
                              children: (
                                <div className="trace-node">
                                  <Text strong>{item.label}</Text>
                                  <Paragraph>{item.summary}</Paragraph>
                                </div>
                              )
                            }))}
                          />
                        ) : (
                          <Empty description="发起一次问答后，可看到真实的多 Agent 执行轨迹" />
                        )
                      }
                    ]}
                  />
                </Card>
              </Space>
            </Col>

            <Col xs={24} xl={8}>
              <Card bordered={false} className="glass-card">
                <Tabs
                  defaultActiveKey="knowledge"
                  items={[
                    {
                      key: "knowledge",
                      label: "知识库",
                      children: (
                        <Space direction="vertical" size={16} className="full-width">
                          <div className="section-head">
                            <div>
                              <Text type="secondary">文档管理</Text>
                              <Title level={4}>知识资产</Title>
                            </div>
                            <Tag color="green">{documents.length} docs</Tag>
                          </div>
                          <List
                            dataSource={documents}
                            locale={{
                              emptyText: <Empty description="先上传文档或导入样例知识" image={Empty.PRESENTED_IMAGE_SIMPLE} />
                            }}
                            renderItem={(document) => (
                              <List.Item
                                className="document-item"
                                actions={[
                                  <Tooltip title="预览" key="preview">
                                    <Button
                                      type="text"
                                      icon={<FolderOpenOutlined />}
                                      onClick={() => handleOpenDocument(document)}
                                    />
                                  </Tooltip>,
                                  <Tooltip title="重建索引" key="reindex">
                                    <Button
                                      type="text"
                                      icon={<ReloadOutlined />}
                                      onClick={() => handleReindexDocument(document.document_id)}
                                    />
                                  </Tooltip>,
                                  <Tooltip title="删除" key="delete">
                                    <Button danger type="text" onClick={() => handleDeleteDocument(document.document_id)}>
                                      删除
                                    </Button>
                                  </Tooltip>
                                ]}
                              >
                                <List.Item.Meta
                                  avatar={<Avatar icon={<DatabaseOutlined />} className="avatar-warm" />}
                                  title={
                                    <Space wrap>
                                      <Text strong>{document.filename}</Text>
                                      <Tag>{document.permission_scope}</Tag>
                                      <Tag color="gold">{document.content_type}</Tag>
                                    </Space>
                                  }
                                  description={`${document.chunk_count} chunks · ${document.summary || "暂无摘要"}`}
                                />
                              </List.Item>
                            )}
                          />
                        </Space>
                      )
                    },
                    {
                      key: "preview",
                      label: "文档预览",
                      children: activeDoc ? (
                        <Space direction="vertical" size={16} className="full-width">
                          <Card bordered={false} className="inner-soft-card">
                            <Space direction="vertical" size={8}>
                              <Title level={5}>{activeDoc.filename}</Title>
                              <Space wrap>
                                <Tag>{activeDoc.permission_scope}</Tag>
                                <Tag color="blue">{activeDoc.chunk_count} chunks</Tag>
                              </Space>
                            </Space>
                          </Card>
                          <List
                            dataSource={docChunks.slice(0, 12)}
                            locale={{
                              emptyText: <Empty description="当前文档暂无片段预览" image={Empty.PRESENTED_IMAGE_SIMPLE} />
                            }}
                            renderItem={(chunk) => (
                              <List.Item className="chunk-item">
                                <List.Item.Meta
                                  title={
                                    <Space wrap>
                                      <Text strong>{chunk.source_type}</Text>
                                      <Tag>{chunk.page ? `第 ${chunk.page} 页` : "结构化片段"}</Tag>
                                    </Space>
                                  }
                                  description={chunk.content}
                                />
                              </List.Item>
                            )}
                          />
                        </Space>
                      ) : (
                        <Empty description="先在知识库里点击文档，再来这里查看片段预览" />
                      )
                    },
                    {
                      key: "search",
                      label: "检索实验",
                      children: (
                        <Space direction="vertical" size={16} className="full-width">
                          <Input
                            value={searchQuery}
                            onChange={(event) => setSearchQuery(event.target.value)}
                            placeholder="先直接检索知识库，再决定要不要发起问答"
                            suffix={
                              <Button type="text" icon={<SearchOutlined />} loading={searching} onClick={handleSearchKnowledge} />
                            }
                          />
                          <List
                            dataSource={deferredSearchResults}
                            locale={{
                              emptyText: <Empty description="输入问题后可先观察召回片段" image={Empty.PRESENTED_IMAGE_SIMPLE} />
                            }}
                            renderItem={(result) => (
                              <List.Item className="search-item">
                                <List.Item.Meta
                                  title={
                                    <Space wrap>
                                      <Text strong>{result.document_name}</Text>
                                      <Tag>{result.permission_scope}</Tag>
                                      <Tag color="cyan">{formatScore(result.score)}</Tag>
                                    </Space>
                                  }
                                  description={result.content}
                                />
                              </List.Item>
                            )}
                          />
                        </Space>
                      )
                    },
                    {
                      key: "agents",
                      label: "Agent 架构",
                      children: (
                        <List
                          dataSource={agents}
                          locale={{ emptyText: <Empty description="暂无 Agent 元数据" image={Empty.PRESENTED_IMAGE_SIMPLE} /> }}
                          renderItem={(agent) => (
                            <List.Item className="agent-item">
                              <List.Item.Meta
                                avatar={
                                  <Avatar
                                    icon={agent.key === "supervisor_agent" ? <RobotOutlined /> : <BranchesOutlined />}
                                    className={agent.key === "supervisor_agent" ? "avatar-emerald" : "avatar-glow"}
                                  />
                                }
                                title={
                                  <Space wrap>
                                    <Text strong>{agent.name}</Text>
                                    {agent.key === "supervisor_agent" ? <Tag color="green">总控</Tag> : null}
                                  </Space>
                                }
                                description={
                                  <Space direction="vertical" size={4}>
                                    <Text>{agent.responsibility}</Text>
                                    <Text type="secondary">
                                      输入: {agent.inputs.join(", ")} | 输出: {agent.outputs.join(", ")}
                                    </Text>
                                  </Space>
                                }
                              />
                            </List.Item>
                          )}
                        />
                      )
                    }
                  ]}
                />
              </Card>
            </Col>
          </Row>
        </Content>

        <FloatButton.BackTop visibilityHeight={240} icon={<ArrowUpOutlined />} />
      </Layout>
    </ConfigProvider>
  );
}
