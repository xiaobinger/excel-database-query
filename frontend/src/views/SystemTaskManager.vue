<template>
  <div class="system-task-manager">
    <el-card shadow="hover">
      <template #header>
        <div class="card-header">
          <span><i class="fas fa-cogs"></i> 系统任务</span>
          <div class="header-actions">
            <el-button type="info" plain @click="goToScripts">
              <i class="fas fa-code"></i> 管理SQL脚本
            </el-button>
            <el-button type="warning" plain @click="openEnumsDialog">
              <i class="fas fa-list-ul"></i> 枚举参数
            </el-button>
            <el-button v-if="store.hasButtonPermission('system_task:execute')" type="success" plain @click="openBatchDialog">
              <i class="fas fa-file-excel"></i> 批量执行
            </el-button>
            <el-button v-if="store.hasButtonPermission('system_task:create')" type="primary" @click="openDialog()">
              <i class="fas fa-plus"></i> 新建任务
            </el-button>
          </div>
        </div>
      </template>

      <el-tabs v-model="activeTab">
        <el-tab-pane label="任务列表" name="tasks">
          <div v-if="store.hasButtonPermission('system_task:delete')" style="margin-bottom: 12px; display: flex; gap: 10px;">
            <el-button type="danger" plain :disabled="selectedRows.length === 0" @click="handleBatchDelete">
              <i class="fas fa-trash-alt"></i> 批量删除 <span v-if="selectedRows.length > 0">({{ selectedRows.length }})</span>
            </el-button>
            <el-button type="danger" plain @click="handleDeleteAll">
              <i class="fas fa-trash"></i> 删除全部
            </el-button>
          </div>
          <el-table ref="tableRef" :data="taskList" stripe v-loading="loading" style="width: 100%" @selection-change="handleSelectionChange">
            <el-table-column type="selection" width="55" align="center" />
            <el-table-column prop="name" label="任务名称" min-width="140" show-overflow-tooltip />
            <el-table-column label="任务类型" width="100" align="center">
              <template #default="{ row }">
                <el-tag size="small" :type="row.task_type === 'sql' ? 'primary' : row.task_type === 'api' ? 'success' : 'warning'">
                  {{ row.task_type === 'sql' ? 'SQL' : row.task_type === 'api' ? 'API' : '本地脚本' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="关联对象" min-width="180" show-overflow-tooltip>
              <template #default="{ row }">
                <span v-if="row.task_type === 'sql'">
                  脚本: {{ row.script_name || '-' }}
                </span>
                <span v-else-if="row.task_type === 'api'">
                  {{ row.api_method }} {{ row.api_url || '-' }}
                  <div v-if="row.ssh_config_id" style="color: #409eff; font-size: 12px; margin-top: 2px">
                    <i class="fas fa-route"></i>
                    跳板机 {{ sshConfigLabel(row.ssh_config_id) }}
                    <template v-if="row.target_ssh_config_id"> → 目标机 {{ sshConfigLabel(row.target_ssh_config_id) }}</template>
                  </div>
                  <div v-if="apiBodySummary(row)" style="color: #909399; font-size: 12px; margin-top: 2px">
                    Body: {{ apiBodySummary(row) }}
                  </div>
                </span>
                <span v-else-if="row.task_type === 'script'">
                  {{ row.script_type || 'python' }}: {{ row.script_path || '-' }}
                </span>
              </template>
            </el-table-column>
            <el-table-column label="加签" width="80" align="center">
              <template #default="{ row }">
                <el-tag v-if="row.sign_enabled" size="small" type="warning">已启用</el-tag>
                <span v-else style="color: #c0c4cc">-</span>
              </template>
            </el-table-column>
            <el-table-column label="参数来源" width="100" align="center">
              <template #default="{ row }">
                <el-tooltip
                  v-if="row.param_source_enabled"
                  :content="row.param_source_type === 'api' ? `API任务: ${row.param_source_api_task_name || '未知'}` : `脚本: ${row.param_source_script_name || '未知'}`"
                  placement="top"
                >
                  <el-tag size="small" type="info">{{ row.param_source_type === 'api' ? 'API获取' : '脚本获取' }}</el-tag>
                </el-tooltip>
                <span v-else style="color: #c0c4cc">-</span>
              </template>
            </el-table-column>
            <el-table-column label="状态" width="90" align="center">
              <template #default="{ row }">
                <el-tag :type="row.is_enabled ? 'success' : 'info'" size="small">
                  {{ row.is_enabled ? '启用' : '禁用' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="300" align="center" fixed="right">
              <template #default="{ row }">
                <el-button v-if="store.hasButtonPermission('system_task:execute')" size="small" type="primary" text @click="openExecuteDialog(row)">
                  <i class="fas fa-play"></i> 执行
                </el-button>
                <el-button v-if="store.hasButtonPermission('system_task:edit')" size="small" type="primary" text @click="openDialog(row)">
                  <i class="fas fa-edit"></i> 编辑
                </el-button>
                <el-button v-if="store.hasButtonPermission('system_task:edit')" size="small" :type="row.is_enabled ? 'warning' : 'success'" text @click="handleToggle(row)">
                  {{ row.is_enabled ? '禁用' : '启用' }}
                </el-button>
                <el-popconfirm
                  v-if="store.hasButtonPermission('system_task:delete')"
                  title="确定要删除此任务吗？"
                  confirm-button-text="确定"
                  cancel-button-text="取消"
                  @confirm="handleDelete(row.id)"
                >
                  <template #reference>
                    <el-button size="small" type="danger" text>
                      <i class="fas fa-trash"></i> 删除
                    </el-button>
                  </template>
                </el-popconfirm>
              </template>
            </el-table-column>
          </el-table>
          <el-empty v-if="!loading && taskList.length === 0" description="暂无系统任务" />
        </el-tab-pane>

        <el-tab-pane label="执行记录" name="executions">
          <div style="margin-bottom: 12px; display: flex; gap: 8px;">
            <el-button
              v-if="store.hasButtonPermission('system_task:delete_log')"
              type="danger" plain size="small"
              :disabled="selectedExecutionRows.length === 0"
              @click="handleBatchDeleteExecutions"
            >
              <i class="fas fa-trash-alt"></i> 批量删除 <span v-if="selectedExecutionRows.length > 0">({{ selectedExecutionRows.length }})</span>
            </el-button>
            <el-button
              v-if="store.hasButtonPermission('system_task:delete_log')"
              type="danger" plain size="small"
              @click="handleDeleteAllExecutions"
            >
              <i class="fas fa-broom"></i> 清空全部
            </el-button>
          </div>
          <el-table :data="executionList" stripe v-loading="executionLoading" style="width: 100%" @selection-change="rows => selectedExecutionRows = rows">
            <el-table-column type="selection" width="45" />
            <el-table-column prop="execution_id" label="执行ID" min-width="200" show-overflow-tooltip />
            <el-table-column prop="system_task_name" label="任务名称" min-width="140" show-overflow-tooltip />
            <el-table-column label="类型" width="80" align="center">
              <template #default="{ row }">
                <el-tag size="small" :type="row.system_task_type === 'sql' ? 'primary' : row.system_task_type === 'api' ? 'success' : 'warning'">
                  {{ row.system_task_type === 'sql' ? 'SQL' : row.system_task_type === 'api' ? 'API' : '本地脚本' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="状态" width="100" align="center">
              <template #default="{ row }">
                <el-tooltip
                  v-if="row.status === 'skipped'"
                  :content="(row.result_data && row.result_data.skip_reason) || row.error_message || '条件不满足，已跳过'"
                  placement="top"
                >
                  <el-tag :type="statusType(row.status)" size="small">
                    {{ statusLabel(row.status) }}
                  </el-tag>
                </el-tooltip>
                <el-tag v-else :type="statusType(row.status)" size="small">
                  {{ statusLabel(row.status) }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="progress" label="进度" width="120">
              <template #default="{ row }">
                <el-progress :percentage="row.progress" :status="row.status === 'failed' ? 'exception' : row.status === 'skipped' ? 'warning' : ''" />
              </template>
            </el-table-column>
            <el-table-column prop="started_at" label="开始时间" width="170" />
            <el-table-column prop="completed_at" label="完成时间" width="170" />
            <el-table-column label="操作" width="240" align="center" fixed="right">
              <template #default="{ row }">
                <el-button v-if="store.hasButtonPermission('system_task:view_log')" size="small" type="primary" text @click="openExecutionDetail(row)">
                  <i class="fas fa-eye"></i> 详情
                </el-button>
                <el-popconfirm
                  v-if="(row.status === 'pending' || row.status === 'running') && store.hasButtonPermission('system_task:execute')"
                  title="确定要终止此任务吗？终止后将立即杀死任务线程，释放占用的资源。"
                  confirm-button-text="确定终止"
                  cancel-button-text="取消"
                  @confirm="handleCancelExecution(row.execution_id)"
                >
                  <template #reference>
                    <el-button size="small" type="danger" text>
                      <i class="fas fa-stop"></i> 终止
                    </el-button>
                  </template>
                </el-popconfirm>
                <el-popconfirm
                  v-if="store.hasButtonPermission('system_task:delete_log')"
                  title="确定要删除此记录吗？"
                  confirm-button-text="确定"
                  cancel-button-text="取消"
                  @confirm="handleDeleteExecution(row.execution_id)"
                >
                  <template #reference>
                    <el-button size="small" type="danger" text>
                      <i class="fas fa-trash"></i> 删除
                    </el-button>
                  </template>
                </el-popconfirm>
              </template>
            </el-table-column>
          </el-table>
          <el-empty v-if="!executionLoading && executionList.length === 0" description="暂无执行记录" />
        </el-tab-pane>

        <el-tab-pane label="批量任务" name="batches">
          <div style="margin-bottom: 12px; display: flex; gap: 10px; align-items: center; flex-wrap: wrap;">
            <el-input
              v-model="batchQueryKeyword"
              placeholder="批次ID / 参数文件名"
              clearable
              style="width: 220px"
              @keyup.enter="handleBatchSearch"
              @clear="handleBatchSearch"
            />
            <el-select v-model="batchQueryStatus" placeholder="全部状态" clearable style="width: 130px" @change="handleBatchSearch">
              <el-option label="等待中" value="pending" />
              <el-option label="执行中" value="running" />
              <el-option label="已完成" value="completed" />
              <el-option label="失败" value="failed" />
              <el-option label="已取消" value="cancelled" />
            </el-select>
            <el-button type="primary" plain @click="handleBatchSearch">
              <i class="fas fa-search"></i> 查询
            </el-button>
            <el-button type="info" plain @click="fetchBatches">
              <i class="fas fa-sync"></i> 刷新
            </el-button>
            <el-button
              v-if="store.hasButtonPermission('system_task:delete_log')"
              type="danger" plain
              :disabled="selectedBatchRows.length === 0"
              @click="handleDeleteBatches(selectedBatchRows)"
            >
              <i class="fas fa-trash-alt"></i> 批量删除
              <span v-if="selectedBatchRows.length > 0">({{ selectedBatchRows.length }})</span>
            </el-button>
            <span v-if="batchHasRunning" style="color: #e6a23c; font-size: 12px;">
              <i class="fas fa-spinner fa-spin"></i> 有批次执行中，每 3 秒自动刷新
            </span>
          </div>

          <el-table :data="batchList" stripe v-loading="batchLoading" style="width: 100%" @selection-change="rows => selectedBatchRows = rows">
            <el-table-column type="selection" width="45" :selectable="row => row.status !== 'running' && row.status !== 'pending'" />
            <el-table-column prop="batch_id" label="批次ID" min-width="170" show-overflow-tooltip />
            <el-table-column prop="system_task_name" label="任务名称" min-width="140" show-overflow-tooltip />
            <el-table-column label="状态" width="90" align="center">
              <template #default="{ row }">
                <el-tag :type="statusType(row.status)" size="small">{{ statusLabel(row.status) }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="进度" min-width="200">
              <template #default="{ row }">
                <el-progress
                  :percentage="row.progress"
                  :stroke-width="12"
                  :status="row.status === 'failed' ? 'exception' : row.status === 'completed' ? 'success' : ''"
                />
                <div style="color: #909399; font-size: 12px; margin-top: 2px;">
                  {{ row.processed_rows }}/{{ row.total_rows }} 行 · 成功 {{ row.success_count }} · 失败 {{ row.failure_count }}
                </div>
              </template>
            </el-table-column>
            <el-table-column prop="created_by_name" label="创建人" width="100" />
            <el-table-column prop="created_at" label="创建时间" width="165" />
            <el-table-column label="操作" width="340" align="center" fixed="right">
              <template #default="{ row }">
                <el-button
                  v-if="row.status === 'running' || row.status === 'pending'"
                  size="small" type="warning" text
                  @click="startBatchStream(row.batch_id)"
                >
                  <i class="fas fa-chart-line"></i> 进度
                </el-button>
                <el-tooltip
                  v-if="row.can_resume"
                  content="从上次中断处继续执行，已完成的记录与结果不会重跑"
                  placement="top"
                >
                  <el-button
                    size="small" type="warning" text
                    :loading="resumingBatchId === row.batch_id"
                    @click="handleResumeBatch(row)"
                  >
                    <i class="fas fa-play-circle"></i> 续跑
                  </el-button>
                </el-tooltip>
                <el-button size="small" type="primary" text @click="openBatchDetail(row)">
                  <i class="fas fa-eye"></i> 详情
                </el-button>
                <el-button
                  size="small" type="success" text
                  :disabled="!row.output_exists"
                  @click="downloadBatchOutput(row.batch_id)"
                >
                  <i class="fas fa-download"></i> 下载
                </el-button>
                <el-popconfirm
                  v-if="row.status !== 'running' && row.status !== 'pending'"
                  title="确定删除该批量记录及结果文件吗？"
                  confirm-button-text="确定"
                  cancel-button-text="取消"
                  @confirm="handleDeleteBatches([row])"
                >
                  <template #reference>
                    <el-button size="small" type="danger" text>
                      <i class="fas fa-trash"></i> 删除
                    </el-button>
                  </template>
                </el-popconfirm>
              </template>
            </el-table-column>
          </el-table>
          <el-empty v-if="!batchLoading && batchList.length === 0" description="暂无批量执行记录" />
          <div style="margin-top: 12px; display: flex; justify-content: flex-end;">
            <el-pagination
              background
              layout="total, sizes, prev, pager, next"
              :total="batchTotal"
              v-model:current-page="batchPage"
              v-model:page-size="batchPageSize"
              :page-sizes="[10, 20, 50, 100]"
              @current-change="fetchBatches"
              @size-change="handleBatchSizeChange"
            />
          </div>

          <el-drawer v-model="batchDetailVisible" title="批量任务详情" size="720px">
            <div v-if="batchDetail">
              <el-descriptions :column="2" border size="small">
                <el-descriptions-item label="批次ID" :span="2">{{ batchDetail.batch_id }}</el-descriptions-item>
                <el-descriptions-item label="任务名称">{{ batchDetailRow?.system_task_name || '-' }}</el-descriptions-item>
                <el-descriptions-item label="状态">
                  <el-tag :type="statusType(batchDetail.status)" size="small">{{ statusLabel(batchDetail.status) }}</el-tag>
                </el-descriptions-item>
                <el-descriptions-item label="进度">{{ batchDetail.progress }}%</el-descriptions-item>
                <el-descriptions-item label="行数统计">
                  {{ batchDetail.processed_rows }}/{{ batchDetail.total_rows }} 行（成功 {{ batchDetail.success_count }}，失败 {{ batchDetail.failure_count }}）
                </el-descriptions-item>
                <el-descriptions-item label="参数文件" :span="2">{{ batchDetail.input_file_name || '-' }}</el-descriptions-item>
                <el-descriptions-item label="创建人">{{ batchDetailRow?.created_by_name || '-' }}</el-descriptions-item>
                <el-descriptions-item label="创建时间">{{ batchDetail.created_at || '-' }}</el-descriptions-item>
                <el-descriptions-item label="开始时间">{{ batchDetail.started_at || '-' }}</el-descriptions-item>
                <el-descriptions-item label="完成时间">{{ batchDetail.completed_at || '-' }}</el-descriptions-item>
              </el-descriptions>

              <el-alert
                v-if="batchDetail.error_message"
                type="error" :closable="false" show-icon
                style="margin-top: 12px"
                :title="batchDetail.error_message"
              />

              <div style="margin: 16px 0 8px; font-weight: 600;">字段映射</div>
              <el-table :data="batchMappingRows" size="small" border>
                <el-table-column prop="param" label="任务参数" min-width="140" />
                <el-table-column prop="column" label="文件列" min-width="140">
                  <template #default="{ row }">{{ row.column || '-' }}</template>
                </el-table-column>
                <el-table-column prop="fixed" label="固定值" min-width="160">
                  <template #default="{ row }">{{ row.fixed === undefined || row.fixed === null || row.fixed === '' ? '-' : row.fixed }}</template>
                </el-table-column>
              </el-table>

              <div style="margin: 16px 0 8px; font-weight: 600;">执行日志</div>
              <el-timeline v-if="batchDetail.logs && batchDetail.logs.length">
                <el-timeline-item
                  v-for="(log, idx) in batchDetail.logs"
                  :key="idx"
                  :timestamp="log.time"
                  :type="logLevelType(log.level)"
                  placement="top"
                >
                  {{ log.message }}
                </el-timeline-item>
              </el-timeline>
              <el-empty v-else description="暂无日志" :image-size="60" />

              <div style="margin-top: 16px; display: flex; justify-content: flex-end; gap: 8px;">
                <el-button
                  v-if="batchDetail.can_resume"
                  type="warning"
                  :loading="resumingBatchId === batchDetail.batch_id"
                  @click="handleResumeBatch(batchDetail)"
                >
                  <i class="fas fa-play-circle"></i>
                  {{ batchDetail.processed_rows > 0 ? `从第 ${batchDetail.processed_rows + 1} 行续跑` : '重新执行' }}
                </el-button>
                <el-button
                  type="success"
                  :disabled="!batchDetail.output_file"
                  @click="downloadBatchOutput(batchDetail.batch_id)"
                >
                  <i class="fas fa-download"></i> 下载结果文件
                </el-button>
              </div>
            </div>
            <el-empty v-else description="加载中..." />
          </el-drawer>
        </el-tab-pane>
      </el-tabs>
    </el-card>

    <!-- Task Edit Dialog -->
    <el-dialog
      v-model="dialogVisible"
      :title="isEdit ? '编辑系统任务' : '新建系统任务'"
      width="800px"
      destroy-on-close
      :close-on-click-modal="false"
      top="5vh"
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-width="120px" label-position="right">
        <el-form-item label="任务名称" prop="name">
          <el-input v-model="form.name" placeholder="请输入任务名称" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="form.description" type="textarea" :rows="2" placeholder="简要描述此任务" />
        </el-form-item>
        <el-form-item label="AI执行要点">
          <el-input v-model="form.ai_notes" type="textarea" :rows="3"
            placeholder="通过AI触发此任务时发送给AI的执行注意点，如：参数格式要求、执行前需确认的事项、结果反馈的注意事项等（可留空）" />
        </el-form-item>
        <el-form-item label="任务类型" prop="task_type">
          <el-radio-group v-model="form.task_type">
            <el-radio value="sql">SQL脚本</el-radio>
            <el-radio value="api">API接口</el-radio>
            <el-radio value="script">本地脚本</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="是否启用">
          <el-switch v-model="form.is_enabled" />
        </el-form-item>

        <!-- SQL Config -->
        <template v-if="form.task_type === 'sql'">
          <el-form-item label="关联脚本" prop="script_id">
            <el-select v-model="form.script_id" placeholder="请选择脚本" style="width: 100%" filterable>
              <el-option
                v-for="s in sqlScripts"
                :key="s.id"
                :label="s.name"
                :value="s.id"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="数据库连接">
            <el-select v-model="form.database_ids" multiple :collapse-tags="true" :collapse-tags-tooltip="true" placeholder="请选择数据库（可选，可多选，不选则使用脚本配置）" style="width: 100%" clearable filterable>
              <el-option
                v-for="d in databases"
                :key="d.id"
                :label="d.name"
                :value="d.id"
              />
            </el-select>
          </el-form-item>
        </template>

        <!-- API Config -->
        <template v-if="form.task_type === 'api'">
          <el-form-item label="请求方式" prop="api_method">
            <el-select v-model="form.api_method" placeholder="请选择请求方式" style="width: 120px">
              <el-option value="GET" label="GET" />
              <el-option value="POST" label="POST" />
              <el-option value="PUT" label="PUT" />
              <el-option value="DELETE" label="DELETE" />
            </el-select>
          </el-form-item>
          <el-form-item label="API地址" prop="api_url">
            <el-input v-model="form.api_url" placeholder="https://api.example.com/endpoint" />
          </el-form-item>
          <el-form-item label="执行方式">
            <el-radio-group v-model="form.api_exec_mode">
              <el-radio value="direct">本机直连</el-radio>
              <el-radio value="ssh">SSH跳板机 → 目标机</el-radio>
            </el-radio-group>
          </el-form-item>
          <template v-if="form.api_exec_mode === 'ssh'">
            <el-form-item label="SSH跳板机">
              <el-select
                v-model="form.ssh_config_id"
                placeholder="请选择SSH跳板机（仅显示已标记为跳板机的配置）"
                style="width: 100%"
                @change="handleJumpHostChange"
              >
                <el-option
                  v-for="item in jumpHostOptions"
                  :key="item.id"
                  :label="`${item.name} (${item.username}@${item.host}:${item.port})`"
                  :value="item.id"
                />
              </el-select>
              <div v-if="jumpHostOptions.length === 0" style="color: #e6a23c; font-size: 12px; margin-top: 4px">
                暂无标记为跳板机的 SSH 配置，请先在「SSH 管理」中创建并开启「跳板机」开关
              </div>
            </el-form-item>
            <el-form-item label="目标机器">
              <el-select
                v-model="form.target_ssh_config_id"
                :placeholder="form.ssh_config_id ? (sshProbing ? '正在通过跳板机探测可登录的目标机...' : '请选择可登录的目标机器') : '先选择SSH跳板机，自动拉取可登录目标机'"
                style="width: 100%"
                :loading="sshProbing"
                :disabled="!form.ssh_config_id || sshProbing"
              >
                <el-option
                  v-for="item in probedTargets"
                  :key="item.id"
                  :label="targetOptionLabel(item)"
                  :value="item.id"
                />
              </el-select>
              <div v-if="sshProbeFailed" style="color: #f56c6c; font-size: 12px; margin-top: 4px">
                <i class="fas fa-exclamation-circle"></i> {{ sshProbeFailed }}
              </div>
              <div v-else-if="sshProbeLoaded && probedTargets.length > 0" style="color: #67c23a; font-size: 12px; margin-top: 4px">
                <i class="fas fa-check-circle"></i> 已通过跳板机实测登录，共 {{ probedTargets.length }} 台可登录目标机<template v-if="bastionMenuCount">（其中 {{ bastionMenuCount }} 台可经堡垒机菜单序号跳转）</template>
              </div>
              <div v-if="sshProbeNotice && sshProbeNotice !== sshProbeFailed" style="color: #e6a23c; font-size: 12px; margin-top: 4px">
                <i class="fas fa-info-circle"></i> {{ sshProbeNotice }}
              </div>
              <div v-if="sshAuthorizedIps.length" style="color: #909399; font-size: 12px; margin-top: 4px">
                <i class="fas fa-list"></i> 跳板机授权 IP（{{ sshAuthorizedIps.length }}）：{{ sshAuthorizedIps.join('、') }}
              </div>
              <div v-if="sshProbeSample" style="font-size: 12px; margin-top: 4px">
                <el-link type="primary" :underline="false" @click="showProbeSample">
                  <i class="fas fa-terminal"></i> 查看跳板机返回内容
                </el-link>
              </div>
              <div style="color: #909399; font-size: 12px; margin-top: 4px">
                后端先连接跳板机；若为堡垒机，则按 IP 在授权菜单中找到目标机并输入对应序号跳转，再执行 curl
              </div>
            </el-form-item>
          </template>
          <el-form-item label="请求头">
            <div style="width: 100%">
              <div class="json-toolbar" v-if="showRawHeaders">
                <el-button size="small" text @click="jsonBeautifyField('api_headers')">
                  <i class="fas fa-align-left"></i> 美化
                </el-button>
                <el-button size="small" text @click="jsonCompressField('api_headers')">
                  <i class="fas fa-compress"></i> 压缩
                </el-button>
                <el-button size="small" text @click="jsonEscapeField('api_headers')">
                  <i class="fas fa-code"></i> 转义
                </el-button>
                <el-button size="small" text @click="jsonUnescapeField('api_headers')">
                  <i class="fas fa-unlink"></i> 去转义
                </el-button>
              </div>
              <div style="margin-bottom: 8px; display: flex; gap: 8px; align-items: center; flex-wrap: wrap;">
                <span style="color: #909399; font-size: 12px;">快速选择:</span>
                <el-button size="small" :type="isContentType('application/json') ? 'primary' : 'info'" text @click="presetHeader('json')">JSON</el-button>
                <el-button size="small" :type="isContentType('application/x-www-form-urlencoded') ? 'primary' : 'info'" text @click="presetHeader('form')">表单</el-button>
                <el-button size="small" :type="isContentType('multipart/form-data') ? 'primary' : 'info'" text @click="presetHeader('multipart')">Multipart表单</el-button>
                <el-button size="small" type="warning" text @click="presetHeader('none')">无</el-button>
              </div>
              <div v-for="(h, idx) in headerEntries" :key="idx" class="param-row" style="margin-bottom: 4px;">
                <el-input v-model="h.key" placeholder="Header名(如:Content-Type)" style="width: 220px" @input="syncHeadersFromEntries" />
                <el-input v-model="h.value" placeholder="值(如:application/json)" style="flex: 1" @input="syncHeadersFromEntries" />
                <el-button type="danger" text @click="headerEntries.splice(idx, 1); syncHeadersFromEntries()">
                  <i class="fas fa-times"></i>
                </el-button>
              </div>
              <div style="display: flex; gap: 8px; align-items: center;">
                <el-button type="primary" text size="small" @click="headerEntries.push({ key: '', value: '' })">
                  <i class="fas fa-plus"></i> 添加请求头
                </el-button>
                <el-button type="info" text size="small" @click="showRawHeaders = !showRawHeaders">
                  <i class="fas fa-code"></i> {{ showRawHeaders ? '隐藏' : '查看' }}原始JSON
                </el-button>
              </div>
              <el-input
                v-if="showRawHeaders"
                v-model="apiHeadersText"
                type="textarea"
                :rows="3"
                placeholder='{"Content-Type": "application/json"}'
                style="margin-top: 8px"
                @input="syncEntriesFromHeaders"
              />
            </div>
          </el-form-item>
          <el-form-item label="请求体类型">
            <div style="width: 100%">
              <el-radio-group v-model="form.api_body_type">
                <el-radio-button value="none">none</el-radio-button>
                <el-radio-button value="form_urlencoded">x-www-form-urlencoded</el-radio-button>
                <el-radio-button value="form_data">form-data</el-radio-button>
                <el-radio-button value="json">JSON</el-radio-button>
                <el-radio-button value="raw">Raw</el-radio-button>
              </el-radio-group>
              <div style="color: #909399; font-size: 12px; margin-top: 4px">
                <template v-if="form.api_body_type === 'form_urlencoded'">
                  以 application/x-www-form-urlencoded 提交（参考 Postman 表单），Content-Type 自动设置；字段值支持参数占位符
                </template>
                <template v-else-if="form.api_body_type === 'form_data'">
                  以 multipart/form-data 提交，适合文件/长文本字段；Content-Type 与 boundary 由发送端自动生成
                </template>
                <template v-else-if="form.api_body_type === 'json'">
                  以 JSON 提交，支持参数占位符；启用签名且附加到 body 时会自动并入 JSON
                </template>
                <template v-else-if="form.api_body_type === 'raw'">
                  原样提交文本，需自行设置 Content-Type（如 application/xml）
                </template>
                <template v-else>不发送请求体</template>
              </div>
            </div>
          </el-form-item>
          <el-form-item
            v-if="form.api_body_type === 'form_urlencoded' || form.api_body_type === 'form_data'"
            label="表单字段"
          >
            <div style="width: 100%">
              <div class="param-row" style="color: #909399; font-size: 12px; margin-bottom: 4px">
                <span style="width: 28px; text-align: center">启用</span>
                <span style="width: 220px">Key</span>
                <span style="flex: 1">Value（支持参数占位符，可粘贴 base64 长串）</span>
                <span style="width: 32px"></span>
              </div>
              <div
                v-for="(p, idx) in form.api_body_params"
                :key="idx"
                class="param-row"
                style="align-items: flex-start"
              >
                <div style="width: 28px; padding-top: 6px">
                  <el-checkbox v-model="p.enabled" />
                </div>
                <el-input v-model="p.key" placeholder="Key" style="width: 220px" />
                <el-input
                  v-model="p.value"
                  type="textarea"
                  :autosize="{ minRows: 1, maxRows: 4 }"
                  placeholder="Value"
                  style="flex: 1"
                />
                <el-button type="danger" text @click="form.api_body_params.splice(idx, 1)">
                  <i class="fas fa-times"></i>
                </el-button>
              </div>
              <el-button
                type="primary"
                text
                size="small"
                @click="form.api_body_params.push({ key: '', value: '', enabled: true })"
              >
                <i class="fas fa-plus"></i> 添加字段
              </el-button>
            </div>
          </el-form-item>
          <el-form-item v-if="form.api_body_type === 'json' || form.api_body_type === 'raw'" label="请求体模板">
            <div class="json-toolbar">
              <el-button size="small" text @click="jsonBeautifyField('api_body')">
                <i class="fas fa-align-left"></i> 美化
              </el-button>
              <el-button size="small" text @click="jsonCompressField('api_body')">
                <i class="fas fa-compress"></i> 压缩
              </el-button>
              <el-button size="small" text @click="jsonEscapeField('api_body')">
                <i class="fas fa-code"></i> 转义
              </el-button>
              <el-button size="small" text @click="jsonUnescapeField('api_body')">
                <i class="fas fa-unlink"></i> 去转义
              </el-button>
            </div>
            <el-input v-model="form.api_body" type="textarea" :rows="4" placeholder='请求体模板，可使用 {{param_name}} 作为参数占位符，也支持 {{random(6)}} 等函数' />
          </el-form-item>
          <el-form-item label="超时时间(秒)">
            <el-input-number v-model="form.api_timeout" :min="1" :max="300" />
          </el-form-item>
        </template>

        <!-- Script Config -->
        <template v-if="form.task_type === 'script'">
          <el-form-item label="脚本类型" prop="script_type">
            <el-select v-model="form.script_type" placeholder="请选择脚本类型" style="width: 200px">
              <el-option value="python" label="Python" />
              <el-option value="shell" label="Shell/Bash" />
              <el-option value="bat" label="Batch (Windows)" />
              <el-option value="powershell" label="PowerShell" />
            </el-select>
          </el-form-item>
          <el-form-item label="脚本路径" prop="script_path">
            <div style="display: flex; gap: 8px; width: 100%;">
              <el-input v-model="form.script_path" placeholder="/path/to/script.py（服务器绝对路径，含文件名）" />
              <el-upload
                :auto-upload="false"
                :show-file-list="false"
                :limit="1"
                accept=".py,.sh,.bat,.ps1"
                :on-change="onScriptFileChange"
              >
                <el-button type="primary" plain :loading="uploadingScript">
                  <i class="fas fa-upload"></i> {{ uploadingScript ? '上传中...' : '上传脚本' }}
                </el-button>
              </el-upload>
            </div>
            <div style="width: 100%; margin-top: 6px;">
              <el-checkbox v-model="scriptCreateDirs">路径中的文件夹不存在时自动创建</el-checkbox>
              <span v-if="uploadedScriptName" style="margin-left: 12px; color: #67c23a; font-size: 12px;">
                <i class="fas fa-check-circle"></i> {{ uploadedScriptName }} 已上传
              </span>
            </div>
          </el-form-item>
          <el-form-item label="超时时间(秒)">
            <el-input-number v-model="form.script_timeout" :min="1" :max="3600" />
          </el-form-item>
          <el-form-item label="环境变量">
            <div class="json-toolbar">
              <el-button size="small" text @click="jsonBeautifyField('script_env')">
                <i class="fas fa-align-left"></i> 美化
              </el-button>
              <el-button size="small" text @click="jsonCompressField('script_env')">
                <i class="fas fa-compress"></i> 压缩
              </el-button>
              <el-button size="small" text @click="jsonEscapeField('script_env')">
                <i class="fas fa-code"></i> 转义
              </el-button>
              <el-button size="small" text @click="jsonUnescapeField('script_env')">
                <i class="fas fa-unlink"></i> 去转义
              </el-button>
            </div>
            <el-input v-model="scriptEnvText" type="textarea" :rows="3" placeholder='{"KEY": "value"}' />
          </el-form-item>
        </template>

        <!-- Params Config (for API and Script tasks) -->
        <template v-if="form.task_type === 'api' || form.task_type === 'script'">
          <el-form-item label="参数配置">
            <div class="param-hint" style="margin-bottom: 8px; color: #909399; font-size: 12px;">
              枚举类型参数常用于环境切换：在API地址中使用 <code v-pre>{{param_name}}</code> 占位符引用参数值，枚举的 value 即可作为不同环境的 BaseUrl。可在「枚举参数」中预设可复用的枚举列表。枚举参数还可选择已有参数作为 key，执行时取该参数值自动映射枚举选项的实际值。列表类型用于 <code>IN (:param)</code> 子句，执行时传入多个值。
            </div>
            <div v-if="form.task_type === 'api'" class="param-hint" style="margin-bottom: 8px; color: #909399; font-size: 12px; line-height: 1.7;">
              接口占位符（API地址 / 请求头 / 请求体 / 表单字段 / 加签密钥）支持函数，如
              <code v-pre>{{random(6)}}</code> 6位随机数、
              <code v-pre>{{param | left(6)}}</code> 截取前6位、
              <code v-pre>{{param | right(4)}}</code> 截取后4位、
              <code v-pre>{{param | substr(0, 6)}}</code> 截取子串、
              <code v-pre>{{timestamp()}}</code> 时间戳。
              <el-popover placement="top-start" :width="640" trigger="click">
                <template #reference>
                  <el-button type="primary" link size="small" style="vertical-align: baseline;">查看全部函数</el-button>
                </template>
                <div style="font-size: 12px; line-height: 1.8; color: #606266;">
                  <div style="font-weight: 600; color: #303133; margin-bottom: 4px;">生成类函数</div>
                  <div><code v-pre>{{random(6)}}</code> 6位随机数字（首位非0）；<code v-pre>{{random(6, 'digits')}}</code> 允许前导0</div>
                  <div><code v-pre>{{random(8, 'alnum')}}</code> 字母数字；类型还支持 <code v-pre>'alpha'</code>、<code v-pre>'alpha_lower'</code>、<code v-pre>'alpha_upper'</code>、<code v-pre>'hex'</code>、<code v-pre>'hex_upper'</code></div>
                  <div><code v-pre>{{random_int(1000, 9999)}}</code> 区间随机整数；<code v-pre>{{uuid()}}</code> / <code v-pre>{{uuid_hex()}}</code> UUID</div>
                  <div><code v-pre>{{timestamp()}}</code> 秒级时间戳；<code v-pre>{{timestamp_ms()}}</code> 毫秒级时间戳；<code v-pre>{{now('%Y%m%d%H%M%S')}}</code> 当前时间</div>
                  <div style="font-weight: 600; color: #303133; margin: 8px 0 4px;">参数处理函数（管道 <code v-pre>{{param | 函数}}</code> 或调用 <code v-pre>{{函数(param, ...)}}</code>）</div>
                  <div><code v-pre>left(6)</code> / <code v-pre>first(6)</code> / <code v-pre>take(6)</code> 截取前N位；<code v-pre>right(4)</code> / <code v-pre>last(4)</code> 截取后N位</div>
                  <div><code v-pre>substr(0, 6)</code> 从索引0截取6位（起始索引可为负数）；<code v-pre>replace('a', 'b')</code> 替换</div>
                  <div><code v-pre>upper</code> / <code v-pre>lower</code> / <code v-pre>trim</code> / <code v-pre>length</code>；<code v-pre>md5</code> / <code v-pre>sha256</code> / <code v-pre>base64</code> / <code v-pre>urlencode</code></div>
                  <div><code v-pre>default('默认值')</code> 空值时取默认值；<code v-pre>pad_left(6, '0')</code> / <code v-pre>pad_right(6, ' ')</code> 补位</div>
                  <div style="margin-top: 6px; color: #909399;">支持链式调用：<code v-pre>{{param | trim | left(6)}}</code>，也支持嵌套：<code v-pre>{{upper(substr(param, 0, 4))}}</code></div>
                </div>
              </el-popover>
            </div>
            <div v-for="(param, idx) in form.params_config" :key="idx" class="param-row">
              <el-input v-model="param.name" placeholder="参数名" style="width: 140px" />
              <el-input v-model="param.label" placeholder="显示名称" style="width: 140px" />
              <el-select v-model="param.type" placeholder="类型" style="width: 110px">
                <el-option value="text" label="文本" />
                <el-option value="number" label="数字" />
                <el-option value="textarea" label="多行文本" />
                <el-option value="enum" label="枚举" />
                <el-option value="list" label="列表" />
              </el-select>
              <el-button type="danger" text @click="removeParam(idx)">
                <i class="fas fa-trash"></i>
              </el-button>
              <span v-if="param.type === 'list'" style="color: #e6a23c; font-size: 11px; margin-left: 4px;">
                <i class="fas fa-info-circle"></i> 用于 IN (:{{ param.name || 'param' }}) 子句，执行时传入多个值
              </span>
              <!-- 枚举选项配置 -->
              <div v-if="param.type === 'enum'" class="param-enum-options" style="width: 100%; margin-top: 6px; padding-left: 8px; border-left: 2px solid #e4e7ed;">
                <div class="param-row" style="margin-bottom: 6px;">
                  <el-select v-model="param.enum_ref" placeholder="引用全局枚举(可选)" clearable style="width: 280px" @change="onEnumRefChange(param)">
                    <el-option
                      v-for="e in globalEnums"
                      :key="e.name"
                      :label="`${e.label} (${e.name})`"
                      :value="e.name"
                    />
                  </el-select>
                  <span v-if="param.enum_ref" style="color: #67c23a; font-size: 12px; margin-left: 8px;">
                    <i class="fas fa-link"></i> 引用全局枚举，选项自动同步
                  </span>
                </div>
                <!-- 来源参数映射（仅API任务）：取已有参数的值作为key映射枚举选项 -->
                <div v-if="form.task_type === 'api'" class="param-row" style="margin-bottom: 6px;">
                  <el-select
                    v-model="param.enum_source_param"
                    placeholder="来源参数key(可选)"
                    clearable
                    style="width: 280px"
                    @change="onEnumSourceChange(param)"
                  >
                    <el-option
                      v-for="p in enumSourceParamOptions(param)"
                      :key="p.name"
                      :label="`${p.label || p.name} (${p.name})`"
                      :value="p.name"
                    />
                  </el-select>
                  <el-select v-if="param.enum_source_param" v-model="param.enum_match_field" style="width: 140px">
                    <el-option value="auto" label="自动匹配" />
                    <el-option value="value" label="匹配选项值" />
                    <el-option value="label" label="匹配显示名" />
                  </el-select>
                  <span v-if="param.enum_source_param" style="color: #409eff; font-size: 12px; margin-left: 8px;">
                    <i class="fas fa-exchange-alt"></i> 执行时取该参数值作为 key 映射枚举选项的实际值
                  </span>
                </div>
                <!-- 自定义枚举选项（仅当未引用全局枚举时显示） -->
                <template v-if="!param.enum_ref">
                  <div v-for="(opt, optIdx) in param.options" :key="optIdx" class="param-row" style="margin-bottom: 4px;">
                    <el-input v-model="opt.label" placeholder="显示名称(如:生产环境)" style="width: 180px" />
                    <el-input v-model="opt.value" placeholder="实际值(如:https://prod.api.com)" style="flex: 1" />
                    <el-button type="danger" text @click="param.options.splice(optIdx, 1)">
                      <i class="fas fa-times"></i>
                    </el-button>
                  </div>
                  <el-button type="primary" text size="small" @click="addEnumOption(param)">
                    <i class="fas fa-plus"></i> 添加枚举项
                  </el-button>
                </template>
              </div>
            </div>
            <el-button type="primary" text @click="addParam">
              <i class="fas fa-plus"></i> 添加参数
            </el-button>
          </el-form-item>
        </template>

        <!-- Param Source Script (for API and Script tasks) -->
        <template v-if="form.task_type === 'api' || form.task_type === 'script'">
          <el-divider content-position="left">
            <span style="display: inline-flex; align-items: center; gap: 6px;">
              <i class="fas fa-database" style="color: #409eff;"></i>
              参数来源
            </span>
          </el-divider>

          <el-form-item label="启用动态参数来源">
            <div class="param-source-toggle">
              <el-switch
                v-model="form.param_source_enabled"
                active-text="已启用"
                inactive-text="未启用"
                inline-prompt
                style="--el-switch-on-color: #67c23a;"
              />
              <span class="param-source-hint">
                <i class="fas fa-info-circle"></i>
                启用后，执行任务前将先执行参数来源（SQL脚本或API任务），其结果会作为额外参数注入主任务
              </span>
            </div>
          </el-form-item>

          <transition name="el-fade-in-linear">
            <div v-if="form.param_source_enabled" class="param-source-card">
              <div class="param-source-card-header">
                <i class="fas fa-plug"></i>
                <span>数据源配置</span>
              </div>

              <el-form-item label="参数来源类型">
                <el-radio-group v-model="form.param_source_type">
                  <el-radio value="sql">SQL脚本</el-radio>
                  <el-radio value="api">API任务响应</el-radio>
                </el-radio-group>
              </el-form-item>

              <template v-if="form.param_source_type === 'sql'">
                <el-form-item label="参数来源脚本">
                  <el-select v-model="form.param_source_script_id" placeholder="请选择SQL脚本" style="width: 100%" filterable clearable>
                    <el-option
                      v-for="s in sqlScripts"
                      :key="s.id"
                      :label="s.name"
                      :value="s.id"
                    />
                  </el-select>
                  <div class="param-source-hint">
                    <i class="fas fa-lightbulb"></i>
                    仅取查询结果的第一行用于填充任务参数
                  </div>
                </el-form-item>

                <el-form-item label="执行数据库">
                  <el-select v-model="form.param_source_db_id" placeholder="使用脚本默认数据库（可选）" style="width: 100%" clearable filterable>
                    <el-option
                      v-for="d in databases"
                      :key="d.id"
                      :label="d.name"
                      :value="d.id"
                    />
                  </el-select>
                  <div class="param-source-hint">
                    <i class="fas fa-lightbulb"></i>
                    不选择则使用参数来源脚本配置的默认数据库
                  </div>
                </el-form-item>
              </template>

              <template v-else>
                <el-form-item label="参数来源API任务">
                  <el-select
                    v-model="form.param_source_api_task_id"
                    placeholder="请选择API类型系统任务"
                    style="width: 100%"
                    filterable
                    clearable
                  >
                    <el-option
                      v-for="t in paramSourceApiTaskOptions"
                      :key="t.id"
                      :label="t.name"
                      :value="t.id"
                    />
                  </el-select>
                  <div class="param-source-hint">
                    <i class="fas fa-lightbulb"></i>
                    执行主任务前会先执行该API任务：当前任务执行参数中与来源任务同名的参数会传入来源任务（来源任务只接收其声明的参数以及请求模板/参数来源中引用的参数），随后用来源任务响应的JSON字段填充当前任务参数
                  </div>
                </el-form-item>

                <el-form-item label="继续执行条件">
                  <el-input
                    v-model="form.param_source_condition"
                    type="textarea"
                    :rows="2"
                    placeholder="例如: code == 0 and data.status == 'SUCCESS'（留空表示不判断，始终继续执行）"
                  />
                  <div class="param-source-hint">
                    <i class="fas fa-info-circle"></i>
                    基于依赖API任务的响应JSON判断（支持点路径，如 <code v-pre>code</code>、<code v-pre>data.token</code>、<code v-pre>data.list.0.id</code>，也可写 <code v-pre>{{data.status}}</code>）；
                    支持比较符 <code v-pre>> >= == != &lt; &lt;= contains</code> 与逻辑组合 <code v-pre>and / or</code>（<code v-pre>&& / ||</code>）。
                    条件不满足时当前任务不会发送请求，执行状态标记为「已跳过」并记录具体原因。
                  </div>
                </el-form-item>
              </template>

              <div class="param-source-divider">
                <span><i class="fas fa-exchange-alt"></i> 字段映射</span>
              </div>

              <div class="param-source-hint" style="margin-bottom: 12px;">
                <i class="fas fa-info-circle"></i>
                <template v-if="form.param_source_type === 'api'">
                  配置API响应字段到任务参数的映射关系，字段支持点路径（如 <code v-pre>data.token</code>、<code v-pre>data.list.0.id</code>）；不配置则自动合并响应JSON第一层的所有字段（参数名与响应字段名相同）。
                </template>
                <template v-else>
                  配置脚本返回字段到任务参数的映射关系；不配置则自动合并所有字段（参数名与脚本字段名相同）。
                </template>
                选择「枚举映射」时，来源字段值会作为 key，匹配枚举参数中的某个选项，并取该选项的实际值映射到目标参数。
              </div>

              <div v-if="form.param_source_param_mapping.length === 0" class="param-source-empty">
                <i class="fas fa-inbox"></i>
                <span>暂无映射，点击下方按钮添加</span>
              </div>

              <div class="param-source-mapping-list">
                <div
                  v-for="(item, idx) in form.param_source_param_mapping"
                  :key="idx"
                  class="param-source-mapping-row"
                  style="flex-wrap: wrap;"
                >
                  <el-input
                    v-model="item.source_field"
                    :placeholder="form.param_source_type === 'api' ? '响应字段路径(如 data.token)' : '脚本返回字段名'"
                    class="mapping-field"
                  />
                  <span class="mapping-arrow">
                    <i class="fas fa-arrow-right"></i>
                  </span>
                  <el-select v-model="item.mode" style="width: 120px" @change="onMappingModeChange(item)">
                    <el-option value="direct" label="直接映射" />
                    <el-option value="enum" label="枚举映射" />
                  </el-select>
                  <template v-if="item.mode === 'enum'">
                    <el-select
                      v-model="item.enum_param"
                      placeholder="选择枚举参数"
                      style="width: 170px"
                      @change="onMappingEnumChange(item)"
                    >
                      <el-option
                        v-for="p in enumParamsForMapping"
                        :key="p.name"
                        :label="`${p.label || p.name} (${p.name})`"
                        :value="p.name"
                      />
                    </el-select>
                    <el-select v-model="item.match_field" placeholder="枚举 key" style="width: 130px">
                      <el-option value="value" label="匹配选项值" />
                      <el-option value="label" label="匹配显示名" />
                      <el-option value="auto" label="自动匹配" />
                    </el-select>
                    <span class="mapping-arrow">
                      <i class="fas fa-arrow-right"></i>
                    </span>
                    <el-input v-model="item.target_param" placeholder="目标参数名(默认同枚举参数)" style="width: 190px" />
                    <el-input v-model="item.fallback" placeholder="未匹配默认值(可选)" style="width: 160px" />
                  </template>
                  <el-input v-else v-model="item.target_param" placeholder="任务参数名" class="mapping-field" />
                  <el-button
                    type="danger"
                    circle
                    size="small"
                    @click="form.param_source_param_mapping.splice(idx, 1)"
                    class="mapping-delete"
                  >
                    <i class="fas fa-trash-alt"></i>
                  </el-button>
                </div>
              </div>

              <el-button
                type="primary"
                plain
                size="small"
                @click="addParamSourceMapping"
                class="param-source-add-btn"
              >
                <i class="fas fa-plus"></i>
                <span>添加字段映射</span>
              </el-button>

              <div class="param-source-warning">
                <i class="fas fa-exclamation-triangle"></i>
                <span>若参数来源（脚本/API任务）执行失败或未返回结果，将中止主任务执行</span>
              </div>
            </div>
          </transition>
        </template>

        <!-- Signing Config (only for API tasks) -->
        <template v-if="form.task_type === 'api'">
          <el-divider content-position="left">加签配置</el-divider>
        <el-form-item label="启用加签">
          <el-switch v-model="form.sign_enabled" />
        </el-form-item>
        <template v-if="form.sign_enabled">
          <el-form-item label="加签密钥">
            <el-input v-model="form.sign_key" :placeholder="'签名密钥，支持参数占位符，如 {{app_secret}}'" show-password />
            <div style="color: #909399; font-size: 12px; margin-top: 4px;">
              支持参数占位符：如填写 <code v-pre>{{app_secret}}</code>，执行时用参数「app_secret」的值作为密钥（该参数不会重复发送到请求中）
            </div>
          </el-form-item>
          <el-form-item label="加签方法">
            <el-select v-model="form.sign_method" placeholder="选择加签方法" style="width: 200px">
              <el-option value="md5" label="MD5" />
              <el-option value="sha256" label="SHA256" />
              <el-option value="hmac_sha256" label="HMAC-SHA256" />
              <el-option value="md5_upper" label="MD5(大写)" />
            </el-select>
          </el-form-item>
          <el-form-item label="签名字段名">
            <el-input v-model="form.sign_param_name" placeholder="sign" style="width: 200px" />
          </el-form-item>
          <el-form-item label="签名附加方式">
            <el-radio-group v-model="form.sign_append_type">
              <el-radio value="query">URL参数</el-radio>
              <el-radio value="body">请求体</el-radio>
              <el-radio value="header">请求头</el-radio>
            </el-radio-group>
          </el-form-item>
        </template>
        </template>

        <!-- Response Mapping (only for API tasks) -->
        <template v-if="form.task_type === 'api'">
          <el-divider content-position="left">响应字段映射</el-divider>
          <el-form-item label="字段映射">
            <div class="mapping-hint" style="margin-bottom: 8px; color: #909399; font-size: 12px;">
              配置API响应字段的意义枚举映射；勾选「业务状态」后，以业务返回码判断任务成功或失败（如 code: 0 → 成功，其他 → 失败），并可指定失败原因字段
            </div>
            <div v-for="(item, idx) in form.response_mapping" :key="idx" class="mapping-row" style="margin-bottom: 12px;">
              <div style="display: flex; gap: 8px; align-items: center; flex-wrap: wrap; margin-bottom: 6px;">
                <el-input v-model="item.field" placeholder="字段路径(如status或data.code)" style="width: 180px" />
                <el-input v-model="item.label" placeholder="字段含义(如状态)" style="width: 120px" />
                <el-checkbox v-model="item.is_status">业务状态</el-checkbox>
                <el-button type="danger" text @click="form.response_mapping.splice(idx, 1)">
                  <i class="fas fa-trash"></i>
                </el-button>
              </div>
              <div v-if="item.is_status" style="display: flex; gap: 8px; align-items: center; flex-wrap: wrap; margin-bottom: 6px; padding-left: 0;">
                <span style="font-size: 12px; color: #606266; white-space: nowrap;">成功值：</span>
                <el-input v-model="item.success_value" placeholder="如 0" style="width: 100px" />
                <span style="font-size: 12px; color: #606266; white-space: nowrap;">失败原因字段：</span>
                <el-input v-model="item.error_field" placeholder="如 data.msg 或 msg" style="width: 180px" />
              </div>
              <div class="mapping-enum" style="flex: 1;">
                <div v-for="(val, key) in item.mappingEntries" :key="key" style="display: flex; gap: 4px; margin-bottom: 4px;">
                  <el-input v-model="item.mappingEntries[key].key" placeholder="原始值" style="width: 100px" />
                  <span style="line-height: 32px; color: #909399;">→</span>
                  <el-input v-model="item.mappingEntries[key].value" placeholder="含义" style="width: 100px" />
                  <el-button type="danger" text @click="item.mappingEntries.splice(key, 1)"><i class="fas fa-times"></i></el-button>
                </div>
                <el-button type="primary" text size="small" @click="item.mappingEntries.push({key: '', value: ''})">
                  <i class="fas fa-plus"></i> 添加枚举
                </el-button>
              </div>
            </div>
            <el-button type="primary" text @click="addResponseMapping">
              <i class="fas fa-plus"></i> 添加字段映射
            </el-button>
          </el-form-item>
        </template>
      </el-form>

      <template #footer>
        <div class="dialog-footer">
          <el-button @click="dialogVisible = false">取消</el-button>
          <el-button type="primary" :loading="submitting" @click="handleSubmit">
            <i class="fas fa-check"></i> {{ isEdit ? '保存修改' : '创建' }}
          </el-button>
        </div>
      </template>
    </el-dialog>

    <!-- Execute Dialog -->
    <el-dialog
      v-model="executeDialogVisible"
      title="执行任务"
      width="600px"
      destroy-on-close
      :close-on-click-modal="false"
    >
      <div v-if="currentTask">
        <p style="margin-bottom: 16px;">
          <strong>任务:</strong> {{ currentTask.name }}
          <el-tag size="small" style="margin-left: 8px">{{ currentTask.task_type }}</el-tag>
        </p>
        <el-alert
          v-if="currentTask.param_source_enabled"
          :title="currentTask.param_source_type === 'api'
            ? '此任务启用参数来源API任务，执行前将先执行来源API任务获取动态参数；若执行失败或无返回将中止主任务'
            : '此任务启用了参数来源脚本，执行前将先运行 SQL 脚本获取动态参数；若执行失败或无返回将中止主任务'"
          type="warning"
          :closable="false"
          show-icon
          style="margin-bottom: 16px"
        >
          <template #title>
            <span style="display: inline-flex; align-items: center; gap: 6px; font-weight: 600;">
              <i class="fas fa-database"></i>
              {{ currentTask.param_source_type === 'api' ? '已启用参数来源API任务' : '已启用参数来源脚本' }}
            </span>
          </template>
        </el-alert>
        <el-form label-width="100px" label-position="right">
          <el-form-item v-if="currentTaskDatabases.length > 0 && currentTask.task_type === 'sql'" label="数据库连接">
            <el-select v-model="executeDatabaseId" placeholder="全部数据库（默认）" clearable style="width: 100%">
              <el-option
                v-for="db in currentTaskDatabases"
                :key="db.id"
                :label="db.name"
                :value="db.id"
              />
            </el-select>
            <div style="color: #909399; font-size: 12px; margin-top: 4px">不选择则默认在所有关联数据库上执行</div>
          </el-form-item>
          <el-form-item v-for="param in currentTaskParamsConfig" :key="param.name">
            <template #label>
              <span v-if="(currentTask.task_type === 'sql' || param.required) && !(param.type === 'enum' && param.enum_source_param)" style="color: #f56c6c">* </span>{{ param.label || param.name }}
            </template>
            <div v-if="param.type === 'enum' && param.enum_source_param" style="width: 100%; color: #909399; font-size: 13px;">
              <i class="fas fa-exchange-alt"></i>
              由参数「{{ paramLabel(param.enum_source_param) }}」的值自动映射枚举选项，无需手动选择
            </div>
            <el-select
              v-else-if="param.type === 'enum'"
              v-model="executeParams[param.name]"
              :placeholder="`请选择 ${param.label || param.name}`"
              style="width: 100%"
            >
              <el-option
                v-for="opt in (param.options || [])"
                :key="opt.value"
                :label="opt.label || opt.value"
                :value="opt.value"
              />
            </el-select>
            <el-input
              v-else-if="param.type === 'textarea'"
              v-model="executeParams[param.name]"
              type="textarea"
              :rows="3"
              :placeholder="`请输入 ${param.label || param.name}`"
            />
            <div v-else-if="param.type === 'list'" style="width: 100%">
              <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 6px; min-height: 28px;">
                <el-tag
                  v-for="(item, idx) in executeParams[param.name]"
                  :key="idx"
                  closable
                  size="small"
                  @close="executeParams[param.name].splice(idx, 1)"
                >{{ item }}</el-tag>
              </div>
              <div style="display: flex; gap: 6px;">
                <el-input
                  v-model="newListItem"
                  size="small"
                  :placeholder="`输入值后回车添加，支持逗号分隔批量添加`"
                  style="flex: 1"
                  @keyup.enter="addListItems(param.name)"
                />
                <el-button size="small" type="primary" @click="addListItems(param.name)">添加</el-button>
              </div>
            </div>
            <el-input-number
              v-else-if="param.type === 'number'"
              v-model="executeParams[param.name]"
              :placeholder="`请输入 ${param.label || param.name}`"
              style="width: 100%"
            />
            <el-input
              v-else
              v-model="executeParams[param.name]"
              :placeholder="`请输入 ${param.label || param.name}`"
            />
          </el-form-item>
          <el-empty v-if="currentTaskParamsConfig.length === 0" description="此任务无需参数" :image-size="60" />
        </el-form>
        <div v-if="currentTaskParamsConfig.length > 0 && !allParamsFilled" style="color: #e6a23c; font-size: 13px; margin-top: 8px; text-align: center;">
          <i class="fas fa-exclamation-triangle"></i> 请填写所有必填参数后才能执行
        </div>
      </div>

      <template #footer>
        <div class="dialog-footer">
          <el-button @click="executeDialogVisible = false">取消</el-button>
          <el-button
            type="primary"
            :loading="executing"
            :disabled="currentTaskParamsConfig.length > 0 && !allParamsFilled"
            @click="handleExecute"
          >
            <i class="fas fa-play"></i> 立即执行
          </el-button>
        </div>
      </template>
    </el-dialog>

    <!-- Execution Detail Dialog -->
    <el-dialog
      v-model="detailDialogVisible"
      title="执行详情"
      width="800px"
      destroy-on-close
    >
      <div v-if="currentExecution" class="execution-detail">
        <el-descriptions :column="2" border>
          <el-descriptions-item label="执行ID">{{ currentExecution.execution_id }}</el-descriptions-item>
          <el-descriptions-item label="任务名称">{{ currentExecution.system_task_name }}</el-descriptions-item>
          <el-descriptions-item label="任务类型">{{ currentExecution.system_task_type }}</el-descriptions-item>
          <el-descriptions-item label="状态">
            <el-tag :type="statusType(currentExecution.status)" size="small">
              {{ statusLabel(currentExecution.status) }}
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="开始时间">{{ currentExecution.started_at || '-' }}</el-descriptions-item>
          <el-descriptions-item label="完成时间">{{ currentExecution.completed_at || '-' }}</el-descriptions-item>
        </el-descriptions>

        <div class="detail-section">
          <div class="detail-section-title">参数值</div>
          <pre v-if="Object.keys(currentExecution.params_values || {}).length > 0" class="json-pre">{{ JSON.stringify(currentExecution.params_values, null, 2) }}</pre>
          <span v-else style="color: #c0c4cc">无参数</span>
        </div>

        <div class="detail-section">
          <div class="detail-section-title">执行结果</div>
          <pre v-if="currentExecution.result_data && Object.keys(currentExecution.result_data).length > 0" class="json-pre">{{ JSON.stringify(currentExecution.result_data, null, 2) }}</pre>
          <span v-else style="color: #c0c4cc">无结果</span>
        </div>

        <div class="detail-section">
          <div class="detail-section-title">执行日志</div>
          <div v-if="currentExecution.logs && currentExecution.logs.length > 0" class="log-list">
            <div v-for="(log, idx) in currentExecution.logs" :key="idx" class="log-item">
              <span class="log-time">{{ log.time }}</span>
              <el-tag :type="logLevelType(log.level)" size="small" style="margin: 0 8px">{{ log.level }}</el-tag>
              <span class="log-message">{{ log.message }}</span>
            </div>
          </div>
          <span v-else style="color: #c0c4cc">无日志</span>
        </div>

        <div v-if="currentExecution.status === 'skipped'" class="detail-section">
          <div class="detail-section-title" style="color: #e6a23c">跳过原因</div>
          <el-alert
            :title="(currentExecution.result_data && currentExecution.result_data.skip_reason) || currentExecution.error_message || '条件不满足，已跳过'"
            type="warning"
            :closable="false"
            show-icon
          />
        </div>

        <div v-if="currentExecution.error_message && currentExecution.status !== 'skipped'" class="detail-section">
          <div class="detail-section-title" style="color: #f56c6c">错误信息</div>
          <el-alert :title="currentExecution.error_message" type="error" :closable="false" show-icon />
        </div>
      </div>
    </el-dialog>

    <!-- 批量执行对话框 -->
    <el-dialog
      v-model="batchDialogVisible"
      title="批量执行系统任务"
      width="760px"
      :close-on-click-modal="false"
      destroy-on-close
    >
      <el-form label-width="100px">
        <el-form-item label="系统任务" required>
          <el-select
            v-model="batchTaskId"
            filterable
            placeholder="请选择需要批量执行的任务"
            style="width: 100%"
            @change="handleBatchTaskChange"
          >
            <el-option
              v-for="task in batchTaskOptions"
              :key="task.id"
              :label="`${task.name}（${taskTypeLabel(task.task_type)}）`"
              :value="task.id"
            />
          </el-select>
        </el-form-item>

        <el-form-item
          v-if="batchSelectedTask && batchSelectedTask.task_type === 'api' && batchSelectedTask.ssh_config_id"
          label="远程执行"
        >
          <el-alert
            type="success"
            :closable="false"
            show-icon
            title="该任务需经跳板机远程执行：批量模式会先分批打包 curl 命令，再一次性下发目标机批量执行并回传每行响应，无需逐行建立 SSH 连接。"
          />
        </el-form-item>

        <el-form-item label="参数文件" required>
          <div style="width: 100%">
            <el-upload
              ref="batchUploadRef"
              drag
              :auto-upload="false"
              :show-file-list="false"
              accept=".xlsx,.xls,.csv"
              :on-change="handleBatchFileChange"
              style="width: 100%"
            >
              <i class="fas fa-cloud-upload-alt" style="font-size: 32px; color: #c0c4cc"></i>
              <div class="el-upload__text">将 Excel/CSV 文件拖到此处，或 <em>点击上传</em></div>
            </el-upload>
            <div style="margin-top: 6px; font-size: 12px; color: #909399">
              支持 .xlsx / .xls / .csv，第一行为表头，每一行将执行一次该任务
            </div>
            <div v-if="batchUploading" style="margin-top: 8px; font-size: 12px; color: #409eff">
              <i class="fas fa-spinner fa-spin"></i> 正在解析文件...
            </div>
            <div v-else-if="batchFileInfo" style="margin-top: 8px; font-size: 12px; color: #67c23a">
              <i class="fas fa-check-circle"></i>
              {{ batchFileInfo.file_name }}，共 {{ batchFileInfo.row_count }} 行，{{ batchFileInfo.columns.length }} 列
            </div>
          </div>
        </el-form-item>

        <el-form-item v-if="batchTaskDatabases.length" label="数据库连接">
          <el-select v-model="batchDatabaseId" placeholder="请选择数据库连接" style="width: 100%">
            <el-option
              v-for="dbItem in batchTaskDatabases"
              :key="dbItem.id"
              :label="dbItem.name"
              :value="dbItem.id"
            />
          </el-select>
        </el-form-item>

        <el-form-item v-if="batchTaskId" label="字段映射">
          <div style="width: 100%">
            <div v-if="batchParamMappings.length === 0" style="font-size: 12px; color: #909399; margin-bottom: 8px">
              该任务没有需要填写的参数，将按文件行数重复执行。
            </div>
            <el-table v-else :data="batchParamMappings" size="small" border style="width: 100%">
              <el-table-column label="任务参数" min-width="160">
                <template #default="{ row }">
                  <span>{{ row.label }}</span>
                  <el-tag v-if="row.required" type="danger" size="small" style="margin-left: 6px">必填</el-tag>
                  <el-tag v-if="row.auto" type="info" size="small" style="margin-left: 6px">自动映射</el-tag>
                </template>
              </el-table-column>
              <el-table-column label="映射文件列" min-width="180">
                <template #default="{ row }">
                  <el-select
                    v-model="row.column"
                    clearable
                    filterable
                    :disabled="row.auto"
                    placeholder="选择列"
                    style="width: 100%"
                  >
                    <el-option
                      v-for="col in batchFileColumns"
                      :key="col"
                      :label="col"
                      :value="col"
                    />
                  </el-select>
                </template>
              </el-table-column>
              <el-table-column label="固定值" min-width="160">
                <template #default="{ row }">
                  <!-- 枚举类型参数：未映射文件列时用下拉选择枚举值 -->
                  <el-select
                    v-if="row.type === 'enum' && !row.auto && (row.options || []).length > 0"
                    v-model="row.value"
                    clearable
                    filterable
                    :disabled="!!row.column"
                    :placeholder="row.column ? '已使用映射列' : '未映射时使用'"
                    style="width: 100%"
                  >
                    <el-option
                      v-for="opt in row.options"
                      :key="opt.value"
                      :label="opt.label || opt.value"
                      :value="opt.value"
                    />
                  </el-select>
                  <el-input
                    v-else
                    v-model="row.value"
                    :disabled="row.auto || !!row.column"
                    :placeholder="row.column ? '已使用映射列' : '未映射时使用'"
                  />
                </template>
              </el-table-column>
            </el-table>
            <div style="margin-top: 6px; font-size: 12px; color: #909399">
              列表类型参数映射的单元格可用逗号分隔多个值；优先级：映射文件列 &gt; 固定值。
            </div>
          </div>
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="batchDialogVisible = false">取消</el-button>
        <el-button
          type="primary"
          :loading="batchExecuting"
          :disabled="!batchMappingValid"
          @click="handleBatchExecute"
        >
          开始批量执行
        </el-button>
      </template>
    </el-dialog>

    <!-- Execution Progress Dialog -->
    <el-dialog
      v-model="progressDialogVisible"
      :title="progressTitle"
      width="600px"
      :close-on-click-modal="false"
      @close="handleProgressDialogClose"
    >
      <div class="progress-content">
        <el-progress :percentage="progressValue" :status="progressStatus" />
        <div class="progress-status">
          <el-tag :type="statusType(progressStatusText)" size="small">{{ statusLabel(progressStatusText) }}</el-tag>
          <span v-if="progressElapsed > 0" style="margin-left: 10px; font-size: 12px; color: #909399">
            已耗时 {{ formatElapsed(progressElapsed) }}
          </span>
        </div>
        <div v-if="progressHint" style="margin-top: 8px">
          <el-alert :title="progressHint" type="info" :closable="false" show-icon />
        </div>
        <div v-if="progressSummary" style="margin-top: 8px; font-size: 13px; color: #606266">
          {{ progressSummary }}
        </div>
        <div class="progress-logs">
          <div v-for="(log, idx) in progressLogs" :key="idx" class="log-item">
            <span class="log-time">{{ log.time }}</span>
            <el-tag :type="logLevelType(log.level)" size="small" style="margin: 0 8px">{{ log.level }}</el-tag>
            <span class="log-message">{{ log.message }}</span>
          </div>
        </div>
        <div v-if="progressNoData" style="margin-top: 12px">
          <el-alert
            title="未生成结果文件"
            type="warning"
            :closable="false"
            show-icon
            description="本次批量执行没有可汇总的数据（可能所有行均执行失败或未返回数据），请查看执行日志。"
          />
        </div>
      </div>
      <template #footer>
        <div style="display: flex; justify-content: flex-end; gap: 8px;">
          <el-button v-if="!progressDone" type="info" plain @click="hideProgressDialog">
            后台运行（关闭窗口）
          </el-button>
          <el-button v-if="progressDone && progressDownloadUrl" type="success" @click="downloadBatchOutput()">
            <i class="fas fa-download"></i> 下载结果Excel
          </el-button>
          <el-button v-if="progressDone" @click="progressDialogVisible = false">关闭</el-button>
        </div>
      </template>
    </el-dialog>

    <!-- 枚举参数管理对话框 -->
    <el-dialog v-model="enumsDialogVisible" title="枚举参数管理" width="780px" :close-on-click-modal="false">
      <p style="color: #909399; margin-bottom: 16px; font-size: 12px;">
        <i class="fas fa-info-circle"></i>
        此处定义的枚举参数可被任意 API 类型系统任务引用。每个枚举包含一组选项（显示名称+实际值），常用于多环境 BaseUrl 切换等场景。
      </p>
      <div v-for="(enumItem, idx) in globalEnumsEditList" :key="idx" class="enum-block" style="border: 1px solid #e4e7ed; border-radius: 4px; padding: 12px; margin-bottom: 12px;">
        <div class="param-row" style="margin-bottom: 8px;">
          <el-input v-model="enumItem.name" placeholder="枚举名称(唯一,如:env)" style="width: 200px" />
          <el-input v-model="enumItem.label" placeholder="显示名称(如:环境)" style="width: 200px" />
          <el-button type="danger" text @click="globalEnumsEditList.splice(idx, 1)">
            <i class="fas fa-trash"></i> 删除枚举
          </el-button>
        </div>
        <div style="padding-left: 8px; border-left: 2px solid #e4e7ed;">
          <div v-for="(opt, optIdx) in enumItem.options" :key="optIdx" class="param-row" style="margin-bottom: 4px;">
            <el-input v-model="opt.label" placeholder="显示名称(如:生产环境)" style="width: 200px" />
            <el-input v-model="opt.value" placeholder="实际值(如:https://prod.api.com)" style="flex: 1" />
            <el-button type="danger" text @click="enumItem.options.splice(optIdx, 1)">
              <i class="fas fa-times"></i>
            </el-button>
          </div>
          <el-button type="primary" text size="small" @click="enumItem.options.push({ label: '', value: '' })">
            <i class="fas fa-plus"></i> 添加选项
          </el-button>
        </div>
      </div>
      <el-button type="primary" plain @click="globalEnumsEditList.push({ name: '', label: '', options: [{ label: '', value: '' }] })">
        <i class="fas fa-plus"></i> 添加枚举
      </el-button>
      <template #footer>
        <el-button @click="enumsDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="savingEnums" @click="handleSaveEnums">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted, onActivated, onUnmounted, watch } from 'vue'
import { useRouter } from 'vue-router'
import api from '../api'
import { useAppStore } from '../stores'
import { ElMessage, ElMessageBox } from 'element-plus'

const store = useAppStore()
const router = useRouter()
const activeTab = ref('tasks')
const loading = ref(false)
const executionLoading = ref(false)
const submitting = ref(false)
const executing = ref(false)
const dialogVisible = ref(false)
const executeDialogVisible = ref(false)
const detailDialogVisible = ref(false)
const progressDialogVisible = ref(false)
const isEdit = ref(false)
const editId = ref(null)
const formRef = ref(null)
const tableRef = ref(null)
const selectedRows = ref([])
const selectedExecutionRows = ref([])
const taskList = ref([])
const executionList = ref([])
const sqlScripts = ref([])
const databases = ref([])
const currentTask = ref(null)
const currentExecution = ref(null)
const executeParams = reactive({})
const executeDatabaseId = ref(null)
const newListItem = ref('')

const currentTaskParamsConfig = computed(() => {
  if (!currentTask.value) return []
  const params = getTaskParamsConfig(currentTask.value)
  // 对enum类型参数：若引用了全局枚举，从globalEnums加载options
  return params.map(p => {
    if (p.type === 'enum' && p.enum_ref) {
      const refEnum = globalEnums.value.find(e => e.name === p.enum_ref)
      if (refEnum && refEnum.options) {
        return { ...p, options: refEnum.options }
      }
    }
    return p
  })
})

// 参数名对应的显示名称
function paramLabel(name) {
  const param = currentTaskParamsConfig.value.find(p => p.name === name)
  return param ? (param.label || param.name) : name
}

// 所有必填参数是否已填写（SQL类型任务所有参数必填，enum类型参数必填）
const allParamsFilled = computed(() => {
  if (!currentTask.value) return false
  const params = currentTaskParamsConfig.value
  if (params.length === 0) return true
  if (currentTask.value.task_type === 'sql' || currentTask.value.task_type === 'script') {
    return params.every(p => {
      const v = executeParams[p.name]
      if (p.type === 'list') return Array.isArray(v) && v.length > 0
      return v !== undefined && v !== null && v !== ''
    })
  }
  // API类型：required字段 或 enum类型 视为必填（由来源参数自动映射的枚举无需手填）
  return params.filter(p => (p.required || p.type === 'enum') && !(p.type === 'enum' && p.enum_source_param)).every(p => {
    const v = executeParams[p.name]
    if (p.type === 'list') return Array.isArray(v) && v.length > 0
    return v !== undefined && v !== null && v !== ''
  })
})

// 列表参数：添加项（支持逗号/中文逗号分隔批量添加）
function addListItems(paramName) {
  const raw = newListItem.value.trim()
  if (!raw) return
  const items = raw.split(/[,，]/).map(s => s.trim()).filter(Boolean)
  if (!executeParams[paramName]) executeParams[paramName] = []
  executeParams[paramName].push(...items)
  newListItem.value = ''
}

// 当前任务关联的数据库连接列表
const currentTaskDatabases = computed(() => {
  if (!currentTask.value) return []
  const dbIds = currentTask.value.database_ids || []
  if (dbIds.length <= 1) return []  // 只有一个或没有，不需要选择
  return databases.value.filter(d => dbIds.includes(d.id))
})

const progressValue = ref(0)
const progressStatus = ref('')
const progressStatusText = ref('pending')
const progressLogs = ref([])
const progressDone = ref(false)
const progressTitle = ref('执行中...')
const progressSummary = ref('')
const progressNoData = ref(false)
const progressDownloadUrl = ref('')
const progressElapsed = ref(0)
const progressHint = ref('')
let eventSource = null
let progressClockTimer = null
let progressWatchdogTimer = null
let progressReconnectTimer = null
let progressStartedAt = 0
let progressLastMessageAt = 0
let progressLastChangeAt = 0
let progressRetryCount = 0

// 批量执行
const batchDialogVisible = ref(false)
const batchUploadRef = ref(null)
const batchTaskId = ref(null)
const batchFileInfo = ref(null)
const batchUploading = ref(false)
const batchExecuting = ref(false)
const batchParamMappings = ref([])
const batchDatabaseId = ref(null)
const batchTaskOptions = computed(() => taskList.value.filter(t => t.is_enabled !== false))
const batchSelectedTask = computed(() => taskList.value.find(t => t.id === batchTaskId.value) || null)
const batchFileColumns = computed(() => batchFileInfo.value?.columns || [])
const batchTaskDatabases = computed(() => {
  if (!batchSelectedTask.value) return []
  const dbIds = batchSelectedTask.value.database_ids || []
  if (dbIds.length <= 1) return []
  return databases.value.filter(d => dbIds.includes(d.id))
})
const batchMappingValid = computed(() => {
  if (!batchTaskId.value || !batchFileInfo.value) return false
  return batchParamMappings.value.every(row => {
    if (row.auto || !row.required) return true
    if (row.column) return true
    return row.value !== null && row.value !== undefined && String(row.value).trim() !== ''
  })
})

function taskTypeLabel(type) {
  return { sql: 'SQL查询', api: 'API请求', script: '脚本' }[type] || type
}

const defaultForm = {
  name: '',
  description: '',
  ai_notes: '',
  task_type: 'sql',
  script_id: null,
  database_ids: [],
  api_method: 'POST',
  api_url: '',
  api_headers: {},
  api_body: '',
  api_body_type: 'json',
  api_body_params: [],
  api_timeout: 30,
  api_exec_mode: 'direct',
  ssh_config_id: null,
  target_ssh_config_id: null,
  params_config: [],
  response_mapping: [],
  param_source_enabled: false,
  param_source_type: 'sql',
  param_source_script_id: null,
  param_source_db_id: null,
  param_source_api_task_id: null,
  param_source_condition: '',
  param_source_param_mapping: [],
  sign_enabled: false,
  sign_key: '',
  sign_method: 'md5',
  sign_param_name: 'sign',
  sign_append_type: 'query',
  is_enabled: true,
  script_type: 'python',
  script_path: '',
  script_timeout: 60,
  script_env: {},
}

const form = reactive({ ...defaultForm })

// SSH 配置列表（API任务通过跳板机登录目标机执行curl时使用）
const sshConfigs = ref([])

async function fetchSshConfigs() {
  try {
    const res = await api.ssh.list()
    sshConfigs.value = res.data || res || []
  } catch {
    sshConfigs.value = []
  }
}

function sshConfigLabel(id) {
  const config = sshConfigs.value.find(item => item.id === id)
  return config ? `${config.name}(${config.host})` : (id ? `#${id}` : '-')
}

// API 任务列表的 Body 摘要（表单类型显示字段数量，JSON/Raw 显示片段）
function apiBodySummary(row) {
  const bodyType = row.api_body_type || 'json'
  if (bodyType === 'none') return ''
  if (bodyType === 'form_urlencoded' || bodyType === 'form_data') {
    const count = (row.api_body_params || []).filter(p => (p.key || '').trim()).length
    return count ? `${bodyType === 'form_data' ? 'form-data' : 'x-www-form-urlencoded'} (${count} 个字段)` : ''
  }
  const body = row.api_body || ''
  if (!body) return ''
  return body.length > 50 ? `${body.substring(0, 50)}...` : body
}

// 跳板机/目标机分离：目标机列表通过跳板机实测登录后自动拉取
const jumpHostOptions = computed(() => sshConfigs.value.filter(item => item.is_jump_host))
const sshProbing = ref(false)
const sshProbeLoaded = ref(false)
const sshProbeFailed = ref('')
const sshProbeNotice = ref('')
const sshAuthorizedIps = ref([])
const sshProbeSample = ref('')
const probedTargets = ref([])
const bastionMenuCount = computed(() => probedTargets.value.filter(t => t.bastion_index).length)

function targetOptionLabel(item) {
  const prefix = item.bastion_index ? `#${item.bastion_index} ` : ''
  return `${prefix}${item.name} (${item.username}@${item.host}:${item.port})`
}

function resetProbedTargets() {
  sshProbeLoaded.value = false
  sshProbeFailed.value = ''
  sshProbeNotice.value = ''
  sshAuthorizedIps.value = []
  sshProbeSample.value = ''
  probedTargets.value = []
}

function showProbeSample() {
  ElMessageBox.alert(
    `<pre style="white-space: pre-wrap; word-break: break-all; font-size: 12px; max-height: 60vh; overflow: auto; margin: 0">${(sshProbeSample.value || '').replace(/[<>&]/g, c => ({ '<': '&lt;', '>': '&gt;', '&': '&amp;' }[c]))}</pre>`,
    '跳板机原始返回内容',
    { dangerouslyUseHTMLString: true, confirmButtonText: '关闭' }
  ).catch(() => {})
}

async function handleJumpHostChange(jumpId) {
  form.target_ssh_config_id = null
  resetProbedTargets()
  if (!jumpId) return
  sshProbing.value = true
  try {
    const res = await api.ssh.targets(jumpId)
    if (res && res.success) {
      sshProbeLoaded.value = true
      probedTargets.value = res.data || []
      sshAuthorizedIps.value = res.authorized_ips || []
      sshProbeSample.value = res.sample || ''
      const authorized = res.authorized_total || 0
      const unmatched = (res.unmatched || []).length
      const skipped = (res.unreachable || []).length
      sshProbeNotice.value = res.notice || (authorized > 0
        ? `跳板机授权 ${authorized} 台主机，匹配平台配置 ${probedTargets.value.length} 台${unmatched > 0 ? `，另有 ${unmatched} 台未在平台配置` : ''}`
        : '')
      if (probedTargets.value.length === 0) {
        sshProbeFailed.value = res.notice || '该跳板机下暂无可登录的目标机，可在「SSH 配置管理」中补充配置'
      } else {
        if (unmatched > 0) {
          ElMessage.warning(`跳板机授权 ${authorized} 台，已匹配 ${probedTargets.value.length} 台可登录，${unmatched} 台未在平台配置`)
        } else if (skipped > 0) {
          ElMessage.warning(`已拉取 ${probedTargets.value.length} 台可登录目标机，${skipped} 台无法登录已隐藏`)
        }
      }
    } else {
      sshProbeFailed.value = (res && res.message) || '目标机探测失败'
    }
  } catch (e) {
    sshProbeFailed.value = e?.message || '目标机探测失败'
  } finally {
    sshProbing.value = false
  }
}

// 本地脚本上传
const uploadingScript = ref(false)
const scriptCreateDirs = ref(false)
const uploadedScriptName = ref('')

async function onScriptFileChange(file) {
  const raw = file.raw || file
  if (!raw) return
  if (!form.script_path || !form.script_path.trim()) {
    ElMessage.warning('请先填写脚本存放路径（含文件名）')
    return
  }
  const fd = new FormData()
  fd.append('file', raw)
  fd.append('script_path', form.script_path.trim())
  fd.append('create_dirs', scriptCreateDirs.value ? 'true' : 'false')
  uploadingScript.value = true
  try {
    const res = await api.systemTask.uploadScript(fd)
    const savedPath = res.data?.data?.script_path || form.script_path.trim()
    form.script_path = savedPath
    uploadedScriptName.value = res.data?.data?.file_name || raw.name
    ElMessage.success(res.data?.message || '脚本上传成功')
  } catch (e) {
    ElMessage.error(e?.response?.data?.message || '脚本上传失败')
  } finally {
    uploadingScript.value = false
  }
}

const apiHeadersText = computed({
  get() {
    return form.api_headers ? JSON.stringify(form.api_headers, null, 2) : ''
  },
  set(val) {
    try {
      form.api_headers = val ? JSON.parse(val) : {}
    } catch {
      form.api_headers = {}
    }
  }
})

// 请求头 key-value 编辑
const headerEntries = ref([])
const showRawHeaders = ref(false)

// 从 form.api_headers 同步到 headerEntries
function syncEntriesFromHeaders() {
  try {
    const obj = form.api_headers || {}
    headerEntries.value = Object.keys(obj).map(k => ({ key: k, value: String(obj[k]) }))
  } catch {
    headerEntries.value = []
  }
}

// 从 headerEntries 同步到 form.api_headers
function syncHeadersFromEntries() {
  const obj = {}
  headerEntries.value.forEach(h => {
    if (h.key.trim()) obj[h.key.trim()] = h.value
  })
  form.api_headers = obj
}

// 判断当前 Content-Type 是否匹配
function isContentType(type) {
  const ct = (form.api_headers || {})['Content-Type'] || ''
  return ct.toLowerCase().includes(type.toLowerCase())
}

// 快速选择预设请求头
function presetHeader(preset) {
  const existing = JSON.parse(JSON.stringify(form.api_headers || {}))
  if (preset === 'none') {
    delete existing['Content-Type']
    form.api_headers = existing
    syncEntriesFromHeaders()
    return
  }
  const ctMap = {
    json: 'application/json',
    form: 'application/x-www-form-urlencoded',
    multipart: 'multipart/form-data',
  }
  existing['Content-Type'] = ctMap[preset]
  form.api_headers = existing
  // 同步切换请求体类型，避免 Header 与 Body 类型不一致
  if (preset === 'form') form.api_body_type = 'form_urlencoded'
  else if (preset === 'multipart') form.api_body_type = 'form_data'
  else if (preset === 'json') form.api_body_type = 'json'
  syncEntriesFromHeaders()
}

const scriptEnvText = computed({
  get() {
    return form.script_env ? JSON.stringify(form.script_env, null, 2) : ''
  },
  set(val) {
    try {
      form.script_env = val ? JSON.parse(val) : {}
    } catch {
      form.script_env = {}
    }
  }
})

function getJsonFieldText(field) {
  if (field === 'api_headers') return apiHeadersText.value
  if (field === 'api_body') return form.api_body
  if (field === 'script_env') return scriptEnvText.value
  return ''
}

function setJsonFieldText(field, val) {
  if (field === 'api_headers') apiHeadersText.value = val
  else if (field === 'api_body') form.api_body = val
  else if (field === 'script_env') scriptEnvText.value = val
}

function jsonBeautifyField(field) {
  const text = getJsonFieldText(field).trim()
  if (!text) return
  try {
    setJsonFieldText(field, JSON.stringify(JSON.parse(text), null, 2))
  } catch {
    ElMessage.warning('JSON 格式不正确，无法美化')
  }
}

function jsonCompressField(field) {
  const text = getJsonFieldText(field).trim()
  if (!text) return
  try {
    setJsonFieldText(field, JSON.stringify(JSON.parse(text)))
  } catch {
    ElMessage.warning('JSON 格式不正确，无法压缩')
  }
}

function jsonEscapeField(field) {
  const text = getJsonFieldText(field)
  if (!text) return
  setJsonFieldText(field, JSON.stringify(text))
}

function jsonUnescapeField(field) {
  const text = getJsonFieldText(field).trim()
  if (!text) return
  try {
    setJsonFieldText(field, JSON.parse(text))
  } catch {
    ElMessage.warning('内容不是有效的 JSON 转义字符串，无法去转义')
  }
}

const rules = {
  name: [{ required: true, message: '请输入任务名称', trigger: 'blur' }],
  task_type: [{ required: true, message: '请选择任务类型', trigger: 'change' }],
  script_id: [{ required: true, message: '请选择脚本', trigger: 'change', type: 'number' }],
  api_url: [{ required: true, message: '请输入API地址', trigger: 'blur' }],
  script_path: [{ required: true, message: '请输入脚本路径', trigger: 'blur' }],
}

function statusType(status) {
  const map = { completed: 'success', failed: 'danger', running: 'warning', pending: 'info', cancelled: 'info', manual_cancelled: 'info', timeout: 'info', disconnected: 'danger', skipped: 'warning' }
  return map[status] || 'info'
}

function statusLabel(status) {
  const map = { completed: '成功', failed: '失败', running: '执行中', pending: '等待中', cancelled: '已取消', manual_cancelled: '手动终止', timeout: '连接超时', disconnected: '连接中断', skipped: '已跳过' }
  return map[status] || status
}

function logLevelType(level) {
  const map = { info: 'info', warning: 'warning', error: 'danger', success: 'success' }
  return map[level] || 'info'
}

function addParam() {
  if (!form.params_config) form.params_config = []
  form.params_config.push({ name: '', label: '', type: 'text', options: [], enum_ref: '', enum_source_param: '', enum_match_field: 'auto' })
}

function removeParam(idx) {
  form.params_config.splice(idx, 1)
}

function addEnumOption(param) {
  if (!param.options) param.options = []
  param.options.push({ label: '', value: '' })
}

// 切换全局枚举引用时，清空自定义options（引用模式下以全局枚举为准）
function onEnumRefChange(param) {
  if (param.enum_ref) {
    param.options = []
  }
}

// 枚举参数的来源参数候选：当前任务中已命名的其他非列表参数
function enumSourceParamOptions(param) {
  return (form.params_config || []).filter(p => p.name && p.name !== param.name && p.type !== 'list')
}

// 选择/清除来源参数时，补齐匹配方式
function onEnumSourceChange(param) {
  if (param.enum_source_param && !param.enum_match_field) {
    param.enum_match_field = 'auto'
  }
}

// 参数来源映射：可选的枚举参数（用于枚举映射）
const enumParamsForMapping = computed(() => (form.params_config || []).filter(p => p.type === 'enum' && p.name))

// 参数来源可选的 API 任务（排除当前编辑的任务自身）
const paramSourceApiTaskOptions = computed(() => (taskList.value || []).filter(
  t => t.task_type === 'api' && (!isEdit.value || t.id !== editId.value)
))

function addParamSourceMapping() {
  if (!form.param_source_param_mapping) form.param_source_param_mapping = []
  form.param_source_param_mapping.push({
    source_field: '',
    target_param: '',
    mode: 'direct',
    enum_param: '',
    match_field: 'value',
    fallback: '',
  })
}

function onMappingModeChange(item) {
  if (item.mode === 'enum' && !item.match_field) {
    item.match_field = 'value'
  }
}

function onMappingEnumChange(item) {
  if (!item.target_param) {
    item.target_param = item.enum_param
  }
}

function addResponseMapping() {
  if (!form.response_mapping) form.response_mapping = []
  form.response_mapping.push({ field: '', label: '', mapping: {}, is_status: false, success_value: '0', error_field: '', mappingEntries: [{ key: '', value: '' }] })
}

// 将mappingEntries转换为mapping对象（提交时调用）
function convertMappingEntriesToMapping(entries) {
  const mapping = {}
  if (entries && Array.isArray(entries)) {
    entries.forEach(e => {
      if (e.key !== '' && e.value !== '') {
        mapping[e.key] = e.value
      }
    })
  }
  return mapping
}

// 将mapping对象转换为mappingEntries数组（编辑时调用）
function convertMappingToEntries(mapping) {
  if (!mapping || typeof mapping !== 'object') return [{ key: '', value: '' }]
  const entries = Object.entries(mapping).map(([key, value]) => ({ key, value }))
  return entries.length > 0 ? entries : [{ key: '', value: '' }]
}

async function fetchList() {
  loading.value = true
  try {
    const res = await api.systemTask.list()
    taskList.value = res.data || []
  } catch {
    taskList.value = []
  } finally {
    loading.value = false
  }
}

async function fetchExecutions() {
  executionLoading.value = true
  try {
    const res = await api.systemTask.executions({ per_page: 50 })
    executionList.value = res.data || []
  } catch {
    executionList.value = []
  } finally {
    executionLoading.value = false
  }
}

async function fetchScripts() {
  try {
    const res = await api.scripts.list({ type: 'system' })
    sqlScripts.value = res.data || []
  } catch {
    sqlScripts.value = []
  }
}

async function fetchDatabases() {
  try {
    const res = await api.databases.list()
    databases.value = res.data || []
  } catch {
    databases.value = []
  }
}

function goToScripts() {
  router.push('/scripts?type=system')
}

function openDialog(row) {
  if (row) {
    isEdit.value = true
    editId.value = row.id
    Object.assign(form, {
      name: row.name || '',
      description: row.description || '',
      ai_notes: row.ai_notes || '',
      task_type: row.task_type || 'sql',
      script_id: row.script_id || null,
      database_ids: row.database_ids && row.database_ids.length > 0 ? [...row.database_ids] : [],
      api_method: row.api_method || 'POST',
      api_url: row.api_url || '',
      api_headers: row.api_headers || {},
      api_body: row.api_body || '',
      api_body_type: row.api_body_type || 'json',
      api_body_params: (row.api_body_params || []).map(p => ({
        key: p.key || '',
        value: p.value || '',
        enabled: p.enabled !== false,
      })),
      api_timeout: row.api_timeout || 30,
      api_exec_mode: row.ssh_config_id ? 'ssh' : 'direct',
      ssh_config_id: row.ssh_config_id || null,
      target_ssh_config_id: row.target_ssh_config_id || null,
      params_config: row.params_config && row.params_config.length > 0
        ? JSON.parse(JSON.stringify(row.params_config)).map(p => ({
            ...p,
            options: p.options || [],
            enum_ref: p.enum_ref || '',
            enum_source_param: p.enum_source_param || '',
            enum_match_field: p.enum_match_field || 'auto',
          }))
        : [],
      response_mapping: (row.response_mapping && row.response_mapping.length > 0)
        ? row.response_mapping.map(m => ({
            field: m.field || '',
            label: m.label || '',
            mapping: m.mapping || {},
            is_status: m.is_status || false,
            success_value: m.success_value || '0',
            error_field: m.error_field || '',
            mappingEntries: convertMappingToEntries(m.mapping),
          }))
        : [],
      sign_enabled: row.sign_enabled || false,
      sign_key: row.sign_key || '',
      sign_method: row.sign_method || 'md5',
      sign_param_name: row.sign_param_name || 'sign',
      sign_append_type: row.sign_append_type || 'query',
      is_enabled: row.is_enabled !== false,
      script_type: row.script_type || 'python',
      script_path: row.script_path || '',
      script_timeout: row.script_timeout || 60,
      script_env: row.script_env || {},
      param_source_enabled: row.param_source_enabled || false,
      param_source_type: row.param_source_type || (row.param_source_api_task_id && !row.param_source_script_id ? 'api' : 'sql'),
      param_source_script_id: row.param_source_script_id || null,
      param_source_db_id: row.param_source_db_id || null,
      param_source_api_task_id: row.param_source_api_task_id || null,
      param_source_condition: row.param_source_condition || '',
      param_source_param_mapping: (row.param_source_param_mapping && Array.isArray(row.param_source_param_mapping))
        ? row.param_source_param_mapping.map(m => ({
            mode: 'direct',
            enum_param: '',
            match_field: 'value',
            fallback: '',
            ...m,
          }))
        : [],
    })
    // 编辑模式：若任务已选跳板机，自动实测探测可登录目标机并回显原目标机
    if (form.api_exec_mode === 'ssh' && form.ssh_config_id) {
      const savedTarget = form.target_ssh_config_id
      handleJumpHostChange(form.ssh_config_id).then(() => {
        if (savedTarget && probedTargets.value.some(t => t.id === savedTarget)) {
          form.target_ssh_config_id = savedTarget
        }
      })
    }
  } else {
    isEdit.value = false
    editId.value = null
    Object.assign(form, { ...defaultForm, params_config: [], response_mapping: [] })
    resetProbedTargets()
  }
  syncEntriesFromHeaders()
  showRawHeaders.value = false
  uploadingScript.value = false
  scriptCreateDirs.value = false
  uploadedScriptName.value = ''
  dialogVisible.value = true
}

async function handleSubmit() {
  if (!formRef.value) return
  await formRef.value.validate()
  if (form.task_type === 'api' && form.api_exec_mode === 'ssh') {
    if (!form.ssh_config_id) {
      ElMessage.warning('请选择SSH跳板机')
      return
    }
    if (!form.target_ssh_config_id) {
      ElMessage.warning('请选择目标机器SSH配置')
      return
    }
  }
  submitting.value = true
  try {
    const payload = {
      name: form.name,
      description: form.description,
      ai_notes: form.ai_notes || '',
      task_type: form.task_type,
      script_id: form.script_id,
      database_ids: form.database_ids || [],
      api_method: form.api_method,
      api_url: form.api_url,
      api_body: form.api_body,
      api_body_type: form.api_body_type,
      api_body_params: (form.api_body_params || []).filter(p => (p.key || '').trim()),
      api_timeout: form.api_timeout,
      ssh_config_id: form.task_type === 'api' && form.api_exec_mode === 'ssh' ? form.ssh_config_id : null,
      target_ssh_config_id: form.task_type === 'api' && form.api_exec_mode === 'ssh' ? form.target_ssh_config_id : null,
      sign_enabled: form.sign_enabled,
      sign_key: form.sign_key,
      sign_method: form.sign_method,
      sign_param_name: form.sign_param_name,
      sign_append_type: form.sign_append_type,
      is_enabled: form.is_enabled,
      script_type: form.script_type,
      script_path: form.script_path,
      script_timeout: form.script_timeout,
    }
    if (form.task_type === 'api' || form.task_type === 'script') {
      payload.params_config = form.params_config || []
    }
    if (form.task_type === 'api') {
      // 转换response_mapping：将mappingEntries转为mapping对象
      payload.response_mapping = (form.response_mapping || [])
        .filter(m => m.field)
        .map(m => ({
          field: m.field,
          label: m.label || m.field,
          mapping: convertMappingEntriesToMapping(m.mappingEntries),
          is_status: m.is_status || false,
          success_value: m.success_value || '',
          error_field: m.error_field || '',
        }))
        .filter(m => Object.keys(m.mapping).length > 0 || m.is_status)
    }
    if (form.api_headers && Object.keys(form.api_headers).length > 0) {
      payload.api_headers = form.api_headers
    }
    if (form.task_type === 'script' && form.script_env && Object.keys(form.script_env).length > 0) {
      payload.script_env = form.script_env
    }
    if (form.task_type === 'api' || form.task_type === 'script') {
      payload.param_source_enabled = form.param_source_enabled || false
      payload.param_source_type = form.param_source_type || 'sql'
      if (form.param_source_enabled) {
        if (payload.param_source_type === 'api') {
          payload.param_source_api_task_id = form.param_source_api_task_id || null
          payload.param_source_condition = form.param_source_condition || ''
          payload.param_source_script_id = null
          payload.param_source_db_id = null
        } else {
          payload.param_source_script_id = form.param_source_script_id
          payload.param_source_db_id = form.param_source_db_id || null
          payload.param_source_api_task_id = null
          payload.param_source_condition = ''
        }
        payload.param_source_param_mapping = (form.param_source_param_mapping || [])
          .filter(m => m.source_field && (m.target_param || m.enum_param))
          .map(m => {
            const mode = m.mode || 'direct'
            return {
              source_field: m.source_field,
              target_param: m.target_param || (mode === 'enum' ? m.enum_param : ''),
              mode,
              enum_param: mode === 'enum' ? (m.enum_param || '') : '',
              match_field: mode === 'enum' ? (m.match_field || 'value') : '',
              fallback: mode === 'enum' ? (m.fallback || '') : '',
            }
          })
      }
    }

    if (isEdit.value) {
      await api.systemTask.update(editId.value, payload)
      ElMessage.success('更新成功')
    } else {
      await api.systemTask.create(payload)
      ElMessage.success('创建成功')
    }
    dialogVisible.value = false
    fetchList()
  } catch {
  } finally {
    submitting.value = false
  }
}

async function handleToggle(row) {
  try {
    const payload = { ...row, is_enabled: !row.is_enabled }
    await api.systemTask.update(row.id, payload)
    ElMessage.success(row.is_enabled ? '已禁用' : '已启用')
    fetchList()
  } catch {
  }
}

async function handleDelete(id) {
  try {
    await api.systemTask.delete(id)
    ElMessage.success('删除成功')
    fetchList()
  } catch {
  }
}

function handleSelectionChange(rows) {
  selectedRows.value = rows
}

async function handleBatchDelete() {
  if (selectedRows.value.length === 0) return
  try {
    await ElMessageBox.confirm(
      `确定要删除选中的 ${selectedRows.value.length} 个任务吗？`,
      '批量删除',
      { confirmButtonText: '确定', cancelButtonText: '取消', type: 'warning' }
    )
    await api.systemTask.batchDelete(selectedRows.value.map(r => r.id))
    ElMessage.success('批量删除成功')
    selectedRows.value = []
    fetchList()
  } catch {
  }
}

async function handleDeleteAll() {
  try {
    await ElMessageBox.confirm(
      '确定要删除全部任务吗？此操作不可恢复！',
      '删除全部',
      { confirmButtonText: '确定', cancelButtonText: '取消', type: 'warning' }
    )
    await api.systemTask.deleteAll()
    ElMessage.success('全部删除成功')
    selectedRows.value = []
    fetchList()
  } catch {
  }
}

function getTaskParamsConfig(row) {
  if (row.task_type === 'sql' && row.script_id) {
    // First try script_params_config (included directly from backend)
    if (row.script_params_config && row.script_params_config.length > 0) {
      return row.script_params_config
    }
    // Fallback: look up from sqlScripts list
    const script = sqlScripts.value.find(s => s.id === row.script_id)
    if (script && script.params_config && script.params_config.length > 0) {
      return script.params_config
    }
  }
  if (row.task_type === 'script') {
    return row.params_config || []
  }
  return row.params_config || []
}

function openExecuteDialog(row) {
  currentTask.value = row
  executeDatabaseId.value = null
  Object.keys(executeParams).forEach(k => delete executeParams[k])
  const paramsConfig = getTaskParamsConfig(row)
  if (paramsConfig && paramsConfig.length > 0) {
    paramsConfig.forEach(p => {
      executeParams[p.name] = p.type === 'list' ? [] : ''
    })
  }
  executeDialogVisible.value = true
}

async function handleExecute() {
  if (!currentTask.value) return
  executing.value = true
  try {
    const params = {}
    const paramsConfig = getTaskParamsConfig(currentTask.value)
    if (paramsConfig && paramsConfig.length > 0) {
      paramsConfig.forEach(p => {
        params[p.name] = executeParams[p.name]
      })
    }
    const payload = { params_values: params }
    if (executeDatabaseId.value) {
      payload.database_id = executeDatabaseId.value
    }
    const res = await api.systemTask.execute(currentTask.value.id, payload)
    executeDialogVisible.value = false
    ElMessage.success('任务已提交执行')
    startProgressStream(res.execution_id)
  } catch {
  } finally {
    executing.value = false
  }
}

// ==================== 进度弹窗通用控制 ====================
function formatElapsed(seconds) {
  const total = Math.max(0, Math.floor(seconds || 0))
  const h = Math.floor(total / 3600)
  const m = Math.floor((total % 3600) / 60)
  const s = total % 60
  const pad = n => String(n).padStart(2, '0')
  return h > 0 ? `${h}:${pad(m)}:${pad(s)}` : `${pad(m)}:${pad(s)}`
}

function resetProgressState(title) {
  progressValue.value = 0
  progressStatus.value = ''
  progressStatusText.value = 'pending'
  progressLogs.value = []
  progressDone.value = false
  progressTitle.value = title
  progressSummary.value = ''
  progressNoData.value = false
  progressDownloadUrl.value = ''
  progressHint.value = ''
  progressElapsed.value = 0
  progressRetryCount = 0
}

function closeEventSource() {
  if (eventSource) {
    eventSource.close()
    eventSource = null
  }
}

function stopProgressTimers() {
  if (progressClockTimer) {
    clearInterval(progressClockTimer)
    progressClockTimer = null
  }
  if (progressWatchdogTimer) {
    clearInterval(progressWatchdogTimer)
    progressWatchdogTimer = null
  }
  if (progressReconnectTimer) {
    clearTimeout(progressReconnectTimer)
    progressReconnectTimer = null
  }
}

function startProgressClock() {
  if (progressClockTimer) clearInterval(progressClockTimer)
  progressStartedAt = Date.now()
  progressLastMessageAt = Date.now()
  progressLastChangeAt = Date.now()
  progressElapsed.value = 0
  progressClockTimer = setInterval(() => {
    progressElapsed.value = Math.floor((Date.now() - progressStartedAt) / 1000)
  }, 1000)
}

// 看门狗：超过 45 秒无任何消息视为连接假死并自动重连；
// 长时间无进度变化只给出提示，不打断弹窗（长任务属正常情况）
function startProgressWatchdog(reconnect) {
  if (progressWatchdogTimer) clearInterval(progressWatchdogTimer)
  progressWatchdogTimer = setInterval(() => {
    if (progressDone.value || !progressDialogVisible.value) return
    const now = Date.now()
    if (now - progressLastMessageAt > 45000) {
      progressHint.value = '与服务器的连接已中断，正在自动重连…'
      scheduleProgressReconnect(reconnect)
      return
    }
    if (now - progressLastChangeAt > 180000) {
      progressHint.value = '任务仍在后台执行，已较长时间没有进度更新（长任务属正常情况），可关闭窗口稍后在列表中查看结果。'
    }
  }, 10000)
}

function scheduleProgressReconnect(reconnect) {
  closeEventSource()
  if (progressDone.value || !progressDialogVisible.value) return
  if (progressReconnectTimer) return
  if (progressRetryCount >= 60) {
    progressHint.value = ''
    progressDone.value = true
    progressStatus.value = 'exception'
    progressStatusText.value = 'disconnected'
    ElMessage.warning('与服务器的连接已断开，任务可能仍在后台执行，可在批量任务列表查看最新进度')
    fetchList()
    fetchBatches()
    return
  }
  progressRetryCount += 1
  progressHint.value = `连接中断，3 秒后自动重连（第 ${progressRetryCount} 次）…`
  progressReconnectTimer = setTimeout(() => {
    progressReconnectTimer = null
    if (!progressDone.value && progressDialogVisible.value) reconnect()
  }, 3000)
}

// 关闭弹窗：仅停止前端监听，后台任务继续执行
function handleProgressDialogClose() {
  const wasRunning = !progressDone.value
  closeEventSource()
  stopProgressTimers()
  progressDone.value = true
  if (wasRunning) {
    ElMessage.info('已关闭进度窗口，任务仍在后台执行，可在批量任务列表查看进度')
    fetchList()
    fetchBatches()
  }
}

function hideProgressDialog() {
  progressDialogVisible.value = false
}

function applyProgressStatus(status) {
  if (!status) return
  progressStatusText.value = status
  if (status === 'failed') {
    progressStatus.value = 'exception'
  } else if (status === 'completed') {
    progressStatus.value = 'success'
  } else if (status === 'skipped') {
    progressStatus.value = 'warning'
  }
}

function startProgressStream(executionId) {
  resetProgressState('执行中...')
  progressDialogVisible.value = true
  startProgressClock()
  connectExecutionStream(executionId)
  startProgressWatchdog(() => connectExecutionStream(executionId))
}

function connectExecutionStream(executionId) {
  closeEventSource()
  progressLastMessageAt = Date.now()
  eventSource = new EventSource(api.systemTask.streamExecution(executionId))

  eventSource.onmessage = (event) => {
    progressLastMessageAt = Date.now()
    progressRetryCount = 0
    let data
    try {
      data = JSON.parse(event.data)
    } catch {
      return
    }
    if (data.type === 'ping') {
      applyProgressStatus(data.status)
      return
    }
    if (data.error) {
      ElMessage.error(data.error)
      progressDone.value = true
      progressStatus.value = 'exception'
      progressStatusText.value = 'failed'
      closeEventSource()
      stopProgressTimers()
      return
    }
    if (data.progress !== undefined) {
      if (data.progress !== progressValue.value) progressLastChangeAt = Date.now()
      progressValue.value = data.progress
    }
    applyProgressStatus(data.status)
    if (data.new_logs && data.new_logs.length > 0) {
      progressLogs.value.push(...data.new_logs)
      progressLastChangeAt = Date.now()
    }
    if (data.done) {
      progressDone.value = true
      progressValue.value = 100
      progressHint.value = ''
      if (data.status === 'failed') {
        progressTitle.value = '执行失败'
        if (data.error_message) {
          progressLogs.value.push({
            time: new Date().toLocaleString(),
            level: 'error',
            message: data.error_message,
          })
        }
      } else if (data.status === 'completed') {
        progressTitle.value = '执行完成'
      } else if (data.status === 'skipped') {
        progressTitle.value = '执行已跳过'
        const skipReason = (data.result_data && data.result_data.skip_reason) || data.error_message || '条件不满足，已跳过'
        progressLogs.value.push({
          time: new Date().toLocaleString(),
          level: 'warning',
          message: skipReason,
        })
      } else if (data.status === 'cancelled') {
        progressTitle.value = '执行已取消'
      }
      closeEventSource()
      stopProgressTimers()
      fetchExecutions()
    }
  }

  eventSource.onerror = () => {
    closeEventSource()
    if (progressDone.value) return
    scheduleProgressReconnect(() => connectExecutionStream(executionId))
  }
}

// ==================== 批量执行 ====================
function openBatchDialog() {
  batchTaskId.value = null
  batchFileInfo.value = null
  batchParamMappings.value = []
  batchDatabaseId.value = null
  batchUploading.value = false
  batchExecuting.value = false
  batchDialogVisible.value = true
}

// 解析枚举参数的可选值：优先引用全局枚举，其次使用参数自带的 options
function resolveEnumOptions(p) {
  if (!p || p.type !== 'enum') return []
  if (p.enum_ref) {
    const refEnum = globalEnums.value.find(e => e.name === p.enum_ref)
    if (refEnum && Array.isArray(refEnum.options) && refEnum.options.length > 0) {
      return refEnum.options
    }
  }
  return Array.isArray(p.options) ? p.options : []
}

function handleBatchTaskChange(taskId) {
  const task = taskList.value.find(t => t.id === taskId)
  batchDatabaseId.value = null
  batchParamMappings.value = []
  if (!task) return
  batchParamMappings.value = getTaskParamsConfig(task).map(p => {
    const auto = p.type === 'enum' && !!p.enum_source_param
    const required = !auto && (
      task.task_type === 'sql' || task.task_type === 'script' || !!p.required
    )
    let defaultValue = ''
    if (p.default !== undefined && p.default !== null) {
      // 枚举参数保留原始类型，避免数字型选项与下拉值不匹配
      if (p.type === 'enum') {
        defaultValue = p.default
      } else {
        defaultValue = Array.isArray(p.default) ? p.default.join(',') : String(p.default)
      }
    }
    return {
      name: p.name,
      label: p.label || p.name,
      type: p.type,
      options: resolveEnumOptions(p),
      required,
      auto,
      column: '',
      value: defaultValue,
    }
  })
}

async function handleBatchFileChange(uploadFile) {
  const rawFile = uploadFile?.raw
  if (!rawFile) return
  const ext = (rawFile.name.split('.').pop() || '').toLowerCase()
  if (!['xlsx', 'xls', 'csv'].includes(ext)) {
    ElMessage.error('仅支持 .xlsx / .xls / .csv 文件')
    batchUploadRef.value?.clearFiles()
    return
  }

  const formData = new FormData()
  formData.append('file', rawFile)
  batchUploading.value = true
  try {
    const res = await api.systemTask.uploadBatchFile(formData)
    batchFileInfo.value = res.data || null
    if (batchFileInfo.value) {
      ElMessage.success(`文件解析成功，共 ${batchFileInfo.value.row_count} 行`)
    }
  } catch {
    batchFileInfo.value = null
  } finally {
    batchUploading.value = false
    batchUploadRef.value?.clearFiles()
  }
}

async function handleBatchExecute() {
  if (!batchTaskId.value || !batchFileInfo.value) return

  const paramMapping = {}
  const paramsDefaults = {}
  for (const row of batchParamMappings.value) {
    if (row.auto) continue
    if (row.column) {
      paramMapping[row.name] = row.column
    } else if (String(row.value ?? '').trim() !== '') {
      paramsDefaults[row.name] = row.value
    }
  }

  batchExecuting.value = true
  try {
    const res = await api.systemTask.batchExecute(batchTaskId.value, {
      file_path: batchFileInfo.value.file_path,
      file_name: batchFileInfo.value.file_name,
      sheet_name: batchFileInfo.value.sheet_name,
      param_mapping: paramMapping,
      params_defaults: paramsDefaults,
      database_id: batchDatabaseId.value || undefined,
    })
    batchDialogVisible.value = false
    ElMessage.success(res.message || '批量执行已提交')
    startBatchStream(res.batch_id)
  } catch {
  } finally {
    batchExecuting.value = false
  }
}

function startBatchStream(batchId) {
  resetProgressState('批量执行中...')
  progressDialogVisible.value = true
  startProgressClock()
  connectBatchStream(batchId)
  startProgressWatchdog(() => connectBatchStream(batchId))
}

function connectBatchStream(batchId) {
  closeEventSource()
  progressLastMessageAt = Date.now()
  eventSource = new EventSource(api.systemTask.streamBatch(batchId))

  eventSource.onmessage = (event) => {
    progressLastMessageAt = Date.now()
    progressRetryCount = 0
    let data
    try {
      data = JSON.parse(event.data)
    } catch {
      return
    }
    // 心跳：仅刷新连接存活时间与状态，不改变进度
    if (data.type === 'ping') {
      applyProgressStatus(data.status)
      return
    }
    if (data.error) {
      ElMessage.error(data.error)
      progressDone.value = true
      progressStatus.value = 'exception'
      progressStatusText.value = 'failed'
      closeEventSource()
      stopProgressTimers()
      return
    }
    if (data.progress !== undefined) {
      if (data.progress !== progressValue.value) progressLastChangeAt = Date.now()
      progressValue.value = data.progress
    }
    applyProgressStatus(data.status)
    if (data.new_logs && data.new_logs.length > 0) {
      progressLogs.value.push(...data.new_logs)
      progressLastChangeAt = Date.now()
    }
    if (data.total_rows !== undefined) {
      progressSummary.value = `共 ${data.total_rows} 行，已处理 ${data.processed_rows || 0} 行，成功 ${data.success_count || 0} 行，失败 ${data.failure_count || 0} 行`
    }
    if (data.done) {
      progressDone.value = true
      progressValue.value = 100
      progressHint.value = ''
      progressNoData.value = !!data.no_data
      if (data.output_file) {
        progressDownloadUrl.value = api.systemTask.downloadBatch(batchId)
      }
      if (data.status === 'failed') {
        progressTitle.value = '批量执行失败'
        if (data.error_message) {
          progressLogs.value.push({
            time: new Date().toLocaleString(),
            level: 'error',
            message: data.error_message,
          })
        }
      } else if (data.status === 'completed') {
        progressTitle.value = '批量执行完成'
      } else if (data.status === 'cancelled') {
        progressTitle.value = '批量执行已取消'
      }
      closeEventSource()
      stopProgressTimers()
      fetchList()
      fetchBatches()
      if (activeTab.value === 'executions') {
        fetchExecutions()
      }
    }
  }

  // 流中断（服务重启 / 网络抖动 / 代理断开）时自动重连，任务本身不受影响
  eventSource.onerror = () => {
    closeEventSource()
    if (progressDone.value) return
    scheduleProgressReconnect(() => connectBatchStream(batchId))
  }
}

// 下载结果文件：传入批次ID时下载指定批次，否则下载进度对话框中的结果
function downloadBatchOutput(batchId) {
  const url = batchId ? api.systemTask.downloadBatch(batchId) : progressDownloadUrl.value
  if (url) {
    window.open(url, '_blank')
  }
}

async function openExecutionDetail(row) {
  try {
    const res = await api.systemTask.getExecution(row.execution_id)
    currentExecution.value = res.data || null
    detailDialogVisible.value = true
  } catch {
  }
}

async function handleDeleteExecution(executionId) {
  try {
    await api.systemTask.deleteExecution(executionId)
    ElMessage.success('删除成功')
    fetchExecutions()
  } catch {
  }
}

async function handleBatchDeleteExecutions() {
  if (selectedExecutionRows.value.length === 0) return
  try {
    await ElMessageBox.confirm(
      `确定要删除选中的 ${selectedExecutionRows.value.length} 条执行记录吗？`,
      '批量删除',
      { type: 'warning', confirmButtonText: '确定删除', cancelButtonText: '取消' }
    )
  } catch {
    return
  }
  try {
    const ids = selectedExecutionRows.value.map(r => r.execution_id)
    const res = await api.systemTask.batchDeleteExecutions(ids)
    ElMessage.success(res.message || '批量删除成功')
    selectedExecutionRows.value = []
    fetchExecutions()
  } catch (e) {
    ElMessage.error(e?.response?.data?.message || '批量删除失败')
  }
}

async function handleDeleteAllExecutions() {
  try {
    await ElMessageBox.confirm(
      '确定要清空所有执行记录吗？此操作不可恢复！',
      '清空全部',
      { type: 'warning', confirmButtonText: '确定清空', cancelButtonText: '取消' }
    )
  } catch {
    return
  }
  try {
    const res = await api.systemTask.deleteAllExecutions()
    ElMessage.success(res.message || '已清空')
    selectedExecutionRows.value = []
    fetchExecutions()
  } catch (e) {
    ElMessage.error(e?.response?.data?.message || '清空失败')
  }
}

async function handleCancelExecution(executionId) {
  try {
    await api.systemTask.cancelExecution(executionId)
    ElMessage.success('任务已终止')
    fetchExecutions()
  } catch (e) {
    // 错误提示已由 http 拦截器统一弹出，这里仅记录便于调试
    console.error('终止任务失败:', e)
  }
}

// ── 批量任务管理 ──────────────────────────────────────────
const batchList = ref([])
const batchLoading = ref(false)
const batchTotal = ref(0)
const batchPage = ref(1)
const batchPageSize = ref(20)
const batchQueryStatus = ref('')
const batchQueryKeyword = ref('')
const selectedBatchRows = ref([])
const batchDetailVisible = ref(false)
const batchDetail = ref(null)
const batchDetailRow = ref(null)
const resumingBatchId = ref('')
let batchPollTimer = null

const batchHasRunning = computed(() => batchList.value.some(r => r.status === 'running' || r.status === 'pending'))

const batchMappingRows = computed(() => {
  if (!batchDetail.value) return []
  const mapping = batchDetail.value.param_mapping || {}
  const defaults = batchDetail.value.params_defaults || {}
  const names = [...new Set([...Object.keys(mapping), ...Object.keys(defaults)])]
  return names.map(name => ({
    param: name,
    column: mapping[name] || '',
    fixed: defaults[name],
  }))
})

async function fetchBatches() {
  batchLoading.value = true
  try {
    const res = await api.systemTask.listBatches({
      page: batchPage.value,
      page_size: batchPageSize.value,
      status: batchQueryStatus.value || undefined,
      keyword: batchQueryKeyword.value.trim() || undefined,
    })
    const data = res.data || {}
    batchList.value = data.items || []
    batchTotal.value = data.total || 0
  } catch {
    batchList.value = []
    batchTotal.value = 0
  } finally {
    batchLoading.value = false
  }
}

function handleBatchSearch() {
  batchPage.value = 1
  fetchBatches()
}

function handleBatchSizeChange() {
  batchPage.value = 1
  fetchBatches()
}

async function handleDeleteBatches(rows) {
  const items = (rows || []).filter(r => r.status !== 'running' && r.status !== 'pending')
  if (items.length === 0) return
  if (items.length > 1) {
    try {
      await ElMessageBox.confirm(
        `确定要删除选中的 ${items.length} 条批量任务记录及其结果文件吗？`,
        '批量删除',
        { type: 'warning', confirmButtonText: '确定删除', cancelButtonText: '取消' }
      )
    } catch {
      return
    }
  }
  try {
    const res = await api.systemTask.deleteBatches(items.map(r => r.batch_id))
    ElMessage.success(res.message || `已删除 ${res.deleted || 0} 条`)
    if (res.skipped && res.skipped.length > 0) {
      ElMessage.warning(`跳过 ${res.skipped.length} 条（执行中或无权删除）`)
    }
    selectedBatchRows.value = []
    batchDetailVisible.value = false
    fetchBatches()
  } catch (e) {
    ElMessage.error(e?.response?.data?.message || '删除失败')
  }
}

async function openBatchDetail(row) {
  batchDetailRow.value = row
  batchDetail.value = null
  batchDetailVisible.value = true
  try {
    const res = await api.systemTask.getBatch(row.batch_id)
    batchDetail.value = res.data || null
  } catch {
    batchDetailVisible.value = false
  }
}

async function handleResumeBatch(row) {
  if (!row || !row.batch_id) return
  const processed = row.processed_rows || 0
  const total = row.total_rows || 0
  const message = (total > 0 && processed >= total)
    ? `已处理 ${processed}/${total} 行，续跑将保留已有结果并重新生成结果文件，是否继续？`
    : `将从第 ${processed + 1} 行继续执行（已完成 ${processed} 行不会重跑，保留其结果），是否继续？`
  try {
    await ElMessageBox.confirm(message, '断点续跑', {
      confirmButtonText: '开始续跑',
      cancelButtonText: '取消',
      type: 'warning',
    })
  } catch {
    return
  }
  resumingBatchId.value = row.batch_id
  try {
    const res = await api.systemTask.resumeBatch(row.batch_id)
    ElMessage.success(res.message || '已提交续跑')
    batchDetailVisible.value = false
    startBatchStream(row.batch_id)
    fetchBatches()
  } catch (e) {
    ElMessage.error(e?.response?.data?.message || '续跑失败')
  } finally {
    resumingBatchId.value = ''
  }
}

// 有批次在执行时每 3 秒自动刷新列表
watch(batchHasRunning, (running) => {
  if (running && !batchPollTimer) {
    batchPollTimer = setInterval(fetchBatches, 3000)
  } else if (!running && batchPollTimer) {
    clearInterval(batchPollTimer)
    batchPollTimer = null
  }
})

watch(activeTab, (val) => {
  if (val === 'executions') {
    fetchExecutions()
  } else if (val === 'batches') {
    fetchBatches()
  }
})

onUnmounted(() => {
  if (batchPollTimer) {
    clearInterval(batchPollTimer)
    batchPollTimer = null
  }
  closeEventSource()
  stopProgressTimers()
})

onMounted(() => {
  fetchList()
  fetchScripts()
  fetchDatabases()
  fetchGlobalEnums()
  fetchSshConfigs()
})

// 页面被keep-alive缓存，从脚本管理等页面切回时自动刷新脚本下拉，
// 避免管理员新建脚本后本页仍显示旧快照、选不到新脚本
let scriptsActivatedOnce = false
onActivated(() => {
  fetchSshConfigs()
  if (!scriptsActivatedOnce) {
    // 首次激活时onMounted刚拉取过，跳过
    scriptsActivatedOnce = true
    return
  }
  fetchScripts()
})

// ── 全局枚举参数管理 ──────────────────────────────────────
const globalEnums = ref([])  // 供参数配置引用的枚举列表
const globalEnumsEditList = ref([])  // 管理Dialog中的编辑副本
const enumsDialogVisible = ref(false)
const savingEnums = ref(false)

async function fetchGlobalEnums() {
  try {
    const res = await api.systemTask.getEnums()
    globalEnums.value = res.data || []
  } catch (e) {
    console.error('fetchGlobalEnums error', e)
  }
}

function openEnumsDialog() {
  // 深拷贝一份用于编辑
  globalEnumsEditList.value = JSON.parse(JSON.stringify(globalEnums.value || []))
  // 保证每个枚举都有options数组
  globalEnumsEditList.value.forEach(e => {
    if (!e.options) e.options = []
  })
  enumsDialogVisible.value = true
}

async function handleSaveEnums() {
  // 校验名称唯一
  const valid = globalEnumsEditList.value.filter(e => e.name.trim() && e.label.trim() && e.options.length > 0)
  const names = valid.map(e => e.name.trim())
  if (new Set(names).size !== names.length) {
    ElMessage.error('存在重复的枚举名称，请确保名称唯一')
    return
  }
  savingEnums.value = true
  try {
    const res = await api.systemTask.saveEnums({ enums: valid })
    globalEnums.value = res.data || []
    ElMessage.success('枚举参数已保存')
    enumsDialogVisible.value = false
  } catch (e) {
    ElMessage.error('保存失败')
  } finally {
    savingEnums.value = false
  }
}
</script>

<style scoped>
.system-task-manager {
  max-width: 1400px;
}

.json-toolbar {
  display: flex;
  gap: 4px;
  align-items: center;
  margin-bottom: 6px;
  padding: 0 4px;
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 16px;
  font-weight: 600;
}

.card-header i {
  margin-right: 8px;
  color: var(--primary-color, #409eff);
}

.header-actions {
  display: flex;
  align-items: center;
}

.dialog-footer {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}

.param-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.execution-detail {
  max-height: 600px;
  overflow-y: auto;
}

.detail-section {
  margin-top: 16px;
}

.detail-section-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary, #303133);
  margin-bottom: 8px;
}

.json-pre {
  background: #f5f7fa;
  border: 1px solid #ebeef5;
  border-radius: 4px;
  padding: 12px;
  font-size: 12px;
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-all;
  max-height: 300px;
  overflow-y: auto;
}

.log-list {
  max-height: 300px;
  overflow-y: auto;
  background: #f5f7fa;
  border: 1px solid #ebeef5;
  border-radius: 4px;
  padding: 8px 12px;
}

.log-item {
  padding: 4px 0;
  font-size: 13px;
  display: flex;
  align-items: center;
}

.log-time {
  color: #909399;
  font-size: 12px;
  min-width: 160px;
}

.log-message {
  color: #303133;
}

.progress-content {
  padding: 8px;
}

.progress-status {
  margin-top: 12px;
  text-align: center;
}

.progress-logs {
  margin-top: 16px;
  max-height: 300px;
  overflow-y: auto;
  background: #f5f7fa;
  border: 1px solid #ebeef5;
  border-radius: 4px;
  padding: 8px 12px;
}

.mapping-row {
  border: 1px solid #ebeef5;
  border-radius: 4px;
  padding: 10px;
  background: #fafafa;
}

/* Param Source Script Styles */
.param-source-toggle {
  display: flex;
  align-items: center;
  gap: 12px;
}

.param-source-hint {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: #909399;
  font-size: 12px;
}

.param-source-card {
  border: 1px solid #ebeef5;
  border-radius: 8px;
  background: #fafafa;
  padding: 16px;
  margin-top: 8px;
  animation: param-source-fade-in 0.2s ease-out;
}

@keyframes param-source-fade-in {
  from {
    opacity: 0;
    transform: translateY(-8px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.param-source-card-header {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 16px;
  padding-bottom: 12px;
  border-bottom: 1px solid #ebeef5;
}

.param-source-card-header i {
  color: #409eff;
  font-size: 14px;
}

.param-source-divider {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  font-weight: 600;
  color: #303133;
  margin: 16px 0 8px;
  padding-top: 12px;
  border-top: 1px solid #ebeef5;
}

.param-source-divider i {
  color: #e6a23c;
}

.param-source-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 24px;
  color: #c0c4cc;
  font-size: 13px;
  background: #f5f7fa;
  border: 1px dashed #dcdfe6;
  border-radius: 6px;
  margin-bottom: 12px;
}

.param-source-empty i {
  font-size: 18px;
}

.param-source-mapping-list {
  margin-bottom: 12px;
}

.param-source-mapping-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px;
  background: #fff;
  border: 1px solid #ebeef5;
  border-radius: 6px;
  margin-bottom: 8px;
  transition: all 0.2s ease;
}

.param-source-mapping-row:hover {
  border-color: #c6e2ff;
  box-shadow: 0 2px 8px rgba(64, 158, 255, 0.08);
}

.mapping-field {
  flex: 1;
  max-width: 220px;
}

.mapping-arrow {
  display: flex;
  align-items: center;
  justify-content: center;
  color: #909399;
  font-size: 14px;
  white-space: nowrap;
}

.mapping-arrow i {
  transition: transform 0.2s ease;
}

.param-source-mapping-row:hover .mapping-arrow i {
  transform: translateX(2px);
  color: #409eff;
}

.mapping-delete {
  flex-shrink: 0;
  opacity: 0;
  transition: opacity 0.2s ease;
}

.param-source-mapping-row:hover .mapping-delete {
  opacity: 1;
}

.mapping-delete:hover {
  background: #fef0f0 !important;
  border-color: #fde2e2 !important;
  color: #f56c6c !important;
}

.param-source-add-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  width: 100%;
  justify-content: center;
  padding: 10px;
  border: 1px dashed #c6e2ff;
  color: #409eff;
  background: #f0f9ff;
  border-radius: 6px;
  transition: all 0.2s ease;
  margin-top: 4px;
}

.param-source-add-btn:hover {
  background: #e6f7ff;
  border-color: #409eff;
  color: #409eff;
}

.param-source-warning {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 12px;
  background: #fdf6ec;
  border: 1px solid #f5e7d0;
  border-radius: 6px;
  color: #e6a23c;
  font-size: 12px;
  margin-top: 12px;
}

.param-source-warning i {
  font-size: 14px;
  flex-shrink: 0;
}
</style>
