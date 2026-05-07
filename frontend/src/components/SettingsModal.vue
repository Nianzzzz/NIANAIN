<template>
  <Teleport to="body">
    <Transition name="modal">
      <div v-if="visible" class="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center z-50" @click.self="$emit('close')">
        <div class="bg-white dark:bg-zinc-950 border border-zinc-200 dark:border-zinc-800 rounded-2xl w-full max-w-lg max-h-[85vh] overflow-hidden shadow-2xl shadow-black/20 dark:shadow-black/50">
          <!-- Header -->
          <div class="flex items-center justify-between px-6 py-4 border-b border-zinc-200 dark:border-zinc-800">
            <h2 class="text-lg font-semibold text-zinc-800 dark:text-zinc-100">系统设置</h2>
            <button @click="$emit('close')" class="p-1.5 text-zinc-400 dark:text-zinc-500 hover:text-zinc-600 dark:hover:text-zinc-300 hover:bg-zinc-100 dark:hover:bg-zinc-800 rounded-lg transition-colors">
              <X class="w-5 h-5" />
            </button>
          </div>

          <!-- Body -->
          <div class="overflow-y-auto max-h-[calc(85vh-64px)]">
            <!-- 账户信息 -->
            <div class="px-6 py-4 border-b border-zinc-200 dark:border-zinc-800">
              <h3 class="text-xs font-medium text-zinc-400 dark:text-zinc-500 uppercase tracking-wider mb-3">账户信息</h3>
              <div class="flex items-center gap-3">
                <div class="w-10 h-10 bg-gradient-to-br from-violet-600 to-purple-600 rounded-xl flex items-center justify-center shadow-lg shadow-violet-600/20">
                  <User class="w-5 h-5 text-white" />
                </div>
                <div>
                  <p class="text-sm font-medium text-zinc-700 dark:text-zinc-200">{{ user?.nickname || user?.username || '未知用户' }}</p>
                  <p class="text-xs text-zinc-400 dark:text-zinc-500">{{ user?.email || '' }}</p>
                </div>
                <span class="ml-auto px-2 py-0.5 text-xs bg-violet-100 dark:bg-violet-600/20 text-violet-600 dark:text-violet-400 rounded-full capitalize">{{ user?.role || 'student' }}</span>
              </div>
            </div>

            <!-- 显示设置（可折叠） -->
            <div class="px-6 py-4 border-b border-zinc-200 dark:border-zinc-800">
              <button @click="showDisplay = !showDisplay" class="w-full flex items-center justify-between text-xs font-medium text-zinc-400 dark:text-zinc-500 uppercase tracking-wider hover:text-zinc-600 dark:hover:text-zinc-300 transition-colors">
                <span>显示设置</span>
                <ChevronRight class="w-3.5 h-3.5 transition-transform" :class="{ 'rotate-90': showDisplay }" />
              </button>
              <div v-if="showDisplay" class="mt-4 space-y-4">
                <!-- 主题 -->
                <div>
                  <label class="text-xs text-zinc-500 dark:text-zinc-400 block mb-2">主题外观</label>
                  <div class="grid grid-cols-3 gap-2">
                    <button
                      v-for="opt in themeOptions"
                      :key="opt.value"
                      @click="theme = opt.value"
                      class="flex flex-col items-center gap-1.5 p-2.5 rounded-xl border text-xs transition-all"
                      :class="theme === opt.value
                        ? 'border-violet-600 bg-violet-50 dark:bg-violet-600/10 text-violet-700 dark:text-violet-300'
                        : 'border-zinc-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900 text-zinc-500 dark:text-zinc-400 hover:border-zinc-300 dark:hover:border-zinc-700 hover:text-zinc-700 dark:hover:text-zinc-300'"
                    >
                      <component :is="opt.icon" class="w-4 h-4" />
                      <span>{{ opt.label }}</span>
                    </button>
                  </div>
                </div>

                <!-- 字体大小 -->
                <div>
                  <label class="text-xs text-zinc-500 dark:text-zinc-400 block mb-2">对话字体大小</label>
                  <div class="grid grid-cols-3 gap-2">
                    <button
                      v-for="opt in fontSizeOptions"
                      :key="opt.value"
                      @click="fontSize = opt.value"
                      class="flex flex-col items-center gap-1 p-2.5 rounded-xl border text-xs transition-all"
                      :class="fontSize === opt.value
                        ? 'border-violet-600 bg-violet-50 dark:bg-violet-600/10 text-violet-700 dark:text-violet-300'
                        : 'border-zinc-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900 text-zinc-500 dark:text-zinc-400 hover:border-zinc-300 dark:hover:border-zinc-700 hover:text-zinc-700 dark:hover:text-zinc-300'"
                    >
                      <span class="font-bold" :style="{ fontSize: opt.preview }">A</span>
                      <span>{{ opt.label }}</span>
                    </button>
                  </div>
                </div>

                <!-- 消息导航点 -->
                <div class="flex items-center justify-between">
                  <div>
                    <p class="text-sm text-zinc-700 dark:text-zinc-300">消息导航点</p>
                    <p class="text-xs text-zinc-400 dark:text-zinc-500 mt-0.5">在对话右侧显示可点击的消息定位点</p>
                  </div>
                  <button
                    @click="showMessageNav = !showMessageNav"
                    class="relative w-10 h-5 rounded-full transition-colors duration-200"
                    :class="showMessageNav ? 'bg-violet-600' : 'bg-zinc-300 dark:bg-zinc-700'"
                  >
                    <span
                      class="absolute top-0.5 left-0.5 w-4 h-4 bg-white rounded-full shadow transition-transform duration-200"
                      :class="{ 'translate-x-5': showMessageNav }"
                    ></span>
                  </button>
                </div>

                <!-- 学习建议 -->
                <div class="flex items-center justify-between">
                  <div>
                    <p class="text-sm text-zinc-700 dark:text-zinc-300">学习建议</p>
                    <p class="text-xs text-zinc-400 dark:text-zinc-500 mt-0.5">回答完成后自动生成后续学习建议</p>
                  </div>
                  <button
                    @click="suggestionsEnabled = !suggestionsEnabled"
                    class="relative w-10 h-5 rounded-full transition-colors duration-200"
                    :class="suggestionsEnabled ? 'bg-violet-600' : 'bg-zinc-300 dark:bg-zinc-700'"
                  >
                    <span
                      class="absolute top-0.5 left-0.5 w-4 h-4 bg-white rounded-full shadow transition-transform duration-200"
                      :class="{ 'translate-x-5': suggestionsEnabled }"
                    ></span>
                  </button>
                </div>
              </div>
            </div>

            <!-- 模型厂商管理（可折叠） -->
            <div class="px-6 py-4 border-b border-zinc-200 dark:border-zinc-800">
              <button @click="showProviders = !showProviders; if (showProviders) loadProviders()" class="w-full flex items-center justify-between text-xs font-medium text-zinc-400 dark:text-zinc-500 uppercase tracking-wider hover:text-zinc-600 dark:hover:text-zinc-300 transition-colors">
                <span>模型厂商管理</span>
                <ChevronRight class="w-3.5 h-3.5 transition-transform" :class="{ 'rotate-90': showProviders }" />
              </button>
              <div v-if="showProviders" class="mt-4 space-y-3">
                <p class="text-xs text-zinc-400 dark:text-zinc-500 mb-2">配置 API Key 后自动发现可用模型，类似 RAGFlow 的厂商管理方式。</p>

                <div v-if="providersLoading" class="flex items-center gap-2 text-sm text-zinc-400 dark:text-zinc-500 py-4">
                  <Loader2 class="w-4 h-4 animate-spin" />加载厂商列表...
                </div>

                <div v-else class="space-y-2 max-h-64 overflow-y-auto">
                  <div v-for="p in providers" :key="p.id"
                    class="flex items-center gap-3 p-3 rounded-xl border transition-all"
                    :class="p.configured
                      ? 'border-emerald-300 dark:border-emerald-600/30 bg-emerald-50/50 dark:bg-emerald-600/5'
                      : 'border-zinc-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900/50 hover:border-zinc-300 dark:hover:border-zinc-700'"
                  >
                    <div class="w-9 h-9 rounded-lg flex items-center justify-center text-sm font-bold"
                      :class="p.configured ? 'bg-emerald-100 dark:bg-emerald-600/20 text-emerald-600 dark:text-emerald-400' : 'bg-zinc-100 dark:bg-zinc-800 text-zinc-500 dark:text-zinc-400'">
                      {{ p.name.charAt(0) }}
                    </div>
                    <div class="flex-1 min-w-0">
                      <div class="flex items-center gap-2">
                        <span class="text-sm font-medium text-zinc-700 dark:text-zinc-200">{{ p.name }}</span>
                        <span v-if="p.configured" class="px-1.5 py-0.5 text-[10px] bg-emerald-100 dark:bg-emerald-600/20 text-emerald-600 dark:text-emerald-400 rounded-full">已配置</span>
                        <span v-else class="px-1.5 py-0.5 text-[10px] bg-zinc-100 dark:bg-zinc-800 text-zinc-400 dark:text-zinc-500 rounded-full">未配置</span>
                      </div>
                      <p class="text-xs text-zinc-400 dark:text-zinc-500 truncate">{{ p.description }}</p>
                      <p v-if="p.configured && p.models.length" class="text-xs text-emerald-500 dark:text-emerald-400 mt-0.5">{{ p.models.length }} 个模型可用</p>
                    </div>
                    <div class="flex items-center gap-1.5">
                      <button v-if="p.configured"
                        @click="handleRemoveProvider(p.id)"
                        class="p-1.5 text-zinc-400 hover:text-red-500 dark:hover:text-red-400 rounded-lg hover:bg-red-50 dark:hover:bg-red-500/10 transition-colors"
                        title="移除配置">
                        <Trash2 class="w-3.5 h-3.5" />
                      </button>
                      <button
                        @click="openProviderConfig(p)"
                        class="px-3 py-1.5 text-xs font-medium rounded-lg transition-colors"
                        :class="p.configured
                          ? 'text-zinc-600 dark:text-zinc-300 hover:bg-zinc-100 dark:hover:bg-zinc-800'
                          : 'bg-violet-600 text-white hover:bg-violet-700'">
                        {{ p.configured ? '修改' : '配置' }}
                      </button>
                    </div>
                  </div>
                </div>

                <!-- 配置弹窗 -->
                <div v-if="configuringProvider" class="mt-3 p-4 bg-zinc-50 dark:bg-zinc-900/80 border border-zinc-200 dark:border-zinc-800 rounded-xl">
                  <div class="flex items-center justify-between mb-3">
                    <h4 class="text-sm font-medium text-zinc-700 dark:text-zinc-200">配置 {{ configuringProvider.name }}</h4>
                    <button @click="configuringProvider = null; providerResult = null" class="p-1 text-zinc-400 hover:text-zinc-600 dark:hover:text-zinc-300">
                      <X class="w-4 h-4" />
                    </button>
                  </div>
                  <div class="space-y-3">
                    <div>
                      <label class="text-xs text-zinc-500 dark:text-zinc-400 block mb-1">API Key</label>
                      <input v-model="providerApiKey" type="password" placeholder="sk-..."
                        class="w-full px-3 py-2 text-sm bg-white dark:bg-zinc-900 border border-zinc-300 dark:border-zinc-800 rounded-lg text-zinc-800 dark:text-zinc-200 focus:outline-none focus:ring-2 focus:ring-violet-600" />
                    </div>
                    <div v-if="configuringProvider.id === 'custom'">
                      <label class="text-xs text-zinc-500 dark:text-zinc-400 block mb-1">Base URL</label>
                      <input v-model="providerBaseUrl" type="text" placeholder="https://api.example.com/v1"
                        class="w-full px-3 py-2 text-sm bg-white dark:bg-zinc-900 border border-zinc-300 dark:border-zinc-800 rounded-lg text-zinc-800 dark:text-zinc-200 focus:outline-none focus:ring-2 focus:ring-violet-600" />
                    </div>
                    <button @click="handleConfigureProvider" :disabled="providerTesting || !providerApiKey"
                      class="w-full py-2 text-sm font-medium rounded-lg transition-colors flex items-center justify-center gap-2"
                      :class="providerTesting || !providerApiKey ? 'bg-zinc-200 dark:bg-zinc-800 text-zinc-400 cursor-not-allowed' : 'bg-violet-600 text-white hover:bg-violet-700'">
                      <Loader2 v-if="providerTesting" class="w-4 h-4 animate-spin" />
                      {{ providerTesting ? '测试中...' : '测试连接并保存' }}
                    </button>
                    <div v-if="providerResult" class="p-3 rounded-lg text-sm"
                      :class="providerResult.success ? 'bg-emerald-50 dark:bg-emerald-600/10 text-emerald-700 dark:text-emerald-300' : 'bg-red-50 dark:bg-red-600/10 text-red-700 dark:text-red-300'">
                      {{ providerResult.message }}
                      <div v-if="providerResult.success && providerResult.discovered_models && providerResult.discovered_models.length" class="mt-3 space-y-2">
                        <div v-for="group in groupModelsByType(providerResult.discovered_models)" :key="group.type" class="text-xs">
                          <div class="flex items-center gap-1.5 mb-1">
                            <span class="inline-block w-2 h-2 rounded-full" :class="typeColors[group.type] || 'bg-zinc-400'"></span>
                            <span class="font-medium" :class="typeTextColors[group.type] || 'text-zinc-500'">{{ typeLabels[group.type] || group.type }}</span>
                            <span class="text-zinc-400 dark:text-zinc-500">({{ group.models.length }})</span>
                          </div>
                          <div class="ml-3.5 flex flex-wrap gap-1">
                            <span v-for="m in group.models.slice(0, 8)" :key="m"
                              class="px-1.5 py-0.5 bg-white/60 dark:bg-zinc-800/60 rounded text-zinc-600 dark:text-zinc-400 truncate max-w-[180px]">
                              {{ m }}
                            </span>
                            <span v-if="group.models.length > 8" class="px-1.5 py-0.5 text-zinc-400 dark:text-zinc-500">
                              +{{ group.models.length - 8 }} 更多
                            </span>
                          </div>
                        </div>
                      </div>
                      <div v-else-if="providerResult.success && providerResult.models.length" class="mt-2 text-xs text-emerald-600 dark:text-emerald-400">
                        发现 {{ providerResult.models.length }} 个模型
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>

            <!-- 联网搜索（可折叠） -->
            <div class="px-6 py-4 border-b border-zinc-200 dark:border-zinc-800">
              <button @click="showTavily = !showTavily; if (showTavily) loadTavilyStatus()" class="w-full flex items-center justify-between text-xs font-medium text-zinc-400 dark:text-zinc-500 uppercase tracking-wider hover:text-zinc-600 dark:hover:text-zinc-300 transition-colors">
                <span>联网搜索</span>
                <ChevronRight class="w-3.5 h-3.5 transition-transform" :class="{ 'rotate-90': showTavily }" />
              </button>
              <div v-if="showTavily" class="mt-4 space-y-3">
                <p class="text-xs text-zinc-400 dark:text-zinc-500">
                  配置 Tavily API Key 后，聊天界面将出现搜索按钮，点击即可开启联网搜索获取实时信息。
                  <a href="https://tavily.com" target="_blank" class="text-violet-500 hover:text-violet-400 inline-flex items-center gap-0.5">获取 API Key <ExternalLink class="w-3 h-3" /></a>
                </p>

                <div class="flex items-center gap-2">
                  <div class="flex-1">
                    <input v-model="tavilyApiKey" type="password" placeholder="tvly-..."
                      class="w-full px-3 py-2 text-sm bg-white dark:bg-zinc-900 border border-zinc-300 dark:border-zinc-800 rounded-lg text-zinc-800 dark:text-zinc-200 focus:outline-none focus:ring-2 focus:ring-violet-600" />
                  </div>
                  <button @click="handleSaveTavilyKey" :disabled="tavilySaving || !tavilyApiKey"
                    class="px-4 py-2 text-sm font-medium rounded-lg transition-colors flex items-center gap-2 whitespace-nowrap"
                    :class="tavilySaving || !tavilyApiKey ? 'bg-zinc-200 dark:bg-zinc-800 text-zinc-400 cursor-not-allowed' : 'bg-violet-600 text-white hover:bg-violet-700'">
                    <Loader2 v-if="tavilySaving" class="w-4 h-4 animate-spin" />
                    {{ tavilySaving ? '保存中...' : '保存' }}
                  </button>
                </div>

                <div v-if="tavilyStatus.configured" class="flex items-center gap-2 p-3 rounded-lg"
                  :class="tavilyStatus.connected ? 'bg-emerald-50 dark:bg-emerald-600/10' : 'bg-amber-50 dark:bg-amber-600/10'">
                  <div class="w-2 h-2 rounded-full" :class="tavilyStatus.connected ? 'bg-emerald-500' : 'bg-amber-500'"></div>
                  <span class="text-sm" :class="tavilyStatus.connected ? 'text-emerald-700 dark:text-emerald-300' : 'text-amber-700 dark:text-amber-300'">
                    {{ tavilyStatus.connected ? '已配置，连接正常' : '已配置，连接异常' }}
                  </span>
                </div>
              </div>
            </div>

            <!-- 高级设置（可折叠） -->
            <div class="px-6 py-4 border-b border-zinc-200 dark:border-zinc-800">
              <button @click="showAdvanced = !showAdvanced" class="w-full flex items-center justify-between text-xs font-medium text-zinc-400 dark:text-zinc-500 uppercase tracking-wider hover:text-zinc-600 dark:hover:text-zinc-300 transition-colors">
                <span>高级设置</span>
                <ChevronRight class="w-3.5 h-3.5 transition-transform" :class="{ 'rotate-90': showAdvanced }" />
              </button>
              <div v-if="showAdvanced" class="mt-4 space-y-4">
                <!-- 检索参数（可折叠） -->
                <div class="bg-zinc-50 dark:bg-zinc-900/50 border border-zinc-200 dark:border-zinc-800 rounded-xl p-3">
                  <button @click="showRetrieval = !showRetrieval" class="w-full flex items-center justify-between text-sm font-medium text-zinc-700 dark:text-zinc-300">
                    <span>检索参数</span>
                    <ChevronRight class="w-3.5 h-3.5 text-zinc-400 dark:text-zinc-500 transition-transform" :class="{ 'rotate-90': showRetrieval }" />
                  </button>
                  <div v-if="showRetrieval" class="mt-3 space-y-3">
                    <div>
                      <label class="text-xs text-zinc-500 dark:text-zinc-500 block mb-1">Top-K 召回数</label>
                      <input v-model.number="cfgRetrieval.top_k" type="number" min="1" max="20" class="w-full px-3 py-2 text-sm bg-white dark:bg-zinc-900 border border-zinc-300 dark:border-zinc-800 rounded-lg text-zinc-800 dark:text-zinc-200 focus:outline-none focus:ring-2 focus:ring-violet-600" />
                    </div>
                    <div>
                      <label class="text-xs text-zinc-500 dark:text-zinc-500 block mb-1">Rerank Top-K</label>
                      <input v-model.number="cfgRetrieval.rerank_top_k" type="number" min="1" max="10" class="w-full px-3 py-2 text-sm bg-white dark:bg-zinc-900 border border-zinc-300 dark:border-zinc-800 rounded-lg text-zinc-800 dark:text-zinc-200 focus:outline-none focus:ring-2 focus:ring-violet-600" />
                    </div>
                    <div>
                      <label class="text-xs text-zinc-500 dark:text-zinc-500 block mb-1">BM25 阈值</label>
                      <input v-model.number="cfgRetrieval.sparse_threshold" type="number" min="0.5" max="1" step="0.01" class="w-full px-3 py-2 text-sm bg-white dark:bg-zinc-900 border border-zinc-300 dark:border-zinc-800 rounded-lg text-zinc-800 dark:text-zinc-200 focus:outline-none focus:ring-2 focus:ring-violet-600" />
                    </div>
                    <div>
                      <label class="text-xs text-zinc-500 dark:text-zinc-500 block mb-1">稀疏权重</label>
                      <input v-model.number="cfgRetrieval.sparse_weight" type="number" min="0" max="1" step="0.05" class="w-full px-3 py-2 text-sm bg-white dark:bg-zinc-900 border border-zinc-300 dark:border-zinc-800 rounded-lg text-zinc-800 dark:text-zinc-200 focus:outline-none focus:ring-2 focus:ring-violet-600" />
                    </div>
                  </div>
                </div>

                <!-- 模型参数（可折叠） -->
                <div class="bg-zinc-50 dark:bg-zinc-900/50 border border-zinc-200 dark:border-zinc-800 rounded-xl p-3">
                  <button @click="showModel = !showModel" class="w-full flex items-center justify-between text-sm font-medium text-zinc-700 dark:text-zinc-300">
                    <span>模型参数</span>
                    <ChevronRight class="w-3.5 h-3.5 text-zinc-400 dark:text-zinc-500 transition-transform" :class="{ 'rotate-90': showModel }" />
                  </button>
                  <div v-if="showModel" class="mt-3 space-y-3">
                    <div>
                      <label class="text-xs text-zinc-500 dark:text-zinc-500 block mb-1">Temperature</label>
                      <input v-model.number="cfgModel.temperature" type="number" min="0" max="2" step="0.05" class="w-full px-3 py-2 text-sm bg-white dark:bg-zinc-900 border border-zinc-300 dark:border-zinc-800 rounded-lg text-zinc-800 dark:text-zinc-200 focus:outline-none focus:ring-2 focus:ring-violet-600" />
                    </div>
                    <div>
                      <label class="text-xs text-zinc-500 dark:text-zinc-500 block mb-1">Max Tokens</label>
                      <input v-model.number="cfgModel.max_tokens" type="number" min="512" max="16384" step="512" class="w-full px-3 py-2 text-sm bg-white dark:bg-zinc-900 border border-zinc-300 dark:border-zinc-800 rounded-lg text-zinc-800 dark:text-zinc-200 focus:outline-none focus:ring-2 focus:ring-violet-600" />
                    </div>
                  </div>
                </div>

                <!-- 缓存策略（可折叠） -->
                <div class="bg-zinc-50 dark:bg-zinc-900/50 border border-zinc-200 dark:border-zinc-800 rounded-xl p-3">
                  <button @click="showCache = !showCache" class="w-full flex items-center justify-between text-sm font-medium text-zinc-700 dark:text-zinc-300">
                    <span>缓存策略</span>
                    <ChevronRight class="w-3.5 h-3.5 text-zinc-400 dark:text-zinc-500 transition-transform" :class="{ 'rotate-90': showCache }" />
                  </button>
                  <div v-if="showCache" class="mt-3 space-y-3">
                    <div>
                      <label class="text-xs text-zinc-500 dark:text-zinc-500 block mb-1">Redis TTL (秒)</label>
                      <input v-model.number="cfgCache.redis_ttl" type="number" min="60" max="86400" class="w-full px-3 py-2 text-sm bg-white dark:bg-zinc-900 border border-zinc-300 dark:border-zinc-800 rounded-lg text-zinc-800 dark:text-zinc-200 focus:outline-none focus:ring-2 focus:ring-violet-600" />
                    </div>
                    <div>
                      <label class="text-xs text-zinc-500 dark:text-zinc-500 block mb-1">FAQ 自动添加(次)</label>
                      <input v-model.number="cfgFaq.auto_add_threshold" type="number" min="1" max="20" class="w-full px-3 py-2 text-sm bg-white dark:bg-zinc-900 border border-zinc-300 dark:border-zinc-800 rounded-lg text-zinc-800 dark:text-zinc-200 focus:outline-none focus:ring-2 focus:ring-violet-600" />
                    </div>
                  </div>
                </div>

                <!-- 一键恢复默认 -->
                <button @click="handleResetSettings" class="w-full py-2 text-xs font-medium text-red-500 dark:text-red-400 border border-red-300 dark:border-red-500/20 rounded-lg hover:bg-red-50 dark:hover:bg-red-500/10 transition-colors">
                  一键恢复默认配置
                </button>
              </div>
            </div>

            <!-- 关于 -->
            <div class="px-6 py-4 border-b border-zinc-200 dark:border-zinc-800">
              <h3 class="text-xs font-medium text-zinc-400 dark:text-zinc-500 uppercase tracking-wider mb-3">关于</h3>
              <div class="flex items-center justify-between text-sm">
                <span class="text-zinc-500 dark:text-zinc-400">版本</span>
                <span class="text-zinc-700 dark:text-zinc-300">v2.0.0</span>
              </div>
            </div>

          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup>
