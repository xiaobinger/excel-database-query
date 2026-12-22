<template>
  <div class="user-manager">
    <el-card shadow="hover">
      <template #header>
        <div class="card-header">
          <span><i class="fas fa-users"></i> 用户管理</span>
          <div style="display: flex; gap: 10px; align-items: center;">
            <el-button type="primary" size="small" plain @click="openOrgDialog">
              <i class="fas fa-sitemap"></i> 组织架构
            </el-button>
            <el-button v-hasPermi="['user:delete']" type="danger" size="small" :disabled="selectedRows.length === 0" @click="handleBatchDelete">
              <i class="fas fa-trash-alt"></i> 批量删除{{ selectedRows.length > 0 ? `(${selectedRows.length})` : '' }}
            </el-button>
            <el-button v-hasPermi="['user:delete']" type="danger" size="small" plain @click="handleDeleteAll">
              <i class="fas fa-trash"></i> 删除全部
            </el-button>
            <el-button type="primary" @click="openDialog()">
              <i class="fas fa-plus"></i> 新建用户
            </el-button>
          </div>
        </div>
      </template>

      <el-table ref="tableRef" :data="userList" stripe v-loading="loading" style="width: 100%" @selection-change="handleSelectionChange">
        <el-table-column type="selection" width="50" align="center" />
        <el-table-column label="头像" width="70" align="center">
          <template #default="{ row }">
            <el-avatar :size="36" :src="row.avatar ? `/api/auth/avatar/${row.avatar}` : ''" fit="cover" class="user-avatar-cell">
              <i class="fas fa-user" style="font-size: 16px"></i>
            </el-avatar>
          </template>
        </el-table-column>
        <el-table-column prop="username" label="用户名" min-width="120" show-overflow-tooltip />
        <el-table-column prop="display_name" label="显示名" min-width="120" show-overflow-tooltip>
          <template #default="{ row }">
            {{ row.display_name || '-' }}
          </template>
        </el-table-column>
        <el-table-column label="性别" width="80" align="center">
          <template #default="{ row }">
            <i v-if="row.gender === 'female'" class="fas fa-venus" style="color: #f472b6; font-size: 16px" title="女"></i>
            <i v-else class="fas fa-mars" style="color: #409eff; font-size: 16px" title="男"></i>
          </template>
        </el-table-column>
        <el-table-column label="角色" min-width="120" show-overflow-tooltip>
          <template #default="{ row }">
            <el-tag v-if="row.role" size="small" :type="row.role.is_admin ? 'danger' : 'primary'">
              {{ row.role.name }}
            </el-tag>
            <span v-else style="color: #c0c4cc">-</span>
          </template>
        </el-table-column>
        <el-table-column label="公司" min-width="120" show-overflow-tooltip>
          <template #default="{ row }">
            {{ row.company_name || '-' }}
          </template>
        </el-table-column>
        <el-table-column label="部门" min-width="120" show-overflow-tooltip>
          <template #default="{ row }">
            {{ row.department_name || '-' }}
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="row.is_active !== false ? 'success' : 'info'" size="small">
              {{ row.is_active !== false ? '启用' : '禁用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建时间" width="180" show-overflow-tooltip />
        <el-table-column label="操作" width="180" align="center" fixed="right">
          <template #default="{ row }">
            <el-button size="small" type="primary" text @click="openDialog(row)">
              <i class="fas fa-edit"></i> 编辑
            </el-button>
            <el-popconfirm
              title="确定要删除此用户吗？"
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
      <el-empty v-if="!loading && userList.length === 0" description="暂无用户" />
    </el-card>

    <el-dialog
      v-model="dialogVisible"
      :title="isEdit ? '编辑用户' : '新建用户'"
      width="680px"
      destroy-on-close
      :close-on-click-modal="false"
      class="user-dialog"
    >
      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-width="100px"
        label-position="right"
        class="user-form"
      >
        <div class="form-section">
          <div class="section-title">
            <i class="fas fa-user-circle"></i>
            <span>基本信息</span>
          </div>
          <div class="section-body">
            <el-form-item v-if="isEdit" label="头像">
              <div class="avatar-uploader">
                <el-avatar :size="72" :src="form.avatarUrl" fit="cover" class="user-avatar-preview">
                  <i class="fas fa-user" style="font-size: 28px"></i>
                </el-avatar>
                <div class="avatar-actions">
                  <el-upload
                    :show-file-list="false"
                    :before-upload="beforeAvatarUpload"
                    :http-request="handleAdminAvatarUpload"
                    accept="image/*"
                  >
                    <el-button type="primary" size="small" :loading="avatarUploading">
                      <i class="fas fa-upload"></i> 上传头像
                    </el-button>
                  </el-upload>
                  <el-button v-if="form.avatarUrl" type="danger" size="small" text @click="handleAdminDeleteAvatar">
                    <i class="fas fa-trash"></i> 删除
                  </el-button>
                  <div class="avatar-tip">支持 JPG/PNG/GIF/WEBP，≤2MB，保存后立即生效</div>
                </div>
              </div>
            </el-form-item>
            <el-row :gutter="20">
              <el-col :span="12">
                <el-form-item label="用户名" prop="username">
                  <el-input v-model="form.username" placeholder="请输入用户名" :disabled="isEdit" />
                </el-form-item>
              </el-col>
              <el-col :span="12">
                <el-form-item label="显示名" prop="display_name">
                  <el-input v-model="form.display_name" placeholder="请输入显示名" />
                </el-form-item>
              </el-col>
            </el-row>
            <el-row :gutter="20">
              <el-col :span="12">
                <el-form-item label="性别">
                  <el-radio-group v-model="form.gender">
                    <el-radio value="male">
                      <i class="fas fa-mars" style="color: #409eff; margin-right: 4px"></i>男
                    </el-radio>
                    <el-radio value="female">
                      <i class="fas fa-venus" style="color: #f472b6; margin-right: 4px"></i>女
                    </el-radio>
                  </el-radio-group>
                </el-form-item>
              </el-col>
              <el-col :span="12">
                <el-form-item label="手机号">
                  <el-input v-model="form.phone" placeholder="用于SSO单点登录" />
                </el-form-item>
              </el-col>
            </el-row>
            <template v-if="!isEdit">
              <el-row :gutter="20">
                <el-col :span="12">
                  <el-form-item label="密码" prop="password">
                    <el-input v-model="form.password" type="password" show-password placeholder="请输入密码" />
                  </el-form-item>
                </el-col>
                <el-col :span="12">
                  <el-form-item label="确认密码" prop="confirmPassword">
                    <el-input v-model="form.confirmPassword" type="password" show-password placeholder="请再次输入密码" />
                  </el-form-item>
                </el-col>
              </el-row>
            </template>
          </div>
        </div>

        <div class="form-section">
          <div class="section-title">
            <i class="fas fa-shield-alt"></i>
            <span>角色与权限</span>
          </div>
          <div class="section-body">
            <el-form-item label="角色" prop="role_id">
              <el-select v-model="form.role_id" placeholder="请选择角色" style="width: 100%">
                <el-option
                  v-for="role in roleList"
                  :key="role.id"
                  :label="role.name"
                  :value="role.id"
                />
              </el-select>
            </el-form-item>
            <el-row :gutter="20">
              <el-col :span="12">
                <el-form-item label="所属公司">
                  <el-select v-model="form.company_id" clearable placeholder="请选择公司" style="width: 100%" @change="handleCompanyChange">
                    <el-option v-for="c in companies" :key="c.id" :label="c.name" :value="c.id" />
                  </el-select>
                </el-form-item>
              </el-col>
              <el-col :span="12">
                <el-form-item label="所属部门">
                  <el-select v-model="form.department_id" clearable :disabled="!form.company_id" placeholder="请选择部门" style="width: 100%">
                    <el-option v-for="d in departmentOptions" :key="d.id" :label="d.name" :value="d.id" />
                  </el-select>
                </el-form-item>
              </el-col>
            </el-row>
            <el-form-item label="查询选项">
              <el-select
                v-model="form.script_ids"
                multiple
                collapse-tags
                collapse-tags-tooltip
                placeholder="选择可用查询选项（空为全部）"
                style="width: 100%"
              >
                <el-option
                  v-for="s in store.scripts"
                  :key="s.id"
                  :label="s.name"
                  :value="s.id"
                />
              </el-select>
            </el-form-item>
            <el-form-item label="自动任务">
              <el-select
                v-model="form.auto_task_ids"
                multiple
                collapse-tags
                collapse-tags-tooltip
                placeholder="选择可用自动导出任务（空为全部）"
                style="width: 100%"
              >
                <el-option
                  v-for="t in autoTaskList"
                  :key="t.id"
                  :label="t.name"
                  :value="t.id"
                />
              </el-select>
            </el-form-item>
            <el-form-item label="系统任务">
              <el-select
                v-model="form.system_task_ids"
                multiple
                collapse-tags
                collapse-tags-tooltip
                placeholder="选择可用系统任务（空为全部）"
                style="width: 100%"
              >
                <el-option
                  v-for="t in systemTaskList"
                  :key="t.id"
                  :label="t.name"
                  :value="t.id"
                />
              </el-select>
            </el-form-item>
          </div>
        </div>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="handleSubmit">确定</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="orgDialogVisible" title="组织架构管理" width="820px" destroy-on-close>
      <div class="org-toolbar">
        <span class="org-tip">按「公司 → 部门」维护组织架构，可在用户编辑中设置归属；角色管理中可配置通讯录/分享/广场可见范围。</span>
        <el-button type="primary" size="small" @click="handleCreateCompany">
          <i class="fas fa-plus"></i> 新建公司
        </el-button>
      </div>
      <el-table :data="companies" v-loading="orgLoading" stripe style="width: 100%">
        <el-table-column prop="name" label="公司名称" min-width="140" show-overflow-tooltip />
        <el-table-column label="部门" min-width="260">
          <template #default="{ row }">
            <div class="org-dept-list">
              <el-tag
                v-for="d in (row.departments || [])"
                :key="d.id"
                size="small"
                closable
                @close="handleDeleteDepartment(row, d)"
                @dblclick="handleRenameDepartment(row, d)"
                :title="'双击重命名，点击 × 删除'"
              >
                {{ d.name }}<span class="dept-count">({{ d.user_count || 0 }})</span>
              </el-tag>
              <span v-if="!(row.departments || []).length" class="org-empty">暂无部门</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="用户数" width="80" align="center">
          <template #default="{ row }">{{ row.user_count || 0 }}</template>
        </el-table-column>
        <el-table-column label="操作" width="250" align="center">
          <template #default="{ row }">
            <el-button size="small" type="primary" text @click="handleCreateDepartment(row)">加部门</el-button>
            <el-button size="small" type="primary" text @click="handleRenameCompany(row)">重命名</el-button>
            <el-button size="small" type="danger" text @click="handleDeleteCompany(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-empty v-if="!orgLoading && !companies.length" description="暂无公司，请先新建公司" />
      <template #footer>
        <el-button @click="orgDialogVisible = false">关闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import api from '../api'
import { useAppStore } from '../stores'
import { ElMessage, ElMessageBox } from 'element-plus'

const store = useAppStore()
const loading = ref(false)
const submitting = ref(false)
const avatarUploading = ref(false)
const dialogVisible = ref(false)
const isEdit = ref(false)
const editId = ref(null)
const formRef = ref(null)
const tableRef = ref(null)
const selectedRows = ref([])
const userList = ref([])
const roleList = ref([])
const autoTaskList = ref([])
const systemTaskList = ref([])
const companies = ref([])
const orgDialogVisible = ref(false)
const orgLoading = ref(false)

const departmentOptions = computed(() => {
  const c = companies.value.find(item => item.id === form.company_id)
  return c ? (c.departments || []) : []
})

const defaultForm = {
  username: '',
  password: '',
  confirmPassword: '',
  display_name: '',
  gender: 'male',
  phone: '',
  role_id: null,
  company_id: null,
  department_id: null,
  script_ids: [],
  auto_task_ids: [],
  system_task_ids: [],
  avatarUrl: '',
}

const form = reactive({ ...defaultForm })

const validateConfirmPassword = (rule, value, callback) => {
  if (value !== form.password) {
    callback(new Error('两次输入的密码不一致'))
  } else {
    callback()
  }
}

const rules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }],
  confirmPassword: [
    { required: true, message: '请再次输入密码', trigger: 'blur' },
    { validator: validateConfirmPassword, trigger: 'blur' }
  ],
  role_id: [{ required: true, message: '请选择角色', trigger: 'change' }]
}

