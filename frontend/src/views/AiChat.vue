<template>
  <div class="ai-chat">
    <div class="chat-sidebar" :class="{ collapsed: chatSidebarCollapsed }">
      <div class="sidebar-header">
        <el-button type="primary" style="width: 100%" @click="createNewChat">
          <i class="fas fa-plus"></i> 新对话
        </el-button>
        <el-button v-if="currentChatId" type="danger" plain style="width: 100%; margin-top: 8px; margin-left: 0" @click="clearCurrentChat">
          <i class="fas fa-trash-alt"></i> 清空对话
        </el-button>
      </div>
      <div class="chat-list">
        <div
          v-for="chat in chats"
          :key="chat.id"
          class="chat-item"
          :class="{ active: currentChatId === chat.id }"
          @click="selectChat(chat.id)"
          @contextmenu.prevent.stop="openChatContextMenu($event, chat)"
        >
          <div class="chat-item-title">{{ chat.title || '新对话' }}</div>
          <el-dropdown v-if="isAdmin" trigger="click" class="chat-item-del" @command="(cmd) => handleDeleteCommand(cmd, chat.id)">
            <el-button type="danger" text size="small" @click.stop>
              <i class="fas fa-trash"></i>
            </el-button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="soft">删除对话</el-dropdown-item>
                <el-dropdown-item command="hard">永久删除</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
          <el-button v-else type="danger" text size="small" class="chat-item-del" @click.stop="deleteChat(chat.id)">
            <i class="fas fa-trash"></i>
          </el-button>
        </div>
        <el-empty v-if="chats.length === 0" description="暂无对话" :image-size="60" />
      </div>
      <!-- 侧边栏折叠按钮（展开态） -->
      <button
        class="sidebar-collapse-toggle"
        :title="chatSidebarCollapsed ? '展开对话列表' : '收起对话列表'"
        @click="toggleChatSidebar"
      >
        <i class="fas fa-angles-left"></i>
      </button>
    </div>

    <div class="chat-main">
      <!-- 折叠态：浮动展开按钮 -->
      <button
        v-if="chatSidebarCollapsed"
        class="sidebar-expand-fab"
        :title="'展开对话列表'"
        @click="toggleChatSidebar"
      >
        <i class="fas fa-angles-right"></i>
      </button>
      <div v-if="!currentChatId" class="chat-welcome">
        <div class="welcome-icon"><i class="fas fa-robot"></i></div>
        <h2>AI 智能助手</h2>
        <p>我可以帮你生成SQL查询、创建查询选项、优化语句、执行导出任务、解析Excel文件等</p>
        <div class="quick-actions">
          <el-button @click="quickAsk('列出所有导出任务')">执行导出任务</el-button>
          <el-button @click="quickAsk('列出所有查询任务')">执行查询匹配任务</el-button>
          <el-button @click="quickAsk('列出所有系统任务')">执行系统任务</el-button>
          <el-button @click="quickAsk('你是谁？你能为我做什么？')">使用帮助</el-button>
        </div>
      </div>

      <template v-else>
        <div v-if="multiSelectMode" class="share-select-bar">
          <span class="share-select-count">已选 {{ selectedMessageIds.length }} 条</span>
          <el-button size="small" text @click="selectAllMessages">全选</el-button>
          <el-button size="small" text @click="selectedMessageIds = []">清空</el-button>
          <el-button size="small" type="primary" :disabled="!selectedMessageIds.length" @click="shareSelectedMessages">
            <i class="fas fa-share-alt"></i> 分享选中
          </el-button>
          <el-button size="small" text @click="exitMultiSelect">取消</el-button>
        </div>
        <div class="messages-area" ref="messagesRef">
          <div
            v-for="msg in messages"
            :key="msg.id"
            class="message"
            :class="[msg.role, { streaming: msg._streaming, 'multi-selectable': multiSelectMode && isShareableMessage(msg), 'multi-selected': multiSelectMode && selectedMessageIds.includes(msg.id) }]"
            @mouseenter="msg._showActions = true"
            @mouseleave="msg._showActions = false"
            @contextmenu.prevent="openMessageContextMenu($event, msg)"
            @click="multiSelectMode && isShareableMessage(msg) && toggleMessageSelect(msg.id)"
          >
            <el-checkbox
              v-if="multiSelectMode && isShareableMessage(msg)"
              class="msg-select-checkbox"
              :model-value="selectedMessageIds.includes(msg.id)"
              @click.stop
              @change="toggleMessageSelect(msg.id)"
            />
            <div class="message-avatar">
              <img v-if="msg.role === 'user' && userAvatarUrl" :src="userAvatarUrl" class="message-avatar-img" alt="" />
              <i v-else :class="msg.role === 'user' ? 'fas fa-user' : 'fas fa-robot'"></i>
            </div>
            <div class="message-content" :class="{ 'full-width': msg._type === 'tool' || msg._type === 'file' || msg._type === 'lookup' || msg._type === 'ticket' || msg._type === 'generated_file' }">
              <!-- 消息发送时间 -->
              <div v-if="!msg._streaming && formatMsgTime(msg.created_at)" class="message-time">{{ formatMsgTime(msg.created_at) }}</div>
              <!-- 消息操作按钮（悬浮显示，执行中的任务不显示操作按钮） -->
              <div class="message-actions" v-show="msg._showActions && !msg._executing">
                <!-- 分享按钮（仅非多选模式下可用） -->
                <el-button
                  v-if="canShare && !multiSelectMode && isShareableMessage(msg)"
                  text
                  size="small"
                  class="msg-action-btn"
                  title="分享此消息"
                  @click.stop="openMessageShare(msg)"
                >
                  <i class="fas fa-share-alt"></i>
                </el-button>
                <!-- 复制按钮（有内容的消息均可复制） -->
                <el-button v-if="msg.content" text size="small" class="msg-action-btn" title="复制内容" @click.stop="copyMessageContent(msg)">
                  <i class="fas fa-copy"></i>
                </el-button>
                <!-- 重新发送按钮（仅用户文本消息，复用原消息仅重新触发AI处理） -->
                <el-button
                  v-if="msg.role === 'user' && msg.content && msg._type !== 'file'"
                  text size="small" class="msg-action-btn" title="重新发送"
                  :loading="msg._resending"
                  @click.stop="resendUserMessage(msg)"
                >
                  <i v-if="!msg._resending" class="fas fa-redo"></i>
                </el-button>
                <el-dropdown v-if="isAdmin && !msg._temp" trigger="click" @command="(cmd) => handleMsgDelete(cmd, msg)">
                  <el-button text size="small" class="msg-action-btn delete-btn" @click.stop>
                    <i class="fas fa-trash"></i>
                  </el-button>
                  <template #dropdown>
                    <el-dropdown-menu>
                      <el-dropdown-item command="soft">删除消息</el-dropdown-item>
                      <el-dropdown-item command="hard" divided>
                        <span style="color: #f56c6c">永久删除</span>
                      </el-dropdown-item>
                    </el-dropdown-menu>
                  </template>
                </el-dropdown>
                <el-button v-else-if="!msg._temp" text size="small" class="msg-action-btn delete-btn" @click="softDeleteMessage(msg)">
                  <i class="fas fa-trash"></i>
                </el-button>
              </div>
              <!-- 文件附件显示 -->
              <template v-if="msg._type === 'file'">
                <div class="file-card">
                  <div class="file-card-header">
                    <i :class="fileIconClass(msg._file_data)"></i>
                    <span class="file-title">{{ msg._file_data.filename }}</span>
                  </div>
                  <div class="file-card-body">
                    <template v-if="isTableFile(msg._file_data)">
                      <div class="file-info-row">
                        <span><i class="fas fa-table"></i> {{ msg._file_data.row_count }} 行</span>
                        <span><i class="fas fa-columns"></i> {{ (msg._file_data.columns || []).length }} 列</span>
                      </div>
                      <div class="file-columns">
                        <el-tag v-for="col in (msg._file_data.columns || []).slice(0, 10)" :key="col" size="small" effect="plain" style="margin: 2px 4px 2px 0">
                          {{ col }}
                        </el-tag>
                        <el-tag v-if="(msg._file_data.columns || []).length > 10" size="small" type="info" effect="plain">
                          +{{ msg._file_data.columns.length - 10 }}
                        </el-tag>
                      </div>
                    </template>
                    <div v-else class="file-info-row">
                      <span><i class="fas fa-file"></i> {{ msg._file_data.file_type_label || '文件' }}</span>
                      <span><i class="fas fa-database"></i> {{ formatFileSize(msg._file_data.file_size) }}</span>
                    </div>
                  </div>
                </div>
              </template>
              <!-- 选项选择卡片 -->
              <template v-else-if="msg._type === 'select_options'">
                <div class="tool-card select-card" :class="{ ignored: msg._ignored, done: msg._done, executing: msg._executing, executed: msg._executing || msg._done }">
                  <div class="tool-card-header">
                    <i v-if="msg._ignored" class="fas fa-ban tool-icon tool-icon-error"></i>
                    <i v-else-if="msg._executing" class="fas fa-spinner fa-spin tool-icon"></i>
                    <i v-else-if="msg._done" class="fas fa-check-circle tool-icon tool-icon-success"></i>
                    <i v-else-if="msg._failed" class="fas fa-times-circle tool-icon tool-icon-error"></i>
                    <i v-else class="fas fa-list-check tool-icon"></i>
                    <span class="tool-title">
                      <template v-if="msg._ignored">已忽略</template>
                      <template v-else-if="msg._executing">正在执行...</template>
                      <template v-else-if="msg._done">执行成功</template>
                      <template v-else-if="msg._failed">执行失败</template>
                      <template v-else-if="msg._action_type === 'export'">可选导出任务</template>
                      <template v-else-if="msg._action_type === 'system_task'">可选系统任务</template>
                      <template v-else>可选查询任务</template>
                    </span>
                  </div>
                  <div class="tool-card-body">
                    <p class="tool-confirm-msg">{{ msg.content }}</p>

                    <!-- 执行进度条 -->
                    <div v-if="msg._executing" class="tool-progress-info">
                      <el-progress :percentage="msg._progress || 0" :stroke-width="6" />
                      <span class="tool-progress-text">{{ msg._status_text || '正在初始化...' }}</span>
                    </div>

                    <!-- 执行完成下载链接 -->
                    <div v-if="msg._done && msg._download_url" class="tool-download-link">
                      <el-button type="success" size="small" @click="downloadFile(msg._download_url)">
                        <i class="fas fa-download"></i> 下载文件
                      </el-button>
                    </div>

                    <!-- 执行失败错误 -->
                    <div v-if="msg._failed && msg._error_msg" class="tool-error-msg">
                      <i class="fas fa-exclamation-circle"></i>
                      <span class="error-msg-content">
                        <span class="error-msg-text">{{ msg._error_msg }}</span>
                        <span v-if="msg._ai_suggestion" class="error-ai-suggestion">
                          <i class="fas fa-lightbulb"></i> {{ msg._ai_suggestion }}
                        </span>
                      </span>
                    </div>

                    <div v-if="!msg._executing && !msg._done" class="select-options-list">
                      <label v-for="s in msg._scripts" :key="s.id" class="select-option-item">
                        <input type="checkbox" :value="s.id" v-model="msg._selected" :disabled="msg._ignored || msg._executing || msg._done" @change="onSelectionChange(msg)" />
                        <div class="select-option-detail">
                          <span class="select-option-name">{{ s.name }}</span>
                          <span v-if="s.description" class="select-option-desc">{{ s.description }}</span>
                          <!-- 显示参数信息 -->
                          <div v-if="s.params && s.params.length > 0" class="select-option-params">
                            <el-tag v-for="p in s.params" :key="p.name" size="small" :type="(msg._action_type === 'system_task' || p.required) ? 'danger' : 'info'" effect="plain" style="margin: 2px 4px 2px 0">
                              {{ p.label || p.name }}{{ (msg._action_type === 'system_task' || p.required) ? '*' : '' }}
                            </el-tag>
                          </div>
                          <!-- 查询任务显示主键和查询字段 -->
                          <div v-if="msg._action_type === 'query' && (s.primary_key || (s.query_fields && s.query_fields.length > 0))" class="select-option-query-info">
                            <el-tag v-if="s.primary_key" size="small" type="danger" effect="plain" style="margin: 2px 4px 2px 0" title="主键字段">
                              <i class="fas fa-key"></i> {{ s.primary_key }}
                            </el-tag>
                            <el-tag v-for="field in (s.query_fields || []).slice(0, 5)" :key="field" size="small" effect="plain" style="margin: 2px 4px 2px 0">
                              {{ field }}
                            </el-tag>
                            <el-tag v-if="s.query_fields && s.query_fields.length > 5" size="small" type="info" effect="plain">
                              +{{ s.query_fields.length - 5 }}
                            </el-tag>
                          </div>
                        </div>
                      </label>
                    </div>
                  </div>
                  <div class="tool-card-actions">
                    <el-button
                      type="primary" size="small"
                      @click="executeSelectedOptions(msg)"
                      :disabled="msg._ignored || msg._selected.length === 0 || msg._executing || !canExecute(msg)"
                      :loading="msg._executing"
                    >
                      <template v-if="msg._ignored">已忽略</template>
                      <template v-else-if="msg._executing">正在执行...</template>
                      <template v-else-if="msg._done">已执行</template>
                      <template v-else-if="msg._failed">重新执行 ({{ msg._selected.length }})</template>
                      <template v-else>确认执行所选 ({{ msg._selected.length }})</template>
                    </el-button>
                    <el-button
                      v-if="msg._done && msg._download_url"
                      type="success" size="small"
                      @click="downloadFile(msg._download_url)"
                    >
                      <i class="fas fa-download"></i> 下载文件
                    </el-button>
                    <el-button size="small" text @click="dismissTool(msg)" :disabled="msg._ignored || msg._executing" v-if="!msg._executing">{{ msg._ignored ? '已忽略' : '忽略' }}</el-button>
                  </div>
                </div>
              </template>
              <!-- 智能匹配查询卡片（自动执行，不需要用户确认） -->
              <template v-else-if="msg._type === 'smart_query'">
                <div class="tool-card smart-query-card" :class="{ done: msg._done, executing: msg._executing, failed: msg._failed }">
                  <div class="tool-card-header">
                    <i v-if="msg._executing" class="fas fa-spinner fa-spin tool-icon"></i>
                    <i v-else-if="msg._done" class="fas fa-check-circle tool-icon tool-icon-success"></i>
                    <i v-else-if="msg._failed" class="fas fa-times-circle tool-icon tool-icon-error"></i>
                    <i v-else class="fas fa-magic tool-icon"></i>
                    <span class="tool-title">
                      <template v-if="msg._executing">智能匹配查询执行中...</template>
                      <template v-else-if="msg._done">查询执行完成</template>
                      <template v-else-if="msg._failed">查询执行失败</template>
                      <template v-else>智能匹配查询</template>
                    </span>
                  </div>
                  <div class="tool-card-body">
                    <!-- 匹配结果信息 -->
                    <div class="smart-match-info">
                      <div class="smart-match-tip">
                        <i class="fas fa-file-excel"></i>
                        <span>{{ msg._file_info?.filename }}</span>
                      </div>
                      <div v-for="s in msg._selectedScripts" :key="s.id" class="smart-match-script">
                        <div class="smart-match-script-name">
                          <i class="fas fa-search"></i> {{ s.name }}
                        </div>
                        <div class="smart-match-script-detail">
                          <el-tag v-if="s.primary_key" size="small" type="danger" effect="plain">
                            <i class="fas fa-key"></i> 主键：{{ s.primary_key }}
                          </el-tag>
                          <el-tag v-if="s.query_fields && s.query_fields.length > 0" size="small" type="primary" effect="plain">
                            查询列：{{ s.query_fields.slice(0, 3).join('、') }}{{ s.query_fields.length > 3 ? '...' : '' }}
                          </el-tag>
                        </div>
                      </div>
                    </div>

                    <!-- 执行进度条 -->
                    <div v-if="msg._executing" class="tool-progress-info">
                      <el-progress :percentage="msg._progress || 0" :stroke-width="8" />
                      <span class="tool-progress-text">{{ msg._status_text || '正在初始化...' }}</span>
                    </div>

                    <!-- 执行完成 -->
                    <div v-if="msg._done" class="smart-query-result">
                      <div v-if="msg._download_url" class="tool-download-link">
                        <el-button type="success" @click="downloadFile(msg._download_url)">
                          <i class="fas fa-download"></i> 下载查询结果
                        </el-button>
                      </div>
                      <div v-else class="smart-query-nodata">
                        <i class="fas fa-info-circle"></i> 查询完成，未匹配到数据
                      </div>
                    </div>

                    <!-- 执行失败 -->
                    <div v-if="msg._failed && msg._error_msg" class="tool-error-msg">
                      <i class="fas fa-exclamation-circle"></i>
                      <span class="error-msg-content">
                        <span class="error-msg-text">{{ msg._error_msg }}</span>
                        <span v-if="msg._ai_suggestion" class="error-ai-suggestion">
                          <i class="fas fa-lightbulb"></i> {{ msg._ai_suggestion }}
                        </span>
                      </span>
                    </div>
                  </div>
                </div>
              </template>
              <!-- 参数确认消息（带操作按钮） -->
              <template v-else-if="msg._type === 'param_confirm'">
                <div class="param-confirm-card">
                  <div class="param-confirm-body">
                    <div class="message-text" v-html="renderMarkdown(msg.content)"></div>
                  </div>
                  <div class="param-confirm-actions">
                    <el-button type="primary" size="small" @click="confirmParamAll(msg)">
                      <i class="fas fa-check"></i> 确认全部不筛选
                    </el-button>
                    <el-button size="small" @click="cancelParamConfirm(msg)">
                      自定义参数
                    </el-button>
                  </div>
                </div>
              </template>
              <!-- 普通文本消息 / 流式消息 -->
              <template v-else-if="msg._type !== 'tool'">
                <!-- 思考过程（深度思考模型） -->
                <div v-if="msg._show_thinking && msg._thinking" class="thinking-block" :class="{ 'thinking-done': msg._thinking_done }">
                  <div class="thinking-header" @click="msg._thinking_collapsed = !msg._thinking_collapsed">
                    <i class="fas fa-brain"></i>
                    <span v-if="!msg._thinking_done" class="thinking-label">思考中...</span>
                    <span v-else class="thinking-label">思考过程</span>
                    <i :class="msg._thinking_collapsed ? 'fas fa-chevron-right' : 'fas fa-chevron-down'" class="thinking-toggle"></i>
                  </div>
                  <div v-show="!msg._thinking_collapsed" class="thinking-content">{{ msg._thinking }}</div>
                </div>
                <!-- 正文内容（非空时才显示） -->
                <div v-if="msg.content.trim()" class="message-text" v-html="renderMarkdown(msg.content)"></div>
                <!-- 流式输出光标 -->
                <span v-if="msg._streaming" class="streaming-cursor"></span>
                <!-- 耗时和token统计 -->
                <div v-if="!msg._streaming && (msg._tokens > 0 || msg._elapsed > 0 || (msg._model || msg._metadata?.model)) && msg.role === 'assistant'" class="message-meta">
                  <span v-if="msg._model || msg._metadata?.model"><i class="fas fa-microchip"></i> {{ msg._model || msg._metadata.model }}</span>
                  <span v-if="msg._elapsed > 0"><i class="fas fa-clock"></i> {{ msg._elapsed }}s</span>
                  <span v-if="msg._tokens > 0"><i class="fas fa-coins"></i> {{ msg._tokens }} = ↑{{ msg._prompt_tokens || 0 }} + ↓{{ msg._completion_tokens || 0 }}</span>
                  <span v-if="(msg.cache_creation_tokens > 0 || msg.cache_read_tokens > 0)" class="cache-info">
                    <i class="fas fa-bolt"></i> 缓存: 写入{{ msg.cache_creation_tokens || 0 }} / 命中{{ msg.cache_read_tokens || 0 }}
                  </span>
                  <span v-if="msg.headroom_saved_tokens > 0" class="headroom-info headroom-success">