import { ref, reactive, watch, onMounted } from 'vue'
import { X, User, Sun, Moon, Monitor, ChevronRight, Check, Plug, Search, Loader2, Trash2, ExternalLink } from 'lucide-vue-next'
import { getAvailableModels, getSettings, resetSettings, getProviders, configureProvider, deleteProvider, saveTavilyKey, getTavilyStatus } from '../api'

const props = defineProps({
  visible: { type: Boolean, default: false },
  user: { type: Object, default: null }
})

const emit = defineEmits(['close', 'update:theme', 'update:defaultModel', 'update:fontSize'])
const availableModels = ref({})
const modelLoading = ref(true)
const showDefaultModel = ref(false)
const showDisplay = ref(false)
const showAdvanced = ref(false)
const showRetrieval = ref(false)
const showModel = ref(false)
const showCache = ref(false)
const expandedProviders = reactive({})

const themeOptions = [
  { value: 'dark', label: '深色', icon: Moon },
  { value: 'light', label: '浅色', icon: Sun },
  { value: 'system', label: '跟随系统', icon: Monitor }
]

// 从 localStorage 读取设置
const theme = ref(localStorage.getItem('nianain_theme') || 'dark')
const defaultModel = ref(localStorage.getItem('nianain_default_model') || '')
const showMessageNav = ref(localStorage.getItem('nianain_show_message_nav') !== 'false') // 默认开启
const suggestionsEnabled = ref(localStorage.getItem('nianain_suggestions') !== 'false') // 默认开启
const fontSize = ref(localStorage.getItem('nianain_font_size') || 'medium')

