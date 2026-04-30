<template>
  <aside
    class="h-full bg-white dark:bg-zinc-950 border-r border-zinc-200 dark:border-zinc-800 flex flex-col transition-all duration-200 relative"
    :class="collapsed ? 'w-16' : 'w-64'"
  >
    <!-- Logo 区域 -->
    <div class="p-3 border-b border-zinc-200 dark:border-zinc-800 flex items-center gap-2.5" :class="collapsed ? 'justify-center' : ''">
      <div class="w-8 h-8 bg-gradient-to-br from-violet-600 to-purple-600 rounded-lg flex items-center justify-center flex-shrink-0">
        <Bot class="w-4 h-4 text-white" />
      </div>
      <div v-if="!collapsed" class="min-w-0 flex-1">
        <h1 class="text-sm font-semibold text-zinc-900 dark:text-zinc-100 truncate">NIANAIN</h1>
        <p class="text-xs text-zinc-500">RAG 知识库</p>
      </div>
    </div>

    <!-- 新建对话按钮 -->
    <div class="p-2">
      <button
        @click="$emit('new-chat')"
        class="w-full flex items-center justify-center gap-2 px-3 py-2 bg-violet-600 text-white rounded-lg hover:bg-violet-500 transition-all hover:scale-[1.02] active:scale-[0.98] text-sm font-medium"
        :title="collapsed ? '新建对话' : ''"
      >
        <Plus class="w-4 h-4 flex-shrink-0" />
        <span v-if="!collapsed">新建对话</span>
      </button>
    </div>

    <!-- 历史会话列表 -->
    <div class="flex-1 overflow-y-auto p-1.5">
      <div v-if="!collapsed" class="text-xs font-medium text-zinc-500 uppercase tracking-wider px-2 py-1.5">
        对话历史
      </div>
      <div v-if="sessions.length === 0 && !collapsed" class="text-sm text-zinc-400 dark:text-zinc-600 text-center py-8">
        暂无历史对话
      </div>
      <div v-else class="space-y-0.5">
        <div
          v-for="session in sessions"
          :key="session.id"
          class="group flex items-center"
        >
          <button
            @click="$emit('select-session', session.id)"
            class="flex-1 text-left px-2 py-1.5 rounded-lg text-sm text-zinc-500 dark:text-zinc-400 hover:text-zinc-800 dark:hover:text-zinc-200 hover:bg-zinc-200 dark:hover:bg-zinc-900 transition-all truncate flex items-center gap-2 min-w-0"
            :class="{ 'bg-zinc-200 dark:bg-zinc-900 text-zinc-800 dark:text-zinc-200': session.id === currentSessionId }"
            :title="collapsed ? session.title : ''"
          >
            <MessageSquare class="w-4 h-4 flex-shrink-0" />
            <span v-if="!collapsed" class="truncate">{{ session.title }}</span>
          </button>
          <button
            v-if="!collapsed"
            @click.stop="$emit('delete-session', session.id)"
            class="p-1 text-zinc-400 dark:text-zinc-600 hover:text-red-400 opacity-0 group-hover:opacity-100 transition-all flex-shrink-0"
            title="删除对话"
          >
            <Trash2 class="w-3.5 h-3.5" />
          </button>
        </div>
      </div>
    </div>

    <!-- 底部：用户信息 -->
    <div class="p-3 border-t border-zinc-200 dark:border-zinc-800">
      <button
        @click="showUserMenu = !showUserMenu"
        class="w-full flex items-center gap-3 p-1.5 rounded-lg hover:bg-zinc-100 dark:hover:bg-zinc-800 transition-colors"
        :class="{ 'bg-zinc-100 dark:bg-zinc-800': showUserMenu }"
      >
        <div
          class="w-9 h-9 rounded-full flex items-center justify-center text-sm font-semibold text-white flex-shrink-0 shadow-sm"
          :style="{ background: avatarColor }"
        >
          {{ user?.nickname?.charAt(0) || user?.username?.charAt(0) || '?' }}
        </div>
        <div class="min-w-0 flex-1 text-left" v-if="!collapsed">
          <p class="text-sm font-semibold text-zinc-700 dark:text-zinc-200 truncate">{{ displayName }}</p>
          <p class="text-xs text-zinc-400 dark:text-zinc-500">@{{ user?.username || 'user' }}</p>
        </div>
        <ChevronRight v-if="!collapsed" class="w-4 h-4 text-zinc-400 transition-transform" :class="{ 'rotate-90': showUserMenu }" />
      </button>

      <!-- 用户菜单展开内容 -->
      <div v-if="showUserMenu && !collapsed" class="mt-2 pt-3 border-t border-zinc-200 dark:border-zinc-800 space-y-3">
        <!-- 账户详情 -->
        <div class="px-1">
          <div class="flex items-center gap-3 mb-3">
            <div
              class="w-12 h-12 rounded-full flex items-center justify-center text-lg font-bold text-white flex-shrink-0 shadow-md"
              :style="{ background: avatarColor }"
            >
              {{ user?.nickname?.charAt(0) || user?.username?.charAt(0) || '?' }}
            </div>
            <div class="min-w-0">
              <p class="text-sm font-semibold text-zinc-800 dark:text-zinc-100">{{ displayName }}</p>
              <p class="text-xs text-zinc-400 dark:text-zinc-500">@{{ user?.username || 'unknown' }}</p>
              <span class="inline-block mt-1 px-2 py-0.5 text-[10px] font-medium rounded-full" :class="roleBadgeClass">{{ user?.role || 'student' }}</span>
            </div>
          </div>
          <div class="text-xs text-zinc-400 dark:text-zinc-600 space-y-1.5">
            <div class="flex justify-between">
              <span>账户 ID</span>
              <span class="text-zinc-600 dark:text-zinc-400 font-mono">{{ user?.id || '-' }}</span>
            </div>
            <div class="flex justify-between">
              <span>邮箱</span>
              <span class="text-zinc-600 dark:text-zinc-400 truncate max-w-[140px]">{{ user?.email || '-' }}</span>
            </div>
          </div>
        </div>

        <!-- 头像颜色 -->
        <div class="px-1">
          <p class="text-xs font-medium text-zinc-400 dark:text-zinc-500 mb-2">头像颜色</p>
          <div class="flex items-center gap-1.5 flex-wrap">
            <button
              v-for="c in avatarColors"
              :key="c"
              @click="avatarColor = c"
              class="w-6 h-6 rounded-full border-2 transition-all hover:scale-110"
              :style="{ background: c }"
              :class="avatarColor === c ? 'border-zinc-800 dark:border-white ring-2 ring-offset-1 ring-zinc-300 dark:ring-zinc-600' : 'border-transparent'"
            ></button>
          </div>
        </div>

        <!-- 昵称修改 -->
        <div class="px-1">
          <p class="text-xs font-medium text-zinc-400 dark:text-zinc-500 mb-1.5">显示名称</p>
          <div class="flex items-center gap-1.5">
            <input
              v-model="editingNickname"
              type="text"
              maxlength="32"
              class="flex-1 px-2.5 py-1.5 text-sm bg-zinc-100 dark:bg-zinc-900 border border-zinc-300 dark:border-zinc-700 rounded-lg text-zinc-800 dark:text-zinc-200 focus:outline-none focus:ring-2 focus:ring-violet-600"
              placeholder="输入昵称"
            />
            <button
              @click="saveNickname"
              :disabled="!editingNickname.trim() || editingNickname.trim() === (user?.nickname || user?.username || '')"
              class="px-3 py-1.5 text-xs font-medium bg-violet-600 text-white rounded-lg hover:bg-violet-500 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
            >保存</button>
          </div>
        </div>

        <!-- 登出 -->
        <div class="pt-1 border-t border-zinc-200 dark:border-zinc-800">
          <button
            @click="confirmLogout"
            class="w-full flex items-center justify-center gap-2 px-3 py-2 text-sm rounded-lg transition-all"
            :class="logoutConfirm
              ? 'bg-red-600 text-white hover:bg-red-500'
              : 'text-red-400 hover:bg-red-50 dark:hover:bg-red-500/10'"
          >
            <LogOut class="w-4 h-4" />
            {{ logoutConfirm ? '确认退出？' : '退出登录' }}
          </button>
        </div>
      </div>
    </div>

    <!-- 收起/展开按钮 -->
    <button
      @click="$emit('toggle-collapse')"
      class="absolute -right-3 top-4 w-6 h-6 bg-white dark:bg-zinc-800 border border-zinc-200 dark:border-zinc-700 rounded-full flex items-center justify-center shadow-sm hover:shadow-md hover:bg-zinc-100 dark:hover:bg-zinc-700 transition-all z-10 group"
      :title="collapsed ? '展开侧边栏' : '收起侧边栏'"
    >
      <ChevronLeft v-if="!collapsed" class="w-3.5 h-3.5 text-zinc-500 group-hover:text-zinc-700 dark:group-hover:text-zinc-300 transition-colors" />
      <ChevronRight v-else class="w-3.5 h-3.5 text-zinc-500 group-hover:text-zinc-700 dark:group-hover:text-zinc-300 transition-colors" />
    </button>
  </aside>
