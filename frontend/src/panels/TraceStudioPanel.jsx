import { Button, Empty, Space, Spin, Tag, Typography } from "antd";

import { formatDateTime } from "../lib/dashboard";

const { Paragraph, Text } = Typography;

export default function TraceStudioPanel({
  activeResult,
  resultHistory,
  selectedResultKey,
  onSelectResult
}) {
  if (activeResult?.status === "running" && !activeResult?.agent_trace?.length) {
    return (
      <Space direction="vertical" size={18} className="full-width">
        <Spin tip="多 Agent 正在规划和检索，执行轨迹会自动刷新..." />
      </Space>
    );
  }

  if (!activeResult?.agent_trace?.length) {
    return <Empty description="发起一次问答后，可看到真实的多 Agent 执行轨迹" />;
  }

  return (
    <Space direction="vertical" size={18} className="full-width">
      <div className="trace-history">
        <Text strong>问答轮次</Text>
        <Space wrap>
          {resultHistory.map((item, index) => (
            <Button
              key={item.key}
              size="small"
              type={selectedResultKey === item.key ? "primary" : "default"}
              onClick={() => onSelectResult(item)}
            >
              第 {index + 1} 轮 · {formatDateTime(item.created_at)}
            </Button>
          ))}
        </Space>
      </div>

      <div className="trace-grid">
        {activeResult.agent_trace.map((item, index) => (
          <div key={`${item.agent}-${index}`} className={`trace-card lane-${item.lane || "reasoning"}`}>
            <div className="trace-card-head">
              <Space wrap>
                <Tag color="blue">{item.label}</Tag>
                <Tag>{item.agent}</Tag>
                <Tag color="purple">第 {item.iteration || 1} 轮</Tag>
              </Space>
              <Tag color={item.status === "completed" ? "green" : "gold"}>{item.status || "completed"}</Tag>
            </div>
            <Paragraph className="trace-summary">{item.summary}</Paragraph>
            {item.details?.length ? (
              <div className="trace-detail-list">
                {item.details.map((detail) => (
                  <div key={detail} className="trace-detail-item">
                    {detail}
                  </div>
                ))}
              </div>
            ) : null}
            {item.inputs?.length || item.outputs?.length ? (
              <div className="trace-io">
                {item.inputs?.length ? <Text type="secondary">输入: {item.inputs.join(", ")}</Text> : null}
                {item.outputs?.length ? <Text type="secondary">输出: {item.outputs.join(", ")}</Text> : null}
              </div>
            ) : null}
          </div>
        ))}
      </div>
    </Space>
  );
}
