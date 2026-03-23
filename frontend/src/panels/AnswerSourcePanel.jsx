import { Alert, Button, Empty, List, Space, Tag, Typography } from "antd";

import { formatScore, formatDateTime } from "../lib/dashboard";

const { Text } = Typography;

export default function AnswerSourcePanel({
  activeResult,
  feedbacking,
  onFeedback,
  onAsk,
  resultHistory,
  selectedResultKey,
  onSelectResult
}) {
  if (!activeResult) {
    return <Empty description="提问后这里会展示引用片段、警告和推荐追问" />;
  }

  return (
    <Space direction="vertical" size={18} className="full-width">
      <Space wrap>
        <Tag color="green">route {activeResult.route}</Tag>
        <Tag color="blue">confidence {formatScore(activeResult.confidence)}</Tag>
        <Tag color="gold">history {activeResult.used_history}</Tag>
        {activeResult.status === "running" ? <Tag color="processing">running</Tag> : null}
        <Tag color={activeResult.cache_hit ? "purple" : "default"}>
          cache {activeResult.cache_hit ? "hit" : "miss"}
        </Tag>
      </Space>

      {resultHistory.length ? (
        <div className="turn-selector">
          <Text strong>对话回放</Text>
          <Space wrap>
            {resultHistory.map((item, index) => (
              <Button
                key={item.key}
                size="small"
                type={item.key === selectedResultKey ? "primary" : "default"}
                onClick={() => onSelectResult(item)}
              >
                第 {index + 1} 轮 · {formatDateTime(item.created_at)}
              </Button>
            ))}
          </Space>
        </div>
      ) : null}

      {activeResult.status === "running" ? (
        <Alert type="info" showIcon message="多 Agent 正在执行中，引用片段和轨迹会自动刷新。" />
      ) : null}

      {activeResult.warning ? <Alert type="warning" showIcon message={activeResult.warning} /> : null}

      <div className="feedback-strip">
        <Text strong>这次回答质量如何？</Text>
        <Space>
          <Button loading={feedbacking} disabled={activeResult.status === "running"} onClick={() => onFeedback(5)}>
            很好
          </Button>
          <Button loading={feedbacking} disabled={activeResult.status === "running"} onClick={() => onFeedback(2)}>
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
          <Button key={item} className="prompt-pill" disabled={activeResult.status === "running"} onClick={() => onAsk(item)}>
            {item}
          </Button>
        ))}
      </Space>
    </Space>
  );
}
