<template>
  <el-dialog
    :model-value="visible"
    title="分享会话"
    width="880px"
    top="4vh"
    append-to-body
    :close-on-click-modal="false"
    @update:model-value="onVisibleChange"
  >
    <div class="sd-wrap">
      <template v-if="phase === 'compose'">
        <div class="sd-source">
          <div class="sd-source-title">
            <i class="fas fa-comments"></i>
            <span>{{ chatTitle || preview?.source_title || 'AI 对话' }}</span>
          </div>
          <el-tag size="small" :type="scope === 'session' ? 'primary' : 'success'">
            {{ scope === 'session' ? '分享整个会话' : `分享选中的 ${messageIds.length} 条消息` }}
          </el-tag>
        </div>

        <div class="sd-section">
          <div class="sd-section-title">接收人（内部消息）</div>
          <div v-if="!canUseIm" class="sd-hint warn">你暂未开通内部消息功能，只能生成外部分享链接/图片。</div>
          <div v-else class="sd-recipients">
            <div class="sd-recipient-col">
              <div class="sd-col-head">
                <span>同事</span>
                <el-input v-model="contactKeyword" size="small" placeholder="搜索姓名/账号" clearable style="width: 150px" />
              </div>
              <div class="sd-list">
                <div v-if="!filteredContacts.length" class="sd-empty">暂无可选同事</div>
                <div
                  v-for="c in filteredContacts"
                  :key="c.id"
                  class="sd-list-item"
                  :class="{ active: selectedRecipientIds.includes(c.id) }"
                  @click="toggleRecipient(c.id)"
                >
                  <el-checkbox :model-value="selectedRecipientIds.includes(c.id)" @click.stop @change="toggleRecipient(c.id)" />
                  <span class="sd-online-dot" :class="{ online: c.online }"></span>
                  <span class="sd-item-name">{{ c.display_name }}</span>
                  <span class="sd-item-sub">{{ c.role_name }}</span>
                  <button class="sd-star" :class="{ starred: c.starred }" title="星标/常用人员" @click.stop="toggleStar(c)">
                    {{ c.starred ? '★' : '☆' }}
                  </button>
                </div>
              </div>
            </div>

            <div class="sd-recipient-col">
              <div class="sd-col-head">
                <span>群聊</span>
                <span class="sd-col-tip">已选 {{ selectedRecipientIds.length + selectedConversationIds.length }}</span>
              </div>
              <div class="sd-list">
                <div v-if="!groups.length" class="sd-empty">暂无群聊</div>
                <div
                  v-for="g in groups"
                  :key="g.id"
                  class="sd-list-item"
                  :class="{ active: selectedConversationIds.includes(g.id) }"
                  @click="toggleConversation(g.id)"
                >
                  <el-checkbox :model-value="selectedConversationIds.includes(g.id)" @click.stop @change="toggleConversation(g.id)" />
                  <span class="sd-item-name">{{ g.title }}</span>
                  <span class="sd-item-sub">{{ g.member_count }} 人</span>
                </div>
              </div>
            </div>
          </div>
          <el-input
            v-if="canUseIm && (selectedRecipientIds.length || selectedConversationIds.length)"
            v-model="note"
            size="small"
            maxlength="200"
            show-word-limit
            placeholder="附言（可选），会显示在分享卡片上"
            style="margin-top: 10px"
          />
        </div>

        <div class="sd-section">
          <div class="sd-section-title">内容选项</div>
          <div class="sd-options">
            <el-switch v-model="options.include_thinking" active-text="包含思考过程" />
            <el-switch v-model="options.include_tools" active-text="包含工具调用详情" />
            <el-switch v-model="options.redact" active-text="自动脱敏敏感信息" />
            <el-switch v-model="options.ai_summary" active-text="生成 AI 摘要" />
          </div>
          <div class="sd-hint">
            默认不包含思考过程与工具详情；开启“自动脱敏”后手机号、身份证、银行卡、密钥、数据库连接等会被自动打码。
          </div>
        </div>

        <div class="sd-section">
          <div class="sd-section-title">
            内容预览
            <span v-if="preview" class="sd-preview-count">{{ preview.block_count }} 段 · {{ preview.char_count }} 字</span>
            <el-button text size="small" :loading="previewLoading" @click="loadPreview">刷新预览</el-button>
          </div>
          <div v-if="hits.length" class="sd-hits">
            检测到 {{ hits.length }} 处敏感信息：{{ hits.slice(0, 4).map(h => h.label || h.type).join('、') }}{{ hits.length > 4 ? ' 等' : '' }}
          </div>
          <div class="sd-preview">
            <div v-if="previewLoading" class="sd-empty">正在生成预览...</div>
            <ShareTranscript v-else :snapshot="preview?.snapshot" :hits="hits" :show-sensitive="true" />
          </div>
        </div>
      </template>

      <template v-else>
        <div class="sd-result">
          <div class="sd-result-head">
            <el-icon color="#059669"><CircleCheckFilled /></el-icon>
            <span>分享已创建（编号 #{{ createdShare?.id }}）</span>
            <el-tag size="small" type="success">{{ createdShare?.source_title || chatTitle }}</el-tag>
          </div>

          <div class="sd-result-grid">
            <div class="sd-card">
              <div class="sd-card-title">外部临时链接</div>
              <template v-if="!externalLink">
                <div class="sd-hint">生成免登录链接，可设置访问密码、有效期与最大查看次数（访问行为会被记录审计）。</div>
                <div class="sd-form-row">
                  <el-input v-model="externalForm.password" size="small" placeholder="访问密码（可选）" clearable />
                  <el-input-number v-model="externalForm.expire_days" size="small" :min="1" :max="30" controls-position="right" />
                  <span class="sd-unit">天</span>
                </div>
                <div class="sd-form-row">
                  <el-input-number v-model="externalForm.max_views" size="small" :min="0" :max="9999" controls-position="right" />
                  <span class="sd-unit">最大查看次数（0 不限）</span>
                  <el-button size="small" type="primary" :loading="externalLoading" @click="createExternalLink">生成链接</el-button>
                </div>
              </template>
              <template v-else>
                <div class="sd-link-row">
                  <el-input :model-value="externalUrl" size="small" readonly />
                  <el-button size="small" @click="copyText(externalUrl)">复制</el-button>
                </div>
                <div class="sd-hint">
                  {{ externalLink.requires_password ? `访问密码：${externalForm.password || '已设置'} · ` : '无需密码 · ' }}
                  有效期至 {{ externalLink.expires_at }} · 最大查看 {{ externalLink.max_views || '不限' }} 次
                </div>
                <el-button size="small" type="danger" plain @click="disableExternalLink">关闭外链</el-button>
              </template>
            </div>

            <div class="sd-card">
              <div class="sd-card-title">以图片形式分享给外部用户</div>
              <div class="sd-hint">
                前端离屏渲染，自动叠加水印与溯源码，并记录导出审计日志。适用于内网 HTTP 环境（剪贴板不可用时可用下载/右键复制）。
              </div>
              <el-tooltip
                :disabled="canImageExport"
                content="需管理员在“角色管理”中为你的角色授予“图片导出”按钮权限 chat_image_export"
                placement="top"
              >
                <span>
                  <el-button
                    size="small"
                    type="primary"
                    :disabled="!canImageExport"
                    :loading="imageLoading"
                    @click="exportImage"
                  >
                    <el-icon><Picture /></el-icon>
                    生成分享图片
                  </el-button>
                </span>
              </el-tooltip>
            </div>

            <div class="sd-card">
              <div class="sd-card-title">投稿到会话广场</div>
              <template v-if="createdShare?.is_plaza && createdShare?.plaza_status === 'pending'">
                <div class="sd-hint">已提交审核，等待管理员审核通过后将在会话广场展示。</div>
                <el-button size="small" plain @click="withdrawPlaza">撤回投稿</el-button>
              </template>
              <template v-else-if="createdShare?.is_plaza && createdShare?.plaza_status === 'approved'">
                <div class="sd-hint">已通过审核并在会话广场展示。</div>
              </template>
              <template v-else>
                <el-input v-model="plazaForm.title" size="small" placeholder="广场标题（默认使用会话标题）" style="margin-bottom: 8px" />
                <el-input v-model="plazaForm.description" type="textarea" :rows="2" size="small" placeholder="一句话介绍（可选）" />
                <el-button size="small" type="primary" style="margin-top: 8px" :loading="plazaLoading" @click="submitPlaza">
                  提交审核
                </el-button>
              </template>
            </div>

            <div class="sd-card">
              <div class="sd-card-title">分享状态</div>
              <div class="sd-hint">已发送给 {{ createdShare?.deliveries?.length || 0 }} 个内部对象；查看次数 {{ createdShare?.view_count || 0 }} 次。</div>
              <el-button size="small" type="danger" plain @click="revokeShare">撤销此分享</el-button>
            </div>
          </div>
        </div>
      </template>
    </div>

    <template #footer>
      <template v-if="phase === 'compose'">
        <el-button @click="onVisibleChange(false)">取消</el-button>
        <el-button :loading="previewLoading" @click="loadPreview">刷新预览</el-button>
        <el-button :loading="creating" @click="createShare(false)">生成链接 / 导出图片</el-button>
        <el-button
          type="primary"
          :loading="creating"
          :disabled="!canUseIm || totalTargets === 0"
          @click="createShare(true)"
        >
          发送给内部同事（{{ totalTargets }}）
        </el-button>
      </template>
      <template v-else>
        <el-button type="primary" @click="onVisibleChange(false)">完成</el-button>
      </template>
    </template>
  </el-dialog>

  <ShareImageViewer
    v-model:visible="imageViewerVisible"
    :pages="imagePages"
    :trace-code="imageTraceCode"
    :loading="imageViewerLoading"
    :filename-prefix="`share-${createdShare?.id || 'ai'}`"
  />
