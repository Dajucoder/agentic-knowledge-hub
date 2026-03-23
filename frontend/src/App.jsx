import { lazy, startTransition, Suspense, useDeferredValue, useEffect, useMemo, useState } from "react";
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
  Result,
  Row,
  Select,
  Space,
  Spin,
  Statistic,
  Tabs,
  Tag,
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
  MessageOutlined,
  RadarChartOutlined,
  SendOutlined,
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
  getHealth,
  getOverview,
  getPolicyOverview,
  getRuntimeConfig,
  getSession,
  listDocuments,
  listSessions,
  rebuildEmbeddings,
  rechunkDocuments,
  reindexDocument,
  searchKnowledge,
  submitChatFeedback,
  updateRuntimeConfig,
  uploadDocument
} from "./api";
import PanelSkeleton from "./components/PanelSkeleton";
import {
  formatDateTime,
  formatScore,
  resultHistoryFromMessages
} from "./lib/dashboard";

const AnswerSourcePanel = lazy(() => import("./panels/AnswerSourcePanel"));
const TraceStudioPanel = lazy(() => import("./panels/TraceStudioPanel"));
const KnowledgeLibraryPanel = lazy(() => import("./panels/KnowledgeLibraryPanel"));
const DocumentPreviewPanel = lazy(() => import("./panels/DocumentPreviewPanel"));
const SearchWorkbenchPanel = lazy(() => import("./panels/SearchWorkbenchPanel"));
const AgentCatalogPanel = lazy(() => import("./panels/AgentCatalogPanel"));
const OpsCockpitPanel = lazy(() => import("./panels/OpsCockpitPanel"));
const SystemSettingsPanel = lazy(() => import("./panels/SystemSettingsPanel"));

const { Header, Content } = Layout;
const { Title, Paragraph, Text } = Typography;
const { TextArea } = Input;

