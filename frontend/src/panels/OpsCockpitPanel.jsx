import { Card, Empty, Space, Tag, Typography } from "antd";

import {
  formatDateTime,
  retrievalFunnelFromResult,
  sessionTrendFromSessions,
  swimlaneFromTrace
} from "../lib/dashboard";

const { Paragraph, Text, Title } = Typography;

export default function OpsCockpitPanel({ activeResult, sessions, overview, lastRefreshAt }) {
  const swimlanes = swimlaneFromTrace(activeResult?.agent_trace || []);
  const funnel = retrievalFunnelFromResult(activeResult);
  const sessionTrend = sessionTrendFromSessions(sessions);
  const maxTrend = Math.max(...sessionTrend.map((item) => item.value), 1);

  return (
    <Card bordered={false} className="glass-card cockpit-card">
      <div className="section-head">
        <div>
          <Text type="secondary">Visual Command Center</Text>
          <Title level={3}>多 Agent 执行大屏</Title>
        </div>
        <Space wrap>
          <Tag color="processing" className="live-tag">实时刷新 5s</Tag>
          <Tag color="green">{activeResult?.route || "待执行"}</Tag>
          <Tag color="blue">{overview?.knowledge?.total_documents || 0} docs</Tag>
          <Tag color="gold">{sessions.length} sessions</Tag>
        </Space>
      </div>
      <Text type="secondary">最近刷新：{formatDateTime(lastRefreshAt || sessions?.[0]?.updated_at)}</Text>

      <div className="cockpit-grid">
        <div className="cockpit-panel">
          <div className="cockpit-panel-head">
            <Text strong>Agent 流程泳道图</Text>
            <Text type="secondary">每轮对话的真实执行闭环</Text>
          </div>
          {activeResult?.agent_trace?.length ? (
            <div className="swimlane-board">
              {swimlanes.map((lane) => (
                <div key={lane.key} className="swimlane-row">
                  <div className="swimlane-label">{lane.label}</div>
                  <div className="swimlane-cells">
                    {lane.items.length ? (
                      lane.items.map((item, index) => (
                        <div key={`${item.agent}-${index}`} className="swimlane-card">
                          <div className="swimlane-card-head">
                            <strong>{item.label}</strong>
                            <span>第 {item.iteration || 1} 轮</span>
                          </div>
                          <Paragraph>{item.summary}</Paragraph>
                          {item.details?.length ? (
                            <div className="swimlane-details">
                              {item.details.slice(0, 3).map((detail) => (
                                <div key={detail}>{detail}</div>
                              ))}
                            </div>
                          ) : null}
                        </div>
                      ))
                    ) : (
                      <div className="swimlane-empty">本轮未进入该泳道</div>
                    )}
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <Empty description="发起一次问答后，这里会展示真实闭环流程" image={Empty.PRESENTED_IMAGE_SIMPLE} />
          )}
        </div>

        <div className="cockpit-panel">
          <div className="cockpit-panel-head">
            <Text strong>检索召回漏斗</Text>
            <Text type="secondary">从召回到最终引用的压缩过程</Text>
          </div>
          <div className="funnel-stack">
            {funnel.map((item, index) => (
              <div
                key={item.label}
                className={`funnel-stage tone-${item.tone}`}
                style={{ width: `${Math.max(28, 100 - index * 15)}%` }}
              >
                <span>{item.label}</span>
                <strong>
                  {item.value}
                  {item.suffix || ""}
                </strong>
              </div>
            ))}
          </div>
        </div>

        <div className="cockpit-panel">
          <div className="cockpit-panel-head">
            <Text strong>会话活跃趋势</Text>
            <Text type="secondary">近 7 天会话更新时间分布</Text>
          </div>
          <div className="trend-chart">
            {sessionTrend.map((item) => (
              <div key={item.key} className="trend-column">
                <div className="trend-bar-track">
                  <div
                    className="trend-bar-fill"
                    style={{ height: `${Math.max(8, (item.value / maxTrend) * 100)}%` }}
                  />
                </div>
                <strong>{item.value}</strong>
                <span>{item.label}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="cockpit-panel">
          <div className="cockpit-panel-head">
            <Text strong>当前轮次摘要</Text>
            <Text type="secondary">最近一次对话的核心状态</Text>
          </div>
          {activeResult ? (
            <Space direction="vertical" size={10} className="full-width">
              <Tag color={activeResult.warning ? "gold" : "green"}>
                {activeResult.warning ? "需人工核对" : "回答稳定"}
              </Tag>
              {activeResult.status === "running" ? <Tag color="processing">执行中</Tag> : null}
              <Text>回答置信度：{Math.round((activeResult.confidence || 0) * 100)}%</Text>
              <Text>引用片段数：{activeResult.citations?.length || 0}</Text>
              <Text>最近一次执行：{formatDateTime(sessions?.[0]?.updated_at)}</Text>
              <Paragraph className="compact-copy">{activeResult.answer?.slice(0, 220) || "暂无回答内容。"}</Paragraph>
            </Space>
          ) : (
            <Empty description="等待一次真实问答后更新" image={Empty.PRESENTED_IMAGE_SIMPLE} />
          )}
        </div>
      </div>
    </Card>
  );
}
