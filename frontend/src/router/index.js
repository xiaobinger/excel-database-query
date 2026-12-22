import { createRouter, createWebHistory } from 'vue-router'
import { menuRouteMap, flatMenuItems } from '../config/menuConfig'

const routes = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('../views/Login.vue'),
    meta: { public: true }
  },
  {
    path: '/share/:token',
    name: 'ShareExternal',
    component: () => import('../views/ShareExternal.vue'),
    meta: { public: true }
  },
  {
    path: '/',
    component: () => import('../components/Layout.vue'),
    children: [
      { path: '', name: 'Dashboard', component: () => import('../views/Dashboard.vue'), meta: { menu: 'dashboard', title: '仪表盘' } },
      { path: 'databases', name: 'Databases', component: () => import('../views/DatabaseManager.vue'), meta: { menu: 'databases', title: '数据库管理' } },
      { path: 'scripts', name: 'Scripts', component: () => import('../views/ScriptManager.vue'), meta: { menu: 'scripts', title: '脚本管理' } },
      { path: 'data-dashboard', name: 'DataDashboard', component: () => import('../views/DataDashboard.vue'), meta: { menu: 'data_dashboard', title: '运营数据看板' } },
      { path: 'query', name: 'Query', component: () => import('../views/QueryExecutor.vue'), meta: { menu: 'query', title: '查询执行' } },
      { path: 'exports', name: 'ExportManager', component: () => import('../views/ExportManager.vue'), meta: { menu: 'exports', title: '导出管理' } },
      { path: 'export-exec', name: 'ExportExec', component: () => import('../views/ExportExecutor.vue'), meta: { menu: 'export_exec', title: '导出任务' } },
      { path: 'profit-share', name: 'ProfitShare', component: () => import('../views/ProfitShare.vue'), meta: { menu: 'profit_share', title: '分润导出' } },
      { path: 'auto-export', name: 'AutoExport', component: () => import('../views/AutoExportManager.vue'), meta: { menu: 'auto_export', title: '自动导出' } },
      { path: 'system', name: 'SystemConfig', component: () => import('../views/SystemConfig.vue'), meta: { menu: 'system', title: '系统配置' } },
      { path: 'history', name: 'History', component: () => import('../views/History.vue'), meta: { menu: 'history', title: '执行历史' } },
      { path: 'users', name: 'Users', component: () => import('../views/UserManager.vue'), meta: { menu: 'users', title: '用户管理' } },
      { path: 'roles', name: 'Roles', component: () => import('../views/RoleManager.vue'), meta: { menu: 'roles', title: '角色管理' } },
      { path: 'login-logs', name: 'LoginLogs', component: () => import('../views/LoginLogs.vue'), meta: { menu: 'login_logs', title: '登录日志' } },
      { path: 'operation-logs', name: 'OperationLogs', component: () => import('../views/OperationLogs.vue'), meta: { menu: 'operation_logs', title: '操作日志' } },
      { path: 'ai-chat', name: 'AiChat', component: () => import('../views/AiChat.vue'), meta: { menu: 'ai_chat', title: 'AI 助手' } },
      { path: 'im', name: 'ImCenter', component: () => import('../views/ImCenter.vue'), meta: { menu: 'im', title: '内部消息' } },
      { path: 'plaza', name: 'Plaza', component: () => import('../views/Plaza.vue'), meta: { menu: 'plaza', title: '会话广场' } },
      { path: 'share-admin', name: 'ShareAdmin', component: () => import('../views/ShareAdmin.vue'), meta: { menu: 'share_admin', title: '分享管理' } },
      { path: 'ai-sessions', name: 'AiSessionManager', component: () => import('../views/AiSessionManager.vue'), meta: { menu: 'ai_sessions', title: 'AI会话管理' } },
      { path: 'skills', name: 'Skills', component: () => import('../views/SkillManager.vue'), meta: { menu: 'skills', title: 'Skills' } },
      { path: 'agents', name: 'Agents', component: () => import('../views/AgentManager.vue'), meta: { menu: 'agent_manager', title: 'Agent 管理' } },
      { path: 'mcp-servers', name: 'McpServers', component: () => import('../views/McpServerManager.vue'), meta: { menu: 'mcp_servers', title: 'MCP 服务' } },
      { path: 'open-api', name: 'OpenApi', component: () => import('../views/OpenApiManager.vue'), meta: { menu: 'open_api', title: '开放API' } },
      { path: 'cache-stats', name: 'CacheStats', component: () => import('../views/CacheManager.vue'), meta: { menu: 'cache_stats', title: '缓存统计' } },
      { path: 'business', name: 'BusinessSystems', component: () => import('../views/BusinessSystems.vue'), meta: { menu: 'business_systems', title: '业务系统' } },
      { path: 'system-tasks', name: 'SystemTasks', component: () => import('../views/SystemTaskManager.vue'), meta: { menu: 'system_tasks', title: '系统任务' } },
      { path: 'tickets', name: 'Tickets', component: () => import('../views/TicketManager.vue'), meta: { menu: 'tickets', title: '工单管理' } },
      { path: 'pay-withdraw', name: 'PayWithdraw', component: () => import('../views/PayWithdraw.vue'), meta: { menu: 'pay_withdraw', title: '代付提现' } },
      { path: 'pay-flow', name: 'PayFlowManager', component: () => import('../views/PayFlowManager.vue'), meta: { menu: 'pay_flow', title: '代付流程编排' } },
      { path: 'pay-flow-executions', name: 'PayFlowExecutions', component: () => import('../views/PayFlowExecutions.vue'), meta: { menu: 'pay_flow', title: '代付流程执行记录' } },
      { path: 'ticket-analytics', name: 'TicketAnalytics', component: () => import('../views/TicketAnalytics.vue'), meta: { menu: 'ticket_analytics', title: '工单统计' } },
      { path: 'token-stats', name: 'TokenStats', component: () => import('../views/TokenStats.vue'), meta: { menu: 'token_stats', title: 'Token统计' } },
      { path: 'workflows', name: 'WorkflowDesigner', component: () => import('../views/WorkflowDesigner.vue'), meta: { menu: 'workflows', title: '混合工作流' } },
      { path: 'system-map', name: 'SystemMap', component: () => import('../views/SystemMap.vue'), meta: { menu: 'system_map', title: '系统地图' } }
    ]
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

router.beforeEach(async (to, from, next) => {
  const token = localStorage.getItem('token')

  if (to.meta.public) {
    if (token && to.path === '/login') {
      next('/')
      return
    }
    next()
    return
  }

  if (!token) {
    next('/login')
    return
  }

  const { useAppStore } = await import('../stores')
  const store = useAppStore()

  if (!store.user) {
    await store.fetchCurrentUser()
  }

  if (!store.user) {
    next('/login')
    return
  }

  const menu = to.meta.menu || menuRouteMap[to.path]
  if (menu && !store.hasMenuPermission(menu)) {
    const firstAllowed = flatMenuItems.find(r => store.hasMenuPermission(r.menu))
    if (firstAllowed) {
      next(firstAllowed.path)
    } else {
      store.logout()
      next('/login')
    }
    return
  }

  next()
})

export default router