async function fetchData() {
  loading.value = true
  try {
    const [usersRes, rolesRes, autoRes, sysRes, orgRes] = await Promise.all([
      api.users.list(),
      api.roles.list(),
      api.autoExport.list(),
      api.systemTask.list(),
      api.org.companies()
    ])
    userList.value = usersRes.data || []
    roleList.value = rolesRes.data || []
    autoTaskList.value = autoRes.data || []
    systemTaskList.value = sysRes.data || []
    companies.value = orgRes.data || []
  } catch {
  } finally {
    loading.value = false
  }
}

function openDialog(row) {
  if (row) {
    isEdit.value = true
    editId.value = row.id
    Object.assign(form, {
      username: row.username,
      password: '',
      confirmPassword: '',
      display_name: row.display_name || '',
      gender: row.gender || 'male',
      phone: row.phone || '',
      role_id: row.role_id,
      company_id: row.company_id || null,
      department_id: row.department_id || null,
      script_ids: row.script_ids || [],
      auto_task_ids: row.auto_task_ids || [],
      system_task_ids: row.system_task_ids || [],
      avatarUrl: row.avatar ? `/api/auth/avatar/${row.avatar}` : '',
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
        username: form.username,
        display_name: form.display_name,
        gender: form.gender,
        phone: form.phone,
        role_id: form.role_id,
        company_id: form.company_id || null,
        department_id: form.department_id || null,
        script_ids: form.script_ids,
        auto_task_ids: form.auto_task_ids,
        system_task_ids: form.system_task_ids
      }
    if (!isEdit.value) {
      payload.password = form.password
    }
    if (isEdit.value) {
      await api.users.update(editId.value, payload)
      ElMessage.success('更新成功')
    } else {
      await api.users.create(payload)
      ElMessage.success('创建成功')
    }
    dialogVisible.value = false
    fetchData()
  } catch {
  } finally {
    submitting.value = false
  }
}

async function handleDelete(id) {
  try {
    await api.users.delete(id)
    ElMessage.success('删除成功')
    fetchData()
  } catch {
  }
}

function beforeAvatarUpload(file) {
  const isImage = ['image/jpeg', 'image/png', 'image/gif', 'image/webp', 'image/bmp'].includes(file.type)
  const isLt2M = file.size / 1024 / 1024 <= 2
  if (!isImage) {
    ElMessage.error('仅支持 JPG/PNG/GIF/WEBP/BMP 格式')
    return false
  }
  if (!isLt2M) {
    ElMessage.error('图片大小不能超过 2MB')
    return false
  }
  return true
}

async function handleAdminAvatarUpload({ file }) {
  if (!editId.value) return
  avatarUploading.value = true
  try {
    const formData = new FormData()
    formData.append('file', file)
    const res = await api.users.uploadAvatar(editId.value, formData)
    if (res.data?.avatar) {
      form.avatarUrl = `/api/auth/avatar/${res.data.avatar}?t=${Date.now()}`
    }
    ElMessage.success('头像设置成功')
    fetchData()
  } catch {
  } finally {
    avatarUploading.value = false
  }
}

async function handleAdminDeleteAvatar() {
  if (!editId.value) return
  try {
    await api.users.deleteAvatar(editId.value)
    form.avatarUrl = ''
    ElMessage.success('头像已删除')
    fetchData()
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
      `确定要删除选中的 ${selectedRows.value.length} 个用户吗？`,
      '批量删除确认',
      { confirmButtonText: '确定', cancelButtonText: '取消', type: 'warning' }
    )
    await api.users.batchDelete(selectedRows.value.map(r => r.id))
    ElMessage.success('批量删除成功')
    selectedRows.value = []
    fetchData()
  } catch {
  }
}

