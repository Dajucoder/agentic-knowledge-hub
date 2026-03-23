import { Card, Skeleton, Space } from "antd";

export default function PanelSkeleton({ compact = false }) {
  return (
    <Card bordered={false} className="inner-soft-card">
      <Space direction="vertical" size={16} className="full-width">
        <Skeleton active paragraph={{ rows: compact ? 3 : 6 }} title />
      </Space>
    </Card>
  );
}
