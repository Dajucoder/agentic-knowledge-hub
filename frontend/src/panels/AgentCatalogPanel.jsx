import { Avatar, Empty, List, Space, Tag, Typography } from "antd";
import { BranchesOutlined, RobotOutlined } from "@ant-design/icons";

const { Text } = Typography;

export default function AgentCatalogPanel({ agents }) {
  return (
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
                <Text type="secondary">输入: {agent.inputs.join(", ")}</Text>
                <Text type="secondary">输出: {agent.outputs.join(", ")}</Text>
              </Space>
            }
          />
        </List.Item>
      )}
    />
  );
}