const fontSizeOptions = [
  { value: 'small', label: '小', preview: '12px' },
  { value: 'medium', label: '中', preview: '16px' },
  { value: 'large', label: '大', preview: '20px' }
]

// 模型厂商管理
const showProviders = ref(false)
const providers = ref([])
const providersLoading = ref(false)
const configuringProvider = ref(null)
const providerApiKey = ref('')
const providerBaseUrl = ref('')
const providerTesting = ref(false)
const providerResult = ref(null)

// Tavily 联网搜索
const showTavily = ref(false)
const tavilyApiKey = ref('')
const tavilyStatus = ref({ configured: false, connected: false })
const tavilySaving = ref(false)
const tavilyTesting = ref(false)

// 高级设置
const cfgRetrieval = reactive({ top_k: 5, rerank_top_k: 3, sparse_threshold: 0.92, sparse_weight: 0.3, dense_weight: 0.7 })
const cfgModel = reactive({ default_model: 'qwen-max', temperature: 0.7, max_tokens: 8192 })
const cfgCache = reactive({ redis_ttl: 3600 })
const cfgFaq = reactive({ auto_add_threshold: 3, auto_add_window: 86400 })

// 持久化主题
watch(theme, (val) => {
  localStorage.setItem('nianain_theme', val)
  emit('update:theme', val)
})

