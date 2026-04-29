<template>
  <Teleport to="body">
    <Transition name="modal">
      <div v-if="visible" class="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm" @click.self="handleClose" translate="no">
        <div class="bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 rounded-2xl shadow-2xl w-[95vw] max-w-5xl h-[90vh] flex flex-col overflow-hidden">
          <!-- Header -->
          <div class="flex items-center gap-3 px-6 py-4 border-b border-zinc-200 dark:border-zinc-800">
            <input
              ref="titleRef"
              v-model="title"
              placeholder="请输入笔记标题"
              class="flex-1 text-xl font-semibold bg-transparent text-zinc-800 dark:text-zinc-200 placeholder-zinc-400 dark:placeholder-zinc-600 focus:outline-none"
              @keydown.ctrl.s.prevent="handleSave"
            />
            <span class="text-xs text-zinc-400">{{ content.length }} 字</span>
            <button @click="togglePreview" class="px-3 py-1.5 text-xs rounded-lg transition-colors"
              :class="previewMode ? 'bg-violet-600 text-white' : 'bg-zinc-200 dark:bg-zinc-800 text-zinc-600 dark:text-zinc-400 hover:bg-zinc-300 dark:hover:bg-zinc-700'">
              {{ previewMode ? '编辑' : '预览' }}
            </button>
            <button @click="handleSave" :disabled="saving" class="px-4 py-1.5 bg-violet-600 text-white rounded-lg text-sm font-medium hover:bg-violet-500 disabled:opacity-50 transition-all">
              {{ saving ? '保存中...' : '保存' }}
            </button>
            <button @click="handleClose" class="p-1.5 text-zinc-500 hover:text-zinc-700 dark:hover:text-zinc-300 rounded-lg hover:bg-zinc-200 dark:hover:bg-zinc-800 transition-colors">
              <X class="w-5 h-5" />
            </button>
          </div>

          <!-- 消息提示 -->
          <div v-if="saveMsg" class="px-6 py-2 text-sm text-center transition-all"
            :class="saveError ? 'bg-red-50 dark:bg-red-900/20 text-red-600 dark:text-red-400' : 'bg-emerald-50 dark:bg-emerald-900/20 text-emerald-600 dark:text-emerald-400'">
            {{ saveMsg }}
          </div>

          <!-- Editor body -->
          <div class="flex-1 flex overflow-hidden">
            <!-- Edit panel -->
            <div :class="previewMode ? 'hidden' : 'flex-1 flex'">
              <textarea
                ref="editorRef"
                v-model="content"
                placeholder="在此编写 Markdown 笔记..."
                class="w-full h-full p-6 bg-zinc-50 dark:bg-zinc-950 text-zinc-800 dark:text-zinc-200 placeholder-zinc-400 dark:placeholder-zinc-600 focus:outline-none resize-none font-mono text-[15px] leading-7"
                @keydown.ctrl.s.prevent="handleSave"
                @keydown.tab.prevent="insertTab"
              ></textarea>
            </div>

            <!-- Preview panel -->
            <div
              v-show="previewMode"
              class="flex-1 overflow-y-auto p-6 bg-white dark:bg-zinc-950"
            >
              <div v-if="!content" class="text-zinc-400 dark:text-zinc-600 text-sm">暂无内容，切换到编辑模式开始写作...</div>
              <div v-else class="markdown-body" v-html="renderedPreview"></div>
            </div>
          </div>

          <!-- Footer -->
          <div class="flex items-center justify-between px-6 py-3 border-t border-zinc-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-950">
            <div class="flex items-center gap-3 text-xs text-zinc-500" translate="no">
              <span>Markdown</span>
              <kbd class="px-1.5 py-0.5 rounded bg-zinc-200 dark:bg-zinc-800 text-zinc-500 text-[11px]">Ctrl+S</kbd>
              <span>保存</span>
            </div>
            <button v-if="noteId" @click="handleImportKb" class="flex items-center gap-1.5 px-3 py-1.5 text-xs rounded-lg bg-emerald-50 dark:bg-emerald-900/20 text-emerald-600 dark:text-emerald-400 hover:bg-emerald-100 dark:hover:bg-emerald-900/40 transition-colors">
              <Upload class="w-3.5 h-3.5" />
              导入知识库
            </button>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup>
