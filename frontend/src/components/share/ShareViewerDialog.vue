<template>
  <el-dialog
    :model-value="visible"
    :title="`会话分享 #${shareId || ''}`"
    width="860px"
    top="4vh"
    append-to-body
    destroy-on-close
    @update:model-value="(v) => emit('update:visible', v)"
  >
    <div v-if="loading" class="sv-loading">
      <el-icon class="is-loading"><Loading /></el-icon>
      <span>正在加载分享内容...</span>
    </div>
    <div v-else-if="errorMsg" class="sv-error">{{ errorMsg }}</div>
    <div v-else-if="share" class="sv-body">
      <div class="sv-toolbar">
        <el-button v-if="share.can_fork" type="primary" size="small" :loading="forking" @click="forkShare">
          <el-icon><FolderAdd /></el-icon>
          转存为我的会话
        </el-button>
        <el-button
          v-if="share.can_image_export"
          size="small"
          :loading="imageLoading"
          @click="exportImage"
        >
          <el-icon><Picture /></el-icon>
          生成图片
        </el-button>
        <el-button v-if="share.is_owner" size="small" type="danger" plain @click="revokeShare">
          撤销分享
        </el-button>
        <span class="sv-meta">
          浏览 {{ share.view_count || 0 }} 次 · 转存 {{ share.fork_count || 0 }} 次
          <template v-if="share.external?.enabled">
            · 外链有效至 {{ share.external.expires_at }}
          </template>
          <template v-if="share.is_plaza && share.plaza_status === 'pending'"> · 广场审核中</template>
          <template v-if="share.is_plaza && share.plaza_status === 'approved'"> · 已在会话广场展示</template>
        </span>
      </div>
      <div class="sv-transcript">
        <ShareTranscript
          :snapshot="share.snapshot"
          :hits="share.sensitive_hits"
          :ai-summary="share.ai_summary"
          :sharer-name="share.sharer_name"
        />
      </div>
    </div>
  </el-dialog>

  <ShareImageViewer
    v-model:visible="imageViewerVisible"
    :pages="imagePages"
    :trace-code="imageTraceCode"
    :loading="imageViewerLoading"
    :filename-prefix="`share-${shareId || 'ai'}`"
  />
</template>

<script setup>
import { ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Loading, FolderAdd, Picture } from '@element-plus/icons-vue'
import api from '../../api'
import ShareTranscript from './ShareTranscript.vue'
import ShareImageViewer from './ShareImageViewer.vue'
import { renderShareToImages } from '../../composables/useShareImage'

const props = defineProps({
  visible: { type: Boolean, default: false },
  shareId: { type: [Number, String], default: null },
})
const emit = defineEmits(['update:visible', 'forked', 'revoked'])
const router = useRouter()

const loading = ref(false)
const errorMsg = ref('')
const share = ref(null)
const forking = ref(false)
const imageLoading = ref(false)
const imageViewerVisible = ref(false)
const imageViewerLoading = ref(false)
const imagePages = ref([])
const imageTraceCode = ref('')

async function loadShare() {
  if (!props.shareId) return
  loading.value = true
  errorMsg.value = ''
  try {
    const res = await api.share.get(props.shareId)
    share.value = res.data || null
  } catch (e) {
    share.value = null
    errorMsg.value = e?.response?.data?.message || '加载失败，可能分享已撤回或无权查看'
  } finally {
    loading.value = false
  }
}

async function forkShare() {
  if (!share.value || forking.value) return
  forking.value = true
  try {
    const res = await api.share.fork(share.value.id)
    ElMessage.success('已转存为你的会话')
    emit('forked', res.data)
    emit('update:visible', false)
    if (res.data?.chat_id) {
      router.push({ path: '/ai-chat', query: { chat: res.data.chat_id } })
    }
  } catch {} finally {
    forking.value = false
  }
}

async function revokeShare() {
  try {
    await ElMessageBox.confirm('撤销后其他人将无法再查看该分享，确认撤销？', '撤销分享', {
      type: 'warning', confirmButtonText: '确认撤销', cancelButtonText: '取消',
    })
    await api.share.revoke(share.value.id)
    ElMessage.success('分享已撤销')
    emit('revoked', share.value.id)
    emit('update:visible', false)
  } catch {}
}

async function exportImage() {
  if (!share.value?.can_image_export) return
  try {
    await ElMessageBox.confirm(
      '导出图片将叠加水印与溯源码并记录审计日志，确认继续？',
      '图片导出确认',
      { type: 'warning', confirmButtonText: '确认导出', cancelButtonText: '取消' }
    )
  } catch {
    return
  }
  imageLoading.value = true
  try {
    const snapshot = share.value.snapshot
    const redacted = snapshot?.options?.redacted !== false
    const sharerName = snapshot?.sharer?.display_name || ''
    const firstPass = await renderShareToImages(snapshot, { sharerName, redacted, traceCode: '' })
    const logRes = await api.share.imageLog(share.value.id, {
      pages: firstPass.totalPages, redacted, template: 'card',
    })
    imageTraceCode.value = logRes.data?.trace_code || ''
    imageViewerLoading.value = true
    imagePages.value = []
    imageViewerVisible.value = true
    const finalPass = await renderShareToImages(snapshot, {
      sharerName, redacted, traceCode: imageTraceCode.value,
    })
    imagePages.value = finalPass.pages
  } catch {
    ElMessage.error('图片生成失败，请重试')
    imageViewerVisible.value = false
  } finally {
    imageLoading.value = false
    imageViewerLoading.value = false
  }
}

watch(() => props.visible, (val) => {
  if (val) loadShare()
})
</script>

<style scoped>
.sv-loading {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 60px 0;
  color: #6b7280;
}
.sv-error {
  padding: 50px 0;
  text-align: center;
  color: #b91c1c;
}
.sv-body {
  max-height: 72vh;
  overflow-y: auto;
}
.sv-toolbar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 12px;
  padding-bottom: 10px;
  border-bottom: 1px solid #eef2f7;
  position: sticky;
  top: 0;
  background: #fff;
  z-index: 2;
}
.sv-meta {
  margin-left: auto;
  font-size: 12px;
  color: #64748b;
}
.sv-transcript {
  padding: 2px 4px;
}
</style>
