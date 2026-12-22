<template>
  <div class="share-admin-page">
    <div class="sa-head">
      <h2><i class="fas fa-shield-alt"></i> 分享管理</h2>
      <p class="sa-desc">查看会话分享记录、图片导出审计日志，并审核会话广场投稿</p>
    </div>

    <el-tabs v-model="activeTab" @tab-change="onTabChange">
      <!-- 分享记录 -->
      <el-tab-pane label="分享记录" name="shares">
        <div class="sa-toolbar">
          <el-input v-model="shareQuery.q" placeholder="搜索来源标题 / 广场标题 / 分享码" clearable style="width: 280px" @keyup.enter="searchShares" />
          <el-select v-model="shareQuery.plaza_status" placeholder="广场状态" clearable style="width: 160px" @change="searchShares">
            <el-option label="未投稿" value="none" />
            <el-option label="待审核" value="pending" />
            <el-option label="已通过" value="approved" />
            <el-option label="已驳回" value="rejected" />
          </el-select>
          <el-button type="primary" @click="searchShares"><i class="fas fa-search"></i> 查询</el-button>
        </div>

        <el-table :data="shares.items" v-loading="shares.loading" border stripe>
          <el-table-column prop="id" label="ID" width="70" />
          <el-table-column prop="source_title" label="来源会话" min-width="180" show-overflow-tooltip />
          <el-table-column prop="sharer_name" label="分享人" width="110" />
          <el-table-column label="范围" width="90">
            <template #default="{ row }">
              {{ row.scope === 'session' ? '整会话' : '选中消息' }}
            </template>
          </el-table-column>
          <el-table-column prop="block_count" label="段数" width="70" />
          <el-table-column prop="view_count" label="浏览" width="70" />
          <el-table-column prop="image_export_count" label="图片导出" width="90" />
          <el-table-column prop="delivery_count" label="投递" width="70" />
          <el-table-column label="广场" width="100">
            <template #default="{ row }">
              <el-tag v-if="row.plaza_status && row.plaza_status !== 'none'" size="small" :type="plazaTagType(row.plaza_status)">
                {{ plazaStatusText(row.plaza_status) }}
              </el-tag>
              <span v-else class="sa-muted">-</span>
            </template>
          </el-table-column>
          <el-table-column label="外部链接" width="90">
            <template #default="{ row }">
              <el-tag v-if="row.external_enabled" size="small" type="success">已开启</el-tag>
              <span v-else class="sa-muted">-</span>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="90">
            <template #default="{ row }">
              <el-tag v-if="row.is_revoked" size="small" type="danger">已撤回</el-tag>
              <el-tag v-else size="small" type="success">有效</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="创建时间" width="150">
            <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
          </el-table-column>
          <el-table-column label="操作" width="90" fixed="right">
            <template #default="{ row }">
              <el-button type="primary" link size="small" @click="openDetail(row)">详情</el-button>
            </template>
          </el-table-column>
        </el-table>

        <div class="sa-pagination">
          <el-pagination
            v-model:current-page="shareQuery.page"
            :page-size="shareQuery.per_page"
            :total="shares.total"
            layout="prev, pager, next, total"
            background
            @current-change="loadShares"
          />
        </div>
      </el-tab-pane>

      <!-- 广场审核 -->
      <el-tab-pane label="广场审核" name="plaza">
        <div class="sa-toolbar">
          <el-button @click="loadPending"><i class="fas fa-sync-alt"></i> 刷新</el-button>
          <span class="sa-muted">共 {{ pendingList.length }} 条待审核投稿</span>
        </div>
        <el-empty v-if="!pendingLoading && !pendingList.length" description="暂无待审核的广场投稿" />
        <div v-loading="pendingLoading" class="sa-pending-list">
          <div v-for="item in pendingList" :key="item.id" class="sa-pending-card">
            <div class="sa-pending-main">
              <div class="sa-pending-title">{{ item.plaza_title || item.source_title }}</div>
              <div class="sa-pending-desc">{{ item.plaza_description || '（未填写简介）' }}</div>
              <div class="sa-pending-meta">
                <span>分享人：{{ item.sharer_name }}</span>
                <span>来源：{{ item.source_title }}</span>
                <span>{{ item.block_count }} 段</span>
                <span>{{ formatTime(item.created_at) }}</span>
                <span v-if="item.ai_summary" class="sa-pending-summary">AI 摘要：{{ item.ai_summary }}</span>
              </div>
              <div v-if="item.sensitive_hits?.length" class="sa-pending-hits">
                敏感信息：{{ item.sensitive_hits.map(h => `${h.label}(${h.sample})`).join('、') }}
              </div>
            </div>
            <div class="sa-pending-actions">
              <el-button size="small" @click="openDetail(item)">查看详情</el-button>
              <el-button type="success" size="small" :loading="reviewingId === item.id" @click="review(item, 'approved')">
                通过
              </el-button>
              <el-button type="danger" size="small" :disabled="reviewingId === item.id" @click="rejectShare(item)">
                驳回
              </el-button>
            </div>
          </div>
        </div>
      </el-tab-pane>

      <!-- 图片导出审计 -->
      <el-tab-pane label="图片导出审计" name="image">
        <div class="sa-toolbar">
          <el-button @click="loadImageAudits"><i class="fas fa-sync-alt"></i> 刷新</el-button>
          <span class="sa-muted">共 {{ audits.total }} 条导出记录</span>
        </div>
        <el-table :data="audits.items" v-loading="audits.loading" border stripe>
          <el-table-column prop="id" label="ID" width="70" />
          <el-table-column prop="source_title" label="来源会话" min-width="180" show-overflow-tooltip />
          <el-table-column prop="user_name" label="导出人" width="110" />
          <el-table-column prop="pages" label="页数" width="70" />
          <el-table-column label="脱敏" width="80">
            <template #default="{ row }">
              <el-tag size="small" :type="row.redacted ? 'success' : 'warning'">{{ row.redacted ? '已脱敏' : '未脱敏' }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="template" label="模板" width="80" />
          <el-table-column label="溯源码" width="180">
            <template #default="{ row }">
              <span class="sa-trace">{{ row.trace_code }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="ip_address" label="IP" width="140" />
          <el-table-column label="导出时间" width="160">
            <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
          </el-table-column>
        </el-table>
        <div class="sa-pagination">
          <el-pagination
            v-model:current-page="auditsPage"
            :page-size="20"
            :total="audits.total"
            layout="prev, pager, next, total"
            background
            @current-change="loadImageAudits"
          />
        </div>
      </el-tab-pane>
    </el-tabs>

    <!-- 分享详情 -->
    <el-dialog v-model="detailVisible" title="分享详情" width="760px" append-to-body>
      <div v-if="detail" class="sa-detail">
        <el-descriptions :column="2" border size="small">
          <el-descriptions-item label="分享 ID">{{ detail.id }}</el-descriptions-item>
          <el-descriptions-item label="分享码">{{ detail.share_token }}</el-descriptions-item>
          <el-descriptions-item label="来源会话">{{ detail.source_title }}</el-descriptions-item>
          <el-descriptions-item label="分享人">{{ detail.sharer_name }}</el-descriptions-item>
          <el-descriptions-item label="范围">{{ detail.scope === 'session' ? '整个会话' : '选中消息' }}</el-descriptions-item>
          <el-descriptions-item label="创建时间">{{ formatTime(detail.created_at) }}</el-descriptions-item>
          <el-descriptions-item label="状态">{{ detail.is_revoked ? '已撤回' : '有效' }}</el-descriptions-item>
          <el-descriptions-item label="广场">
            {{ detail.is_plaza ? `${plazaStatusText(detail.plaza_status)}（${detail.plaza_title}）` : '未投稿' }}
          </el-descriptions-item>
          <el-descriptions-item label="内容规模">{{ detail.block_count }} 段 / {{ detail.char_count }} 字</el-descriptions-item>
          <el-descriptions-item label="浏览 / 转存">{{ detail.view_count }} / {{ detail.fork_count }}</el-descriptions-item>
          <el-descriptions-item label="外链">
            <template v-if="detail.external_enabled">
              已开启 · 查看 {{ detail.external_views }} / {{ detail.external_max_views || '不限' }} · 到期 {{ formatTime(detail.external_expires_at) }}
            </template>
            <template v-else>未开启</template>
          </el-descriptions-item>
          <el-descriptions-item label="分享选项">
            {{ detail.options?.redacted !== false ? '自动脱敏' : '未脱敏' }} /
            {{ detail.options?.include_tools ? '含工具' : '隐藏工具' }} /
            {{ detail.options?.include_thinking ? '含思考' : '隐藏思考' }}
          </el-descriptions-item>
        </el-descriptions>

        <div v-if="detail.sensitive_hits?.length" class="sa-detail-block">
          <div class="sa-detail-title">敏感命中（已脱敏样本）</div>
          <div class="sa-detail-hits">
            <el-tag v-for="(h, i) in detail.sensitive_hits" :key="i" size="small" type="warning">
              {{ h.label }}：{{ h.sample }}
            </el-tag>
          </div>
        </div>

        <div class="sa-detail-block">
          <div class="sa-detail-title">图片导出日志（{{ detail.image_logs?.length || 0 }}）</div>
          <el-table v-if="detail.image_logs?.length" :data="detail.image_logs" size="small" border>
            <el-table-column prop="user_name" label="导出人" width="110" />
            <el-table-column prop="pages" label="页数" width="70" />
            <el-table-column prop="template" label="模板" width="80" />
            <el-table-column prop="trace_code" label="溯源码" min-width="170" />
            <el-table-column prop="ip_address" label="IP" width="130" />
            <el-table-column label="时间" width="150">
              <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
            </el-table-column>
          </el-table>
          <div v-else class="sa-muted">暂无图片导出记录</div>
        </div>

        <div class="sa-detail-block">
          <div class="sa-detail-title">外部访问日志（{{ detail.external_logs?.length || 0 }}）</div>
          <el-table v-if="detail.external_logs?.length" :data="detail.external_logs" size="small" border>
            <el-table-column prop="action" label="动作" width="120">
              <template #default="{ row }">
                {{ row.action === 'password_fail' ? '密码错误' : row.action === 'view' ? '访问' : row.action }}
              </template>
            </el-table-column>
            <el-table-column prop="ip_address" label="IP" width="140" />
            <el-table-column prop="user_agent" label="User-Agent" min-width="220" show-overflow-tooltip />
            <el-table-column label="时间" width="150">
              <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
            </el-table-column>
          </el-table>
          <div v-else class="sa-muted">暂无外部访问记录</div>
        </div>
      </div>
    </el-dialog>

    <el-dialog v-model="rejectVisible" title="驳回广场投稿" width="460px" append-to-body>
      <el-input v-model="rejectReason" type="textarea" :rows="3" placeholder="请填写驳回理由（将展示给分享人）" maxlength="300" />
      <template #footer>
        <el-button @click="rejectVisible = false">取消</el-button>
        <el-button type="danger" :loading="reviewingId === rejectingId" @click="confirmReject">确认驳回</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import api from '../api'

const activeTab = ref('shares')

const shares = reactive({ items: [], total: 0, loading: false })
const shareQuery = reactive({ page: 1, per_page: 20, q: '', plaza_status: '' })

const pendingList = ref([])
const pendingLoading = ref(false)
const reviewingId = ref(null)
const rejectingId = ref(null)
const rejectVisible = ref(false)
const rejectReason = ref('')

const audits = reactive({ items: [], total: 0, loading: false })
const auditsPage = ref(1)

const detailVisible = ref(false)
const detail = ref(null)

function formatTime(value) {
  if (!value) return '-'
  return String(value).replace('T', ' ').slice(0, 19)
}

function plazaStatusText(status) {
  return { none: '未投稿', pending: '待审核', approved: '已通过', rejected: '已驳回' }[status] || status || '-'
}

function plazaTagType(status) {
  return { pending: 'warning', approved: 'success', rejected: 'danger' }[status] || 'info'
}

async function loadShares() {
  shares.loading = true
  try {
    const res = await api.share.adminShares({
      page: shareQuery.page,
      per_page: shareQuery.per_page,
      q: shareQuery.q.trim() || undefined,
      plaza_status: shareQuery.plaza_status || undefined,
    })
    const data = res.data || {}
    shares.items = data.items || []
    shares.total = data.total || 0
  } catch {
    shares.items = []
    shares.total = 0
  } finally {
    shares.loading = false
  }
}

function searchShares() {
  shareQuery.page = 1
  loadShares()
}

async function loadPending() {
  pendingLoading.value = true
  try {
    const res = await api.share.adminPendingPlaza()
    pendingList.value = res.data || []
  } catch {
    pendingList.value = []
  } finally {
    pendingLoading.value = false
  }
}

async function review(item, status) {
  reviewingId.value = item.id
  try {
    await api.share.adminReviewPlaza(item.id, { status })
    ElMessage.success('审核已通过')
    await loadPending()
    loadShares()
  } catch {} finally {
    reviewingId.value = null
  }
}

function rejectShare(item) {
  rejectingId.value = item.id
  rejectReason.value = ''
  rejectVisible.value = true
}

async function confirmReject() {
  if (!rejectingId.value) return
  const reason = rejectReason.value.trim()
  if (!reason) {
    ElMessage.warning('请填写驳回理由')
    return
  }
  reviewingId.value = rejectingId.value
  try {
    await api.share.adminReviewPlaza(rejectingId.value, { status: 'rejected', reason })
    ElMessage.success('已驳回')
    rejectVisible.value = false
    await loadPending()
    loadShares()
  } catch {} finally {
    reviewingId.value = null
  }
}

async function loadImageAudits() {
  audits.loading = true
  try {
    const res = await api.share.adminImageAudits({ page: auditsPage.value, per_page: 20 })
    const data = res.data || {}
    audits.items = data.items || []
    audits.total = data.total || 0
  } catch {
    audits.items = []
    audits.total = 0
  } finally {
    audits.loading = false
  }
}

async function openDetail(row) {
  try {
    const res = await api.share.adminShareDetail(row.id)
    detail.value = res.data
    detailVisible.value = true
  } catch {}
}

function onTabChange(name) {
  if (name === 'shares' && !shares.items.length) loadShares()
  if (name === 'plaza') loadPending()
  if (name === 'image' && !audits.items.length) loadImageAudits()
}

onMounted(() => {
  loadShares()
})
</script>

<style scoped>
.share-admin-page {
  padding: 20px;
  max-width: 1400px;
  margin: 0 auto;
}
.sa-head h2 {
  margin: 0;
  font-size: 20px;
  color: #303133;
}
.sa-head h2 i {
  color: var(--el-color-primary);
  margin-right: 8px;
}
.sa-desc {
  margin: 6px 0 14px;
  font-size: 13px;
  color: #909399;
}
.sa-toolbar {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 12px;
  flex-wrap: wrap;
}
.sa-pagination {
  display: flex;
  justify-content: flex-end;
  margin-top: 14px;
}
.sa-muted {
  color: #909399;
  font-size: 12px;
}
.sa-trace {
  font-family: monospace;
  font-size: 12px;
  color: #606266;
}
.sa-pending-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.sa-pending-card {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  background: #fff;
  border: 1px solid #ebeef5;
  border-radius: 10px;
  padding: 14px;
}
.sa-pending-main {
  flex: 1;
  min-width: 0;
}
.sa-pending-title {
  font-size: 15px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 6px;
}
.sa-pending-desc {
  font-size: 13px;
  color: #606266;
  margin-bottom: 8px;
  white-space: pre-wrap;
}
.sa-pending-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  font-size: 12px;
  color: #909399;
}
.sa-pending-summary {
  width: 100%;
  color: #606266;
}
.sa-pending-hits {
  margin-top: 8px;
  font-size: 12px;
  color: #e6a23c;
}
.sa-pending-actions {
  display: flex;
  flex-direction: column;
  gap: 8px;
  flex-shrink: 0;
}
.sa-detail-block {
  margin-top: 16px;
}
.sa-detail-title {
  font-size: 13px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 8px;
}
.sa-detail-hits {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
</style>