// 持久化默认模型
watch(defaultModel, (val) => {
  localStorage.setItem('nianain_default_model', val)
  emit('update:defaultModel', val)
  window.dispatchEvent(new CustomEvent('settings-changed', { detail: { defaultModel: val } }))
})

// 持久化消息导航点设置
watch(showMessageNav, (val) => {
  localStorage.setItem('nianain_show_message_nav', val)
  window.dispatchEvent(new CustomEvent('settings-changed', { detail: { showMessageNav: val } }))
})

// 持久化学习建议设置
watch(suggestionsEnabled, (val) => {
  localStorage.setItem('nianain_suggestions', val)
  window.dispatchEvent(new CustomEvent('settings-changed', { detail: { suggestionsEnabled: val } }))
})

// 持久化字体大小
watch(fontSize, (val) => {
  localStorage.setItem('nianain_font_size', val)
  emit('update:fontSize', val)
})

// modal 关闭时重置状态
watch(() => props.visible, (val) => {
  if (val) {
    loadModels()
    loadCfg()
  }
})

// 模型类型标签和颜色
const typeLabels = { chat: '对话模型', embedding: '向量模型', vl: '多模态模型', rerank: '重排序模型', audio: '语音模型', image: '图片生成', coder: '编码模型' }
const typeColors = { chat: 'bg-violet-500', embedding: 'bg-blue-500', vl: 'bg-amber-500', rerank: 'bg-emerald-500', audio: 'bg-pink-500', image: 'bg-cyan-500', coder: 'bg-orange-500' }
const typeTextColors = { chat: 'text-violet-600 dark:text-violet-400', embedding: 'text-blue-600 dark:text-blue-400', vl: 'text-amber-600 dark:text-amber-400', rerank: 'text-emerald-600 dark:text-emerald-400', audio: 'text-pink-600 dark:text-pink-400', image: 'text-cyan-600 dark:text-cyan-400', coder: 'text-orange-600 dark:text-orange-400' }
const typeOrder = ['chat', 'vl', 'embedding', 'rerank', 'audio', 'image', 'coder']

