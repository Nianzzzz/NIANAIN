<template>
  <Transition name="panel-slide">
    <aside v-if="visible" class="w-[380px] h-full bg-white dark:bg-zinc-950 border-l border-zinc-200 dark:border-zinc-800 flex flex-col flex-shrink-0">
      <!-- Header -->
      <div class="flex items-center justify-between px-4 py-3 border-b border-zinc-200 dark:border-zinc-800">
        <h3 class="text-sm font-medium text-zinc-700 dark:text-zinc-300">我的笔记</h3>
        <button @click="$emit('close')" class="p-1 text-zinc-500 hover:text-zinc-700 dark:hover:text-zinc-300 transition-colors">
          <X class="w-4 h-4" />
        </button>
      </div>

      <!-- 新建笔记 -->
      <div class="p-3 border-b border-zinc-200 dark:border-zinc-800">
        <button
          @click="openEditor(null)"
          class="w-full flex items-center justify-center gap-2 px-3 py-2 bg-violet-600 text-white rounded-lg hover:bg-violet-500 transition-all text-sm font-medium"
        >
          <PenLine class="w-4 h-4" />
          写笔记
        </button>
      </div>

      <!-- 笔记列表 -->
      <div class="flex-1 overflow-y-auto">
        <div v-if="loading" class="px-4 py-12 text-center text-sm text-zinc-400">加载中...</div>
        <div v-else-if="notes.length === 0" class="px-4 py-12 text-sm text-zinc-400 dark:text-zinc-600 text-center">
          暂无笔记，点击上方按钮创建
        </div>
        <div v-else class="p-2 space-y-1">
          <div v-for="note in notes" :key="note.id" class="group rounded-lg hover:bg-zinc-100 dark:hover:bg-zinc-900 transition-all p-3">
            <div class="flex items-start justify-between gap-2">
              <div class="flex-1 min-w-0 cursor-pointer" @click="openEditor(note)">
                <p class="text-sm font-medium text-zinc-700 dark:text-zinc-300 truncate">{{ note.title }}</p>
                <p class="text-xs text-zinc-400 dark:text-zinc-600 mt-0.5 line-clamp-2">{{ note.content }}</p>
                <div class="flex items-center gap-2 mt-2">
                  <span class="text-xs text-zinc-400">{{ formatTime(note.updated_at || note.created_at) }}</span>
                  <span v-if="note.is_imported" class="text-xs text-emerald-500">已导入KB</span>
                </div>
              </div>
              <div class="flex items-center gap-1 flex-shrink-0">
                <button @click.stop="openEditor(note)" class="p-1 text-zinc-400 hover:text-violet-500 transition-colors opacity-0 group-hover:opacity-100" title="编辑">
                  <Pencil class="w-3.5 h-3.5" />
                </button>
                <button v-if="!note.is_imported" @click.stop="handleImport(note)" class="p-1 text-zinc-400 hover:text-emerald-500 transition-colors" title="导入知识库">
                  <Upload class="w-3.5 h-3.5" />
                </button>
                <button @click.stop="handleDelete(note.id)" class="p-1 text-zinc-400 hover:text-red-400 transition-colors opacity-0 group-hover:opacity-100" title="删除">
                  <Trash2 class="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </aside>
  </Transition>

  <!-- 笔记编辑器 -->
  <NoteEditor
    :visible="editorOpen"
    :note-id="editingNote?.id"
    :initial-title="editingNote?.title || ''"
    :initial-content="editingNote?.content || ''"
    :session-id="sessionId"
    @close="editorOpen = false; loadNotes()"
  />

  <!-- 知识库选择弹窗 -->
  <Teleport to="body">
    <Transition name="modal">
      <div v-if="kbSelectOpen" class="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center z-[70]" @click.self="kbSelectOpen = false">
        <div class="bg-white dark:bg-zinc-900 rounded-xl shadow-2xl w-[420px] max-h-[80vh] overflow-hidden">
          <div class="flex items-center justify-between px-4 py-3 border-b border-zinc-200 dark:border-zinc-800">
            <h3 class="text-sm font-medium text-zinc-700 dark:text-zinc-300">导入笔记到知识库</h3>
            <button @click="kbSelectOpen = false" class="p-1 text-zinc-400 hover:text-zinc-600 dark:hover:text-zinc-300">
              <X class="w-4 h-4" />
            </button>
          </div>
          <div class="p-4">
            <div v-if="selectedNoteForImport" class="mb-4 p-3 bg-zinc-50 dark:bg-zinc-800 rounded-lg border border-zinc-200 dark:border-zinc-700">
              <p class="text-xs text-zinc-500 dark:text-zinc-400 mb-1">即将导入的笔记：</p>
              <p class="text-sm font-medium text-zinc-700 dark:text-zinc-300">{{ selectedNoteForImport.title }}</p>
              <p class="text-xs text-zinc-400 dark:text-zinc-500 mt-1 line-clamp-2">{{ selectedNoteForImport.content }}</p>
            </div>
            <div v-if="kbLoading" class="text-center py-8 text-sm text-zinc-400">加载知识库中...</div>
            <div v-else-if="kbList.length === 0" class="text-center py-8">
              <p class="text-sm text-zinc-400 dark:text-zinc-500">暂未创建知识库</p>
              <p class="text-xs text-zinc-400 dark:text-zinc-600 mt-1">请先在知识库管理中创建知识库</p>
            </div>
            <div v-else class="space-y-2 max-h-[300px] overflow-y-auto">
              <button
                v-for="kb in kbList"
                :key="kb.id"
                @click="doImport(kb.id)"
                :disabled="importing"
                class="w-full flex items-center gap-3 px-3 py-3 rounded-lg border border-zinc-200 dark:border-zinc-700 hover:border-violet-400 dark:hover:border-violet-600 hover:bg-violet-50 dark:hover:bg-violet-900/20 transition-all text-left disabled:opacity-50"
              >
                <BookOpen class="w-5 h-5 text-violet-500 flex-shrink-0" />
                <div class="flex-1 min-w-0">
                  <p class="text-sm font-medium text-zinc-700 dark:text-zinc-300">{{ kb.name }}</p>
                  <p class="text-xs text-zinc-400 mt-0.5">{{ kb.description || '暂无描述' }}</p>
                </div>
                <span class="text-xs text-zinc-400 bg-zinc-100 dark:bg-zinc-800 px-2 py-0.5 rounded">{{ kb.doc_count }} 文档</span>
              </button>
            </div>
            <div v-if="importError" class="mt-3 p-2 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg">
              <p class="text-xs text-red-600 dark:text-red-400">{{ importError }}</p>
            </div>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup>
