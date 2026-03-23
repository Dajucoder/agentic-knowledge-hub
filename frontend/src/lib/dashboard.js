export function formatScore(score) {
  return Number(score || 0).toFixed(2);
}

export function formatDateTime(value) {
  if (!value) return "--";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return String(value);
  return new Intl.DateTimeFormat("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit"
  }).format(date);
}

export function resultHistoryFromMessages(messages) {
  return (messages || [])
    .filter(
      (item) =>
        item.role === "assistant" &&
        (item.metadata?.agent_trace?.length || item.metadata?.status === "running")
    )
    .map((item, index) => ({
      key: item.metadata?.key || `${item.created_at || index}`,
      created_at: item.created_at,
      answer: item.content,
      ...item.metadata
    }));
}

export function sessionTrendFromSessions(sessions) {
  const now = new Date();
  const buckets = [];
  for (let offset = 6; offset >= 0; offset -= 1) {
    const date = new Date(now);
    date.setDate(now.getDate() - offset);
    const key = date.toISOString().slice(0, 10);
    buckets.push({
      key,
      label: `${String(date.getMonth() + 1).padStart(2, "0")}/${String(date.getDate()).padStart(2, "0")}`,
      value: 0
    });
  }
  (sessions || []).forEach((session) => {
    const key = String(session.updated_at || "").slice(0, 10);
    const bucket = buckets.find((item) => item.key === key);
    if (bucket) bucket.value += 1;
  });
  return buckets;
}

export function retrievalFunnelFromResult(result) {
  const traces = result?.agent_trace || [];
  const retrieveTrace = traces.find((item) => item.agent === "retrieve_agent");
  const rerankTrace = traces.find((item) => item.agent === "rerank_agent");
  const validateTrace = traces.find((item) => item.agent === "validate_agent");
  const recalled = Number(retrieveTrace?.metrics?.recalled_chunks || result?.citations?.length || 0);
  const reranked = Number(rerankTrace?.metrics?.output_count || recalled);
  const cited = result?.citations?.length || 0;
  const confidence = Math.round((Number(validateTrace?.metrics?.confidence || result?.confidence || 0)) * 100);
  return [
    { label: "原始召回", value: recalled, tone: "emerald" },
    { label: "精排入围", value: reranked, tone: "teal" },
    { label: "最终引用", value: cited, tone: "amber" },
    { label: "置信评分", value: confidence, tone: "rose", suffix: "%" }
  ];
}

export function swimlaneFromTrace(trace) {
  const lanes = [
    { key: "orchestration", label: "编排决策" },
    { key: "reasoning", label: "理解规划" },
    { key: "retrieval", label: "检索循环" },
    { key: "generation", label: "生成修订" },
    { key: "governance", label: "校验治理" }
  ];
  return lanes.map((lane) => ({
    ...lane,
    items: (trace || []).filter((item) => item.lane === lane.key)
  }));
}