function groupModelsByType(discovered) {
  const groups = {}
  for (const m of discovered) {
    const t = m.type || 'chat'
    if (!groups[t]) groups[t] = { type: t, models: [] }
    groups[t].models.push(m.id)
  }
  return typeOrder.filter(t => groups[t]).map(t => groups[t])
}

// 将 availableModels (按厂商分组) 转为按类型分组
function groupAvailableModelsByType(allModels) {
  const discovered = []
  for (const [provider, modelIds] of Object.entries(allModels || {})) {
    for (const id of modelIds) {
      // 推断类型：遍历所有模型 ID
      let t = 'chat'
      const mid = id.toLowerCase()
      if (/embed|bge|e5|cohere|text-embedding|embedding/.test(mid)) t = 'embedding'
      else if (/rerank|cross-encoder/.test(mid)) t = 'rerank'
      else if (/-vl|vision|visual|multimodal|omni|-vllm/.test(mid)) t = 'vl'
      else if (/whisper|tts|audio|speech/.test(mid)) t = 'audio'
      else if (/dall-e|stable-diffusion|flux|midjourney|imagen|playground|sdxl|cogview/.test(mid)) t = 'image'
      else if (/coder|code|deepseek-coder|starcoder|codellama|codegeex/.test(mid)) t = 'coder'
      discovered.push({ id, type: t, provider })
    }
  }
  const groups = {}
  for (const m of discovered) {
    if (!groups[m.type]) groups[m.type] = { type: m.type, models: [] }
    groups[m.type].models.push({ id: m.id, provider: m.provider })
  }
  return typeOrder.filter(t => groups[t]).map(t => groups[t])
}

