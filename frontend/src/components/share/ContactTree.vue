<template>
  <div class="ct-tree">
    <div v-if="!tree.length" class="ct-empty">暂无可选同事</div>
    <div v-for="company in tree" :key="company.key" class="ct-branch">
      <button type="button" class="ct-group ct-company" @click="toggle(company.key)">
        <i class="fas ct-caret" :class="isCollapsed(company.key) ? 'fa-chevron-right' : 'fa-chevron-down'"></i>
        <i class="fas fa-building ct-group-icon"></i>
        <span class="ct-group-name">{{ company.name }}</span>
        <span class="ct-group-count">{{ company.count }}</span>
      </button>
      <div v-show="!isCollapsed(company.key)" class="ct-children">
        <div v-for="dept in company.departments" :key="dept.key" class="ct-branch">
          <button type="button" class="ct-group ct-dept" @click="toggle(dept.key)">
            <i class="fas ct-caret" :class="isCollapsed(dept.key) ? 'fa-chevron-right' : 'fa-chevron-down'"></i>
            <i class="fas fa-sitemap ct-group-icon"></i>
            <span class="ct-group-name">{{ dept.name }}</span>
            <span class="ct-group-count">{{ dept.count }}</span>
          </button>
          <div v-show="!isCollapsed(dept.key)" class="ct-children">
            <div v-for="role in dept.roles" :key="role.key" class="ct-branch">
              <button type="button" class="ct-group ct-role" @click="toggle(role.key)">
                <i class="fas ct-caret" :class="isCollapsed(role.key) ? 'fa-chevron-right' : 'fa-chevron-down'"></i>
                <i class="fas fa-user-tag ct-group-icon"></i>
                <span class="ct-group-name">{{ role.name }}</span>
                <span class="ct-group-count">{{ role.count }}</span>
              </button>
              <div v-show="!isCollapsed(role.key)" class="ct-children ct-users">
                <div
                  v-for="u in role.users"
                  :key="u.id"
                  class="ct-user"
                  :class="{ active: isSelected(u.id), starred: u.starred }"
                  @click="onPick(u)"
                >
                  <el-checkbox
                    v-if="selectable"
                    :model-value="isSelected(u.id)"
                    @click.stop
                    @change="toggleSelect(u.id)"
                  />
                  <span class="ct-avatar" @contextmenu.prevent.stop="emit('card', u)">
                    <img v-if="u.avatar" :src="`/api/auth/avatar/${u.avatar}`" alt="" />
                    <i v-else class="fas fa-user"></i>
                    <span v-if="u.online" class="ct-online-dot"></span>
                  </span>
                  <span class="ct-user-main">
                    <span class="ct-user-name" :title="u.display_name">{{ u.display_name }}</span>
                    <span class="ct-user-sub" :title="`${u.company_name || '未分配公司'}-${u.department_name || '未分配部门'}-${u.role_name || '员工'}`">
                      {{ u.role_name || '员工' }}
                      <span v-if="u.online" class="ct-online-text"> · 在线</span>
                    </span>
                  </span>
                  <button
                    v-if="showStar"
                    type="button"
                    class="ct-star"
                    :class="{ starred: u.starred }"
                    :title="u.starred ? '取消星标' : '设为星标/常用'"
                    @click.stop="emit('star', u)"
                  >
                    <i class="fas fa-star"></i>
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, reactive } from 'vue'

const props = defineProps({
  contacts: { type: Array, default: () => [] },
  selectable: { type: Boolean, default: false },
  modelValue: { type: Array, default: () => [] },
  showStar: { type: Boolean, default: true },
})
const emit = defineEmits(['update:modelValue', 'pick', 'star', 'card'])

const collapsed = reactive({})
const isCollapsed = (key) => !!collapsed[key]
function toggle(key) {
  collapsed[key] = !collapsed[key]
}

const selectedSet = computed(() => new Set(props.modelValue || []))
const isSelected = (id) => selectedSet.value.has(id)

function toggleSelect(id) {
  const list = [...(props.modelValue || [])]
  const idx = list.indexOf(id)
  if (idx >= 0) list.splice(idx, 1)
  else list.push(id)
  emit('update:modelValue', list)
}

