import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import api from '../api'
import router from '../router'
import { emitPetEvent } from '../utils/petBus'

let pollTimer = null
let reconnectTimer = null
let eventSource = null
let started = false
let visibilityHandler = null
let sseWatchdogTimer = null
let sseLastActivity = 0
let sseStalePolls = 0

export const useImStore = defineStore('im', () => {
  const settings = ref({
    im_enabled: true,
    can_use_im: false,
    max_recipients: 50,
    current_user_id: null,
    current_user_name: '',
    current_user_avatar: '',
    current_user_is_admin: false,
  })
  const initialized = ref(false)
  const conversations = ref([])
  const contacts = ref([])
  const contactsLoaded = ref(false)
  const activeId = ref(null)
  const messagesMap = ref({})
  const hasMoreMap = ref({})
  const loadingMessages = ref(false)
  const loadingOlder = ref(false)
  const cursor = ref(0)
  const unreadTotal = ref(0)
  const connectedMode = ref('off') // 'sse' | 'poll' | 'off'
  const sending = ref(false)
  // 消息提醒列表（被@、私信等），多条时以列表形式在全局弹窗展示
  const notifications = ref([])
  // 跳转定位目标：{ convId, msgId, ts }
  const focusTarget = ref(null)

  let baseTitle = ''
  let notifyStorageKey = null
  const notifiedMessageIds = new Set()
  const NOTIFY_STORAGE_PREFIX = 'im_pending_notifications:'

  function persistNotifications() {
    if (!notifyStorageKey) return
    try {
      localStorage.setItem(notifyStorageKey, JSON.stringify(notifications.value))
    } catch {}
  }

  function restoreNotifications(userId) {
    notifyStorageKey = userId ? `${NOTIFY_STORAGE_PREFIX}${userId}` : null
    if (!notifyStorageKey) return
    try {
      const raw = localStorage.getItem(notifyStorageKey)
      const list = raw ? JSON.parse(raw) : []
      if (Array.isArray(list)) {
        notifications.value = list.filter(n => n && n.messageId && n.convId).slice(0, 50)
        notifications.value.forEach(n => notifiedMessageIds.add(n.messageId))
      }
    } catch {
      notifications.value = []
    }
  }

  const activeConversation = computed(() =>
    conversations.value.find(c => c.id === activeId.value) || null
  )
  const activeMessages = computed(() => messagesMap.value[activeId.value] || [])

  function updateTitle() {
    if (!baseTitle) baseTitle = document.title || 'AI 数据库查询平台'
    document.title = unreadTotal.value > 0 ? `(${unreadTotal.value}) ${baseTitle}` : baseTitle
  }

  function purgeConversationCache(convIds) {
    if (!convIds.length) return
    const removed = new Set(convIds)
    const msgMap = { ...messagesMap.value }
    const moreMap = { ...hasMoreMap.value }
    convIds.forEach(id => {
      delete msgMap[id]
      delete moreMap[id]
    })
    messagesMap.value = msgMap
    hasMoreMap.value = moreMap
    if (notifications.value.some(n => removed.has(n.convId))) {
      notifications.value = notifications.value.filter(n => !removed.has(n.convId))
      persistNotifications()
    }
  }

  function setConversations(list) {
    const next = Array.isArray(list) ? list : []
    const nextIds = new Set(next.map(c => c.id))
    const removedIds = conversations.value
      .map(c => c.id)
      .filter(id => !nextIds.has(id))
    conversations.value = next
    if (removedIds.length) purgeConversationCache(removedIds)
    if (activeId.value && !nextIds.has(activeId.value)) {
      activeId.value = null
    }
    unreadTotal.value = conversations.value.reduce((sum, c) => sum + (c.unread_count || 0), 0)
    updateTitle()
  }

  async function refreshConversations() {
    try {
      const res = await api.im.conversations()
      setConversations(res.data || [])
    } catch {}
  }

  async function fetchSettings() {
    try {
      const res = await api.im.settings()
      if (res.data) settings.value = { ...settings.value, ...res.data }
    } catch {}
    return settings.value
  }

  async function loadContacts() {
    try {
      const res = await api.im.contacts()
      contacts.value = res.data || []
      contactsLoaded.value = true
    } catch {}
    return contacts.value
  }

  async function toggleStar(contact) {
    if (!contact) return
    try {
      const res = await api.im.starContact(contact.id, !contact.starred)
      const starred = res.data?.starred ?? !contact.starred
      contact.starred = starred
      const inContacts = contacts.value.find(c => c.id === contact.id)
      if (inContacts) inContacts.starred = starred
      conversations.value.forEach(c => {
        if (c.peer && c.peer.id === contact.id) c.peer.starred = starred
      })
    } catch {}
  }

  async function openPrivate(userId) {
    const res = await api.im.openPrivate(userId)
    const conv = res.data
    if (conv) {
      upsertConversation(conv)
      await openConversation(conv.id, { force: true })
    }
    return conv
  }

  async function createGroup(name, memberIds) {
    const res = await api.im.createGroup({ name, member_ids: memberIds })
    const conv = res.data
    if (conv) {
      upsertConversation(conv)
      await openConversation(conv.id, { force: true })
    }
    return conv
  }

  function upsertConversation(conv) {
    if (!conv) return
    const idx = conversations.value.findIndex(c => c.id === conv.id)
    if (idx >= 0) conversations.value.splice(idx, 1, conv)
    else conversations.value.unshift(conv)
  }

  async function updateConversation(convId, data) {
    const res = await api.im.updateConversation(convId, data)
    const conv = res.data
    if (conv) upsertConversation(conv)
    return conv
  }

  async function openConversation(convId, opts = {}) {
    activeId.value = convId
    if (!messagesMap.value[convId] || opts.force) {
      await loadMessages(convId)
    }
    const list = messagesMap.value[convId] || []
    const lastId = list.length ? list[list.length - 1].id : 0
    await markRead(convId, lastId)
    if (notifications.value.some(n => n.convId === convId)) {
      notifications.value = notifications.value.filter(n => n.convId !== convId)
      persistNotifications()
    }
  }

  async function loadMessages(convId) {
    loadingMessages.value = true
    try {
      const res = await api.im.getMessages(convId, { limit: 40 })
      const data = res.data || {}
      const fetched = data.messages || []
      const existing = messagesMap.value[convId] || []
      // 加载期间通过实时通道到达的新消息不能被覆盖丢失
      let merged = fetched
      if (fetched.length && existing.length) {
        const lastFetchedId = fetched[fetched.length - 1].id
        const newer = existing.filter(m => m.id > lastFetchedId)
        if (newer.length) merged = [...fetched, ...newer]
      } else if (!fetched.length && existing.length) {
        merged = existing
      }
      messagesMap.value = { ...messagesMap.value, [convId]: merged }
      hasMoreMap.value = { ...hasMoreMap.value, [convId]: !!data.has_more }
      if (data.conversation) upsertConversation(data.conversation)
    } catch {} finally {
      loadingMessages.value = false
    }
  }

  async function loadOlderMessages(convId) {
    const list = messagesMap.value[convId] || []
    if (!list.length || loadingOlder.value) return
    loadingOlder.value = true
    try {
      const res = await api.im.getMessages(convId, { before_id: list[0].id, limit: 30 })
      const data = res.data || {}
      const older = data.messages || []
      messagesMap.value = {
        ...messagesMap.value,
        [convId]: [...older, ...list],
      }
      hasMoreMap.value = { ...hasMoreMap.value, [convId]: !!data.has_more }
    } catch {} finally {
      loadingOlder.value = false
    }
  }

  async function markRead(convId, lastMessageId) {
    if (!convId) return
    try {
      await api.im.markRead(convId, lastMessageId || 0)
    } catch {}
    const conv = conversations.value.find(c => c.id === convId)
    if (conv && conv.unread_count) {
      conv.unread_count = 0
      unreadTotal.value = conversations.value.reduce((sum, c) => sum + (c.unread_count || 0), 0)
      updateTitle()
    }
  }

  function appendMessage(convId, msg) {
    if (!msg) return
    const list = messagesMap.value[convId]
    if (!list) {
      // 当前会话尚未完成首次加载时，先放入实时消息，loadMessages 会合并去重
      if (convId === activeId.value) {
        messagesMap.value = { ...messagesMap.value, [convId]: [msg] }
      }
      return
    }
    if (list.some(m => m.id === msg.id)) return
    messagesMap.value = { ...messagesMap.value, [convId]: [...list, msg] }
  }

  async function sendMessage(convId, payload) {
    if (sending.value) return null
    sending.value = true
    try {
      const res = await api.im.sendMessage(convId, payload)
      const msg = res.data
      appendMessage(convId, msg)
      const conv = conversations.value.find(c => c.id === convId)
      if (conv) {
        conv.last_message = {
          id: msg.id,
          msg_type: msg.msg_type,
          content: messagePreviewText(msg, 120),
          sender_id: msg.sender_id,
          sender_name: msg.sender_name,
          sender_avatar: msg.sender_avatar || '',
          created_at: msg.created_at,
        }
        conv.last_message_at = msg.created_at
        const idx = conversations.value.findIndex(c => c.id === convId)
        if (idx > 0) {
          const [item] = conversations.value.splice(idx, 1)
          conversations.value.unshift(item)
        }
      }
      return msg
    } finally {
      sending.value = false
    }
  }

  async function recallMessage(messageId) {
    const res = await api.im.recall(messageId)
    const updated = res.data
    if (updated) {
      Object.keys(messagesMap.value).forEach(convId => {
        const list = messagesMap.value[convId]
        const idx = list.findIndex(m => m.id === messageId)
        if (idx >= 0) {
          const copy = [...list]
          copy.splice(idx, 1, updated)
          messagesMap.value = { ...messagesMap.value, [convId]: copy }
        }
      })
      await refreshConversations()
    }
    return updated
  }

  async function forwardMessages(payload) {
    const res = await api.im.forwardMessages(payload)
    await refreshConversations()
    return res.data || []
  }

  async function addMembers(convId, userIds) {
    await api.im.addMembers(convId, userIds)
    await refreshConversations()
    const conv = conversations.value.find(c => c.id === convId)
    if (conv) await openConversation(convId, { force: true })
  }

  async function removeMember(convId, userId) {
    await api.im.removeMember(convId, userId)
    await refreshConversations()
  }

  async function refreshGroup(convId, response) {
    const conv = response?.data
    if (conv) upsertConversation(conv)
    await refreshConversations()
    if (activeId.value === convId) await loadMessages(convId)
    return conv
  }

  async function setMemberRole(convId, userId, role) {
    return refreshGroup(convId, await api.im.setMemberRole(convId, userId, role))
  }

  async function muteMember(convId, userId, data) {
    return refreshGroup(convId, await api.im.muteMember(convId, userId, data))
  }

  async function updateAnnouncement(convId, data) {
    return refreshGroup(convId, await api.im.updateAnnouncement(convId, data))
  }

  async function transferGroup(convId, targetId) {
    return refreshGroup(convId, await api.im.transferGroup(convId, targetId))
  }

  async function leaveGroup(convId, transferTo = null) {
    const res = await api.im.leaveGroup(convId, transferTo)
    conversations.value = conversations.value.filter(c => c.id !== convId)
    if (activeId.value === convId) activeId.value = null
    return res.data
  }

  async function disbandGroup(convId) {
    await api.im.disbandGroup(convId)
    conversations.value = conversations.value.filter(c => c.id !== convId)
    purgeConversationCache([convId])
    if (activeId.value === convId) activeId.value = null
    unreadTotal.value = conversations.value.reduce((sum, c) => sum + (c.unread_count || 0), 0)
    updateTitle()
  }

  // 私聊会话仅对自己删除：服务端隐藏会话并屏蔽此前消息，对方发新消息后会话恢复且只显示新消息
  async function deleteConversation(convId) {
    await api.im.deleteConversation(convId)
    conversations.value = conversations.value.filter(c => c.id !== convId)
    purgeConversationCache([convId])
    if (activeId.value === convId) activeId.value = null
    unreadTotal.value = conversations.value.reduce((sum, c) => sum + (c.unread_count || 0), 0)
    updateTitle()
  }

  async function saveGroupBot(convId, data) {
    const res = await api.im.saveGroupBot(convId, data)
    const conv = conversations.value.find(c => c.id === convId)
    if (conv) conv.bot = res.data
    return res.data
  }

  async function removeGroupBot(convId) {
    await api.im.removeGroupBot(convId)
    const conv = conversations.value.find(c => c.id === convId)
    if (conv) conv.bot = null
  }

  async function deleteMessage(messageId, permanent = false) {
    await api.im.deleteMessage(messageId, permanent)
    notifications.value = notifications.value.filter(n => n.messageId !== messageId)
    persistNotifications()
    Object.keys(messagesMap.value).forEach(convId => {
      const list = messagesMap.value[convId] || []
      messagesMap.value = { ...messagesMap.value, [convId]: list.filter(m => m.id !== messageId) }
    })
    await refreshConversations()
  }

  async function searchMessages(q) {
    const res = await api.im.search(q)
    return res.data || []
  }

  // 消息预览文案（用于会话列表、通知列表）
  function messagePreviewText(msg, maxLen = 120) {
    if (!msg) return ''
    let preview = ''
    if (msg.is_recalled || msg.msg_type === 'recalled') {
      preview = '该消息已被撤回'
    } else if (msg.is_expired || msg.msg_type === 'expired') {
      preview = '该消息已过期'
    } else if (msg.msg_type === 'share') {
      preview = `[分享] ${msg.payload?.title || 'AI 对话'}`
    } else if (msg.msg_type === 'forward_bundle') {
      preview = '[合并转发的聊天记录]'
    } else if (msg.msg_type === 'file') {
      preview = `[文件] ${msg.payload?.name || (msg.content || '').replace('[文件]', '').trim() || '文件'}`
    } else if (msg.msg_type === 'voice') {
      const dur = Math.max(1, Math.round(Number(msg.payload?.duration) || 0))
      preview = `[语音] ${dur}"`
    } else {
      preview = msg.content || ''
    }
    if (msg.burn_seconds && !msg.is_recalled && !msg.is_expired && !preview.startsWith('[阅后即焚]')) {
      preview = `[阅后即焚] ${preview}`
    }
    return maxLen ? preview.slice(0, maxLen) : preview
  }

  // 判断消息是否提及了当前用户
  function isMentionedMe(msg) {
    if (!msg || !msg.payload) return false
    const uid = settings.value.current_user_id
    if (!uid) return false
    if (msg.payload.mention_all) return true
    const mentions = msg.payload.mentions
    if (Array.isArray(mentions) && mentions.some(m => Number(m.id) === Number(uid))) return true
    return false
  }

  function pushNotification(msg, conv, kind) {
    if (!msg || !msg.id) return
    if (notifications.value.some(n => n.messageId === msg.id)) return
    const item = {
      id: `n-${msg.id}`,
      messageId: msg.id,
      convId: msg.conversation_id,
      conversation_id: msg.conversation_id,
      convType: conv?.type || 'private',
      convTitle: conv ? conv.title : (msg.sender_name || '新消息'),
      kind, // 'mention' | 'private' | 'group'
      senderId: msg.sender_id,
      senderName: msg.sender_name || '用户',
      senderAvatar: msg.sender_avatar || '',
      msgType: msg.msg_type,
      preview: messagePreviewText(msg, 160),
      createdAt: msg.created_at || new Date().toISOString(),
    }
    notifications.value = [item, ...notifications.value].slice(0, 50)
    persistNotifications()
    if (kind === 'private' || kind === 'mention') {
      emitPetEvent('im_notify', item)
    }
  }

  function dismissNotification(id) {
    notifications.value = notifications.value.filter(n => n.id !== id)
    persistNotifications()
  }

  async function clearNotifications() {
    notifications.value = []
    persistNotifications()
    // 全部已读同时将会话未读进度推进到最新，避免下次登录再次弹出
    const unreadConvs = conversations.value.filter(c => c.unread_count > 0)
    await Promise.all(unreadConvs.map(c => markRead(c.id, c.last_message?.id || 0)))
  }

  function jumpToMessage(convId, msgId) {
    focusTarget.value = { convId, msgId, ts: Date.now() }
  }

  function openNotification(item) {
    if (!item) return
    dismissNotification(item.id)
    jumpToMessage(item.convId, item.messageId)
    router.push({ path: '/im', query: { conv: item.convId, msg: item.messageId } }).catch(() => {})
  }

  function handleIncomingMessages(messages, maybeNewConvs) {
    if (Array.isArray(maybeNewConvs)) setConversations(maybeNewConvs)
    if (!Array.isArray(messages) || !messages.length) return
    messages.forEach(msg => {
      const convId = msg.conversation_id
      const conv = conversations.value.find(c => c.id === convId)
      const viewingActive = convId === activeId.value && !document.hidden
      if (convId === activeId.value) {
        appendMessage(convId, msg)
        if (!document.hidden) markRead(convId, msg.id)
      }
      if (msg.is_mine === true) return
      if (notifiedMessageIds.has(msg.id)) return
      notifiedMessageIds.add(msg.id)
      if (viewingActive) return
      const mentionedMe = conv?.type === 'group' && isMentionedMe(msg)
      // 免打扰的群/会话仅在被@时提醒
      if (conv?.is_muted && !mentionedMe) return
      const isPrivate = conv ? conv.type === 'private' : false
      const kind = mentionedMe ? 'mention' : (isPrivate ? 'private' : 'group')
      pushNotification(msg, conv, kind)
    })
  }

  async function pollOnce() {
    if (!settings.value.can_use_im) return
    try {
      const params = {
        after_message_id: cursor.value,
        active_conversation_id: activeId.value || undefined,
      }
      const res = await api.im.poll(params)
      const data = res.data || {}
      if (data.cursor) cursor.value = Math.max(cursor.value, data.cursor)
      handleIncomingMessages(data.messages || [], data.conversations || [])
    } catch {}
  }

  function clearSseWatchdog() {
    if (sseWatchdogTimer) {
      clearInterval(sseWatchdogTimer)
      sseWatchdogTimer = null
    }
  }

  function ensureSseWatchdog() {
    clearSseWatchdog()
    sseWatchdogTimer = setInterval(async () => {
      if (connectedMode.value !== 'sse' || document.hidden) return
      const silent = Date.now() - sseLastActivity
      if (silent < 8000) {
        sseStalePolls = 0
        return
      }
      // SSE 长时间没有任何事件（可能被代理缓冲或连接僵死）：立即 HTTP 轮询兜底
      await pollOnce()
      sseStalePolls += 1
      if (sseStalePolls >= 2) {
        // 连续两次静默：直接降级为轮询模式，保证消息不再依赖刷新
        startPollingFallback()
      }
    }, 4000)
  }

  function stopRealtime() {
    if (pollTimer) {
      clearTimeout(pollTimer)
      pollTimer = null
    }
    if (reconnectTimer) {
      clearTimeout(reconnectTimer)
      reconnectTimer = null
    }
    clearSseWatchdog()
    if (eventSource) {
      try { eventSource.close() } catch {}
      eventSource = null
    }
  }

  function schedulePoll() {
    if (pollTimer) clearTimeout(pollTimer)
    const interval = document.hidden ? 15000 : 3000
    pollTimer = setTimeout(async () => {
      await pollOnce()
      schedulePoll()
    }, interval)
  }

  function startPollingFallback() {
    if (connectedMode.value === 'off') return
    connectedMode.value = 'poll'
    clearSseWatchdog()
    sseStalePolls = 0
    if (eventSource) {
      try { eventSource.close() } catch {}
      eventSource = null
    }
    schedulePoll()
  }

  function applyRealtimePayload(payload) {
    if (!payload) return
    if (payload.cursor) cursor.value = Math.max(cursor.value, payload.cursor)
    if (payload.type === 'messages') {
      handleIncomingMessages(payload.messages || [], payload.conversations || [])
    } else if (payload.type === 'update') {
      if (Array.isArray(payload.conversations)) setConversations(payload.conversations)
      if (Array.isArray(payload.messages) && payload.messages.length) {
        handleIncomingMessages(payload.messages, null)
      }
    }
  }

  function startRealtime() {
    stopRealtime()
    if (typeof window.EventSource === 'undefined') {
      connectedMode.value = 'poll'
      schedulePoll()
      return
    }
    connectedMode.value = 'sse'
    sseLastActivity = Date.now()
    sseStalePolls = 0
    try {
      eventSource = new EventSource(api.im.streamUrl(cursor.value, activeId.value || undefined))
      eventSource.onopen = () => {
        sseLastActivity = Date.now()
      }
      eventSource.onmessage = (event) => {
        // 收到任何事件（含心跳）都说明 SSE 通道真实可用
        sseLastActivity = Date.now()
        sseStalePolls = 0
        try {
          const payload = JSON.parse(event.data || '{}')
          applyRealtimePayload(payload)
        } catch {}
      }
      eventSource.onerror = () => {
        // 长连接失败/超时：降级为轮询兜底，稍后尝试重连 SSE
        startPollingFallback()
        if (reconnectTimer) clearTimeout(reconnectTimer)
        reconnectTimer = setTimeout(() => {
          if (settings.value.can_use_im && connectedMode.value !== 'off') {
            startRealtime()
          }
        }, 60000)
      }
      eventSource.addEventListener('reconnect', () => {
        // 服务端 55s 主动结束：立即以最新游标重连
        if (settings.value.can_use_im && connectedMode.value === 'sse') {
          startRealtime()
        }
      })
      ensureSseWatchdog()
    } catch {
      startPollingFallback()
    }
  }

  let startingPromise = null
  let runSeq = 0

  async function start() {
    if (started) return
    if (startingPromise) return startingPromise
    startingPromise = (async () => {
      const seq = ++runSeq
      baseTitle = document.title || ''
      const s = await fetchSettings()
      if (seq !== runSeq) return
      if (!s.im_enabled || !s.can_use_im) {
        initialized.value = true
        return
      }
      started = true
      restoreNotifications(s.current_user_id)
      try {
        const res = await api.im.poll({ init: 1, active_conversation_id: activeId.value || undefined })
        if (seq !== runSeq) return
        const data = res.data || {}
        cursor.value = data.cursor || 0
        setConversations(data.conversations || [])
        // 清理已读/已退出会话的旧提醒，仅保留仍未处理的提醒
        const convMap = new Map(conversations.value.map(c => [c.id, c]))
        notifications.value = notifications.value.filter(n => {
          const c = convMap.get(n.convId)
          return c && (c.unread_count || 0) > 0
        })
        persistNotifications()
        handleIncomingMessages(data.messages || [])
      } catch {}
      if (seq !== runSeq) return
      initialized.value = true
      visibilityHandler = () => {
        if (document.hidden) {
          if (pollTimer) { clearTimeout(pollTimer); pollTimer = null }
        } else if (connectedMode.value === 'poll' && !pollTimer) {
          pollOnce().then(() => schedulePoll())
        } else if (connectedMode.value === 'sse') {
          // 切回前台立即补拉一次，避免后台标签页定时器被节流漏消息
          sseLastActivity = Date.now()
          sseStalePolls = 0
          pollOnce()
        }
        updateTitle()
      }
      document.addEventListener('visibilitychange', visibilityHandler)
      startRealtime()
    })()
    try {
      await startingPromise
    } finally {
      startingPromise = null
    }
  }

  function stop() {
    runSeq += 1
    started = false
    stopRealtime()
    connectedMode.value = 'off'
    if (visibilityHandler) {
      document.removeEventListener('visibilitychange', visibilityHandler)
      visibilityHandler = null
    }
    initialized.value = false
    activeId.value = null
    conversations.value = []
    contacts.value = []
    contactsLoaded.value = false
    messagesMap.value = {}
    hasMoreMap.value = {}
    cursor.value = 0
    unreadTotal.value = 0
    notifications.value = []
    notifyStorageKey = null
    focusTarget.value = null
    notifiedMessageIds.clear()
    updateTitle()
  }

  async function restart() {
    stop()
    initialized.value = false
    await start()
  }

  return {
    settings, initialized, conversations, contacts, contactsLoaded, activeId,
    messagesMap, hasMoreMap, loadingMessages, loadingOlder, cursor, unreadTotal,
    connectedMode, sending, notifications, focusTarget,
    activeConversation, activeMessages,
    messagePreviewText, isMentionedMe, dismissNotification, clearNotifications,
    openNotification, jumpToMessage,
    fetchSettings, refreshConversations, loadContacts, toggleStar,
    openPrivate, createGroup, upsertConversation, updateConversation,
    openConversation, loadMessages, loadOlderMessages, markRead,
    sendMessage, recallMessage, deleteMessage, forwardMessages, addMembers, removeMember,
    setMemberRole, muteMember, updateAnnouncement, transferGroup, leaveGroup,
    disbandGroup, deleteConversation, saveGroupBot, removeGroupBot,
    searchMessages, pollOnce, start, stop, restart,
  }
})