<i class="fas fa-compress-alt"></i> Headroom: {{ msg.headroom_original_tokens }} → {{ msg.headroom_original_tokens - msg.headroom_saved_tokens }} tokens, 节省{{ msg.headroom_saved_tokens }} (压缩率{{ (msg.headroom_compression_ratio * 100).toFixed(1) }}%)
</span>
<span v-else-if="msg.headroom_original_tokens > 0" class="headroom-info headroom-none">
<i class="fas fa-compress-alt"></i> Headroom: 已分析，当前上下文无可压缩内容
</span>
<!-- 未启用 Headroom 时也显示占位信息 -->
<span v-else-if="selectedModel?.enable_headroom" class="headroom-info headroom-none">
<i class="fas fa-compress-alt"></i> Headroom: 0 K (压缩率 0.0%), 节省 0 K
</span>
                </div>
                <!-- 对话级监督者复核标记（可点击展开查看复核详情） -->
                <div v-if="msg._supervision && msg.role === 'assistant'" class="message-supervision" :class="{ 'supervision-flagged': msg._supervision_flagged }" @click="msg._show_review_detail = !msg._show_review_detail">
                  <i :class="msg._supervision_flagged ? 'fas fa-exclamation-triangle' : 'fas fa-shield-alt'"></i> {{ msg._supervision }}
                  <i v-if="msg._supervision_records && msg._supervision_records.length > 0" :class="msg._show_review_detail ? 'fas fa-chevron-up' : 'fas fa-chevron-down'" class="review-toggle"></i>
                </div>
                <!-- 复核详情展开区域 -->
                <div v-if="msg._show_review_detail && msg._supervision_records && msg._supervision_records.length > 0" class="review-detail-panel">
                  <div v-for="(record, idx) in msg._supervision_records" :key="idx" class="review-record">
                    <div class="review-record-header">
                      <span class="review-round">第{{ record.round }}轮复核</span>
                      <el-tag :type="record.verdict === 'approved' ? 'success' : record.verdict === 'retry' ? 'warning' : 'danger'" size="small">
                        {{ record.verdict === 'approved' ? '通过' : record.verdict === 'retry' ? '需改正' : '需人工复核' }}
                      </el-tag>
                      <span v-if="record.timestamp" class="review-time">{{ formatReviewTime(record.timestamp) }}</span>
                    </div>
                    <div class="review-record-body">
                      <div class="review-section">
                        <div class="review-section-title"><i class="fas fa-comment"></i> 用户问题</div>
                        <div class="review-section-content">{{ record.user_content }}</div>
                      </div>
                      <div class="review-section">
                        <div class="review-section-title"><i class="fas fa-robot"></i> 执行者回复</div>
                        <div class="review-section-content">{{ record.assistant_content }}</div>
                      </div>
                      <div v-if="record.tool_summary" class="review-section">
                        <div class="review-section-title"><i class="fas fa-tools"></i> 工具调用记录</div>
                        <div class="review-section-content">{{ record.tool_summary }}</div>
                      </div>
                      <div v-if="record.custom_rules && (isAdmin || record.rules_created_by === store.user?.id)" class="review-section">
                        <div class="review-section-title"><i class="fas fa-list-check"></i> 自定义复核规则</div>
                        <div class="review-section-content">{{ record.custom_rules }}</div>
                      </div>
                      <div class="review-section review-feedback">
                        <div class="review-section-title"><i class="fas fa-gavel"></i> 监督者判定</div>
                        <div class="review-section-content" :class="{ 'feedback-approved': record.verdict === 'approved', 'feedback-retry': record.verdict === 'retry', 'feedback-flagged': record.verdict === 'flag_human' }">
                          {{ record.feedback || (record.verdict === 'approved' ? '回复质量合格，态度端正' : '需重新生成') }}
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
                <!-- 重试按钮：仅AI文本消息且非流式中、非卡片类型、非临时错误消息 -->
                <div v-if="msg.role === 'assistant' && !msg._streaming && !msg._type && msg.content.trim() && !msg._no_retry && !msg._temp" class="message-retry">
                  <el-button text size="small" class="retry-btn" @click="retryAiMessage(msg)" :loading="msg._retrying">
                    <i class="fas fa-redo"></i> 重新回答
                  </el-button>
                </div>
              </template>
              <!-- 工具调用确认卡片 -->
              <template v-else-if="!msg._dismissed">
                <div class="tool-card" :class="msg._executing ? 'executing' : (msg._done ? 'done' : (msg._failed ? 'failed' : ''))">
                  <div class="tool-card-header">
                    <i v-if="msg._executing" class="fas fa-spinner fa-spin tool-icon"></i>
                    <i v-else-if="msg._done" class="fas fa-check-circle tool-icon tool-icon-success"></i>
                    <i v-else-if="msg._failed" class="fas fa-times-circle tool-icon tool-icon-error"></i>
                    <i v-else class="fas fa-magic tool-icon"></i>
                    <span class="tool-title">
                      <template v-if="msg._executing">任务执行中...</template>
                      <template v-else-if="msg._done">执行成功</template>
                      <template v-else-if="msg._failed">执行失败</template>
                      <template v-else>{{ msg.tool_data.action_type === 'export' ? '导出任务确认' : msg.tool_data.action_type === 'system_task' ? '系统任务确认' : msg.tool_data.action_type === 'profit_share' ? '分润导出确认' : '查询任务确认' }}</template>
                    </span>
                    <!-- 监督者评估标记 -->
                    <span v-if="msg.tool_data._supervisor_approved === true" class="supervisor-badge supervisor-approved">
                      <i class="fas fa-shield-alt"></i> 监督者已确认
                    </span>
                    <span v-else-if="msg.tool_data._supervisor_approved === false" class="supervisor-badge supervisor-rejected">
                      <i class="fas fa-exclamation-triangle"></i> 监督者有异议
                    </span>
                  </div>
                  <div class="tool-card-body">
                    <p class="tool-confirm-msg">{{ msg.tool_data.confirm_message }}</p>
                    <!-- 监督者评估意见 -->
                    <div v-if="msg.tool_data._supervisor_feedback" class="supervisor-feedback">
                      <i class="fas fa-shield-alt"></i>
                      <span>监督者评估：{{ msg.tool_data._supervisor_feedback }}</span>
                    </div>
                    <!-- 系统任务参数展示 -->
                    <div v-if="msg.tool_data.action_type === 'system_task' && msg.tool_data.params && msg.tool_data.params.length > 0 && !msg._executing && !msg._done" class="tool-params-preview">
                      <div v-for="p in msg.tool_data.params" :key="p.name" class="tool-param-row">
                        <span class="tool-param-label">{{ p.label || p.name }}：</span>
                        <span class="tool-param-value">
                          <template v-if="msg.tool_data.params_values && msg.tool_data.params_values[p.name] !== undefined">
                            {{ msg.tool_data.params_values[p.name] }}
                          </template>
                          <template v-else>
                            <span style="color: #909399">未设置</span>
                          </template>
                        </span>
                      </div>
                    </div>
                    <p v-if="msg._executing" class="tool-progress-info">
                      <el-progress :percentage="msg._progress || 0" :stroke-width="6" />
                      <span class="tool-progress-text">{{ msg._status_text || '正在初始化...' }}</span>
                    </p>
                    <p v-if="msg._done && msg._download_url" class="tool-download-link">
                      <a :href="msg._download_url" target="_blank" download>
                        <i class="fas fa-download"></i> 点击下载文件
                      </a>
                    </p>
                    <p v-if="msg._failed && msg._error_msg" class="tool-error-msg">
                      <i class="fas fa-exclamation-circle"></i>
                      <span class="error-msg-content">
                        <span class="error-msg-text">{{ msg._error_msg }}</span>
                        <span v-if="msg._ai_suggestion" class="error-ai-suggestion">
                          <i class="fas fa-lightbulb"></i> {{ msg._ai_suggestion }}
                        </span>
                      </span>
                    </p>
                    <p v-if="msg.tool_data.required_missing && msg.tool_data.required_missing.length && !msg._executing && !msg._done" class="tool-warning">
                      <i class="fas fa-exclamation-triangle"></i> 缺少必填参数：{{ msg.tool_data.required_missing.join(', ') }}
                    </p>
                  </div>
                  <div class="tool-card-actions">
                    <el-button
                      v-if="msg.tool_data.action_type === 'export' && !msg._executing && !msg._done && !msg._failed"
                      type="primary"
                      size="small"
                      @click="confirmExport(msg)"
                      :disabled="msg._ignored || (msg.tool_data.required_missing && msg.tool_data.required_missing.length > 0)"
                    >
                      <i class="fas fa-play"></i> <template v-if="msg._ignored">已忽略</template><template v-else>确认执行导出</template>
                    </el-button>
                    <el-button
                      v-if="msg._done && msg._download_url"
                      type="success"
                      size="small"
                      @click="downloadFile(msg._download_url)"
                    >
                      <i class="fas fa-download"></i> 下载文件
                    </el-button>
                    <el-button
                      v-if="msg.tool_data.action_type === 'query' && !msg._executing && !msg._done && !msg._failed && !msg._ignored"
                      type="primary"
                      size="small"
                      @click="confirmQuery(msg)"
                    >
                      <i class="fas fa-play"></i> 确认执行查询
                    </el-button>
                    <el-button
                      v-if="msg.tool_data.action_type === 'system_task' && !msg._executing && !msg._done && !msg._failed && !msg._ignored"
                      type="primary"
                      size="small"
                      @click="confirmSystemTask(msg)"
                    >
                      <i class="fas fa-play"></i> 确认执行系统任务
                    </el-button>
                    <el-button
                      v-if="msg.tool_data.action_type === 'profit_share' && !msg._executing && !msg._done && !msg._failed && !msg._ignored"
                      type="primary"
                      size="small"
                      @click="confirmProfitShare(msg)"
                    >
                      <i class="fas fa-play"></i> 确认执行分润导出
                    </el-button>
                    <el-button
                      v-if="!msg._ignored && !msg._executing"
                      size="small" text @click="dismissTool(msg)">
                      {{ msg._done || msg._failed ? '关闭' : '忽略' }}
                    </el-button>
                  </div>
                </div>
              </template>

              <!-- 信息查询结果卡片 -->
              <template v-if="msg._type === 'lookup'">
                <div class="tool-card lookup-card" :class="{ done: msg._done, failed: msg._failed }">
                  <div class="tool-card-header">
                    <i v-if="msg._failed" class="fas fa-times-circle tool-icon tool-icon-error"></i>
                    <i v-else class="fas fa-search tool-icon"></i>
                    <span class="tool-title">{{ msg.tool_data?.script_name || '信息查询' }}</span>
                  </div>
                  <div class="tool-card-body">
                    <!-- 查询参数 -->
                    <div v-if="msg.tool_data?.params_values && Object.keys(msg.tool_data.params_values).length" class="lookup-params">
                      <span class="lookup-params-label">查询参数：</span>
                      <span v-for="(val, key) in msg.tool_data.params_values" :key="key" class="lookup-param-tag">
                        {{ key }}={{ val }}
                      </span>
                    </div>
                    <!-- 查询结果 -->
                    <div v-if="msg._done && msg.tool_data?.results?.length" class="lookup-results">
                      <div class="lookup-result-count">共 {{ msg.tool_data.row_count }} 条结果</div>
                      <div class="lookup-table-wrapper">
                        <table class="lookup-table">
                          <thead>
                            <tr>
                              <th v-for="col in msg.tool_data.columns" :key="col">{{ col }}</th>
                            </tr>
                          </thead>
                          <tbody>
                            <tr v-for="(row, idx) in msg.tool_data.results.slice(0, 20)" :key="idx">
                              <td v-for="col in msg.tool_data.columns" :key="col">{{ row[col] ?? '-' }}</td>
                            </tr>
                          </tbody>
                        </table>
                      </div>
                      <div v-if="msg.tool_data.results.length > 20" class="lookup-more">
                        仅显示前20条，共 {{ msg.tool_data.row_count }} 条
                      </div>
                    </div>
                    <!-- 无结果 -->
                    <div v-else-if="msg._done && (!msg.tool_data?.results || msg.tool_data.results.length === 0)" class="lookup-no-data">
                      <i class="fas fa-info-circle"></i> 未查询到匹配的数据
                    </div>
                    <!-- 错误 -->
                    <div v-if="msg._failed" class="lookup-error">
                      <i class="fas fa-exclamation-triangle"></i> {{ msg._error_msg || '查询执行失败' }}
                    </div>
                  </div>
                </div>
              </template>
              <!-- 工单创建卡片 -->
              <template v-else-if="msg._type === 'ticket'">
                <div class="tool-card ticket-card done">
                  <div class="tool-card-header">
                    <i class="fas fa-ticket-alt tool-icon"></i>
                    <span class="tool-title">工单已创建</span>
                    <span class="ticket-no-tag">{{ msg.tool_data?.ticket_no }}</span>
                  </div>
                  <div class="tool-card-body">
                    <div class="ticket-info-row">
                      <span class="ticket-info-label">标题：</span>
                      <span class="ticket-info-value">{{ msg.tool_data?.title }}</span>
                    </div>
                    <div class="ticket-info-row">
                      <span class="ticket-info-label">指派给：</span>
                      <span class="ticket-info-value">
                        <i v-if="msg.tool_data?.assignee_type === 'ai'" class="fas fa-robot" style="color: #722ed1"></i>
                        {{ msg.tool_data?.assignee_name }}
                      </span>
                    </div>
                    <div v-if="msg.tool_data?.business_system_name" class="ticket-info-row">
                      <span class="ticket-info-label">涉及系统：</span>
                      <span class="ticket-info-value">{{ msg.tool_data?.business_system_name }}</span>
                    </div>
                    <div class="ticket-info-row">
                      <span class="ticket-info-label">状态：</span>
                      <el-tag v-if="msg.tool_data?.assignee_type === 'ai'" type="warning" size="small">AI处理中</el-tag>
                      <el-tag v-else type="info" size="small">{{ msg.tool_data?.status_label || '已提交' }}</el-tag>
                    </div>
                  </div>
                  <div v-if="msg.content" class="ticket-confirm-msg">{{ msg.content }}</div>
                </div>
              </template>
              <!-- AI 生成文件卡片 -->
              <template v-else-if="msg._type === 'generated_file'">
                <div class="tool-card generated-file-card">
                  <div class="tool-card-header">
                    <i class="fas fa-file-circle-check tool-icon tool-icon-success"></i>
                    <span class="tool-title">{{ msg._file_data?.file_type_label || '文件' }}已生成</span>
                  </div>
                  <div class="tool-card-body">
                    <div class="file-card">
                      <div class="file-card-header">
                        <i :class="fileIconClass(msg._file_data)"></i>
                        <span class="file-title">{{ msg._file_data?.filename }}</span>
                      </div>
                      <div class="file-card-body">
                        <div class="file-info-row">
                          <span><i class="fas fa-file"></i> {{ msg._file_data?.file_type_label || '文件' }}</span>
                          <span><i class="fas fa-database"></i> {{ formatFileSize(msg._file_data?.file_size) }}</span>
                        </div>
                      </div>
                    </div>
                    <div v-if="msg._file_data?.file_kind === 'image' && msg._file_data?.preview_url" class="generated-image-preview">
                      <img :src="msg._file_data.preview_url" :alt="msg._file_data?.filename" @click="previewGeneratedImage(msg._file_data.preview_url)" />
                    </div>
                    <p v-if="msg.content" class="generated-file-tip">{{ msg.content }}</p>
                  </div>
                  <div class="tool-card-actions">
                    <el-button type="success" size="small" @click="downloadFile(msg._download_url)">
                      <i class="fas fa-download"></i> 下载文件
                    </el-button>
                  </div>
                </div>
              </template>
            </div>
          </div>
          <!-- 排队消息提示 -->
          <div v-if="loading && queuedMessage" class="message assistant queued-message queued-slide-in">
            <div class="message-avatar queued-avatar-pulse">
              <img v-if="userAvatarUrl" :src="userAvatarUrl" class="message-avatar-img" alt="" />
              <i v-else class="fas fa-clock"></i>
            </div>
            <div class="message-content">
              <div class="queued-msg-card">
                <div class="queued-badge"><i class="fas fa-layer-group"></i> 排队中</div>
                <!-- 查看模式 -->
                <template v-if="!isEditingQueue">
                  <div class="queued-text">{{ queuedMessage.content?.substring(0, 120) }}{{ (queuedMessage.content?.length || 0) > 120 ? '...' : '' }}</div>
                  <div class="queued-footer">
                    <span class="queued-hint"><i class="fas fa-arrow-down"></i> 当前任务完成后自动发送</span>
                    <div class="queued-actions">
                      <el-button text size="small" class="queued-edit-btn" @click="startEditQueue">
                        <i class="fas fa-pen"></i> 编辑
                      </el-button>
                      <el-button text size="small" class="queued-cancel-btn" @click="cancelQueuedMessage">
                        <i class="fas fa-times"></i> 取消
                      </el-button>
                    </div>
                  </div>
                </template>
                <!-- 编辑模式 -->
                <template v-else>
                  <el-input
                    ref="queueEditInput"
                    v-model="queueEditText"
                    type="textarea"
                    :autosize="{ minRows: 1, maxRows: 4 }"
                    placeholder="编辑排队消息..."
                    @keydown.enter.ctrl="saveEditQueue"
                    @keydown.escape="cancelEditQueue"
                  />
                  <div class="queued-edit-footer">
                    <span class="queued-edit-hint">Ctrl+Enter 发送 · Esc 取消</span>
                    <div class="queued-actions">
                      <el-button text size="small" class="queued-cancel-btn" @click="cancelEditQueue">
                        <i class="fas fa-times"></i>
                      </el-button>
                      <el-button text size="small" class="queued-save-btn" @click="saveEditQueue">
                        <i class="fas fa-check"></i> 保存
                      </el-button>
                    </div>
                  </div>
                </template>
              </div>
            </div>
          </div>
          <div v-if="loading" class="message assistant">
            <div class="message-avatar"><i class="fas fa-robot"></i></div>
            <div class="message-content">
              <div class="typing-wave">
                <span></span><span></span><span></span><span></span><span></span>
              </div>
            </div>
          </div>
        </div>

        <div class="input-area">
          <div class="input-wrapper">
            <!-- Selected model tag -->
            <div v-if="selectedModel" class="model-tag-bar">
              <el-tag closable type="success" effect="dark" @close="removeSelectedModel">
                <ProviderLogo :provider="selectedModel.provider" :api-base="selectedModel.api_base" :model-name="selectedModel.model_name" :logo-url="selectedModel.logo_url" :size="13" style="margin-right: 4px" />@{{ selectedModel.name }}
                <span style="opacity: 0.7; margin-left: 4px">{{ selectedModel.model_name }}</span>
                <span v-if="selectedModel.enable_streaming" class="thinking-badge" title="流式输出">
                  <i class="fas fa-bolt"></i>
                </span>
                <span v-if="selectedModel.enable_thinking" class="thinking-badge" title="深度思考">
                  <i class="fas fa-brain"></i>
                </span>
                <span v-if="selectedModel.enable_headroom" class="headroom-badge" title="Headroom上下文压缩已启用">
                  <i class="fas fa-compress-alt"></i>
                </span>
              </el-tag>
            </div>
            <div v-if="uploadedFiles.length" class="file-attachment-list">
              <div v-for="(f, idx) in uploadedFiles" :key="f.file_path || f.filename + idx" class="file-attachment">
                <i :class="fileIconClass(f)"></i>
                <span class="file-name">{{ f.filename }}</span>
                <span class="file-info">
                  <template v-if="isTableFile(f)">{{ f.row_count }} 行 · {{ (f.columns || []).length }} 列</template>
                  <template v-else>{{ f.file_type_label || '文件' }} · {{ formatFileSize(f.file_size) }}</template>
                </span>
                <i class="fas fa-times file-remove" @click="removeUploadedFile(idx)"></i>
              </div>
            </div>
            <div class="input-text-wrapper">
              <el-input
                ref="inputRef"
                v-model="inputText"
                type="textarea"
                :autosize="{ minRows: 3, maxRows: 8 }"
                :placeholder="canSwitchModel ? '输入消息，@ 选择模型，Enter 发送，Shift/Alt+Enter 换行...' : '输入消息，Enter 发送，Shift/Alt+Enter 换行...'"
                resize="none"
                @keydown="handleKeydown"
                @input="handleInputChange"
                @blur="handleInputBlur"
              />
              <!-- @mention 浮层 -->
              <div
                v-if="mentionPopupVisible && filteredModels.length > 0"
                class="mention-dropdown"
              >
                <div class="mention-dropdown-title">选择模型</div>
                <div class="mention-list">
                  <div
                    v-for="model in filteredModels"
                    :key="model.id"
                    class="mention-item"
                    @mousedown.prevent="selectMentionModel(model)"
                  >
                    <ProviderLogo :provider="model.provider" :api-base="model.api_base" :model-name="model.model_name" :logo-url="model.logo_url" :size="16" />
                    <span class="mention-name">{{ model.name }}</span>
                    <span class="mention-model">{{ model.model_name }}</span>
                    <el-tag size="small" type="info" effect="plain" style="margin-left: 4px">{{ model.provider }}</el-tag>
                    <i v-if="model.enable_streaming" class="fas fa-bolt" style="color: #e6a23c; margin-left: 4px" title="流式输出"></i>
                    <i v-if="model.enable_thinking" class="fas fa-brain" style="color: #9b59b6; margin-left: 4px" title="深度思考"></i>
                  </div>
                </div>
              </div>
            </div>
            <div v-if="inputText.length > 0" class="input-stats-bar">
              <span class="stat-item"><i class="fas fa-keyboard"></i> {{ inputText.length }} 字符</span>
              <span class="stat-item"><i class="fas fa-coins"></i> ≈ {{ estimateTokens(inputText) }} tokens</span>
              <span v-if="selectedModel?.enable_headroom && inputText.length >= 50" class="stat-item headroom-will-compress">
                <i class="fas fa-compress-alt"></i> 会尝试压缩
              </span>
              <span v-else-if="selectedModel?.enable_headroom && inputText.length < 50" class="stat-item headroom-no-compress">
                <i class="fas fa-compress-alt"></i> 太短不压缩
              </span>
              <span v-else class="stat-item headroom-no-compress">
                <i class="fas fa-compress-alt"></i> 未启用压缩
              </span>
            </div>
            <div class="input-bottom-bar">
              <el-dropdown v-if="canSwitchAgent" trigger="click" @command="selectDropdownAgent" class="agent-dropdown">
                <div class="agent-dropdown-trigger" :class="{ 'agent-selected': selectedAgent && !selectedAgent.is_default }">
                  <i class="fas fa-user-tie"></i>
                  <span class="agent-dropdown-label">{{ selectedAgent ? selectedAgent.name : '默认' }}</span>
                  <el-tooltip v-if="agentMemoryCount > 0" :content="`该Agent有 ${agentMemoryCount} 条记忆/规则`" placement="top">
                    <span class="agent-memory-badge"><i class="fas fa-brain"></i> {{ agentMemoryCount }}</span>
                  </el-tooltip>
                  <i class="fas fa-chevron-down agent-dropdown-arrow"></i>
                </div>
                <template #dropdown>
                  <el-dropdown-menu class="agent-dropdown-menu">
                    <el-dropdown-item v-for="agent in availableAgents" :key="agent.id" :command="agent.id" :class="{ 'is-active': selectedAgent?.id === agent.id }">
                      <div class="agent-option" :title="agent.description || ''">
                        <i class="fas fa-user-tie"></i>
                        <span class="agent-option-name">{{ agent.name }}</span>
                      </div>
                    </el-dropdown-item>
                  </el-dropdown-menu>
                </template>
              </el-dropdown>
              <el-dropdown v-if="canSwitchModel" trigger="click" @command="selectDropdownModel" class="model-dropdown">
                <div class="model-dropdown-trigger" :class="{ 'model-selected': selectedModel }">
                  <ProviderLogo v-if="selectedModel" :provider="selectedModel.provider" :api-base="selectedModel.api_base" :model-name="selectedModel.model_name" :logo-url="selectedModel.logo_url" :size="15" />
                  <i v-else class="fas fa-magic"></i>
                  <span class="model-dropdown-label">{{ selectedModel ? selectedModel.name : 'Auto' }}</span>
                  <i class="fas fa-chevron-down model-dropdown-arrow"></i>
                </div>
                <template #dropdown>
                  <el-dropdown-menu class="model-dropdown-menu">
                    <el-dropdown-item command="auto" :class="{ 'is-active': !selectedModel }">
                      <div class="model-option">
                        <i class="fas fa-magic"></i>
                        <span class="model-option-name">Auto</span>
                        <span class="model-option-desc">系统策略自动选择</span>
                      </div>
                    </el-dropdown-item>
                    <el-dropdown-item v-for="model in activeModels" :key="model.id" :command="model.id" :class="{ 'is-active': selectedModel?.id === model.id }">
                      <div class="model-option">
                        <ProviderLogo :provider="model.provider" :api-base="model.api_base" :model-name="model.model_name" :logo-url="model.logo_url" :size="16" />
                        <span class="model-option-name">{{ model.name }}</span>
                        <span class="model-option-desc">{{ model.model_name }}</span>
                        <i v-if="model.enable_streaming" class="fas fa-bolt" style="color: #e6a23c; margin-left: 4px" title="流式输出"></i>
                        <i v-if="model.enable_thinking" class="fas fa-brain" style="color: #9b59b6; margin-left: 4px" title="深度思考"></i>
                      </div>
                    </el-dropdown-item>
                  </el-dropdown-menu>
                </template>
              </el-dropdown>
              <!-- 上下文用量指示器 -->
              <div
                v-if="currentChatId && messages.length > 0"
                class="context-indicator"
                :class="'is-' + contextStatus"
                :title="`上下文窗口 ${formatTokens(contextWindow)} · 已用 ${formatTokens(usedContextTokens)} · 剩余 ${formatTokens(remainingContextTokens)}`"
              >
                <i class="fas fa-layer-group ctx-icon"></i>
                <div class="ctx-body">
                  <div class="ctx-bar">
                    <div class="ctx-bar-fill" :style="{ width: contextPercent + '%' }"></div>
                  </div>
                  <span class="ctx-text">{{ contextPercent }}% · {{ formatTokens(remainingContextTokens) }}</span>
                </div>
                <button
                  v-if="contextStatus !== 'normal'"
                  class="ctx-compress-btn"
                  title="压缩上下文"
                  @click="manualCompressContext"
                >
                  <i class="fas fa-compress-alt"></i>
                </button>
              </div>
              <div class="input-buttons">
                <el-upload
                  :show-file-list="false"
                  :before-upload="handleFileUpload"
                  :accept="aiUploadAccept"
                  multiple
                >
                  <el-button size="small" :disabled="loading" :title="`上传附件（支持多选，${aiUploadExts.join('/')}）`">
                    <i class="fas fa-paperclip"></i>
                  </el-button>
                </el-upload>
                <el-button
                  size="small"
                  :type="isRecording ? 'danger' : 'default'"
                  :disabled="!speechSupported"
                  @click="toggleVoiceInput"
                  :title="isRecording ? '停止录音' : '语音输入'"
                  :class="{ 'is-recording': isRecording }"
                >
                  <i :class="isRecording ? 'fas fa-stop' : 'fas fa-microphone'"></i>
                </el-button>
                <template v-if="loading">
                  <el-button type="danger" @click="abortRequest" title="终止当前任务">
                    <i class="fas fa-stop"></i>
                  </el-button>
                  <el-dropdown v-if="inputText.trim()" trigger="click" @command="handleInterruptCommand" popper-class="interrupt-dropdown">
                    <button class="interrupt-trigger-btn" title="发送插话/引导指令">
                      <i class="fas fa-bolt"></i>
                    </button>
                    <template #dropdown>
                      <el-dropdown-menu>
                        <el-dropdown-item command="interrupt" class="interrupt-item-interrupt">
                          <div class="interrupt-option">
                            <div class="interrupt-option-icon interrupt-icon-bolt"><i class="fas fa-bolt"></i></div>
                            <div class="interrupt-option-text">
                              <div class="interrupt-option-title">⚡ 插话发送</div>
                              <div class="interrupt-option-desc">立即停止AI，采纳新指令后继续执行</div>
                            </div>
                          </div>
                        </el-dropdown-item>
                        <el-dropdown-item command="queue" class="interrupt-item-queue">
                          <div class="interrupt-option">
                            <div class="interrupt-option-icon interrupt-icon-clock"><i class="fas fa-clock"></i></div>
                            <div class="interrupt-option-text">
                              <div class="interrupt-option-title">🕐 排队发送</div>
                              <div class="interrupt-option-desc">等当前任务完成后处理</div>
                            </div>
                          </div>
                        </el-dropdown-item>
                      </el-dropdown-menu>
                    </template>
                  </el-dropdown>
                </template>
                <el-button v-else type="primary" :disabled="!canSend" @click="sendMessage">
                  <i class="fas fa-paper-plane"></i>
                </el-button>
              </div>
            </div>
          </div>
          <!-- 监督者复核通过后的后续操作建议：置灰可点击，点击直接发起下一轮对话 -->
          <div v-if="followUpSuggestions.length > 0" class="follow-up-suggestions">
            <span class="follow-up-label"><i class="fas fa-lightbulb"></i> 接下来你可能想：</span>
            <button
              v-for="(item, idx) in followUpSuggestions"
              :key="idx"
              type="button"
              class="follow-up-chip"
              :disabled="loading"
              @click="useFollowUpSuggestion(item)"
            >{{ item }}</button>
          </div>
        </div>
      </template>
    </div>

    <!-- 参数设置对话框 -->
    <el-dialog
      v-model="paramDialogVisible"
      title="参数设置"
      width="600px"
      :close-on-click-modal="false"
      destroy-on-close
    >
      <div v-if="paramDialogScripts.length > 0" class="param-dialog-body">
        <!-- 公共参数 -->
        <div v-if="paramDialogSharedParams.length > 0" class="param-section">
          <div class="param-section-title">
            <i class="fas fa-layer-group"></i> 公共参数
            <el-tag size="small" type="info" effect="plain" style="margin-left: 8px">多个选项共用</el-tag>
          </div>
          <div class="params-card">
            <div class="param-item" v-for="p in paramDialogSharedParams" :key="'shared_'+p.name">
              <div class="param-item-label">
                <span class="param-name-tag">{{ p.label || p.name }}</span>
                <el-tag v-if="p.multi" size="small" type="warning" effect="plain">IN</el-tag>
                <el-tag v-if="p.range" size="small" type="warning" effect="plain">范围</el-tag>
                <el-tag v-if="p.required" size="small" type="danger" effect="plain">必填</el-tag>
              </div>
              <div class="param-item-control">
                <template v-if="p.enum_enabled && p.enum_mode === 'neq' && p.neq_value">
                  <div class="neq-param-control">
                    <span class="neq-param-label">{{ p.label || p.name }}</span>
                    <el-switch
                      v-model="paramDialogValues[p.name]"
                      active-text="是"
                      inactive-text="否"
                      active-color="#67c23a"
                      inactive-color="#f56c6c"
                      :disabled="p.allow_all && paramDialogAllChecked[p.name]"
                    />
                    <el-checkbox v-if="p.allow_all" v-model="paramDialogAllChecked[p.name]" size="small">全部</el-checkbox>
                  </div>
                </template>
                <el-select
                  v-else-if="p.enum_enabled && p.enum_values && p.enum_values.length > 0"
                  v-model="paramDialogValues[p.name]"
                  :multiple="p.multi"
                  :collapse-tags="p.multi"
                  :collapse-tags-tooltip="p.multi"
                  placeholder="请选择"
                  style="width: 100%"
                >
                  <el-option v-if="p.allow_all" value="" label="全部（不筛选）" />
                  <el-option v-for="item in p.enum_values" :key="item.value" :label="item.label" :value="item.value" />
                </el-select>
                <template v-else-if="p.type === 'date' || p.type === 'datetime'">
                  <el-date-picker
                    v-if="p.range && p.date_format === 'year'"
                    v-model="paramDialogValues[p.name]"
                    type="yearrange"
                    :start-placeholder="'开始' + (p.label || p.name)"
                    :end-placeholder="'结束' + (p.label || p.name)"
                    value-format="YYYY"
                    style="width: 100%"
                    :disabled="p.allow_all && paramDialogAllChecked[p.name]"
                  />
                  <el-date-picker
                    v-else-if="p.range && p.date_format === 'month'"
                    v-model="paramDialogValues[p.name]"
                    type="monthrange"
                    :start-placeholder="'开始' + (p.label || p.name)"
                    :end-placeholder="'结束' + (p.label || p.name)"
                    value-format="YYYY-MM"
                    style="width: 100%"
                    :disabled="p.allow_all && paramDialogAllChecked[p.name]"
                  />
                  <el-date-picker
                    v-else-if="p.range && (p.date_format === 'day' || !p.date_format)"
                    v-model="paramDialogValues[p.name]"
                    type="daterange"
                    :start-placeholder="'开始' + (p.label || p.name)"
                    :end-placeholder="'结束' + (p.label || p.name)"
                    value-format="YYYY-MM-DD"
                    style="width: 100%"
                    :disabled="p.allow_all && paramDialogAllChecked[p.name]"
                  />
                  <el-date-picker
                    v-else-if="p.range && p.date_format === 'datetime'"
                    v-model="paramDialogValues[p.name]"
                    type="datetimerange"
                    :start-placeholder="'开始' + (p.label || p.name)"
                    :end-placeholder="'结束' + (p.label || p.name)"
                    value-format="YYYY-MM-DD HH:mm:ss"
                    style="width: 100%"
                    :disabled="p.allow_all && paramDialogAllChecked[p.name]"
                  />
                  <el-date-picker
                    v-else-if="!p.range && p.date_format === 'year'"
                    v-model="paramDialogValues[p.name]"
                    type="year"
                    :placeholder="'请选择' + (p.label || p.name)"
                    value-format="YYYY"
                    style="width: 100%"
                    :disabled="p.allow_all && paramDialogAllChecked[p.name]"
                  />
                  <el-date-picker
                    v-else-if="!p.range && p.date_format === 'month'"
                    v-model="paramDialogValues[p.name]"
                    type="month"
                    :placeholder="'请选择' + (p.label || p.name)"
                    value-format="YYYY-MM"
                    style="width: 100%"
                    :disabled="p.allow_all && paramDialogAllChecked[p.name]"
                  />
                  <el-date-picker
                    v-else-if="!p.range && (p.date_format === 'day' || !p.date_format)"
                    v-model="paramDialogValues[p.name]"
                    type="date"
                    :placeholder="'请选择' + (p.label || p.name)"
                    value-format="YYYY-MM-DD"
                    style="width: 100%"
                    :disabled="p.allow_all && paramDialogAllChecked[p.name]"
                  />
                  <el-date-picker
                    v-else
                    v-model="paramDialogValues[p.name]"
                    type="datetime"
                    :placeholder="'请选择' + (p.label || p.name)"
                    value-format="YYYY-MM-DD HH:mm:ss"
                    style="width: 100%"
                    :disabled="p.allow_all && paramDialogAllChecked[p.name]"
                  />
                  <el-checkbox
                    v-if="p.allow_all"
                    v-model="paramDialogAllChecked[p.name]"
                    size="small"
                    style="margin-top: 4px"
                  >全部（不筛选）</el-checkbox>
                </template>
                <template v-else>
                  <el-input
                    v-model="paramDialogValues[p.name]"
                    :type="p.type === 'number' ? 'number' : 'text'"
                    :disabled="p.allow_all && paramDialogAllChecked[p.name]"
                    :placeholder="p.multi ? '请输入多个值，以逗号分隔' : '请输入' + (p.label || p.name)"
                  />
                  <el-checkbox
                    v-if="p.allow_all"
                    v-model="paramDialogAllChecked[p.name]"
                    size="small"
                    style="margin-top: 4px"
                  >全部（不筛选）</el-checkbox>
                </template>
              </div>
            </div>
          </div>
        </div>

        <!-- 独立参数 -->
        <div v-for="script in paramDialogScripts" :key="script.id" class="param-section">
          <div class="param-section-title">
            <i class="fas fa-cube"></i> {{ script.name }}
            <el-tag size="small" type="primary" style="margin-left: 8px">{{ script.params.length }} 个参数</el-tag>
          </div>
          <div class="params-card">
            <div class="param-item" v-for="p in script.params" :key="script.id+'_'+p.name">
              <div class="param-item-label">
                <span class="param-name-tag">{{ p.label || p.name }}</span>
                <el-tag v-if="p.multi" size="small" type="warning" effect="plain">IN</el-tag>
                <el-tag v-if="p.range" size="small" type="warning" effect="plain">范围</el-tag>
                <el-tag v-if="p.required" size="small" type="danger" effect="plain">必填</el-tag>
              </div>
              <div class="param-item-control">
                <template v-if="p.enum_enabled && p.enum_mode === 'neq' && p.neq_value">
                  <div class="neq-param-control">
                    <span class="neq-param-label">{{ p.label || p.name }}</span>
                    <el-switch
                      v-model="paramDialogValues[script.id + '_' + p.name]"
                      active-text="是"
                      inactive-text="否"
                      active-color="#67c23a"
                      inactive-color="#f56c6c"
                      :disabled="p.allow_all && paramDialogAllChecked[script.id + '_' + p.name]"
                    />
                    <el-checkbox v-if="p.allow_all" v-model="paramDialogAllChecked[script.id + '_' + p.name]" size="small">全部</el-checkbox>
                  </div>
                </template>
                <el-select
                  v-else-if="p.enum_enabled && p.enum_values && p.enum_values.length > 0"
                  v-model="paramDialogValues[script.id + '_' + p.name]"
                  :multiple="p.multi"
                  :collapse-tags="p.multi"
                  :collapse-tags-tooltip="p.multi"
                  placeholder="请选择"
                  style="width: 100%"
                >
                  <el-option v-if="p.allow_all" value="" label="全部（不筛选）" />
                  <el-option v-for="item in p.enum_values" :key="item.value" :label="item.label" :value="item.value" />
                </el-select>
                <template v-else-if="p.type === 'date' || p.type === 'datetime'">
                  <el-date-picker
                    v-if="p.range && p.date_format === 'year'"
                    v-model="paramDialogValues[script.id + '_' + p.name]"
                    type="yearrange"
                    :start-placeholder="'开始' + (p.label || p.name)"
                    :end-placeholder="'结束' + (p.label || p.name)"
                    value-format="YYYY"
                    style="width: 100%"
                    :disabled="p.allow_all && paramDialogAllChecked[script.id + '_' + p.name]"
                  />
                  <el-date-picker
                    v-else-if="p.range && p.date_format === 'month'"
                    v-model="paramDialogValues[script.id + '_' + p.name]"
                    type="monthrange"
                    :start-placeholder="'开始' + (p.label || p.name)"
                    :end-placeholder="'结束' + (p.label || p.name)"
                    value-format="YYYY-MM"
                    style="width: 100%"
                    :disabled="p.allow_all && paramDialogAllChecked[script.id + '_' + p.name]"
                  />
                  <el-date-picker
                    v-else-if="p.range && (p.date_format === 'day' || !p.date_format)"
                    v-model="paramDialogValues[script.id + '_' + p.name]"
                    type="daterange"
                    :start-placeholder="'开始' + (p.label || p.name)"
                    :end-placeholder="'结束' + (p.label || p.name)"
                    value-format="YYYY-MM-DD"
                    style="width: 100%"
                    :disabled="p.allow_all && paramDialogAllChecked[script.id + '_' + p.name]"
                  />
                  <el-date-picker
                    v-else-if="p.range && p.date_format === 'datetime'"
                    v-model="paramDialogValues[script.id + '_' + p.name]"
                    type="datetimerange"
                    :start-placeholder="'开始' + (p.label || p.name)"
                    :end-placeholder="'结束' + (p.label || p.name)"
                    value-format="YYYY-MM-DD HH:mm:ss"
                    style="width: 100%"
                    :disabled="p.allow_all && paramDialogAllChecked[script.id + '_' + p.name]"
                  />
                  <el-date-picker
                    v-else-if="!p.range && p.date_format === 'year'"
                    v-model="paramDialogValues[script.id + '_' + p.name]"
                    type="year"
                    :placeholder="'请选择' + (p.label || p.name)"
                    value-format="YYYY"
                    style="width: 100%"
                    :disabled="p.allow_all && paramDialogAllChecked[script.id + '_' + p.name]"
                  />
                  <el-date-picker
                    v-else-if="!p.range && p.date_format === 'month'"
                    v-model="paramDialogValues[script.id + '_' + p.name]"
                    type="month"
                    :placeholder="'请选择' + (p.label || p.name)"
                    value-format="YYYY-MM"
                    style="width: 100%"
                    :disabled="p.allow_all && paramDialogAllChecked[script.id + '_' + p.name]"
                  />
                  <el-date-picker
                    v-else-if="!p.range && (p.date_format === 'day' || !p.date_format)"
                    v-model="paramDialogValues[script.id + '_' + p.name]"
                    type="date"
                    :placeholder="'请选择' + (p.label || p.name)"
                    value-format="YYYY-MM-DD"
                    style="width: 100%"
                    :disabled="p.allow_all && paramDialogAllChecked[script.id + '_' + p.name]"
                  />
                  <el-date-picker
                    v-else
                    v-model="paramDialogValues[script.id + '_' + p.name]"
                    type="datetime"
                    :placeholder="'请选择' + (p.label || p.name)"
                    value-format="YYYY-MM-DD HH:mm:ss"
                    style="width: 100%"
                    :disabled="p.allow_all && paramDialogAllChecked[script.id + '_' + p.name]"
                  />
                  <el-checkbox
                    v-if="p.allow_all"
                    v-model="paramDialogAllChecked[script.id + '_' + p.name]"
                    size="small"
                    style="margin-top: 4px"
                  >全部（不筛选）</el-checkbox>
                </template>
                <template v-else>
                  <el-input
                    v-model="paramDialogValues[script.id + '_' + p.name]"
                    :type="p.type === 'number' ? 'number' : 'text'"
                    :disabled="p.allow_all && paramDialogAllChecked[script.id + '_' + p.name]"
                    :placeholder="p.multi ? '请输入多个值，以逗号分隔' : '请输入' + (p.label || p.name)"
                  />
                  <el-checkbox
                    v-if="p.allow_all"
                    v-model="paramDialogAllChecked[script.id + '_' + p.name]"
                    size="small"
                    style="margin-top: 4px"
                  >全部（不筛选）</el-checkbox>
                </template>
              </div>
            </div>
          </div>
        </div>
      </div>

      <template #footer>
        <el-button @click="paramDialogVisible = false">取消</el-button>
        <el-button type="primary" :disabled="!paramDialogCanConfirm" @click="confirmParamDialog">确认执行</el-button>
      </template>
    </el-dialog>

    <!-- 查询任务执行对话框 -->
    <el-dialog
      v-model="queryDialogVisible"
      title="执行查询任务"
      width="600px"
      :close-on-click-modal="false"
      destroy-on-close
    >
      <div class="query-dialog-body">
        <!-- 查询脚本信息提示 -->
        <div class="query-script-info" v-if="queryDialogMsg?._selectedScripts?.length">
          <div v-for="script in queryDialogMsg._selectedScripts" :key="script.id" class="query-script-info-item">
            <div class="query-script-info-title">
              <i class="fas fa-search"></i> {{ script.name }}
            </div>
            <div class="query-script-info-details">
              <div v-if="script.primary_key" class="query-info-row">
                <span class="query-info-label">主键字段：</span>
                <el-tag size="small" type="danger" effect="plain">{{ script.primary_key }}</el-tag>
                <span class="query-info-desc">Excel文件中必须包含此列</span>
              </div>
              <div v-if="script.param_column" class="query-info-row">
                <span class="query-info-label">参数列：</span>
                <el-tag size="small" type="primary" effect="plain">{{ script.param_column }}</el-tag>
              </div>
              <div v-if="script.query_fields && script.query_fields.length > 0" class="query-info-row query-fields-row">
                <span class="query-info-label">查询字段：</span>
                <div class="query-fields-tags">
                  <el-tag v-for="field in script.query_fields" :key="field" size="small" effect="plain" style="margin: 2px 4px 2px 0">
                    {{ field }}
                  </el-tag>
                </div>
              </div>
              <div v-if="!script.primary_key && !script.param_column && (!script.query_fields || script.query_fields.length === 0)" class="query-info-row">
                <span class="query-info-desc">未配置主键字段，请确保Excel文件包含查询所需的列</span>
              </div>
            </div>
          </div>
        </div>

        <!-- 步骤1：上传Excel文件 -->
        <div v-if="queryDialogStep === 1" class="query-dialog-step">
          <div class="query-dialog-hint">
            <i class="fas fa-info-circle"></i>
            请上传包含上述主键字段的Excel文件，系统将根据主键列的值进行查询匹配。
            <span v-if="queryDialogMsg?._selectedScripts?.some(s => s.primary_key)">
              文件表头中需包含：<strong>{{ queryDialogMsg._selectedScripts.filter(s => s.primary_key).map(s => s.primary_key).join('、') }}</strong>
            </span>
          </div>
          <el-upload
            :show-file-list="false"
            :before-upload="handleQueryFileUpload"
            accept=".xlsx,.xls"
            drag
          >
            <div class="query-upload-area">
              <i class="fas fa-cloud-upload-alt query-upload-icon"></i>
              <p>将Excel文件拖拽到此处，或<em>点击上传</em></p>
              <p class="query-upload-tip">仅支持 .xlsx / .xls 格式</p>
            </div>
          </el-upload>
        </div>

        <!-- 步骤2：解析结果确认 -->
        <div v-if="queryDialogStep === 2" class="query-dialog-step">
          <div class="query-file-info">
            <i class="fas fa-file-excel"></i>
            <span>{{ queryDialogFileName }}</span>
            <el-button text size="small" @click="queryDialogStep = 1">
              <i class="fas fa-redo"></i> 重新上传
            </el-button>
          </div>
          <div class="query-parse-result">
            <el-descriptions :column="2" border size="small">
              <el-descriptions-item label="数据行数">{{ queryDialogRowCount }}</el-descriptions-item>
              <el-descriptions-item label="列数">{{ queryDialogColumns.length }}</el-descriptions-item>
            </el-descriptions>
            <div class="query-columns-preview">
              <span class="query-columns-label">解析到的列：</span>
              <el-tag v-for="col in queryDialogColumns.slice(0, 15)" :key="col" size="small" effect="plain" style="margin: 2px 4px 2px 0">
                {{ col }}
              </el-tag>
              <el-tag v-if="queryDialogColumns.length > 15" size="small" type="info" effect="plain">
                +{{ queryDialogColumns.length - 15 }}
              </el-tag>
            </div>
          </div>
          <el-form label-width="100px" style="margin-top: 16px">
            <el-form-item label="参数列" required>
              <el-select v-model="queryDialogParamColumn" placeholder="请选择参数列" style="width: 100%">
                <el-option v-for="col in queryDialogColumns" :key="col" :label="col" :value="col" />
              </el-select>
            </el-form-item>
          </el-form>
        </div>
      </div>

      <template #footer>
        <el-button @click="queryDialogVisible = false">取消</el-button>
        <el-button v-if="queryDialogStep === 2" type="primary" :disabled="!queryDialogParamColumn" @click="confirmQueryDialog">
          <i class="fas fa-play"></i> 确认执行查询
        </el-button>
      </template>
    </el-dialog>

    <!-- 系统任务参数设置对话框 -->
    <el-dialog
      v-model="sysTaskParamDialogVisible"
      title="系统任务参数设置"
      width="500px"
      :close-on-click-modal="false"
      destroy-on-close
    >
      <div v-if="sysTaskParamDialogTask" class="param-dialog-body">
        <div class="param-section">
          <div class="param-section-title">
            <i class="fas fa-cog"></i> {{ sysTaskParamDialogTask.name }}
            <el-tag size="small" type="warning" style="margin-left: 8px">{{ sysTaskParamDialogTask.task_type || 'sql' }}</el-tag>
          </div>
          <div class="params-card">
            <div class="param-item" v-for="p in (sysTaskParamDialogTask.params || [])" :key="p.name">
              <div class="param-item-label">
                <span class="param-name-tag">
                  {{ p.label || p.name }}
                  <span v-if="sysTaskParamDialogTask.task_type === 'sql' || p.required" style="color: #f56c6c; margin-left: 2px">*</span>
                </span>
                <el-tag v-if="sysTaskParamDialogTask.task_type === 'sql' || p.required" size="small" type="danger" effect="plain">必填</el-tag>
              </div>
              <div class="param-item-control">
                <template v-if="p.enum_enabled && p.enum_mode === 'neq' && p.neq_value">
                  <div class="neq-param-control">
                    <span class="neq-param-label">{{ p.label || p.name }}</span>
                    <el-switch
                      v-model="sysTaskParamDialogValues[p.name]"
                      active-text="是"
                      inactive-text="否"
                      active-color="#67c23a"
                      inactive-color="#f56c6c"
                    />
                  </div>
                </template>
                <el-select
                  v-else-if="p.enum_enabled && p.enum_values && p.enum_values.length > 0"
                  v-model="sysTaskParamDialogValues[p.name]"
                  :multiple="p.multi"
                  :collapse-tags="p.multi"
                  :collapse-tags-tooltip="p.multi"
                  placeholder="请选择"
                  style="width: 100%"
                >
                  <el-option v-for="item in p.enum_values" :key="item.value" :label="item.label" :value="item.value" />
                </el-select>
                <template v-else-if="p.type === 'date' || p.type === 'datetime'">
                  <el-date-picker
                    v-model="sysTaskParamDialogValues[p.name]"
                    :type="p.range ? 'daterange' : 'date'"
                    :start-placeholder="'开始' + (p.label || p.name)"
                    :end-placeholder="'结束' + (p.label || p.name)"
                    :placeholder="'请选择' + (p.label || p.name)"
                    value-format="YYYY-MM-DD"
                    style="width: 100%"
                  />
                </template>
                <template v-else>
                  <el-input
                    v-model="sysTaskParamDialogValues[p.name]"
                    :type="p.type === 'number' ? 'number' : 'text'"
                    :placeholder="p.multi ? '请输入多个值，以逗号分隔' : '请输入' + (p.label || p.name)"
                  />
                </template>
              </div>
            </div>
          </div>
        </div>
        <!-- 数据库连接选择 -->
        <div v-if="sysTaskParamDialogDatabases.length > 1" class="param-section" style="margin-top: 12px">
          <div class="param-section-title">
            <i class="fas fa-database"></i> 数据库连接
            <span style="color: #f56c6c; margin-left: 2px">*</span>
          </div>
          <el-select v-model="sysTaskParamDialogDatabaseId" placeholder="请选择数据库连接" style="width: 100%">
            <el-option
              v-for="db in sysTaskParamDialogDatabases"
              :key="db.id"
              :label="db.name"
              :value="db.id"
            />
          </el-select>
        </div>
      </div>

      <template #footer>
        <el-button @click="sysTaskParamDialogVisible = false">取消</el-button>
        <el-button type="primary" :disabled="!sysTaskParamCanConfirm" @click="confirmSystemTaskParamDialog">
          <i class="fas fa-play"></i> 确认执行
        </el-button>
        <div v-if="!sysTaskParamCanConfirm" style="color: #E6A23C; font-size: 12px; margin-top: 4px">
          <i class="fas fa-exclamation-triangle"></i> 请填写所有必填参数
        </div>
      </template>
    </el-dialog>

    <!-- 信息查询参数设置对话框 -->
    <el-dialog
      v-model="lookupParamDialogVisible"
      title="信息查询参数设置"
      width="500px"
      :close-on-click-modal="false"
      destroy-on-close
    >
      <div v-if="lookupParamDialogScript" class="param-dialog-body">
        <div class="param-section">
          <div class="param-section-title">
            <i class="fas fa-search"></i> {{ lookupParamDialogScript.name }}
            <el-tag size="small" type="info" style="margin-left: 8px">信息查询</el-tag>
          </div>
          <div class="params-card">
            <div class="param-item" v-for="p in (lookupParamDialogScript.params || [])" :key="p.name">
              <div class="param-item-label">
                <span class="param-name-tag">
                  {{ p.label || p.name }}
                  <span v-if="p.required" style="color: #f56c6c; margin-left: 2px">*</span>
                </span>
                <el-tag v-if="p.required" size="small" type="danger" effect="plain">必填</el-tag>
              </div>
              <div class="param-item-control">
                <template v-if="p.type === 'list'">
                  <el-select
                    v-model="lookupParamDialogValues[p.name]"
                    multiple
                    filterable
                    allow-create
                    default-first-option
                    :reserve-keyword="false"
                    :placeholder="'请输入' + (p.label || p.name) + '，回车添加多个值'"
                    style="width: 100%"
                  />
                </template>
                <template v-else-if="p.type === 'date'">
                  <el-date-picker
                    v-model="lookupParamDialogValues[p.name]"
                    type="date"
                    :placeholder="'请选择' + (p.label || p.name)"
                    value-format="YYYY-MM-DD"
                    style="width: 100%"
                  />
                </template>
                <template v-else>
                  <el-input
                    v-model="lookupParamDialogValues[p.name]"
                    :type="p.type === 'number' ? 'number' : 'text'"
                    :placeholder="'请输入' + (p.label || p.name)"
                  />
                </template>
              </div>
            </div>
          </div>
        </div>
      </div>

      <template #footer>
        <el-button @click="lookupParamDialogVisible = false">取消</el-button>
        <el-button type="primary" :disabled="!lookupParamCanConfirm" @click="confirmLookupParamDialog">
          <i class="fas fa-search"></i> 查询
        </el-button>
        <div v-if="!lookupParamCanConfirm" style="color: #E6A23C; font-size: 12px; margin-top: 4px">
          <i class="fas fa-exclamation-triangle"></i> 请填写所有必填参数
        </div>
      </template>
    </el-dialog>

    <ShareDialog
      v-model:visible="shareDialogVisible"
      :chat-id="shareTarget.chatId"
      :chat-title="shareTarget.chatTitle"
      :scope="shareTarget.scope"
      :message-ids="shareTarget.messageIds"
      @sent="onShareSent"
    />

    <Teleport to="body">
      <div v-if="ctxMenu.visible" class="share-ctx-mask" @click="closeCtxMenu" @contextmenu.prevent="closeCtxMenu"></div>
      <div v-if="ctxMenu.visible" class="share-ctx-menu" :style="{ left: ctxMenu.x + 'px', top: ctxMenu.y + 'px' }">
        <template v-if="ctxMenu.type === 'chat'">
          <button type="button" class="share-ctx-item" @click="ctxShareChat">
            <i class="fas fa-share-alt"></i> 分享整个会话
          </button>
        </template>
        <template v-else>
          <button type="button" class="share-ctx-item" @click="ctxShareMessage">
            <i class="fas fa-share-alt"></i> 分享此消息
          </button>
          <button type="button" class="share-ctx-item" @click="ctxMultiSelect">
            <i class="fas fa-check-square"></i> 多选消息
          </button>
        </template>
      </div>
    </Teleport>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, onActivated, nextTick, onUnmounted, computed, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { emitPetEvent } from '../utils/petBus'