async function handleDeleteAll() {
  try {
    await ElMessageBox.confirm(
      '确定要删除所有用户吗？此操作不可恢复！',
      '删除全部确认',
      { confirmButtonText: '确定', cancelButtonText: '取消', type: 'warning' }
    )
    await api.users.deleteAll()
    ElMessage.success('删除全部成功')
    selectedRows.value = []
    fetchData()
  } catch {
  }
}

function handleCompanyChange(val) {
  if (!val) {
    form.department_id = null
    return
  }
  const c = companies.value.find(item => item.id === val)
  const depts = c ? (c.departments || []) : []
  if (form.department_id && !depts.some(d => d.id === form.department_id)) {
    form.department_id = null
  }
}

async function openOrgDialog() {
  orgDialogVisible.value = true
  await loadCompanies()
}

async function loadCompanies() {
  orgLoading.value = true
  try {
    const res = await api.org.companies()
    companies.value = res.data || []
  } catch {
  } finally {
    orgLoading.value = false
  }
}

async function handleCreateCompany() {
  try {
    const { value } = await ElMessageBox.prompt('请输入公司名称', '新建公司', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      inputValidator: v => !!(v && v.trim()) || '公司名称不能为空'
    })
    await api.org.createCompany({ name: value.trim() })
    ElMessage.success('公司创建成功')
    await loadCompanies()
  } catch (e) {
  }
}