</template>

<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import { Bot, Plus, MessageSquare, Trash2, ChevronLeft, ChevronRight, LogOut } from 'lucide-vue-next'

const props = defineProps({
  sessions: { type: Array, default: () => [] },
  currentSessionId: { type: [String, Number], default: null },
  collapsed: { type: Boolean, default: false },
  user: { type: Object, default: null }
})

const emit = defineEmits(['new-chat', 'select-session', 'toggle-collapse', 'delete-session', 'logout'])

const showUserMenu = ref(false)
const logoutConfirm = ref(false)

// 头像颜色
const avatarColors = [
  'linear-gradient(135deg, #6366f1, #a855f7)', // violet-purple
  'linear-gradient(135deg, #3b82f6, #06b6d4)', // blue-cyan
  'linear-gradient(135deg, #f59e0b, #ef4444)', // amber-red
  'linear-gradient(135deg, #10b981, #14b8a6)', // emerald-teal
  'linear-gradient(135deg, #ec4899, #f43f5e)', // pink-rose
  'linear-gradient(135deg, #6b7280, #374151)', // gray
  'linear-gradient(135deg, #f97316, #eab308)', // orange-yellow
  'linear-gradient(135deg, #8b5cf6, #6366f1)', // purple-indigo
]

const avatarColor = ref(localStorage.getItem('nianain_avatar_color') || avatarColors[0])

