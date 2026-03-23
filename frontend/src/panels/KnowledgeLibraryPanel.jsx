import {
  Avatar,
  Button,
  Empty,
  List,
  Progress,
  Space,
  Tag,
  Tooltip,
  Typography
} from "antd";
import {
  DatabaseOutlined,
  FolderOpenOutlined,
  ReloadOutlined
} from "@ant-design/icons";

import { formatDateTime } from "../lib/dashboard";

const { Text, Title } = Typography;

export default function KnowledgeLibraryPanel({
  documents,
  onOpenDocument,
  onReindexDocument,
  onDeleteDocument,
  onRebuildEmbeddings,
  onRechunkDocuments,
  rechunking,
  rebuildingEmbeddings,
  uploading,
  uploadProgress
}) {
  return (
    <Space direction="vertical" size={16} className="full-width">
      <div className="section-head">
        <div>
          <Text type="secondary">文档管理</Text>
          <Title level={4}>知识资产</Title>
        </div>
        <Space wrap>
          <Tag color="green">{documents.length} docs</Tag>
          <Button loading={rechunking} onClick={onRechunkDocuments}>
            按当前分块重切分
          </Button>
          <Button icon={<ReloadOutlined />} loading={rebuildingEmbeddings} onClick={onRebuildEmbeddings}>
            重建 Embeddings
          </Button>
        </Space>
      </div>

      <Text type="secondary">如果你刚调整了 Chunk Size / Overlap，请先执行“按当前分块重切分”。</Text>

      {uploading ? (
        <div className="upload-progress-card">
          <div className="upload-progress-head">
            <Text strong>文档上传中</Text>
            <Text type="secondary">{uploadProgress}%</Text>
          </div>
          <Progress percent={uploadProgress} strokeColor={{ from: "#135847", to: "#e7893b" }} />
        </div>
      ) : null}

      <List
        dataSource={documents}
        locale={{
          emptyText: <Empty description="知识库为空，可先导入样例知识或上传文档" image={Empty.PRESENTED_IMAGE_SIMPLE} />
        }}
        renderItem={(document) => (
          <List.Item
            className="document-item"
            actions={[
              <Tooltip title="预览" key="preview">
                <Button type="text" icon={<FolderOpenOutlined />} onClick={() => onOpenDocument(document)} />
              </Tooltip>,
              <Tooltip title="重建索引" key="reindex">
                <Button type="text" icon={<ReloadOutlined />} onClick={() => onReindexDocument(document.document_id)} />
              </Tooltip>,
              <Tooltip title="删除" key="delete">
                <Button danger type="text" onClick={() => onDeleteDocument(document.document_id)}>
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
                  <Tag color={document.status === "indexed" ? "green" : "gold"}>{document.status}</Tag>
                  <Tag>{document.permission_scope}</Tag>
                  <Tag color="gold">{document.content_type}</Tag>
                </Space>
              }
              description={
                <Space direction="vertical" size={4}>
                  <Text>{document.summary || "暂无摘要"}</Text>
                  <Space wrap>
                    <Tag color="blue">{document.chunk_count} chunks</Tag>
                    <Tag color="cyan">索引时间 {formatDateTime(document.updated_at)}</Tag>
                    <Tag>{document.source || "upload"}</Tag>
                  </Space>
                </Space>
              }
            />
          </List.Item>
        )}
      />
    </Space>
  );
}
