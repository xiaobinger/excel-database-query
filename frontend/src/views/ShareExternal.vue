<template>
  <div class="se-page">
    <div class="se-topbar">
      <div class="se-brand">
        <i class="fas fa-share-alt"></i>
        <span>会话分享</span>
      </div>
      <div class="se-topbar-right">只读快照 · 外部临时分享</div>
    </div>

    <div class="se-container">
      <div v-if="loading" class="se-state">
        <i class="fas fa-spinner fa-spin"></i>
        <div>正在加载分享内容...</div>
      </div>

      <div v-else-if="error" class="se-state error">
        <i class="fas fa-exclamation-circle"></i>
        <div class="se-state-title">{{ error }}</div>
        <div class="se-state-desc">如链接已过期、被撤回或达到最大查看次数，请联系分享人重新分享</div>
      </div>

      <div v-else-if="meta && meta.expired" class="se-state error">
        <i class="fas fa-clock"></i>
        <div class="se-state-title">分享链接已过期或查看次数已用完</div>
        <div class="se-state-desc">请联系分享人重新生成链接</div>
      </div>

      <template v-else-if="!accessed">
        <div class="se-gate">
          <div class="se-gate-title">{{ meta?.source_title || 'AI 对话分享' }}</div>
          <div class="se-gate-meta">
            <span>分享人：{{ meta?.sharer_name || '未知' }}</span>
            <span v-if="meta?.expires_at">有效期至：{{ formatTime(meta.expires_at) }}</span>
          </div>
          <div v-if="meta?.requires_password" class="se-gate-form">
            <el-input
              v-model="password"
              type="password"
              show-password
              placeholder="请输入访问密码"
              @keyup.enter="doAccess"
            />
            <el-button type="primary" :loading="accessing" @click="doAccess">验证并查看</el-button>
          </div>
          <div v-else class="se-gate-form">
            <el-button type="primary" :loading="accessing" @click="doAccess">查看分享内容</el-button>
          </div>
          <div class="se-gate-tip">内容为只读快照，请勿随意对外传播</div>
        </div>
      </template>

      <template v-else>
        <div class="se-content">
          <ShareTranscript
            :snapshot="snapshot"
            :hits="hits"
            :ai-summary="accessMeta?.ai_summary || meta?.ai_summary || ''"
            :sharer-name="accessMeta?.sharer_name || meta?.sharer_name || ''"
            :show-sensitive="false"
          />
          <div class="se-footer-note">
            本页面为只读快照，不包含原始会话，也无法下载附件或继续追问。
          </div>
        </div>
      </template>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import api from '../api'
import ShareTranscript from '../components/share/ShareTranscript.vue'

const route = useRoute()
const token = String(route.params.token || '')

const loading = ref(true)
const accessing = ref(false)
const error = ref('')
const meta = ref(null)
const password = ref('')
const accessed = ref(false)
const snapshot = ref(null)
const accessMeta = ref(null)
const hits = ref([])

function formatTime(value) {
  if (!value) return ''
  return String(value).replace('T', ' ').slice(0, 16)
}

async function loadMeta() {
  loading.value = true
  error.value = ''
  try {
    const res = await api.share.publicMeta(token)
    meta.value = res.data || null
    if (!meta.value) error.value = '分享链接不存在或已失效'
  } catch (e) {
    error.value = e?.response?.data?.message || '分享链接不存在或已失效'
  } finally {
    loading.value = false
  }
}

async function doAccess() {
  if (accessing.value) return
  accessing.value = true
  error.value = ''
  try {
    const res = await api.share.publicAccess(token, { password: password.value })
    const data = res.data || {}
    snapshot.value = data.snapshot || {}
    accessMeta.value = data.meta || null
    hits.value = snapshot.value?.sensitive_hits || []
    accessed.value = true
  } catch (e) {
    const msg = e?.response?.data?.message || '访问失败'
    if (!msg.includes('密码')) {
      error.value = msg
    }
  } finally {
    accessing.value = false
  }
}

onMounted(loadMeta)
</script>

<style scoped>
.se-page {
  min-height: 100vh;
  background: #eef2f7;
  color: #303133;
}
.se-topbar {
  height: 56px;
  background: #fff;
  border-bottom: 1px solid #e4e7ed;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 24px;
}
.se-brand {
  display: flex;
  align-items: center;
  gap: 8px;
  font-weight: 600;
  font-size: 16px;
  color: #303133;
}
.se-brand i {
  color: var(--el-color-primary);
}
.se-topbar-right {
  font-size: 12px;
  color: #909399;
}
.se-container {
  max-width: 900px;
  margin: 0 auto;
  padding: 24px 16px 40px;
}
.se-state {
  background: #fff;
  border-radius: 12px;
  padding: 60px 20px;
  text-align: center;
  color: #909399;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
}
.se-state i {
  font-size: 40px;
  color: #c0c4cc;
}
.se-state.error i {
  color: #f56c6c;
}
.se-state-title {
  font-size: 16px;
  font-weight: 600;
  color: #303133;
}
.se-state-desc {
  font-size: 13px;
  color: #909399;
}
.se-gate {
  background: #fff;
  border-radius: 12px;
  padding: 40px 28px;
  text-align: center;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.05);
}
.se-gate-title {
  font-size: 20px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 10px;
}
.se-gate-meta {
  display: flex;
  justify-content: center;
  gap: 16px;
  font-size: 13px;
  color: #909399;
  margin-bottom: 24px;
  flex-wrap: wrap;
}
.se-gate-form {
  display: flex;
  justify-content: center;
  gap: 10px;
  max-width: 420px;
  margin: 0 auto;
}
.se-gate-tip {
  margin-top: 18px;
  font-size: 12px;
  color: #b0b3b8;
}
.se-content {
  background: #fff;
  border-radius: 12px;
  padding: 20px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.05);
}
.se-footer-note {
  margin-top: 16px;
  text-align: center;
  font-size: 12px;
  color: #909399;
}
@media (max-width: 600px) {
  .se-topbar { padding: 0 14px; }
  .se-topbar-right { display: none; }
  .se-container { padding: 14px 10px 30px; }
  .se-content { padding: 14px; }
}
</style>
