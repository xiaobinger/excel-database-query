<template>
  <div class="im-page">
    <div v-if="!store.settings.can_use_im" class="im-no-perm">
      <i class="fas fa-lock"></i>
      <div class="im-no-perm-title">暂无内部消息权限</div>
      <div class="im-no-perm-desc">请联系管理员在「角色管理」中授予「内部消息」菜单权限并开启功能开关</div>
    </div>

    <template v-else>
      <div class="im-shell" :class="{ 'show-chat': mobileChatOpen, 'show-contacts': mobileContactsOpen }">
        <!-- 左侧：会话列表 / 企业通讯录 -->
        <aside class="im-sidebar">
          <div class="im-sidebar-head">
            <div class="im-brand">
              <i class="fas fa-comments"></i>
              <span>内部消息</span>
              <span class="im-mode-dot" :class="store.connectedMode" :title="modeTitle"></span>
            </div>
            <el-button size="small" type="primary" @click="openGroupDialog">
              <i class="fas fa-plus"></i> 建群
            </el-button>
          </div>

          <div class="im-side-tabs">
            <button type="button" :class="{ active: sidebarTab === 'messages' }" @click="sidebarTab = 'messages'">
              <i class="fas fa-comment-dots"></i> 消息
            </button>
            <button type="button" :class="{ active: sidebarTab === 'contacts' }" @click="switchToContacts">
              <i class="fas fa-address-book"></i> 企业通讯录
            </button>
          </div>

          <template v-if="sidebarTab === 'messages'">
            <div class="im-search-row">
              <el-input v-model="searchKeyword" size="small" clearable placeholder="搜索会话或消息" @keyup.enter="doSearch">
                <template #prefix><i class="fas fa-search"></i></template>
              </el-input>
            </div>

            <div v-if="searchMode" class="im-search-results">
              <div class="im-search-head">
                <span>消息搜索：{{ searchKeyword }}</span>
                <el-button text size="small" @click="exitSearch">返回</el-button>
              </div>
              <div v-if="!searchResults.length" class="im-empty-small">未找到相关消息</div>
              <div v-for="item in searchResults" :key="item.id" class="im-search-item" @click="jumpToSearch(item)">
                <div class="im-search-title">{{ item.conversation_title }} · {{ item.sender_name }}</div>
                <div class="im-search-content">{{ item.content }}</div>
                <div class="im-search-time">{{ formatTime(item.created_at) }}</div>
              </div>
            </div>

            <div v-else class="im-conv-list">
              <div v-if="store.loadingMessages && !store.conversations.length" class="im-empty-small">加载中...</div>
              <div v-else-if="!store.conversations.length" class="im-empty-small">
                暂无会话，切换到「企业通讯录」选择同事或点击「建群」开始交流
              </div>
              <div
                v-for="conv in store.conversations"
                :key="conv.id"
                class="im-conv-swipe"
                :class="{ open: swipedConvId === conv.id }"
              >
                <button
                  v-if="conv.type === 'private'"
                  type="button"
                  class="im-conv-delete-btn"
                  @click.stop="confirmDeleteConversation(conv)"
                >删除</button>
                <div
                  class="im-conv-item"
                  :class="{
                    active: conv.id === store.activeId,
                    pinned: conv.is_pinned,
                    swipable: conv.type === 'private',
                    dragging: swipeState.convId === conv.id && swipeState.moved,
                  }"
                  :style="convSwipeStyle(conv)"
                  @click="onConvClick(conv)"
                  @contextmenu.prevent="openConvMenu($event, conv)"
                  @pointerdown="onConvPointerDown($event, conv)"
                  @pointermove="onConvPointerMove($event, conv)"
                  @pointerup="onConvPointerUp($event, conv)"
                  @pointercancel="onConvPointerCancel($event, conv)"
                >
                  <div
                    class="im-avatar"
                    :class="conv.type"
                    @contextmenu.prevent.stop="conv.type === 'private' && conv.peer && openUserCard(conv.peer, $event)"
                  >
                    <img v-if="conv.type === 'private' && conv.peer?.avatar" :src="`/api/auth/avatar/${conv.peer.avatar}`" alt="" />
                    <i v-else :class="conv.type === 'group' ? 'fas fa-users' : 'fas fa-user'"></i>
                    <span v-if="conv.type === 'private' && conv.peer?.online" class="online-dot"></span>
                  </div>
                  <div class="im-conv-main">
                    <div class="im-conv-top">
                      <span class="im-conv-name">
                        <i v-if="conv.is_muted" class="fas fa-bell-slash muted-icon" title="免打扰"></i>
                        <i v-if="conv.is_pinned" class="fas fa-thumbtack pin-icon" title="已置顶"></i>
                        {{ conv.title }}
                      </span>
                      <span class="im-conv-time">{{ shortTime(conv.last_message?.created_at || conv.last_message_at) }}</span>
                    </div>
                    <div class="im-conv-bottom">
                      <span class="im-conv-preview">{{ previewText(conv) }}</span>
                      <span v-if="conv.unread_count" class="im-unread">{{ conv.unread_count > 99 ? '99+' : conv.unread_count }}</span>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </template>

          <!-- 企业通讯录（左侧固定标签打开后展示） -->
          <div v-else class="im-contacts-panel">
            <div class="im-contacts-search">
              <el-input v-model="contactKeyword" size="small" clearable placeholder="搜索同事姓名/账号">
                <template #prefix><i class="fas fa-search"></i></template>
              </el-input>
            </div>
            <div class="im-contact-tabs">
              <button type="button" :class="{ active: contactFilter === 'all' }" @click="contactFilter = 'all'">全部</button>
              <button type="button" :class="{ active: contactFilter === 'star' }" @click="contactFilter = 'star'">星标 ★</button>
            </div>
            <div class="im-contact-list">
              <div v-if="!store.contactsLoaded" class="im-empty-small">加载通讯录...</div>
              <div v-else-if="!filteredContacts.length" class="im-empty-small">暂无符合条件的同事</div>
              <ContactTree
                v-else
                :contacts="filteredContacts"
                @pick="startPrivateChat"
                @star="starContact"
                @card="openUserCard"
              />
            </div>
          </div>
        </aside>

        <!-- 中间：消息窗口 -->
        <main class="im-main">
          <template v-if="store.activeConversation">
            <header class="im-chat-head">
              <button class="im-mobile-btn" @click="mobileChatOpen = false"><i class="fas fa-arrow-left"></i></button>
              <div class="im-chat-title">
                <span class="im-chat-name">{{ store.activeConversation.title }}</span>
                <span class="im-chat-sub">
                  <template v-if="store.activeConversation.type === 'group'">
                    群聊 · {{ store.activeConversation.member_count }} 人
                  </template>
                  <template v-else-if="store.activeConversation.type === 'system'">
                    系统通知
                  </template>
                  <template v-else>
                    {{ store.activeConversation.peer?.online ? '在线' : '离线' }}
                    <span v-if="store.activeConversation.peer?.starred" class="star-tag">★ 星标</span>
                  </template>
                </span>
              </div>
              <div class="im-chat-actions">
                <el-tooltip :content="store.activeConversation.is_pinned ? '取消置顶' : '置顶会话'" placement="bottom">
                  <el-button text size="small" @click="toggleConvField('is_pinned')">
                    <i class="fas fa-thumbtack"></i>
                  </el-button>
                </el-tooltip>
                <el-tooltip :content="store.activeConversation.is_muted ? '取消免打扰' : '消息免打扰'" placement="bottom">
                  <el-button text size="small" @click="toggleConvField('is_muted')">
                    <i class="fas" :class="store.activeConversation.is_muted ? 'fa-bell-slash' : 'fa-bell'"></i>
                  </el-button>
                </el-tooltip>
                <el-button v-if="store.activeConversation.type === 'group'" text size="small" @click="openMemberDialog">
                  <i class="fas fa-cog"></i> 群设置
                </el-button>
                <button class="im-mobile-btn" @click="openContactsTab"><i class="fas fa-address-book"></i></button>
              </div>
            </header>

            <div
              v-if="store.activeConversation.type === 'group' && store.activeConversation.announcement && store.activeConversation.announcement_pinned"
              class="im-announcement-banner"
              @click="openAnnouncementDialog"
            >
              <i class="fas fa-bullhorn"></i>
              <span>群公告：{{ store.activeConversation.announcement }}</span>
              <i class="fas fa-chevron-right"></i>
            </div>
            <div v-if="activeMuted" class="im-muted-banner">
              <i class="fas fa-ban"></i> 您已被群主或管理员禁言，暂不能发送消息
            </div>

            <div ref="messageScrollRef" class="im-messages" @scroll="onMessageScroll">
              <div v-if="store.hasMoreMap[store.activeId]" class="im-load-older">
                <el-button text size="small" :loading="store.loadingOlder" @click="store.loadOlderMessages(store.activeId)">
                  加载更早消息
                </el-button>
              </div>
              <div v-if="store.loadingMessages && !store.activeMessages.length" class="im-empty-small">加载消息中...</div>

              <div
                v-for="(msg, idx) in store.activeMessages"
                :key="msg.id"
                :data-msg-id="msg.id"
                class="im-msg-row"
                :class="{ mine: msg.is_mine, system: msg.msg_type === 'system' || msg.is_recalled || isMsgExpired(msg), mentioned: msgMentionedMe(msg), 'selectable': selectMode && isSelectable(msg), 'selected': selectMode && selectedMessageIds.includes(msg.id) }"
                @click="selectMode && isSelectable(msg) && toggleSelectMessage(msg.id)"
              >
                <el-checkbox
                  v-if="selectMode && isSelectable(msg)"
                  class="im-msg-checkbox"
                  :model-value="selectedMessageIds.includes(msg.id)"
                  @click.stop
                  @change="toggleSelectMessage(msg.id)"
                />
                <template v-if="msg.msg_type === 'system'">
                  <div class="im-msg-system">{{ msg.content }}</div>
                </template>
                <template v-else-if="msg.is_recalled">
                  <div class="im-msg-tag recalled"><i class="fas fa-undo"></i> 该消息已被撤回</div>
                </template>
                <template v-else-if="isMsgExpired(msg)">
                  <div class="im-msg-tag expired"><i class="fas fa-clock"></i> 该消息已过期</div>
                </template>
                <template v-else>
                  <div v-if="!msg.is_mine" class="im-msg-avatar" @contextmenu.prevent.stop="openUserCardFromMessage(msg, $event)">
                    <img v-if="msg.sender_avatar" :src="avatarSrc(msg.sender_avatar)" alt="" />
                    <i v-else class="fas" :class="msg.msg_type === 'ai' ? 'fa-robot' : 'fa-user'"></i>
                  </div>
                  <div class="im-msg-body">
                    <div v-if="!msg.is_mine" class="im-msg-sender">{{ msg.sender_name || '用户' }}</div>
                    <div class="im-msg-bubble" :class="[msg.msg_type, { ai: msg.msg_type === 'ai' }]">
                      <!-- 分享卡片 -->
                      <template v-if="msg.msg_type === 'share'">
                        <div class="im-share-card" @click="openShare(msg.payload?.share_id)">
                          <div class="im-share-card-title">
                            <i class="fas fa-share-alt"></i>
                            {{ msg.payload?.title || 'AI 对话分享' }}
                          </div>
                          <div v-if="msg.payload?.summary" class="im-share-card-summary">{{ msg.payload.summary }}</div>
                          <div class="im-share-card-meta">
                            <span>{{ msg.payload?.sharer_name || msg.sender_name }} 分享</span>
                            <span>{{ msg.payload?.block_count || 0 }} 段</span>
                          </div>
                          <div v-if="msg.payload?.note" class="im-share-card-note">{{ msg.payload.note }}</div>
                          <div class="im-share-card-action">点击查看分享内容</div>
                        </div>
                      </template>
                      <!-- 合并转发 -->
                      <template v-else-if="msg.msg_type === 'forward_bundle'">
                        <div class="im-bundle-card" @click="openBundle(msg)">
                          <div class="im-bundle-title">
                            <i class="fas fa-layer-group"></i>
                            {{ msg.payload?.title || '合并转发的聊天记录' }}
                          </div>
                          <div class="im-bundle-preview">
                            <div v-for="(bm, bi) in (msg.payload?.messages || []).slice(0, 3)" :key="bi" class="im-bundle-line">
                              {{ bm.sender_name || '用户' }}：{{ bundlePreview(bm) }}
                            </div>
                          </div>
                          <div class="im-bundle-meta">共 {{ msg.payload?.count || (msg.payload?.messages || []).length }} 条 · 点击查看</div>
                        </div>
                      </template>
                      <!-- 文件 -->
                      <template v-else-if="msg.msg_type === 'file'">
                        <div class="im-file-card" @click="downloadAttachment(msg)">
                          <div class="im-file-icon">
                            <i class="fas" :class="fileIconClass(msg.payload?.ext, msg.payload?.name)"></i>
                          </div>
                          <div class="im-file-info">
                            <div class="im-file-name">{{ msg.payload?.name || '文件' }}</div>
                            <div class="im-file-meta">{{ formatFileSize(msg.payload?.size) }} · 点击下载</div>
                          </div>
                          <i class="fas fa-download im-file-dl"></i>
                        </div>
                      </template>
                      <!-- 语音 -->
                      <template v-else-if="msg.msg_type === 'voice'">
                        <div
                          class="im-voice-card"
                          :class="{ playing: playingAudioId === msg.id }"
                          :style="{ width: voiceWidth(msg) }"
                          @click="toggleVoice(msg)"
                        >
                          <i class="fas" :class="playingAudioId === msg.id ? 'fa-pause' : 'fa-play'"></i>
                          <span class="im-voice-wave"><i></i><i></i><i></i><i></i><i></i></span>
                          <span class="im-voice-duration">{{ voiceDuration(msg) }}"</span>
                        </div>
                      </template>
                      <!-- 文本 / AI -->
                      <template v-else>
                        <div class="im-msg-text" :class="{ ai: msg.msg_type === 'ai' }">
                          <template v-if="['text', 'ai'].includes(msg.msg_type)">
                            <span
                              v-for="(seg, si) in textSegments(msg)"
                              :key="si"
                              :class="{ 'im-mention': seg.mention, 'im-mention-me': seg.me }"
                            >{{ seg.text }}</span>
                          </template>
                          <template v-else>{{ msg.content }}</template>
                        </div>
                      </template>
                    </div>
                    <div v-if="msg.burn_seconds && !isMsgExpired(msg)" class="im-msg-burn">
                      <i class="fas fa-fire"></i> 阅后即焚 · {{ burnRemainingText(msg) }}
                    </div>
                    <div class="im-msg-time">{{ formatTime(msg.created_at) }}</div>
                  </div>
                  <div v-if="msg.is_mine" class="im-msg-avatar mine" @contextmenu.prevent.stop="openUserCardFromMessage(msg, $event)">
                    <img v-if="myAvatar" :src="avatarSrc(myAvatar)" alt="" />
                    <i v-else class="fas fa-user"></i>
                  </div>
                  <div class="im-msg-ops">
                    <el-button v-if="!msg.burn_seconds" text size="small" title="转发" @click.stop="startForward([msg])">
                      <i class="fas fa-share"></i>
                    </el-button>
                    <el-button text size="small" title="多选" @click.stop="enterSelectMode([msg])">
                      <i class="fas fa-check-square"></i>
                    </el-button>
                    <el-button text size="small" title="删除（仅自己不可见）" @click.stop="handleDeleteMessage(msg, false)">
                      <i class="far fa-trash-alt"></i>
                    </el-button>
                    <el-button
                      v-if="canPhysicallyDelete(msg)"
                      text
                      size="small"
                      type="danger"
                      title="彻底删除（所有人不可见）"
                      @click.stop="handleDeleteMessage(msg, true)"
                    >
                      <i class="fas fa-trash"></i>
                    </el-button>
                    <el-button
                      v-if="msg.is_mine && canRecall(msg)"
                      text
                      size="small"
                      title="撤回"
                      @click.stop="handleRecall(msg)"
                    >
                      <i class="fas fa-undo"></i>
                    </el-button>
                  </div>
                </template>
              </div>
            </div>

            <!-- 多选转发条 -->
            <div v-if="selectMode" class="im-select-bar">
              <span>已选 {{ selectedMessageIds.length }} 条</span>
              <el-button size="small" text @click="selectedMessageIds = store.activeMessages.filter(isSelectable).map(m => m.id)">全选</el-button>
              <el-button size="small" text @click="selectedMessageIds = []">清空</el-button>
              <el-button size="small" type="primary" :disabled="!selectedMessageIds.length" @click="forwardSelected">转发选中</el-button>
              <el-button size="small" text @click="exitSelectMode">取消</el-button>
            </div>

            <!-- 输入区 -->
            <div class="im-composer">
              <div class="im-composer-tools">
                <el-button text size="small" title="多选消息" @click="enterSelectMode([])">
                  <i class="fas fa-check-square"></i>
                </el-button>
                <el-popover v-model:visible="emojiVisible" placement="top-start" :width="292" trigger="click">
                  <template #reference>
                    <el-button text size="small" title="表情">
                      <i class="far fa-smile"></i>
                    </el-button>
                  </template>
                  <div class="im-emoji-grid">
                    <button
                      v-for="emoji in EMOJI_LIST"
                      :key="emoji"
                      type="button"
                      class="im-emoji-item"
                      @click="insertEmoji(emoji)"
                    >{{ emoji }}</button>
                  </div>
                </el-popover>
                <el-popover
                  v-if="store.activeConversation.type === 'group'"
                  v-model:visible="mentionVisible"
                  placement="top-start"
                  :width="240"
                  trigger="click"
                  @hide="mentionTypedAt = -1"
                >
                  <template #reference>
                    <el-button text size="small" title="@ 群成员">
                      <i class="fas fa-at"></i>
                    </el-button>
                  </template>
                  <div class="im-mention-picker">
                    <div class="im-mention-picker-title">选择要提醒的成员</div>
                    <div v-if="store.activeConversation.can_manage_group" class="im-mention-all" @click="insertMention('所有人')">
                      <i class="fas fa-bullhorn"></i> 所有人
                    </div>
                    <div
                      v-if="store.activeConversation.bot"
                      class="im-mention-item im-mention-bot"
                      @click="insertMention(store.activeConversation.bot.name)"
                    >
                      <i class="fas fa-robot"></i> {{ store.activeConversation.bot.name }}（AI）
                    </div>
                    <div
                      v-for="m in mentionCandidates"
                      :key="m.id"
                      class="im-mention-item"
                      @click="insertMention(m.display_name)"
                    >
                      {{ m.display_name }}
                    </div>
                    <div v-if="!mentionCandidates.length" class="im-empty-small">暂无可提醒的成员</div>
                  </div>
                </el-popover>
                <el-button text size="small" title="发送文件（≤20MB）" :loading="uploadingFile" @click="pickFile">
                  <i class="fas fa-paperclip"></i>
                </el-button>
                <input ref="fileInputRef" type="file" class="im-hidden-input" @change="onFilePicked" />
                <el-button
                  text
                  size="small"
                  :title="recording ? '停止并发送语音' : '录制语音'"
                  :class="{ 'im-recording-btn': recording }"
                  @click="toggleRecording"
                >
                  <i class="fas" :class="recording ? 'fa-stop' : 'fa-microphone'"></i>
                </el-button>
                <el-popover v-model:visible="burnVisible" placement="top-start" :width="220" trigger="click">
                  <template #reference>
                    <el-button
                      text
                      size="small"
                      :class="{ 'im-burn-active': burnSeconds > 0 }"
                      :title="burnSeconds ? `阅后即焚：${burnLabel(burnSeconds)}` : '阅后即焚'"
                    >
                      <i class="fas fa-fire"></i>
                    </el-button>
                  </template>
                  <div class="im-burn-picker">
                    <div class="im-burn-picker-title">阅后即焚展示时间</div>
                    <button
                      v-for="opt in BURN_OPTIONS"
                      :key="opt.value"
                      type="button"
                      class="im-burn-option"
                      :class="{ active: burnSeconds === opt.value }"
                      @click="selectBurn(opt.value)"
                    >
                      <span>{{ opt.label }}</span>
                      <i v-if="burnSeconds === opt.value" class="fas fa-check"></i>
                    </button>
                  </div>
                </el-popover>
                <span v-if="recording" class="im-recording-tip">
                  <span class="rec-dot"></span>
                  录音中 {{ recordSeconds }}"（最长 {{ MAX_RECORD_SECONDS }} 秒）
                  <el-button text size="small" type="danger" @click="cancelRecording">取消</el-button>
                </span>
                <span v-else-if="uploadingFile" class="im-composer-tip">文件上传中，请稍候...</span>
                <span v-else class="im-composer-tip">
                  <span v-if="burnSeconds > 0" class="im-burn-tip">
                    <i class="fas fa-fire"></i> 阅后即焚 {{ burnLabel(burnSeconds) }} ·
                  </span>
                  支持表情、文件、语音{{ store.activeConversation.type === 'group' ? '，@ 群成员可提醒对方' : '' }}
                  <template v-if="store.settings.max_recipients"> · 单次最多转发 {{ store.settings.max_recipients }} 人</template>
                </span>
              </div>
              <div class="im-composer-box">
                <el-input
                  ref="composerInputRef"
                  v-model="draft"
                  :disabled="activeMuted || isSystemNotify"
                  type="textarea"
                  :rows="3"
                  resize="none"
                  :placeholder="isSystemNotify ? '系统通知会话不支持回复' : (activeMuted ? '您已被禁言' : composerPlaceholder)"
                  @input="onComposerInput"
                  @keydown="onComposerKeydown"
                />
                <el-button type="primary" :loading="store.sending" :disabled="activeMuted || isSystemNotify || !draft.trim()" @click="sendDraft">
                  <i class="fas fa-paper-plane"></i> 发送
                </el-button>
              </div>
            </div>
          </template>
          <div v-else class="im-empty-main">
            <i class="fas fa-comments"></i>
            <div>选择一个会话开始聊天</div>
            <div class="im-empty-hint">也可以打开左侧「企业通讯录」选择同事发起私聊</div>
            <el-button class="im-empty-contacts-btn" size="small" @click="openContactsTab">打开企业通讯录</el-button>
          </div>
        </main>

        <!-- 右侧：群聊成员列表 -->
        <aside v-if="store.activeConversation && store.activeConversation.type === 'group'" class="im-group-panel">
          <div class="im-group-panel-head">
            <span><i class="fas fa-users"></i> 群成员</span>
            <span class="im-group-panel-count">{{ groupMembers.length }}</span>
          </div>
          <div class="im-group-member-list">
            <div
              v-for="m in groupMembers"
              :key="m.id"
              class="im-group-member"
              :class="{ owner: m.role === 'owner', admin: m.role === 'admin' }"
            >
              <div class="im-gm-avatar" @contextmenu.prevent.stop="openUserCard(m, $event)">
                <img v-if="m.avatar" :src="avatarSrc(m.avatar)" alt="" />
                <i v-else class="fas fa-user"></i>
                <span v-if="m.role === 'owner'" class="im-gm-role-badge owner" title="群主"><i class="fas fa-crown"></i></span>
                <span v-else-if="m.role === 'admin'" class="im-gm-role-badge admin" title="群管理员"><i class="fas fa-user-shield"></i></span>
                <span v-if="m.online" class="im-gm-online"></span>
              </div>
              <div class="im-gm-main">
                <div class="im-gm-top">
                  <span class="im-gm-name" :title="m.display_name">{{ m.display_name }}</span>
                  <span class="im-gm-gender" :class="genderClass(m.gender)" :title="genderLabel(m.gender)">
                    <i class="fas" :class="genderIcon(m.gender)"></i>{{ genderLabel(m.gender) }}
                  </span>
                  <span v-if="m.role === 'owner'" class="im-gm-role-text owner">群主</span>
                  <span v-else-if="m.role === 'admin'" class="im-gm-role-text admin">管理员</span>
                </div>
                <div class="im-gm-sub" :title="memberOrgLine(m)">{{ memberOrgLine(m) }}</div>
              </div>
            </div>
          </div>
        </aside>
      </div>

      <!-- 用户名片 -->
      <Teleport to="body">
        <div v-if="profileCard.visible" class="im-card-mask" @click="profileCard.visible = false" @contextmenu.prevent="profileCard.visible = false">
          <div class="im-card" @click.stop>
            <div class="im-card-cover">
              <span v-if="profileCard.user?.online" class="im-card-status online"><i></i> 在线</span>
              <span v-else class="im-card-status"><i></i> 离线</span>
            </div>
            <div class="im-card-body">
              <div class="im-card-avatar-wrap">
                <div class="im-card-avatar">
                  <img v-if="profileCard.user?.avatar" :src="avatarSrc(profileCard.user.avatar)" alt="" />
                  <i v-else class="fas fa-user"></i>
                </div>
              </div>
              <div class="im-card-name-row">
                <span class="im-card-name">{{ profileCard.user?.display_name || profileCard.user?.nickname || '未知用户' }}</span>
                <span class="im-gm-gender" :class="genderClass(profileCard.user?.gender)">
                  <i class="fas" :class="genderIcon(profileCard.user?.gender)"></i>{{ genderLabel(profileCard.user?.gender) }}
                </span>
                <span v-if="profileCard.user?.role === 'owner'" class="im-gm-role-text owner">群主</span>
                <span v-else-if="profileCard.user?.role === 'admin'" class="im-gm-role-text admin">管理员</span>
              </div>
              <div v-if="profileCardUser.nickname && profileCardUser.nickname !== profileCardUser.display_name" class="im-card-nick">
                群昵称：{{ profileCardUser.nickname }}
              </div>
              <div class="im-card-role-line">
                <i class="fas fa-briefcase"></i>
                <span :title="profileCardUser.orgLine">{{ profileCardUser.orgLine }}</span>
              </div>
              <div class="im-card-tags">
                <span v-if="profileCardUser.starred" class="im-card-tag star"><i class="fas fa-star"></i> 星标同事</span>
                <span class="im-card-tag"><i class="fas fa-building"></i> {{ profileCardUser.companyName }}</span>
                <span class="im-card-tag"><i class="fas fa-sitemap"></i> {{ profileCardUser.departmentName }}</span>
                <span class="im-card-tag"><i class="fas fa-user-tag"></i> {{ profileCardUser.bizRoleName }}</span>
              </div>
              <div class="im-card-grid">
                <div class="im-card-field">
                  <span class="im-card-label">账号</span>
                  <span class="im-card-value" :title="profileCardUser.username">{{ profileCardUser.username || '—' }}</span>
                </div>
                <div class="im-card-field">
                  <span class="im-card-label">手机号</span>
                  <span class="im-card-value" :title="profileCardUser.phone">{{ profileCardUser.phone || '未填写' }}</span>
                </div>
                <div class="im-card-field">
                  <span class="im-card-label">在线状态</span>
                  <span class="im-card-value" :class="{ 'im-card-online': profileCardUser.online }">{{ profileCardUser.online ? '在线' : '离线' }}</span>
                </div>
                <div class="im-card-field">
                  <span class="im-card-label">群内身份</span>
                  <span class="im-card-value">{{ profileCardUser.role ? roleLabel(profileCardUser.role) : '—' }}</span>
                </div>
              </div>
              <div class="im-card-foot">右键查看名片 · 点击空白处关闭</div>
            </div>
          </div>
        </div>
      </Teleport>

      <!-- 会话右键菜单 -->
      <Teleport to="body">
        <div v-if="convMenu.visible" class="im-ctx-mask" @click="convMenu.visible = false" @contextmenu.prevent="convMenu.visible = false"></div>
        <div v-if="convMenu.visible" class="im-ctx-menu" :style="{ left: convMenu.x + 'px', top: convMenu.y + 'px' }">
          <button type="button" @click="ctxTogglePin">{{ convMenu.conv?.is_pinned ? '取消置顶' : '置顶会话' }}</button>
          <button type="button" @click="ctxToggleMute">{{ convMenu.conv?.is_muted ? '取消免打扰' : '消息免打扰' }}</button>
          <template v-if="convMenu.conv?.type === 'group'">
            <button type="button" @click="ctxRenameGroup">修改群名称</button>
            <button type="button" @click="ctxSetNickname">我的群昵称</button>
            <button type="button" class="danger" @click="ctxLeaveGroup">退出群聊</button>
            <button v-if="convMenu.conv?.my_role === 'owner'" type="button" class="danger" @click="ctxDisbandGroup">解散群聊</button>
          </template>
          <template v-else-if="convMenu.conv?.type === 'private'">
            <button type="button" class="danger" @click="ctxDeleteConversation">删除会话</button>
          </template>
        </div>
      </Teleport>

      <!-- 新建群聊 -->
      <el-dialog v-model="groupDialogVisible" title="发起群聊" width="520px" append-to-body>
        <el-form label-width="70px">
          <el-form-item label="群名称">
            <el-input v-model="groupForm.name" maxlength="40" placeholder="请输入群聊名称" />
          </el-form-item>
          <el-form-item label="群成员">
            <el-select v-model="groupForm.memberIds" multiple filterable placeholder="选择同事（可搜索）" style="width: 100%">
              <el-option
                v-for="c in store.contacts"
                :key="c.id"
                :label="c.display_name + (c.role_name ? ' · ' + c.role_name : '')"
                :value="c.id"
              />
            </el-select>
          </el-form-item>
        </el-form>
        <template #footer>
          <el-button @click="groupDialogVisible = false">取消</el-button>
          <el-button type="primary" :loading="groupCreating" :disabled="!groupForm.name.trim() || !groupForm.memberIds.length" @click="createGroup">
            创建群聊
          </el-button>
        </template>
      </el-dialog>

      <!-- 群成员管理 -->
      <el-dialog v-model="memberDialogVisible" title="群聊管理" width="680px" append-to-body>
        <div class="im-group-tools">
          <el-button size="small" @click="renameGroup"><i class="fas fa-edit"></i> 修改群名称</el-button>
          <el-button size="small" @click="setMyNickname"><i class="fas fa-id-badge"></i> 我的群昵称</el-button>
          <el-button size="small" @click="openAnnouncementDialog"><i class="fas fa-bullhorn"></i> 群公告</el-button>
          <el-button v-if="isSystemAdmin" size="small" type="warning" @click="openBotDialog"><i class="fas fa-robot"></i> AI 机器人</el-button>
        </div>
        <div v-if="store.activeConversation?.bot" class="im-bot-summary">
          <i class="fas fa-robot"></i>
          <span>{{ store.activeConversation.bot.name }}</span>
          <span class="im-bot-personality">{{ store.activeConversation.bot.personality || '群内 AI 助手' }}</span>
          <el-tag v-if="store.activeConversation.bot.proactive_enabled" size="small" type="success">主动参与 {{ store.activeConversation.bot.proactive_probability }}%</el-tag>
        </div>
        <div v-if="groupMembers.length" class="im-member-list">
          <div v-for="m in groupMembers" :key="m.id" class="im-member-item">
            <div class="im-member-avatar" @contextmenu.prevent.stop="openUserCard(m, $event)">
              <img v-if="m.avatar" :src="avatarSrc(m.avatar)" alt="" />
              <i v-else class="fas fa-user"></i>
            </div>
            <div class="im-contact-main">
              <div class="im-contact-name">
                {{ m.display_name }}
                <span v-if="m.nickname && m.nickname !== m.original_name" class="im-member-nickname">{{ m.nickname }}</span>
              </div>
              <div class="im-contact-sub">
                {{ m.original_name || m.role_name || '员工' }}<span v-if="m.id === currentUserId">（我）</span>
                <span v-if="m.is_muted_by_admin" class="im-member-muted">已禁言{{ muteText(m) }}</span>
              </div>
              <div class="im-member-org" :title="memberOrgLine(m)">{{ memberOrgLine(m) }}</div>
            </div>
            <el-tag size="small" :type="m.role === 'owner' ? 'danger' : (m.role === 'admin' ? 'warning' : 'info')">
              {{ roleLabel(m.role) }}
            </el-tag>
            <div class="im-member-actions">
              <el-button
                v-if="store.activeConversation?.my_role === 'owner' && m.role !== 'owner'"
                text size="small" type="primary" @click="toggleAdmin(m)"
              >{{ m.role === 'admin' ? '取消管理' : '设为管理' }}</el-button>
              <el-button
                v-if="canManageMember(m)"
                text size="small" type="warning" @click="openMuteDialog(m)"
              >{{ m.is_muted_by_admin ? '禁言设置' : '禁言' }}</el-button>
              <el-button
                v-if="canManageMember(m)"
                text size="small" type="danger" @click="removeMember(m.id)"
              >移除</el-button>
              <el-button
                v-if="store.activeConversation?.my_role === 'owner' && m.role !== 'owner'"
                text size="small" @click="openTransferDialog(m, false)"
              >转让群主</el-button>
            </div>
          </div>
        </div>
        <div v-else class="im-empty-small">暂无成员信息</div>
        <div v-if="store.activeConversation?.can_manage_group" class="im-member-add">
          <el-select v-model="newMemberIds" multiple filterable placeholder="添加新成员" style="width: 100%">
            <el-option
              v-for="c in addableContacts"
              :key="c.id"
              :label="c.display_name + (c.role_name ? ' · ' + c.role_name : '')"
              :value="c.id"
            />
          </el-select>
          <el-button type="primary" :disabled="!newMemberIds.length" :loading="addingMembers" @click="addGroupMembers">添加</el-button>
        </div>
        <template #footer>
          <div class="im-group-footer">
            <div>
              <el-button v-if="store.activeConversation?.my_role === 'owner'" size="small" @click="openTransferDialog(null, true)">转让并退出</el-button>
              <el-button size="small" type="warning" plain @click="leaveCurrentGroup">退出群聊</el-button>
            </div>
            <el-button v-if="store.activeConversation?.my_role === 'owner'" size="small" type="danger" @click="disbandCurrentGroup">解散群聊</el-button>
          </div>
        </template>
      </el-dialog>

      <!-- 禁言设置 -->
      <el-dialog v-model="muteDialogVisible" :title="`禁言设置 · ${muteTarget?.display_name || ''}`" width="420px" append-to-body>
        <el-radio-group v-model="muteMinutes" class="im-mute-options">
          <el-radio :value="10">10 分钟</el-radio>
          <el-radio :value="60">1 小时</el-radio>
          <el-radio :value="1440">1 天</el-radio>
          <el-radio :value="10080">7 天</el-radio>
          <el-radio :value="-1">永久禁言</el-radio>
        </el-radio-group>
        <template #footer>
          <el-button v-if="muteTarget?.is_muted_by_admin" @click="confirmMute(true)">解除禁言</el-button>
          <el-button @click="muteDialogVisible = false">取消</el-button>
          <el-button type="primary" @click="confirmMute(false)">确定</el-button>
        </template>
      </el-dialog>

      <!-- 转让群主 -->
      <el-dialog v-model="transferDialogVisible" title="转让群主" width="440px" append-to-body>
        <el-form label-width="90px">
          <el-form-item label="新群主">
            <el-select v-model="transferTargetId" filterable placeholder="选择其他群成员" style="width: 100%">
              <el-option v-for="m in transferCandidates" :key="m.id" :label="m.display_name" :value="m.id" />
            </el-select>
          </el-form-item>
          <el-form-item label="转让后">
            <el-checkbox v-model="transferLeave">退出群聊</el-checkbox>
          </el-form-item>
        </el-form>
        <template #footer>
          <el-button @click="transferDialogVisible = false">取消</el-button>
          <el-button type="primary" :disabled="!transferTargetId" @click="confirmTransfer">确定转让</el-button>
        </template>
      </el-dialog>

      <!-- 群公告 -->
      <el-dialog v-model="announcementDialogVisible" title="群公告" width="560px" append-to-body>
        <el-input
          v-model="announcementForm.content" type="textarea" :rows="7" maxlength="5000" show-word-limit
          :readonly="!store.activeConversation?.can_manage_group" placeholder="填写群公告，所有群成员均可查看"
        />
        <div v-if="store.activeConversation?.can_manage_group" class="im-announcement-pin">
          <el-checkbox v-model="announcementForm.is_pinned">置顶群公告</el-checkbox>
        </div>
        <template #footer>
          <el-button @click="announcementDialogVisible = false">关闭</el-button>
          <el-button v-if="store.activeConversation?.can_manage_group" type="primary" @click="saveAnnouncement">发布公告</el-button>
        </template>
      </el-dialog>

      <!-- 群 AI 机器人：仅系统超级管理员可见 -->
      <el-dialog v-model="botDialogVisible" title="群 AI 机器人" width="640px" append-to-body>
        <el-form label-width="105px">
          <el-form-item label="机器人名称"><el-input v-model="botForm.name" maxlength="40" placeholder="例如：小智" /></el-form-item>
          <el-form-item label="性格特征"><el-input v-model="botForm.personality" type="textarea" :rows="2" maxlength="500" placeholder="例如：热情、严谨、乐于助人" /></el-form-item>
          <el-form-item label="说话风格"><el-input v-model="botForm.speaking_style" type="textarea" :rows="2" maxlength="500" placeholder="例如：简洁自然，偶尔幽默，使用中文" /></el-form-item>
          <el-form-item label="使用模型">
            <div class="im-bot-cap">
              <el-select v-model="botForm.model_config_id" clearable filterable placeholder="不指定（跟随系统模型路由策略）" style="width: 100%">
                <el-option v-for="m in botModels" :key="m.id" :label="`${m.name}（${m.model_name}）`" :value="m.id" />
              </el-select>
              <div class="im-bot-field-tip">不指定时保持现状走系统模型路由策略；指定后机器人固定使用该模型，若该模型不可用则自动回退系统路由</div>
            </div>
          </el-form-item>
          <el-form-item label="启用工具">
            <div class="im-bot-cap">
              <el-checkbox-group v-model="botForm.enabled_tools" class="im-bot-tool-group">
                <el-checkbox v-for="t in botToolOptions" :key="t.name" :label="t.name">{{ t.label }}</el-checkbox>
              </el-checkbox-group>
              <div class="im-bot-field-tip">勾选后机器人可在群聊中调用这些内置工具（以提问成员的权限执行），未勾选则不启用工具</div>
            </div>
          </el-form-item>
          <el-form-item label="Skills">
            <div class="im-bot-cap">
              <el-select v-model="botForm.skill_ids" multiple filterable clearable placeholder="选择要注入机器人的 Skills（可选）" style="width: 100%">
                <el-option v-for="s in botSkills" :key="s.id" :label="s.name" :value="s.id" />
              </el-select>
              <div class="im-bot-field-tip">勾选的技能知识会注入机器人上下文（管理入口：AI 技能管理）</div>
            </div>
          </el-form-item>
          <el-form-item label="MCP 服务">
            <div class="im-bot-cap">
              <el-select v-model="botForm.mcp_server_ids" multiple filterable clearable placeholder="选择要授予机器人的 MCP 服务（可选）" style="width: 100%">
                <el-option v-for="s in botMcpServers" :key="s.id" :label="`${s.name}（${s.tools_count || 0}个工具）`" :value="s.id" />
              </el-select>
              <div class="im-bot-field-tip">MCP 工具会追加到机器人可用工具中（管理入口：MCP 服务）</div>
            </div>
          </el-form-item>
          <el-form-item label="主动参与聊天"><el-switch v-model="botForm.proactive_enabled" /></el-form-item>
          <template v-if="botForm.proactive_enabled">
            <el-form-item label="参与概率"><el-input-number v-model="botForm.proactive_probability" :min="0" :max="100" /> <span class="im-form-unit">%</span></el-form-item>
            <el-form-item label="冷却时间"><el-input-number v-model="botForm.cooldown_minutes" :min="0" :max="1440" /> <span class="im-form-unit">分钟</span></el-form-item>
          </template>
        </el-form>
        <div class="im-bot-tip">群内 @AI 或 @{{ botForm.name || '机器人名称' }} 可直接召唤；开启主动参与后，机器人会根据群消息概率发言，也可以 @ 群成员。</div>
        <template #footer>
          <el-button v-if="store.activeConversation?.bot" type="danger" plain @click="removeBot">移除机器人</el-button>
          <el-button @click="botDialogVisible = false">取消</el-button>
          <el-button type="primary" :loading="savingBot" @click="saveBot">保存配置</el-button>
        </template>
      </el-dialog>

      <!-- 转发选择 -->
      <el-dialog v-model="forwardDialogVisible" title="转发消息" width="560px" append-to-body>
        <div class="im-forward-tip">选择同事（私聊）或群聊，多选后将各发送一条消息</div>
        <el-tabs v-model="forwardTab">
          <el-tab-pane label="同事" name="contacts">
            <el-checkbox-group v-model="forwardRecipientIds" class="im-forward-grid">
              <el-checkbox v-for="c in store.contacts" :key="c.id" :value="c.id" :label="c.id">
                {{ c.display_name }}
              </el-checkbox>
            </el-checkbox-group>
          </el-tab-pane>
          <el-tab-pane label="群聊" name="groups">
            <el-checkbox-group v-model="forwardConversationIds" class="im-forward-grid">
              <el-checkbox
                v-for="conv in groupConversations"
                :key="conv.id"
                :value="conv.id"
                :label="conv.id"
              >
                {{ conv.title }}
              </el-checkbox>
            </el-checkbox-group>
            <div v-if="!groupConversations.length" class="im-empty-small">暂无群聊</div>
          </el-tab-pane>
        </el-tabs>
        <template #footer>
          <el-button @click="forwardDialogVisible = false">取消</el-button>
          <el-button type="primary" :loading="forwarding" :disabled="!forwardTargetCount" @click="confirmForward">
            转发（{{ forwardTargetCount }}）
          </el-button>
        </template>
      </el-dialog>

      <!-- 合并转发查看 -->
      <el-dialog v-model="bundleDialogVisible" :title="bundleTitle" width="680px" append-to-body>
        <div class="im-bundle-list">
          <div v-for="(bm, i) in bundleMessages" :key="i" class="im-bundle-msg">
            <div class="im-bundle-msg-head">
              <span class="im-bundle-msg-sender">{{ bm.sender_name || '用户' }}</span>
              <span class="im-bundle-msg-time">{{ formatTime(bm.created_at) }}</span>
            </div>
            <div class="im-bundle-msg-content">{{ bundlePreview(bm, false) }}</div>
          </div>
          <div v-if="!bundleMessages.length" class="im-empty-small">暂无内容</div>
        </div>
      </el-dialog>

      <!-- 分享查看器 -->
      <ShareViewerDialog v-model:visible="shareViewerVisible" :share-id="viewingShareId" />
    </template>
  </div>
