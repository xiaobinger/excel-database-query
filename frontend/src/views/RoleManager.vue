<template>
  <div class="role-manager">
    <el-card shadow="hover">
      <template #header>
        <div class="card-header">
          <span><i class="fas fa-user-shield"></i> 角色管理</span>
          <div class="card-header-actions">
            <el-button type="danger" :disabled="selectedRows.length === 0" v-hasPermi="['role:delete']" @click="handleBatchDelete">
              <i class="fas fa-trash-alt"></i> 批量删除
            </el-button>
            <el-button type="danger" plain v-hasPermi="['role:delete']" @click="handleDeleteAll">
              <i class="fas fa-trash"></i> 删除全部
            </el-button>
            <el-button type="primary" @click="openDialog()">
              <i class="fas fa-plus"></i> 新建角色
            </el-button>
          </div>
        </div>
      </template>

      <el-table ref="tableRef" :data="roleList" stripe v-loading="loading" style="width: 100%" @selection-change="handleSelectionChange">
        <el-table-column type="selection" width="55" align="center" />
        <el-table-column prop="name" label="名称" min-width="120" show-overflow-tooltip />
        <el-table-column prop="description" label="描述" min-width="160" show-overflow-tooltip>
          <template #default="{ row }">
            {{ row.description || '-' }}
          </template>
        </el-table-column>
        <el-table-column label="管理员" width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="row.is_admin ? 'danger' : 'info'" size="small">
              {{ row.is_admin ? '是' : '否' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="菜单权限" min-width="200" show-overflow-tooltip>
          <template #default="{ row }">
            <template v-if="row.menu_permissions && row.menu_permissions.length > 0">
              <el-tag
                v-for="perm in row.menu_permissions"
                :key="perm"
                size="small"
                effect="plain"
                style="margin: 2px 4px 2px 0"
              >
                {{ menuPermLabels[perm] || perm }}
              </el-tag>
            </template>
            <span v-else style="color: #c0c4cc">-</span>
          </template>
        </el-table-column>
        <el-table-column label="按钮权限" min-width="200" show-overflow-tooltip>
          <template #default="{ row }">
            <template v-if="row.button_permissions && row.button_permissions.length > 0">
              <el-tag
                v-for="perm in row.button_permissions"
                :key="perm"
                size="small"
                type="warning"
                effect="plain"
                style="margin: 2px 4px 2px 0"
              >
                {{ buttonPermLabels[perm] || perm }}
              </el-tag>
            </template>
            <span v-else style="color: #c0c4cc">-</span>
          </template>
        </el-table-column>
        <el-table-column label="Agent权限" min-width="160" show-overflow-tooltip>
          <template #default="{ row }">
            <template v-if="row.agent_permissions && row.agent_permissions.length > 0">
              <el-tag
                v-for="perm in row.agent_permissions"
                :key="perm"
                size="small"
                type="success"
                effect="plain"
                style="margin: 2px 4px 2px 0"
              >
                {{ perm === 'all' ? '全部Agent' : (agentPermLabels[perm] || perm) }}
              </el-tag>
            </template>
            <span v-else style="color: #c0c4cc">-</span>
          </template>
        </el-table-column>
        <el-table-column label="个性插件" min-width="180" show-overflow-tooltip>
          <template #default="{ row }">
            <template v-if="row.widget_permissions && row.widget_permissions.length > 0">
              <el-tag
                v-for="perm in row.widget_permissions"
                :key="perm"
                size="small"
                type="primary"
                effect="plain"
                style="margin: 2px 4px 2px 0"
              >
                {{ perm === 'all' ? '全部插件' : (widgetPermLabels[perm] || perm) }}
              </el-tag>
            </template>
            <span v-else style="color: #c0c4cc">-</span>
          </template>
        </el-table-column>
        <el-table-column label="范围权限" min-width="210">
          <template #default="{ row }">
            <template v-if="!row.is_admin">
              <div class="scope-tags">
                <span class="scope-tag">通讯录：{{ scopeLabel(row.contact_scope) }}</span>
                <span class="scope-tag">可分享：{{ scopeLabel(row.share_scope) }}</span>
                <span class="scope-tag">广场：{{ scopeLabel(row.plaza_scope) }}</span>
              </div>
            </template>
            <el-tag v-else type="danger" size="small" effect="plain">不受限制</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="180" align="center" fixed="right">
          <template #default="{ row }">
            <el-button size="small" type="primary" text @click="openDialog(row)">
              <i class="fas fa-edit"></i> 编辑
            </el-button>
            <el-popconfirm
              title="确定要删除此角色吗？"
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
      <el-empty v-if="!loading && roleList.length === 0" description="暂无角色" />
    </el-card>

    <el-dialog
      v-model="dialogVisible"
      :title="isEdit ? '编辑角色' : '新建角色'"
      width="680px"
      destroy-on-close
      :close-on-click-modal="false"
    >
      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-width="110px"
        label-position="right"
      >
        <el-form-item label="名称" prop="name">
          <el-input v-model="form.name" placeholder="请输入角色名称" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="form.description" type="textarea" :rows="2" placeholder="请输入角色描述" />
        </el-form-item>
        <el-form-item label="管理员">
          <el-switch v-model="form.is_admin" active-text="是" inactive-text="否" />
        </el-form-item>
        <template v-if="!form.is_admin">
          <el-form-item label="菜单权限">
            <el-checkbox-group v-model="form.menu_permissions">
              <el-checkbox
                v-for="menu in menuOptions"
                :key="menu.value"
                :label="menu.value"
              >
                {{ menu.label }}
              </el-checkbox>
            </el-checkbox-group>
          </el-form-item>
          <el-form-item label="按钮权限">
            <div class="button-perm-groups">
              <div v-for="group in buttonPermGroups" :key="group.label" class="perm-group">
                <div class="perm-group-label">{{ group.label }}</div>
                <el-checkbox-group v-model="form.button_permissions">
                  <el-checkbox
                    v-for="perm in group.items"
                    :key="perm.value"
                    :label="perm.value"
                  >
                    {{ perm.label }}
                  </el-checkbox>
                </el-checkbox-group>
              </div>
            </div>
          </el-form-item>
          <el-form-item label="Agent权限">
            <div class="agent-perm-config">
              <el-checkbox v-model="form.agent_all" @change="handleAgentAllChange">
                全部Agent（不限制）
              </el-checkbox>
              <div v-if="!form.agent_all" class="agent-select-area">
                <el-checkbox-group v-model="form.agent_permissions">
                  <el-checkbox
                    v-for="agent in availableAgents"
                    :key="agent.id"
                    :label="String(agent.id)"
                  >
                    {{ agent.name }}
                    <span v-if="agent.is_default" style="color: #e6a23c; font-size: 12px; margin-left: 4px">(默认)</span>
                  </el-checkbox>
                </el-checkbox-group>
              </div>
            </div>
          </el-form-item>
          <el-form-item label="Agent切换权限">
            <el-switch v-model="form.can_switch_agent" active-text="允许" inactive-text="禁止" />
            <span style="color: #909399; font-size: 12px; margin-left: 8px">允许用户在对话中切换Agent</span>
          </el-form-item>
          <el-form-item label="模型切换权限">
            <el-switch v-model="form.can_switch_model" active-text="允许" inactive-text="禁止" />
            <span style="color: #909399; font-size: 12px; margin-left: 8px">允许用户在对话中切换AI模型</span>
          </el-form-item>
          <el-form-item label="模型授权">
            <div class="model-perm-config">
              <el-checkbox-group v-model="form.model_permissions">
                <el-checkbox
                  v-for="model in availableModels"
                  :key="model.id"
                  :label="String(model.id)"
                >
                  {{ model.name }}
                  <span style="color: #909399; font-size: 12px; margin-left: 4px">({{ model.model_name }})</span>
                </el-checkbox>
              </el-checkbox-group>
              <div v-if="availableModels.length === 0" style="color: #c0c4cc; font-size: 13px">暂无可用的AI模型配置</div>
            </div>
          </el-form-item>
          <el-form-item label="个性插件">
            <div class="widget-perm-config">
              <el-checkbox
                v-model="form.widget_all"
                @change="handleWidgetAllChange"
              >
                全部插件（不限制）
              </el-checkbox>
              <el-checkbox-group v-if="!form.widget_all" v-model="form.widget_permissions">
                <el-checkbox
                  v-for="widget in widgetOptions"
                  :key="widget.value"
                  :label="widget.value"
                >
                  {{ widget.label }}
                </el-checkbox>
              </el-checkbox-group>
              <div style="color: #909399; font-size: 12px; margin-top: 4px">
                授权后用户可在「个人中心 → 个性插件」自由选择右侧插件坞展示的插件
              </div>
            </div>
          </el-form-item>
        </template>
        <el-divider content-position="left">组织范围权限</el-divider>
        <el-form-item label="通讯录范围">
          <el-radio-group v-model="form.contact_scope">
            <el-radio-button label="department">仅本部门</el-radio-button>
            <el-radio-button label="company">仅本公司</el-radio-button>
            <el-radio-button label="all">全部用户</el-radio-button>
          </el-radio-group>
          <div class="scope-hint">企业通讯录中可见、可私聊/建群/加成员的联系人范围</div>
        </el-form-item>
        <el-form-item label="可分享范围">
          <el-radio-group v-model="form.share_scope">
            <el-radio-button label="department">仅本部门</el-radio-button>
            <el-radio-button label="company">仅本公司</el-radio-button>
            <el-radio-button label="all">全部用户</el-radio-button>
          </el-radio-group>
          <div class="scope-hint">分享会话时可选择/投递的接收人与群聊范围</div>
        </el-form-item>
        <el-form-item label="广场可见范围">
          <el-radio-group v-model="form.plaza_scope">
            <el-radio-button label="department">仅本部门</el-radio-button>
            <el-radio-button label="company">仅本公司</el-radio-button>
            <el-radio-button label="all">全部用户</el-radio-button>
          </el-radio-group>
          <div class="scope-hint">会话广场中可浏览、可查看的分享范围（管理员与分享者本人不受限）</div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="handleSubmit">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, watch } from 'vue'
import api from '../api'
import { ElMessage, ElMessageBox } from 'element-plus'
import { WIDGET_OPTIONS } from '../config/widgetRegistry'

const widgetOptions = WIDGET_OPTIONS
const widgetPermLabels = WIDGET_OPTIONS.reduce((acc, item) => {
  acc[item.value] = item.label
  return acc
}, {})

const loading = ref(false)
const submitting = ref(false)
const dialogVisible = ref(false)
const isEdit = ref(false)
const editId = ref(null)
const formRef = ref(null)
const tableRef = ref(null)
const selectedRows = ref([])
const roleList = ref([])

const menuPermLabels = {
  dashboard: '仪表盘',
  databases: '数据库管理',
  scripts: '脚本管理',
  query: '查询执行',
  export_exec: '导出任务',
  profit_share: '分润导出',
  auto_export: '自动导出',
  system: '系统配置',
  history: '执行历史',
  users: '用户管理',
  roles: '角色管理',
  ai_chat: 'AI助手',
  ai_sessions: 'AI会话管理',
  skills: 'Skills',
  agent_manager: 'Agent管理',
  mcp_servers: 'MCP服务',
  open_api: '开放API',
  cache_stats: '缓存统计',
  business_systems: '业务系统',
  system_tasks: '系统任务',
  tickets: '工单管理',
  ticket_analytics: '工单统计',
  system_map: '系统地图',
  im: '内部消息',
  plaza: '会话广场',
  share_admin: '分享管理'
}

const buttonPermLabels = {
  all: '所有权限',
  'script:create': '新建脚本',
  'script:edit': '编辑脚本',
  'script:delete': '删除脚本',
  'database:create': '新建数据库连接',
  'database:edit': '编辑数据库连接',
  'database:delete': '删除数据库连接',
  'database:test': '测试连接',
  'query:execute': '执行查询',
  'query:cancel': '取消查询',
  'query:download': '下载结果',
  'query:retry': '重新执行查询',
  'export:execute': '执行导出',
  'export:cancel': '取消导出',
  'export:download': '下载导出结果',
  'export:retry': '重新执行导出',
  'auto_export:create': '新建自动导出',
  'auto_export:edit': '编辑自动导出',
  'auto_export:delete': '删除自动导出',
  'auto_export:execute': '执行自动导出',
  'system:config': '系统配置管理',
  'task:delete': '删除任务',
  'business:create': '新建业务系统',
  'business:edit': '编辑业务系统',
  'business:delete': '删除业务系统',
  'business:sso': 'SSO单点登录',
  'ai:config': 'AI模型配置',
  'ai:chat': 'AI对话',
  'ai:skill': 'AI技能管理',
  'agent:create': '新建Agent',
  'agent:edit': '编辑Agent',
  'agent:delete': '删除Agent',
  'system_task:create': '新建系统任务',
  'system_task:edit': '编辑系统任务',
  'system_task:delete': '删除系统任务',
  'system_task:execute': '执行系统任务',
  'system_task:view_log': '查看执行记录',
  'system_task:delete_log': '删除执行记录',
  'ticket:create': '提交工单',
  'ticket:reassign': '重新指派/重新发起',
  'ticket:retry_ai': '重试AI处理',
  'ticket:confirm_action': '确认/取消执行数据变更',
  chat_share: '会话分享',
  chat_image_export: '会话图片导出'
}

const availableAgents = ref([])
const agentPermLabels = ref({})
const availableModels = ref([])

const menuOptions = [
  { value: 'dashboard', label: '仪表盘' },
  { value: 'databases', label: '数据库管理' },
  { value: 'scripts', label: '脚本管理' },
  { value: 'query', label: '查询执行' },
  { value: 'export_exec', label: '导出任务' },
  { value: 'profit_share', label: '分润导出' },
  { value: 'auto_export', label: '自动导出' },
  { value: 'system', label: '系统配置' },
  { value: 'system_tasks', label: '系统任务' },
  { value: 'history', label: '执行历史' },
  { value: 'users', label: '用户管理' },
  { value: 'roles', label: '角色管理' },
  { value: 'ai_chat', label: 'AI助手' },
  { value: 'ai_sessions', label: 'AI会话管理' },
  { value: 'skills', label: 'Skills' },
  { value: 'agent_manager', label: 'Agent管理' },
  { value: 'mcp_servers', label: 'MCP服务' },
  { value: 'open_api', label: '开放API' },
  { value: 'cache_stats', label: '缓存统计' },
  { value: 'business_systems', label: '业务系统' },
  { value: 'tickets', label: '工单管理' },
  { value: 'pay_withdraw', label: '代付提现' },
  { value: 'pay_flow', label: '代付流程编排' },
  { value: 'pay_flow_executions', label: '代付流程执行记录' },
  { value: 'ticket_analytics', label: '工单统计' },
  { value: 'system_map', label: '系统地图' },
  { value: 'im', label: '内部消息' },
  { value: 'plaza', label: '会话广场' },
  { value: 'share_admin', label: '分享管理' }
]

const buttonPermGroups = [
  {
    label: '脚本管理',
    items: [
      { value: 'script:create', label: '新建' },
      { value: 'script:edit', label: '编辑' },
      { value: 'script:delete', label: '删除' }
    ]
  },
  {
    label: '数据库连接',
    items: [
      { value: 'database:create', label: '新建' },
      { value: 'database:edit', label: '编辑' },
      { value: 'database:delete', label: '删除' },
      { value: 'database:test', label: '测试连接' }
    ]
  },
  {
    label: '查询执行',
    items: [
      { value: 'query:execute', label: '执行查询' },
      { value: 'query:cancel', label: '取消查询' },
      { value: 'query:download', label: '下载结果' },
      { value: 'query:retry', label: '重新执行' }
    ]
  },
  {
    label: '导出任务',
    items: [
      { value: 'export:execute', label: '执行导出' },
      { value: 'export:cancel', label: '取消导出' },
      { value: 'export:download', label: '下载结果' },
      { value: 'export:retry', label: '重新执行' }
    ]
  },
  {
    label: '自动导出',
    items: [
      { value: 'auto_export:create', label: '新建' },
      { value: 'auto_export:edit', label: '编辑' },
      { value: 'auto_export:delete', label: '删除' },
      { value: 'auto_export:execute', label: '执行/启停' }
    ]
  },
  {
    label: '系统配置',
    items: [
      { value: 'system:config', label: '配置管理' }
    ]
  },
  {
    label: '任务管理',
    items: [
      { value: 'task:delete', label: '删除任务' },
      { value: 'task:terminate', label: '终止任务' }
    ]
  },
  {
    label: '业务系统',
    items: [
      { value: 'business:create', label: '新建' },
      { value: 'business:edit', label: '编辑' },
      { value: 'business:delete', label: '删除' },
      { value: 'business:sso', label: 'SSO登录' }
    ]
  },
  {
    label: '系统任务',
    items: [
      { value: 'system_task:create', label: '新建' },
      { value: 'system_task:edit', label: '编辑' },
      { value: 'system_task:delete', label: '删除' },
      { value: 'system_task:execute', label: '执行' },
      { value: 'system_task:view_log', label: '查看记录' },
      { value: 'system_task:delete_log', label: '删除记录' }
    ]
  },
  {
    label: 'AI功能',
    items: [
      { value: 'ai:config', label: 'AI模型配置' },
      { value: 'ai:chat', label: 'AI对话' },
      { value: 'ai:skill', label: 'AI技能管理' }
    ]
  },
  {
    label: 'Agent管理',
    items: [
      { value: 'agent:create', label: '新建' },
      { value: 'agent:edit', label: '编辑' },
      { value: 'agent:delete', label: '删除' }
    ]
  },
  {
    label: '工单管理',
    items: [
      { value: 'ticket:create', label: '提交工单' },
      { value: 'ticket:reassign', label: '重新指派/重新发起' },
      { value: 'ticket:retry_ai', label: '重试AI处理' },
      { value: 'ticket:confirm_action', label: '确认/取消执行数据变更' }
    ]
  },
  {
    label: '协作分享',
    items: [
      { value: 'chat_share', label: '会话分享' },
      { value: 'chat_image_export', label: '会话图片导出' }
    ]
  }
]

const defaultForm = {
  name: '',
  description: '',
  is_admin: false,
  menu_permissions: [],
  button_permissions: [],
  agent_permissions: [],
  agent_all: false,
  can_switch_agent: false,
  can_switch_model: false,
  model_permissions: [],
  widget_permissions: [],
  widget_all: false,
  contact_scope: 'all',
  share_scope: 'all',
  plaza_scope: 'all'
}

const SCOPE_LABELS = {
  department: '仅本部门',
  company: '仅本公司',
  all: '全部用户'
}
const scopeLabel = (val) => SCOPE_LABELS[val] || '全部用户'

const form = reactive({ ...defaultForm })

watch(() => form.is_admin, (val) => {
  if (val) {
    form.menu_permissions = []
    form.button_permissions = []
    form.agent_permissions = []
    form.agent_all = false
    form.can_switch_agent = false
    form.can_switch_model = false
    form.model_permissions = []
    form.widget_permissions = []
    form.widget_all = false
  }
})

const rules = {
  name: [{ required: true, message: '请输入角色名称', trigger: 'blur' }]
}

async function fetchRoles() {
  loading.value = true
  try {
    const res = await api.roles.list()
    roleList.value = res.data || res || []
  } catch {
    roleList.value = []
  } finally {
    loading.value = false
  }
}

async function fetchAgents() {
  try {
    const res = await api.agent.getAll()
    const agents = res.data || []
    availableAgents.value = agents
    // 更新agentPermLabels
    const labels = {}
    agents.forEach(a => {
      labels[String(a.id)] = a.name
    })
    agentPermLabels.value = labels
  } catch {
    availableAgents.value = []
  }
}

// 获取所有AI模型配置列表
async function fetchModels() {
  try {
    const res = await api.ai.getConfigs()
    const configs = res.data || []
    // 只保留活跃的模型配置
    availableModels.value = configs.filter(c => c.is_active !== false)
  } catch {
    availableModels.value = []
  }
}

function handleAgentAllChange(val) {
  if (val) {
    form.agent_permissions = ['all']
  } else {
    form.agent_permissions = []
  }
}

function handleWidgetAllChange(val) {
  form.widget_permissions = val ? ['all'] : []
}

function openDialog(row) {
  if (row) {
    isEdit.value = true
    editId.value = row.id
    const agentPerms = row.agent_permissions || []
    const hasAll = agentPerms.includes('all')
    const widgetPerms = row.widget_permissions || []
    const widgetAll = widgetPerms.includes('all')
    Object.assign(form, {
      name: row.name,
      description: row.description || '',
      is_admin: row.is_admin || false,
      menu_permissions: row.menu_permissions || [],
      button_permissions: row.button_permissions || [],
      agent_permissions: hasAll ? [] : agentPerms.map(p => String(p)),
      agent_all: hasAll,
      can_switch_agent: row.can_switch_agent || false,
      can_switch_model: row.can_switch_model || false,
      model_permissions: (row.model_permissions || []).map(p => String(p)),
      widget_permissions: widgetAll ? [] : widgetPerms,
      widget_all: widgetAll,
      contact_scope: row.contact_scope || 'all',
      share_scope: row.share_scope || 'all',
      plaza_scope: row.plaza_scope || 'all'
    })
  } else {
    isEdit.value = false
    editId.value = null
    Object.assign(form, { ...defaultForm })
  }
  dialogVisible.value = true
}

async function handleSubmit() {
  if (!formRef.value) return
  await formRef.value.validate()
  submitting.value = true
  try {
    const payload = {
      name: form.name,
      description: form.description,
      is_admin: form.is_admin,
      menu_permissions: form.is_admin ? null : form.menu_permissions,
      button_permissions: form.is_admin ? null : form.button_permissions,
      agent_permissions: form.is_admin ? null : (form.agent_all ? ['all'] : form.agent_permissions.map(p => parseInt(p))),
      can_switch_agent: form.is_admin ? null : form.can_switch_agent,
      can_switch_model: form.is_admin ? null : form.can_switch_model,
      model_permissions: form.is_admin ? null : form.model_permissions.map(p => parseInt(p)),
      widget_permissions: form.is_admin ? null : (form.widget_all ? ['all'] : form.widget_permissions),
      contact_scope: form.is_admin ? 'all' : form.contact_scope,
      share_scope: form.is_admin ? 'all' : form.share_scope,
      plaza_scope: form.is_admin ? 'all' : form.plaza_scope
    }
    if (isEdit.value) {
      await api.roles.update(editId.value, payload)
      ElMessage.success('更新成功')
    } else {
      await api.roles.create(payload)
      ElMessage.success('创建成功')
    }
    dialogVisible.value = false
    fetchRoles()
  } catch {
  } finally {
    submitting.value = false
  }
}

function handleSelectionChange(rows) {
  selectedRows.value = rows
}

async function handleBatchDelete() {
  if (selectedRows.value.length === 0) return
  try {
    await ElMessageBox.confirm(
      `确定要删除选中的 ${selectedRows.value.length} 个角色吗？`,
      '批量删除',
      { confirmButtonText: '确定', cancelButtonText: '取消', type: 'warning' }
    )
    await api.roles.batchDelete(selectedRows.value.map(r => r.id))
    ElMessage.success('批量删除成功')
    fetchRoles()
  } catch {
    // 用户取消或请求失败
  }
}

async function handleDeleteAll() {
  try {
    await ElMessageBox.confirm(
      '确定要删除所有角色吗？此操作不可恢复！',
      '删除全部',
      { confirmButtonText: '确定', cancelButtonText: '取消', type: 'warning' }
    )
    await api.roles.deleteAll()
    ElMessage.success('删除全部成功')
    fetchRoles()
  } catch {
    // 用户取消或请求失败
  }
}

async function handleDelete(id) {
  try {
    await api.roles.delete(id)
    ElMessage.success('删除成功')
    fetchRoles()
  } catch {
  }
}

onMounted(() => {
  fetchRoles()
  fetchAgents()
  fetchModels()
})
</script>

<style scoped>
.role-manager {
  max-width: 1400px;
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 16px;
  font-weight: 600;
}

.card-header-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.card-header i {
  margin-right: 8px;
  color: var(--primary-color, #409eff);
}

.button-perm-groups {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.perm-group {
  background: #f8fafc;
  border: 1px solid #eef2f7;
  border-radius: 8px;
  padding: 12px 16px;
}

.perm-group-label {
  font-size: 13px;
  font-weight: 600;
  color: #606266;
  margin-bottom: 8px;
  padding-bottom: 6px;
  border-bottom: 1px solid #ebeef5;
}

.agent-perm-config {
  background: #f8fafc;
  border: 1px solid #eef2f7;
  border-radius: 8px;
  padding: 12px 16px;
}

.agent-select-area {
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid #ebeef5;
}

.model-perm-config {
  background: #f8fafc;
  border: 1px solid #eef2f7;
  border-radius: 8px;
  padding: 12px 16px;
}

.widget-perm-config {
  display: flex;
  flex-direction: column;
  gap: 4px;
  background: #f8fafc;
  border: 1px solid #eef2f7;
  border-radius: 8px;
  padding: 12px 16px;
  width: 100%;
  box-sizing: border-box;
}

.scope-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.scope-tag {
  font-size: 12px;
  color: #606266;
  background: #f4f4f5;
  border-radius: 3px;
  padding: 1px 6px;
}

.scope-hint {
  width: 100%;
  color: #909399;
  font-size: 12px;
  line-height: 1.5;
  margin-top: 4px;
}
</style>