function onPick(user) {
  if (props.selectable) toggleSelect(user.id)
  emit('pick', user)
}

const tree = computed(() => {
  const companyMap = new Map()
  for (const u of props.contacts || []) {
    const cKey = `c:${u.company_id || 0}`
    const cName = u.company_name || '未分配公司'
    if (!companyMap.has(cKey)) {
      companyMap.set(cKey, { key: cKey, name: cName, count: 0, departments: new Map() })
    }
    const company = companyMap.get(cKey)

    const dKey = `${cKey}|d:${u.department_id || 0}`
    const dName = u.department_name || '未分配部门'
    if (!company.departments.has(dKey)) {
      company.departments.set(dKey, { key: dKey, name: dName, count: 0, roles: new Map() })
    }
    const dept = company.departments.get(dKey)

    const rKey = `${dKey}|r:${u.role_id || 0}`
    const rName = u.role_name || '未分配角色'
    if (!dept.roles.has(rKey)) {
      dept.roles.set(rKey, { key: rKey, name: rName, count: 0, users: [] })
    }
    const role = dept.roles.get(rKey)
    role.users.push(u)
    role.count += 1
    dept.count += 1
    company.count += 1
  }

  return Array.from(companyMap.values()).map(c => ({
    ...c,
    departments: Array.from(c.departments.values()).map(d => ({
      ...d,
      roles: Array.from(d.roles.values()),
    })),
  }))
})
</script>

<style scoped>
.ct-tree {
  display: flex;
  flex-direction: column;
  gap: 2px;
  font-size: 13px;
  color: #334155;
  overflow-y: auto;
}

.ct-empty {
  padding: 20px 10px;
  text-align: center;
  color: #94a3b8;
  font-size: 12px;
}

.ct-children {
  padding-left: 10px;
}

.ct-group {
  display: flex;
  align-items: center;
  gap: 5px;
  width: 100%;
  border: none;
  background: transparent;
  padding: 4px 4px;
  border-radius: 5px;
  cursor: pointer;
  text-align: left;
  font-size: 12px;
  color: #475569;
}

.ct-group:hover {
  background: #f1f5f9;
}

.ct-company {
  font-weight: 600;
  color: #1e293b;
  font-size: 13px;
}

.ct-dept {
  font-weight: 500;
  color: #334155;
}

.ct-role {
  color: #64748b;
}

.ct-caret {
  width: 10px;
  font-size: 10px;
  color: #94a3b8;
}

.ct-group-icon {
  font-size: 11px;
  color: #3b82f6;
}

.ct-dept .ct-group-icon {
  color: #10b981;
}

.ct-role .ct-group-icon {
  color: #f59e0b;
}

.ct-group-name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ct-group-count {
  margin-left: auto;
  font-size: 11px;
  font-weight: 400;
  color: #94a3b8;
  background: #f1f5f9;
  border-radius: 8px;
  padding: 0 6px;
  line-height: 16px;
}

.ct-users {
  padding-left: 12px;
}

.ct-user {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 5px 6px;
  border-radius: 6px;
  cursor: pointer;
}

.ct-user:hover {
  background: #f1f5f9;
}

.ct-user.active {
  background: #eff6ff;
}

.ct-avatar {
  position: relative;
  width: 26px;
  height: 26px;
  border-radius: 50%;
  background: #e2e8f0;
  color: #64748b;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  overflow: visible;
  font-size: 12px;
}

.ct-avatar img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  border-radius: 50%;
}

.ct-online-dot {
  position: absolute;
  right: -1px;
  bottom: -1px;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #22c55e;
  border: 1.5px solid #fff;
}

.ct-user-main {
  display: flex;
  flex-direction: column;
  min-width: 0;
  flex: 1;
}

.ct-user-name {
  font-size: 13px;
  color: #1f2937;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ct-user-sub {
  font-size: 11px;
  color: #94a3b8;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ct-online-text {
  color: #22c55e;
}

.ct-star {
  border: none;
  background: transparent;
  cursor: pointer;
  color: #cbd5e1;
  font-size: 13px;
  padding: 0 2px;
  line-height: 1;
  flex-shrink: 0;
}

.ct-star.starred {
  color: #f59e0b;
}
</style>