</template>

<script setup>
import { ref, reactive, computed, watch, nextTick, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import api from '../api'
import { useImStore } from '../stores/im'
import { useAppStore } from '../stores'
import ShareViewerDialog from '../components/share/ShareViewerDialog.vue'
import ContactTree from '../components/share/ContactTree.vue'

const route = useRoute()
const router = useRouter()
const store = useImStore()
const appStore = useAppStore()

const currentUser = computed(() => appStore.user || {})
const currentUserId = computed(() => currentUser.value.id || store.settings.current_user_id || null)
const myAvatar = computed(() => store.settings.current_user_avatar || currentUser.value.avatar || '')
const isSystemAdmin = computed(() => !!store.settings.current_user_is_admin || !!currentUser.value.is_admin || !!currentUser.value.role?.is_admin)
const isSystemNotify = computed(() => store.activeConversation?.type === 'system')
const activeMuted = computed(() => {
  const conv = store.activeConversation
  if (!conv || conv.type !== 'group') return false
  return !!conv.members?.find(m => Number(m.id) === Number(currentUserId.value))?.is_muted_by_admin
})
const composerPlaceholder = computed(() => {
  const bot = store.activeConversation?.bot
  const botTip = bot ? `；@AI 或 @${bot.name} 可召唤 ${bot.name}` : ''
  return `输入消息，Enter 发送，Shift+Enter 换行${botTip}`
})

const EMOJI_LIST = [
  '😀', '😁', '😂', '🤣', '😊', '😍', '🥰', '😘',
  '😎', '🤔', '😅', '😭', '😡', '😴', '😱', '🤝',
  '👍', '👎', '👏', '🙏', '💪', '👌', '✌️', '❤️',
  '🔥', '🎉', '💯', '✅', '❌', '⭐', '💡', '🚀',
  '📌', '📎', '📁', '📷', '🎵', '☕', '🍺', '🌹',
]
const MAX_FILE_SIZE = 20 * 1024 * 1024
const MAX_RECORD_SECONDS = 120
const BURN_OPTIONS = [
  { value: 0, label: '关闭' },
  { value: 10, label: '10 秒' },
  { value: 30, label: '30 秒' },
  { value: 60, label: '1 分钟' },
  { value: 300, label: '5 分钟' },
  { value: 600, label: '10 分钟' },
  { value: 3600, label: '1 小时' },
  { value: 86400, label: '1 天' },
]
const burnVisible = ref(false)
const burnSeconds = ref(0)
const nowTick = ref(Date.now())
let msgExpireTimer = null

const draft = ref('')
const composerInputRef = ref(null)
const mentionTypedAt = ref(-1)
const searchKeyword = ref('')
const searchMode = ref(false)
const searchResults = ref([])
const contactKeyword = ref('')
const contactFilter = ref('all')
const sidebarTab = ref('messages')
const mobileChatOpen = ref(false)
const mobileContactsOpen = ref(false)
const messageScrollRef = ref(null)

const convMenu = reactive({ visible: false, x: 0, y: 0, conv: null })
const profileCard = reactive({ visible: false, user: null })

// 会话列表左滑删除（仅私聊）：删除仅对自己不可见
const CONV_SWIPE_WIDTH = 72
const swipedConvId = ref(null)
const swipeState = reactive({
  convId: null, pointerId: null, startX: 0, startY: 0,
  baseOffset: 0, offset: 0, direction: null, moved: false,
})
let suppressConvClickId = null
let suppressConvClickUntil = 0

function convSwipeStyle(conv) {
  if (conv.type !== 'private') return {}
  const offset = swipeState.convId === conv.id
    ? swipeState.offset
    : (swipedConvId.value === conv.id ? -CONV_SWIPE_WIDTH : 0)
  return { transform: `translateX(${offset}px)` }
}

function closeConvSwipe() {
  swipedConvId.value = null
}

function onConvPointerDown(e, conv) {
  if (conv.type !== 'private') return
  if (e.pointerType === 'mouse' && e.button !== 0) return
  if (swipedConvId.value && swipedConvId.value !== conv.id) {
    swipedConvId.value = null
  }
  const base = swipedConvId.value === conv.id ? -CONV_SWIPE_WIDTH : 0
  Object.assign(swipeState, {
    convId: conv.id,
    pointerId: e.pointerId,
    startX: e.clientX,
    startY: e.clientY,
    baseOffset: base,
    offset: base,
    direction: null,
    moved: false,
  })
  try { e.currentTarget.setPointerCapture?.(e.pointerId) } catch {}
}

function onConvPointerMove(e, conv) {
  if (swipeState.convId !== conv.id || swipeState.pointerId !== e.pointerId) return
  const dx = e.clientX - swipeState.startX
  const dy = e.clientY - swipeState.startY
  if (!swipeState.direction) {
    if (Math.abs(dx) < 6 && Math.abs(dy) < 6) return
    if (Math.abs(dy) > Math.abs(dx)) {
      // 纵向滚动时放弃本次横向手势
      swipeState.convId = null
      swipeState.pointerId = null
      return
    }
    swipeState.direction = 'horizontal'
  }
  if (e.cancelable) e.preventDefault()
  swipeState.moved = true
  swipeState.offset = Math.min(0, Math.max(-CONV_SWIPE_WIDTH, swipeState.baseOffset + dx))
}

function finishConvPointer(e, conv, cancelled) {
  if (swipeState.convId !== conv.id || swipeState.pointerId !== e.pointerId) return
  if (swipeState.direction === 'horizontal') {
    const offset = swipeState.offset
    if (!cancelled && offset <= -CONV_SWIPE_WIDTH / 3) {
      swipedConvId.value = conv.id
    } else if (offset > -CONV_SWIPE_WIDTH / 3) {
      swipedConvId.value = null
    }
    if (swipeState.moved) {
      suppressConvClickId = conv.id
      suppressConvClickUntil = Date.now() + 350
    }
  }
  swipeState.convId = null
  swipeState.pointerId = null
  swipeState.direction = null
}

function onConvPointerUp(e, conv) { finishConvPointer(e, conv, false) }
function onConvPointerCancel(e, conv) { finishConvPointer(e, conv, true) }

function onConvClick(conv) {
  if (suppressConvClickId === conv.id && Date.now() < suppressConvClickUntil) {
    suppressConvClickId = null
    return
  }
  if (swipedConvId.value === conv.id) {
    swipedConvId.value = null
    return
  }
  if (swipedConvId.value) {
    swipedConvId.value = null
    return
  }
  selectConversation(conv)
}

async function confirmDeleteConversation(conv) {
  if (!conv || conv.type !== 'private') return
  closeConvSwipe()
  try {
    await ElMessageBox.confirm(
      '删除后仅您自己不可见，对方的消息列表中不受影响。对方再发来新消息时该会话会重新出现，且只显示新消息。确定删除吗？',
      '删除私聊会话',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' }
    )
    const wasActive = store.activeId === conv.id
    await store.deleteConversation(conv.id)
    if (wasActive) {
      mobileChatOpen.value = false
      exitSelectMode()
    }
    ElMessage.success('已删除，仅自己不可见')
  } catch {}
}

function openContactsTab() {
  sidebarTab.value = 'contacts'
  mobileChatOpen.value = false
  mobileContactsOpen.value = true
}

function switchToContacts() {
  sidebarTab.value = sidebarTab.value === 'contacts' ? 'messages' : 'contacts'
  if (sidebarTab.value === 'contacts') mobileChatOpen.value = false
}

function genderLabel(gender) {
  if (gender === 'male') return '男'
  if (gender === 'female') return '女'
  return '未知'
}
function genderIcon(gender) {
  if (gender === 'male') return 'fa-mars'
  if (gender === 'female') return 'fa-venus'
  return 'fa-genderless'
}
function genderClass(gender) {
  if (gender === 'male') return 'male'
  if (gender === 'female') return 'female'
  return 'unknown'
}

function findContactById(id) {
  if (id == null) return null
  const contact = store.contacts.find(c => Number(c.id) === Number(id))
  if (contact) return contact
  const members = store.activeConversation?.members || []
  return members.find(m => Number(m.id) === Number(id)) || null
}

function openUserCard(user, event) {
  if (!user) return
  const fallback = user.id != null ? findContactById(user.id) : null
  const merged = { ...(fallback || {}), ...user }
  if (!merged.avatar && fallback?.avatar) merged.avatar = fallback.avatar
  if (merged.original_name) merged.display_name = merged.original_name
  profileCard.user = merged
  profileCard.visible = true
}

function openUserCardFromMessage(msg, event) {
  if (!msg) return
  if (msg.msg_type === 'ai' && !msg.sender_id && !msg.is_mine) return
  if (msg.is_mine) {
    const self = findContactById(currentUserId.value) || {}
    openUserCard({
      ...self,
      ...currentUser.value,
      id: currentUserId.value,
      display_name: currentUser.value.display_name || currentUser.value.username || self.display_name || '我',
      avatar: myAvatar.value,
      online: true,
    }, event)
    return
  }
  const info = findContactById(msg.sender_id) || {}
  openUserCard({
    ...info,
    id: msg.sender_id,
    display_name: msg.sender_name || info.display_name || '',
    avatar: msg.sender_avatar || info.avatar || '',
  }, event)
}

function memberOrgLine(member) {
  if (!member) return ''
  const company = member.company_name || '未分配公司'
  const dept = member.department_name || '未分配部门'
  const role = member.role_name || '员工'
  return `${company} - ${dept} - ${role}`
}

const profileCardUser = computed(() => {
  const u = profileCard.user || {}
  const companyName = u.company_name || '未分配公司'
  const departmentName = u.department_name || '未分配部门'
  const bizRoleName = u.role_name || '员工'
  return {
    ...u,
    displayName: u.display_name || u.original_name || u.sender_name || u.username || '未知用户',
    companyName,
    departmentName,
    bizRoleName,
    orgLine: `${companyName} - ${departmentName} - ${bizRoleName}`,
  }
})

const modeTitle = computed(() => {
  if (store.connectedMode === 'sse') return '实时连接中（SSE）'
  if (store.connectedMode === 'poll') return '轮询连接中'
  return '未连接'
})

const filteredContacts = computed(() => {
  const kw = contactKeyword.value.trim().toLowerCase()
  return store.contacts.filter(c => {
    if (contactFilter.value === 'star' && !c.starred) return false
    if (!kw) return true
    return (c.display_name || '').toLowerCase().includes(kw) || (c.username || '').toLowerCase().includes(kw)
  })
})

const groupConversations = computed(() =>
  store.conversations.filter(c => c.type === 'group')
)

function parseMsgTime(value) {
  if (!value) return NaN
  return new Date(String(value).replace(' ', 'T')).getTime()
}

function isMsgExpired(msg) {
  if (!msg || msg.is_recalled) return false
  if (msg.is_expired) return true
  if (!msg.expire_at) return false
  const t = parseMsgTime(msg.expire_at)
  return !Number.isNaN(t) && nowTick.value >= t
}

function burnLabel(seconds) {
  const hit = BURN_OPTIONS.find(opt => opt.value === Number(seconds))
  if (hit) return hit.label
  const n = Number(seconds) || 0
  if (n >= 86400) return `${Math.round(n / 86400)} 天`
  if (n >= 3600) return `${Math.round(n / 3600)} 小时`
  if (n >= 60) return `${Math.round(n / 60)} 分钟`
  return `${n} 秒`
}

function burnRemainingText(msg) {
  const t = parseMsgTime(msg?.expire_at)
  if (Number.isNaN(t)) return ''
  let remain = Math.max(0, Math.ceil((t - nowTick.value) / 1000))
  if (remain >= 3600) {
    const h = Math.floor(remain / 3600)
    const m = Math.floor((remain % 3600) / 60)
    return `${h} 小时 ${m} 分后过期`
  }
  if (remain >= 60) {
    const m = Math.floor(remain / 60)
    const s = remain % 60
    return `${m} 分 ${s} 秒后过期`
  }
  return `${remain} 秒后过期`
}

function selectBurn(value) {
  burnSeconds.value = Number(value) || 0
  burnVisible.value = false
}

function burnFields() {
  return burnSeconds.value > 0 ? { burn_seconds: burnSeconds.value } : {}
}

function formatTime(value) {
  if (!value) return ''
  const d = new Date(String(value).replace(' ', 'T'))
  if (Number.isNaN(d.getTime())) return String(value)
  const now = new Date()
  const pad = (n) => String(n).padStart(2, '0')
  if (d.toDateString() === now.toDateString()) {
    return `${pad(d.getHours())}:${pad(d.getMinutes())}`
  }
  return `${d.getMonth() + 1}-${d.getDate()} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

function shortTime(value) {
  if (!value) return ''
  const s = String(value).replace(' ', 'T')
  const d = new Date(s)
  if (Number.isNaN(d.getTime())) return ''
  const now = new Date()
  const pad = (n) => String(n).padStart(2, '0')
  if (d.toDateString() === now.toDateString()) return `${pad(d.getHours())}:${pad(d.getMinutes())}`
  if (d.getFullYear() === now.getFullYear()) return `${d.getMonth() + 1}/${d.getDate()}`
  return `${d.getFullYear()}/${d.getMonth() + 1}/${d.getDate()}`
}

function previewText(conv) {
  const lm = conv.last_message
  if (!lm) return conv.type === 'group' ? '群聊已创建' : '开始聊天吧'
  const prefix = lm.sender_name ? `${lm.sender_name}：` : ''
  if (lm.msg_type === 'recalled' || lm.is_recalled) return `${prefix}该消息已被撤回`
  if (lm.msg_type === 'expired' || lm.is_expired) return `${prefix}该消息已过期`
  if (lm.msg_type === 'share') return `${prefix}[分享] ${lm.payload?.title || lm.content || ''}`
  if (lm.msg_type === 'forward_bundle') return `${prefix}[合并转发]`
  if (lm.msg_type === 'file') return `${prefix}${lm.content || '[文件]'}`
  if (lm.msg_type === 'voice') return `${prefix}${lm.content || '[语音]'}`
  if (lm.msg_type === 'ai') return `${prefix}[AI] ${lm.content || ''}`
  return `${prefix}${lm.content || ''}`
}

function avatarSrc(avatar) {
  return avatar ? `/api/auth/avatar/${avatar}` : ''
}

function msgMentionedMe(msg) {
  if (!msg || msg.is_mine || !['text', 'ai'].includes(msg.msg_type)) return false
  const payload = msg.payload || {}
  if (payload.mention_all) return true
  const uid = currentUserId.value
  if (!uid) return false
  return (payload.mentions || []).some(m => Number(m.id) === Number(uid))
}

// 将文本按 @提及 拆分为片段，用于高亮显示
function textSegments(msg) {
  const text = msg?.content || ''
  if (!msg || !['text', 'ai'].includes(msg.msg_type) || !text) return [{ text, mention: false, me: false }]
  const payload = msg.payload || {}
  const names = []
  ;(payload.mentions || []).forEach(m => { if (m?.name) names.push(m.name) })
  if (payload.mention_all) names.push('所有人')
  if (!names.length) return [{ text, mention: false, me: false }]
  const uid = currentUserId.value
  const myNames = new Set(
    (payload.mentions || [])
      .filter(m => Number(m.id) === Number(uid))
      .map(m => m.name)
  )
  const pattern = [...new Set(names)]
    .sort((a, b) => b.length - a.length)
    .map(n => n.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'))
    .join('|')
  const re = new RegExp(`@(?:${pattern})`, 'g')
  const segments = []
  let last = 0
  let m
  while ((m = re.exec(text))) {
    if (m.index > last) segments.push({ text: text.slice(last, m.index), mention: false, me: false })
    const token = m[0]
    const isMe = !!payload.mention_all || myNames.has(token.slice(1))
    segments.push({ text: token, mention: true, me: isMe })
    last = m.index + token.length
  }
  if (last < text.length) segments.push({ text: text.slice(last), mention: false, me: false })
  return segments.length ? segments : [{ text, mention: false, me: false }]
}

function fileIconClass(ext, name = '') {
  const e = String(ext || (name.includes('.') ? name.split('.').pop() : '') || '').toLowerCase()
  if (['jpg', 'jpeg', 'png', 'gif', 'webp', 'bmp', 'svg'].includes(e)) return 'fa-file-image'
  if (['pdf'].includes(e)) return 'fa-file-pdf'
  if (['doc', 'docx'].includes(e)) return 'fa-file-word'
  if (['xls', 'xlsx', 'csv'].includes(e)) return 'fa-file-excel'
  if (['ppt', 'pptx'].includes(e)) return 'fa-file-powerpoint'
  if (['zip', 'rar', '7z', 'tar', 'gz'].includes(e)) return 'fa-file-archive'
  if (['mp3', 'wav', 'ogg', 'm4a', 'webm', 'amr'].includes(e)) return 'fa-file-audio'
  if (['mp4', 'mov', 'avi', 'mkv'].includes(e)) return 'fa-file-video'
  return 'fa-file'
}

function formatFileSize(size) {
  const n = Number(size) || 0
  if (n < 1024) return `${n} B`
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`
  return `${(n / 1024 / 1024).toFixed(2)} MB`
}

function voiceDuration(msg) {
  return Math.max(1, Math.round(Number(msg?.payload?.duration) || 0))
}

function voiceWidth(msg) {
  return `${Math.min(280, 96 + voiceDuration(msg) * 4)}px`
}

function isSelectable(msg) {
  return msg && !msg.is_recalled && !msg.burn_seconds && !isMsgExpired(msg) && msg.msg_type !== 'system'
}

function canRecall(msg) {
  if (!msg?.is_mine || msg.is_recalled || isMsgExpired(msg)) return false
  const t = new Date(String(msg.created_at).replace(' ', 'T')).getTime()
  if (Number.isNaN(t)) return false
  return Date.now() - t <= 2 * 60 * 1000
}

function bundlePreview(msg, clamp = true) {
  if (!msg) return ''
  if (msg.is_recalled) return '该消息已被撤回'
  if (msg.msg_type === 'expired' || msg.is_expired) return '该消息已过期'
  if (msg.msg_type === 'share') return `[分享] ${msg.payload?.title || 'AI 对话分享'}`
  if (msg.msg_type === 'forward_bundle') return `[合并转发] ${msg.payload?.title || ''}`
  if (msg.msg_type === 'file') return `[文件] ${msg.payload?.name || '文件'}`
  if (msg.msg_type === 'voice') return `[语音] ${Math.max(1, Math.round(Number(msg.payload?.duration) || 0))}"`
  const text = msg.content || ''
  return clamp ? text.slice(0, 60) : text
}

async function scrollToBottom() {
  await nextTick()
  const el = messageScrollRef.value
  if (el) el.scrollTop = el.scrollHeight
}

function selectConversation(conv) {
  if (!conv) return
  store.openConversation(conv.id)
  mobileChatOpen.value = true
  mobileContactsOpen.value = false
  scrollToBottom()
}

async function startPrivateChat(contact) {
  try {
    await store.openPrivate(contact.id)
    mobileChatOpen.value = true
    mobileContactsOpen.value = false
    scrollToBottom()
  } catch {}
}

async function starContact(contact) {
  try {
    await store.toggleStar(contact)
  } catch {}
}

async function toggleConvField(field) {
  const conv = store.activeConversation
  if (!conv) return
  try {
    await store.updateConversation(conv.id, { [field]: !conv[field] })
  } catch {}
}

function openConvMenu(e, conv) {
  closeConvSwipe()
  const x = Math.min(e.clientX, window.innerWidth - 170)
  const y = Math.min(e.clientY, window.innerHeight - (conv.type === 'group' ? 300 : 150))
  Object.assign(convMenu, { visible: true, x: Math.max(8, x), y: Math.max(8, y), conv })
}

async function ctxDeleteConversation() {
  const conv = convMenu.conv
  convMenu.visible = false
  if (!conv || conv.type !== 'private') return
  await confirmDeleteConversation(conv)
}

async function ctxTogglePin() {
  const conv = convMenu.conv
  convMenu.visible = false
  if (!conv) return
  try {
    await store.updateConversation(conv.id, { is_pinned: !conv.is_pinned })
  } catch {}
}

async function ctxToggleMute() {
  const conv = convMenu.conv
  convMenu.visible = false
  if (!conv) return
  try {
    await store.updateConversation(conv.id, { is_muted: !conv.is_muted })
  } catch {}
}

async function doSearch() {
  const q = searchKeyword.value.trim()
  if (!q) return
  searchMode.value = true
  try {
    searchResults.value = await store.searchMessages(q)
  } catch {
    searchResults.value = []
  }
}

function exitSearch() {
  searchMode.value = false
  searchKeyword.value = ''
  searchResults.value = []
}

async function jumpToSearch(item) {
  const convId = item.conversation_id
  exitSearch()
  const conv = store.conversations.find(c => c.id === convId)
  if (conv) {
    selectConversation(conv)
    if (item.id) {
      nextTick(() => {
        const el = document.querySelector(`[data-msg-id="${item.id}"]`)
        if (el) el.scrollIntoView({ block: 'center', behavior: 'smooth' })
      })
    }
  } else {
    await store.openConversation(convId)
    mobileChatOpen.value = true
  }
}

function onMessageScroll(e) {
  if (e.target.scrollTop < 30 && store.hasMoreMap[store.activeId] && !store.loadingOlder) {
    store.loadOlderMessages(store.activeId)
  }
}

async function sendDraft() {
  const content = draft.value.trim()
  const convId = store.activeId
  if (!content || !convId) return
  draft.value = ''
  try {
    const uuid = (crypto?.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(36).slice(2)}`)
    await store.sendMessage(convId, { msg_type: 'text', content, client_uuid: uuid, ...burnFields() })
    burnSeconds.value = 0
    await scrollToBottom()
  } catch {
    draft.value = content
  }
}

function onComposerKeydown(e) {
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
    e.preventDefault()
    sendDraft()
  }
}

function genClientUuid() {
  return crypto?.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(36).slice(2)}`
}

// 表情与 @ 提及
const emojiVisible = ref(false)
const mentionVisible = ref(false)

const mentionCandidates = computed(() =>
  groupMembers.value.filter(m => Number(m.id) !== Number(currentUserId.value))
)

function appendToDraft(text) {
  const cur = draft.value
  if (!cur) draft.value = text
  else if (cur.endsWith(' ') || cur.endsWith('\n')) draft.value = cur + text
  else draft.value = cur + ' ' + text
}

function insertEmoji(emoji) {
  draft.value = (draft.value || '') + emoji
  emojiVisible.value = false
}

function onComposerInput(val) {
  const conv = store.activeConversation
  if (!conv || conv.type !== 'group') {
    mentionVisible.value = false
    mentionTypedAt.value = -1
    return
  }
  const el = composerInputRef.value?.textarea || composerInputRef.value?.$el?.querySelector('textarea')
  const caret = el?.selectionStart ?? (val ? String(val).length : 0)
  if (caret > 0 && String(val || '')[caret - 1] === '@') {
    mentionTypedAt.value = caret - 1
    mentionVisible.value = true
  } else if (mentionTypedAt.value >= 0 && String(val || '')[mentionTypedAt.value] !== '@') {
    mentionVisible.value = false
    mentionTypedAt.value = -1
  }
}

function insertMention(name) {
  const text = `@${name} `
  const cur = draft.value || ''
  const typedAt = mentionTypedAt.value
  if (typedAt >= 0 && cur[typedAt] === '@') {
    const before = cur.slice(0, typedAt)
    const after = cur.slice(typedAt + 1)
    draft.value = before + text + after
    nextTick(() => {
      const el = composerInputRef.value?.textarea || composerInputRef.value?.$el?.querySelector('textarea')
      if (el) {
        const pos = before.length + text.length
        el.focus()
        el.setSelectionRange(pos, pos)
      }
    })
  } else if (!cur) {
    draft.value = text
  } else if (cur.endsWith(' ') || cur.endsWith('\n')) {
    draft.value = cur + text
  } else {
    draft.value = cur + ' ' + text
  }
  mentionVisible.value = false
  mentionTypedAt.value = -1
}

// 文件上传与发送
const fileInputRef = ref(null)
const uploadingFile = ref(false)

function pickFile() {
  fileInputRef.value?.click()
}

async function onFilePicked(e) {
  const file = e.target.files?.[0]
  e.target.value = ''
  const convId = store.activeId
  if (!file || !convId) return
  if (file.size > MAX_FILE_SIZE) {
    ElMessage.warning('文件大小不能超过 20MB')
    return
  }
  uploadingFile.value = true
  try {
    const res = await api.im.uploadFile(file, 'file')
    const info = res.data || {}
    if (!info.url) throw new Error('上传失败')
    await store.sendMessage(convId, {
      msg_type: 'file',
      content: `[文件] ${info.name || file.name}`,
      payload: {
        url: info.url,
        name: info.name || file.name,
        size: info.size || file.size,
        ext: info.ext || (file.name.includes('.') ? file.name.split('.').pop().toLowerCase() : ''),
        mime: info.mime || file.type || '',
      },
      client_uuid: genClientUuid(),
      ...burnFields(),
    })
    burnSeconds.value = 0
    await scrollToBottom()
  } catch {
    ElMessage.error('文件上传失败')
  } finally {
    uploadingFile.value = false
  }
}

async function downloadAttachment(msg) {
  const url = msg?.payload?.url
  if (!url) return
  try {
    const token = localStorage.getItem('token') || ''
    const resp = await fetch(`${url}${url.includes('?') ? '&' : '?'}download=1`, {
      headers: { Authorization: `Bearer ${token}` },
    })
    if (!resp.ok) throw new Error('下载失败')
    const blob = await resp.blob()
    const objUrl = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = objUrl
    a.download = msg.payload?.name || '文件'
    document.body.appendChild(a)
    a.click()
    a.remove()
    setTimeout(() => URL.revokeObjectURL(objUrl), 1000)
  } catch {
    ElMessage.error('文件下载失败，请稍后重试')
  }
}

// 语音录制与播放
const recording = ref(false)
const recordSeconds = ref(0)
const playingAudioId = ref(null)

let mediaRecorder = null
let mediaStream = null
let recordChunks = []
let recordTimer = null
let recordCancelled = false
let recordConvId = null
let audioPlayer = null

const recordingSupported = typeof window !== 'undefined'
  && !!navigator.mediaDevices?.getUserMedia
  && typeof window.MediaRecorder !== 'undefined'

function cleanupRecorder() {
  if (recordTimer) {
    clearInterval(recordTimer)
    recordTimer = null
  }
  if (mediaStream) {
    try { mediaStream.getTracks().forEach(t => t.stop()) } catch {}
    mediaStream = null
  }
  mediaRecorder = null
  recordChunks = []
}

async function toggleRecording() {
  if (recording.value) {
    stopRecording(false)
    return
  }
  if (!recordingSupported) {
    ElMessage.warning('当前浏览器不支持语音录制，请更换 Chrome/Edge 等新版浏览器')
    return
  }
  const convId = store.activeId
  if (!convId) return
  recordConvId = convId
  try {
    mediaStream = await navigator.mediaDevices.getUserMedia({ audio: true })
  } catch {
    ElMessage.error('无法访问麦克风，请检查浏览器权限设置')
    return
  }
  const preferTypes = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4', 'audio/ogg;codecs=opus']
  const mimeType = preferTypes.find(t => {
    try { return window.MediaRecorder.isTypeSupported?.(t) } catch { return false }
  }) || ''
  try {
    mediaRecorder = mimeType ? new MediaRecorder(mediaStream, { mimeType }) : new MediaRecorder(mediaStream)
  } catch {
    cleanupRecorder()
    ElMessage.error('语音录制初始化失败')
    return
  }
  recordChunks = []
  recordCancelled = false
  mediaRecorder.ondataavailable = (ev) => {
    if (ev.data && ev.data.size) recordChunks.push(ev.data)
  }
  mediaRecorder.onstop = () => finishRecording()
  try {
    mediaRecorder.start()
  } catch {
    cleanupRecorder()
    ElMessage.error('语音录制启动失败')
    return
  }
  recording.value = true
  recordSeconds.value = 0
  recordTimer = setInterval(() => {
    recordSeconds.value += 1
    if (recordSeconds.value >= MAX_RECORD_SECONDS) stopRecording(false)
  }, 1000)
}

function stopRecording(cancel = false) {
  recordCancelled = cancel
  if (recordTimer) {
    clearInterval(recordTimer)
    recordTimer = null
  }
  if (mediaRecorder && mediaRecorder.state !== 'inactive') {
    try {
      mediaRecorder.stop()
    } catch {
      finishRecording()
    }
  } else {
    finishRecording()
  }
}

function cancelRecording() {
  stopRecording(true)
}

async function finishRecording() {
  const cancelled = recordCancelled
  const chunks = recordChunks.slice()
  const duration = Math.max(1, recordSeconds.value)
  const mime = mediaRecorder?.mimeType || chunks[0]?.type || 'audio/webm'
  const convId = recordConvId
  recording.value = false
  recordSeconds.value = 0
  cleanupRecorder()
  if (cancelled || !chunks.length || !convId) return
  const baseMime = mime.split(';')[0].trim()
  const extMap = { 'audio/webm': 'webm', 'audio/mp4': 'm4a', 'audio/ogg': 'ogg', 'audio/wav': 'wav', 'audio/mpeg': 'mp3' }
  const ext = extMap[baseMime] || 'webm'
  const blob = new Blob(chunks, { type: baseMime })
  const fileName = `voice-${Date.now()}.${ext}`
  const file = new File([blob], fileName, { type: baseMime })
  try {
    const res = await api.im.uploadFile(file, 'voice')
    const info = res.data || {}
    if (!info.url) throw new Error('上传失败')
    await store.sendMessage(convId, {
      msg_type: 'voice',
      content: `[语音] ${duration}"`,
      payload: {
        url: info.url,
        duration,
        size: info.size || blob.size,
        mime: info.mime || baseMime,
        name: info.name || fileName,
      },
      client_uuid: genClientUuid(),
      ...burnFields(),
    })
    burnSeconds.value = 0
    if (convId === store.activeId) await scrollToBottom()
  } catch {
    ElMessage.error('语音发送失败，请重试')
  }
}

function stopVoice() {
  if (audioPlayer) {
    try { audioPlayer.pause() } catch {}
    audioPlayer = null
  }
  playingAudioId.value = null
}

function toggleVoice(msg) {
  const url = msg?.payload?.url
  if (!url) return
  if (playingAudioId.value === msg.id && audioPlayer) {
    stopVoice()
    return
  }
  stopVoice()
  const audio = new Audio(api.im.authFileUrl(url))
  audioPlayer = audio
  playingAudioId.value = msg.id
  audio.onended = () => {
    if (playingAudioId.value === msg.id) stopVoice()
  }
  audio.onerror = () => {
    if (playingAudioId.value === msg.id) stopVoice()
    ElMessage.error('语音播放失败')
  }
  audio.play().catch(() => {
    if (playingAudioId.value === msg.id) stopVoice()
    ElMessage.error('语音播放失败')
  })
}

// 跳转定位到指定消息
let focusHighlightTimer = null
let pendingFocusMsgId = null

async function focusOnMessage(convId, msgId) {
  if (!convId) return
  pendingFocusMsgId = msgId ? Number(msgId) : null
  await store.openConversation(convId)
  mobileChatOpen.value = true
  mobileContactsOpen.value = false
  await nextTick()
  if (!msgId) {
    pendingFocusMsgId = null
    scrollToBottom()
    return
  }
  const el = messageScrollRef.value?.querySelector(`[data-msg-id="${msgId}"]`)
  if (el) {
    el.scrollIntoView({ block: 'center', behavior: 'smooth' })
    el.classList.add('im-msg-flash')
    if (focusHighlightTimer) clearTimeout(focusHighlightTimer)
    focusHighlightTimer = setTimeout(() => {
      el.classList.remove('im-msg-flash')
      pendingFocusMsgId = null
    }, 2000)
  } else {
    scrollToBottom()
    pendingFocusMsgId = null
  }
}

function handleFocusTarget(target) {
  if (!target?.convId) return
  focusOnMessage(Number(target.convId), target.msgId ? Number(target.msgId) : null)
}

async function handleRecall(msg) {
  try {
    await ElMessageBox.confirm('确定撤回这条消息吗？', '撤回消息', { type: 'warning' })
  } catch { return }
  try {
    await store.recallMessage(msg.id)
    ElMessage.success('已撤回')
  } catch {}
}

function canPhysicallyDelete(msg) {
  const conv = store.activeConversation
  return !!msg && conv?.type === 'group' && (isSystemAdmin.value || conv.my_role === 'owner')
}

async function handleDeleteMessage(msg, permanent) {
  const content = permanent
    ? '彻底删除后，所有群成员都将无法看到该消息，且不可恢复。确定继续吗？'
    : '删除后仅您自己不再看到该消息，其他成员不受影响。确定继续吗？'
  try {
    await ElMessageBox.confirm(content, permanent ? '彻底删除群消息' : '删除消息', { type: 'warning' })
  } catch { return }
  try {
    await store.deleteMessage(msg.id, permanent)
    ElMessage.success(permanent ? '消息已彻底删除' : '已删除，仅自己不可见')
  } catch {}
}

// 多选转发
const selectMode = ref(false)
const selectedMessageIds = ref([])
const forwardDialogVisible = ref(false)
const forwarding = ref(false)
const forwardTab = ref('contacts')
const forwardRecipientIds = ref([])
const forwardConversationIds = ref([])
const forwardMessageIds = ref([])

const forwardTargetCount = computed(() =>
  forwardRecipientIds.value.length + forwardConversationIds.value.length
)

function enterSelectMode(msgs) {
  selectMode.value = true
  selectedMessageIds.value = (msgs || []).filter(isSelectable).map(m => m.id)
}

function exitSelectMode() {
  selectMode.value = false
  selectedMessageIds.value = []
}

function toggleSelectMessage(id) {
  const idx = selectedMessageIds.value.indexOf(id)
  if (idx >= 0) selectedMessageIds.value.splice(idx, 1)
  else selectedMessageIds.value.push(id)
}

function startForward(msgs) {
  const ids = (msgs || []).filter(isSelectable).map(m => m.id)
  if (!ids.length) return
  forwardMessageIds.value = ids
  forwardRecipientIds.value = []
  forwardConversationIds.value = []
  forwardTab.value = 'contacts'
  forwardDialogVisible.value = true
}

function forwardSelected() {
  const msgs = store.activeMessages.filter(m => selectedMessageIds.value.includes(m.id))
  startForward(msgs)
}

async function confirmForward() {
  if (!forwardMessageIds.value.length) return
  if (!forwardTargetCount.value) {
    ElMessage.warning('请选择转发对象')
    return
  }
  forwarding.value = true
  try {
    await store.forwardMessages({
      message_ids: forwardMessageIds.value,
      recipient_ids: forwardRecipientIds.value,
      conversation_ids: forwardConversationIds.value,
    })
    ElMessage.success('转发成功')
    forwardDialogVisible.value = false
    exitSelectMode()
  } catch {} finally {
    forwarding.value = false
  }
}

// 合并转发查看
const bundleDialogVisible = ref(false)
const bundleTitle = ref('合并转发')
const bundleMessages = ref([])

function openBundle(msg) {
  const payload = msg.payload || {}
  bundleTitle.value = payload.title || '合并转发的聊天记录'
  bundleMessages.value = Array.isArray(payload.messages) ? payload.messages : []
  bundleDialogVisible.value = true
}

// 分享查看
const shareViewerVisible = ref(false)
const viewingShareId = ref(null)

function openShare(shareId) {
  if (!shareId) return
  viewingShareId.value = shareId
  shareViewerVisible.value = true
}

// 新建群聊
const groupDialogVisible = ref(false)
const groupCreating = ref(false)
const groupForm = reactive({ name: '', memberIds: [] })

function openGroupDialog() {
  groupForm.name = ''
  groupForm.memberIds = []
  groupDialogVisible.value = true
}

async function createGroup() {
  const name = groupForm.name.trim()
  if (!name || !groupForm.memberIds.length) return
  groupCreating.value = true
  try {
    await store.createGroup(name, groupForm.memberIds)
    groupDialogVisible.value = false
    mobileChatOpen.value = true
    ElMessage.success('群聊已创建')
  } catch {} finally {
    groupCreating.value = false
  }
}

// 群成员
const memberDialogVisible = ref(false)
const newMemberIds = ref([])
const addingMembers = ref(false)

const groupMembers = computed(() => {
  const conv = store.activeConversation
  if (!conv || conv.type !== 'group') return []
  const map = new Map(store.contacts.map(c => [c.id, c]))
  return (conv.members || []).map(m => {
    const info = map.get(m.id)
    const self = Number(m.id) === Number(currentUserId.value)
    const originalName = info?.display_name || (self ? (currentUser.value.display_name || currentUser.value.username) : (m.display_name || m.username)) || info?.username || m.username || `用户 #${m.id}`
    return {
      ...info,
      ...m,
      display_name: m.nickname || originalName,
      original_name: originalName,
      username: m.username || info?.username || '',
      avatar: m.avatar || info?.avatar || '',
      gender: m.gender || info?.gender || '',
      phone: m.phone || info?.phone || '',
      role_name: m.role_name || info?.role_name || (self ? '当前用户' : ''),
      company_id: m.company_id || info?.company_id || null,
      company_name: m.company_name || info?.company_name || '',
      department_id: m.department_id || info?.department_id || null,
      department_name: m.department_name || info?.department_name || '',
      online: !!m.online || !!info?.online,
      starred: !!info?.starred,
    }
  })
})

const transferCandidates = computed(() => groupMembers.value.filter(m => m.role !== 'owner'))

function roleLabel(role) {
  return role === 'owner' ? '群主' : (role === 'admin' ? '管理员' : '成员')
}

function canManageMember(member) {
  const myRole = store.activeConversation?.my_role
  if (member.role === 'owner') return false
  if (myRole === 'owner') return true
  return myRole === 'admin' && member.role === 'member'
}

function muteText(member) {
  if (member.admin_muted) return '（永久）'
  return member.mute_until ? `（至 ${formatTime(member.mute_until)}）` : ''
}

const addableContacts = computed(() => {
  const existing = new Set((store.activeConversation?.members || []).map(m => m.id))
  return store.contacts.filter(c => !existing.has(c.id))
})

function openMemberDialog() {
  newMemberIds.value = []
  memberDialogVisible.value = true
}

async function addGroupMembers() {
  const convId = store.activeId
  if (!convId || !newMemberIds.value.length) return
  addingMembers.value = true
  try {
    await store.addMembers(convId, newMemberIds.value)
    newMemberIds.value = []
    ElMessage.success('成员已添加')
  } catch {} finally {
    addingMembers.value = false
  }
}

async function removeMember(userId) {
  const convId = store.activeId
  if (!convId) return
  try {
    await ElMessageBox.confirm('确定将该成员移出群聊吗？', '移除成员', { type: 'warning' })
  } catch { return }
  try {
    await store.removeMember(convId, userId)
    ElMessage.success('已移除')
  } catch {}
}

async function toggleAdmin(member) {
  const convId = store.activeId
  if (!convId) return
  const nextRole = member.role === 'admin' ? 'member' : 'admin'
  try {
    await store.setMemberRole(convId, member.id, nextRole)
    ElMessage.success(nextRole === 'admin' ? '已设为群管理员' : '已取消群管理员')
  } catch {}
}

const muteDialogVisible = ref(false)
const muteTarget = ref(null)
const muteMinutes = ref(60)

function openMuteDialog(member) {
  muteTarget.value = member
  muteMinutes.value = member.admin_muted ? -1 : 60
  muteDialogVisible.value = true
}

async function confirmMute(unmute) {
  if (!muteTarget.value || !store.activeId) return
  const data = unmute
    ? { unmute: true }
    : (muteMinutes.value === -1 ? { permanent: true } : { minutes: muteMinutes.value })
  try {
    await store.muteMember(store.activeId, muteTarget.value.id, data)
    muteDialogVisible.value = false
    ElMessage.success(unmute ? '已解除禁言' : '禁言设置已生效')
  } catch {}
}

async function renameGroup() {
  const conv = store.activeConversation
  if (!conv) return
  try {
    const { value } = await ElMessageBox.prompt('请输入新的群聊名称', '修改群名称', {
      inputValue: conv.name || '', inputPattern: /\S+/, inputErrorMessage: '群聊名称不能为空',
    })
    await store.updateConversation(conv.id, { name: value.trim() })
    ElMessage.success('群名称已修改')
  } catch {}
}

async function setMyNickname() {
  const conv = store.activeConversation
  if (!conv) return
  try {
    const { value } = await ElMessageBox.prompt('只影响您在本群中的显示名称，留空则使用个人姓名', '我的群昵称', {
      inputValue: conv.my_nickname || '', inputValidator: (v) => !v || v.length <= 40 || '昵称不能超过 40 字',
    })
    await store.updateConversation(conv.id, { nickname: (value || '').trim() })
    ElMessage.success('群昵称已更新')
  } catch {}
}

const announcementDialogVisible = ref(false)
const announcementForm = reactive({ content: '', is_pinned: false })

function openAnnouncementDialog() {
  const conv = store.activeConversation
  announcementForm.content = conv?.announcement || ''
  announcementForm.is_pinned = !!conv?.announcement_pinned
  announcementDialogVisible.value = true
}

async function saveAnnouncement() {
  if (!store.activeId) return
  try {
    await store.updateAnnouncement(store.activeId, announcementForm)
    announcementDialogVisible.value = false
    ElMessage.success('群公告已发布')
  } catch {}
}

const transferDialogVisible = ref(false)
const transferTargetId = ref(null)
const transferLeave = ref(false)

function openTransferDialog(member, leaveAfter) {
  transferTargetId.value = member?.id || null
  transferLeave.value = !!leaveAfter
  transferDialogVisible.value = true
}

async function confirmTransfer() {
  const convId = store.activeId
  if (!convId || !transferTargetId.value) return
  try {
    if (transferLeave.value) {
      await store.leaveGroup(convId, transferTargetId.value)
      memberDialogVisible.value = false
      ElMessage.success('群主已转让，您已退出群聊')
    } else {
      await store.transferGroup(convId, transferTargetId.value)
      ElMessage.success('群主已转让')
    }
    transferDialogVisible.value = false
  } catch {}
}

async function leaveCurrentGroup() {
  const conv = store.activeConversation
  if (!conv) return
  const isOwner = conv.my_role === 'owner'
  try {
    await ElMessageBox.confirm(
      isOwner ? '您是群主，未转让群主直接退出将立即解散该群。也可以先选择“转让并退出”。确定直接退出并解散吗？' : '退出后不会再收到该群消息，确定退出群聊吗？',
      isOwner ? '退出并解散群聊' : '退出群聊',
      { type: 'warning' }
    )
    await store.leaveGroup(conv.id)
    memberDialogVisible.value = false
    ElMessage.success(isOwner ? '群聊已解散' : '已退出群聊')
  } catch {}
}

async function disbandCurrentGroup() {
  const conv = store.activeConversation
  if (!conv) return
  try {
    await ElMessageBox.confirm('解散后全部群成员都会失去该群，聊天记录将一并删除且不可恢复。确定解散吗？', '解散群聊', {
      type: 'error', confirmButtonText: '确定解散', cancelButtonText: '取消',
    })
    await store.disbandGroup(conv.id)
    memberDialogVisible.value = false
    ElMessage.success('群聊已解散')
  } catch {}
}

const botDialogVisible = ref(false)
const savingBot = ref(false)
const botSkills = ref([])
const botMcpServers = ref([])
const botModels = ref([])
// 可选内置工具（名称与后端 AI_TOOLS 定义一致）
const botToolOptions = [
  { name: 'list_export_options', label: '列出导出选项' },
  { name: 'request_export', label: '执行导出' },
  { name: 'parse_uploaded_file', label: '解析/读取上传文件' },
  { name: 'list_query_options', label: '列出查询选项' },
  { name: 'request_query', label: '执行查询' },
  { name: 'list_system_tasks', label: '列出系统任务' },
  { name: 'request_system_task', label: '执行系统任务' },
  { name: 'list_lookup_options', label: '列出信息查询' },
  { name: 'request_lookup', label: '执行信息查询' },
  { name: 'fetch_url', label: '请求外部URL' },
  { name: 'request_profit_share', label: '分润导出' },
  { name: 'create_ticket', label: '创建工单' },
  { name: 'list_pay_channels', label: '列出代付渠道' },
  { name: 'request_pay_withdraw', label: '代付提现' },
  { name: 'save_skill', label: '保存技能/规则' },
  { name: 'send_email', label: '发送邮件' },
  { name: 'create_file', label: '生成文件（Excel/Word/PDF/文本等）' },
  { name: 'generate_image', label: '生成图片' },
  { name: 'list_workflow_resources', label: '列出工作流可用资源' },
  { name: 'create_workflow', label: '生成/创建工作流' },
  { name: 'list_workflows', label: '列出可执行工作流' },
  { name: 'run_workflow', label: '执行混合工作流' },
]
const botForm = reactive({
  name: 'AI 助手', personality: '', speaking_style: '', proactive_enabled: false,
  proactive_probability: 20, cooldown_minutes: 10,
  enabled_tools: [], mcp_server_ids: [], skill_ids: [], model_config_id: null,
})

function loadBotCapabilities() {
  api.ai.getSkills().then(res => {
    botSkills.value = res.data || []
  }).catch(() => {})
  api.mcp.list().then(res => {
    botMcpServers.value = (res.data || []).filter(s => s.is_active)
  }).catch(() => {})
  api.ai.getConfigs().then(res => {
    botModels.value = (res.data || []).filter(m => m.is_active)
  }).catch(() => {})
}

function openBotDialog() {
  const bot = store.activeConversation?.bot
  Object.assign(botForm, {
    name: bot?.name || 'AI 助手', personality: bot?.personality || '', speaking_style: bot?.speaking_style || '',
    proactive_enabled: !!bot?.proactive_enabled, proactive_probability: bot?.proactive_probability ?? 20,
    cooldown_minutes: bot?.cooldown_minutes ?? 10,
    enabled_tools: [...(bot?.enabled_tools || [])],
    mcp_server_ids: [...(bot?.mcp_server_ids || [])],
    skill_ids: [...(bot?.skill_ids || [])],
    model_config_id: bot?.model_config_id || null,
  })
  loadBotCapabilities()
  botDialogVisible.value = true
}

async function saveBot() {
  if (!store.activeId || !botForm.name.trim()) return
  savingBot.value = true
  try {
    await store.saveGroupBot(store.activeId, { ...botForm, name: botForm.name.trim() })
    botDialogVisible.value = false
    ElMessage.success('群 AI 机器人配置已保存')
  } catch {} finally {
    savingBot.value = false
  }
}

async function removeBot() {
  if (!store.activeId) return
  try {
    await ElMessageBox.confirm('移除后机器人将不再回复或主动参与本群聊天，确定移除吗？', '移除 AI 机器人', { type: 'warning' })
    await store.removeGroupBot(store.activeId)
    botDialogVisible.value = false
    ElMessage.success('已移除群 AI 机器人')
  } catch {}
}

async function ctxRenameGroup() {
  const conv = convMenu.conv
  convMenu.visible = false
  if (!conv) return
  try {
    const { value } = await ElMessageBox.prompt('请输入新的群聊名称', '修改群名称', {
      inputValue: conv.name || '', inputPattern: /\S+/, inputErrorMessage: '群聊名称不能为空',
    })
    await store.updateConversation(conv.id, { name: value.trim() })
  } catch {}
}

async function ctxSetNickname() {
  const conv = convMenu.conv
  convMenu.visible = false
  if (!conv) return
  try {
    const { value } = await ElMessageBox.prompt('只影响您在本群中的显示名称', '我的群昵称', { inputValue: conv.my_nickname || '' })
    await store.updateConversation(conv.id, { nickname: (value || '').trim() })
  } catch {}
}

async function ctxLeaveGroup() {
  const conv = convMenu.conv
  convMenu.visible = false
  if (!conv) return
  try {
    await ElMessageBox.confirm(
      conv.my_role === 'owner' ? '您是群主，直接退出将立即解散群聊。确定继续吗？' : '确定退出该群聊吗？',
      '退出群聊', { type: 'warning' }
    )
    await store.leaveGroup(conv.id)
  } catch {}
}

async function ctxDisbandGroup() {
  const conv = convMenu.conv
  convMenu.visible = false
  if (!conv) return
  try {
    await ElMessageBox.confirm('解散后聊天记录将一并删除且不可恢复，确定解散吗？', '解散群聊', { type: 'error' })
    await store.disbandGroup(conv.id)
  } catch {}
}

watch(
  () => store.conversations.map(c => c.id).join(','),
  () => {
    if (swipedConvId.value && !store.conversations.some(c => c.id === swipedConvId.value)) {
      swipedConvId.value = null
    }
    if (swipeState.convId && !store.conversations.some(c => c.id === swipeState.convId)) {
      swipeState.convId = null
      swipeState.pointerId = null
    }
  }
)

watch(
  () => [store.activeId, store.activeMessages.length],
  () => {
    if (pendingFocusMsgId) return
    scrollToBottom()
  }
)

// 全局消息提醒点击后，若已在 IM 页则通过 focusTarget 触发定位
watch(
  () => store.focusTarget,
  (target) => {
    if (target?.convId) {
      handleFocusTarget(target)
      store.focusTarget = null
    }
  }
)

// 路由 query 变化（如从其他页面点击提醒跳转）
watch(
  () => [route.query.conv, route.query.msg],
  async ([conv, msg]) => {
    const convId = Number(conv)
    if (!convId || Number.isNaN(convId)) return
    const msgId = Number(msg)
    await focusOnMessage(convId, msgId && !Number.isNaN(msgId) ? msgId : null)
  }
)

function onGlobalKeydown(e) {
  if (e.key === 'Escape' && profileCard.visible) profileCard.visible = false
}

onMounted(async () => {
  window.addEventListener('keydown', onGlobalKeydown)
  msgExpireTimer = setInterval(() => {
    nowTick.value = Date.now()
  }, 1000)
  await store.fetchSettings()
  if (!store.settings.can_use_im) return
  if (!store.initialized) {
    await store.start()
  } else {
    store.refreshConversations()
  }
  store.loadContacts()
  const convId = Number(route.query.conv)
  const msgId = Number(route.query.msg)
  if (convId && !Number.isNaN(convId)) {
    await focusOnMessage(convId, msgId && !Number.isNaN(msgId) ? msgId : null)
  }
  const shareId = Number(route.query.share)
  if (shareId && !Number.isNaN(shareId)) {
    openShare(shareId)
  }
})

onUnmounted(() => {
  window.removeEventListener('keydown', onGlobalKeydown)
  profileCard.visible = false
  if (msgExpireTimer) {
    clearInterval(msgExpireTimer)
    msgExpireTimer = null
  }
  convMenu.visible = false
  if (recording.value) stopRecording(true)
  stopVoice()
  if (focusHighlightTimer) clearTimeout(focusHighlightTimer)
})
</script>

<style scoped>
.im-page {
  height: calc(100vh - 64px);
  min-height: 520px;
  padding: 12px;
  box-sizing: border-box;
  background: #f5f7fa;
}

.im-no-perm {
  height: 100%;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  color: #909399;
  gap: 10px;
  background: #fff;
  border-radius: 12px;
}
.im-no-perm i { font-size: 42px; }
.im-no-perm-title { font-size: 16px; font-weight: 600; color: #303133; }
.im-no-perm-desc { font-size: 13px; }

.im-shell {
  height: 100%;
  display: flex;
  background: #fff;
  border-radius: 12px;
  overflow: hidden;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.06);
}

/* 左侧会话 */
.im-sidebar {
  width: 280px;
  flex-shrink: 0;
  border-right: 1px solid #ebeef5;
  display: flex;
  flex-direction: column;
  background: #fafbfc;
}
.im-sidebar-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px;
  border-bottom: 1px solid #ebeef5;
}
.im-brand {
  display: flex;
  align-items: center;
  gap: 6px;
  font-weight: 600;
  color: #303133;
  font-size: 15px;
}
.im-brand i { color: var(--el-color-primary); }
.im-mode-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #c0c4cc;
}
.im-mode-dot.sse { background: #67c23a; }
.im-mode-dot.poll { background: #e6a23c; }
.im-side-tabs {
  display: flex;
  gap: 6px;
  padding: 8px 12px;
  border-bottom: 1px solid #ebeef5;
  background: #fff;
}
.im-side-tabs button {
  flex: 1;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  border: 1px solid transparent;
  background: #f4f6f9;
  border-radius: 7px;
  padding: 6px 4px;
  font-size: 12px;
  color: #606266;
  cursor: pointer;
  transition: all 0.15s;
}
.im-side-tabs button:hover { color: var(--el-color-primary); }
.im-side-tabs button.active {
  background: #ecf5ff;
  border-color: #b3d8ff;
  color: var(--el-color-primary);
  font-weight: 600;
}
.im-contacts-panel {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}
.im-search-row { padding: 10px 12px 6px; }
.im-conv-list { flex: 1; overflow-y: auto; padding: 4px 6px 10px; }
.im-conv-swipe {
  position: relative;
  overflow: hidden;
  border-radius: 8px;
  background: #fff;
}
.im-conv-delete-btn {
  position: absolute;
  top: 0;
  right: 0;
  bottom: 0;
  width: 72px;
  border: none;
  padding: 0;
  background: #f56c6c;
  color: #fff;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  z-index: 0;
}
.im-conv-delete-btn:hover { background: #e35b5b; }
.im-conv-item {
  position: relative;
  z-index: 1;
  display: flex;
  gap: 10px;
  padding: 10px 8px;
  border-radius: 8px;
  cursor: pointer;
  background: #fff;
  transition: background 0.15s, transform 0.18s ease;
}
.im-conv-item.swipable {
  touch-action: pan-y;
  user-select: none;
  -webkit-user-select: none;
  will-change: transform;
}
.im-conv-item.dragging { transition: none; }
.im-conv-item:hover { background: #eef2f7; }
.im-conv-item.active { background: #e6f4ff; }
.im-avatar {
  position: relative;
  width: 38px;
  height: 38px;
  border-radius: 10px;
  background: #e6f0ff;
  color: #409eff;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  overflow: visible;
  font-size: 16px;
}
.im-avatar img {
  width: 38px;
  height: 38px;
  object-fit: cover;
  border-radius: 10px;
}
.im-avatar.group { background: #fdf6ec; color: #e6a23c; }
.online-dot {
  position: absolute;
  right: -2px;
  bottom: -2px;
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: #67c23a;
  border: 2px solid #fff;
}
.im-conv-main { flex: 1; min-width: 0; }
.im-conv-top { display: flex; justify-content: space-between; align-items: center; gap: 6px; }
.im-conv-name {
  font-size: 14px;
  font-weight: 500;
  color: #303133;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.muted-icon { color: #c0c4cc; font-size: 11px; margin-right: 3px; }
.pin-icon { color: #e6a23c; font-size: 11px; margin-right: 3px; }
.im-conv-time { font-size: 11px; color: #b0b3b8; flex-shrink: 0; }
.im-conv-bottom { display: flex; align-items: center; justify-content: space-between; margin-top: 4px; gap: 6px; }
.im-conv-preview {
  font-size: 12px;
  color: #909399;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.im-unread {
  background: #f56c6c;
  color: #fff;
  font-size: 11px;
  line-height: 16px;
  min-width: 16px;
  padding: 0 4px;
  border-radius: 8px;
  text-align: center;
  flex-shrink: 0;
}
.im-empty-small {
  text-align: center;
  color: #a8abb2;
  font-size: 12px;
  padding: 20px 10px;
}

/* 搜索 */
.im-search-results { flex: 1; overflow-y: auto; padding: 6px 10px; }
.im-search-head { display: flex; justify-content: space-between; align-items: center; font-size: 12px; color: #909399; margin-bottom: 6px; }
.im-search-item { padding: 8px; border-bottom: 1px solid #f0f2f5; cursor: pointer; }
.im-search-item:hover { background: #f5f7fa; }
.im-search-title { font-size: 12px; color: #606266; }
.im-search-content { font-size: 13px; color: #303133; margin: 3px 0; word-break: break-all; }
.im-search-time { font-size: 11px; color: #b0b3b8; }

/* 中间消息 */
.im-main { flex: 1; min-width: 0; display: flex; flex-direction: column; background: #fff; }
.im-chat-head {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px 16px;
  border-bottom: 1px solid #ebeef5;
  flex-shrink: 0;
}
.im-chat-title { flex: 1; min-width: 0; }
.im-chat-name { display: block; font-size: 15px; font-weight: 600; color: #303133; }
.im-chat-sub { font-size: 12px; color: #909399; }
.star-tag { color: #e6a23c; margin-left: 6px; }
.im-chat-actions { display: flex; align-items: center; gap: 2px; }
.im-mobile-btn, .im-mobile-close {
  display: none;
  border: none;
  background: transparent;
  color: #606266;
  font-size: 16px;
  cursor: pointer;
}
.im-messages {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
  background: #f8fafc;
}
.im-load-older { text-align: center; padding-bottom: 8px; }
.im-msg-row {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin-bottom: 14px;
  position: relative;
  padding: 4px 6px;
  border-radius: 8px;
}
.im-msg-row.mine { justify-content: flex-end; }
.im-msg-row.mine .im-msg-ops { order: -1; }
.im-msg-row.selectable { cursor: pointer; }
.im-msg-row.selectable:hover { background: rgba(64, 158, 255, 0.05); }
.im-msg-row.selected { background: rgba(64, 158, 255, 0.12); }
.im-msg-checkbox { margin-top: 8px; }
.im-msg-row.system { justify-content: center; }
.im-msg-system {
  font-size: 12px;
  color: #909399;
  background: #eef1f5;
  padding: 3px 10px;
  border-radius: 10px;
}
.im-msg-tag {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 12px;
  padding: 3px 10px;
  border-radius: 10px;
  border: 1px dashed #d3d4d6;
  color: #909399;
  background: #f4f4f5;
}
.im-msg-tag.recalled {
  color: #909399;
  background: #f4f4f5;
  border-color: #c8c9cc;
}
.im-msg-tag.expired {
  color: #b88230;
  background: #fdf6ec;
  border-color: #f3d19e;
}
.im-msg-burn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  margin-top: 3px;
  font-size: 11px;
  color: #e6733c;
}
.im-msg-avatar {
  width: 34px;
  height: 34px;
  border-radius: 50%;
  background: #e6f0ff;
  color: #409eff;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  font-size: 14px;
}
.im-msg-avatar.mine { background: #e8f8e8; color: #67c23a; }
.im-msg-avatar img { width: 100%; height: 100%; object-fit: cover; border-radius: 50%; display: block; }
.im-msg-body { max-width: 68%; display: flex; flex-direction: column; }
.im-msg-row.mine .im-msg-body { align-items: flex-end; }
.im-msg-sender { font-size: 12px; color: #909399; margin-bottom: 3px; }
.im-msg-bubble {
  padding: 9px 12px;
  border-radius: 12px;
  background: #fff;
  border: 1px solid #ebeef5;
  font-size: 14px;
  color: #303133;
  line-height: 1.55;
  word-break: break-word;
  white-space: pre-wrap;
}
.im-msg-row.mine .im-msg-bubble {
  background: #d9f0ff;
  border-color: #b3e0ff;
}
.im-msg-bubble.ai { background: #f4f0ff; border-color: #ddd2ff; }
.im-msg-bubble.share, .im-msg-bubble.forward_bundle, .im-msg-bubble.file, .im-msg-bubble.voice {
  padding: 0;
  background: transparent;
  border: none;
}
.im-msg-text { white-space: pre-wrap; }
.im-mention {
  color: #409eff;
  font-weight: 600;
}
.im-mention-me {
  color: #e6a23c;
  background: rgba(230, 162, 60, 0.14);
  padding: 0 3px;
  border-radius: 4px;
}
.im-msg-row.mentioned .im-msg-bubble {
  border-color: #f3c26b;
  box-shadow: 0 0 0 2px rgba(243, 194, 107, 0.25);
}
.im-msg-row.im-msg-flash {
  animation: imMsgFlash 1.2s ease;
}
@keyframes imMsgFlash {
  0% { background: rgba(64, 158, 255, 0.25); }
  100% { background: transparent; }
}

/* 文件消息 */
.im-file-card {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 240px;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 10px;
  padding: 10px 12px;
  cursor: pointer;
  transition: box-shadow 0.15s;
  white-space: normal;
}
.im-file-card:hover { box-shadow: 0 3px 12px rgba(0, 0, 0, 0.1); }
.im-file-icon {
  width: 38px;
  height: 38px;
  border-radius: 8px;
  background: #eef4ff;
  color: #409eff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 18px;
  flex-shrink: 0;
}
.im-file-info { flex: 1; min-width: 0; }
.im-file-name {
  font-size: 13px;
  font-weight: 600;
  color: #303133;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.im-file-meta { font-size: 11px; color: #909399; margin-top: 2px; }
.im-file-dl { color: #909399; font-size: 13px; flex-shrink: 0; }

/* 语音消息 */
.im-voice-card {
  display: flex;
  align-items: center;
  gap: 8px;
  height: 36px;
  padding: 0 12px;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 10px;
  cursor: pointer;
  color: #409eff;
  box-sizing: border-box;
  white-space: nowrap;
  transition: background 0.15s;
}
.im-voice-card:hover { background: #f3f8ff; }
.im-voice-card.playing { background: #e8f2ff; border-color: #b3d8ff; }
.im-voice-wave {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  height: 16px;
  flex: 1;
}
.im-voice-wave i {
  display: inline-block;
  width: 2px;
  background: #409eff;
  border-radius: 1px;
  height: 6px;
}
.im-voice-wave i:nth-child(2) { height: 12px; }
.im-voice-wave i:nth-child(3) { height: 16px; }
.im-voice-wave i:nth-child(4) { height: 10px; }
.im-voice-wave i:nth-child(5) { height: 7px; }
.im-voice-card.playing .im-voice-wave i { animation: imVoiceWave 0.8s ease-in-out infinite; }
.im-voice-card.playing .im-voice-wave i:nth-child(2) { animation-delay: 0.15s; }
.im-voice-card.playing .im-voice-wave i:nth-child(3) { animation-delay: 0.3s; }
.im-voice-card.playing .im-voice-wave i:nth-child(4) { animation-delay: 0.45s; }
.im-voice-card.playing .im-voice-wave i:nth-child(5) { animation-delay: 0.6s; }
@keyframes imVoiceWave {
  0%, 100% { transform: scaleY(0.5); }
  50% { transform: scaleY(1); }
}
.im-voice-duration { font-size: 12px; color: #606266; }
.im-msg-time { font-size: 11px; color: #b0b3b8; margin-top: 3px; }
.im-msg-ops {
  display: none;
  align-items: center;
  gap: 0;
  align-self: center;
}
.im-msg-row:hover .im-msg-ops { display: flex; }

.im-share-card, .im-bundle-card {
  width: 280px;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 10px;
  padding: 10px 12px;
  cursor: pointer;
  transition: box-shadow 0.15s;
  white-space: normal;
}
.im-share-card:hover, .im-bundle-card:hover { box-shadow: 0 3px 12px rgba(0, 0, 0, 0.1); }
.im-share-card-title, .im-bundle-title { font-size: 14px; font-weight: 600; color: #303133; margin-bottom: 6px; }
.im-share-card-title i, .im-bundle-title i { color: var(--el-color-primary); margin-right: 5px; }
.im-share-card-summary, .im-bundle-preview {
  font-size: 12px;
  color: #606266;
  line-height: 1.5;
  max-height: 54px;
  overflow: hidden;
  margin-bottom: 6px;
}
.im-bundle-line { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.im-share-card-meta, .im-bundle-meta { font-size: 11px; color: #909399; display: flex; gap: 8px; }
.im-share-card-note { font-size: 12px; color: #606266; background: #f5f7fa; padding: 4px 6px; border-radius: 6px; margin: 6px 0; }
.im-share-card-action { font-size: 12px; color: var(--el-color-primary); margin-top: 6px; }

.im-select-bar {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 6px 16px;
  background: #f0f9eb;
  border-top: 1px solid #e1f3d8;
  font-size: 13px;
  color: #67c23a;
  flex-shrink: 0;
}
.im-select-bar span { margin-right: auto; }

.im-composer {
  border-top: 1px solid #ebeef5;
  padding: 8px 12px 12px;
  flex-shrink: 0;
  background: #fff;
}
.im-composer-tools { display: flex; align-items: center; justify-content: flex-start; gap: 2px; margin-bottom: 4px; min-height: 28px; }
.im-composer-tip { font-size: 11px; color: #a8abb2; margin-left: auto; }
.im-burn-active { color: #e6733c !important; background: rgba(230, 115, 60, 0.1); }
.im-burn-tip { color: #e6733c; }
.im-burn-picker { display: flex; flex-direction: column; gap: 2px; }
.im-burn-picker-title { font-size: 12px; color: #909399; padding: 2px 6px 6px; }
.im-burn-option {
  display: flex;
  align-items: center;
  justify-content: space-between;
  border: none;
  background: transparent;
  padding: 6px 8px;
  border-radius: 6px;
  font-size: 13px;
  color: #303133;
  cursor: pointer;
  text-align: left;
}
.im-burn-option:hover { background: #f5f7fa; }
.im-burn-option.active { color: #e6733c; background: #fff3ec; font-weight: 600; }
.im-composer-box { display: flex; gap: 8px; align-items: flex-end; }
.im-composer-box :deep(.el-textarea) { flex: 1; }
.im-hidden-input { display: none; }
.im-recording-btn { color: #f56c6c !important; }
.im-recording-tip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: #f56c6c;
  margin-left: 6px;
}
.im-recording-tip .rec-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #f56c6c;
  animation: recPulse 1s ease-in-out infinite;
}
@keyframes recPulse {
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.35; transform: scale(0.75); }
}
.im-emoji-grid {
  display: grid;
  grid-template-columns: repeat(8, 1fr);
  gap: 2px;
}
.im-emoji-item {
  border: none;
  background: transparent;
  font-size: 20px;
  line-height: 1;
  padding: 5px 0;
  border-radius: 6px;
  cursor: pointer;
}
.im-emoji-item:hover { background: #f0f4ff; }
.im-mention-picker { max-height: 240px; overflow-y: auto; }
.im-mention-picker-title { font-size: 12px; color: #909399; margin-bottom: 6px; }
.im-mention-all, .im-mention-item {
  padding: 6px 8px;
  border-radius: 6px;
  cursor: pointer;
  font-size: 13px;
  color: #303133;
}
.im-mention-all:hover, .im-mention-item:hover { background: #f0f4ff; color: #409eff; }
.im-mention-all { color: #409eff; font-weight: 500; }

.im-empty-main {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  color: #909399;
  font-size: 14px;
}
.im-empty-main i { font-size: 44px; color: #c0c4cc; }
.im-empty-hint { font-size: 12px; color: #b0b3b8; }
.im-empty-contacts-btn { display: none; }

/* 右侧群成员列表 */
.im-group-panel {
  width: 240px;
  flex-shrink: 0;
  border-left: 1px solid #ebeef5;
  display: flex;
  flex-direction: column;
  background: #fafbfc;
}
.im-group-panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 14px;
  font-size: 14px;
  font-weight: 600;
  color: #303133;
  border-bottom: 1px solid #ebeef5;
}
.im-group-panel-head i { color: var(--el-color-primary); margin-right: 6px; }
.im-group-panel-count {
  font-size: 12px;
  font-weight: 500;
  color: #909399;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 10px;
  padding: 1px 8px;
}
.im-group-member-list {
  flex: 1;
  overflow-y: auto;
  padding: 8px 8px 12px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.im-group-member {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 7px 8px;
  border-radius: 9px;
  transition: background 0.15s;
}
.im-group-member:hover { background: #eef2f7; }
.im-group-member.owner { background: linear-gradient(90deg, #fff5f5 0%, rgba(255, 245, 245, 0) 100%); }
.im-gm-avatar {
  position: relative;
  width: 34px;
  height: 34px;
  border-radius: 50%;
  background: #e6f0ff;
  color: #409eff;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  font-size: 14px;
  cursor: context-menu;
}
.im-gm-avatar img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  border-radius: 50%;
}
.im-gm-role-badge {
  position: absolute;
  right: -3px;
  bottom: -3px;
  width: 16px;
  height: 16px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 8px;
  color: #fff;
  border: 1.5px solid #fff;
  box-sizing: border-box;
}
.im-gm-role-badge.owner { background: #f56c6c; }
.im-gm-role-badge.admin { background: #e6a23c; }
.im-gm-online {
  position: absolute;
  left: -1px;
  top: -1px;
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: #22c55e;
  border: 1.5px solid #fff;
  box-sizing: border-box;
}
.im-gm-main { flex: 1; min-width: 0; }
.im-gm-top { display: flex; align-items: center; gap: 4px; min-width: 0; }
.im-gm-name {
  flex: 1;
  min-width: 0;
  font-size: 13px;
  font-weight: 500;
  color: #303133;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.im-gm-gender {
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  gap: 2px;
  height: 16px;
  padding: 0 5px;
  border-radius: 8px;
  font-size: 10px;
  line-height: 16px;
}
.im-gm-gender.male { color: #3b82f6; background: #eff6ff; }
.im-gm-gender.female { color: #ec4899; background: #fdf2f8; }
.im-gm-gender.unknown { color: #94a3b8; background: #f1f5f9; }
.im-gm-role-text {
  flex-shrink: 0;
  font-size: 10px;
  line-height: 16px;
  padding: 0 5px;
  border-radius: 8px;
}
.im-gm-role-text.owner { background: #fef0f0; color: #f56c6c; }
.im-gm-role-text.admin { background: #fdf6ec; color: #e6a23c; }
.im-gm-sub {
  margin-top: 2px;
  font-size: 11px;
  color: #909399;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.im-contacts-search { padding: 10px 12px 4px; }
.im-contact-tabs { display: flex; gap: 6px; padding: 4px 12px 8px; }
.im-contact-tabs button {
  flex: 1;
  border: 1px solid #e4e7ed;
  background: #fff;
  border-radius: 6px;
  font-size: 12px;
  padding: 4px 0;
  cursor: pointer;
  color: #606266;
}
.im-contact-tabs button.active { border-color: var(--el-color-primary); color: var(--el-color-primary); background: #ecf5ff; }
.im-contact-list { flex: 1; overflow-y: auto; padding: 0 6px 10px; }
.im-contact-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 6px;
  border-radius: 8px;
  cursor: pointer;
}
.im-contact-item:hover { background: #eef2f7; }
.im-contact-item.star .im-contact-name::after { content: ' ★'; color: #e6a23c; font-size: 11px; }
.im-contact-main { flex: 1; min-width: 0; }
.im-contact-name { font-size: 13px; color: #303133; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.im-contact-sub { font-size: 11px; color: #909399; display: flex; gap: 6px; }
.online-text { color: #67c23a; }
.starred-icon { color: #e6a23c; }

/* 用户名片 */
.im-card-mask {
  position: fixed;
  inset: 0;
  z-index: 4100;
  background: rgba(15, 23, 42, 0.32);
  backdrop-filter: blur(2px);
  display: flex;
  align-items: center;
  justify-content: center;
  animation: imCardFade 0.15s ease-out;
}
.im-card {
  width: 360px;
  max-width: calc(100vw - 32px);
  max-height: calc(100vh - 40px);
  overflow-y: auto;
  background: #fff;
  border-radius: 16px;
  box-shadow: 0 24px 60px rgba(15, 23, 42, 0.28);
  animation: imCardPop 0.18s ease-out;
}
.im-card-cover {
  position: relative;
  height: 86px;
  background: linear-gradient(135deg, #2563eb 0%, #4f46e5 52%, #7c3aed 100%);
  overflow: hidden;
}
.im-card-cover::after {
  content: '';
  position: absolute;
  right: -30px;
  top: -40px;
  width: 120px;
  height: 120px;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.12);
}
.im-card-cover::before {
  content: '';
  position: absolute;
  left: -20px;
  bottom: -50px;
  width: 100px;
  height: 100px;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.08);
}
.im-card-status {
  position: absolute;
  right: 12px;
  top: 12px;
  z-index: 1;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 9px;
  border-radius: 10px;
  background: rgba(255, 255, 255, 0.18);
  color: #fff;
  font-size: 11px;
}
.im-card-status i {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #cbd5e1;
  display: inline-block;
}
.im-card-status.online i { background: #4ade80; box-shadow: 0 0 6px #4ade80; }
.im-card-body {
  position: relative;
  padding: 0 20px 16px;
}
.im-card-avatar-wrap { margin-top: -34px; }
.im-card-avatar {
  width: 72px;
  height: 72px;
  border-radius: 50%;
  border: 4px solid #fff;
  background: #e6f0ff;
  color: #409eff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 28px;
  overflow: hidden;
  box-sizing: border-box;
  box-shadow: 0 4px 14px rgba(15, 23, 42, 0.16);
}
.im-card-avatar img { width: 100%; height: 100%; object-fit: cover; }
.im-card-name-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 10px;
}
.im-card-name { font-size: 19px; font-weight: 700; color: #0f172a; }
.im-card-nick { margin-top: 4px; font-size: 12px; color: #64748b; }
.im-card-role-line {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 8px;
  font-size: 13px;
  color: #475569;
}
.im-card-role-line i { color: #6366f1; flex-shrink: 0; }
.im-card-role-line span { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.im-card-tags { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; }
.im-card-tag {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  max-width: 100%;
  padding: 3px 8px;
  border-radius: 6px;
  background: #f1f5f9;
  color: #475569;
  font-size: 11px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.im-card-tag i { color: #64748b; flex-shrink: 0; }
.im-card-tag.star { background: #fef3c7; color: #b45309; }
.im-card-tag.star i { color: #f59e0b; }
.im-card-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
  margin-top: 14px;
}
.im-card-field {
  min-width: 0;
  padding: 8px 10px;
  border-radius: 9px;
  background: #f8fafc;
  border: 1px solid #eef2f7;
}
.im-card-label { display: block; margin-bottom: 3px; font-size: 11px; color: #94a3b8; }
.im-card-value {
  display: block;
  font-size: 13px;
  color: #334155;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.im-card-online { color: #16a34a; font-weight: 600; }
.im-card-foot { margin-top: 14px; text-align: center; font-size: 11px; color: #cbd5e1; }
@keyframes imCardFade {
  from { opacity: 0; }
  to { opacity: 1; }
}
@keyframes imCardPop {
  from { opacity: 0; transform: translateY(8px) scale(0.97); }
  to { opacity: 1; transform: translateY(0) scale(1); }
}

/* 右键菜单 */
.im-ctx-mask { position: fixed; inset: 0; z-index: 3998; }
.im-ctx-menu {
  position: fixed;
  z-index: 3999;
  min-width: 130px;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  box-shadow: 0 6px 20px rgba(0, 0, 0, 0.14);
  padding: 4px;
}
.im-ctx-menu button {
  display: block;
  width: 100%;
  border: none;
  background: transparent;
  text-align: left;
  padding: 8px 12px;
  font-size: 13px;
  color: #303133;
  border-radius: 6px;
  cursor: pointer;
}
.im-ctx-menu button:hover { background: #ecf5ff; color: var(--el-color-primary); }

/* 弹窗内部 */
.im-forward-tip { font-size: 12px; color: #909399; margin-bottom: 8px; }
.im-forward-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 6px 12px;
  max-height: 280px;
  overflow-y: auto;
}
.im-member-list { max-height: 300px; overflow-y: auto; }
.im-member-item { display: flex; align-items: center; gap: 10px; padding: 8px 4px; border-bottom: 1px solid #f0f2f5; }
.im-member-avatar {
  width: 30px;
  height: 30px;
  border-radius: 50%;
  background: #e6f0ff;
  color: #409eff;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  font-size: 12px;
  cursor: context-menu;
}
.im-member-avatar img { width: 100%; height: 100%; object-fit: cover; border-radius: 50%; }
.im-member-org {
  margin-top: 2px;
  font-size: 11px;
  color: #a8abb2;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 100%;
}
.im-member-add { display: flex; gap: 8px; margin-top: 12px; }

.im-announcement-banner {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 9px 16px;
  background: #fff8e8;
  border-bottom: 1px solid #faecd8;
  color: #b88230;
  font-size: 13px;
  cursor: pointer;
}
.im-announcement-banner span { flex: 1; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.im-muted-banner { padding: 8px 16px; background: #fef0f0; color: #f56c6c; font-size: 13px; text-align: center; }
.im-group-tools { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 12px; }
.im-group-tools .el-button { margin-left: 0; }
.im-bot-summary { display: flex; align-items: center; gap: 8px; padding: 9px 12px; margin-bottom: 10px; border-radius: 8px; background: #f0f7ff; color: #409eff; }
.im-bot-personality { flex: 1; color: #909399; font-size: 12px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.im-member-item { flex-wrap: wrap; }
.im-member-actions { display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 2px; }
.im-member-actions .el-button { margin-left: 0; }
.im-member-nickname { margin-left: 6px; color: #909399; font-size: 12px; font-weight: normal; }
.im-member-muted { margin-left: 6px; color: #f56c6c; }
.im-group-footer { width: 100%; display: flex; justify-content: space-between; align-items: center; }
.im-mute-options { display: flex; flex-wrap: wrap; gap: 16px; }
.im-announcement-pin { margin-top: 12px; }
.im-form-unit { margin-left: 8px; color: #909399; }
.im-bot-tip { padding: 10px 12px; background: #f5f7fa; color: #909399; font-size: 12px; line-height: 1.7; border-radius: 6px; }
.im-bot-cap { width: 100%; }
.im-bot-tool-group { display: flex; flex-wrap: wrap; gap: 4px 12px; }
.im-bot-field-tip { font-size: 12px; color: #909399; line-height: 1.4; margin-top: 2px; }
.im-ctx-menu button.danger { color: #f56c6c; }
.im-bundle-list { max-height: 460px; overflow-y: auto; }
.im-bundle-msg { padding: 10px 4px; border-bottom: 1px solid #f0f2f5; }
.im-bundle-msg-head { display: flex; justify-content: space-between; font-size: 12px; color: #909399; margin-bottom: 4px; }
.im-bundle-msg-sender { font-weight: 600; color: #606266; }
.im-bundle-msg-content { font-size: 14px; color: #303133; white-space: pre-wrap; word-break: break-word; }

@media (max-width: 900px) {
  .im-page { padding: 0; height: calc(100vh - 56px); }
  .im-shell { border-radius: 0; position: relative; }
  .im-sidebar { width: 100%; border-right: none; }
  .im-main {
    display: none;
    position: absolute;
    inset: 0;
    z-index: 2;
  }
  .im-shell.show-chat .im-main { display: flex; }
  .im-shell.show-chat .im-sidebar { display: none; }
  .im-group-panel { display: none; }
  .im-mobile-btn, .im-mobile-close { display: inline-flex; align-items: center; }
  .im-empty-contacts-btn { display: inline-flex; }
  .im-msg-body { max-width: 78%; }
  .im-msg-ops { display: flex; }
  .im-share-card, .im-bundle-card { width: 230px; }
}
</style>
