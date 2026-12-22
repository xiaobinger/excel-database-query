<template>
  <div class="share-transcript">
    <div class="st-header">
      <div class="st-title">{{ snapshot?.source_title || 'AI 对话分享' }}</div>
      <div class="st-meta">
        <span>分享人：{{ snapshot?.sharer?.display_name || sharerName || '未知' }}</span>
        <span>{{ formatTime(snapshot?.created_at) }}</span>
        <span v-if="blockCount">共 {{ blockCount }} 段</span>
        <span v-if="snapshot?.options?.redacted !== false" class="st-tag safe">已脱敏</span>
        <span v-else class="st-tag warn">未脱敏</span>
      </div>
      <div v-if="aiSummary" class="st-summary">
        <span class="st-summary-label">AI 摘要</span>{{ aiSummary }}
      </div>
    </div>

    <div v-if="!blocks.length" class="st-empty">暂无可展示的对话内容</div>

    <div v-for="block in blocks" :key="block.seq" class="st-block" :class="[`role-${block.role}`, `kind-${block.kind}`]">
      <div class="st-block-head">
        <span class="st-role">
          <template v-if="block.kind === 'thinking'">思考过程</template>
          <template v-else-if="block.kind === 'tool'">工具调用</template>
          <template v-else>{{ block.role === 'user' ? '用户' : 'AI 助手' }}</template>
        </span>
        <span class="st-seq">#{{ block.seq }}</span>
        <span class="st-time">{{ formatTime(block.created_at) }}</span>
      </div>
      <div class="st-content" :class="{ mono: block.kind === 'tool' }">{{ block.content }}</div>
      <div v-if="block.attachments && block.attachments.length" class="st-attachments">
        <div v-for="(att, idx) in block.attachments" :key="idx" class="st-attachment">
          <span class="st-att-icon">📎</span>
          <span class="st-att-name">{{ att.name || att.filename || '附件' }}</span>
          <span v-if="att.rows" class="st-att-extra">{{ att.rows }} 行</span>
          <span v-else-if="att.size" class="st-att-extra">{{ Math.round(att.size / 1024) }} KB</span>
        </div>
      </div>
    </div>

    <div v-if="showSensitive && hits.length" class="st-hits">
      <div class="st-hits-title">已识别的敏感信息（已自动打码）</div>
      <span v-for="(hit, idx) in hits" :key="idx" class="st-hit">{{ hit.label || hit.type }}：{{ hit.sample }}</span>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  snapshot: { type: Object, default: () => ({}) },
  hits: { type: Array, default: () => [] },
  aiSummary: { type: String, default: '' },
  sharerName: { type: String, default: '' },
  showSensitive: { type: Boolean, default: true },
})

const blocks = computed(() => props.snapshot?.blocks || [])
const blockCount = computed(() => blocks.value.length)
const hits = computed(() => props.hits || props.snapshot?.sensitive_hits || [])

function formatTime(value) {
  if (!value) return ''
  try {
    const d = new Date(value)
    if (Number.isNaN(d.getTime())) return String(value)
    const pad = (n) => String(n).padStart(2, '0')
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
  } catch {
    return String(value)
  }
}
</script>

<style scoped>
.share-transcript {
  background: #fff;
  color: #1f2937;
  font-size: 14px;
  line-height: 1.7;
}
.st-header {
  padding-bottom: 14px;
  border-bottom: 2px solid #2563eb;
  margin-bottom: 16px;
}
.st-title {
  font-size: 20px;
  font-weight: 700;
  color: #111827;
  word-break: break-word;
}
.st-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
  margin-top: 8px;
  font-size: 12px;
  color: #6b7280;
}
.st-tag {
  padding: 1px 8px;
  border-radius: 10px;
  font-size: 11px;
}
.st-tag.safe {
  background: #ecfdf5;
  color: #059669;
}
.st-tag.warn {
  background: #fef2f2;
  color: #dc2626;
}
.st-summary {
  margin-top: 10px;
  padding: 10px 12px;
  background: #eff6ff;
  border-radius: 8px;
  font-size: 13px;
  color: #1e40af;
}
.st-summary-label {
  display: inline-block;
  margin-right: 8px;
  padding: 1px 6px;
  background: #2563eb;
  color: #fff;
  border-radius: 4px;
  font-size: 11px;
}
.st-empty {
  padding: 30px 0;
  text-align: center;
  color: #9ca3af;
}
.st-block {
  margin-bottom: 12px;
  padding: 12px 14px;
  border: 1px solid #e5e7eb;
  border-radius: 10px;
  background: #fff;
}
.st-block.role-user {
  background: #f8fafc;
  border-color: #e2e8f0;
}
.st-block.kind-thinking {
  background: #fffbeb;
  border-color: #fde68a;
}
.st-block.kind-tool {
  background: #f5f3ff;
  border-color: #ddd6fe;
}
.st-block-head {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 6px;
  font-size: 12px;
  color: #6b7280;
}
.st-role {
  font-weight: 600;
  color: #2563eb;
}
.role-assistant .st-role {
  color: #059669;
}
.kind-thinking .st-role {
  color: #b45309;
}
.kind-tool .st-role {
  color: #6d28d9;
}
.st-seq {
  color: #9ca3af;
}
.st-time {
  margin-left: auto;
}
.st-content {
  white-space: pre-wrap;
  word-break: break-word;
  color: #1f2937;
}
.st-content.mono {
  font-family: Consolas, Monaco, 'Courier New', monospace;
  font-size: 12.5px;
  white-space: pre-wrap;
}
.st-attachments {
  margin-top: 8px;
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.st-attachment {
  display: inline-flex;
  gap: 4px;
  align-items: center;
  padding: 4px 8px;
  background: #f1f5f9;
  border-radius: 6px;
  font-size: 12px;
  color: #475569;
}
.st-att-extra {
  color: #94a3b8;
}
.st-hits {
  margin-top: 14px;
  padding: 10px 12px;
  background: #fef2f2;
  border-radius: 8px;
  font-size: 12px;
  color: #b91c1c;
}
.st-hits-title {
  font-weight: 600;
  margin-bottom: 6px;
}
.st-hit {
  display: inline-block;
  margin: 2px 6px 2px 0;
  padding: 1px 6px;
  background: #fee2e2;
  border-radius: 4px;
}
</style>