async function handleRenameCompany(row) {
  try {
    const { value } = await ElMessageBox.prompt('请输入新的公司名称', '重命名公司', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      inputValue: row.name,
      inputValidator: v => !!(v && v.trim()) || '公司名称不能为空'
    })
    await api.org.updateCompany(row.id, { name: value.trim() })
    ElMessage.success('公司已更新')
    await loadCompanies()
    fetchData()
  } catch (e) {
  }
}

async function handleDeleteCompany(row) {
  try {
    await ElMessageBox.confirm(`确定删除公司「${row.name}」吗？`, '删除公司', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
    await api.org.deleteCompany(row.id)
    ElMessage.success('公司已删除')
    await loadCompanies()
    fetchData()
  } catch (e) {
    if (e && e !== 'cancel' && e !== 'close') {
      ElMessage.error(e?.response?.data?.message || e?.message || '删除失败')
    }
  }
}

async function handleCreateDepartment(company) {
  try {
    const { value } = await ElMessageBox.prompt(`为「${company.name}」新增部门`, '新建部门', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      inputValidator: v => !!(v && v.trim()) || '部门名称不能为空'
    })
    await api.org.createDepartment({ company_id: company.id, name: value.trim() })
    ElMessage.success('部门创建成功')
    await loadCompanies()
  } catch (e) {
  }
}