</template>

<script setup>
import { ref, reactive, computed, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { ChatDotRound, CircleCheckFilled, Picture } from '@element-plus/icons-vue'
import api from '../../api'
import ShareTranscript from './ShareTranscript.vue'
import ShareImageViewer from './ShareImageViewer.vue'
import { renderShareToImages } from '../../composables/useShareImage'

const props = defineProps({
  visible: { type: Boolean, default: false },
  chatId: { type: [Number, String], default: null },
  chatTitle: { type: String, default: '' },
  scope: { type: String, default: 'session' },
  messageIds: { type: Array, default: () => [] },
})
const emit = defineEmits(['update:visible', 'sent'])

const phase = ref('compose')
const options = reactive({
  include_tools: false,
  include_thinking: false,
  redact: true,
  ai_summary: false,
})
const preview = ref(null)
const previewLoading = ref(false)
const hits = computed(() => preview.value?.sensitive_hits || [])
const contacts = ref([])
const groups = ref([])
const contactKeyword = ref('')
const selectedRecipientIds = ref([])
const selectedConversationIds = ref([])
const note = ref('')
const creating = ref(false)
const settings = ref({ can_image_export: false, can_use_im: false, max_recipients: 50 })
const canUseIm = computed(() => !!settings.value.can_use_im)
const canImageExport = computed(() => !!settings.value.can_image_export)
const totalTargets = computed(() => selectedRecipientIds.value.length + selectedConversationIds.value.length)

const filteredContacts = computed(() => {
  const kw = contactKeyword.value.trim().toLowerCase()
  const list = [...contacts.value]
  if (kw) {
    return list.filter(c =>
      (c.display_name || '').toLowerCase().includes(kw) ||
      (c.username || '').toLowerCase().includes(kw)
    )
  }
  return list
})

// ---------------- result phase ----------------
const createdShare = ref(null)
const externalLink = ref(null)
const externalLoading = ref(false)
const externalForm = reactive({ password: '', expire_days: 7, max_views: 0 })
const externalUrl = computed(() => {
  if (!externalLink.value) return ''
  return `${window.location.origin}/share/${externalLink.value.token}`
})
const plazaForm = reactive({ title: '', description: '' })
const plazaLoading = ref(false)
const imageLoading = ref(false)
const imageViewerVisible = ref(false)
const imageViewerLoading = ref(false)
const imagePages = ref([])
const imageTraceCode = ref('')

let previewTimer = null

function resetAll() {
  phase.value = 'compose'
  Object.assign(options, { include_tools: false, include_thinking: false, redact: true, ai_summary: false })
  preview.value = null
  selectedRecipientIds.value = []
  selectedConversationIds.value = []
  contactKeyword.value = ''
  note.value = ''
  createdShare.value = null
  externalLink.value = null
  Object.assign(externalForm, { password: '', expire_days: 7, max_views: 0 })
  Object.assign(plazaForm, { title: '', description: '' })
  imagePages.value = []
  imageTraceCode.value = ''
  imageViewerVisible.value = false
}

function onVisibleChange(val) {
  emit('update:visible', val)
}

async function initData() {
  try {
    const res = await api.im.settings()
    if (res.data) settings.value = { ...settings.value, ...res.data }
  } catch {}
  await Promise.all([loadContacts(), loadGroups()])
  await loadPreview()
}

async function loadContacts() {
  try {
    const res = await api.im.contacts()
    contacts.value = res.data || []
  } catch {}
}

async function loadGroups() {
  try {
    const res = await api.im.conversations()
    groups.value = (res.data || []).filter(c => c.type === 'group')
  } catch {}
}

function buildPayload(extra = {}) {
  return {
    scope: props.scope,
    chat_id: props.chatId,
    message_ids: props.scope === 'messages' ? props.messageIds : undefined,
    options: { ...options },
    ...extra,
  }
}

async function loadPreview() {
  if (!props.chatId) return
  previewLoading.value = true
  try {
    const res = await api.share.preview(props.chatId, buildPayload())
    preview.value = res.data || null
  } catch {
    preview.value = null
  } finally {
    previewLoading.value = false
  }
}

function schedulePreview() {
  if (!props.visible || phase.value !== 'compose') return
  clearTimeout(previewTimer)
  previewTimer = setTimeout(() => loadPreview(), 400)
}

function toggleRecipient(id) {
  const idx = selectedRecipientIds.value.indexOf(id)
  if (idx >= 0) selectedRecipientIds.value.splice(idx, 1)
  else selectedRecipientIds.value.push(id)
}

function toggleConversation(id) {
  const idx = selectedConversationIds.value.indexOf(id)
  if (idx >= 0) selectedConversationIds.value.splice(idx, 1)
  else selectedConversationIds.value.push(id)
}

async function toggleStar(contact) {
  try {
    const res = await api.im.starContact(contact.id, !contact.starred)
    contact.starred = res.data?.starred ?? !contact.starred
  } catch {}
}

async function createShare(sendInternal) {
  if (creating.value) return
  if (sendInternal && totalTargets.value === 0) {
    ElMessage.warning('请选择至少一位同事或一个群聊')
    return
  }
  if (sendInternal && totalTargets.value > (settings.value.max_recipients || 50)) {
    ElMessage.warning(`一次最多发送给 ${settings.value.max_recipients || 50} 个对象`)
    return
  }
  creating.value = true
  try {
    const payload = buildPayload({
      recipient_ids: sendInternal ? selectedRecipientIds.value : [],
      conversation_ids: sendInternal ? selectedConversationIds.value : [],
      note: sendInternal ? note.value : '',
    })
    const res = await api.share.create(props.chatId, payload)
    createdShare.value = res.data
    if (sendInternal) {
      ElMessage.success(`已分享给 ${(res.data?.deliveries || []).length} 个内部对象`)
      emit('sent', res.data)
      emit('update:visible', false)
      return
    }
    await loadPreview()
    phase.value = 'result'
  } catch {} finally {
    creating.value = false
  }
}

function copyText(text) {
  if (navigator.clipboard?.writeText) {
    navigator.clipboard.writeText(text).then(() => ElMessage.success('已复制')).catch(() => fallbackCopy(text))
  } else {
    fallbackCopy(text)
  }
}

function fallbackCopy(text) {
  const input = document.createElement('input')
  input.value = text
  document.body.appendChild(input)
  input.select()
  try {
    document.execCommand('copy')
    ElMessage.success('已复制')
  } catch {
    ElMessage.warning('复制失败，请手动复制')
  }
  document.body.removeChild(input)
}

async function createExternalLink() {
  if (!createdShare.value) return
  externalLoading.value = true
  try {
    const res = await api.share.createExternalLink(createdShare.value.id, {
      password: externalForm.password,
      expire_days: externalForm.expire_days,
      max_views: externalForm.max_views,
    })
    externalLink.value = res.data
    ElMessage.success('外部链接已生成')
  } catch {} finally {
    externalLoading.value = false
  }
}

async function disableExternalLink() {
  if (!createdShare.value) return
  try {
    await api.share.deleteExternalLink(createdShare.value.id)
    externalLink.value = null
    ElMessage.success('外部链接已关闭')
  } catch {}
}

async function submitPlaza() {
  if (!createdShare.value) return
  plazaLoading.value = true
  try {
    const res = await api.share.submitPlaza(createdShare.value.id, {
      title: plazaForm.title,
      description: plazaForm.description,
    })
    createdShare.value = { ...createdShare.value, ...res.data }
    ElMessage.success('已提交审核')
  } catch {} finally {
    plazaLoading.value = false
  }
}

async function withdrawPlaza() {
  if (!createdShare.value) return
  try {
    const res = await api.share.withdrawPlaza(createdShare.value.id)
    createdShare.value = { ...createdShare.value, ...res.data }
    ElMessage.success('已撤回投稿')
  } catch {}
}

async function revokeShare() {
  if (!createdShare.value) return
  try {
    await ElMessageBox.confirm('撤销后内部同事与外部链接将无法再查看该分享，确认撤销？', '撤销分享', {
      type: 'warning', confirmButtonText: '确认撤销', cancelButtonText: '取消',
    })
    await api.share.revoke(createdShare.value.id)
    ElMessage.success('分享已撤销')
    emit('update:visible', false)
  } catch {}
}

async function exportImage() {
  if (!canImageExport.value) return
  if (!preview.value?.snapshot) {
    ElMessage.warning('暂无可导出的内容')
    return
  }
  try {
    await ElMessageBox.confirm(
      '导出图片将自动叠加水印与溯源码，并记录导出审计日志（包含导出人、时间、IP）。确认继续？',
      '图片导出确认',
      { type: 'warning', confirmButtonText: '确认导出', cancelButtonText: '取消' }
    )
  } catch {
    return
  }
  imageLoading.value = true
  try {
    const snapshot = preview.value.snapshot
    const sharerName = snapshot?.sharer?.display_name || ''
    // 第一遍渲染计算页数
    const firstPass = await renderShareToImages(snapshot, {
      sharerName, redacted: options.redact, traceCode: '',
    })
    const logRes = await api.share.imageLog(createdShare.value.id, {
      pages: firstPass.totalPages,
      redacted: options.redact,
      template: 'card',
    })
    const traceCode = logRes.data?.trace_code || ''
    imageTraceCode.value = traceCode
    // 带溯源码重新渲染
    imageViewerLoading.value = true
    imagePages.value = []
    imageViewerVisible.value = true
    const finalPass = await renderShareToImages(snapshot, {
      sharerName, redacted: options.redact, traceCode,
    })
    imagePages.value = finalPass.pages
  } catch (e) {
    ElMessage.error('图片生成失败，请重试')
    imageViewerVisible.value = false
  } finally {
    imageLoading.value = false
    imageViewerLoading.value = false
  }
}

watch(() => props.visible, (val) => {
  if (val) {
    resetAll()
    initData()
  }
})

watch(options, () => schedulePreview(), { deep: true })
</script>

<style scoped>
.sd-wrap {
  max-height: 68vh;
  overflow-y: auto;
  padding-right: 4px;
}
.sd-source {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  padding: 10px 12px;
  background: #f8fafc;
  border-radius: 8px;
  margin-bottom: 14px;
}
.sd-source-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-weight: 600;
  color: #1f2937;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.sd-section {
  margin-bottom: 16px;
}
.sd-section-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-weight: 600;
  color: #111827;
  margin-bottom: 8px;
  font-size: 14px;
}
.sd-preview-count {
  font-weight: 400;
  font-size: 12px;
  color: #94a3b8;
}
.sd-recipients {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}
.sd-recipient-col {
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  overflow: hidden;
}
.sd-col-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 10px;
  background: #f8fafc;
  border-bottom: 1px solid #eef2f7;
  font-size: 13px;
  font-weight: 600;
  color: #334155;
}
.sd-col-tip {
  font-weight: 400;
  font-size: 12px;
  color: #64748b;
}
.sd-list {
  max-height: 200px;
  overflow-y: auto;
  padding: 4px;
}
.sd-list-item {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 5px 8px;
  border-radius: 6px;
  cursor: pointer;
  font-size: 13px;
}
.sd-list-item:hover {
  background: #f1f5f9;
}
.sd-list-item.active {
  background: #eff6ff;
}
.sd-online-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #cbd5e1;
  flex-shrink: 0;
}
.sd-online-dot.online {
  background: #22c55e;
}
.sd-item-name {
  color: #1f2937;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.sd-item-sub {
  margin-left: auto;
  font-size: 11px;
  color: #94a3b8;
  white-space: nowrap;
}
.sd-star {
  border: none;
  background: transparent;
  cursor: pointer;
  color: #cbd5e1;
  font-size: 15px;
  padding: 0 2px;
  line-height: 1;
}
.sd-star.starred {
  color: #f59e0b;
}
.sd-empty {
  padding: 20px 10px;
  text-align: center;
  color: #94a3b8;
  font-size: 12px;
}
.sd-options {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  align-items: center;
}
.sd-hint {
  font-size: 12px;
  color: #6b7280;
  margin-top: 6px;
  line-height: 1.6;
}
.sd-hint.warn {
  color: #b45309;
  background: #fffbeb;
  padding: 6px 10px;
  border-radius: 6px;
}
.sd-hits {
  padding: 6px 10px;
  margin-bottom: 8px;
  background: #fef2f2;
  color: #b91c1c;
  border-radius: 6px;
  font-size: 12px;
}
.sd-preview {
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  padding: 14px;
  max-height: 260px;
  overflow-y: auto;
  background: #fff;
}
.sd-result-head {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 15px;
  font-weight: 600;
  color: #065f46;
  margin-bottom: 14px;
}
.sd-result-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}
.sd-card {
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  padding: 12px;
}
.sd-card-title {
  font-weight: 600;
  color: #1f2937;
  margin-bottom: 6px;
  font-size: 13px;
}
.sd-form-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 8px;
  flex-wrap: wrap;
}
.sd-unit {
  font-size: 12px;
  color: #64748b;
}
.sd-link-row {
  display: flex;
  gap: 6px;
  margin-bottom: 6px;
}
@media (max-width: 768px) {
  .sd-result-grid,
  .sd-recipients {
    grid-template-columns: 1fr;
  }
}
</style>