import api from '../api'
import { useAppStore } from '../stores'
import { marked } from 'marked'
import ProviderLogo from '../components/ProviderLogo.vue'
import ShareDialog from '../components/share/ShareDialog.vue'
import { useRoute } from 'vue-router'
import hljs from 'highlight.js'

// 配置 marked
marked.setOptions({
  highlight(code, lang) {
    if (lang && hljs.getLanguage(lang)) {
      try {
        return hljs.highlight(code, { language: lang }).value
      } catch {}
    }
    return hljs.highlightAuto(code).value
  },
  breaks: true,
  gfm: true,
})

const route = useRoute()
const chats = ref([])
const currentChatId = ref(null)

// ---------------------------------------------------------------------------
// 会话分享 / 消息多选分享
// ---------------------------------------------------------------------------
const canShare = ref(false)
const shareDialogVisible = ref(false)
const shareTarget = reactive({ chatId: null, chatTitle: '', scope: 'session', messageIds: [] })
const multiSelectMode = ref(false)
const selectedMessageIds = ref([])
const ctxMenu = reactive({ visible: false, x: 0, y: 0, type: 'chat', chat: null, msg: null })

function isShareableMessage(msg) {
  if (!msg || msg.role === 'system') return false
  if (msg._temp || msg._streaming) return false
  return typeof msg.id === 'number' && msg.id > 0
}

function openContextMenuPosition(e) {
  const menuW = 180
  const menuH = 100
  const x = Math.min(e.clientX, window.innerWidth - menuW - 8)
  const y = Math.min(e.clientY, window.innerHeight - menuH - 8)
  return { x: Math.max(8, x), y: Math.max(8, y) }
}

function closeCtxMenu() {
  ctxMenu.visible = false
}

function openChatContextMenu(e, chat) {
  if (!canShare.value) {
    ElMessage.info('当前账号暂无会话分享权限')
    return
  }
  const pos = openContextMenuPosition(e)
  Object.assign(ctxMenu, { visible: true, x: pos.x, y: pos.y, type: 'chat', chat, msg: null })
}

function openMessageContextMenu(e, msg) {
  if (!canShare.value) {
    ElMessage.info('当前账号暂无会话分享权限')
    return
  }
  if (!isShareableMessage(msg)) return
  const pos = openContextMenuPosition(e)
  Object.assign(ctxMenu, { visible: true, x: pos.x, y: pos.y, type: 'message', chat: null, msg })
}

function ctxShareChat() {
  const chat = ctxMenu.chat
  closeCtxMenu()
  if (!chat) return
  shareTarget.chatId = chat.id
  shareTarget.chatTitle = chat.title || '新对话'
  shareTarget.scope = 'session'
  shareTarget.messageIds = []
  shareDialogVisible.value = true
}

function openMessageShare(msg) {
  if (!currentChatId.value) return
  const chat = chats.value.find(c => c.id === currentChatId.value)
  shareTarget.chatId = currentChatId.value
  shareTarget.chatTitle = chat?.title || '会话'
  shareTarget.scope = 'messages'
  shareTarget.messageIds = [msg.id]
  shareDialogVisible.value = true
}

function ctxShareMessage() {
  const msg = ctxMenu.msg
  closeCtxMenu()
  if (msg) openMessageShare(msg)
}

function ctxMultiSelect() {
  const msg = ctxMenu.msg
  closeCtxMenu()
  multiSelectMode.value = true
  selectedMessageIds.value = msg && isShareableMessage(msg) ? [msg.id] : []
}

function toggleMessageSelect(id) {
  const idx = selectedMessageIds.value.indexOf(id)
  if (idx >= 0) selectedMessageIds.value.splice(idx, 1)
  else selectedMessageIds.value.push(id)
}

function selectAllMessages() {
  selectedMessageIds.value = messages.value.filter(isShareableMessage).map(m => m.id)
}

function exitMultiSelect() {
  multiSelectMode.value = false
  selectedMessageIds.value = []
}

function shareSelectedMessages() {
  if (!currentChatId.value || !selectedMessageIds.value.length) return
  const chat = chats.value.find(c => c.id === currentChatId.value)
  shareTarget.chatId = currentChatId.value
  shareTarget.chatTitle = chat?.title || '会话'
  shareTarget.scope = 'messages'
  shareTarget.messageIds = [...selectedMessageIds.value]
  shareDialogVisible.value = true
}

function onShareSent() {
  if (multiSelectMode.value) exitMultiSelect()
}

async function loadSharePermission() {
  try {
    const res = await api.im.settings()
    canShare.value = Boolean(res.data?.can_share)
  } catch {
    canShare.value = false
  }
}
const chatSidebarCollapsed = ref(localStorage.getItem('ai_chat_sidebar_collapsed') === 'true')

function toggleChatSidebar() {
  chatSidebarCollapsed.value = !chatSidebarCollapsed.value
  localStorage.setItem('ai_chat_sidebar_collapsed', String(chatSidebarCollapsed.value))
}
const messages = ref([])
// 已处理的工具调用ID集合：用于对 tool_results 事件做去重，避免同一 tool_call 被重复处理（如自动执行系统任务重复触发）
const processedToolCallIds = new Set()
const inputText = ref('')
const loading = ref(false)
const abortController = ref(null)  // 用于终止流式请求
const queuedMessage = ref(null)  // 排队中的消息
const isEditingQueue = ref(false)
const queueEditText = ref('')
const queueEditInput = ref(null)
const messagesRef = ref(null)
const uploadedFiles = ref([])
// AI聊天附件允许的格式（由系统配置「文件上传」维护）
const aiUploadExts = ref(['xlsx', 'xls', 'xlsm', 'csv', 'txt', 'md', 'json', 'xml', 'log', 'yaml', 'yml', 'pdf', 'doc', 'docx', 'png', 'jpg', 'jpeg', 'gif', 'webp', 'bmp', 'zip'])
const aiUploadAccept = computed(() => aiUploadExts.value.map(e => `.${e}`).join(','))
const store = useAppStore()

const isAdmin = computed(() => store.isAdmin)

// 用户头像（有头像时用户消息显示实际图片，否则回退到图标）
const userAvatarUrl = computed(() => {
  if (store.user?.avatar) {
    return `/api/auth/avatar/${store.user.avatar}`
  }
  return ''
})

// @mention model selection
const activeModels = ref([])
const mentionPopupVisible = ref(false)
const mentionSearch = ref('')
const selectedModel = ref(null)  // { id, name, model_name, provider }
const mentionTriggerIndex = ref(-1)  // position of @ in inputText
const inputRef = ref(null)  // ref for the textarea element

// Agent selection
const availableAgents = ref([])
const selectedAgent = ref(null)  // { id, name, description, is_default }
const canSwitchAgent = ref(false)  // 是否有切换Agent权限
const agentMemoryCount = ref(0)  // 当前选中Agent的记忆数量
const canSwitchModel = ref(false)  // 是否有切换模型权限

// ── 上下文用量计算 ──────────────────────────────────────

/** 根据模型名称估算上下文窗口（token数） */
function estimateContextWindow(modelName) {
  if (!modelName) return 32000
  const name = modelName.toLowerCase()
  // Claude 系列
  if (name.includes('claude-3') || name.includes('claude-sonnet') || name.includes('claude-opus') || name.includes('claude-haiku')) return 200000
  if (name.includes('claude')) return 100000
  // GPT-4o / o1 / o3
  if (name.includes('gpt-4o') || name.includes('gpt-4.1') || name.includes('o1') || name.includes('o3')) return 128000
  // GPT-4 turbo
  if (name.includes('gpt-4-turbo') || name.includes('gpt-4-1106') || name.includes('gpt-4-0125')) return 128000
  // GPT-4 8k
  if (name.includes('gpt-4')) return 8192
  // GPT-3.5
  if (name.includes('gpt-3.5')) return 16385
  // DeepSeek
  if (name.includes('deepseek')) return 64000
  // 智谱 GLM
  if (name.includes('glm-4')) return 128000
  if (name.includes('glm')) return 128000
  // 通义千问
  if (name.includes('qwen') || name.includes('qwen2')) return 32768
  if (name.includes('qwen-long')) return 1000000
  // Kimi / Moonshot
  if (name.includes('moonshot') || name.includes('kimi')) return 128000
  // 默认
  return 32000
}

/** 估算文本 token 数（中英混合近似：中文约1.5字符/token，英文约4字符/token） */
function estimateTokens(text) {
  if (!text) return 0
  const str = typeof text === 'string' ? text : JSON.stringify(text)
  let chinese = 0
  let other = 0
  for (const ch of str) {
    if (/[\u4e00-\u9fa5]/.test(ch)) chinese++
    else other++
  }
  return Math.ceil(chinese / 1.5 + other / 4)
}

/** 当前生效模型（选中 or 第一个活跃 or 默认估算） */
const effectiveModel = computed(() => selectedModel.value || activeModels.value[0] || null)

/** 当前对话上下文窗口大小（token）：优先使用AI配置中设置的context_window，未设置时按模型名称估算 */
const contextWindow = computed(() => {
  const model = effectiveModel.value
  if (model?.context_window && Number(model.context_window) > 0) {
    return Number(model.context_window)
  }
  return estimateContextWindow(model?.model_name)
})

/** 已用上下文 token（优先用最后一条 assistant 消息的 prompt_tokens，否则估算所有消息） */
const usedContextTokens = computed(() => {
  if (!messages.value || messages.value.length === 0) return 0
  // 找最后一条有 prompt_tokens 的 assistant 消息
  for (let i = messages.value.length - 1; i >= 0; i--) {
    const m = messages.value[i]
    if (m.role === 'assistant' && m._prompt_tokens && m._prompt_tokens > 0) {
      return m._prompt_tokens + (m._completion_tokens || 0)
    }
  }
  // 无 token 记录，估算所有消息内容
  let total = 0
  for (const m of messages.value) {
    if (m._dismissed || m._ignored) continue
    total += estimateTokens(m.content)
    if (m.tool_data) total += estimateTokens(m.tool_data)
    if (m._file_data) total += estimateTokens(m._file_data)
  }
  return total
})

/** 上下文使用百分比（0-100，保留1位小数） */
const contextPercent = computed(() => {
  const win = contextWindow.value
  if (win <= 0) return 0
  const pct = (usedContextTokens.value / win) * 100
  return Math.min(100, Math.round(pct * 10) / 10)
})

/** 剩余 token */
const remainingContextTokens = computed(() => Math.max(0, contextWindow.value - usedContextTokens.value))

/** 使用状态：normal / warning / danger */
const contextStatus = computed(() => {
  const p = contextPercent.value
  if (p >= 85) return 'danger'
  if (p >= 60) return 'warning'
  return 'normal'
})

/** 是否需要自动压缩（≥85% 且当前对话有消息） */
const needAutoCompress = computed(() => contextPercent.value >= 85 && messages.value.length > 12)

/** 格式化 token 数字（K 单位） */
function formatTokens(n) {
  if (n >= 1000) return (n / 1000).toFixed(1) + 'K'
  return String(n)
}

// 压缩提示标志，避免重复触发
let compressPrompting = false

/** 触发上下文压缩提示（自动/手动共用） */
async function promptCompressContext(trigger = 'auto') {
  if (compressPrompting || !currentChatId.value) return
  compressPrompting = true
  try {
    await ElMessageBox.confirm(
      `<div style="line-height:1.7">
        <div style="margin-bottom:8px">当前对话上下文已使用 <b style="color:#f56c6c">${contextPercent.value}%</b>，建议处理以保持 AI 响应质量。</div>
        <div style="color:#909399;font-size:13px">选择"开启新对话"将保留当前对话（后台自动压缩），并为你打开一个全新对话继续。</div>
      </div>`,
      '上下文即将满了',
      {
        dangerouslyUseHTMLString: true,
        distinguishCancelAndClose: true,
        confirmButtonText: '开启新对话',
        cancelButtonText: '继续压缩当前',
        type: 'warning',
        showCancelButton: true,
      }
    )
    // 用户点"开启新对话"：旧对话后台压缩 + 创建新对话
    const oldChatId = currentChatId.value
    // 后台压缩旧对话（不阻塞、不重载旧对话消息，因为马上切走）
    api.ai.compressChatContext(oldChatId, { keep_count: 10 }).catch(() => {})
    await createNewChat()
    ElMessage.success('已开启新对话，原对话正在后台压缩归档，可随时切回查看')
  } catch (action) {
    if (action === 'cancel') {
      // 用户点"继续压缩当前"：压缩当前对话并重载
      try {
        const res = await api.ai.compressChatContext(currentChatId.value, { keep_count: 10 })
        if (res.data?.compressed) {
          ElMessage.success(res.data.message || '上下文已压缩')
          await reloadCurrentMessages()
        } else {
          ElMessage.info(res.data?.message || '无需压缩')
        }
      } catch (e) {
        ElMessage.error('压缩失败：' + (e.message || '未知错误'))
      }
    }
    // action === 'close' → 用户关闭按钮，什么都不做
  } finally {
    compressPrompting = false
  }
}

// 错误占位文本不作为消息气泡展示（影响体验，且临时气泡删除/重试会报"资源不存在"）：历史加载时过滤，错误统一用Toast提示
const ERROR_PLACEHOLDER_TEXTS = ['处理失败，请稍后重试', '抱歉，本次请求未产生有效输出，请重试或换个模型。']
function isErrorPlaceholderMsg(m) {
  if (!m || m.role !== 'assistant') return false
  const c = (m.content || '').trim()
  return ERROR_PLACEHOLDER_TEXTS.includes(c)
    || c.startsWith('AI服务调用失败')
    || c.startsWith('AI服务未配置')
    || c.startsWith('构建上下文失败')
}

async function reloadCurrentMessages() {
  if (!currentChatId.value) return
  try {
    const res = await api.ai.getMessages(currentChatId.value)
    const msgs = (res.data || []).filter(m => !isErrorPlaceholderMsg(m))
    messages.value = msgs.map(m => {
      const base = { ...m, _dismissed: false, _tokens: m.tokens_used || 0, _prompt_tokens: m.prompt_tokens || 0, _completion_tokens: m.completion_tokens || 0, _elapsed: m.elapsed || 0 }
      if (m._metadata) {
        const meta = m._metadata
        if (meta._type === 'tool') {
          base._type = 'tool'
          base.tool_data = meta.tool_data
        } else if (meta._type === 'ticket') {
          base._type = 'ticket'
          base._done = true
          base.tool_data = meta.tool_data
          base.content = m.content || meta.tool_data?.confirm_message || ''
        }
        // 监督者复核标记
        const sup = meta.supervision
        if (sup) {
          base._supervision_flagged = sup.verdict === 'flagged' || sup.verdict === 'flag_human'
          base._supervision = base._supervision_flagged
            ? ('⚠️ 监督者标记本回复需人工复核' + (sup.feedback ? '：' + sup.feedback : ''))
            : '✓ 监督者复核通过'
        }
        // 恢复复核记录
        if (meta.supervision_records && meta.supervision_records.length > 0) {
          base._supervision_records = meta.supervision_records
        }
        // 恢复监督者给出的后续操作建议
        if (meta.follow_up_suggestions && meta.follow_up_suggestions.length > 0) {
          base._follow_up_suggestions = meta.follow_up_suggestions
        }
      }
      return base
    })
  } catch (e) {}
}

// 监听上下文用量，超阈值自动提示
watch(needAutoCompress, (val) => {
  if (val) promptCompressContext('auto')
})

// 手动压缩（点击压缩按钮）
async function manualCompressContext() {
  if (!currentChatId.value) return
  await promptCompressContext('manual')
}

// 语音输入
const isRecording = ref(false)
const speechSupported = ref(false)
let recognition = null

// 初始化语音识别
if (typeof window !== 'undefined' && ('SpeechRecognition' in window || 'webkitSpeechRecognition' in window)) {
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition
  recognition = new SpeechRecognition()
  recognition.continuous = false
  recognition.interimResults = true
  recognition.lang = 'zh-CN'
  speechSupported.value = true

  recognition.onresult = (event) => {
    let transcript = ''
    for (let i = event.resultIndex; i < event.results.length; i++) {
      transcript += event.results[i][0].transcript
    }
    if (event.results[event.results.length - 1].isFinal) {
      inputText.value += transcript
      isRecording.value = false
    } else {
      // 中间结果，可以实时显示（暂不处理）
    }
  }
  recognition.onerror = () => {
    isRecording.value = false
  }
  recognition.onend = () => {
    isRecording.value = false
  }
}

function toggleVoiceInput() {
  if (!recognition) return
  if (isRecording.value) {
    recognition.stop()
    isRecording.value = false
  } else {
    recognition.start()
    isRecording.value = true
  }
}

// 终止AI请求
async function abortRequest() {
  if (!loading.value) return
  try {
    // 终止前端fetch请求
    if (abortController.value) {
      abortController.value.abort()
      abortController.value = null
    }
    // 通知后端终止
    if (currentChatId.value) {
      await api.ai.abortRequest(currentChatId.value)
    }
  } catch {}
  loading.value = false
  // 给当前流式消息添加终止标记
  const streamMsg = messages.value.find(m => m._streaming)
  if (streamMsg) {
    streamMsg._streaming = false
    if (!streamMsg.content.trim()) {
      streamMsg.content = '任务已被用户手动终止'
    } else {
      streamMsg.content += '\n\n*任务已被用户手动终止*'
    }
  }
}

// 模型下拉选择
function selectDropdownModel(command) {
  if (command === 'auto') {
    selectedModel.value = null
  } else {
    const model = activeModels.value.find(m => m.id === command)
    if (model) {
      selectedModel.value = model
    }
  }
  // 更新当前会话的model_id关联
  if (currentChatId.value) {
    const chat = chats.value.find(c => c.id === currentChatId.value)
    if (chat) {
      chat.model_id = selectedModel.value?.id || null
    }
    api.ai.updateChat(currentChatId.value, { model_id: selectedModel.value?.id || null }).catch(() => {})
  }
}

const filteredModels = computed(() => {
  if (!mentionSearch.value) return activeModels.value
  const q = mentionSearch.value.toLowerCase()
  return activeModels.value.filter(m =>
    m.name.toLowerCase().includes(q) || m.model_name.toLowerCase().includes(q)
  )
})

// 参数设置对话框状态
const paramDialogVisible = ref(false)
const paramDialogMsg = ref(null)  // 关联的select_options卡片消息
const paramDialogScripts = ref([])  // 需要独立参数的脚本列表
const paramDialogSharedParams = ref([])  // 公共参数列表
const paramDialogValues = ref({})  // 参数值 { key: value }
const paramDialogAllChecked = ref({})  // allow_all勾选状态 { key: boolean }

// 查询任务执行对话框状态
const queryDialogVisible = ref(false)
const queryDialogMsg = ref(null)  // 关联的select_options卡片消息
const queryDialogStep = ref(1)  // 1=上传文件, 2=确认执行
const queryDialogFile = ref(null)  // 上传的文件对象
const queryDialogFilePath = ref('')  // 后端返回的文件路径
const queryDialogFileName = ref('')  // 文件名
const queryDialogRowCount = ref(0)  // 数据行数
const queryDialogColumns = ref([])  // 解析到的列
const queryDialogParamColumn = ref('')  // 选择的参数列

// 系统任务参数对话框状态
const sysTaskParamDialogVisible = ref(false)
const sysTaskParamDialogMsg = ref(null)  // 关联的select_options卡片消息
const sysTaskParamDialogTask = ref(null)  // 当前编辑的系统任务
const sysTaskParamDialogValues = ref({})  // 参数值

// 信息查询参数对话框状态
const lookupParamDialogVisible = ref(false)
const lookupParamDialogMsg = ref(null)
const lookupParamDialogScript = ref(null)
const lookupParamDialogValues = ref({})

const lookupParamCanConfirm = computed(() => {
  const script = lookupParamDialogScript.value
  if (!script || !script.params) return true
  for (const p of script.params) {
    if (!p.required) continue
    const val = lookupParamDialogValues.value[p.name]
    if (Array.isArray(val)) {
      if (val.length === 0) return false
      continue
    }
    if (val === undefined || val === null || val === '') return false
  }
  return true
})

// 系统任务参数对话框：是否可以确认执行
// SQL类型系统任务的所有参数都视为必填
const sysTaskParamCanConfirm = computed(() => {
  const task = sysTaskParamDialogTask.value
  if (!task || !task.params) {
    // 无参数时，检查是否需要选择数据库
    if (sysTaskParamDialogDatabases.value.length > 1 && !sysTaskParamDialogDatabaseId.value) return false
    return true
  }
  const isSqlTask = task.task_type === 'sql'
  for (const p of task.params) {
    // SQL类型任务所有参数必填，其他类型按required字段判断
    const isRequired = isSqlTask || p.required
    if (!isRequired) continue
    const val = sysTaskParamDialogValues.value[p.name]
    if (val === undefined || val === null || val === '') return false
    if (Array.isArray(val) && val.length === 0) return false
  }
  // 多个数据库时需要选择
  if (sysTaskParamDialogDatabases.value.length > 1 && !sysTaskParamDialogDatabaseId.value) return false
  return true
})

// 参数对话框：是否可以确认执行
const paramDialogCanConfirm = computed(() => {
  // 检查所有必填参数是否已填写
  const allParams = [...paramDialogSharedParams.value]
  for (const script of paramDialogScripts.value) {
    if (script.params) allParams.push(...script.params.map(p => ({ ...p, _scriptId: script.id })))
  }
  for (const p of allParams) {
    if (!p.required) continue
    const key = p._scriptId ? (p._scriptId + '_' + p.name) : p.name
    if (p.allow_all && paramDialogAllChecked.value[key]) continue
    const val = paramDialogValues.value[key]
    if (val === undefined || val === null || val === '') return false
    if (Array.isArray(val) && val.length === 0) return false
  }
  return true
})

const canSend = computed(() => {
  return (inputText.value.trim() || uploadedFiles.value.length) && !loading.value
})

// 监督者复核通过后给出的后续操作建议（仅取最后一条AI文本回复的建议）
const followUpSuggestions = computed(() => {
  if (loading.value) return []
  const list = messages.value
  for (let i = list.length - 1; i >= 0; i--) {
    const m = list[i]
    if (!m || m.role !== 'assistant') continue
    if (m._streaming) return []
    if (m._type) continue
    return Array.isArray(m._follow_up_suggestions) ? m._follow_up_suggestions : []
  }
  return []
})

// 点击建议：直接以该内容发起下一轮对话
function useFollowUpSuggestion(text) {
  if (loading.value || !text) return
  inputText.value = text
  sendMessage()
}

async function fetchChats() {
  try {
    const res = await api.ai.getChats()
    chats.value = res.data || []
  } catch {}
}

async function createNewChat() {
  try {
    const agentId = selectedAgent.value?.id || null
    const modelId = selectedModel.value?.id || null
    const res = await api.ai.createChat({ title: '新对话', agent_id: agentId, model_id: modelId })
    if (res.data) {
      chats.value.unshift(res.data)
      selectChat(res.data.id)
    }
  } catch {}
}

async function selectChat(chatId) {
  currentChatId.value = chatId
  // 根据当前会话的关联数据恢复agent和model选择
  const chat = chats.value.find(c => c.id === chatId)
  // 恢复agent
  if (chat?.agent_id && canSwitchAgent.value) {
    const agent = availableAgents.value.find(a => a.id === chat.agent_id)
    selectedAgent.value = agent || availableAgents.value.find(a => a.is_default) || null
    fetchAgentMemoryCount(selectedAgent.value?.id)
  } else if (canSwitchAgent.value) {
    const defaultAgent = availableAgents.value.find(a => a.is_default)
    selectedAgent.value = defaultAgent || null
    fetchAgentMemoryCount(defaultAgent?.id)
  }
  // 恢复model
  if (chat?.model_id && canSwitchModel.value) {
    const model = activeModels.value.find(m => m.id === chat.model_id)
    selectedModel.value = model || null
  } else {
    selectedModel.value = null
  }
  try {
    const res = await api.ai.getMessages(chatId)
    const msgs = (res.data || []).filter(m => !isErrorPlaceholderMsg(m))
    messages.value = msgs.map(m => {
      const base = { ...m, _dismissed: false, _tokens: m.tokens_used || 0, _prompt_tokens: m.prompt_tokens || 0, _completion_tokens: m.completion_tokens || 0, _elapsed: m.elapsed || 0, cache_creation_tokens: m.cache_creation_tokens || 0, cache_read_tokens: m.cache_read_tokens || 0 }
      // 恢复工具卡片状态
      if (m._metadata) {
        const meta = m._metadata
        if (meta._type === 'tool') {
          base._type = 'tool'
          base.tool_data = meta.tool_data
        } else if (meta._type === 'select_options') {
        base._type = 'select_options'
        base._select_mode = meta._select_mode
        base._scripts = meta.scripts || []
        base._selected = []
        base._action_type = meta.action_type || ''
        base._params_checked = false
        base._param_values = {}
        base._all_checked = {}
        base._selectedScripts = []
        base._missing_required_params = []
      } else if (meta._type === 'smart_query') {
        base._type = 'smart_query'
        base._action_type = meta.action_type || 'query'
        base._scripts = meta.scripts || []
        base._selected = meta.selected || []
        base._selectedScripts = meta.scripts || []
        base._file_info = meta.file_info || null
      } else if (meta._type === 'lookup') {
        base._type = 'lookup'
        base.tool_data = meta.tool_data || {}
        base._done = meta._done || false
        base._failed = meta._failed || false
        if (meta._error_msg) base._error_msg = meta._error_msg
      } else if (meta._type === 'ticket') {
        base._type = 'ticket'
        base._done = true
        base.tool_data = meta.tool_data || {}
        base.content = m.content || meta.tool_data?.confirm_message || ''
      } else if (meta._type === 'generated_file') {
        base._type = 'generated_file'
        base._done = true
        base._file_data = meta.file_data || {}
        base._download_url = meta._download_url || ''
      }
      // 恢复思考内容
      if (meta._thinking) {
        base._thinking = meta._thinking
        base._thinking_done = meta._thinking_done || false
        base._show_thinking = true
        base._thinking_collapsed = true
      }
      // 恢复监督者给出的后续操作建议
      if (meta.follow_up_suggestions && meta.follow_up_suggestions.length > 0) {
        base._follow_up_suggestions = meta.follow_up_suggestions
      }
        // 恢复执行状态
        if (meta._executing) base._executing = true
        if (meta._done) base._done = true
        if (meta._failed) base._failed = true
        if (meta._ignored) base._ignored = true
        if (meta._progress != null) base._progress = meta._progress
        if (meta._status_text) base._status_text = meta._status_text
        if (meta._download_url) base._download_url = meta._download_url
        if (meta._error_msg) base._error_msg = meta._error_msg
        if (meta._ai_suggestion) base._ai_suggestion = meta._ai_suggestion
      }
      return base
    })
    await nextTick()
    scrollToBottom()

    // 检测是否有未完成的流式响应，如有则恢复接收
    await checkAndResumeStream(chatId)
  } catch {}
}