async function handleRenameDepartment(company, dept) {
  try {
    const { value } = await ElMessageBox.prompt('请输入新的部门名称', '重命名部门', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      inputValue: dept.name,
      inputValidator: v => !!(v && v.trim()) || '部门名称不能为空'
    })
    await api.org.updateDepartment(dept.id, { company_id: company.id, name: value.trim() })
    ElMessage.success('部门已更新')
    await loadCompanies()
    fetchData()
  } catch (e) {
  }
}

async function handleDeleteDepartment(company, dept) {
  try {
    await ElMessageBox.confirm(`确定删除部门「${dept.name}」吗？`, '删除部门', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
    await api.org.deleteDepartment(dept.id)
    ElMessage.success('部门已删除')
    await loadCompanies()
    fetchData()
  } catch (e) {
    if (e && e !== 'cancel' && e !== 'close') {
      ElMessage.error(e?.response?.data?.message || e?.message || '删除失败')
    }
  }
}

onMounted(() => {
  fetchData()
  store.fetchScripts()
})
</script>

<style scoped>
.user-manager {
  max-width: 1400px;
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 16px;
  font-weight: 600;
}

.org-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
}

.org-tip {
  color: #909399;
  font-size: 12px;
  line-height: 1.5;
}

.org-dept-list {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.dept-count {
  margin-left: 3px;
  color: #909399;
  font-size: 11px;
}

.org-empty {
  color: #c0c4cc;
  font-size: 12px;
}

.card-header i {
  margin-right: 8px;
  color: var(--primary-color, #409eff);
}

.form-section {
  margin-bottom: 20px;
  border: 1px solid var(--border-color, #e6e6e6);
  border-radius: 8px;
  overflow: hidden;
}

.form-section:last-child {
  margin-bottom: 0;
}

.section-title {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px 16px;
  background: var(--table-header-bg, #f5f7fa);
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary, #303133);
  border-bottom: 1px solid var(--border-color, #e6e6e6);
}

.section-title i {
  color: var(--primary-color, #409eff);
  font-size: 15px;
}

.section-body {
  padding: 20px 16px 4px;
}

.user-avatar-cell {
  background: var(--user-avatar-bg, #66b1ff);
  color: #fff;
  flex-shrink: 0;
}

.avatar-uploader {
  display: flex;
  align-items: center;
  gap: 16px;
  width: 100%;
}

.user-avatar-preview {
  background: var(--user-avatar-bg, #66b1ff);
  color: #fff;
  flex-shrink: 0;
}

.avatar-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.avatar-tip {
  width: 100%;
  font-size: 12px;
  color: var(--text-secondary, #909399);
}
</style>