function formatModelName(model) {
  const m = {
    'qwen-max': 'Qwen-Max', 'qwen3-max': 'Qwen3-Max',
    'qwen3.5-flash': 'Qwen3.5-Flash', 'qwen3.5-plus': 'Qwen3.5-Plus',
    'qwen-turbo': 'Qwen-Turbo', 'qwen-plus': 'Qwen-Plus', 'qwen-long': 'Qwen-Long',
    'deepseek-chat': 'DeepSeek-Chat', 'deepseek-reasoner': 'DeepSeek-Reasoner',
    'deepseek-v4-flash': 'DeepSeek-V4-Flash', 'deepseek-v4-pro': 'DeepSeek-V4-Pro',
    'deepseek-v3.2': 'DeepSeek-V3.2',
    'deepseek-ai/deepseek-v4-flash': 'DeepSeek-V4-Flash',
    'deepseek-ai/deepseek-v4-pro': 'DeepSeek-V4-Pro',
    'moonshotai/kimi-k2-thinking': 'Kimi-K2-Thinking', 'kimi-k2.5': 'Kimi-K2.5',
    'minimax-2.7': 'MiniMax-2.7', 'z-ai/glm-5.1': 'GLM-5.1',
    'qwen3.5-122b-a10b': 'Qwen3.5-122B',
    'nvidia/llama-3.1-nemotron-70b-instruct': 'Llama-3.1-Nemotron',
    'qwen2.5:7b-instruct-q4_K_M': 'Qwen2.5-7B (本地)',
    'qwen3.5:0.8b': 'Qwen3.5-0.8B (本地)'
  }
  return m[model] || model
}