async function checkAndResumeStream(chatId) {
  try {
    const status = await api.ai.getStreamStatus(chatId)
    if (!status.active) {
      // 流刚完成（5秒内），但消息可能还没加载到列表中，重新拉取
      if (status.status === 'done' && status.content) {
        // 检查最后一条消息是否已包含此内容
        const lastMsg = messages.value[messages.value.length - 1]
        if (!lastMsg || lastMsg.role !== 'assistant' || lastMsg.content !== status.content) {
          await refreshMessages(chatId)
        }
      }
      return
    }

    // 有活跃流，移除最后一条可能的临时AI消息（避免重复），然后恢复流式接收
    const lastMsg = messages.value[messages.value.length - 1]
    if (lastMsg && lastMsg.role === 'assistant' && lastMsg._streaming) {
      messages.value.pop()
    }

    // 创建流式消息占位，预填已有内容
    const streamMsg = reactive({
      id: Date.now(),
      _temp: true,
      role: 'assistant',
      content: status.content || '',
      _streaming: true,
      _thinking: status.thinking || '',
      _thinking_done: false,
      _show_thinking: !!(status.thinking),
      _thinking_collapsed: false,
      _tokens: 0,
      _prompt_tokens: 0,
      _completion_tokens: 0,
      cache_creation_tokens: 0,
      cache_read_tokens: 0,
      _elapsed: 0,
    })
    messages.value.push(streamMsg)
    loading.value = true
    await nextTick()
    scrollToBottom()

    // 通过resume-stream接口继续接收增量内容
    const url = api.ai.resumeStreamUrl(chatId)
    const token = localStorage.getItem('token')
    const response = await fetch(url, {
      method: 'GET',
      headers: {
        'Authorization': `Bearer ${token}`,
        'Accept': 'text/event-stream',
      },
    })

    if (!response.ok || !response.body) {
      streamMsg._streaming = false
      loading.value = false
      await refreshMessages(chatId)
      return
    }

    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''

      for (const line of lines) {
        if (!line.startsWith('data: ')) continue
        const dataStr = line.slice(6).trim()
        if (!dataStr) continue
        try {
          const event = JSON.parse(dataStr)
          if (event.type === 'thinking') {
            streamMsg._thinking += event.content
            streamMsg._show_thinking = true
          } else if (event.type === 'content') {
            streamMsg.content += event.content
          } else if (event.type === 'supervision') {
            // 对话级监督者复核状态
            if (event.status === 'reviewing') {
              streamMsg._supervision = '监督者复核中…'
              streamMsg._supervision_flagged = false
            } else if (event.status === 'retry') {
              // 监督者要求重新生成：清空已流式输出的内容，等待新回复
              streamMsg.content = ''
              streamMsg._thinking = ''
              streamMsg._supervision = '监督者要求重新生成：' + (event.content || '')
              streamMsg._supervision_flagged = false
            } else if (event.status === 'approved') {
              streamMsg._supervision = '✓ 监督者复核通过'
              streamMsg._supervision_flagged = false
              streamMsg._follow_up_suggestions = Array.isArray(event.suggestions) ? event.suggestions : []
            } else if (event.status === 'flagged') {
              streamMsg._supervision = event.content || '⚠️ 监督者标记本回复需人工复核'
              streamMsg._supervision_flagged = true
            }
          } else if (event.type === 'done') {
            streamMsg._streaming = false
            streamMsg._thinking_done = true
            if (event.message_id) {
              streamMsg.id = event.message_id
              streamMsg._temp = false
            }
            streamMsg._model = event.model || streamMsg._model
          } else if (event.type === 'truncated') {
            // 输出因max_tokens上限被截断，追加提示
            streamMsg.content += (streamMsg.content ? '\n\n' : '') + `*${event.content || 'AI输出因token上限被截断'}*`
          } else if (event.type === 'error') {
            // 错误不以消息气泡展示（影响体验，临时气泡删除/重试会报"资源不存在"）：
            // 保留已流式输出的有效内容；无内容则移除占位气泡；错误统一用Toast提示
            streamMsg._streaming = false
            const errText = event.content || 'AI服务调用失败'
            if (!streamMsg.content.trim()) {
              const idx = messages.value.findIndex(m => m.id === streamMsg.id)
              if (idx > -1) messages.value.splice(idx, 1)
            } else {
              streamMsg._no_retry = true
            }
            ElMessage.error(errText)
          } else if (event.type === 'idle') {
            // 无活跃流，移除占位消息
            const idx = messages.value.findIndex(m => m.id === streamMsg.id)
            if (idx > -1) messages.value.splice(idx, 1)
          }
        } catch {}
      }
      await nextTick()
      scrollToBottom()
    }

    // 处理buffer剩余数据
    if (buffer.trim()) {
      const lines = buffer.split('\n')
      for (const line of lines) {
        if (!line.startsWith('data: ')) continue
        const dataStr = line.slice(6).trim()
        if (!dataStr) continue
        try {
          const event = JSON.parse(dataStr)
          if (event.type === 'content') {
            streamMsg.content += event.content
          } else if (event.type === 'done') {
            streamMsg._streaming = false
            if (event.message_id) {
              streamMsg.id = event.message_id
              streamMsg._temp = false
            }
            streamMsg._model = event.model || streamMsg._model
          }
        } catch {}
      }
    }

    // 恢复完成后重新拉取消息列表，确保数据一致
    await refreshMessages(chatId)
  } catch {
    loading.value = false
  } finally {
    loading.value = false
  }
}

async function refreshMessages(chatId) {
  try {
    const res = await api.ai.getMessages(chatId)
    const msgs = (res.data || []).filter(m => !isErrorPlaceholderMsg(m))
    messages.value = msgs.map(m => {
      const base = { ...m, _dismissed: false, _tokens: m.tokens_used || 0, _prompt_tokens: m.prompt_tokens || 0, _completion_tokens: m.completion_tokens || 0, _elapsed: m.elapsed || 0, cache_creation_tokens: m.cache_creation_tokens || 0, cache_read_tokens: m.cache_read_tokens || 0 }
      if (m._metadata) {
        const meta = m._metadata
        if (meta._thinking) {
          base._thinking = meta._thinking
          base._thinking_done = meta._thinking_done || false
          base._show_thinking = true
          base._thinking_collapsed = true
        }
        if (meta.follow_up_suggestions && meta.follow_up_suggestions.length > 0) {
          base._follow_up_suggestions = meta.follow_up_suggestions
        }
      }
      return base
    })
    await nextTick()
    scrollToBottom()
  } catch {}
}

async function deleteChat(chatId) {
  try {
    await ElMessageBox.confirm(
      '删除对话后，消息记录将不再显示，但管理员可在后台恢复。确定要删除吗？',
      '删除确认',
      { confirmButtonText: '删除', cancelButtonText: '取消', type: 'warning' }
    )
    await api.ai.deleteChat(chatId)
    chats.value = chats.value.filter(c => c.id !== chatId)
    if (currentChatId.value === chatId) {
      currentChatId.value = null
      messages.value = []
    }
  } catch {}
}

async function softDeleteMessage(msg) {
  try {
    await ElMessageBox.confirm(
      '确定要删除此消息吗？',
      '删除确认',
      { confirmButtonText: '删除', cancelButtonText: '取消', type: 'warning' }
    )
    await api.ai.deleteMessage(currentChatId.value, msg.id)
    messages.value = messages.value.filter(m => m.id !== msg.id)
    ElMessage.success('已删除')
  } catch {}
}

async function hardDeleteMessage(msg) {
  try {
    await ElMessageBox.confirm(
      '永久删除后将无法恢复，确定要永久删除此消息吗？',
      '永久删除确认',
      { confirmButtonText: '永久删除', cancelButtonText: '取消', type: 'error' }
    )
    await api.ai.hardDeleteMessage(currentChatId.value, msg.id)
    messages.value = messages.value.filter(m => m.id !== msg.id)
    ElMessage.success('已永久删除')
  } catch {}
}

function handleMsgDelete(cmd, msg) {
  if (cmd === 'soft') {
    softDeleteMessage(msg)
  } else if (cmd === 'hard') {
    hardDeleteMessage(msg)
  }
}

function handleDeleteCommand(cmd, chatId) {
  if (cmd === 'soft') {
    deleteChat(chatId)
  } else if (cmd === 'hard') {
    hardDeleteChat(chatId)
  }
}

async function hardDeleteChat(chatId) {
  try {
    await ElMessageBox.confirm(
      '此操作将永久删除该对话及其所有消息记录，不可恢复！确定要永久删除吗？',
      '永久删除确认',
      { confirmButtonText: '永久删除', cancelButtonText: '取消', type: 'error' }
    )
    await api.ai.hardDeleteChat(chatId)
    chats.value = chats.value.filter(c => c.id !== chatId)
    if (currentChatId.value === chatId) {
      currentChatId.value = null
      messages.value = []
    }
  } catch {}
}

async function clearCurrentChat() {
  if (!currentChatId.value) return
  try {
    let hard = false
    if (isAdmin.value) {
      try {
        await ElMessageBox.confirm(
          '确定要清空当前对话的所有消息吗？',
          '清空对话',
          {
            distinguishCancelAndClose: true,
            confirmButtonText: '彻底删除',
            cancelButtonText: '软删除',
            type: 'warning',
          }
        )
        // 点击"彻底删除"
        hard = true
      } catch (action) {
        if (action === 'cancel') {
          // 点击"软删除"
          hard = false
        } else {
          // 点击关闭按钮，取消操作
          return
        }
      }
    } else {
      await ElMessageBox.confirm(
        '确定要清空当前对话的所有消息吗？清空后消息将不再显示。',
        '清空对话',
        { confirmButtonText: '清空', cancelButtonText: '取消', type: 'warning' }
      )
    }
    await api.ai.clearChatMessages(currentChatId.value, { hard })
    messages.value = []
    ElMessage.success('已清空对话')
  } catch {}
}

// 复制消息内容（含降级方案，兼容http非安全上下文）
function copyMessageContent(msg) {
  const text = msg.content || ''
  if (!text) return
  const fallbackCopy = () => {
    try {
      const textarea = document.createElement('textarea')
      textarea.value = text
      textarea.style.position = 'fixed'
      textarea.style.opacity = '0'
      document.body.appendChild(textarea)
      textarea.select()
      document.execCommand('copy')
      document.body.removeChild(textarea)
      ElMessage.success('内容已复制')
    } catch {
      ElMessage.error('复制失败，请手动复制')
    }
  }
  if (navigator.clipboard && window.isSecureContext) {
    navigator.clipboard.writeText(text).then(() => {
      ElMessage.success('内容已复制')
    }).catch(fallbackCopy)
  } else {
    fallbackCopy()
  }
}

// 重新发送用户消息：不生成新消息记录，仅复用原消息重新触发AI处理
async function resendUserMessage(msg) {
  if (msg.role !== 'user' || loading.value || msg._resending) return
  if (!currentChatId.value || !msg.id) return
  msg._resending = true
  loading.value = true
  try {
    const modelConfig = selectedModel.value || activeModels.value[0] || null
    const useStreaming = modelConfig ? modelConfig.enable_streaming !== false : true
    const agentId = msg.agent_id || selectedAgent.value?.id || null
    if (useStreaming) {
      await sendStreamMessage(msg.content, null, agentId, { resendMessageId: msg.id })
    } else {
      const res = await api.ai.sendMessage(currentChatId.value, { content: msg.content, agent_id: agentId, resend_message_id: msg.id })
      if (res.data?.assistant_message) {
        messages.value.push(res.data.assistant_message)
      }
      if (res.data?.tool_results && res.data.tool_results.length > 0) {
        await handleToolResults(res.data.tool_results)
      }
    }
    await nextTick()
    scrollToBottom()
  } catch {
    ElMessage.error('重新发送失败')
  } finally {
    msg._resending = false
    loading.value = false
  }
}

async function retryAiMessage(msg) {
  if (!currentChatId.value || loading.value) return
  try {
    msg._retrying = true
    const res = await api.ai.retryMessage(currentChatId.value, msg.id)
    if (res.data?.user_content) {
      // 不删除任何消息，复用原用户消息重新触发AI处理（不新建用户消息）
      loading.value = true
      // 使用原消息的agent_id，确保关联正确
      const retryAgentId = res.data.agent_id || msg.agent_id || selectedAgent.value?.id || null
      const retryMsgId = res.data.user_message_id || null
      try {
        // 根据模型配置决定是否使用流式输出
        const modelConfig = activeModels.value[0] || null
        const useStreaming = modelConfig ? modelConfig.enable_streaming !== false : true
        if (useStreaming) {
          await sendStreamMessage(res.data.user_content, null, retryAgentId, { resendMessageId: retryMsgId })
        } else {
          const sendRes = await api.ai.sendMessage(currentChatId.value, { content: res.data.user_content, agent_id: retryAgentId, resend_message_id: retryMsgId })
          if (sendRes.data?.assistant_message) {
            messages.value.push(sendRes.data.assistant_message)
          }
          if (sendRes.data?.tool_results && sendRes.data.tool_results.length > 0) {
            await handleToolResults(sendRes.data.tool_results)
          }
        }
        await nextTick()
        scrollToBottom()
      } catch {
        ElMessage.error('重新回答失败')
      } finally {
        loading.value = false
      }
    }
  } catch {
    ElMessage.error('重试失败')
  } finally {
    msg._retrying = false
  }
}

async function fetchUploadFormats() {
  try {
    const res = await api.system.getUploadFormats()
    const exts = res?.data?.ai
    if (Array.isArray(exts) && exts.length) {
      aiUploadExts.value = exts
    }
  } catch {}
}

// 是否为表格类附件（兼容旧数据：无 file_kind 但有 columns 视为表格）
function isTableFile(fileInfo) {
  if (!fileInfo) return false
  if (fileInfo.file_kind) return fileInfo.file_kind === 'table'
  return Array.isArray(fileInfo.columns)
}

function fileIconClass(fileInfo) {
  const kind = fileInfo?.file_kind
  if (kind === 'pdf') return 'fas fa-file-pdf file-icon'
  if (kind === 'document') return 'fas fa-file-word file-icon'
  if (kind === 'image') return 'fas fa-file-image file-icon'
  if (kind === 'archive') return 'fas fa-file-archive file-icon'
  if (kind === 'text') return 'fas fa-file-alt file-icon'
  if (kind === 'table') return 'fas fa-file-excel file-icon'
  return 'fas fa-file file-icon'
}

