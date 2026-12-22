<template>
  <div class="plaza-page">
    <div class="plaza-head">
      <div>
        <h2><i class="fas fa-bullhorn"></i> 会话广场</h2>
        <p class="plaza-desc">同事公开分享并经管理员审核的 AI 对话，点击卡片可查看完整快照（可见范围由管理员在角色管理中配置：本公司/本部门/全部用户）</p>
      </div>
      <div class="plaza-search">
        <el-input v-model="keyword" placeholder="搜索标题、简介或来源会话" clearable @keyup.enter="handleSearch">
          <template #prefix><i class="fas fa-search"></i></template>
          <template #append>
            <el-button @click="handleSearch">搜索</el-button>
          </template>
        </el-input>
      </div>
    </div>

    <div v-loading="loading" class="plaza-body">
      <div v-if="!loading && !items.length" class="plaza-empty">
        <i class="fas fa-inbox"></i>
        <div>暂无已公开的会话分享</div>
        <div class="plaza-empty-hint">在 AI 对话页分享会话后，可将分享提交至广场并等待管理员审核</div>
      </div>

      <div class="plaza-grid">
        <div v-for="item in items" :key="item.id" class="plaza-card" @click="openShare(item)">
          <div class="plaza-card-title">{{ item.title }}</div>
          <div v-if="item.description" class="plaza-card-desc">{{ item.description }}</div>
          <div v-else-if="item.ai_summary" class="plaza-card-desc">{{ item.ai_summary }}</div>
          <div class="plaza-card-meta">
            <span><i class="fas fa-user"></i> {{ item.sharer_name }}<template v-if="item.sharer_company"> · {{ item.sharer_company }}</template><template v-if="item.sharer_department">/{{ item.sharer_department }}</template></span>
            <span><i class="fas fa-eye"></i> {{ item.view_count }}</span>
            <span><i class="fas fa-clone"></i> {{ item.fork_count }}</span>
            <span>{{ formatTime(item.reviewed_at || item.created_at) }}</span>
          </div>
          <div class="plaza-card-footer">
            <span class="plaza-card-count">{{ item.block_count }} 段内容</span>
            <el-button type="primary" link size="small">查看分享</el-button>
          </div>
        </div>
      </div>

      <div v-if="total > perPage" class="plaza-pagination">
        <el-pagination
          v-model:current-page="page"
          :page-size="perPage"
          :total="total"
          layout="prev, pager, next, total"
          background
          @current-change="load"
        />
      </div>
    </div>

    <ShareViewerDialog v-model:visible="viewerVisible" :share-id="viewingShareId" @forked="onForked" />
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import api from '../api'
import ShareViewerDialog from '../components/share/ShareViewerDialog.vue'

const router = useRouter()
const loading = ref(false)
const items = ref([])
const total = ref(0)
const page = ref(1)
const perPage = 20
const keyword = ref('')
const viewerVisible = ref(false)
const viewingShareId = ref(null)

function formatTime(value) {
  if (!value) return ''
  return String(value).replace('T', ' ').slice(0, 16)
}

async function load() {
  loading.value = true
  try {
    const res = await api.share.plaza({ page: page.value, per_page: perPage, q: keyword.value.trim() || undefined })
    const data = res.data || {}
    items.value = data.items || []
    total.value = data.total || 0
  } catch {
    items.value = []
    total.value = 0
  } finally {
    loading.value = false
  }
}

function handleSearch() {
  page.value = 1
  load()
}

function openShare(item) {
  viewingShareId.value = item.id
  viewerVisible.value = true
  load()
}

function onForked(payload) {
  if (payload?.chat_id) {
    router.push({ path: '/ai-chat', query: { chat: payload.chat_id } })
  }
}

onMounted(load)
</script>

<style scoped>
.plaza-page {
  padding: 20px;
  max-width: 1200px;
  margin: 0 auto;
}
.plaza-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  gap: 16px;
  flex-wrap: wrap;
  margin-bottom: 18px;
}
.plaza-head h2 {
  margin: 0;
  font-size: 20px;
  color: #303133;
}
.plaza-head h2 i {
  color: var(--el-color-primary);
  margin-right: 8px;
}
.plaza-desc {
  margin: 6px 0 0;
  font-size: 13px;
  color: #909399;
}
.plaza-search {
  width: 340px;
  max-width: 100%;
}
.plaza-body {
  min-height: 300px;
}
.plaza-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 14px;
}
.plaza-card {
  background: #fff;
  border: 1px solid #ebeef5;
  border-radius: 12px;
  padding: 16px;
  cursor: pointer;
  transition: all 0.18s;
  display: flex;
  flex-direction: column;
  min-height: 150px;
}
.plaza-card:hover {
  border-color: var(--el-color-primary-light-5);
  box-shadow: 0 6px 20px rgba(64, 158, 255, 0.12);
  transform: translateY(-2px);
}
.plaza-card-title {
  font-size: 15px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 8px;
  line-height: 1.4;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.plaza-card-desc {
  font-size: 13px;
  color: #606266;
  line-height: 1.55;
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
  flex: 1;
}
.plaza-card-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 12px;
  font-size: 12px;
  color: #909399;
}
.plaza-card-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 10px;
  padding-top: 10px;
  border-top: 1px solid #f2f4f7;
}
.plaza-card-count {
  font-size: 12px;
  color: #a8abb2;
}
.plaza-empty {
  text-align: center;
  color: #909399;
  padding: 60px 0;
}
.plaza-empty i {
  font-size: 44px;
  color: #c0c4cc;
  margin-bottom: 10px;
}
.plaza-empty-hint {
  font-size: 12px;
  color: #b0b3b8;
  margin-top: 6px;
}
.plaza-pagination {
  display: flex;
  justify-content: center;
  margin-top: 20px;
}
</style>
