<template>
  <el-dialog
    :model-value="visible"
    title="分享图片预览"
    width="760px"
    top="4vh"
    append-to-body
    destroy-on-close
    @update:model-value="(v) => emit('update:visible', v)"
  >
    <div v-if="loading" class="siv-loading">
      <el-icon class="is-loading"><Loading /></el-icon>
      <span>正在离屏渲染并添加水印...</span>
    </div>
    <div v-else class="siv-body">
      <div class="siv-tip">
        <span>图片为前端离屏渲染，已叠加水印与溯源码 <b>{{ traceCode }}</b>，本次导出已记录审计日志。</span>
      </div>
      <div class="siv-toolbar">
        <el-button type="primary" size="small" @click="copyCurrent">
          <el-icon><CopyDocument /></el-icon>
          复制当前页
        </el-button>
        <el-button size="small" @click="downloadCurrent">下载当前页</el-button>
        <el-button size="small" @click="downloadAll">下载全部 ({{ pages.length }} 页)</el-button>
      </div>
      <div class="siv-pages">
        <div v-for="(page, idx) in pages" :key="idx" class="siv-page">
          <div class="siv-page-label">第 {{ idx + 1 }} / {{ pages.length }} 页</div>
          <img :src="page" alt="分享图片" />
        </div>
      </div>
      <div v-if="!clipboardSupported" class="siv-fallback">
        当前为 HTTP 非安全上下文，浏览器不支持直接复制图片到剪贴板，请点击“下载当前页”后发送，或在图片上右键选择“复制图像”。
      </div>
    </div>
  </el-dialog>
</template>

<script setup>
import { ref, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { Loading, CopyDocument } from '@element-plus/icons-vue'
import { copyImageToClipboard, downloadDataUrl } from '../../composables/useShareImage'

const props = defineProps({
  visible: { type: Boolean, default: false },
  pages: { type: Array, default: () => [] },
  traceCode: { type: String, default: '' },
  loading: { type: Boolean, default: false },
  filenamePrefix: { type: String, default: 'ai-share' },
})
const emit = defineEmits(['update:visible'])

const currentIndex = ref(0)
const clipboardSupported = computed(() => {
  return typeof window !== 'undefined' && window.isSecureContext !== false &&
    !!navigator.clipboard && typeof window.ClipboardItem !== 'undefined'
})

async function copyCurrent() {
  const target = props.pages[currentIndex.value] || props.pages[0]
  if (!target) return
  const ok = await copyImageToClipboard(target)
  if (ok) {
    ElMessage.success('已复制到剪贴板')
  } else {
    ElMessage.warning('当前环境不支持剪贴板复制，请使用下载或在图片上右键复制')
  }
}

function downloadCurrent() {
  const target = props.pages[currentIndex.value] || props.pages[0]
  if (!target) return
  downloadDataUrl(target, `${props.filenamePrefix}-${currentIndex.value + 1}.png`)
}

function downloadAll() {
  props.pages.forEach((page, idx) => {
    setTimeout(() => downloadDataUrl(page, `${props.filenamePrefix}-${idx + 1}.png`), idx * 200)
  })
}
</script>

<style scoped>
.siv-loading {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 60px 0;
  color: #6b7280;
  font-size: 14px;
}
.siv-body {
  max-height: 76vh;
  overflow-y: auto;
}
.siv-tip {
  padding: 8px 12px;
  background: #eff6ff;
  border-radius: 6px;
  color: #1e40af;
  font-size: 12px;
  margin-bottom: 10px;
}
.siv-toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 12px;
}
.siv-pages {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.siv-page {
  border: 1px solid #e5e7eb;
  border-radius: 10px;
  overflow: hidden;
  background: #fff;
}
.siv-page-label {
  padding: 6px 12px;
  background: #f8fafc;
  color: #64748b;
  font-size: 12px;
  border-bottom: 1px solid #eef2f7;
}
.siv-page img {
  display: block;
  width: 100%;
  height: auto;
}
.siv-fallback {
  margin-top: 12px;
  padding: 8px 12px;
  background: #fffbeb;
  border-radius: 6px;
  color: #92400e;
  font-size: 12px;
}
</style>