const defaultMessages = [
  {
    role: "assistant",
    content:
      "你好，我是企业知识中台的多智能体知识助手。你可以直接提问制度流程、产品资料、运营分析，也可以先检索知识片段再发起问答。",
    metadata: {}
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
  "planning_agent",
  "decompose_agent",
  "retrieve_agent",
  "evidence_review_agent",
  "query_rewrite_agent",
  "rerank_agent",
  "answer_agent",
  "critique_agent",
  "validate_agent",
  "follow_up_agent"
];

const topologySections = [
  {
    key: "orchestration",
    title: "编排与规划层",
    subtitle: "负责路由决策、问题理解、执行计划与复杂任务拆解",
    loop: "Supervisor -> Understand -> Planning -> Decompose",
    agents: [
      "supervisor_agent",
      "understand_agent",
      "planning_agent",
      "decompose_agent"
    ]
  },
  {
    key: "retrieval",
    title: "检索反思闭环",
    subtitle: "检索、证据反思、查询重写与精排形成召回优化环",
    loop: "Retrieve -> Evidence Review -> Query Rewrite -> Retrieve -> Rerank",
    agents: [
      "retrieve_agent",
      "evidence_review_agent",
      "query_rewrite_agent",
      "rerank_agent"
    ]
  },
  {
    key: "generation",
    title: "生成修订闭环",
    subtitle: "答案生成与审稿协同，必要时回到检索或再次改写答案",
    loop: "Answer -> Critique -> Answer / Query Rewrite",
    agents: ["answer_agent", "critique_agent"]
  },
  {
    key: "governance",
    title: "治理收敛层",
    subtitle: "结果校验、风险提示与追问建议负责最终收敛",
    loop: "Validate -> Follow-up",
    agents: ["validate_agent", "follow_up_agent"]
  }
];

const runtimeEditableFields = [
  "llm_provider",
  "openai_api_key",
  "openai_base_url",
  "llm_model",
  "vision_model",
  "embedding_model",
  "llm_timeout_seconds",
  "default_permission_scope",
  "max_history_messages",
  "top_k",
  "chunk_size",
  "chunk_overlap",
  "answer_temperature",
  "retrieval_candidate_multiplier",
  "retrieval_vector_weight",
  "retrieval_keyword_weight"
];

function buildRuntimeConfigPayload(values) {
  const payload = {};
  runtimeEditableFields.forEach((field) => {
    const value = values?.[field];
    if (value == null) return;
    if (typeof value === "string") {
      const text = value.trim();
      if (!text) return;
      payload[field] = text;
      return;
    }
    payload[field] = value;
  });
  return payload;
}

function sleep(timeout) {
  return new Promise((resolve) => {
    window.setTimeout(resolve, timeout);
  });
}

async function retry(fn, retries = 2, delay = 900) {
  let lastError;
  for (let attempt = 0; attempt <= retries; attempt += 1) {
    try {
      return await fn();
    } catch (error) {
      lastError = error;
      if (attempt < retries) {
        await sleep(delay * (attempt + 1));
      }
    }
  }
  throw lastError;
}

function latestResultFromMessages(messages) {
  const history = resultHistoryFromMessages(messages);
  return history[history.length - 1] || null;
}

export default function App() {
  const [userId] = useState("demo-user");
  const [permissionScope, setPermissionScope] = useState("public");
  const [overview, setOverview] = useState(null);
  const [agents, setAgents] = useState([]);
  const [policy, setPolicy] = useState({ route_stats: [], feedback_count: 0 });
  const [runtimeConfig, setRuntimeConfig] = useState(null);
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
  const [selectedResultKey, setSelectedResultKey] = useState("");
  const [loading, setLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [seeding, setSeeding] = useState(false);
  const [searching, setSearching] = useState(false);
  const [feedbacking, setFeedbacking] = useState(false);
  const [rebuildingEmbeddings, setRebuildingEmbeddings] = useState(false);
  const [rechunking, setRechunking] = useState(false);
  const [savingRuntimeConfig, setSavingRuntimeConfig] = useState(false);
  const [lastCockpitRefreshAt, setLastCockpitRefreshAt] = useState("");
  const [error, setError] = useState("");
  const [bootStatus, setBootStatus] = useState("loading");
  const [bootMessage, setBootMessage] = useState("正在连接知识中台服务...");
  const [resultTab, setResultTab] = useState("sources");
  const [sideTab, setSideTab] = useState("knowledge");
  const [activeRequestSessionId, setActiveRequestSessionId] = useState("");

  const deferredMessages = useDeferredValue(messages);
  const deferredSearchResults = useDeferredValue(searchResults);
  const resultHistory = useMemo(() => resultHistoryFromMessages(messages), [messages]);

  useEffect(() => {
    initialize();
  }, []);

  useEffect(() => {
    if (bootStatus !== "ready") {
      return undefined;
    }
    let cancelled = false;

    async function refreshCockpitSilently() {
      if (document.hidden || loading || savingRuntimeConfig || rechunking) {
        return;
      }
      try {
        const [overviewData, sessionsData, policyData] = await Promise.all([
          getOverview(userId),
          listSessions(userId),
          getPolicyOverview()
        ]);
        if (cancelled) return;
        startTransition(() => {
          setOverview(overviewData);
          setSessions(sessionsData);
          setPolicy(policyData);
        });
        setLastCockpitRefreshAt(new Date().toISOString());
      } catch (_error) {
        // Keep silent to avoid interrupting user operations; explicit actions still show errors.
      }
    }

    const timer = window.setInterval(refreshCockpitSilently, 5000);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [bootStatus, userId, loading, savingRuntimeConfig, rechunking]);

  useEffect(() => {
    if (!loading || !activeRequestSessionId) return undefined;
    let cancelled = false;

    async function pollSession() {
      while (!cancelled) {
        try {
          const session = await getSession(activeRequestSessionId);
          if (!cancelled && session.session_id === activeRequestSessionId) {
            syncSessionContext(session);
          }
        } catch (err) {
          if (!cancelled) {
            setError(err.message);
          }
        }
        await sleep(900);
      }
    }

    pollSession();
    return () => {
      cancelled = true;
    };
  }, [loading, activeRequestSessionId]);

  async function initialize() {
    setBootStatus("loading");
    setBootMessage("正在连接知识中台服务...");
    setError("");
    try {
      await retry(() => getHealth(), 3, 800);

      const [overviewData, documentsData, sessionsData, agentsData, policyData, runtimeConfigData] = await Promise.all([
        retry(() => getOverview(userId), 2, 600),
        retry(() => listDocuments(), 2, 600),
        retry(() => listSessions(userId), 2, 600),
        retry(() => getAgents(), 2, 600),
        retry(() => getPolicyOverview(), 2, 600),
        retry(() => getRuntimeConfig(), 2, 600)
      ]);

      const initialScope = runtimeConfigData?.default_permission_scope || permissionScope || "public";

      startTransition(() => {
        setOverview(overviewData);
        setDocuments(documentsData);
        setSessions(sessionsData);
        setAgents(agentsData);
        setPolicy(policyData);
        setRuntimeConfig(runtimeConfigData);
        setPermissionScope(initialScope);
      });
      setLastCockpitRefreshAt(new Date().toISOString());

      const totalDocs = overviewData?.knowledge?.total_documents ?? documentsData.length ?? 0;
      if (totalDocs === 0) {
        setBootMessage("知识库为空，正在导入样例知识...");
        await bootstrapSamples();
        const [nextOverview, nextDocuments] = await Promise.all([getOverview(userId), listDocuments()]);
        startTransition(() => {
          setOverview(nextOverview);
          setDocuments(nextDocuments);
        });
      }

      const initialSession = await createSession(userId, initialScope, "默认演示会话");
      setSessionId(initialSession.session_id);
      setMessages(defaultMessages);
      setActiveResult(null);
      setSelectedResultKey("");
      setBootStatus("ready");
      await refreshSessions();
    } catch (err) {
      const description = err.message || "初始化失败";
      const restarting = /fetch|network|refused|html/i.test(description);
      setBootStatus(restarting ? "restarting" : "error");
      setBootMessage(
        restarting
          ? "后端可能正在重启或网关尚未完全就绪，点击重试即可恢复。"
          : description
      );
      setError(description);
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
    return data;
  }

  async function refreshPolicy() {
    const data = await getPolicyOverview();
    startTransition(() => setPolicy(data));
    return data;
  }

  async function refreshRuntimeConfig() {
    const data = await getRuntimeConfig();
    startTransition(() => setRuntimeConfig(data));
    return data;
  }

  async function refreshDocuments() {
    const data = await listDocuments();
    startTransition(() => setDocuments(data));
    return data;
  }

  async function refreshSessions() {
    const data = await listSessions(userId);
    startTransition(() => setSessions(data));
    return data;
  }

  function syncSessionContext(session) {
    const normalizedMessages = session.messages?.length ? session.messages : defaultMessages;
    setMessages(normalizedMessages);
    setPermissionScope(session.permission_scope || "public");
    const latest = latestResultFromMessages(normalizedMessages);
    setActiveResult(latest);
    setSelectedResultKey(latest?.key || "");
  }

  async function openSession(targetSessionId) {
    setError("");
    try {
      const session = await getSession(targetSessionId);
      setSessionId(session.session_id);
      syncSessionContext(session);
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
      setSelectedResultKey("");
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
    const currentSessionId = sessionId;
    setLoading(true);
    setActiveRequestSessionId(currentSessionId);
    setError("");
    setLastQuestion(currentQuestion);
    setResultTab("trace");
    setMessages((prev) => [...prev, { role: "user", content: currentQuestion, metadata: {} }]);
    setActiveResult({
      key: `running-${Date.now()}`,
      status: "running",
      route: "processing",
      confidence: 0,
      used_history: Math.max(messages.length - 1, 0),
      warning: "",
      citations: [],
      follow_up_questions: [],
      agent_trace: []
    });
    setQuestion("");
    try {
      const result = await askQuestion({
        session_id: currentSessionId,
        user_id: userId,
        question: currentQuestion,
        permission_scope: permissionScope
      });
      const resultKey = `${Date.now()}`;
      setActiveResult({ ...result, key: resultKey });
      setSelectedResultKey(resultKey);
      setMessages((prev) => {
        const next = [...prev];
        for (let index = next.length - 1; index >= 0; index -= 1) {
          if (next[index].role === "assistant" && next[index].metadata?.status === "running") {
            next[index] = {
              ...next[index],
              content: result.answer,
              metadata: { ...result, key: resultKey }
            };
            return next;
          }
        }
        next.push({ role: "assistant", content: result.answer, metadata: { ...result, key: resultKey } });
        return next;
      });
      await Promise.all([refreshSessions(), refreshOverview(), refreshPolicy()]);
      setResultTab("sources");
    } catch (err) {
      setError(err.message);
    } finally {
      setActiveRequestSessionId("");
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
    setUploadProgress(0);
    setError("");
    try {
      await uploadDocument(file, permissionScope, setUploadProgress);
      await Promise.all([refreshDocuments(), refreshOverview()]);
      message.success(`${file.name} 已上传并建立索引`);
    } catch (err) {
      setError(err.message);
      throw err;
    } finally {
      setUploading(false);
      setUploadProgress(0);
    }
  }

  async function handleOpenDocument(document) {
    setActiveDoc(document);
    setError("");
    try {
      const chunks = await getDocumentChunks(document.document_id);
      setDocChunks(chunks);
      setSideTab("preview");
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

  async function handleRebuildEmbeddings() {
    setRebuildingEmbeddings(true);
    setError("");
    try {
      const result = await rebuildEmbeddings();
      await Promise.all([refreshDocuments(), refreshOverview()]);
      message.success(`已重建 ${result.refreshed_embeddings || 0} 个片段的 embeddings`);
    } catch (err) {
      setError(err.message);
    } finally {
      setRebuildingEmbeddings(false);
    }
  }

  async function handleRechunkDocuments() {
    setRechunking(true);
    setError("");
    try {
      const result = await rechunkDocuments();
      await Promise.all([refreshDocuments(), refreshOverview()]);
      message.success(
        `已重切分 ${result.updated_documents || 0}/${result.total_documents || 0} 个文档（chunk=${result.chunk_size}, overlap=${result.chunk_overlap}）`
      );
    } catch (err) {
      setError(err.message);
    } finally {
      setRechunking(false);
    }
  }

  async function handleSaveRuntimeConfig(values) {
    setSavingRuntimeConfig(true);
    setError("");
    try {
      const oldChunkSize = runtimeConfig?.chunk_size;
      const oldChunkOverlap = runtimeConfig?.chunk_overlap;
      const next = await updateRuntimeConfig(buildRuntimeConfigPayload(values));
      startTransition(() => setRuntimeConfig(next));
      if (next.default_permission_scope) {
        setPermissionScope(next.default_permission_scope);
      }
      await Promise.all([refreshOverview(), refreshDocuments(), refreshAgents(), refreshPolicy(), refreshSessions()]);
      const chunkingChanged = oldChunkSize !== next.chunk_size || oldChunkOverlap !== next.chunk_overlap;
      if (chunkingChanged) {
        const result = await rechunkDocuments();
        await Promise.all([refreshDocuments(), refreshOverview()]);
        message.success(
          `系统配置已保存，并按新分块参数重切分 ${result.updated_documents || 0}/${result.total_documents || 0} 个文档`
        );
        return;
      }
      message.success("系统配置已保存，后端已按新参数重载");
    } catch (err) {
      setError(err.message);
    } finally {
      setSavingRuntimeConfig(false);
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
        setSelectedResultKey("");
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

  function selectResult(result) {
    setActiveResult(result);
    setSelectedResultKey(result.key);
  }

  const heroMetrics = [
    {
      title: "知识文档",
      value: overview?.knowledge?.total_documents ?? 0,
      prefix: <DatabaseOutlined />
    },
    {
      title: "知识片段",
      value: overview?.knowledge?.total_chunks ?? 0,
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

  const agentMap = Object.fromEntries(agents.map((item) => [item.key, item]));
  const topologyAgents = agentOrder
    .map((key) => agentMap[key])
    .filter(Boolean);
  const topologyGroups = topologySections
    .map((section) => ({
      ...section,
      agents: section.agents.map((key) => agentMap[key]).filter(Boolean)
    }))
    .filter((section) => section.agents.length);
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

  const resultTabItems = [
    { key: "sources", label: "答案溯源" },
    { key: "trace", label: "Agent Trace" }
  ];
  const sideTabItems = [
    { key: "knowledge", label: "知识库" },
    { key: "preview", label: "文档预览" },
    { key: "search", label: "检索实验" },
    { key: "agents", label: "Agent 架构" },
    { key: "settings", label: "系统设置" }
  ];

  const resultPanel = {
    sources: (
      <AnswerSourcePanel
        activeResult={activeResult}
        feedbacking={feedbacking}
        onFeedback={handleFeedback}
        onAsk={handleAsk}
        resultHistory={resultHistory}
        selectedResultKey={selectedResultKey}
        onSelectResult={selectResult}
      />
    ),
    trace: (
      <TraceStudioPanel
        activeResult={activeResult}
        resultHistory={resultHistory}
        selectedResultKey={selectedResultKey}
        onSelectResult={selectResult}
      />
    )
  }[resultTab];

  const sidePanel = {
    knowledge: (
      <KnowledgeLibraryPanel
        documents={documents}
        onOpenDocument={handleOpenDocument}
        onReindexDocument={handleReindexDocument}
        onDeleteDocument={handleDeleteDocument}
        onRebuildEmbeddings={handleRebuildEmbeddings}
        onRechunkDocuments={handleRechunkDocuments}
        rechunking={rechunking}
        rebuildingEmbeddings={rebuildingEmbeddings}
        uploading={uploading}
        uploadProgress={uploadProgress}
      />
    ),
    preview: <DocumentPreviewPanel activeDoc={activeDoc} docChunks={docChunks} />,
    search: (
      <SearchWorkbenchPanel
        searchQuery={searchQuery}
        setSearchQuery={setSearchQuery}
        searching={searching}
        onSearch={handleSearchKnowledge}
        results={deferredSearchResults}
      />
    ),
    agents: <AgentCatalogPanel agents={agents} />,
    settings: (
      <SystemSettingsPanel
        config={runtimeConfig}
        saving={savingRuntimeConfig}
        onSave={handleSaveRuntimeConfig}
      />
    )
  }[sideTab];

  if (bootStatus !== "ready") {
    return (
      <ConfigProvider
        theme={{
          token: {
            colorPrimary: "#135847",
            colorInfo: "#135847",
            borderRadius: 22,
            fontFamily: "'Noto Sans SC', 'PingFang SC', sans-serif"
          }
        }}
      >
        <Layout className="app-shell">
          <Content className="boot-content">
            <Card bordered={false} className="hero-card boot-card">
              <Result
                status={bootStatus === "error" ? "error" : "info"}
                title={
                  bootStatus === "loading"
                    ? "系统正在初始化"
                    : bootStatus === "restarting"
                      ? "后端重启中"
                      : "初始化失败"
                }
                subTitle={bootMessage}
                icon={bootStatus === "loading" ? <Spin size="large" /> : undefined}
                extra={
                  <Space wrap>
                    <Button type="primary" onClick={initialize}>
                      重新尝试
                    </Button>
                    <Button onClick={handleBootstrapSamples} loading={seeding}>
                      导入样例知识
                    </Button>
                  </Space>
                }
              />
            </Card>
          </Content>
        </Layout>
      </ConfigProvider>
    );
  }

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
                  <Badge count="Supervisor + LangGraph + Reflective Loop" color="#102f2b" />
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
            <Alert className="top-alert" type="error" showIcon message="系统提示" description={error} />
          ) : null}

          {!documents.length ? (
            <Alert
              className="top-alert"
              type="info"
              showIcon
              message="知识库暂时为空"
              description="你可以先导入样例知识，或上传制度 / 产品 / 报表类文档，系统会自动建立索引。"
              action={
                <Button size="small" onClick={handleBootstrapSamples} loading={seeding}>
                  导入样例
                </Button>
              }
            />
          ) : null}

          <Row gutter={[22, 22]} className="insight-row">
            <Col xs={24} xl={14}>
              <Card bordered={false} className="glass-card topology-card">
                <div className="section-head">
                  <div>
                    <Text type="secondary">Workflow Topology</Text>
                    <Title level={3}>闭环驱动的多 Agent 执行图</Title>
                  </div>
                  <Space wrap>
                    <Tag color="green">Supervisor Orchestrated</Tag>
                    <Tag color="blue">{topologyAgents.length} Nodes</Tag>
                  </Space>
                </div>
                <Paragraph className="compact-copy">
                  当前链路不仅包含规划、检索、生成和校验，还增加了证据反思、查询重写和答案审稿环路，
                  每轮对话都会记录真实的闭环执行轨迹。
                </Paragraph>
                <div className="topology-summary-strip">
                  <Tag color="blue">{topologyAgents.length} Agents</Tag>
                  <Tag color="purple">2 Closed Loops</Tag>
                  <Tag color="gold">{activeResult?.agent_trace?.length || 0} Runtime Steps</Tag>
                </div>
                <div className="topology-flow topology-flow-grid">
                  {topologyGroups.map((group) => (
                    <div key={group.key} className="topology-lane">
                      <div className="topology-lane-head">
                        <div>
                          <Text strong>{group.title}</Text>
                          <div className="topology-lane-copy">{group.subtitle}</div>
                        </div>
                        <Tag color={group.key === "retrieval" || group.key === "generation" ? "purple" : "blue"}>
                          {group.agents.length} agents
                        </Tag>
                      </div>
                      <div className="topology-lane-loop">{group.loop}</div>
                      <div className="topology-lane-nodes">
                        {group.agents.map((agent, index) => (
                          <div key={agent.key} className="topology-step">
                            <div className={`topology-node ${agent.key === "supervisor_agent" ? "is-supervisor" : ""}`}>
                              <span className="topology-index">{agentOrder.indexOf(agent.key) + 1}</span>
                              <strong>{agent.name}</strong>
                              <small>{agent.outputs.join(" / ")}</small>
                            </div>
                            {index < group.agents.length - 1 ? <div className="topology-arrow">→</div> : null}
                          </div>
                        ))}
                      </div>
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
                  <div className="legend-card">
                    <Text type="secondary">最近执行时间</Text>
                    <Text strong>{formatDateTime(sessions?.[0]?.updated_at)}</Text>
                  </div>
                  <div className="legend-card">
                    <Text type="secondary">检索闭环</Text>
                    <Text strong>{"证据反思 -> 查询重写 -> 再检索"}</Text>
                  </div>
                  <div className="legend-card">
                    <Text type="secondary">生成闭环</Text>
                    <Text strong>{"答案审稿 -> 再生成 / 回检索"}</Text>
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

          <Suspense fallback={<PanelSkeleton />}>
            <OpsCockpitPanel
              activeResult={activeResult}
              sessions={sessions}
              overview={overview}
              lastRefreshAt={lastCockpitRefreshAt}
            />
          </Suspense>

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
                            description={`${session.permission_scope} · ${session.message_count} 条消息 · ${formatDateTime(session.updated_at)}`}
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
                      <button
                        key={`${item.role}-${index}`}
                        type="button"
                        className={`message-bubble ${item.role} ${item.metadata?.agent_trace?.length ? "is-clickable" : ""}`}
                        onClick={() => {
                          if (item.metadata?.agent_trace?.length) {
                            setActiveResult(item.metadata);
                            setSelectedResultKey(item.metadata.key || `${item.created_at || index}`);
                            setResultTab("trace");
                          }
                        }}
                      >
                        <div className="message-role">{item.role === "assistant" ? "AI" : "你"}</div>
                        <div className="message-content">{item.content}</div>
                      </button>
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
                  <Tabs activeKey={resultTab} onChange={setResultTab} items={resultTabItems} destroyInactiveTabPane />
                  <Suspense fallback={<PanelSkeleton />}>{resultPanel}</Suspense>
                </Card>
              </Space>
            </Col>

            <Col xs={24} xl={8}>
              <Card bordered={false} className="glass-card side-panel-card">
                <Tabs activeKey={sideTab} onChange={setSideTab} items={sideTabItems} destroyInactiveTabPane />
                <Suspense fallback={<PanelSkeleton />}>{sidePanel}</Suspense>
              </Card>
            </Col>
          </Row>
        </Content>

        <FloatButton.BackTop visibilityHeight={240} icon={<ArrowUpOutlined />} />
      </Layout>
    </ConfigProvider>
  );
}