async function loadModels() {
  modelLoading.value = true
  try {
    const res = await getAvailableModels()
    availableModels.value = res.models || {}
  } catch {
    availableModels.value = {
      '阿里云百炼': ['qwen-max', 'qwen3.5-flash', 'qwen3.5-plus', 'qwen-turbo'],
      'DeepSeek': ['deepseek-chat', 'deepseek-reasoner'],
      'NVIDIA NIM': ['deepseek-ai/deepseek-v4-flash', 'deepseek-ai/deepseek-v4-pro', 'moonshotai/kimi-k2-thinking', 'kimi-k2.5', 'z-ai/glm-5.1']
    }
  } finally {
    modelLoading.value = false
  }
}

async function loadCfg() {
  try {
    const s = await getSettings()
    if (s.retrieval) Object.assign(cfgRetrieval, s.retrieval)
    if (s.model) Object.assign(cfgModel, s.model)
    if (s.cache) Object.assign(cfgCache, s.cache)
    if (s.faq) Object.assign(cfgFaq, s.faq)
  } catch {}
}

async function handleResetSettings() {
  if (!confirm('确认恢复所有检索/模型/缓存配置为默认值？')) return
  try {
    const s = await resetSettings()
    if (s.settings) {
      if (s.settings.retrieval) Object.assign(cfgRetrieval, s.settings.retrieval)
      if (s.settings.model) Object.assign(cfgModel, s.settings.model)
      if (s.settings.cache) Object.assign(cfgCache, s.settings.cache)
      if (s.settings.faq) Object.assign(cfgFaq, s.settings.faq)
    }
  } catch {}
}