function formatFileSize(size) {
  if (size == null) return ''
  if (size < 1024) return `${size} B`
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`
  return `${(size / 1024 / 1024).toFixed(1)} MB`
}

const pendingUploadKeys = new Set()

async function handleFileUpload(file) {
  if (!currentChatId.value) {
    await createNewChat()
    if (!currentChatId.value) return false
  }
  // 同名同大小文件不重复添加（含本次批量选择中正在上传的文件）
  const fileKey = `${file.name}__${file.size}`
  const dup = pendingUploadKeys.has(fileKey) ||
    uploadedFiles.value.some(f => f.filename === file.name && f.file_size === file.size)
  if (dup) {
    ElMessage.warning(`文件 ${file.name} 已添加`)
    return false
  }
  pendingUploadKeys.add(fileKey)
  try {
    const formData = new FormData()
    formData.append('file', file)
    const res = await api.ai.uploadFile(formData)
    if (res.data) {
      uploadedFiles.value.push(res.data)
      if (isTableFile(res.data)) {
        ElMessage.success(`${res.data.filename} 解析成功：${res.data.row_count} 行，${(res.data.columns || []).length} 列`)
      } else {
        ElMessage.success(`${res.data.filename} 上传成功`)
      }
    }
  } catch (e) {
    ElMessage.error('文件上传失败: ' + (e.message || '未知错误'))
  } finally {
    pendingUploadKeys.delete(fileKey)
  }
  return false // prevent default upload
}

function removeUploadedFile(idx) {
  uploadedFiles.value.splice(idx, 1)
}

// 判断用户消息是否包含查询意图
function isQueryIntent(text) {
  if (!text) return true // 仅上传文件也视为查询意图
  const queryKeywords = ['查询', '查', '匹配', '比对', '查询任务', '执行查询', '查一下', '帮我查', '查数据']
  const lowerText = text.toLowerCase()
  return queryKeywords.some(kw => lowerText.includes(kw))
}

// 尝试智能匹配查询选项并执行
async function trySmartMatchQuery(fileInfo, text) {
  try {
    const matchRes = await api.query.smartMatch(fileInfo.filename)
    const matchedIds = matchRes.matched_script_ids || []
    const matchedScripts = matchRes.matched_scripts || []

    if (matchedIds.length === 0) {
      return false // 未匹配到，走AI对话流程
    }

    const defaultParamColumn = matchRes.default_param_column || []

    // 先通过API在数据库中创建消息记录，获取真实ID
    const scriptNames = matchedScripts.map(s => s.name).join('、')
    const cardContent = `智能匹配到 ${matchedScripts.length} 个查询选项：${scriptNames}`
    let cardMsgId = Date.now()
    try {
      const createRes = await api.ai.createMessage(currentChatId.value, { content: cardContent })
      cardMsgId = createRes.data?.id || cardMsgId
    } catch {}

    // 创建智能匹配查询卡片（不需要用户确认，自动执行）
    const cardMsg = {
      id: cardMsgId,
      role: 'assistant',
      content: cardContent,
      _type: 'smart_query', // 智能匹配查询卡片类型
      _action_type: 'query',
      _scripts: matchedScripts.map(s => ({
        ...s,
        params: [],
        query_fields: s.query_fields || [],
      })),
      _selected: matchedIds,
      _selectedScripts: matchedScripts.map(s => ({
        ...s,
        params: [],
        query_fields: s.query_fields || [],
      })),
      _select_message: `智能匹配到 ${matchedScripts.length} 个查询选项`,
      _executing: false,
      _done: false,
      _failed: false,
      _ignored: false,
      _progress: 0,
      _status_text: '',
      _error_msg: '',
      _download_url: '',
      _file_info: fileInfo,
    }
    messages.value.push(cardMsg)
    await nextTick()
    scrollToBottom()

    // 自动执行查询任务
    await smartMatchDirectExecute(cardMsg, fileInfo, defaultParamColumn)

    return true
  } catch (e) {
    console.error('智能匹配失败:', e)
    return false
  }
}

// 智能匹配自动执行查询
async function smartMatchDirectExecute(cardMsg, fileInfo, defaultParamColumn) {
  // 设置卡片为执行中
  cardMsg._executing = true
  cardMsg._progress = 5
  cardMsg._status_text = '正在智能匹配参数列和主键...'
  cardMsg._done = false
  cardMsg._failed = false

  await nextTick()
  scrollToBottom()

  try {
    // 智能匹配参数列
    let paramColumn = ''
    let primaryKey = ''
    const columns = fileInfo.columns || []

    // 1. 优先使用脚本配置的primary_key/param_column
    const selectedScripts = cardMsg._selectedScripts || []
    for (const s of selectedScripts) {
      if (s.primary_key) {
        primaryKey = s.primary_key
        // 如果Excel中有对应列，也设置为参数列
        if (columns.includes(s.primary_key)) {
          paramColumn = s.primary_key
        }
      }
      if (!paramColumn && s.param_column && columns.includes(s.param_column)) {
        paramColumn = s.param_column
      }
    }

    // 2. 使用smart-match返回的default_param_column
    if (!paramColumn && defaultParamColumn.length > 0) {
      for (const kw of defaultParamColumn) {
        const found = columns.find(c => c.includes(kw))
        if (found) {
          paramColumn = found
          break
        }
      }
    }

    // 3. 使用第一列
    if (!paramColumn && columns.length > 0) {
      paramColumn = columns[0]
    }

    if (!paramColumn) {
      throw new Error('无法自动匹配参数列，请手动执行查询任务')
    }

    cardMsg._status_text = `参数列：${paramColumn}${primaryKey ? '，主键：' + primaryKey : ''}，正在执行查询...`
    cardMsg._progress = 10
    await nextTick()

    // 决定是否新建工作表
    const newSheet = selectedScripts.some(s => s.new_sheet === false) ? 'false' : 'true'

    // 构建FormData执行查询
    const formData = new FormData()
    formData.append('script_ids', JSON.stringify(cardMsg._selected))
    // 使用已上传到服务器的文件路径
    if (fileInfo.file_path) {
      formData.append('file_path', fileInfo.file_path)
    }
    formData.append('param_column', paramColumn)
    formData.append('new_sheet', newSheet)
    // 设置主键
    if (primaryKey) {
      formData.append('primary_key', primaryKey)
    }

    const res = await api.query.execute(formData)
    const taskId = res.task_id || res.data?.task_id
    if (!taskId) {
      throw new Error('未获取到任务ID')
    }

    await pollQueryTaskStatus(taskId, cardMsg)
  } catch (e) {
    cardMsg._executing = false
    cardMsg._failed = true
    cardMsg._error_msg = e.message || '智能匹配执行失败'
    cardMsg._status_text = '执行失败'
    saveMessageState(cardMsg)
    await nextTick()
    scrollToBottom()
  }
}

// 处理插话/排队命令
function handleInterruptCommand(command) {
  const text = inputText.value.trim()
  if (!text) return
  
  if (command === 'interrupt') {
    // 插话发送：立即停止AI，采纳新指令后继续
    sendInterruptMessage(text)
  } else if (command === 'queue') {
    // 排队发送：保存到排队队列
    queuedMessage.value = { content: text, timestamp: Date.now() }
    inputText.value = ''
    ElMessage.info('消息已排队，当前任务完成后自动发送')
  }
}

// 取消排队消息
function cancelQueuedMessage() {
  queuedMessage.value = null
  isEditingQueue.value = false
  ElMessage.info('已取消排队消息')
}

// 编辑排队消息
function startEditQueue() {
  queueEditText.value = queuedMessage.value?.content || ''
  isEditingQueue.value = true
  nextTick(() => {
    queueEditInput.value?.focus()
  })
}

function cancelEditQueue() {
  isEditingQueue.value = false
  queueEditText.value = ''
}

function saveEditQueue() {
  const newText = queueEditText.value.trim()
  if (!newText) {
    ElMessage.warning('消息内容不能为空')
    return
  }
  queuedMessage.value = { ...queuedMessage.value, content: newText }
  isEditingQueue.value = false
  queueEditText.value = ''
  ElMessage.success('排队消息已更新')
}

// 插话发送：立即停止AI，采纳新指令后继续执行
async function sendInterruptMessage(text) {
  if (!currentChatId.value || !text) return
  
  // 先保存输入框内容（后端需要）
  inputText.value = ''
  
  // 添加用户消息到界面（带插话标记）
  const userMsg = {
    id: Date.now(),
    role: 'user',
    content: text,
    _is_interrupt: true,
  }
  messages.value.push(userMsg)
  await nextTick()
  scrollToBottom()

  // 发送插话指令到后端：停止当前流 + 保存新指令
  try {
    const token = localStorage.getItem('token')
    const url = api.ai.sendInterruptMessage(currentChatId.value)
    const response = await fetch(url, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': token ? `Bearer ${token}` : '',
      },
      body: JSON.stringify({ 
        content: text,
        mode: 'stop_and_adopt',
      }),
    })
    const result = await response.json()
    if (result.success) {
      ElMessage.success('插话指令已发送，AI将立即停止并采纳')
      // 等待当前流完全停止，然后用新指令重新发起请求
      // loading 会在流停止后变为 false（在 finally 块中）
      // 监听 loading 变化，一旦变为 false 就重新发送
      const waitForIdle = () => {
        return new Promise((resolve) => {
          const check = () => {
            if (!loading.value) {
              resolve()
            } else {
              setTimeout(check, 200)
            }
          }
          check()
        })
      }
      await waitForIdle()
      // AI 已停止，现在用新指令重新发送
      // 先把新指令放到输入框，然后调用 sendMessage
      inputText.value = text
      // 从消息列表中移除刚才添加的用户消息（sendMessage 会重新添加）
      const idx = messages.value.indexOf(userMsg)
      if (idx > -1) messages.value.splice(idx, 1)
      await nextTick()
      sendMessage()
    } else {
      ElMessage.error(result.message || '发送失败')
    }
  } catch (e) {
    ElMessage.error('发送失败: ' + e.message)
  }
}

async function sendMessage() {
  const text = inputText.value.trim()
  if (!text && !uploadedFiles.value.length) return
  
  // 如果正在loading，将消息保存到排队队列
  if (loading.value) {
    queuedMessage.value = { content: text, timestamp: Date.now() }
    inputText.value = ''
    ElMessage.info('消息已排队，当前任务完成后自动发送')
    return
  }

  if (!currentChatId.value) {
    await createNewChat()
    if (!currentChatId.value) return
  }

  // Build message content with file info if uploaded
  let content = text
  if (uploadedFiles.value.length) {
    const fileDescs = uploadedFiles.value.map((fileInfo) => {
      const baseDesc = `用户上传了文件 "${fileInfo.filename}"（${fileInfo.file_type_label || '文件'}，${formatFileSize(fileInfo.file_size) || '大小未知'}），文件路径：${fileInfo.file_path || '无'}`
      if (isTableFile(fileInfo)) {
        return `${baseDesc}，${fileInfo.row_count} 行，${(fileInfo.columns || []).length} 列，列名：${(fileInfo.columns || []).join(', ')}。如需执行查询任务，请把该 file_path 传给 request_query 的 file_path 参数`
      }
      return `${baseDesc}。该文件不是表格，请调用 parse_uploaded_file 工具读取文件内容，再按用户需求处理`
    })
    content = [content, ...fileDescs.map(d => `[${d}]`)].filter(Boolean).join('\n\n')
  }

  const currentModelId = selectedModel.value?.id || null
  const currentModel = selectedModel.value
  const currentAgentId = selectedAgent.value?.id || null
  inputText.value = ''
  loading.value = true
  emitPetEvent('chat_start')

  // 根据模型配置决定是否使用流式响应
  const modelConfig = currentModel || activeModels.value[0] || null
  const useStreaming = modelConfig ? modelConfig.enable_streaming !== false : true
  console.log('[Chat] 发送消息, useStreaming:', useStreaming, 'chatId:', currentChatId.value, 'modelConfig:', modelConfig?.name)

  // Optimistic add user message
  const userMsg = { id: Date.now(), role: 'user', content: content, _temp: true }
  messages.value.push(userMsg)

  // Show file as separate bubble
  const currentUploadedFiles = uploadedFiles.value.map(f => ({ ...f }))
  currentUploadedFiles.forEach((fileData, idx) => {
    messages.value.push({
      id: Date.now() + 1 + idx,
      role: 'user',
      content: '',
      _type: 'file',
      _dismissed: false,
      _file_data: fileData,
    })
  })

  // 清除上传文件状态
  uploadedFiles.value = []

  await nextTick()
  scrollToBottom()

  // 智能匹配：仅单个表格附件且消息包含查询意图时，尝试智能匹配查询选项
  const soleTableFile = currentUploadedFiles.length === 1 && isTableFile(currentUploadedFiles[0])
    ? currentUploadedFiles[0]
    : null
  if (soleTableFile && isQueryIntent(text)) {
    const smartMatchResult = await trySmartMatchQuery(soleTableFile, text)
    if (smartMatchResult) {
      loading.value = false
      emitPetEvent('chat_end', { ok: true })
      return
    }
    // 智能匹配失败，继续走AI对话流程
  }

  // 不清除选中的模型，让用户可以连续使用同一模型
  // 切换对话时会自动清除

  try {
    if (useStreaming) {
      // 流式响应
      await sendStreamMessage(content, currentModelId, currentAgentId, {
        onUserMessageId: (id) => { if (id) { userMsg.id = id; userMsg._temp = false } }
      })
    } else {
      // 普通响应
      const res = await api.ai.sendMessage(currentChatId.value, { content: content, ai_config_id: currentModelId, agent_id: currentAgentId })
      if (res.data?.error) ElMessage.error(res.data.error)

      // 同步真实用户消息ID（用于重新发送时复用原消息）
      if (res.data?.user_message?.id) { userMsg.id = res.data.user_message.id; userMsg._temp = false }

      // Add AI text reply
      if (res.data?.assistant_message) {
        messages.value.push(res.data.assistant_message)
      }

      // Handle tool call results
      if (res.data?.tool_results && res.data.tool_results.length > 0) {
        await handleToolResults(res.data.tool_results)
      }
    }

    await nextTick()
    scrollToBottom()

    api.ai.trackBehavior({ action: 'chat', target_type: 'ai_chat', target_id: currentChatId.value, agent_id: selectedAgent.value?.id }).catch(() => {})
  } catch (e) {
    ElMessage.error('发送失败')
  } finally {
    loading.value = false
    emitPetEvent('chat_end', { ok: true })
    uploadedFiles.value = []
    // 任务完成后，自动发送排队消息
    if (queuedMessage.value) {
      const queued = queuedMessage.value
      queuedMessage.value = null
      inputText.value = queued.content
      await nextTick()
      sendMessage()
    }
  }
}

function quickAsk(text) {
  inputText.value = text
  sendMessage()
}

// 处理工具调用结果（普通和流式共用）
async function handleToolResults(toolResults) {
  if (!toolResults || toolResults.length === 0) return
  // 幂等守卫：按 tool_call_id 去重，避免同一工具调用被重复处理（如系统任务自动执行被重复触发）
  toolResults = toolResults.filter(tr => {
    const tid = tr && tr.tool_call_id
    if (!tid) return true
    if (processedToolCallIds.has(tid)) {
      console.warn(`跳过已处理的工具调用: ${tr.name}(${tid})`)
      return false
    }
    processedToolCallIds.add(tid)
    if (processedToolCallIds.size > 500) processedToolCallIds.clear()
    return true
  })
  if (toolResults.length === 0) return
  // 预检：如果同一轮 AI 已明确调用 request_* 确定了具体任务，
  // 则跳过对应的 select_options 卡片，避免任务已确定还让用户重复选择
  const requestActionTypes = new Set()
  for (const tr of toolResults) {
    const r = tr.result
    if (r && r.action_type && !r.error && ['export', 'query', 'system_task', 'lookup', 'profit_share'].includes(r.action_type)) {
      requestActionTypes.add(r.action_type)
    }
  }
  // 已确定具体任务时，收起之前轮次遗留的同类选择卡片，避免任务都开始执行了还挂着「让用户选择」的框
  if (requestActionTypes.size > 0) {
    for (const m of messages.value) {
      if (m._type === 'select_options' && !m._dismissed && requestActionTypes.has(m._action_type)
          && (!m._selected || m._selected.length === 0)) {
        m._dismissed = true
        saveMessageState(m)
      }
    }
  }
  for (const tr of toolResults) {
    const result = tr.result
    // AI 生成文件/图片：渲染可下载卡片
    if (result && result.action_type === 'file' && result.download_url) {
      const fileMsg = {
        id: tr.message_id || Date.now() + Math.random(),
        role: 'assistant',
        content: result.message || '',
        _type: 'generated_file',
        _download_url: result.download_url,
        _file_data: {
          filename: result.filename,
          file_size: result.file_size,
          file_kind: result.file_kind,
          file_type_label: result.file_type_label,
          preview_url: result.preview_url || '',
        },
      }
      messages.value.push(fileMsg)
      saveMessageState(fileMsg)
      continue
    }
    // 工单创建：成功显示已创建卡片，失败/缺失参数由AI自然语言询问用户（不创建卡片）
    if (result && result.action_type === 'create_ticket') {
      if (result.error || !result.ticket_id) {
        // 缺失参数或创建失败：结果返回给AI，由AI根据ask_user向用户询问，不创建卡片
        continue
      }
      // 工单创建成功：显示已创建卡片
      const ticketMsg = {
        id: tr.message_id || Date.now() + Math.random(),
        role: 'assistant',
        content: result.confirm_message || `工单已创建：${result.ticket_no}`,
        _type: 'ticket',
        _done: true,
        tool_data: result,
      }
      messages.value.push(ticketMsg)
      saveMessageState(ticketMsg)
      continue
    }
    if (result && (result.action_type === 'export' || result.action_type === 'query' || result.action_type === 'system_task' || result.action_type === 'lookup' || result.action_type === 'profit_share')) {
      // 系统任务：API自动执行的结果由AI二次回复直接反馈，不创建卡片
      if (result.action_type === 'system_task' && result.auto_executed) {
        continue
      }
      // 系统任务：缺少参数或需要选择数据库时弹出参数对话框；
      // 必填参数齐全且数据库已确定时直接执行，不再弹确认卡片
      if (result.action_type === 'system_task' && !result.error) {
        const params = result.params || []
        const paramsValues = result.params_values || {}
        const databases = result.databases || []
        const databaseId = result.database_id || null
        // 只有必填参数缺失才需要用户补充，可选参数留空不影响执行
        const missingRequired = params
          .filter(p => p.required === true || p.required === 'true')
          .filter(p => {
            const val = paramsValues[p.name]
            return val === undefined || val === null || val === ''
          })
        const needsDbSelection = databases.length > 1 && !databaseId
        if (missingRequired.length > 0 || needsDbSelection) {
          const paramMsg = {
            id: tr.message_id || Date.now() + Math.random(),
            role: 'assistant',
            content: needsDbSelection && missingRequired.length > 0
              ? `匹配到系统任务「${result.task_name}」，需要填写参数并选择数据库连接：`
              : needsDbSelection
                ? `匹配到系统任务「${result.task_name}」，该任务关联多个数据库，请选择执行数据库：`
                : `匹配到系统任务「${result.task_name}」，以下参数需要您提供后才能执行：`,
            _type: 'tool',
            _dismissed: false,
            tool_data: result,
            _selected: [result.task_id],
            _selectedScripts: [{
              id: result.task_id,
              name: result.task_name || '系统任务',
              task_type: result.task_type || 'sql',
              params: params,
            }],
            _action_type: 'system_task',
            _param_values: paramsValues,
            _params_checked: false,
            _databases: databases,
            _database_id: databaseId,
          }
          messages.value.push(paramMsg)
          await nextTick()
          openSystemTaskParamDialog(paramMsg)
          continue
        }
        // 任务已明确、必填参数齐全：直接执行
        const autoMsg = {
          id: tr.message_id || Date.now() + Math.random(),
          role: 'assistant',
          content: `正在执行系统任务：${result.task_name || '系统任务'}`,
          _type: 'tool',
          _dismissed: false,
          tool_data: result,
          _selected: [result.task_id],
          _selectedScripts: [{
            id: result.task_id,
            name: result.task_name || '系统任务',
            task_type: result.task_type || 'sql',
            params: params,
          }],
          _action_type: 'system_task',
          _param_values: paramsValues,
          _params_checked: true,
          _databases: databases,
          _database_id: databaseId,
        }
        messages.value.push(autoMsg)
        await nextTick()
        saveMessageState(autoMsg)
        doExecuteSystemTask(autoMsg)
        continue
      }
      // 信息查询：只有show_all_fields=true时才创建卡片，否则由AI二次回复自然语言回答
      if (result.action_type === 'lookup') {
        if (result.show_all_fields) {
          const hasError = !!result.error
          messages.value.push({
            id: tr.message_id || Date.now() + Math.random(),
            role: 'assistant',
            content: hasError ? '' : (result.confirm_message || `查询完成：${result.script_name}`),
            _type: 'lookup',
            _done: true,
            _failed: hasError,
            _error_msg: hasError ? result.error : '',
            tool_data: result,
          })
        }
        // show_all_fields=false时不创建卡片，AI二次回复会以自然语言回答用户
        continue
      }
      // 导出/查询/system_task：成功才显示工具卡片，失败显示错误消息
      // 只读任务（导出/查询）已确定且参数/文件齐全：直接执行，不再要求确认
      if (result._auto_execute && !result.error) {
        if (result.action_type === 'export') {
          const autoMsg = {
            id: tr.message_id || Date.now() + Math.random(),
            role: 'assistant',
            content: '',
            _type: 'tool',
            _dismissed: false,
            tool_data: result,
            _executing: false,
          }
          messages.value.push(autoMsg)
          await nextTick()
          confirmExport(autoMsg)
          // confirmExport 内部会同步置为执行中，这里保存执行状态，刷新后不会再次变成待确认
          saveMessageState(autoMsg)
          continue
        }
        if (result.action_type === 'query' && result.file_path && (result.file_columns || []).length > 0) {
          const scriptInfo = {
            id: result.script_id,
            name: result.script_name || '查询任务',
            params: [],
            primary_key: result.primary_key || '',
            param_column: result.param_column || '',
            new_sheet: result.new_sheet !== undefined ? result.new_sheet : true,
            query_fields: result.query_fields || [],
          }
          const fileInfo = {
            file_path: result.file_path,
            filename: result.file_name || '查询数据.xlsx',
            columns: result.file_columns || [],
            row_count: result.file_row_count || 0,
          }
          const cardMsg = {
            id: tr.message_id || Date.now() + Math.random(),
            role: 'assistant',
            content: `正在执行查询：${result.script_name || '查询任务'}`,
            _type: 'smart_query',
            _action_type: 'query',
            _scripts: [scriptInfo],
            _selected: [result.script_id],
            _selectedScripts: [scriptInfo],
            _select_message: '',
            _executing: true,
            _done: false,
            _failed: false,
            _ignored: false,
            _progress: 0,
            _status_text: '正在初始化...',
            _error_msg: '',
            _download_url: '',
            _file_info: fileInfo,
          }
          messages.value.push(cardMsg)
          await nextTick()
          saveMessageState(cardMsg)
          await smartMatchDirectExecute(cardMsg, fileInfo, [result.param_column || result.primary_key].filter(Boolean))
          continue
        }
      }
      // 监督者已自动执行，不创建确认卡片，显示简短结果并自动执行
      if (result._supervisor_auto_executed) {
        const autoMsg = {
          id: tr.message_id || Date.now() + Math.random(),
          role: 'assistant',
          content: `✅ 监督者已评估通过并自动执行：${result.confirm_message || result.task_name || result.script_name || ''}${result._supervisor_feedback ? '\n评估意见：' + result._supervisor_feedback : ''}`,
          _type: 'tool',
          _dismissed: false,
          tool_data: result,
        }
        messages.value.push(autoMsg)
        saveMessageState(autoMsg)
        // 自动执行对应的任务
        if (result.action_type === 'export') {
          confirmExport(autoMsg)
        } else if (result.action_type === 'profit_share') {
          confirmProfitShare(autoMsg)
        } else if (result.action_type === 'query') {
          confirmQuery(autoMsg)
        } else if (result.action_type === 'system_task') {
          confirmSystemTask(autoMsg)
        }
        continue
      }
      if (result.error) {
        messages.value.push({
          id: Date.now() + Math.random(),
          role: 'assistant',
          content: `⚠️ ${result.error}`,
        })
        continue
      }
      // 创建确认卡片
      const toolCard = {
        id: tr.message_id || Date.now() + Math.random(),
        role: 'assistant',
        content: '',
        _type: 'tool',
        _dismissed: false,
        tool_data: result,
      }
      messages.value.push(toolCard)
      saveMessageState(toolCard)
    } else if (result && result._select_mode) {
      const selectItems = result.scripts || result.tasks || []
      const actionType = selectItems.length > 0
        ? (tr.name === 'list_export_options' ? 'export' : tr.name === 'list_system_tasks' ? 'system_task' : tr.name === 'list_lookup_options' ? 'lookup' : 'query')
        : ''
      if (actionType && requestActionTypes.has(actionType)) {
        console.log(`跳过选择卡片: ${tr.name}，同轮已确定${actionType}任务`)
        continue
      }
      if (selectItems.length <= 1) {
        console.log(`跳过选择卡片: ${tr.name}，候选数量为${selectItems.length}`)
        continue
      }
      messages.value.push({
        id: tr.message_id || Date.now() + Math.random(),
        role: 'assistant',
        content: result.message || '',
        _type: 'select_options',
        _select_mode: result._select_mode,
        _scripts: selectItems,
        _action_type: actionType,
        _selected: [],
        _params_checked: false,
        _param_values: {},
        _all_checked: {},
        _selectedScripts: [],
        _missing_required_params: [],
      })
    } else if (result && result.error) {
      messages.value.push({
        id: Date.now() + Math.random(),
        role: 'assistant',
        content: `⚠️ ${result.error}`,
      })
    }
  }
  await nextTick()
  scrollToBottom()
}

// 流式发送消息
async function sendStreamMessage(content, modelId, agentId, options = {}) {
  const { resendMessageId = null, onUserMessageId = null } = options
  emitPetEvent('chat_start')
  let _aborted = false
  // 创建AI助手消息占位
  const streamMsg = reactive({
    id: Date.now(),
    _temp: true,
    role: 'assistant',
    content: '',
    _streaming: true,
    _thinking: '',
    _thinking_done: false,
    _show_thinking: false,
    _tokens: 0,
    _prompt_tokens: 0,
    _completion_tokens: 0,
    _elapsed: 0,
  })
  messages.value.push(streamMsg)
  await nextTick()
  scrollToBottom()

  const payload = { content, ai_config_id: modelId, agent_id: agentId }
  if (resendMessageId) payload.resend_message_id = resendMessageId
  const url = api.ai.sendMessageStream(currentChatId.value, payload)
  const token = localStorage.getItem('token')

  // 创建AbortController
  const controller = new AbortController()
  abortController.value = controller

  try {
    console.log('[SSE] 发起流式请求:', url)
    const response = await fetch(url, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': token ? `Bearer ${token}` : '',
        'Accept': 'text/event-stream',
        'Cache-Control': 'no-cache',
      },
      body: JSON.stringify(payload),
      signal: controller.signal,
    })

    console.log('[SSE] 响应状态:', response.status, response.ok, 'Content-Type:', response.headers.get('content-type'))

    if (!response.ok) {
      console.warn('[SSE] 流式请求失败，状态码:', response.status)
      streamMsg._streaming = false
      // 流式请求失败，回退到普通发送
      const idx = messages.value.findIndex(m => m.id === streamMsg.id)
      if (idx > -1) messages.value.splice(idx, 1)
      try {
        const res = await api.ai.sendMessage(currentChatId.value, { content, ai_config_id: modelId, agent_id: agentId, resend_message_id: resendMessageId })
        if (res.data?.error) ElMessage.error(res.data.error)
        if (res.data?.assistant_message) {
          messages.value.push(res.data.assistant_message)
        }
        if (res.data?.user_message?.id && onUserMessageId) onUserMessageId(res.data.user_message.id)
        if (res.data?.tool_results && res.data.tool_results.length > 0) {
          await handleToolResults(res.data.tool_results)
        }
      } catch {
        ElMessage.error('请求失败，请稍后重试')
      }
      return
    }

    if (!response.body) {
      console.error('[SSE] response.body 为空，不支持ReadableStream')
      streamMsg._streaming = false
      // 回退到普通发送
      const idx = messages.value.findIndex(m => m.id === streamMsg.id)
      if (idx > -1) messages.value.splice(idx, 1)
      try {
        const res = await api.ai.sendMessage(currentChatId.value, { content, ai_config_id: modelId, agent_id: agentId, resend_message_id: resendMessageId })
        if (res.data?.error) ElMessage.error(res.data.error)
        if (res.data?.assistant_message) {
          messages.value.push(res.data.assistant_message)
        }
        if (res.data?.user_message?.id && onUserMessageId) onUserMessageId(res.data.user_message.id)
        if (res.data?.tool_results && res.data.tool_results.length > 0) {
          await handleToolResults(res.data.tool_results)
        }
      } catch {
        ElMessage.error('请求失败，请稍后重试')
      }
      return
    }

    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''
    let chunkCount = 0
    let eventCount = 0

    while (true) {
      const { done, value } = await reader.read()
      if (done) {
        console.log('[SSE] 流结束，共收到', chunkCount, '个数据块')
        break
      }

      chunkCount++
      const decodedChunk = decoder.decode(value, { stream: true })
      if (chunkCount <= 3) {
        console.log('[SSE] 收到数据块 #' + chunkCount + ':', decodedChunk.substring(0, 200))
      }
      buffer += decodedChunk

      // 按双换行分割SSE事件
      const eventBlocks = buffer.split('\n\n')
      buffer = eventBlocks.pop() || ''

      for (const block of eventBlocks) {
        const lines = block.split('\n')
        for (const line of lines) {
          if (!line.startsWith('data: ')) continue
          const dataStr = line.slice(6).trim()
          if (!dataStr) continue

          try {
            const event = JSON.parse(dataStr)

            if (event.type === 'heartbeat') {
              // 心跳事件，确认SSE连接已建立
              console.log('[SSE] 连接已建立（收到心跳）')
            } else if (event.type === 'thinking') {
              streamMsg._thinking += event.content
              streamMsg._show_thinking = true
              eventCount++
            } else if (event.type === 'content') {
              streamMsg.content += event.content
              eventCount++
              if (eventCount <= 5) {
                console.log('[SSE] 收到content事件 #' + eventCount + ', 当前内容长度:', streamMsg.content.length)
              }
            } else if (event.type === 'supervision') {
              // 对话级监督者复核状态
              // 保存复核记录
              if (event.review_record) {
                if (!streamMsg._supervision_records) streamMsg._supervision_records = []
                streamMsg._supervision_records.push(event.review_record)
              }
              if (event.status === 'reviewing') {
                streamMsg._supervision = '监督者复核中…'
                streamMsg._supervision_flagged = false
              } else if (event.status === 'retry') {
                // 监督者要求重新生成：清空已流式输出的内容，等待新回复
                streamMsg.content = ''
                streamMsg._thinking = ''
                streamMsg._supervision = '监督者要求重新生成：' + (event.content || '')
                streamMsg._supervision_flagged = false
              } else if (event.status === 'approved') {
                streamMsg._supervision = '✓ 监督者复核通过'
                streamMsg._supervision_flagged = false
                streamMsg._follow_up_suggestions = Array.isArray(event.suggestions) ? event.suggestions : []
              } else if (event.status === 'flagged') {
                streamMsg._supervision = event.content || '⚠️ 监督者标记本回复需人工复核'
                streamMsg._supervision_flagged = true
              } else if (event.status === 'tool_approved') {
                // 监督者评估工具操作通过，显示评估结果
                ElMessage.success(event.content || '监督者已评估通过，将自动执行')
              } else if (event.status === 'tool_rejected') {
                // 监督者评估工具操作不通过，显示评估意见
                ElMessage.warning(event.content || '监督者评估不通过，请人工确认')
              }
            } else if (event.type === 'tool_results') {
              // 处理工具调用结果（渲染为卡片）
              handleToolResults(event.tool_results)
            } else if (event.type === 'done') {
 streamMsg._streaming = false
 streamMsg._thinking_done = true
 streamMsg.id = event.message_id || streamMsg.id
 if (event.message_id) streamMsg._temp = false
 streamMsg._tokens = event.tokens || 0
 streamMsg._prompt_tokens = event.prompt_tokens || 0
 streamMsg._completion_tokens = event.completion_tokens || 0
 streamMsg.cache_creation_tokens = event.cache_creation_tokens || 0
 streamMsg.cache_read_tokens = event.cache_read_tokens || 0
 streamMsg.headroom_original_tokens = event.headroom_original_tokens || 0
 streamMsg.headroom_saved_tokens = event.headroom_saved_tokens || 0
 streamMsg.headroom_compression_ratio = event.headroom_compression_ratio || 0
 streamMsg._elapsed = event.elapsed || 0
 streamMsg._model = event.model || streamMsg._model
 // 同步真实用户消息ID（用于重新发送时复用原消息）
 if (event.user_message_id && onUserMessageId) onUserMessageId(event.user_message_id)
} else if (event.type === 'truncated') {
              // 输出因max_tokens上限被截断，追加提示
              streamMsg.content += (streamMsg.content ? '\n\n' : '') + `*${event.content || 'AI输出因token上限被截断'}*`
            } else if (event.type === 'error') {
              streamMsg._streaming = false
              streamMsg.content = event.content || 'AI服务调用失败'
              streamMsg._no_retry = true
            } else if (event.type === 'aborted') {
              streamMsg._streaming = false
              if (!streamMsg.content.trim()) {
                streamMsg.content = '任务已被用户手动终止'
                streamMsg._no_retry = true
              } else {
                streamMsg.content += '\n\n*任务已被用户手动终止*'
              }
            }
          } catch (parseErr) {
            console.warn('[SSE] JSON解析失败:', dataStr, parseErr)
          }
        }
      }

      await nextTick()
      scrollToBottom()
    }

    // 处理buffer中剩余的数据
    if (buffer.trim()) {
      const lines = buffer.split('\n')
      for (const line of lines) {
        if (!line.startsWith('data: ')) continue
        const dataStr = line.slice(6).trim()
        if (!dataStr) continue
        try {
          const event = JSON.parse(dataStr)
          if (event.type === 'content') {
            streamMsg.content += event.content
          } else if (event.type === 'done') {
 streamMsg._streaming = false
 streamMsg._thinking_done = true
 streamMsg.id = event.message_id || streamMsg.id
 if (event.message_id) streamMsg._temp = false
 streamMsg._tokens = event.tokens || 0
 streamMsg._prompt_tokens = event.prompt_tokens || 0
 streamMsg._completion_tokens = event.completion_tokens || 0
 streamMsg.cache_creation_tokens = event.cache_creation_tokens || 0
 streamMsg.cache_read_tokens = event.cache_read_tokens || 0
 streamMsg.headroom_original_tokens = event.headroom_original_tokens || 0
 streamMsg.headroom_saved_tokens = event.headroom_saved_tokens || 0
 streamMsg.headroom_compression_ratio = event.headroom_compression_ratio || 0
 streamMsg._elapsed = event.elapsed || 0
 streamMsg._model = event.model || streamMsg._model
 if (event.user_message_id && onUserMessageId) onUserMessageId(event.user_message_id)
} else if (event.type === 'error') {
            streamMsg._streaming = false
            streamMsg.content = event.content || 'AI服务调用失败'
            streamMsg._no_retry = true
          }
        } catch (parseErr) {
          console.warn('[SSE] buffer剩余数据JSON解析失败:', dataStr, parseErr)
        }
      }
    }
  } catch (e) {
    streamMsg._streaming = false
    if (e.name === 'AbortError') {
      _aborted = true
      // 用户主动终止
      if (!streamMsg.content.trim()) {
        streamMsg.content = '任务已被用户手动终止'
        streamMsg._no_retry = true
      } else {
        streamMsg.content += '\n\n*任务已被用户手动终止*'
      }
    } else {
      streamMsg.content += '\n\n[连接中断]'
      streamMsg._no_retry = true
    }
  } finally {
    abortController.value = null
    emitPetEvent('chat_end', { ok: !_aborted })
  }

  // 如果流式消息内容为空且有工具结果，移除空消息（但保留有监督者复核信息的消息）
  if (!streamMsg.content.trim() && !streamMsg._thinking && !streamMsg._supervision) {
    const idx = messages.value.findIndex(m => m.id === streamMsg.id)
    if (idx > -1) messages.value.splice(idx, 1)
  }

  // 流式结束后保存思考内容到后端
  if (streamMsg._thinking || streamMsg._thinking_done) {
    saveMessageState(streamMsg)
  }

  await nextTick()
  scrollToBottom()
}

function handleKeydown(e) {
  // Handle Escape for @mention popup
  if (handleMentionKeydown(e)) return
  // Enter 发送，Shift+Enter 或 Alt+Enter 换行
  if (e.key === 'Enter' && !e.shiftKey && !e.altKey) {
    e.preventDefault()
    sendMessage()
  }
}

function scrollToBottom() {
  nextTick(() => {
    if (messagesRef.value) {
      messagesRef.value.scrollTop = messagesRef.value.scrollHeight
    }
  })
}

// 格式化消息发送时间
function formatMsgTime(ts) {
  if (!ts) return ''
  let d
  if (typeof ts === 'string') {
    // 兼容 ISO 字符串（可能带 +08:00 时区）
    d = new Date(ts)
  } else if (typeof ts === 'number') {
    d = new Date(ts < 1e12 ? ts * 1000 : ts)
  } else {
    return ''
  }
  if (isNaN(d.getTime())) return ''
  const now = new Date()
  const pad = n => String(n).padStart(2, '0')
  const hm = `${pad(d.getHours())}:${pad(d.getMinutes())}`
  const isSameDay = d.getFullYear() === now.getFullYear()
    && d.getMonth() === now.getMonth()
    && d.getDate() === now.getDate()
  if (isSameDay) return hm
  return `${d.getMonth() + 1}/${d.getDate()} ${hm}`
}

function formatReviewTime(ts) {
  if (!ts) return ''
  const d = new Date(ts)
  if (isNaN(d.getTime())) return ''
  const pad = n => String(n).padStart(2, '0')
  return `${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`
}

function renderMarkdown(text) {
  if (!text) return ''
  try {
    return marked.parse(text)
  } catch {
    return text.replace(/\n/g, '<br>')
  }
}

function dismissTool(msg) {
  msg._ignored = true
  saveMessageState(msg)
}

// 保存工具卡片状态到数据库
async function saveMessageState(msg) {
  if (!msg.id || !currentChatId.value) return
  const metadata = {}
  if (msg._executing) metadata._executing = true
  if (msg._done) metadata._done = true
  if (msg._failed) metadata._failed = true
  if (msg._ignored) metadata._ignored = true
  if (msg._progress != null) metadata._progress = msg._progress
  if (msg._status_text) metadata._status_text = msg._status_text
  if (msg._download_url) metadata._download_url = msg._download_url
  if (msg._error_msg) metadata._error_msg = msg._error_msg
  if (msg._ai_suggestion) metadata._ai_suggestion = msg._ai_suggestion
  // 保存smart_query类型的元数据
  if (msg._type === 'smart_query') {
    metadata._type = 'smart_query'
    metadata.action_type = msg._action_type || 'query'
    metadata.scripts = msg._selectedScripts || []
    metadata.selected = msg._selected || []
    metadata.file_info = msg._file_info || null
  }
  // 保存lookup类型的元数据
  if (msg._type === 'lookup') {
    metadata._type = 'lookup'
    metadata.tool_data = msg.tool_data || {}
  }
  // 保存ticket类型的元数据
  if (msg._type === 'ticket') {
    metadata._type = 'ticket'
    metadata.tool_data = msg.tool_data || {}
    metadata._done = true
  }
  // 保存AI生成文件类型的元数据
  if (msg._type === 'generated_file') {
    metadata._type = 'generated_file'
    metadata.file_data = msg._file_data || {}
    metadata._download_url = msg._download_url || ''
    metadata._done = true
  }
  // 保存思考内容的元数据
  if (msg._thinking) {
    metadata._thinking = msg._thinking
    metadata._thinking_done = msg._thinking_done || false
  }
  if (Object.keys(metadata).length > 0) {
    try {
      await api.ai.updateMessage(currentChatId.value, msg.id, { metadata })
    } catch {}
  }
}

async function executeSelectedOptions(msg) {
  const selectedIds = msg._selected
  if (!selectedIds || selectedIds.length === 0) {
    ElMessage.warning('请至少选择一个选项')
    return
  }

  // 更新选中脚本
  msg._selectedScripts = msg._scripts.filter(s => selectedIds.includes(s.id)) || []

  // 区分导出、查询和系统任务
  if (msg._action_type === 'query') {
    // 查询任务：需要上传Excel文件
    openQueryDialog(msg)
    return
  }

  if (msg._action_type === 'system_task') {
    // 系统任务：检查参数
    const hasAnyParams = msg._selectedScripts.some(s => s.params && s.params.length > 0)
    if (!hasAnyParams) {
      // 无参数，直接执行
      doExecuteSystemTask(msg)
      return
    }
    // 有参数，弹出参数设置对话框
    openSystemTaskParamDialog(msg)
    return
  }

  if (msg._action_type === 'lookup') {
    // 信息查询：需要填写参数后执行
    const hasAnyParams = msg._selectedScripts.some(s => s.params && s.params.length > 0)
    if (!hasAnyParams) {
      // 无参数，直接执行
      doExecuteLookup(msg)
      return
    }
    // 有参数，弹出参数设置对话框
    openLookupParamDialog(msg)
    return
  }

  // 导出任务：检查参数
  const hasAnyParams = msg._selectedScripts.some(s => s.params && s.params.length > 0)

  if (!hasAnyParams) {
    // 无参数，直接执行
    doExecuteExport(msg)
    return
  }

  // 检查是否所有参数都是 allow_all 且没有必填参数
  const allParamsAllowAll = msg._selectedScripts.every(s =>
    !s.params || s.params.length === 0 || s.params.every(p => p.allow_all && !p.required)
  )

  if (allParamsAllowAll) {
    // 全部是allow_all且非必填参数 → 发送确认卡片
    const paramList = []
    for (const script of msg._selectedScripts) {
      if (!script.params) continue
      for (const p of script.params) {
        paramList.push((script.name ? script.name + ' - ' : '') + (p.label || p.name))
      }
    }
    const content = `📋 当前以下参数将使用 **全部不筛选**：\n\n${paramList.map(p => `- ${p}`).join('\n')}\n\n请确认是否继续？`

    let msgId = Date.now()
    try {
      const res = await api.ai.createMessage(currentChatId.value, { content })
      msgId = res.data?.id || msgId
    } catch {}
    messages.value.push({
      id: msgId,
      role: 'assistant',
      content,
      _type: 'param_confirm',
      _pending_card_id: msg.id,
      _confirm_action: 'all_checked',
    })
    await nextTick()
    scrollToBottom()
    return
  }

  // 有参数需要设置 → 弹出参数设置对话框
  openParamDialog(msg)
}

// 打开参数设置对话框
function openParamDialog(msg) {
  const selectedScripts = msg._selectedScripts || []

  // 分离公共参数和独立参数
  const paramCountMap = {}
  const scriptParamMap = {}

  for (const script of selectedScripts) {
    if (!script.params || script.params.length === 0) continue
    scriptParamMap[script.id] = []
    for (const p of script.params) {
      const key = p.name
      if (!paramCountMap[key]) {
        paramCountMap[key] = { param: p, scriptIds: [] }
      }
      paramCountMap[key].scriptIds.push(script.id)
      scriptParamMap[script.id].push(p)
    }
  }

  // 公共参数：出现在多个脚本中的同名参数
  const sharedParams = []
  const sharedNames = new Set()
  for (const [name, info] of Object.entries(paramCountMap)) {
    if (info.scriptIds.length > 1) {
      sharedParams.push(info.param)
      sharedNames.add(name)
    }
  }

  // 独立参数脚本：过滤掉公共参数
  const uniqueScripts = []
  for (const script of selectedScripts) {
    const params = (scriptParamMap[script.id] || []).filter(p => !sharedNames.has(p.name))
    if (params.length > 0) {
      uniqueScripts.push({ ...script, params })
    }
  }

  // 初始化参数值
  const values = {}
  const allChecked = {}

  // 初始化公共参数默认值
  for (const p of sharedParams) {
    if (p.enum_enabled && p.enum_mode === 'neq' && p.neq_value) {
      values[p.name] = true  // neq switch 默认true
    } else if (p.enum_enabled && p.enum_values && p.enum_values.length > 0) {
      values[p.name] = p.multi ? [] : ''
    } else {
      values[p.name] = ''
    }
    if (p.allow_all) {
      allChecked[p.name] = false
    }
  }

  // 初始化独立参数默认值
  for (const script of uniqueScripts) {
    for (const p of script.params) {
      const key = script.id + '_' + p.name
      if (p.enum_enabled && p.enum_mode === 'neq' && p.neq_value) {
        values[key] = true
      } else if (p.enum_enabled && p.enum_values && p.enum_values.length > 0) {
        values[key] = p.multi ? [] : ''
      } else {
        values[key] = ''
      }
      if (p.allow_all) {
        allChecked[key] = false
      }
    }
  }

  paramDialogMsg.value = msg
  paramDialogScripts.value = uniqueScripts
  paramDialogSharedParams.value = sharedParams
  paramDialogValues.value = values
  paramDialogAllChecked.value = allChecked
  paramDialogVisible.value = true
}

// 确认参数设置并执行
async function confirmParamDialog() {
  const msg = paramDialogMsg.value
  if (!msg) return

  // 将对话框中的参数值写入卡片消息
  msg._param_values = { ...paramDialogValues.value }
  msg._all_checked = { ...paramDialogAllChecked.value }
  msg._shared_param_names = (paramDialogSharedParams.value || []).map(p => p.name)
  msg._params_checked = true

  paramDialogVisible.value = false

  // 执行任务
  await nextTick()
  doExecuteExport(msg)
}

// 打开查询任务执行对话框
function openQueryDialog(msg) {
  queryDialogMsg.value = msg
  queryDialogStep.value = 1
  queryDialogFile.value = null
  queryDialogFilePath.value = ''
  queryDialogFileName.value = ''
  queryDialogRowCount.value = 0
  queryDialogColumns.value = []
  queryDialogParamColumn.value = ''
  queryDialogVisible.value = true
}

// 处理查询任务文件上传
async function handleQueryFileUpload(file) {
  const ext = file.name.split('.').pop().toLowerCase()
  if (!['xlsx', 'xls'].includes(ext)) {
    ElMessage.error('仅支持 xlsx/xls 格式')
    return false
  }
  queryDialogFile.value = file
  queryDialogFileName.value = file.name

  // 上传文件到后端解析
  try {
    const formData = new FormData()
    formData.append('file', file)
    const res = await api.query.uploadInfo(formData)
    if (res.success && res.data) {
      queryDialogRowCount.value = res.data.row_count || 0
      queryDialogColumns.value = res.columns || res.data.column_names || []
      queryDialogFilePath.value = res.file_path || ''

      // 智能匹配参数列：从脚本配置中获取primary_key或param_column
      const selectedScripts = queryDialogMsg.value?._selectedScripts || []
      const defaultParamColumns = []
      for (const s of selectedScripts) {
        // 优先使用primary_key，其次使用param_column
        if (s.primary_key) {
          defaultParamColumns.push(s.primary_key)
        }
        if (s.param_column) {
          defaultParamColumns.push(s.param_column)
        }
      }
      // 尝试自动匹配参数列
      if (defaultParamColumns.length > 0) {
        for (const kw of defaultParamColumns) {
          const found = queryDialogColumns.value.find(c => c.includes(kw))
          if (found) {
            queryDialogParamColumn.value = found
            break
          }
        }
      }
      // 如果没有匹配到，默认选第一列
      if (!queryDialogParamColumn.value && queryDialogColumns.value.length > 0) {
        queryDialogParamColumn.value = queryDialogColumns.value[0]
      }

      queryDialogStep.value = 2
    } else {
      ElMessage.error(res.message || '文件解析失败')
    }
  } catch (e) {
    ElMessage.error('文件解析失败: ' + (e.message || '未知错误'))
  }
  return false // 阻止默认上传
}

// 确认执行查询任务
async function confirmQueryDialog() {
  const msg = queryDialogMsg.value
  if (!msg) return

  queryDialogVisible.value = false

  // 执行查询任务
  await nextTick()
  doExecuteQuery(msg)
}

// 实际执行查询任务
async function doExecuteQuery(msg) {
  msg._executing = true
  msg._progress = 5
  msg._status_text = '正在初始化查询任务...'
  msg._done = false
  msg._failed = false
  msg._error_msg = ''
  msg._download_url = ''

  try {
    const formData = new FormData()
    formData.append('script_ids', JSON.stringify(msg._selected))

    // 文件来源：1.对话框上传的文件 2.智能匹配时已上传到服务器的文件路径
    if (queryDialogFile.value) {
      formData.append('file', queryDialogFile.value)
    } else if (queryDialogFilePath.value) {
      formData.append('file_path', queryDialogFilePath.value)
    }

    formData.append('param_column', queryDialogParamColumn.value)
    // 根据脚本配置决定是否新建工作表
    const newSheet = msg._selectedScripts?.some(s => s.new_sheet === false) ? 'false' : 'true'
    formData.append('new_sheet', newSheet)

    const res = await api.query.execute(formData)
    if (!res.task_id && !res.data?.task_id) {
      throw new Error('未获取到任务ID')
    }
    const taskId = res.task_id || res.data?.task_id
    await pollQueryTaskStatus(taskId, msg)
  } catch (e) {
    msg._executing = false
    msg._failed = true
    msg._error_msg = e.message || '未知错误'
    saveMessageState(msg)
    await nextTick()
    scrollToBottom()
  }
}

// 轮询查询任务状态
function pollQueryTaskStatus(taskId, msg) {
  const statusTextMap = {
    pending: '任务等待中...',
    running: '正在执行查询...',
    completed: '执行完成',
    failed: '执行失败',
    cancelled: '已取消',
  }

  return new Promise((resolve) => {
    let pollCount = 0
    const maxPolls = 300
    const poll = async () => {
      try {
        pollCount++
        if (pollCount > maxPolls) {
          msg._executing = false
          msg._failed = true
          msg._error_msg = '任务执行超时'
          msg._status_text = '执行超时'
          resolve()
          return
        }

        const res = await api.query.status(taskId)
        const task = res.data
        if (!task) {
          setTimeout(poll, 2000)
          return
        }

        msg._progress = task.progress || 0
        msg._status_text = statusTextMap[task.status] || '执行中...'

        if (task.status === 'completed') {
          msg._executing = false
          msg._done = true
          msg._progress = 100

          if (task.output_file) {
            msg._download_url = `/api/download/${taskId}`
            msg._status_text = '执行完成'
            saveMessageState(msg)
            emitPetEvent('file_ready', { type: 'query', label: msg._selectedScripts?.[0]?.name || '查询结果' })

            ElMessageBox.confirm(
              '查询任务已完成，是否立即下载文件？',
              '下载确认',
              { confirmButtonText: '立即下载', cancelButtonText: '稍后下载', type: 'success' }
            ).then(() => {
              downloadFile(msg._download_url)
            }).catch(() => {})

            const scriptNames = msg._selectedScripts
              ? msg._selectedScripts.map(s => s.name).join('、')
              : '查询任务'
            const feedbackContent = `✅ 查询任务 **${scriptNames}** 已完成！\n\n- 任务ID：\`${taskId}\`\n\n你可以点击上方卡片中的按钮下载文件，或前往查询任务列表查看历史记录。`
            let feedbackId = Date.now()
            try {
              const fbRes = await api.ai.createMessage(currentChatId.value, { content: feedbackContent })
              feedbackId = fbRes.data?.id || feedbackId
            } catch {}
            messages.value.push({
              id: feedbackId,
              role: 'assistant',
              content: feedbackContent,
            })
          } else {
            msg._status_text = '执行完成（无数据）'
            saveMessageState(msg)

            const scriptNames = msg._selectedScripts
              ? msg._selectedScripts.map(s => s.name).join('、')
              : '查询任务'
            const noDataContent = `⚠️ 查询任务 **${scriptNames}** 已执行完成，但 **未查询到任何数据**，未生成结果文件。\n\n请检查筛选参数是否正确，或前往执行历史查看详细日志。`
            let noDataId = Date.now()
            try {
              const fbRes = await api.ai.createMessage(currentChatId.value, { content: noDataContent })
              noDataId = fbRes.data?.id || noDataId
            } catch {}
            messages.value.push({
              id: noDataId,
              role: 'assistant',
              content: noDataContent,
            })
          }
          await nextTick()
          scrollToBottom()
          resolve()
          return
        }

        if (task.status === 'failed') {
          msg._executing = false
          msg._failed = true
          msg._error_msg = task.error_message || '执行失败'
          msg._ai_suggestion = task.ai_suggestion || null
          msg._status_text = '执行失败'
          saveMessageState(msg)

          const scriptNames = msg._selectedScripts
            ? msg._selectedScripts.map(s => s.name).join('、')
            : '查询任务'
          let failContent = `❌ 查询任务执行失败：**${scriptNames}**`
          failContent += `\n\n**错误信息：** ${msg._error_msg}`
          if (msg._ai_suggestion) {
            failContent += `\n\n**AI修正建议：**\n${msg._ai_suggestion}`
          }
          let failId = Date.now()
          try {
            const fbRes = await api.ai.createMessage(currentChatId.value, { content: failContent })
            failId = fbRes.data?.id || failId
          } catch {}
          messages.value.push({
            id: failId,
            role: 'assistant',
            content: failContent,
          })
          await nextTick()
          scrollToBottom()
          resolve()
          return
        }

        setTimeout(poll, 1500)
      } catch (e) {
        msg._executing = false
        msg._failed = true
        msg._error_msg = '轮询任务状态失败: ' + (e.message || '未知错误')
        msg._status_text = '轮询失败'
        saveMessageState(msg)
        await nextTick()
        scrollToBottom()
        resolve()
      }
    }
    poll()
  })
}

