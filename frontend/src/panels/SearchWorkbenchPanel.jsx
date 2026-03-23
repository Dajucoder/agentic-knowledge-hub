import { Button, Empty, Input, List, Space, Tag, Typography } from "antd";
import { SearchOutlined } from "@ant-design/icons";

import { formatScore } from "../lib/dashboard";

const { Text } = Typography;

export default function SearchWorkbenchPanel({
  searchQuery,
  setSearchQuery,
  searching,
  onSearch,
  results
}) {
  return (
    <Space direction="vertical" size={16} className="full-width">
      <Input
        value={searchQuery}
        onChange={(event) => setSearchQuery(event.target.value)}
        placeholder="先直接检索知识库，再决定要不要发起问答"
        suffix={<Button type="text" icon={<SearchOutlined />} loading={searching} onClick={onSearch} />}
      />
      <List
        dataSource={results}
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
  );
}
