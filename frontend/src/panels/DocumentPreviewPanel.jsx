import { Card, Empty, List, Space, Tag, Typography } from "antd";

import { formatDateTime } from "../lib/dashboard";

const { Text, Title } = Typography;

export default function DocumentPreviewPanel({ activeDoc, docChunks }) {
  if (!activeDoc) {
    return <Empty description="先在知识库里点击文档，再来这里查看片段预览" />;
  }

  return (
    <Space direction="vertical" size={16} className="full-width">
      <Card bordered={false} className="inner-soft-card">
        <Space direction="vertical" size={8}>
          <Title level={5}>{activeDoc.filename}</Title>
          <Space wrap>
            <Tag>{activeDoc.permission_scope}</Tag>
            <Tag color="blue">{activeDoc.chunk_count} chunks</Tag>
            <Tag color={activeDoc.status === "indexed" ? "green" : "gold"}>{activeDoc.status}</Tag>
            <Tag color="cyan">更新时间 {formatDateTime(activeDoc.updated_at)}</Tag>
          </Space>
          <Text type="secondary">{activeDoc.summary || "暂无摘要"}</Text>
        </Space>
      </Card>
      <List
        dataSource={docChunks.slice(0, 18)}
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
  );
}