// 实际执行导出任务
async function doExecuteExport(msg) {
  msg._executing = true
  msg._progress = 5
  msg._status_text = '正在初始化任务...'
  msg._done = false
  msg._failed = false
  msg._error_msg = ''
  msg._download_url = ''
  msg._missing_required_params = []

  try {
    // 构建参数（与ExportExecutor保持一致的处理逻辑）
    const rawValues = msg._param_values || {}
    const rawAllChecked = msg._all_checked || {}
    const selectedScripts = msg._selectedScripts || []

    // 收集所有参数配置（用于判断range等属性）
    const allParamsConfig = []
    for (const s of selectedScripts) {
      if (!s.params) continue
      for (const p of s.params) {
        if (!allParamsConfig.find(ap => ap.name === p.name)) {
          allParamsConfig.push(p)
        }
      }
    }

    const params_values = {}

    // 公共参数名集合
    const sharedParamNames = new Set(msg._shared_param_names || [])

    // 处理公共参数（key为纯paramName）
    for (const name of sharedParamNames) {
      // 跳过勾选"全部"的参数
      if (rawAllChecked[name]) continue
      const sv = rawValues[name]
      if (sv === '' || sv === undefined || sv === null) continue
      params_values[name] = sv
    }

    // 处理独立参数（key为scriptId_paramName，需转换为纯paramName）
    for (const script of selectedScripts) {
      if (!script.params) continue
      for (const p of script.params) {
        const dialogKey = script.id + '_' + p.name
        // 跳过公共参数（已处理）
        if (sharedParamNames.has(p.name)) continue
        // 跳过勾选"全部"的参数
        if (p.allow_all && rawAllChecked[dialogKey]) continue
        const val = rawValues[dialogKey]
        if (val !== undefined && val !== '' && val !== null) {
          params_values[p.name] = val
        }
      }
    }

    // 处理范围参数：将数组[start, end]拆分为param_start和param_end
    Object.keys(params_values).forEach((k) => {
      const val = params_values[k]
      if (val === undefined || val === '' || val === null) {
        delete params_values[k]
        return
      }
      const paramConfig = allParamsConfig.find(p => p.name === k)
      if (paramConfig && paramConfig.range && Array.isArray(val) && val.length === 2) {
        params_values[`${k}_start`] = val[0]
        params_values[`${k}_end`] = val[1]
        delete params_values[k]
      }
    })

    // 构建 all_checked（使用纯paramName作为key）
    const all_checked = {}
    for (const [key, checked] of Object.entries(rawAllChecked)) {
      if (!checked) continue
      // 公共参数key本身就是paramName
      if (sharedParamNames.has(key)) {
        all_checked[key] = true
        continue
      }
      // 独立参数key格式为scriptId_paramName，提取paramName
      const found = selectedScripts.find(s => key.startsWith(s.id + '_'))
      if (found) {
        const paramName = key.substring(found.id.toString().length + 1)
        all_checked[paramName] = true
      }
    }

    const res = await api.export.execute({
      script_ids: msg._selected,
      params_values,
      all_checked,
      output_format: 'sheets',
    })
    if (!res.task_id) {
      throw new Error('未获取到任务ID')
    }
    const taskId = res.task_id
    await pollTaskStatus(taskId, msg)
  } catch (e) {
    msg._executing = false
    msg._failed = true
    msg._error_msg = e.message || '未知错误'
    saveMessageState(msg)
    await nextTick()
    scrollToBottom()
  }
}

// 判断是否可以执行
function canExecute(msg) {
  if (msg._executing || msg._done || msg._ignored) return false
  if (msg._selected.length === 0) return false
  return true
}

// 确认参数全部不筛选
async function confirmParamAll(msg) {
  const cardId = msg._pending_card_id
  if (!cardId) return

  // 找到对应的卡片消息
  const card = messages.value.find(m => m.id === cardId)
  if (!card) {
    ElMessage.warning('关联的任务卡片已不存在')
    return
  }

  // 将所有允许全部的参数标记为全部不筛选
  const selectedScripts = card._selectedScripts || []
  const sharedParamNames = new Set()
  for (const script of selectedScripts) {
    if (!script.params) continue
    for (const p of script.params) {
      if (p.allow_all) {
        card._all_checked[script.id + '_' + p.name] = true
      }
    }
  }
  // 识别公共参数名
  const paramNameCount = {}
  for (const script of selectedScripts) {
    if (!script.params) continue
    for (const p of script.params) {
      if (!paramNameCount[p.name]) paramNameCount[p.name] = 0
      paramNameCount[p.name]++
    }
  }
  for (const [name, count] of Object.entries(paramNameCount)) {
    if (count > 1) sharedParamNames.add(name)
  }
  card._shared_param_names = [...sharedParamNames]
  card._params_checked = true

  // 移除确认消息
  messages.value = messages.value.filter(m => m.id !== msg.id)

  // 执行任务
  await nextTick()
  doExecuteExport(card)
}

// 取消参数确认 → 弹出参数设置对话框
function cancelParamConfirm(msg) {
  // 移除确认消息
  messages.value = messages.value.filter(m => m.id !== msg.id)
  // 找到关联的卡片消息，弹出参数设置对话框
  const cardId = msg._pending_card_id
  if (cardId) {
    const card = messages.value.find(m => m.id === cardId)
    if (card) {
      openParamDialog(card)
      return
    }
  }
  ElMessage.info('已取消执行')
}

// 选择变化时更新选中的脚本详情
function onSelectionChange(msg) {
  const selectedIds = msg._selected || []
  msg._selectedScripts = msg._scripts.filter(s => selectedIds.includes(s.id)) || []
  // 清除之前的必填参数缺失提示
  msg._missing_required_params = []
  // 重置参数确认状态：有必填参数时不显示"全部不筛选"确认提醒
  msg._params_checked = false
}

async function confirmExport(msg) {
  // 防重复执行
  if (msg._executing || msg._done) return
  
  const td = msg.tool_data
  const params = { ...td.params }
  const allChecked = td.all_checked || {}

  // Set executing state
  msg._executing = true
  msg._progress = 5
  msg._status_text = '正在初始化任务...'
  msg._done = false
  msg._failed = false

  try {
    const res = await api.export.execute({
      script_ids: [td.script_id],
      params_values: params,
      all_checked: allChecked,
      output_format: td.output_format || 'sheets',
    })
    if (!res.task_id) {
      throw new Error('未获取到任务ID')
    }

    const taskId = res.task_id
    msg._status_text = '任务已提交，正在执行...'

    // Poll task status
    await pollTaskStatus(taskId, msg)
  } catch (e) {
    msg._executing = false
    msg._failed = true
    msg._error_msg = e.message || '未知错误'
    ElMessage.error('导出执行失败: ' + msg._error_msg)
  }
}

function pollTaskStatus(taskId, msg) {
  const statusTextMap = {
    pending: '任务等待中...',
    running: '正在执行导出...',
    completed: '执行完成',
    failed: '执行失败',
    cancelled: '已取消',
  }

  return new Promise((resolve) => {
    let pollCount = 0
    const maxPolls = 300 // max 5 minutes at 1s interval
    const poll = async () => {
      try {
        pollCount++
        if (pollCount > maxPolls) {
          msg._executing = false
          msg._failed = true
          msg._error_msg = '任务执行超时'
          msg._status_text = '执行超时'
          resolve()
          return
        }

        const res = await api.export.status(taskId)
        const task = res.data
        if (!task) {
          // Task not found yet (still initializing), wait and retry
          setTimeout(poll, 2000)
          return
        }

        msg._progress = task.progress || 0
        msg._status_text = statusTextMap[task.status] || '执行中...'

        if (task.status === 'completed') {
          msg._executing = false
          msg._done = true
          msg._progress = 100

          // 检查是否有输出文件（未查询到数据时 output_file 为 null）
          if (task.output_file) {
            msg._download_url = `/api/download/${taskId}`
            msg._status_text = '执行完成'

            // 持久化状态
            saveMessageState(msg)
            emitPetEvent('file_ready', { type: 'export', label: msg.tool_data?.script_name || '导出文件' })

            // 弹出下载确认
            ElMessageBox.confirm(
              '导出任务已完成，是否立即下载文件？',
              '下载确认',
              { confirmButtonText: '立即下载', cancelButtonText: '稍后下载', type: 'success' }
            ).then(() => {
              downloadFile(msg._download_url)
            }).catch(() => {})

            // 保存反馈消息到数据库
            const scriptNames = msg._selectedScripts
              ? msg._selectedScripts.map(s => s.name).join('、')
              : (msg.tool_data?.script_name || '未知任务')
            const feedbackContent = `✅ 导出任务 **${scriptNames}** 已完成！\n\n- 任务ID：\`${taskId}\`\n- 输出格式：${msg.tool_data?.output_format || 'sheets'}\n\n你可以点击上方卡片中的按钮下载文件，或前往导出任务列表查看历史记录。`
            let feedbackId = Date.now()
            try {
              const fbRes = await api.ai.createMessage(currentChatId.value, { content: feedbackContent })
              feedbackId = fbRes.data?.id || feedbackId
            } catch {}
            messages.value.push({
              id: feedbackId,
              role: 'assistant',
              content: feedbackContent,
            })
          } else {
            // 未查询到数据，任务完成但无输出文件
            msg._status_text = '执行完成（无数据）'
            saveMessageState(msg)

            const scriptNames = msg._selectedScripts
              ? msg._selectedScripts.map(s => s.name).join('、')
              : (msg.tool_data?.script_name || '未知任务')
            const noDataContent = `⚠️ 导出任务 **${scriptNames}** 已执行完成，但 **未查询到任何数据**，未生成结果文件。

请检查筛选参数是否正确，或前往执行历史查看详细日志。`
            let noDataId = Date.now()
            try {
              const fbRes = await api.ai.createMessage(currentChatId.value, { content: noDataContent })
              noDataId = fbRes.data?.id || noDataId
            } catch {}
            messages.value.push({
              id: noDataId,
              role: 'assistant',
              content: noDataContent,
            })
          }
          await nextTick()
          scrollToBottom()
          resolve()
          return
        }

        if (task.status === 'failed') {
          msg._executing = false
          msg._failed = true
          msg._error_msg = task.error_message || '执行失败'
          msg._ai_suggestion = task.ai_suggestion || null
          msg._status_text = '执行失败'

          // 持久化状态
          saveMessageState(msg)

          // 保存反馈消息到数据库
          const scriptNames = msg._selectedScripts
            ? msg._selectedScripts.map(s => s.name).join('、')
            : (msg.tool_data?.script_name || '未知任务')
          let failContent = `❌ 导出任务执行失败：**${scriptNames}**`
          failContent += `\n\n**错误信息：** ${msg._error_msg}`
          if (msg._ai_suggestion) {
            failContent += `\n\n**AI修正建议：**\n${msg._ai_suggestion}`
          }
          let failId = Date.now()
          try {
            const fbRes = await api.ai.createMessage(currentChatId.value, { content: failContent })
            failId = fbRes.data?.id || failId
          } catch {}
          messages.value.push({
            id: failId,
            role: 'assistant',
            content: failContent,
          })
          await nextTick()
          scrollToBottom()
          resolve()
          return
        }

        // Still running, poll again
        setTimeout(poll, 1500)
      } catch (e) {
        msg._executing = false
        msg._failed = true
        msg._error_msg = '轮询任务状态失败: ' + (e.message || '未知错误')
        msg._status_text = '轮询失败'
        saveMessageState(msg)
        await nextTick()
        scrollToBottom()
        resolve()
      }
    }
    poll()
  })
}