import { ref, watch } from 'vue'
import { X, PenLine, Pencil, Upload, Trash2, BookOpen } from 'lucide-vue-next'
import { listNotes, deleteNote, listKnowledgeBases, importNoteToKb } from '../api'
import NoteEditor from './NoteEditor.vue'

const props = defineProps({
  visible: { type: Boolean, default: false },
  sessionId: { type: [Number, String], default: null }
})

const emit = defineEmits(['close'])

const notes = ref([])
const loading = ref(false)
const editorOpen = ref(false)
const editingNote = ref(null)

// 知识库选择弹窗
const kbSelectOpen = ref(false)
const kbList = ref([])
const kbLoading = ref(false)
const selectedNoteForImport = ref(null)
const importing = ref(false)
const importError = ref('')

async function loadNotes() {
  loading.value = true
  try {
    const result = await listNotes()
    notes.value = result.notes || []
  } catch { notes.value = [] }
  finally { loading.value = false }
}

function openEditor(note) {
  editingNote.value = note ? { ...note } : null
  editorOpen.value = true
}

async function handleImport(note) {
  selectedNoteForImport.value = note
  importError.value = ''
  kbSelectOpen.value = true
  kbLoading.value = true
  try {
    const res = await listKnowledgeBases()
    kbList.value = res.knowledge_bases || []
  } catch (e) {
    importError.value = '加载知识库失败'
    console.error('加载知识库失败:', e)
  } finally {
    kbLoading.value = false
  }
}

async function doImport(kbId) {
  if (!selectedNoteForImport.value) return
  importing.value = true
  importError.value = ''
  try {
    await importNoteToKb(selectedNoteForImport.value.id, kbId)
    kbSelectOpen.value = false
    await loadNotes()
  } catch (e) {
    importError.value = '导入失败: ' + (e.message || '未知错误')
  } finally {
    importing.value = false
  }
}

async function handleDelete(noteId) {
  if (!confirm('确认删除这条笔记？')) return
  try {
    await deleteNote(noteId)
    await loadNotes()
  } catch (e) { console.error('删除失败:', e) }
}

function formatTime(t) {
  if (!t) return ''
  const d = new Date(t)
  return `${d.getMonth() + 1}/${d.getDate()} ${d.getHours()}:${String(d.getMinutes()).padStart(2, '0')}`
}

watch(() => props.visible, (val) => { if (val) loadNotes() })
</script>

<style scoped>
.panel-slide-enter-active, .panel-slide-leave-active { transition: all 0.25s ease; }
.panel-slide-enter-from, .panel-slide-leave-to { margin-right: -380px; opacity: 0; }
.line-clamp-2 { display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
</style>