watch(avatarColor, (val) => {
  localStorage.setItem('nianain_avatar_color', val)
})

// 显示名称
const displayName = computed(() =>
  localStorage.getItem('nianain_display_name') || props.user?.nickname || props.user?.username || '用户'
)

const editingNickname = ref(displayName.value)

function saveNickname() {
  const name = editingNickname.value.trim()
  if (name && name !== (props.user?.nickname || props.user?.username)) {
    localStorage.setItem('nianain_display_name', name)
  }
  editingNickname.value = name || displayName.value
}

// role badge
const roleBadgeClass = computed(() => {
  const role = props.user?.role || 'student'
  const map = {
    admin: 'bg-amber-100 dark:bg-amber-900/30 text-amber-700 dark:text-amber-400',
    teacher: 'bg-blue-100 dark:bg-blue-900/30 text-blue-700 dark:text-blue-400',
    student: 'bg-violet-100 dark:bg-violet-900/30 text-violet-700 dark:text-violet-400',
  }
  return map[role] || map.student
})

function confirmLogout() {
  if (logoutConfirm.value) {
    emit('logout')
    showUserMenu.value = false
    logoutConfirm.value = false
  } else {
    logoutConfirm.value = true
    setTimeout(() => { logoutConfirm.value = false }, 3000)
  }
}

// 关闭菜单时重置退出确认
watch(showUserMenu, (val) => {
  if (!val) logoutConfirm.value = false
})
</script>