function downloadFile(url) {
  // 使用fetch下载文件（支持认证token）
  const token = localStorage.getItem('token')
  const headers = {}
  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  }
  fetch(url, { headers })
    .then(res => {
      if (!res.ok) {
        return res.json().then(data => {
          throw new Error(data.message || '下载失败')
        }).catch(e => {
          if (e.message && e.message !== 'Unexpected end of JSON input') {
            ElMessage.error(e.message)
          } else {
            ElMessage.error('文件下载失败，请稍后重试')
          }
          throw e
        })
      }
      // 从Content-Disposition获取文件名
      const disposition = res.headers.get('Content-Disposition')
      let filename = 'result.xlsx'
      if (disposition) {
        const match = disposition.match(/filename\*?=(?:UTF-8'')?([^;\n]+)/i)
        if (match) filename = decodeURIComponent(match[1].replace(/['"]/g, ''))
      }
      return res.blob().then(blob => ({ blob, filename }))
    })
    .then(({ blob, filename }) => {
      const blobUrl = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = blobUrl
      link.download = filename
      document.body.appendChild(link)
      link.click()
      document.body.removeChild(link)
      URL.revokeObjectURL(blobUrl)
    })
    .catch(() => {})
}

// 预览 AI 生成的图片（新标签页打开原图）
function previewGeneratedImage(url) {
  if (!url) return
  window.open(url, '_blank')
}

async function confirmQuery(msg) {
  const td = msg.tool_data
  // 在AI对话中直接执行查询任务，需要上传Excel文件
  // 设置卡片消息的查询相关属性
  msg._selected = [td.script_id]
  msg._selectedScripts = [{
    id: td.script_id,
    name: td.script_name || '查询任务',
    params: [],
    primary_key: td.primary_key || '',
    param_column: td.param_column || '',
    new_sheet: td.new_sheet !== undefined ? td.new_sheet : true,
    query_fields: td.query_fields || [],
  }]
  msg._action_type = 'query'
  openQueryDialog(msg)
}

// ============ 系统任务相关函数 ============

// 打开系统任务参数设置对话框
function openSystemTaskParamDialog(msg) {
  // 系统任务一次只选一个（如果有多个选中的，逐个处理）
  const task = msg._selectedScripts[0]
  if (!task) return

  const existingValues = msg._param_values || {}
  const values = {}
  if (task.params) {
    for (const p of task.params) {
      // 优先使用已有的参数值（如AI解析的）
      if (existingValues[p.name] !== undefined && existingValues[p.name] !== '') {
        values[p.name] = existingValues[p.name]
      } else if (p.enum_enabled && p.enum_mode === 'neq' && p.neq_value) {
        values[p.name] = true
      } else if (p.enum_enabled && p.enum_values && p.enum_values.length > 0) {
        values[p.name] = p.multi ? [] : ''
      } else {
        values[p.name] = ''
      }
    }
  }

  sysTaskParamDialogMsg.value = msg
  sysTaskParamDialogTask.value = task
  sysTaskParamDialogValues.value = values
  sysTaskParamDialogDatabases.value = msg._databases || []
  sysTaskParamDialogDatabaseId.value = msg._database_id || null
  sysTaskParamDialogVisible.value = true
}

// 确认系统任务参数并执行
async function confirmSystemTaskParamDialog() {
  const msg = sysTaskParamDialogMsg.value
  const task = sysTaskParamDialogTask.value
  if (!msg || !task) return

  // 将参数值写入卡片消息
  msg._param_values = { ...sysTaskParamDialogValues.value }
  msg._params_checked = true
  msg._database_id = sysTaskParamDialogDatabaseId.value || null

  sysTaskParamDialogVisible.value = false
  await nextTick()
  doExecuteSystemTask(msg)
}

// 确认系统任务（从tool卡片确认按钮触发）
async function confirmSystemTask(msg) {
  // 防重复执行
  if (msg._executing || msg._done) return
  
  const td = msg.tool_data
  msg._selected = [td.task_id]
  msg._selectedScripts = [{
    id: td.task_id,
    name: td.task_name || '系统任务',
    task_type: td.task_type || 'sql',
    params: td.params || [],
  }]
  msg._action_type = 'system_task'

  const hasParams = td.params && td.params.length > 0
  const paramsValues = td.params_values || {}
  const databases = td.databases || []
  const databaseId = td.database_id || null
  const needsDbSelection = databases.length > 1 && !databaseId

  // 只校验必填参数，可选参数留空不阻塞执行
  const missingRequired = hasParams && td.params
    .filter(p => p.required === true || p.required === 'true')
    .some(p => !paramsValues[p.name] && paramsValues[p.name] !== 0)

  if (missingRequired || needsDbSelection) {
    // 有必填参数未填写，或需要选择数据库，弹出参数设置对话框
    msg._param_values = paramsValues
    msg._databases = databases
    msg._database_id = databaseId
    openSystemTaskParamDialog(msg)
    return
  }

  // 参数已完整，直接执行
  if (hasParams) {
    msg._param_values = paramsValues
    msg._params_checked = true
  }
  msg._database_id = databaseId

  doExecuteSystemTask(msg)
}

// 实际执行系统任务
async function doExecuteSystemTask(msg) {
  // 防重复执行（与 confirmExport 保持一致：执行中或已完成则直接忽略，允许失败后重试）
  if (!msg || msg._executing || msg._done) return
  msg._executing = true
  msg._progress = 5
  msg._status_text = '正在初始化系统任务...'
  msg._done = false
  msg._failed = false
  msg._error_msg = ''

  try {
    const task = msg._selectedScripts[0]
    if (!task) throw new Error('未选择系统任务')

    const params_values = {}
    if (msg._param_values) {
      if (task.params && task.params.length > 0) {
        // 按参数配置的name提取值
        for (const p of task.params) {
          const val = msg._param_values[p.name]
          if (val !== undefined && val !== '' && val !== null) {
            params_values[p.name] = val
          }
        }
      }
      // 如果按参数配置提取后为空，直接使用所有传入的参数值
      if (Object.keys(params_values).length === 0 && Object.keys(msg._param_values).length > 0) {
        Object.assign(params_values, msg._param_values)
      }
    }

    const payload = { params_values }
    if (msg._database_id) {
      payload.database_id = msg._database_id
    }
    const res = await api.systemTask.execute(task.id, payload)
    if (!res.execution_id && !res.data?.execution_id) {
      throw new Error('未获取到执行ID')
    }
    const executionId = res.execution_id || res.data?.execution_id
    await pollSystemTaskStatus(executionId, msg)
  } catch (e) {
    msg._executing = false
    msg._failed = true
    msg._error_msg = e.message || '未知错误'
    saveMessageState(msg)
    await nextTick()
    scrollToBottom()
  }
}

// 打开信息查询参数对话框
function openLookupParamDialog(msg) {
  const script = msg._selectedScripts[0]
  if (!script) return

  const existingValues = msg._param_values || {}
  const values = {}
  if (script.params) {
    for (const p of script.params) {
      const existing = existingValues[p.name]
      if (p.type === 'list') {
        if (Array.isArray(existing)) {
          values[p.name] = existing
        } else if (existing !== undefined && existing !== null && existing !== '') {
          values[p.name] = String(existing).split(/[,，]/).map(v => v.trim()).filter(Boolean)
        } else {
          values[p.name] = []
        }
      } else if (existing !== undefined && existing !== '') {
        values[p.name] = existing
      } else {
        values[p.name] = ''
      }
    }
  }

  lookupParamDialogMsg.value = msg
  lookupParamDialogScript.value = script
  lookupParamDialogValues.value = values
  lookupParamDialogVisible.value = true
}

// 确认信息查询参数并执行
async function confirmLookupParamDialog() {
  const msg = lookupParamDialogMsg.value
  const script = lookupParamDialogScript.value
  if (!msg || !script) return

  msg._param_values = { ...lookupParamDialogValues.value }
  msg._params_checked = true

  lookupParamDialogVisible.value = false
  await nextTick()
  doExecuteLookup(msg)
}

// 执行信息查询
async function doExecuteLookup(msg) {
  const script = msg._selectedScripts?.[0]
  if (!script) return

  // 创建lookup结果卡片
  const params_values = {}
  if (msg._param_values) {
    if (script.params && script.params.length > 0) {
      for (const p of script.params) {
        const val = msg._param_values[p.name]
        if (val !== undefined && val !== '' && val !== null) {
          params_values[p.name] = val
        }
      }
    }
    if (Object.keys(params_values).length === 0 && Object.keys(msg._param_values).length > 0) {
      Object.assign(params_values, msg._param_values)
    }
  }

  let cardMsgId = Date.now()
  try {
    const cardContent = `正在执行信息查询：${script.name}`
    const createRes = await api.ai.createMessage(currentChatId.value, { content: cardContent })
    cardMsgId = createRes.data?.id || cardMsgId
  } catch {}

  const cardMsg = {
    id: cardMsgId,
    role: 'assistant',
    content: '',
    _type: 'lookup',
    _done: false,
    _failed: false,
    tool_data: {
      script_name: script.name,
      params_values: params_values,
      results: [],
      columns: [],
      row_count: 0,
    },
  }
  messages.value.push(cardMsg)
  await nextTick()
  scrollToBottom()

  try {
    const res = await api.lookup.execute({
      script_id: script.id,
      params_values: params_values,
    })

    cardMsg._done = true
    const data = res.data || res
    cardMsg._failed = !data.success
    if (data.success) {
      cardMsg.tool_data.results = data.results || []
      cardMsg.tool_data.columns = data.columns || []
      cardMsg.tool_data.row_count = data.row_count || 0
    } else {
      cardMsg._error_msg = data.error_message || res.message || '查询执行失败'
    }
  } catch (e) {
    cardMsg._done = true
    cardMsg._failed = true
    cardMsg._error_msg = e.message || '查询执行失败'
  }

  saveMessageState(cardMsg)
  await nextTick()
  scrollToBottom()

  // 执行结果回传AI：把查询结果（失败时为错误信息）作为续轮输入触发AI回复，
  // 让AI基于实际结果向用户汇总回答，而不是对话到此中断
  if (!cardMsg._feedback_sent) {
    cardMsg._feedback_sent = true
    const feedbackContent = buildLookupFeedbackContent(script, params_values, cardMsg)
    if (feedbackContent) {
      try {
        await sendStreamMessage(
          feedbackContent,
          selectedModel.value?.id || null,
          selectedAgent.value?.id || null
        )
      } catch {}
    }
  }
}

// 构造信息查询执行结果的回传文本（供AI续轮使用）
// 数据量大时只带前 N 行预览，完整数据已在结果卡片中展示给用户
function buildLookupFeedbackContent(script, params_values, cardMsg) {
  const paramText = params_values && Object.keys(params_values).length > 0
    ? Object.entries(params_values).map(([k, v]) => `${k}=${v}`).join('，')
    : '无'

  if (cardMsg._failed) {
    return `【信息查询结果】脚本「${script.name}」（参数：${paramText}）执行失败：${cardMsg._error_msg || '未知错误'}\n\n请向用户说明失败原因，并给出可行的建议（如检查参数、稍后重试或转人工）。`
  }

  const columns = cardMsg.tool_data.columns || []
  const results = cardMsg.tool_data.results || []
  const rowCount = cardMsg.tool_data.row_count || results.length
  const MAX_PREVIEW_ROWS = 20
  const previewRows = results.slice(0, MAX_PREVIEW_ROWS)

  let text = `【信息查询结果】脚本「${script.name}」（参数：${paramText}）执行成功，共 ${rowCount} 行数据`
  if (columns.length > 0) text += `，字段：${columns.join('、')}`
  text += '。\n\n请基于以下数据向用户汇总回答（完整数据已在上方结果卡片中展示，请提炼关键信息，不要逐行罗列）：\n\n'

  if (previewRows.length === 0) {
    text += '（无数据行）'
    return text
  }

  // 生成 Markdown 表格预览（转义竖线与换行，防止破坏表格结构）
  const escapeCell = (v) => String(v ?? '').replace(/\|/g, '\\|').replace(/\r?\n/g, ' ').slice(0, 200)
  const headers = columns.length > 0 ? columns : Object.keys(previewRows[0])
  text += '| ' + headers.map(escapeCell).join(' | ') + ' |\n'
  text += '| ' + headers.map(() => '---').join(' | ') + ' |\n'
  for (const row of previewRows) {
    text += '| ' + headers.map(h => escapeCell(row[h])).join(' | ') + ' |\n'
  }
  if (rowCount > previewRows.length) {
    text += `\n（仅展示前 ${previewRows.length} 行，共 ${rowCount} 行）`
  }
  return text
}

// 轮询系统任务状态
function pollSystemTaskStatus(executionId, msg) {
  const statusTextMap = {
    pending: '任务等待中...',
    running: '正在执行系统任务...',
    completed: '执行完成',
    failed: '执行失败',
    cancelled: '已取消',
  }

  return new Promise((resolve) => {
    let pollCount = 0
    const maxPolls = 300
    const poll = async () => {
      try {
        pollCount++
        if (pollCount > maxPolls) {
          msg._executing = false
          msg._failed = true
          msg._error_msg = '任务执行超时'
          msg._status_text = '执行超时'
          resolve()
          return
        }

        const res = await api.systemTask.getExecution(executionId)
        const execution = res.data
        if (!execution) {
          setTimeout(poll, 2000)
          return
        }

        msg._progress = execution.progress || 0
        msg._status_text = statusTextMap[execution.status] || '执行中...'

        if (execution.status === 'completed') {
          msg._executing = false
          msg._done = true
          msg._progress = 100
          msg._status_text = '执行完成'
          saveMessageState(msg)

          const taskName = msg._selectedScripts?.map(s => s.name).join('、') || '系统任务'
          const feedbackContent = `✅ 系统任务 **${taskName}** 已完成！\n\n- 执行ID：\`${executionId}\``
          let feedbackId = Date.now()
          try {
            const fbRes = await api.ai.createMessage(currentChatId.value, { content: feedbackContent })
            feedbackId = fbRes.data?.id || feedbackId
          } catch {}
          messages.value.push({ id: feedbackId, role: 'assistant', content: feedbackContent })
          await nextTick()
          scrollToBottom()
          resolve()
          return
        }

        if (execution.status === 'failed') {
          msg._executing = false
          msg._failed = true
          msg._error_msg = execution.error_message || '执行失败'
          msg._ai_suggestion = execution.ai_suggestion || null
          msg._status_text = '执行失败'
          saveMessageState(msg)

          const taskName = msg._selectedScripts?.map(s => s.name).join('、') || '系统任务'
          let failContent = `❌ 系统任务执行失败：**${taskName}**`
          failContent += `\n\n**错误信息：** ${msg._error_msg}`
          if (msg._ai_suggestion) {
            failContent += `\n\n**AI修正建议：**\n${msg._ai_suggestion}`
          }
          let failId = Date.now()
          try {
            const fbRes = await api.ai.createMessage(currentChatId.value, { content: failContent })
            failId = fbRes.data?.id || failId
          } catch {}
          messages.value.push({ id: failId, role: 'assistant', content: failContent })
          await nextTick()
          scrollToBottom()
          resolve()
          return
        }

        setTimeout(poll, 1500)
      } catch (e) {
        msg._executing = false
        msg._failed = true
        msg._error_msg = '轮询任务状态失败: ' + (e.message || '未知错误')
        msg._status_text = '轮询失败'
        saveMessageState(msg)
        await nextTick()
        scrollToBottom()
        resolve()
      }
    }
    poll()
  })
}

// ============ 分润导出相关函数 ============
// 确认执行分润导出（从工具卡片触发）
async function confirmProfitShare(msg) {
  // 防重复执行
  if (msg._executing || msg._done) return
  
  const td = msg.tool_data
  msg._executing = true
  msg._progress = 5
  msg._status_text = '正在提交分润导出任务...'
  msg._done = false
  msg._failed = false
  msg._error_msg = ''

  try {
    const data = {
      org_no: td.org_no,
      start_time: td.start_time,
      end_time: td.end_time,
    }
    if (td.database_connection_id) data.database_connection_id = td.database_connection_id
    const res = await api.profitShare.execute(data)
    const result = res.data || res
    const taskId = result.task_id
    if (!taskId) throw new Error('未获取到任务ID')

    msg._status_text = '任务已提交，正在执行...'
    saveMessageState(msg)
    subscribeProfitShareSSE(taskId, msg)
  } catch (e) {
    msg._executing = false
    msg._failed = true
    msg._error_msg = e?.response?.data?.message || e.message || '未知错误'
    msg._status_text = '提交失败'
    saveMessageState(msg)
    ElMessage.error('分润导出提交失败: ' + msg._error_msg)
  }
}

// SSE 订阅分润导出任务进度
function subscribeProfitShareSSE(taskId, msg) {
  const url = api.profitShare.streamStatus(taskId)
  const eventSource = new EventSource(url)
  const statusTextMap = {
    pending: '任务等待中...',
    running: '正在计算分润...',
    completed: '执行完成',
    failed: '执行失败',
    cancelled: '已取消',
    manual_cancelled: '已终止',
    timeout: '推送超时',
  }

  eventSource.onmessage = (event) => {
    try {
      const data = JSON.parse(event.data)
      if (data.error) {
        eventSource.close()
        msg._executing = false
        msg._failed = true
        msg._error_msg = data.error
        msg._status_text = '执行失败'
        saveMessageState(msg)
        return
      }
      if (data.progress !== undefined) {
        msg._progress = Math.round(data.progress)
      }
      if (data.status) {
        msg._status_text = statusTextMap[data.status] || '执行中...'
      }

      // 任务结束
      if (['completed', 'failed', 'cancelled', 'manual_cancelled', 'timeout'].includes(data.status)) {
        eventSource.close()
        msg._executing = false

        if (data.status === 'completed') {
          msg._done = true
          msg._progress = 100
          msg._status_text = '执行完成'
          msg._download_url = `/api/download/${taskId}`
          saveMessageState(msg)
          emitPetEvent('file_ready', { type: 'profit_share', label: msg.tool_data?.org_no ? `代理商${msg.tool_data.org_no}` : '分润文件' })

          // 弹出下载确认
          ElMessageBox.confirm(
            '分润导出任务已完成，是否立即下载文件？',
            '下载确认',
            { confirmButtonText: '立即下载', cancelButtonText: '稍后下载', type: 'success' }
          ).then(() => {
            downloadFile(msg._download_url)
          }).catch(() => {})

          // 推送完成反馈消息
          const td = msg.tool_data
          const summary = data.total_rows != null && data.success_count != null
            ? `\n- 订单总数：${data.total_rows}\n- 成功：${data.success_count}，失败：${data.failure_count || 0}`
            : ''
          const feedbackContent = `✅ 代理商 **${td.org_no}** 的分润导出已完成！\n\n- 任务ID：\`${taskId}\`\n- 时间范围：${td.start_time} ~ ${td.end_time}${summary}\n\n可点击上方卡片下载文件，或前往"导出中心 → 分润导出"查看历史记录。`
          pushAssistantFeedback(feedbackContent)
        } else if (data.status === 'failed') {
          msg._failed = true
          msg._error_msg = data.error_message || '执行失败'
          msg._status_text = '执行失败'
          saveMessageState(msg)
          const td = msg.tool_data
          pushAssistantFeedback(`❌ 代理商 **${td.org_no}** 的分润导出执行失败\n\n**错误信息：** ${msg._error_msg}`)
        } else if (data.status === 'timeout') {
          msg._failed = true
          msg._error_msg = '状态推送超时，请稍后在导出中心查看结果'
          msg._status_text = '推送超时'
          saveMessageState(msg)
          ElMessage.warning('状态推送超时，请稍后刷新查看')
        } else {
          // cancelled / manual_cancelled
          msg._status_text = statusTextMap[data.status] || '已终止'
          saveMessageState(msg)
        }
      }
    } catch {
      // 忽略非JSON数据
    }
  }

  eventSource.onerror = () => {
    eventSource.close()
    if (msg._executing) {
      // SSE 断开后降级到轮询
      pollProfitShareStatus(taskId, msg)
    }
  }
}

// 降级轮询（SSE 断开时使用）
function pollProfitShareStatus(taskId, msg) {
  let pollCount = 0
  const maxPolls = 300
  const statusTextMap = {
    pending: '任务等待中...',
    running: '正在计算分润...',
    completed: '执行完成',
    failed: '执行失败',
    cancelled: '已取消',
    manual_cancelled: '已终止',
  }
  const poll = async () => {
    try {
      pollCount++
      if (pollCount > maxPolls) {
        msg._executing = false
        msg._failed = true
        msg._error_msg = '任务执行超时'
        msg._status_text = '执行超时'
        saveMessageState(msg)
        return
      }
      const res = await api.profitShare.status(taskId)
      const data = res.data || res
      if (!data) {
        setTimeout(poll, 2000)
        return
      }
      msg._progress = Math.round(data.progress || 0)
      msg._status_text = statusTextMap[data.status] || '执行中...'

      if (data.status === 'completed') {
        msg._executing = false
        msg._done = true
        msg._progress = 100
        msg._status_text = '执行完成'
        msg._download_url = `/api/download/${taskId}`
        saveMessageState(msg)
        emitPetEvent('file_ready', { type: 'profit_share', label: msg.tool_data?.org_no ? `代理商${msg.tool_data.org_no}` : '分润文件' })
        ElMessageBox.confirm(
          '分润导出任务已完成，是否立即下载文件？',
          '下载确认',
          { confirmButtonText: '立即下载', cancelButtonText: '稍后下载', type: 'success' }
        ).then(() => downloadFile(msg._download_url)).catch(() => {})
        const td = msg.tool_data
        const summary = data.total_rows != null && data.success_count != null
          ? `\n- 订单总数：${data.total_rows}\n- 成功：${data.success_count}，失败：${data.failure_count || 0}`
          : ''
        const feedbackContent = `✅ 代理商 **${td.org_no}** 的分润导出已完成！\n\n- 任务ID：\`${taskId}\`\n- 时间范围：${td.start_time} ~ ${td.end_time}${summary}\n\n可点击上方卡片下载文件，或前往"导出中心 → 分润导出"查看历史记录。`
        pushAssistantFeedback(feedbackContent)
        return
      }
      if (['failed', 'cancelled', 'manual_cancelled'].includes(data.status)) {
        msg._executing = false
        if (data.status === 'failed') {
          msg._failed = true
          msg._error_msg = data.error_message || '执行失败'
          msg._status_text = '执行失败'
          const td = msg.tool_data
          pushAssistantFeedback(`❌ 代理商 **${td.org_no}** 的分润导出执行失败\n\n**错误信息：** ${msg._error_msg}`)
        } else {
          msg._status_text = statusTextMap[data.status] || '已终止'
        }
        saveMessageState(msg)
        return
      }
      setTimeout(poll, 1500)
    } catch (e) {
      msg._executing = false
      msg._failed = true
      msg._error_msg = '轮询任务状态失败: ' + (e.message || '未知错误')
      msg._status_text = '轮询失败'
      saveMessageState(msg)
    }
  }
  poll()
}

// 推送助手反馈消息（持久化 + 渲染）
async function pushAssistantFeedback(content) {
  let feedbackId = Date.now()
  try {
    const fbRes = await api.ai.createMessage(currentChatId.value, { content })
    feedbackId = fbRes.data?.id || feedbackId
  } catch {}
  messages.value.push({ id: feedbackId, role: 'assistant', content })
  await nextTick()
  scrollToBottom()
}

async function fetchActiveModels() {
  try {
    const res = await api.ai.getActiveModels()
    activeModels.value = res.data || res || []
    canSwitchModel.value = res.can_switch_model || false
  } catch {
    activeModels.value = []
    canSwitchModel.value = false
  }
}

async function fetchAgentMemoryCount(agentId) {
  if (!agentId) {
    agentMemoryCount.value = 0
    return
  }
  try {
    const res = await api.agent.getMemories(agentId)
    agentMemoryCount.value = (res.data || []).length
  } catch {
    agentMemoryCount.value = 0
  }
}

async function fetchAgents() {
  try {
    const res = await api.agent.list()
    const agents = (res.data || []).filter(a => a.agent_role !== 'supervisor')  // 过滤掉监督者，只显示可对话的Agent
    canSwitchAgent.value = res.can_switch_agent || false
    availableAgents.value = agents
    // 设置默认Agent
    const defaultAgent = agents.find(a => a.is_default)
    if (defaultAgent) {
      selectedAgent.value = defaultAgent
      fetchAgentMemoryCount(defaultAgent.id)
    }
  } catch {
    availableAgents.value = []
    canSwitchAgent.value = false
    agentMemoryCount.value = 0
  }
}

function selectDropdownAgent(command) {
  const agent = availableAgents.value.find(a => a.id === command)
  if (agent) {
    selectedAgent.value = agent
    fetchAgentMemoryCount(agent.id)
    // 更新当前会话的agent_id关联
    if (currentChatId.value) {
      const chat = chats.value.find(c => c.id === currentChatId.value)
      if (chat) {
        chat.agent_id = agent.id
      }
      api.ai.updateChat(currentChatId.value, { agent_id: agent.id }).catch(() => {})
    }
  }
}

function handleInputChange(val) {
  // Detect @ trigger in input
  const text = inputText.value
  // Get cursor position from the actual textarea DOM element
  let cursorPos = text.length
  try {
    const textareaEl = inputRef.value?.$el?.querySelector('textarea') || inputRef.value?.textarea
    if (textareaEl) {
      cursorPos = textareaEl.selectionStart
    }
  } catch {}
  // Find the last @ before cursor
  const textBeforeCursor = text.substring(0, cursorPos)
  const lastAt = textBeforeCursor.lastIndexOf('@')
  if (lastAt >= 0) {
    // Check if there's a space between @ and cursor (means @ is not active)
    const afterAt = textBeforeCursor.substring(lastAt + 1)
    if (!afterAt.includes(' ') && !afterAt.includes('\n')) {
      mentionSearch.value = afterAt
      mentionTriggerIndex.value = lastAt
      mentionPopupVisible.value = canSwitchModel.value  // 只有有模型切换权限时才显示@mention
      return
    }
  }
  mentionPopupVisible.value = false
  mentionSearch.value = ''
  mentionTriggerIndex.value = -1
}

function handleInputBlur() {
  // Delay closing to allow mousedown on mention items to fire first
  setTimeout(() => {
    mentionPopupVisible.value = false
    mentionSearch.value = ''
    mentionTriggerIndex.value = -1
  }, 200)
}

function selectMentionModel(model) {
  selectedModel.value = model
  // 更新当前会话的model_id关联
  if (currentChatId.value) {
    const chat = chats.value.find(c => c.id === currentChatId.value)
    if (chat) {
      chat.model_id = model?.id || null
    }
    api.ai.updateChat(currentChatId.value, { model_id: model?.id || null }).catch(() => {})
  }
  // Remove @... from input text and don't add model name to text
  // The model is shown as a tag above the input instead
  if (mentionTriggerIndex.value >= 0) {
    const text = inputText.value
    const beforeAt = text.substring(0, mentionTriggerIndex.value)
    // Find end of @query (until space, newline, or end)
    const afterAt = text.substring(mentionTriggerIndex.value + 1)
    const match = afterAt.match(/^[^\s]+/)
    const afterMention = match ? text.substring(mentionTriggerIndex.value + 1 + match[0].length) : text.substring(mentionTriggerIndex.value + 1)
    inputText.value = beforeAt + afterMention
  }
  mentionPopupVisible.value = false
  mentionSearch.value = ''
  mentionTriggerIndex.value = -1
  // Refocus the input
  nextTick(() => {
    const textareaEl = inputRef.value?.$el?.querySelector('textarea') || inputRef.value?.textarea
    if (textareaEl) textareaEl.focus()
  })
}

function removeSelectedModel() {
  selectedModel.value = null
  // 更新当前会话的model_id关联
  if (currentChatId.value) {
    const chat = chats.value.find(c => c.id === currentChatId.value)
    if (chat) {
      chat.model_id = null
    }
    api.ai.updateChat(currentChatId.value, { model_id: null }).catch(() => {})
  }
}

function handleMentionKeydown(e) {
  if (mentionPopupVisible.value && filteredModels.value.length > 0) {
    if (e.key === 'Escape') {
      mentionPopupVisible.value = false
      e.preventDefault()
      return true
    }
  }
  return false
}

onMounted(async () => {
  loadSharePermission()
  await fetchChats()
  fetchActiveModels()
  fetchAgents()
  fetchUploadFormats()
  const queryChatId = Number(route.query.chat)
  if (queryChatId && !Number.isNaN(queryChatId)) {
    selectChat(queryChatId)
  }
})

// 页面被keep-alive缓存，从系统配置等其他页面切回时自动刷新模型配置
// 确保深度思考、流式输出等开关的变更即时生效，无需刷新整个页面
let modelsActivatedOnce = false
onActivated(() => {
  // 首次激活时onMounted刚拉取过，跳过
  if (!modelsActivatedOnce) {
    modelsActivatedOnce = true
    return
  }
  const prevSelectedId = selectedModel.value?.id || null
  const hadModel = !!selectedModel.value
  fetchActiveModels().then(() => {
    if (hadModel && prevSelectedId) {
      // 将选中模型重新关联到最新配置对象（其enable_thinking等属性可能已变更）
      selectedModel.value = activeModels.value.find(m => m.id === prevSelectedId) || null
    }
  }).catch(() => {})
})
</script>

<style scoped>
.ai-chat {
  display: flex;
  height: calc(100vh - 120px);
  background: #fff;
  border-radius: 8px;
  overflow: hidden;
  border: 1px solid #eef2f7;
}

.chat-sidebar {
  position: relative;
  width: 260px;
  border-right: 1px solid #eef2f7;
  display: flex;
  flex-direction: column;
  background: #fafbfc;
  transition: width 0.3s cubic-bezier(0.4, 0, 0.2, 1), border-color 0.3s;
  flex-shrink: 0;
  overflow: hidden;
}

.chat-sidebar.collapsed {
  width: 0;
  border-right-color: transparent;
}

.chat-sidebar.collapsed .sidebar-header,
.chat-sidebar.collapsed .chat-list,
.chat-sidebar.collapsed .sidebar-collapse-toggle {
  opacity: 0;
  pointer-events: none;
}

.sidebar-header {
  padding: 16px;
  border-bottom: 1px solid #eef2f7;
}

.chat-list {
  flex: 1;
  overflow-y: auto;
  padding: 8px;
}

.chat-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 12px;
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.2s;
  margin-bottom: 4px;
}

.chat-item:hover {
  background: #f0f2f5;
}

.chat-item.active {
  background: var(--primary-color, #409eff);
  color: #fff;
}

.chat-item.active .chat-item-del {
  color: rgba(255,255,255,0.7);
}

.chat-item-title {
  flex: 1;
  font-size: 13px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.chat-item-del {
  opacity: 0;
  transition: opacity 0.2s;
}

.chat-item:hover .chat-item-del {
  opacity: 1;
}

/* 侧边栏折叠按钮（展开态，固定在侧边栏右下角） */
.sidebar-collapse-toggle {
  position: absolute;
  right: -12px;
  top: 50%;
  transform: translateY(-50%);
  z-index: 10;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 48px;
  padding: 0;
  border: 1px solid #eef2f7;
  border-radius: 0 10px 10px 0;
  background: #fafbfc;
  color: #909399;
  cursor: pointer;
  font-size: 13px;
  transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1);
}

.sidebar-collapse-toggle:hover {
  background: var(--primary-color, #409eff);
  border-color: var(--primary-color, #409eff);
  color: #fff;
  width: 28px;
}

.sidebar-collapse-toggle > i {
  transition: transform 0.4s cubic-bezier(0.34, 1.56, 0.64, 1);
}

/* 折叠态：浮动展开按钮（贴在 chat-main 左上角） */
.sidebar-expand-fab {
  position: absolute;
  left: 12px;
  top: 16px;
  z-index: 20;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 38px;
  height: 38px;
  padding: 0;
  border: none;
  border-radius: 11px;
  background: var(--primary-color, #409eff);
  color: #fff;
  cursor: pointer;
  font-size: 15px;
  box-shadow: 0 4px 14px rgba(0, 0, 0, 0.12);
  transition: all 0.28s cubic-bezier(0.4, 0, 0.2, 1);
}

.sidebar-expand-fab::before {
  content: '';
  position: absolute;
  inset: 0;
  border-radius: inherit;
  background: #fff;
  opacity: 0;
  transform: scale(0.7);
  transition: all 0.28s cubic-bezier(0.4, 0, 0.2, 1);
}

.sidebar-expand-fab > i {
  position: relative;
  z-index: 1;
  transition: transform 0.4s cubic-bezier(0.34, 1.56, 0.64, 1);
}

.sidebar-expand-fab:hover {
  transform: translateY(-2px);
  box-shadow: 0 8px 22px rgba(0, 0, 0, 0.18);
  filter: brightness(1.08);
}

.sidebar-expand-fab:hover::before {
  opacity: 0.15;
  transform: scale(1);
}

.sidebar-expand-fab:hover > i {
  transform: translateX(2px);
}

.sidebar-expand-fab:active {
  transform: translateY(0) scale(0.94);
}

.chat-main {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-width: 0;
  position: relative;
}

.chat-welcome {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  color: #909399;
}

.welcome-icon {
  font-size: 48px;
  color: var(--primary-color, #409eff);
  margin-bottom: 16px;
}

.chat-welcome h2 {
  color: #303133;
  margin: 0 0 8px;
}

.chat-welcome p {
  margin: 0 0 24px;
}

.quick-actions {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}

.messages-area {
  flex: 1;
  overflow-y: auto;
  padding: 20px 24px;
}

.message {
  display: flex;
  gap: 12px;
  margin-bottom: 20px;
}

.message.user {
  flex-direction: row-reverse;
}

.message-avatar {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  font-size: 14px;
  overflow: hidden;
}

.message-avatar-img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}

.message.user .message-avatar {
  background: var(--primary-color, #409eff);
  color: #fff;
}

.message.assistant .message-avatar {
  background: #f0f2f5;
  color: #606266;
}

.message-content {
  max-width: 70%;
  position: relative;
}

.message-content.full-width {
  max-width: 100%;
}

/* 消息发送时间 */
.message-time {
  font-size: 11px;
  color: #b0b5bd;
  margin-bottom: 4px;
  padding-left: 2px;
}

.message.user .message-time {
  text-align: right;
  padding-right: 2px;
}

/* 消息操作按钮（悬浮显示） */
.message-actions {
  position: absolute;
  top: 4px;
  right: 4px;
  z-index: 10;
  opacity: 0.8;
  transition: opacity 0.2s;
}

.message-actions:hover {
  opacity: 1;
}

.msg-action-btn {
  color: #909399;
  padding: 2px 4px;
  font-size: 12px;
  min-height: auto;
}

.msg-action-btn:hover {
  color: var(--primary-color, #409eff);
}

.msg-action-btn.delete-btn:hover {
  color: #f56c6c;
}

/* 重试按钮 */
.message-meta {
  display: flex;
  gap: 12px;
  margin-top: 6px;
  padding-left: 16px;
  font-size: 11px;
  color: #b0b5bd;
}

.message-meta i {
  margin-right: 3px;
  font-size: 10px;
}

.message-supervision {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  margin-top: 6px;
  padding: 3px 10px;
  border-radius: 4px;
  font-size: 12px;
  background: rgba(64, 158, 255, 0.1);
  color: #409eff;
  cursor: pointer;
  user-select: none;
}

.message-supervision:hover {
  background: rgba(64, 158, 255, 0.15);
}

.message-supervision.supervision-flagged {
  background: rgba(245, 108, 108, 0.1);
  color: #f56c6c;
}

.message-supervision.supervision-flagged:hover {
  background: rgba(245, 108, 108, 0.15);
}

.message-supervision i {
  font-size: 12px;
}

.review-toggle {
  margin-left: 4px;
  transition: transform 0.2s;
}

/* 复核详情面板 */
.review-detail-panel {
  margin-top: 8px;
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  overflow: hidden;
  background: #fafafa;
}

.review-record {
  border-bottom: 1px solid #e4e7ed;
}

.review-record:last-child {
  border-bottom: none;
}

.review-record-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px;
  background: #f0f2f5;
  border-bottom: 1px solid #e4e7ed;
}

.review-round {
  font-weight: 600;
  font-size: 13px;
  color: #303133;
}

.review-time {
  margin-left: auto;
  font-size: 12px;
  color: #909399;
}

.review-record-body {
  padding: 12px 14px;
}

.review-section {
  margin-bottom: 12px;
}

.review-section:last-child {
  margin-bottom: 0;
}

.review-section-title {
  font-size: 12px;
  font-weight: 600;
  color: #606266;
  margin-bottom: 6px;
  display: flex;
  align-items: center;
  gap: 6px;
}

.review-section-title i {
  color: #909399;
  font-size: 11px;
}

.review-section-content {
  font-size: 13px;
  color: #303133;
  line-height: 1.6;
  padding: 8px 12px;
  background: #fff;
  border-radius: 6px;
  border: 1px solid #ebeef5;
  white-space: pre-wrap;
  word-break: break-all;
  max-height: 200px;
  overflow-y: auto;
}

.review-feedback {
  margin-top: 8px;
  padding-top: 8px;
  border-top: 1px dashed #e4e7ed;
}

.review-section-content.feedback-approved {
  background: #f0f9eb;
  border-color: #e1f3d8;
  color: #67c23a;
}

.review-section-content.feedback-retry {
  background: #fdf6ec;
  border-color: #faecd8;
  color: #e6a23c;
}

.review-section-content.feedback-flagged {
  background: #fef0f0;
  border-color: #fde2e2;
  color: #f56c6c;
}

.cache-info {
  color: #67c23a;
}

.headroom-info {
  color: #e6a23c;
}

.headroom-success {
  color: #67c23a;
}

.headroom-none {
  color: #c0c4cc;
}

.message-retry {
  margin-top: 4px;
  padding-left: 16px;
}

.retry-btn {
  color: #909399;
  font-size: 12px;
  padding: 2px 4px;
  min-height: auto;
}

.retry-btn:hover {
  color: var(--primary-color, #409eff);
}

.message.user .message-actions {
  right: 8px;
  top: 8px;
}

.message-text {
  padding: 10px 16px;
  border-radius: 12px;
  font-size: 14px;
  line-height: 1.6;
  word-break: break-word;
}

.message.user .message-text {
  background: var(--primary-color, #409eff);
  color: #fff;
  border-top-right-radius: 4px;
}

.message.assistant .message-text {
  background: #f4f6f8;
  color: #303133;
  border-top-left-radius: 4px;
}

/* ===== File Card Styles ===== */
.file-card {
  background: #fff;
  border: 2px solid #67c23a;
  border-radius: 12px;
  overflow: hidden;
  box-shadow: 0 2px 12px rgba(103, 194, 58, 0.15);
  max-width: 480px;
}

.file-card-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px;
  background: linear-gradient(135deg, #f0f9eb, #f5fcf0);
  border-bottom: 1px solid #d9f0be;
}

.file-icon {
  font-size: 16px;
  color: #67c23a;
}

.file-title {
  font-weight: 600;
  font-size: 13px;
  color: #303133;
}

.file-card-body {
  padding: 10px 14px;
}

.file-info-row {
  display: flex;
  gap: 16px;
  font-size: 12px;
  color: #606266;
  margin-bottom: 8px;
}

.file-info-row i {
  margin-right: 4px;
  color: #909399;
}

.file-columns {
  display: flex;
  flex-wrap: wrap;
}

/* ===== AI 生成文件卡片 ===== */
.generated-file-card .tool-card-body {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.generated-file-card .file-card {
  max-width: 100%;
}
.generated-image-preview {
  border: 1px solid #ebeef5;
  border-radius: 8px;
  overflow: hidden;
  background: #f5f7fa;
  max-width: 360px;
}
.generated-image-preview img {
  display: block;
  width: 100%;
  height: auto;
  max-height: 320px;
  object-fit: contain;
  cursor: zoom-in;
}
.generated-file-tip {
  margin: 0;
  font-size: 12px;
  color: #909399;
}

/* ===== Tool Card Styles ===== */
.tool-card {
  background: #fff;
  border: 2px solid #409eff;
  border-radius: 12px;
  overflow: hidden;
  box-shadow: 0 2px 12px rgba(64, 158, 255, 0.15);
  max-width: 500px;
}

.tool-card-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px 16px;
  background: linear-gradient(135deg, #ecf5ff, #f0f7ff);
  border-bottom: 1px solid #d9ecff;
}

.tool-icon {
  font-size: 16px;
  color: #409eff;
}

.tool-title {
  font-weight: 600;
  font-size: 14px;
  color: #303133;
}

/* 监督者评估标记 */
.supervisor-badge {
  margin-left: auto;
  font-size: 12px;
  padding: 2px 8px;
  border-radius: 4px;
  font-weight: 500;
}

.supervisor-approved {
  background: #f0f9eb;
  color: #67c23a;
  border: 1px solid #e1f3d8;
}

.supervisor-rejected {
  background: #fdf6ec;
  color: #e6a23c;
  border: 1px solid #faecd8;
}

/* 监督者评估意见 */
.supervisor-feedback {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  padding: 8px 12px;
  margin: 8px 0;
  background: #f4f4f5;
  border-radius: 6px;
  font-size: 12px;
  color: #909399;
  line-height: 1.5;
}

.supervisor-feedback i {
  color: #409eff;
  margin-top: 2px;
}

.tool-card-body {
  padding: 14px 16px;
}

.tool-confirm-msg {
  font-size: 13px;
  color: #606266;
  margin: 0 0 8px;
  line-height: 1.6;
}

.tool-warning {
  font-size: 12px;
  color: #e6a23c;
  margin: 0;
  display: flex;
  align-items: center;
  gap: 4px;
  background: #fdf6ec;
  padding: 6px 10px;
  border-radius: 6px;
}

.tool-card-actions {
  display: flex;
  gap: 8px;
  padding: 10px 16px;
  background: #fafbfc;
  border-top: 1px solid #eef2f7;
}

/* Tool Card States */
.tool-card.executing {
  border-color: #e6a23c;
  box-shadow: 0 2px 12px rgba(230, 162, 60, 0.2);
}

.tool-card.executing .tool-card-header {
  background: linear-gradient(135deg, #fdf6ec, #fcf5e0);
  border-bottom-color: #f0d9a6;
}

.tool-card.executing .tool-icon {
  color: #e6a23c;
}

.tool-card.done {
  border-color: #67c23a;
  box-shadow: 0 2px 12px rgba(103, 194, 58, 0.2);
}

.tool-card.done .tool-card-header {
  background: linear-gradient(135deg, #f0f9eb, #e5f7d5);
  border-bottom-color: #c2e09a;
}

.tool-card.done .tool-icon {
  color: #67c23a;
}

.tool-icon-success {
  color: #67c23a !important;
}

.tool-icon-error {
  color: #f56c6c !important;
}

.tool-card.failed {
  border-color: #f56c6c;
  box-shadow: 0 2px 12px rgba(245, 108, 108, 0.2);
}

.tool-card.failed .tool-card-header {
  background: linear-gradient(135deg, #fef0f0, #fde8e8);
  border-bottom-color: #f5c6c6;
}

.tool-card.failed .tool-icon {
  color: #f56c6c;
}

.tool-progress-info {
  margin: 0;
}

.tool-progress-text {
  font-size: 12px;
  color: #909399;
  margin-top: 4px;
  display: block;
}

.tool-download-link {
  margin: 8px 0 0;
  display: flex;
  align-items: center;
}

.tool-download-link a {
  color: #409eff;
  text-decoration: none;
  font-size: 13px;
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.tool-download-link a:hover {
  text-decoration: underline;
}

.tool-error-msg {
  font-size: 12px;
  color: #f56c6c;
  margin: 0;
  display: flex;
  align-items: flex-start;
  gap: 6px;
  background: #fef0f0;
  padding: 8px 12px;
  border-radius: 6px;
  flex-direction: column;
}

.error-msg-content {
  display: flex;
  flex-direction: column;
  gap: 6px;
  flex: 1;
}

.error-msg-text {
  line-height: 1.5;
}

.error-ai-suggestion {
  color: #409eff;
  background: #ecf5ff;
  padding: 6px 10px;
  border-radius: 4px;
  font-size: 12px;
  line-height: 1.5;
  display: flex;
  align-items: flex-start;
  gap: 4px;
}

.error-ai-suggestion i {
  margin-top: 2px;
  flex-shrink: 0;
}

/* ===== Select Card Styles ===== */
.tool-card.select-card {
  border-color: #e6a23c;
  box-shadow: 0 2px 12px rgba(230, 162, 60, 0.15);
  max-width: 600px;
}

.tool-card.select-card .tool-card-header {
  background: linear-gradient(135deg, #fdf6ec, #fcf5e0);
  border-bottom-color: #f0d9a6;
}

.tool-card.select-card .tool-icon {
  color: #e6a23c;
}

/* 已忽略状态 */
.tool-card.select-card.ignored {
  border-color: #c0c4cc;
  box-shadow: none;
  opacity: 0.65;
}

.tool-card.select-card.ignored .tool-card-header {
  background: linear-gradient(135deg, #f5f7fa, #edf0f5);
  border-bottom-color: #dcdfe6;
}

.tool-card.select-card.ignored .tool-icon {
  color: #c0c4cc !important;
}

.tool-card.select-card.ignored .select-option-item {
  cursor: not-allowed;
  opacity: 0.5;
  pointer-events: none;
}

.select-options-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin: 12px 0;
  max-height: 400px;
  overflow-y: auto;
}

.select-option-item {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 10px 14px;
  background: #f5f7fa;
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.2s;
  border: 1px solid transparent;
}

.select-option-item:hover {
  background: #ecf5ff;
  border-color: #b3d8ff;
}

.select-option-item input[type="checkbox"] {
  width: 16px;
  height: 16px;
  cursor: pointer;
  accent-color: var(--primary-color, #409eff);
  flex-shrink: 0;
  margin-top: 2px;
}

.select-option-name {
  font-weight: 500;
  font-size: 13px;
  color: #303133;
  flex: 1;
}

.select-option-desc {
  font-size: 12px;
  color: #909399;
  margin-left: auto;
  max-width: 200px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.select-option-detail {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-width: 0;
  gap: 4px;
}

.select-option-params {
  display: flex;
  flex-wrap: wrap;
  margin-top: 4px;
}

.select-option-query-info {
  display: flex;
  flex-wrap: wrap;
  margin-top: 4px;
}

/* 系统任务参数预览 */
.tool-params-preview {
  margin: 8px 0;
  padding: 8px 12px;
  background: #f5f7fa;
  border-radius: 6px;
  font-size: 13px;
}

.tool-param-row {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 4px;
}

.tool-param-row:last-child {
  margin-bottom: 0;
}

.tool-param-label {
  color: #606266;
  font-weight: 500;
  white-space: nowrap;
}

.tool-param-value {
  color: #303133;
}

/* 智能匹配查询卡片样式 */
.smart-query-card {
  border-left: 3px solid #409eff;
}

.smart-query-card.done {
  border-left-color: #67c23a;
  opacity: 0.85;
}

.smart-query-card.failed {
  border-left-color: #f56c6c;
}

.smart-match-info {
  margin-bottom: 12px;
}

.smart-match-tip {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  color: #606266;
  margin-bottom: 8px;
}

.smart-match-tip i {
  color: #67c23a;
}

.smart-match-script {
  background: #f5f7fa;
  border-radius: 6px;
  padding: 8px 12px;
  margin-bottom: 6px;
}

.smart-match-script-name {
  font-weight: 600;
  font-size: 14px;
  color: #303133;
  margin-bottom: 4px;
}

.smart-match-script-name i {
  color: #409eff;
  margin-right: 4px;
}

.smart-match-script-detail {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.smart-query-result {
  margin-top: 8px;
}

.smart-query-nodata {
  color: #909399;
  font-size: 13px;
  display: flex;
  align-items: center;
  gap: 6px;
}

/* 执行中状态（置灰） */
.tool-card.select-card.executing {
  border-color: #b0b5bd;
  box-shadow: 0 2px 8px rgba(176, 181, 189, 0.15);
}

.tool-card.select-card.executing .tool-card-header {
  background: linear-gradient(135deg, #f0f2f5, #e8eaef);
  border-bottom-color: #d0d3d9;
}

.tool-card.select-card.executing .tool-icon {
  color: #909399 !important;
}

.tool-card.select-card.executing .select-options-list {
  pointer-events: none;
  opacity: 0.4;
}

/* 执行完成状态（置灰） */
.tool-card.select-card.done {
  border-color: #c0c4cc;
  box-shadow: none;
  opacity: 0.75;
}

.tool-card.select-card.done .tool-card-header {
  background: linear-gradient(135deg, #f5f7fa, #edf0f5);
  border-bottom-color: #dcdfe6;
}

.tool-card.select-card.done .tool-icon {
  color: #909399 !important;
}

.tool-card.select-card.done .select-options-list {
  pointer-events: none;
  opacity: 0.4;
}

/* 执行失败状态 */
.tool-card.select-card.failed {
  border-color: #f56c6c;
  box-shadow: 0 2px 12px rgba(245, 108, 108, 0.15);
}

.tool-card.select-card.failed .tool-card-header {
  background: linear-gradient(135deg, #fef0f0, #fde2e2);
  border-bottom-color: #fbc4c4;
}

.tool-card.select-card.failed .tool-icon {
  color: #f56c6c !important;
}

.tool-card.select-card.failed .select-options-list {
  pointer-events: none;
  opacity: 0.4;
}

/* 参数确认卡片样式 */
.param-confirm-card {
  background: #fff;
  border: 2px solid #409eff;
  border-radius: 12px;
  overflow: hidden;
  box-shadow: 0 2px 12px rgba(64, 158, 255, 0.15);
  max-width: 480px;
}

.param-confirm-body {
  padding: 14px 16px;
}

.param-confirm-body .message-text {
  background: none;
  padding: 0;
  border-radius: 0;
}

.param-confirm-actions {
  display: flex;
  gap: 8px;
  padding: 10px 16px;
  background: #fafbfc;
  border-top: 1px solid #eef2f7;
}

/* 参数设置对话框样式 */
.param-dialog-body {
  max-height: 60vh;
  overflow-y: auto;
}

.param-section {
  margin-bottom: 16px;
}

.param-section:last-child {
  margin-bottom: 0;
}

.param-section-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 10px;
  padding-bottom: 8px;
  border-bottom: 1px solid #ebeef5;
}

.param-section-title i {
  color: #409eff;
}

.params-card {
  background: #f5f7fa;
  border-radius: 8px;
  padding: 12px;
}

.param-item {
  margin-bottom: 14px;
  padding-bottom: 14px;
  border-bottom: 1px dashed #e4e7ed;
}

.param-item:last-child {
  margin-bottom: 0;
  padding-bottom: 0;
  border-bottom: none;
}

.param-item-label {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 8px;
  flex-wrap: wrap;
}

.param-name-tag {
  font-size: 13px;
  font-weight: 500;
  color: #303133;
}

.param-item-control {
  padding-left: 4px;
}

.neq-param-control {
  display: flex;
  align-items: center;
  gap: 12px;
}

.neq-param-label {
  font-size: 13px;
  color: #606266;
  min-width: 60px;
}

/* 查询任务执行对话框样式 */
.query-dialog-body {
  min-height: 200px;
}

.query-script-info {
  margin-bottom: 16px;
}

.query-script-info-item {
  background: #fafafa;
  border: 1px solid #ebeef5;
  border-radius: 8px;
  padding: 12px 14px;
  margin-bottom: 8px;
}

.query-script-info-item:last-child {
  margin-bottom: 0;
}

.query-script-info-title {
  font-weight: 600;
  font-size: 14px;
  color: #303133;
  margin-bottom: 8px;
}

.query-script-info-title i {
  color: #409eff;
  margin-right: 6px;
}

.query-script-info-details {
  padding-left: 22px;
}

.query-info-row {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 4px;
  font-size: 13px;
}

.query-info-row:last-child {
  margin-bottom: 0;
}

.query-info-label {
  color: #606266;
  font-weight: 500;
  white-space: nowrap;
}

.query-info-desc {
  color: #909399;
  font-size: 12px;
}

.query-fields-row {
  flex-wrap: wrap;
  align-items: flex-start;
}

.query-fields-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 0;
  flex: 1;
}

.query-dialog-step {
  padding: 8px 0;
}

.query-dialog-hint {
  background: #ecf5ff;
  border: 1px solid #d9ecff;
  border-radius: 8px;
  padding: 12px 16px;
  margin-bottom: 16px;
  font-size: 13px;
  color: #409eff;
  line-height: 1.6;
}

.query-dialog-hint i {
  margin-right: 6px;
}

.query-upload-area {
  padding: 40px 20px;
  text-align: center;
  color: #909399;
}

.query-upload-icon {
  font-size: 48px;
  color: #c0c4cc;
  margin-bottom: 12px;
  display: block;
}

.query-upload-area p {
  margin: 4px 0;
  font-size: 14px;
}

.query-upload-area em {
  color: #409eff;
  font-style: normal;
}

.query-upload-tip {
  font-size: 12px !important;
  color: #c0c4cc;
}

.query-file-info {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px;
  background: #f0f9eb;
  border: 1px solid #d9f0be;
  border-radius: 8px;
  margin-bottom: 16px;
}

.query-file-info i {
  color: #67c23a;
  font-size: 16px;
}

.query-file-info span {
  flex: 1;
  font-weight: 500;
  font-size: 13px;
  color: #303133;
}

.query-parse-result {
  margin-bottom: 8px;
}

.query-columns-preview {
  margin-top: 12px;
}

.query-columns-label {
  font-size: 13px;
  color: #606266;
  font-weight: 500;
  display: block;
  margin-bottom: 8px;
}

/* ===== Input Area ===== */
.input-area {
  padding: 12px 20px 16px;
  border-top: 1px solid #eef2f7;
  background: #fff;
}

.input-wrapper {
  display: flex;
  flex-direction: column;
  gap: 6px;
  background: #f7f8fa;
  border: 1px solid #e4e7ed;
  border-radius: 12px;
  padding: 10px 12px 8px;
  transition: border-color 0.25s, box-shadow 0.25s;
}

.input-wrapper:focus-within {
  border-color: #409eff;
  box-shadow: 0 0 0 2px rgba(64, 158, 255, 0.12);
}

/* 监督者复核通过后的后续操作建议：置灰但可点击 */
.follow-up-suggestions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-top: 10px;
  padding: 0 2px;
}

.follow-up-label {
  font-size: 12px;
  color: #b1b6c0;
}

.follow-up-label i {
  margin-right: 2px;
  color: #c0c4cc;
}

.follow-up-chip {
  padding: 5px 12px;
  font-size: 12px;
  line-height: 1.4;
  color: #9aa0aa;
  background: #f5f6f8;
  border: 1px dashed #dcdfe6;
  border-radius: 14px;
  cursor: pointer;
  transition: color 0.2s, background 0.2s, border-color 0.2s;
}

.follow-up-chip:hover {
  color: #409eff;
  background: #ecf5ff;
  border-color: #b3d8ff;
}

.follow-up-chip:disabled {
  cursor: not-allowed;
  opacity: 0.6;
}

.file-attachment-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  align-self: stretch;
}

.file-attachment {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 6px 10px;
  background: #f0f9eb;
  border: 1px solid #d9f0be;
  border-radius: 6px;
  font-size: 12px;
  color: #606266;
  align-self: flex-start;
}

.file-attachment > i:first-child {
  color: #67c23a;
  font-size: 14px;
}

.file-name {
  font-weight: 500;
  max-width: 200px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.file-info {
  color: #909399;
}

.file-remove {
  cursor: pointer;
  color: #c0c4cc;
  transition: color 0.2s;
}

.file-remove:hover {
  color: #f56c6c;
}

.input-bottom-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 0 2px;
}

/* 上下文用量指示器 */
.context-indicator {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 8px;
  border-radius: 9px;
  background: #f5f7fa;
  border: 1px solid #eef2f7;
  font-size: 11px;
  color: #909399;
  transition: all 0.25s ease;
  max-width: 220px;
}

.context-indicator .ctx-icon {
  font-size: 12px;
  color: #909399;
  flex-shrink: 0;
}

.context-indicator .ctx-body {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
}

.context-indicator .ctx-bar {
  width: 56px;
  height: 5px;
  border-radius: 3px;
  background: #e4e7ed;
  overflow: hidden;
  flex-shrink: 0;
}

.context-indicator .ctx-bar-fill {
  height: 100%;
  border-radius: 3px;
  background: #67c23a;
  transition: width 0.4s cubic-bezier(0.4, 0, 0.2, 1), background 0.3s;
}

.context-indicator .ctx-text {
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
  font-weight: 500;
}

.context-indicator .ctx-compress-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 20px;
  height: 20px;
  padding: 0;
  border: none;
  border-radius: 50%;
  background: transparent;
  color: inherit;
  cursor: pointer;
  font-size: 10px;
  flex-shrink: 0;
  transition: all 0.2s;
}

.context-indicator .ctx-compress-btn:hover {
  background: rgba(0, 0, 0, 0.08);
  transform: scale(1.1);
}

/* 状态色 */
.context-indicator.is-normal .ctx-bar-fill { background: #67c23a; }
.context-indicator.is-normal .ctx-icon { color: #67c23a; }

.context-indicator.is-warning {
  background: #fdf6ec;
  border-color: #faecd8;
  color: #e6a23c;
}
.context-indicator.is-warning .ctx-bar-fill { background: #e6a23c; }
.context-indicator.is-warning .ctx-icon { color: #e6a23c; }

.context-indicator.is-danger {
  background: #fef0f0;
  border-color: #fde2e2;
  color: #f56c6c;
  animation: ctx-pulse 1.6s ease-in-out infinite;
}
.context-indicator.is-danger .ctx-bar-fill { background: #f56c6c; }
.context-indicator.is-danger .ctx-icon { color: #f56c6c; }
.context-indicator.is-danger .ctx-compress-btn:hover {
  background: #f56c6c;
  color: #fff;
}

@keyframes ctx-pulse {
  0%, 100% { box-shadow: 0 0 0 0 rgba(245, 108, 108, 0.3); }
  50% { box-shadow: 0 0 0 4px rgba(245, 108, 108, 0); }
}

.input-text-wrapper {
  flex: 1;
  position: relative;
}

.input-text-wrapper :deep(.el-textarea__inner) {
  border-radius: 8px;
  border: none;
  background: transparent;
  padding: 4px 0;
  box-shadow: none !important;
}

.input-text-wrapper :deep(.el-textarea__inner):focus {
  border: none;
  box-shadow: none !important;
}

/* 输入统计栏 */
.input-stats-bar {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 4px 0;
  font-size: 12px;
  color: #909399;
}
.input-stats-bar .stat-item {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}
.input-stats-bar .stat-item i {
  font-size: 11px;
}
.input-stats-bar .headroom-will-compress {
  color: #34d399;
}
.input-stats-bar .headroom-no-compress {
  color: #c0c4cc;
}

/* 模型下拉选择 */
.model-dropdown {
  flex-shrink: 0;
}

.model-dropdown-trigger {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 8px 3px 6px;
  background: transparent;
  border: none;
  border-radius: 14px;
  cursor: pointer;
  transition: all 0.2s ease;
  white-space: nowrap;
  height: 28px;
  box-sizing: border-box;
  font-size: 12px;
  color: #a0a4ad;
  user-select: none;
}

.model-dropdown-trigger:hover {
  background: rgba(64, 158, 255, 0.06);
  color: #409eff;
}

.model-dropdown-trigger.model-selected {
  background: rgba(82, 155, 46, 0.06);
  color: #529b2e;
}

.model-dropdown-trigger.model-selected:hover {
  background: rgba(82, 155, 46, 0.12);
  color: #3d7a22;
}

.model-dropdown-trigger .fa-robot {
  font-size: 12px;
  transition: color 0.2s;
}

.model-dropdown-trigger.model-selected .fa-robot {
  color: #529b2e;
}

.model-dropdown-label {
  font-size: 11px;
  font-weight: 500;
  max-width: 80px;
  overflow: hidden;
  text-overflow: ellipsis;
  line-height: 1;
}

/* Agent dropdown styles */
.agent-dropdown-trigger {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 8px 3px 6px;
  background: transparent;
  border: none;
  border-radius: 14px;
  cursor: pointer;
  transition: all 0.2s ease;
  white-space: nowrap;
  height: 28px;
  box-sizing: border-box;
  font-size: 12px;
  color: #a0a4ad;
  user-select: none;
}

.agent-dropdown-trigger:hover {
  background: rgba(144, 147, 153, 0.06);
  color: #909399;
}

.agent-dropdown-trigger.agent-selected {
  background: rgba(230, 162, 60, 0.06);
  color: #e6a23c;
}

.agent-dropdown-trigger.agent-selected:hover {
  background: rgba(230, 162, 60, 0.12);
  color: #cf9236;
}

.agent-dropdown-trigger .fa-user-tie {
  font-size: 12px;
  transition: color 0.2s;
}

.agent-dropdown-trigger.agent-selected .fa-user-tie {
  color: #e6a23c;
}

.agent-dropdown-label {
  font-size: 11px;
  font-weight: 500;
  max-width: 80px;
  overflow: hidden;
  text-overflow: ellipsis;
  line-height: 1;
}

.agent-memory-badge {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  font-size: 10px;
  font-weight: 600;
  color: #9b59b6;
  background: rgba(155, 89, 182, 0.1);
  padding: 1px 5px;
  border-radius: 8px;
  line-height: 1.2;
  white-space: nowrap;
}

.agent-memory-badge .fa-brain {
  font-size: 9px;
}

.agent-dropdown-arrow {
  font-size: 10px;
  transition: transform 0.2s;
}

.agent-dropdown-trigger:hover .agent-dropdown-arrow {
  transform: translateY(1px);
}

.agent-dropdown-menu {
  padding: 4px 0;
  min-width: 180px;
}

.agent-option {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 4px 0;
}

.agent-option .fa-user-tie {
  color: #909399;
  font-size: 14px;
}

.agent-option-name {
  font-weight: 500;
  color: #303133;
}

.agent-option-desc {
  color: #909399;
  font-size: 12px;
  margin-left: 4px;
}

.model-dropdown-trigger.model-selected .model-dropdown-label {
  color: #529b2e;
}

.model-dropdown-arrow {
  font-size: 8px;
  opacity: 0.5;
  transition: transform 0.2s, opacity 0.2s;
}

.model-dropdown-trigger:hover .model-dropdown-arrow {
  opacity: 0.8;
}

.model-option {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  min-width: 240px;
  padding: 2px 0;
}

.model-option .fa-robot,
.model-option .fa-magic {
  font-size: 13px;
  color: #909399;
  width: 18px;
  text-align: center;
}

.model-option-name {
  font-weight: 500;
  font-size: 13px;
  color: #303133;
}

.model-option-desc {
  font-size: 11px;
  color: #b0b5bd;
  margin-left: auto;
  max-width: 130px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.model-option .fa-bolt,
.model-option .fa-brain {
  font-size: 11px;
}

.model-dropdown-menu .el-dropdown-menu__item {
  padding: 8px 14px;
  border-radius: 8px;
  margin: 2px 4px;
  transition: background 0.15s;
}

.model-dropdown-menu .el-dropdown-menu__item.is-active {
  color: #529b2e;
  font-weight: 600;
  background: #f0f9eb;
}

.model-dropdown-menu .el-dropdown-menu__item.is-active .model-option-name {
  color: #529b2e;
}

.model-dropdown-menu .el-dropdown-menu__item.is-active .fa-robot,
.model-dropdown-menu .el-dropdown-menu__item.is-active .fa-magic {
  color: #529b2e;
}

.model-tag-bar {
  display: flex;
  align-items: center;
  padding: 2px 0;
}

.model-tag-bar .el-tag {
  font-size: 12px;
  border-radius: 6px;
}

/* 绿色标签内的厂商logo加白底，保证深色logo可见 */
.model-tag-bar .provider-logo {
  background: rgba(255, 255, 255, 0.92);
  border-radius: 4px;
  padding: 2px;
}

/* 自带完整底色的logo（如sub2api/agnes）无需白底 */
.model-tag-bar .provider-logo:has(.logo-self-bg) {
  background: transparent;
  padding: 0;
}

.thinking-badge {
  margin-left: 6px;
  color: #a78bfa;
  font-size: 12px;
}

.headroom-badge {
  margin-left: 6px;
  color: #34d399;
  font-size: 12px;
}

.input-buttons {
  display: flex;
  gap: 4px;
  align-items: center;
  margin-left: auto;
}

.input-buttons .el-button {
  border-radius: 6px;
  width: 32px;
  height: 32px;
  padding: 0;
}

.input-buttons .el-button--primary {
  width: 36px;
  height: 32px;
}

.input-buttons .el-button .fas {
  font-size: 13px;
}

/* 录音动画 */
@keyframes pulse-recording {
  0% { box-shadow: 0 0 0 0 rgba(245, 108, 108, 0.4); }
  70% { box-shadow: 0 0 0 8px rgba(245, 108, 108, 0); }
  100% { box-shadow: 0 0 0 0 rgba(245, 108, 108, 0); }
}

.input-buttons .el-button--danger.is-recording {
  animation: pulse-recording 1.5s infinite;
}

/* 终止按钮脉冲动画 */
@keyframes pulse-abort {
  0% { box-shadow: 0 0 0 0 rgba(245, 108, 108, 0.5); }
  70% { box-shadow: 0 0 0 6px rgba(245, 108, 108, 0); }
  100% { box-shadow: 0 0 0 0 rgba(245, 108, 108, 0); }
}

.input-buttons .el-button--danger:not(.is-recording) {
  animation: pulse-abort 1.5s infinite;
}

/* Markdown 渲染样式 */
.message.assistant .message-text :deep(h1),
.message.assistant .message-text :deep(h2),
.message.assistant .message-text :deep(h3),
.message.assistant .message-text :deep(h4) {
  margin: 12px 0 8px;
  font-weight: 600;
  color: #1a1a2e;
}

.message.assistant .message-text :deep(h1) { font-size: 1.4em; }
.message.assistant .message-text :deep(h2) { font-size: 1.25em; }
.message.assistant .message-text :deep(h3) { font-size: 1.1em; }

.message.assistant .message-text :deep(p) {
  margin: 6px 0;
  line-height: 1.7;
}

.message.assistant .message-text :deep(ul),
.message.assistant .message-text :deep(ol) {
  padding-left: 20px;
  margin: 6px 0;
}

.message.assistant .message-text :deep(li) {
  margin: 3px 0;
  line-height: 1.6;
}

.message.assistant .message-text :deep(blockquote) {
  border-left: 4px solid var(--primary-color, #409eff);
  padding: 8px 12px;
  margin: 8px 0;
  background: rgba(64, 158, 255, 0.06);
  border-radius: 0 6px 6px 0;
  color: #606266;
}

.message.assistant .message-text :deep(table) {
  border-collapse: collapse;
  width: 100%;
  margin: 8px 0;
  font-size: 13px;
}

.message.assistant .message-text :deep(th),
.message.assistant .message-text :deep(td) {
  border: 1px solid #dcdfe6;
  padding: 6px 10px;
  text-align: left;
}

.message.assistant .message-text :deep(th) {
  background: #f0f2f5;
  font-weight: 600;
}

.message.assistant .message-text :deep(hr) {
  border: none;
  border-top: 1px solid #dcdfe6;
  margin: 12px 0;
}

.message.assistant .message-text :deep(a) {
  color: var(--primary-color, #409eff);
  text-decoration: none;
}

.message.assistant .message-text :deep(a:hover) {
  text-decoration: underline;
}

.message.assistant .message-text :deep(pre) {
  background: #1e1e2e;
  color: #cdd6f4;
  padding: 14px;
  border-radius: 8px;
  overflow-x: auto;
  margin: 10px 0;
  font-size: 13px;
  line-height: 1.5;
  position: relative;
}

.message.assistant .message-text :deep(pre code) {
  background: none;
  padding: 0;
  color: inherit;
  font-size: inherit;
  line-height: inherit;
}

.message.assistant .message-text :deep(code) {
  background: rgba(64, 158, 255, 0.1);
  color: #409eff;
  padding: 2px 6px;
  border-radius: 4px;
  font-size: 13px;
  font-family: 'Consolas', 'Monaco', 'Courier New', monospace;
}

.message.assistant .message-text :deep(strong) {
  color: #1a1a2e;
  font-weight: 600;
}

.message.assistant .message-text :deep(em) {
  color: #606266;
}

/* ===== 打字波浪指示器 ===== */
.typing-wave {
  display: flex;
  align-items: center;
  gap: 3px;
  padding: 14px 18px;
}

.typing-wave span {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: linear-gradient(135deg, #409eff, #79bbff);
  animation: wave 1.5s ease-in-out infinite;
}

.typing-wave span:nth-child(1) { animation-delay: 0s; }
.typing-wave span:nth-child(2) { animation-delay: 0.1s; }
.typing-wave span:nth-child(3) { animation-delay: 0.2s; }
.typing-wave span:nth-child(4) { animation-delay: 0.3s; }
.typing-wave span:nth-child(5) { animation-delay: 0.4s; }

@keyframes wave {
  0%, 100% {
    transform: scaleY(0.5);
    opacity: 0.4;
  }
  50% {
    transform: scaleY(1.5);
    opacity: 1;
  }
}

/* ===== 排队消息样式 ===== */
.queued-slide-in {
  animation: queued-slide 0.4s cubic-bezier(0.34, 1.56, 0.64, 1);
}

@keyframes queued-slide {
  0% {
    opacity: 0;
    transform: translateY(20px) scale(0.95);
  }
  100% {
    opacity: 1;
    transform: translateY(0) scale(1);
  }
}

.queued-avatar-pulse {
  animation: avatar-pulse 2s ease-in-out infinite;
}

@keyframes avatar-pulse {
  0%, 100% { box-shadow: 0 0 0 0 rgba(230, 162, 60, 0.3); }
  50% { box-shadow: 0 0 0 8px rgba(230, 162, 60, 0); }
}

.queued-msg-card {
  background: linear-gradient(135deg, #fdf6ec 0%, #fef3e0 100%);
  border: 1px solid #fde8c0;
  border-radius: 12px;
  padding: 12px 16px;
  max-width: 420px;
  position: relative;
  overflow: hidden;
}

.queued-msg-card::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  width: 4px;
  height: 100%;
  background: linear-gradient(180deg, #e6a23c, #f0c78a);
  border-radius: 4px 0 0 4px;
}

.queued-badge {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 10px;
  background: linear-gradient(135deg, #e6a23c, #f0c78a);
  color: #fff;
  border-radius: 20px;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.5px;
  margin-bottom: 8px;
  animation: badge-glow 2s ease-in-out infinite;
}

@keyframes badge-glow {
  0%, 100% { box-shadow: 0 1px 4px rgba(230, 162, 60, 0.3); }
  50% { box-shadow: 0 2px 12px rgba(230, 162, 60, 0.5); }
}

.queued-text {
  font-size: 13px;
  color: #8b6914;
  line-height: 1.5;
  margin-bottom: 8px;
  word-break: break-all;
}

.queued-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.queued-hint {
  font-size: 11px;
  color: #b8860b;
  display: flex;
  align-items: center;
  gap: 4px;
  animation: hint-bounce 2s ease-in-out infinite;
}

@keyframes hint-bounce {
  0%, 100% { transform: translateY(0); }
  50% { transform: translateY(2px); }
}

.queued-actions {
  display: flex;
  gap: 4px;
}

.queued-edit-btn {
  color: #b8860b !important;
  font-size: 12px;
  padding: 2px 8px;
  border-radius: 6px;
  transition: all 0.2s;
}

.queued-edit-btn:hover {
  background: rgba(184, 134, 11, 0.12) !important;
  color: #e6a23c !important;
}

.queued-cancel-btn {
  color: #c0840a !important;
  font-size: 12px;
  padding: 2px 8px;
  border-radius: 6px;
  transition: all 0.2s;
}

.queued-cancel-btn:hover {
  background: rgba(192, 132, 10, 0.12) !important;
  color: #e65100 !important;
}

.queued-save-btn {
  color: #67c23a !important;
  font-size: 12px;
  padding: 2px 8px;
  border-radius: 6px;
  transition: all 0.2s;
}

.queued-save-btn:hover {
  background: rgba(103, 194, 58, 0.12) !important;
  color: #529b2e !important;
}

.queued-edit-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 8px;
}

.queued-edit-hint {
  font-size: 11px;
  color: #b8860b;
}

:deep(.queued-msg-card .el-textarea__inner) {
  background: rgba(255, 255, 255, 0.7);
  border: 1px solid #fde8c0;
  border-radius: 8px;
  font-size: 13px;
  color: #8b6914;
  padding: 8px 10px;
  resize: none;
}

:deep(.queued-msg-card .el-textarea__inner:focus) {
  border-color: #e6a23c;
  box-shadow: 0 0 0 2px rgba(230, 162, 60, 0.15);
}

/* ===== 插话/排队下拉菜单 ===== */
.interrupt-trigger-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  border: none;
  border-radius: 10px;
  background: linear-gradient(135deg, #e6a23c, #f0c78a);
  color: #fff;
  font-size: 16px;
  cursor: pointer;
  transition: all 0.25s cubic-bezier(0.34, 1.56, 0.64, 1);
  box-shadow: 0 2px 8px rgba(230, 162, 60, 0.3);
  position: relative;
  overflow: hidden;
}

.interrupt-trigger-btn::after {
  content: '';
  position: absolute;
  inset: 0;
  background: linear-gradient(135deg, rgba(255,255,255,0.2), transparent);
  border-radius: inherit;
}

.interrupt-trigger-btn:hover {
  transform: scale(1.08);
  box-shadow: 0 4px 16px rgba(230, 162, 60, 0.45);
}

.interrupt-trigger-btn:active {
  transform: scale(0.95);
}

.interrupt-trigger-btn i {
  animation: bolt-flicker 3s ease-in-out infinite;
}

@keyframes bolt-flicker {
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.85; transform: scale(1.1); }
  52% { opacity: 1; transform: scale(1); }
}

/* 下拉菜单选项卡片化 */
:deep(.interrupt-dropdown) .el-dropdown-menu {
  padding: 8px;
  border-radius: 12px;
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.12);
}

.interrupt-option {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 8px 4px;
  border-radius: 10px;
  transition: background 0.2s;
}

.interrupt-option:hover {
  background: #f5f7fa;
}

.interrupt-option-icon {
  width: 40px;
  height: 40px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 16px;
  flex-shrink: 0;
}

.interrupt-icon-bolt {
  background: linear-gradient(135deg, #fdf6ec, #fef3e0);
  color: #e6a23c;
  border: 1px solid #fde8c0;
}

.interrupt-icon-stop {
  background: linear-gradient(135deg, #fef0f0, #fde2e2);
  color: #f56c6c;
  border: 1px solid #fab6b6;
}

.interrupt-icon-clock {
  background: linear-gradient(135deg, #f0f9eb, #e1f3d8);
  color: #67c23a;
  border: 1px solid #d9f0be;
}

.interrupt-option-title {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
  line-height: 1.3;
}

.interrupt-option-desc {
  font-size: 12px;
  color: #909399;
  margin-top: 2px;
}

:deep(.interrupt-dropdown) .el-dropdown-menu__item {
  padding: 4px;
  border-radius: 10px;
  line-height: 1.4;
}

:deep(.interrupt-dropdown) .el-dropdown-menu__item:not(.is-disabled):hover {
  background: transparent;
}

/* ===== 插话消息标记 ===== */
.message.user ._is_interrupt .message-content {
  border-left: 3px solid #e6a23c;
}

.interrupt-badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 8px;
  background: #fdf6ec;
  border-radius: 4px;
  font-size: 11px;
  color: #e6a23c;
  margin-bottom: 4px;
}

/* ===== Lookup 信息查询卡片样式 ===== */
.lookup-card .tool-card-body {
  padding: 12px 16px;
}

.lookup-params {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  margin-bottom: 10px;
}

.lookup-params-label {
  font-size: 12px;
  color: #909399;
  font-weight: 500;
}

.lookup-param-tag {
  display: inline-flex;
  align-items: center;
  padding: 2px 8px;
  background: #ecf5ff;
  border: 1px solid #d9ecff;
  border-radius: 4px;
  font-size: 12px;
  color: #409eff;
  font-family: 'Consolas', 'Monaco', monospace;
}

.lookup-results {
  margin-top: 4px;
}

.lookup-result-count {
  font-size: 12px;
  color: #909399;
  margin-bottom: 8px;
}

.lookup-table-wrapper {
  overflow-x: auto;
  border: 1px solid #ebeef5;
  border-radius: 6px;
}

.lookup-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 12px;
}

.lookup-table th {
  background: #f5f7fa;
  padding: 8px 12px;
  text-align: left;
  font-weight: 600;
  color: #606266;
  border-bottom: 1px solid #ebeef5;
  white-space: nowrap;
}

.lookup-table td {
  padding: 6px 12px;
  border-bottom: 1px solid #f2f6fc;
  color: #303133;
  max-width: 300px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.lookup-table tr:last-child td {
  border-bottom: none;
}

.lookup-table tr:hover td {
  background: #f5f7fa;
}

.lookup-more {
  font-size: 12px;
  color: #909399;
  margin-top: 6px;
  text-align: center;
}

.lookup-no-data {
  padding: 16px;
  text-align: center;
  color: #909399;
  font-size: 13px;
}

.lookup-no-data i {
  margin-right: 4px;
}

.lookup-error {
  padding: 12px 16px;
  background: #fef0f0;
  border: 1px solid #fde2e2;
  border-radius: 6px;
  color: #f56c6c;
  font-size: 13px;
}

.lookup-error i {
  margin-right: 4px;
}

/* ===== 工单卡片样式 ===== */
.ticket-card .tool-card-header {
  background: linear-gradient(135deg, #f6f0ff 0%, #ece4ff 100%);
}

.ticket-card .tool-icon {
  color: #722ed1;
}

.ticket-no-tag {
  margin-left: auto;
  padding: 2px 10px;
  background: #722ed1;
  color: #fff;
  border-radius: 12px;
  font-size: 12px;
  font-weight: 600;
  font-family: 'Courier New', monospace;
}

.ticket-info-row {
  display: flex;
  align-items: center;
  padding: 6px 0;
  font-size: 13px;
  border-bottom: 1px dashed #f0f0f0;
}

.ticket-info-row:last-child {
  border-bottom: none;
}

.ticket-info-label {
  color: #909399;
  min-width: 70px;
  flex-shrink: 0;
}

.ticket-info-value {
  color: #303133;
  font-weight: 500;
  word-break: break-word;
}

.ticket-confirm-msg {
  margin-top: 10px;
  padding: 10px 14px;
  background: #f6ffed;
  border: 1px solid #b7eb8f;
  border-radius: 6px;
  font-size: 12px;
  color: #52c41a;
  line-height: 1.6;
  white-space: pre-wrap;
}

/* ===== 深度思考样式 ===== */
.thinking-block {
  margin-bottom: 12px;
  border: 1px solid #e2e6ea;
  border-radius: 10px;
  overflow: hidden;
  background: linear-gradient(135deg, #fafbfc 0%, #f5f7fa 100%);
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04);
}

.thinking-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px;
  cursor: pointer;
  user-select: none;
  background: linear-gradient(135deg, #f0f2f5 0%, #e8ecf1 100%);
  font-size: 13px;
  color: #606266;
  transition: all 0.25s ease;
}

.thinking-header:hover {
  background: linear-gradient(135deg, #e8eaed 0%, #dde0e5 100%);
}

.thinking-header .fa-brain {
  color: #8b5cf6;
  font-size: 14px;
}

.thinking-label {
  font-weight: 500;
  flex: 1;
}

.thinking-toggle {
  font-size: 11px;
  color: #909399;
  transition: transform 0.25s ease;
}

.thinking-content {
  padding: 12px 14px;
  font-size: 13px;
  color: #606266;
  line-height: 1.7;
  white-space: pre-wrap;
  word-break: break-word;
  max-height: 300px;
  overflow-y: auto;
  animation: thinking-fade-in 0.3s ease;
}

@keyframes thinking-fade-in {
  from { opacity: 0; transform: translateY(-4px); }
  to { opacity: 1; transform: translateY(0); }
}

.thinking-block:not(.thinking-done) .thinking-label {
  color: #8b5cf6;
}

.thinking-block:not(.thinking-done) .thinking-header {
  background: linear-gradient(135deg, #f5f3ff 0%, #ede9fe 100%);
}

.thinking-block:not(.thinking-done) .thinking-header .fa-brain {
  animation: pulse-brain 1.5s ease-in-out infinite;
}

@keyframes pulse-brain {
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.5; transform: scale(0.95); }
}

.streaming-cursor {
  display: inline-block;
  width: 2px;
  height: 1em;
  background: linear-gradient(180deg, #409eff 0%, #66b1ff 100%);
  border-radius: 1px;
  margin-left: 2px;
  vertical-align: text-bottom;
  animation: cursor-blink 1s ease-in-out infinite;
  box-shadow: 0 0 4px rgba(64, 158, 255, 0.4);
}

@keyframes cursor-blink {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.2; }
}

/* 流式消息淡入效果 */
.message.assistant .message-text {
  transition: opacity 0.15s ease;
}

/* 流式输出时消息气泡的呼吸效果 */
.message.assistant.streaming .message-text {
  animation: streaming-glow 2s ease-in-out infinite;
}

@keyframes streaming-glow {
  0%, 100% { box-shadow: 0 0 0 rgba(64, 158, 255, 0); }
  50% { box-shadow: 0 0 8px rgba(64, 158, 255, 0.08); }
}

/* ===== Responsive ===== */
@media (max-width: 1200px) {
  .chat-sidebar {
    width: 220px;
  }
  .messages-area {
    padding: 16px 18px;
  }
  .input-area {
    padding: 10px 16px 14px;
  }
}

@media (max-width: 900px) {
  .chat-sidebar {
    width: 180px;
  }
  .messages-area {
    padding: 12px 14px;
  }
  .input-area {
    padding: 8px 12px 12px;
  }
  .input-wrapper {
    padding: 8px 10px 6px;
    border-radius: 10px;
  }
  .model-dropdown-trigger {
    height: 26px;
    padding: 2px 6px 2px 4px;
    font-size: 11px;
  }
  .model-dropdown-label {
    max-width: 50px;
    font-size: 10px;
  }
  .input-buttons .el-button {
    width: 28px;
    height: 28px;
  }
  .input-buttons .el-button--primary {
    width: 32px;
    height: 28px;
  }
  .input-buttons .el-button .fas {
    font-size: 12px;
  }
}

@media (max-width: 640px) {
  .ai-chat {
    height: calc(100vh - 80px);
    border-radius: 0;
    border: none;
  }
  .chat-sidebar {
    width: 56px;
    min-width: 56px;
  }
  .sidebar-header .el-button span {
    display: none;
  }
  .chat-item-title {
    display: none;
  }
  .chat-item {
    justify-content: center;
    padding: 10px 6px;
  }
  .messages-area {
    padding: 10px 10px;
  }
  .message {
    gap: 8px;
    margin-bottom: 14px;
  }
  .input-area {
    padding: 6px 8px 10px;
  }
  .input-wrapper {
    padding: 6px 8px 4px;
    gap: 4px;
    border-radius: 8px;
  }
  .input-bottom-bar {
    gap: 4px;
  }
  .model-dropdown-trigger {
    height: 24px;
    padding: 2px 6px 2px 4px;
    gap: 3px;
    border-radius: 12px;
    font-size: 10px;
  }
  .model-dropdown-label {
    max-width: 36px;
    font-size: 9px;
  }
  .model-dropdown-trigger .fa-robot {
    font-size: 10px;
  }
  .model-dropdown-arrow {
    font-size: 7px;
  }
  .input-buttons .el-button {
    width: 26px;
    height: 26px;
    border-radius: 5px;
  }
  .input-buttons .el-button--primary {
    width: 30px;
    height: 26px;
  }
  .input-buttons .el-button .fas {
    font-size: 11px;
  }
  .input-buttons {
    gap: 3px;
  }
}
</style>

<style>
.mention-dropdown {
  position: absolute;
  bottom: 100%;
  left: 0;
  width: 320px;
  max-height: 280px;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.12);
  z-index: 2000;
  overflow: hidden;
  margin-bottom: 4px;
}
.mention-dropdown-title {
  padding: 8px 12px 4px;
  font-size: 12px;
  color: #909399;
  font-weight: 500;
  border-bottom: 1px solid #f2f6fc;
}
.mention-list {
  max-height: 240px;
  overflow-y: auto;
  padding: 4px 0;
}
.mention-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  cursor: pointer;
  transition: background 0.2s;
}
.mention-item:hover {
  background: #f0f9eb;
}
.mention-item i {
  color: #67c23a;
  font-size: 14px;
}
.mention-name {
  font-weight: 500;
  color: #303133;
}
.mention-model {
  color: #909399;
  font-size: 12px;
  margin-left: 2px;
}

/* 会话分享与消息多选 */
.share-select-bar {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 16px;
  background: #f0f9eb;
  border-bottom: 1px solid #e1f3d8;
  flex-shrink: 0;
}

.share-select-count {
  font-size: 13px;
  color: #67c23a;
  font-weight: 500;
  margin-right: auto;
}

.message.multi-selectable {
  cursor: pointer;
  border-radius: 8px;
}
.message.multi-selectable:hover {
  background: rgba(103, 194, 58, 0.05);
}
.message.multi-selected {
  background: rgba(103, 194, 58, 0.1);
}
.msg-select-checkbox {
  margin-right: 8px;
  flex-shrink: 0;
}
.share-ctx-mask {
  position: fixed;
  inset: 0;
  z-index: 3998;
}
.share-ctx-menu {
  position: fixed;
  z-index: 3999;
  min-width: 150px;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  box-shadow: 0 6px 20px rgba(0, 0, 0, 0.14);
  padding: 4px;
}
.share-ctx-item {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 8px 12px;
  border: none;
  background: transparent;
  text-align: left;
  font-size: 13px;
  color: #303133;
  border-radius: 6px;
  cursor: pointer;
}
.share-ctx-item:hover {
  background: #f0f9eb;
  color: #67c23a;
}
</style>
