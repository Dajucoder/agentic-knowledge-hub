import { useEffect } from "react";
import {
  Alert,
  Button,
  Divider,
  Form,
  Input,
  InputNumber,
  Select,
  Space,
  Tag,
  Typography
} from "antd";

const { Text, Title, Paragraph } = Typography;

const scopeOptions = [
  { label: "public", value: "public" },
  { label: "finance", value: "finance" },
  { label: "hr", value: "hr" },
  { label: "ops", value: "ops" }
];

const providerOptions = [
  { label: "ollama", value: "ollama" },
  { label: "openai-compatible", value: "openai" },
  { label: "qwen", value: "qwen" }
];

export default function SystemSettingsPanel({ config, saving, onSave }) {
  const [form] = Form.useForm();

  function validateOverlap(_, value) {
    if (value == null) return Promise.resolve();
    const chunkSize = form.getFieldValue("chunk_size");
    if (chunkSize == null || value < chunkSize) {
      return Promise.resolve();
    }
    return Promise.reject(new Error("Chunk Overlap 必须小于 Chunk Size"));
  }

  function validateRetrievalWeights() {
    const vectorWeight = Number(form.getFieldValue("retrieval_vector_weight") ?? 0);
    const keywordWeight = Number(form.getFieldValue("retrieval_keyword_weight") ?? 0);
    if (Number.isNaN(vectorWeight) || Number.isNaN(keywordWeight)) {
      return Promise.resolve();
    }
    if (vectorWeight + keywordWeight <= 1.000001) {
      return Promise.resolve();
    }
    return Promise.reject(new Error("向量权重 + 关键词权重建议不大于 1"));
  }

  useEffect(() => {
    if (config) {
      form.setFieldsValue(config);
    }
  }, [config, form]);

  return (
    <Space direction="vertical" size={16} className="full-width">
      <div className="section-head">
        <div>
          <Text type="secondary">Runtime Configuration</Text>
          <Title level={4}>系统设置</Title>
        </div>
        <Space wrap>
          <Tag color="blue">可视化配置</Tag>
          <Tag color="gold">保存后即时重载</Tag>
        </Space>
      </div>

      <Alert
        type="info"
        showIcon
        message="这里可以调整模型接入和默认分块窗口。分块参数会影响后续新上传或重建索引的文档。"
      />

      <Form form={form} layout="vertical" onFinish={onSave} initialValues={config || {}}>
        <Divider orientation="left">模型接入</Divider>
        <Form.Item name="llm_provider" label="模型提供方">
          <Select options={providerOptions} />
        </Form.Item>
        <Form.Item name="openai_api_key" label="API Key">
          <Input.Password placeholder="例如 sk-xxx 或 ollama" />
        </Form.Item>
        <Form.Item name="openai_base_url" label="Base URL">
          <Input placeholder="例如 http://127.0.0.1:11434/v1" />
        </Form.Item>
        <Form.Item name="llm_model" label="问答模型">
          <Input placeholder="例如 qwen3:1.7b" />
        </Form.Item>
        <Form.Item name="vision_model" label="视觉模型">
          <Input placeholder="例如 qwen2.5vl:3b" />
        </Form.Item>
        <Form.Item name="embedding_model" label="Embedding 模型">
          <Input placeholder="例如 qwen3-embedding:0.6b" />
        </Form.Item>
        <Form.Item name="llm_timeout_seconds" label="模型超时秒数">
          <InputNumber min={1} max={300} step={1} className="full-width" />
        </Form.Item>

        <Divider orientation="left">问答与检索</Divider>
        <Form.Item name="default_permission_scope" label="默认权限域">
          <Select options={scopeOptions} />
        </Form.Item>
        <Form.Item name="max_history_messages" label="默认历史轮数">
          <InputNumber min={1} max={50} step={1} className="full-width" />
        </Form.Item>
        <Form.Item name="top_k" label="默认召回数 Top K">
          <InputNumber min={1} max={20} step={1} className="full-width" />
        </Form.Item>
        <Form.Item name="chunk_size" label="默认字窗口 Chunk Size">
          <InputNumber min={80} max={4000} step={20} className="full-width" />
        </Form.Item>
        <Form.Item
          name="chunk_overlap"
          label="默认重叠字数 Chunk Overlap"
          dependencies={["chunk_size"]}
          rules={[{ validator: validateOverlap }]}
        >
          <InputNumber min={0} max={2000} step={10} className="full-width" />
        </Form.Item>
        <Form.Item name="answer_temperature" label="回答温度">
          <InputNumber min={0} max={2} step={0.1} className="full-width" />
        </Form.Item>
        <Form.Item name="retrieval_candidate_multiplier" label="候选召回倍数">
          <InputNumber min={1} max={20} step={1} className="full-width" />
        </Form.Item>
        <Form.Item
          name="retrieval_vector_weight"
          label="向量检索权重"
          dependencies={["retrieval_keyword_weight"]}
          rules={[{ validator: validateRetrievalWeights }]}
        >
          <InputNumber min={0} max={1} step={0.05} className="full-width" />
        </Form.Item>
        <Form.Item
          name="retrieval_keyword_weight"
          label="关键词检索权重"
          dependencies={["retrieval_vector_weight"]}
          rules={[{ validator: validateRetrievalWeights }]}
        >
          <InputNumber min={0} max={1} step={0.05} className="full-width" />
        </Form.Item>

        <Paragraph type="secondary" className="compact-copy">
          保存后后端会重载这些配置；如果你同时更新了代码或容器镜像，重启一次项目会更稳。
        </Paragraph>

        <Button type="primary" htmlType="submit" loading={saving}>
          保存配置
        </Button>
      </Form>
    </Space>
  );
}
