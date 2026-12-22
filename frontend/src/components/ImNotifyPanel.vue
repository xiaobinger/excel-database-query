<template>
  <Teleport to="body">
    <transition name="im-notify-slide">
      <div v-if="store.settings.can_use_im && store.notifications.length" class="im-notify-panel">
        <div class="im-notify-head">
          <div class="im-notify-title">
            <i class="fas fa-bell"></i>
            <span>消息提醒</span>
            <span class="im-notify-count">{{ store.notifications.length }}</span>
          </div>
          <button type="button" class="im-notify-readall" @click="store.clearNotifications()">
            全部已读
          </button>
        </div>
        <div class="im-notify-list">
          <div
            v-for="item in store.notifications"
            :key="item.id"
            class="im-notify-item"
            :class="item.kind"
            @click="store.openNotification(item)"
          >
            <div class="im-notify-avatar">
              <img v-if="item.senderAvatar" :src="avatarSrc(item.senderAvatar)" alt="" />
              <i v-else class="fas fa-user"></i>
            </div>
            <div class="im-notify-main">
              <div class="im-notify-row">
                <span class="im-notify-sender">{{ item.senderName }}</span>
                <span class="im-notify-tag" :class="item.kind">{{ kindLabel(item.kind) }}</span>
                <span class="im-notify-time">{{ shortTime(item.createdAt) }}</span>
              </div>
              <div class="im-notify-conv">
                <template v-if="item.convType === 'group'">{{ item.convTitle }}</template>
                <template v-else>私聊</template>
              </div>
              <div class="im-notify-preview">{{ item.preview }}</div>
            </div>
            <button type="button" class="im-notify-close" title="忽略" @click.stop="store.dismissNotification(item.id)">
              <i class="fas fa-times"></i>
            </button>
          </div>
        </div>
        <div class="im-notify-foot">点击任意提醒可进入对应会话查看并回复</div>
      </div>
    </transition>
  </Teleport>
</template>

<script setup>
import { useImStore } from '../stores/im'

const store = useImStore()

function avatarSrc(avatar) {
  return avatar ? `/api/auth/avatar/${avatar}` : ''
}

function kindLabel(kind) {
  if (kind === 'mention') return '@我'
  if (kind === 'private') return '私信'
  return '群消息'
}

function shortTime(value) {
  if (!value) return ''
  const d = new Date(String(value).replace(' ', 'T'))
  if (Number.isNaN(d.getTime())) return ''
  const now = new Date()
  const pad = (n) => String(n).padStart(2, '0')
  if (d.toDateString() === now.toDateString()) return `${pad(d.getHours())}:${pad(d.getMinutes())}`
  return `${d.getMonth() + 1}-${d.getDate()} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}
</script>

<style scoped>
.im-notify-panel {
  position: fixed;
  top: 72px;
  right: 18px;
  width: 330px;
  max-width: calc(100vw - 24px);
  background: #fff;
  border-radius: 12px;
  box-shadow: 0 8px 30px rgba(0, 0, 0, 0.18);
  border: 1px solid #ebeef5;
  z-index: 2600;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}
.im-notify-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 12px;
  background: #f5f8ff;
  border-bottom: 1px solid #ebeef5;
}
.im-notify-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  font-weight: 600;
  color: #303133;
}
.im-notify-title i { color: #409eff; }
.im-notify-count {
  background: #f56c6c;
  color: #fff;
  font-size: 11px;
  line-height: 16px;
  min-width: 16px;
  padding: 0 5px;
  border-radius: 8px;
  text-align: center;
}
.im-notify-readall {
  border: none;
  background: transparent;
  color: #409eff;
  font-size: 12px;
  cursor: pointer;
  padding: 2px 4px;
}
.im-notify-readall:hover { text-decoration: underline; }
.im-notify-list {
  max-height: 420px;
  overflow-y: auto;
}
.im-notify-item {
  display: flex;
  gap: 10px;
  padding: 10px 12px;
  cursor: pointer;
  position: relative;
  border-bottom: 1px solid #f2f3f5;
  transition: background 0.15s;
}
.im-notify-item:hover { background: #f5f9ff; }
.im-notify-item:last-child { border-bottom: none; }
.im-notify-item.mention { background: #fffaf0; }
.im-notify-item.mention:hover { background: #fff4e0; }
.im-notify-avatar {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  background: #e6f0ff;
  color: #409eff;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  font-size: 14px;
  overflow: hidden;
}
.im-notify-avatar img { width: 100%; height: 100%; object-fit: cover; display: block; }
.im-notify-main { flex: 1; min-width: 0; }
.im-notify-row { display: flex; align-items: center; gap: 5px; }
.im-notify-sender {
  font-size: 13px;
  font-weight: 600;
  color: #303133;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 120px;
}
.im-notify-tag {
  font-size: 10px;
  line-height: 15px;
  padding: 0 5px;
  border-radius: 4px;
  flex-shrink: 0;
}
.im-notify-tag.mention { background: rgba(230, 162, 60, 0.18); color: #b88230; }
.im-notify-tag.private { background: rgba(64, 158, 255, 0.15); color: #409eff; }
.im-notify-tag.group { background: rgba(103, 194, 58, 0.15); color: #529b2e; }
.im-notify-time { font-size: 11px; color: #b0b3b8; margin-left: auto; flex-shrink: 0; }
.im-notify-conv {
  font-size: 11px;
  color: #909399;
  margin-top: 2px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.im-notify-preview {
  font-size: 12px;
  color: #606266;
  margin-top: 2px;
  line-height: 1.45;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  word-break: break-word;
}
.im-notify-close {
  position: absolute;
  top: 6px;
  right: 6px;
  width: 20px;
  height: 20px;
  border: none;
  border-radius: 50%;
  background: transparent;
  color: #c0c4cc;
  cursor: pointer;
  display: none;
  align-items: center;
  justify-content: center;
  font-size: 11px;
  padding: 0;
}
.im-notify-item:hover .im-notify-close { display: flex; }
.im-notify-close:hover { background: #f0f2f5; color: #909399; }
.im-notify-foot {
  padding: 7px 12px;
  font-size: 11px;
  color: #a8abb2;
  text-align: center;
  border-top: 1px solid #f2f3f5;
  background: #fafbfc;
}
.im-notify-slide-enter-active, .im-notify-slide-leave-active {
  transition: opacity 0.2s ease, transform 0.2s ease;
}
.im-notify-slide-enter-from, .im-notify-slide-leave-to {
  opacity: 0;
  transform: translateY(-8px);
}
</style>