// 模型厂商管理
async function loadProviders() {
  providersLoading.value = true
  try {
    providers.value = await getProviders()
  } catch {
    providers.value = []
  } finally {
    providersLoading.value = false
  }
}

function openProviderConfig(provider) {
  configuringProvider.value = provider
  providerApiKey.value = ''
  providerBaseUrl.value = provider.base_url || ''
  providerResult.value = null
}

async function handleConfigureProvider() {
  if (!providerApiKey.value || !configuringProvider.value) return
  providerTesting.value = true
  providerResult.value = null
  try {
    const res = await configureProvider(
      configuringProvider.value.id,
      providerApiKey.value,
      providerBaseUrl.value || null
    )
    providerResult.value = res
    if (res.success) {
      await loadProviders()
      await loadModels()
      window.dispatchEvent(new CustomEvent('provider-configured'))
    }
  } catch (e) {
    providerResult.value = { success: false, message: e.message || '配置失败' }
  } finally {
    providerTesting.value = false
  }
}

async function handleRemoveProvider(providerId) {
  if (!confirm('确认移除此厂商配置？')) return
  try {
    await deleteProvider(providerId)
    await loadProviders()
    await loadModels()
    window.dispatchEvent(new CustomEvent('provider-configured'))
  } catch {}
}

// Tavily 联网搜索
async function loadTavilyStatus() {
  try {
    tavilyStatus.value = await getTavilyStatus()
  } catch {
    tavilyStatus.value = { configured: false, connected: false }
  }
}

async function handleSaveTavilyKey() {
  if (!tavilyApiKey.value) return
  tavilySaving.value = true
  try {
    const res = await saveTavilyKey(tavilyApiKey.value)
    // 直接用保存接口返回的状态，不再额外请求
    tavilyStatus.value = { configured: true, connected: res.connected ?? false }
    tavilyApiKey.value = ''
    window.dispatchEvent(new CustomEvent('tavily-status-changed'))
  } catch {}
  finally {
    tavilySaving.value = false
  }
}

onMounted(() => {
  loadModels()
  loadTavilyStatus()
})
</script>

<style scoped>
.modal-enter-active, .modal-leave-active {
  transition: all 0.2s ease;
}
.modal-enter-from, .modal-leave-to {
  opacity: 0;
}
.modal-enter-active > div, .modal-leave-active > div {
  transition: all 0.2s ease;
}
.modal-enter-from > div {
  transform: scale(0.95) translateY(10px);
  opacity: 0;
}
.modal-leave-to > div {
  transform: scale(0.95) translateY(10px);
  opacity: 0;
}
</style>