import { ref, watch, computed, nextTick } from 'vue'
import { X, Upload } from 'lucide-vue-next'
import MarkdownIt from 'markdown-it'
import hljs from 'highlight.js'
import { updateNote, createNote, importNoteToKb } from '../api'

const props = defineProps({
  visible: { type: Boolean, default: false },
  noteId: { type: Number, default: null },
  initialTitle: { type: String, default: '' },
  initialContent: { type: String, default: '' },
  sessionId: { type: [Number, String], default: null }
})

const emit = defineEmits(['close', 'saved'])

const title = ref('')
const content = ref('')
const originalTitle = ref('')
const originalContent = ref('')
const previewMode = ref(false)
const saving = ref(false)
const editorRef = ref(null)
const titleRef = ref(null)
const saveMsg = ref('')
const saveError = ref(false)

const isDirty = computed(() => title.value !== originalTitle.value || content.value !== originalContent.value)

// Markdown 渲染器
const md = new MarkdownIt({
  html: true, linkify: true, typographer: true,
  highlight(str, lang) {
    if (lang && hljs.getLanguage(lang)) {
      try { return `<pre class="hljs rounded-xl"><code>${hljs.highlight(str, { language: lang, ignoreIllegals: true }).value}</code></pre>` } catch {}
    }
    return `<pre class="hljs rounded-xl"><code>${md.utils.escapeHtml(str)}</code></pre>`
  }
})

const renderedPreview = computed(() => {
  if (!content.value) return ''
  return md.render(content.value)
})

function togglePreview() { previewMode.value = !previewMode.value }

function insertTab() {
  const el = editorRef.value
  if (!el) return
  const s = el.selectionStart
  content.value = content.value.slice(0, s) + '  ' + content.value.slice(el.selectionEnd)
  nextTick(() => el.setSelectionRange(s + 2, s + 2))
}

function showMsg(msg, isError = false) {
  saveMsg.value = msg
  saveError.value = isError
  setTimeout(() => { saveMsg.value = '' }, 3000)
}

function handleClose() {
  if (isDirty.value && title.value.trim()) {
    if (!confirm('笔记尚未保存，是否放弃更改？')) return
  }
  emit('close')
}

async function handleSave() {
  saveMsg.value = ''
  if (!title.value.trim()) {
    showMsg('请先输入笔记标题再保存', true)
    titleRef.value?.focus()
    return
  }
  if (saving.value) return
  saving.value = true
  try {
    if (props.noteId) {
      await updateNote(props.noteId, { title: title.value, content: content.value })
    } else {
      const result = await createNote({ title: title.value, content: content.value, session_id: props.sessionId })
      // 新建笔记后更新 noteId 以便后续编辑
      if (result.id) {
        originalTitle.value = title.value
        originalContent.value = content.value
      }
    }
    showMsg('笔记保存成功', false)
    originalTitle.value = title.value
    originalContent.value = content.value
  } catch (e) {
    showMsg('保存失败: ' + (e.message || '未知错误'), true)
  } finally {
    saving.value = false
  }
}

async function handleImportKb() {
  if (!props.noteId) return
  try {
    await importNoteToKb(props.noteId)
    showMsg('已导入知识库', false)
  } catch (e) {
    showMsg('导入失败: ' + (e.message || '未知错误'), true)
  }
}

watch(() => props.visible, (val) => {
  if (val) {
    title.value = props.initialTitle || ''
    content.value = props.initialContent || ''
    originalTitle.value = props.initialTitle || ''
    originalContent.value = props.initialContent || ''
    previewMode.value = false
    nextTick(() => editorRef.value?.focus())
  }
})
</script>

<style scoped>
.modal-enter-active, .modal-leave-active { transition: all 0.2s ease; }
.modal-enter-from, .modal-leave-to { opacity: 0; }
.modal-enter-from > div, .modal-leave-to > div { transform: scale(0.95); }
</style>
