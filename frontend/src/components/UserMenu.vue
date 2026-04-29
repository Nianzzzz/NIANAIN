<template>
  <div class="relative" v-click-outside="close">
    <button
      @click="open = !open"
      class="flex items-center gap-2 px-2 py-1.5 rounded-lg hover:bg-zinc-200 dark:hover:bg-zinc-800 transition-colors"
    >
      <div class="w-7 h-7 bg-gradient-to-br from-violet-600 to-purple-600 rounded-full flex items-center justify-center text-xs font-medium text-white">
        {{ userInitial }}
      </div>
      <span class="text-sm text-zinc-300 max-w-[80px] truncate hidden sm:block">
        {{ user?.nickname || user?.username || '用户' }}
      </span>
      <ChevronDown class="w-3 h-3 text-zinc-500 hidden sm:block" :class="{ 'rotate-180': open }" />
    </button>

    <Transition name="menu-fade">
      <div v-if="open" class="absolute top-full right-0 mt-2 w-52 bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-700 rounded-xl shadow-2xl shadow-black/5 dark:shadow-black/50 z-50 overflow-hidden">
        <!-- 用户信息 -->
        <div class="px-4 py-3 border-b border-zinc-200 dark:border-zinc-800">
          <p class="text-sm font-medium text-zinc-800 dark:text-zinc-200">{{ user?.nickname || user?.username }}</p>
          <p class="text-xs text-zinc-500">{{ user?.email }}</p>
          <span class="inline-block mt-1 px-2 py-0.5 text-xs bg-violet-600/20 text-violet-400 rounded-full capitalize">{{ user?.role || 'student' }}</span>
        </div>

        <!-- 登出 -->
        <button
          @click="handleLogout"
          class="w-full flex items-center gap-3 px-4 py-2.5 text-sm text-red-400 hover:bg-red-500/10 transition-colors"
        >
          <LogOut class="w-4 h-4" />
          退出登录
        </button>
      </div>
    </Transition>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { ChevronDown, LogOut } from 'lucide-vue-next'

const props = defineProps({
  user: { type: Object, default: null }
})

const emit = defineEmits(['logout'])

const open = ref(false)

const userInitial = computed(() => {
  const name = props.user?.nickname || props.user?.username || '?'
  return name.charAt(0).toUpperCase()
})

function close() {
  open.value = false
}

function handleLogout() {
  open.value = false
  emit('logout')
}

const vClickOutside = {
  mounted(el, binding) {
    el._clickOutside = (e) => {
      if (!(el === e.target || el.contains(e.target))) {
        binding.value()
      }
    }
    document.addEventListener('click', el._clickOutside)
  },
  unmounted(el) {
    document.removeEventListener('click', el._clickOutside)
  }
}
</script>

<style scoped>
.menu-fade-enter-active, .menu-fade-leave-active {
  transition: all 0.15s ease;
}
.menu-fade-enter-from, .menu-fade-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}
</style>
