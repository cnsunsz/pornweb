<template>
  <header class="header">
    <div class="header-inner">
      <router-link to="/" class="logo" :aria-label="'PornWeb'">
        <BrandLogo size="sm" />
      </router-link>

      <form class="search-wrap" @submit.prevent="goSearch">
        <svg class="search-ico" viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">
          <path d="M15.5 14h-.79l-.28-.27A6.47 6.47 0 0 0 16 9.5 6.5 6.5 0 1 0 9.5 16c1.61 0 3.09-.59 4.23-1.57l.27.28v.79l5 4.99L20.49 19l-4.99-5zm-6 0C7.01 14 5 11.99 5 9.5S7.01 5 9.5 5 14 7.01 14 9.5 11.99 14 9.5 14z" fill="currentColor"/>
        </svg>
        <input
          v-model="q"
          class="search-input"
          type="search"
          :placeholder="t('home.searchPh')"
          autocomplete="off"
        />
        <button v-if="q" type="button" class="search-clear" @click="clearSearch" aria-label="Clear">×</button>
      </form>

      <nav class="nav">
        <router-link to="/" class="nav-item" :class="{active: $route.path==='/'}">{{ t('nav.home') }}</router-link>
        <router-link to="/actors" class="nav-item" :class="{active: $route.path.startsWith('/actors')}">{{ t('nav.actors') }}</router-link>
        <router-link v-if="!auth.isAdmin" to="/renew" class="nav-item renew" :class="{active: $route.path==='/renew'}">{{ t('pay.bannerBtn') }}</router-link>
        <router-link v-if="auth.isAdmin" to="/settings?tab=libraries" class="nav-item" :class="{active: $route.path==='/settings' && ($route.query.tab==='libraries' || !$route.query.tab)}">{{ t('nav.libraries') }}</router-link>
        <router-link v-if="auth.isAdmin" to="/settings?tab=server" class="nav-item nav-console" :class="{active: $route.path==='/settings' && $route.query.tab==='server'}">
          {{ t('nav.console') }}
          <span v-if="hasVisibleUpdate" class="update-dot" :title="t('update.statusAvailable')"></span>
        </router-link>
      </nav>

      <!-- Quick light / dark toggle -->
      <button
        type="button"
        class="tool-btn"
        :title="t('theme.toggleMode')"
        :aria-label="t('theme.toggleMode')"
        @click="theme.toggleLightDark()"
      >
        <svg v-if="theme.isDark.value" viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">
          <path d="M12 7a5 5 0 1 0 0 10 5 5 0 0 0 0-10zm0-5a1 1 0 0 1 1 1v2a1 1 0 1 1-2 0V3a1 1 0 0 1 1-1zm0 16a1 1 0 0 1 1 1v2a1 1 0 1 1-2 0v-2a1 1 0 0 1 1-1zm9-7a1 1 0 0 1-1 1h-2a1 1 0 1 1 0-2h2a1 1 0 0 1 1 1zM6 12a1 1 0 0 1-1 1H3a1 1 0 1 1 0-2h2a1 1 0 0 1 1 1zm12.36-5.64a1 1 0 0 1 0 1.41l-1.41 1.42a1 1 0 1 1-1.42-1.42l1.42-1.41a1 1 0 0 1 1.41 0zM7.05 16.95a1 1 0 0 1 0 1.41l-1.41 1.42a1 1 0 1 1-1.42-1.42l1.42-1.41a1 1 0 0 1 1.41 0zm11.31 2.83a1 1 0 0 1-1.41 0l-1.42-1.41a1 1 0 1 1 1.42-1.42l1.41 1.42a1 1 0 0 1 0 1.41zM7.05 7.05a1 1 0 0 1-1.41 0L4.22 5.64a1 1 0 1 1 1.42-1.42l1.41 1.42a1 1 0 0 1 0 1.41z" fill="currentColor"/>
        </svg>
        <svg v-else viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">
          <path d="M12.3 4.9c.4-.2.6-.7.5-1.1s-.6-.8-1.1-.8C6.8 3.1 3 7.1 3 12c0 5 4 9 9 9 3.8 0 7.1-2.4 8.4-5.9.2-.4 0-.9-.4-1.2-.4-.3-.9-.2-1.2.1-1 .9-2.3 1.4-3.7 1.4-3.1 0-5.7-2.5-5.7-5.7 0-1.9 1.1-3.8 2.9-4.8z" fill="currentColor"/>
        </svg>
      </button>

      <!-- Quick theme & color popover -->
      <el-popover placement="bottom-end" :width="284" trigger="click" popper-class="theme-popover">
        <template #reference>
          <button type="button" class="tool-btn" :title="t('theme.quickTitle')" :aria-label="t('theme.quickTitle')">
            <span class="palette-dot" :style="{ background: theme.effectiveAccent.value }"></span>
          </button>
        </template>
        <div class="tp">
          <div class="tp-head">
            <span class="tp-title">{{ t('theme.quickTitle') }}</span>
            <button type="button" class="tp-link" @click="router.push('/settings?tab=appearance')">{{ t('theme.moreSettings') }}</button>
          </div>
          <div class="seg">
            <button type="button" class="seg-btn" :class="{ on: theme.state.mode === 'light' }" @click="theme.setMode('light')">{{ t('theme.light') }}</button>
            <button type="button" class="seg-btn" :class="{ on: theme.state.mode === 'dark' }" @click="theme.setMode('dark')">{{ t('theme.dark') }}</button>
            <button type="button" class="seg-btn" :class="{ on: theme.state.mode === 'system' }" @click="theme.setMode('system')">{{ t('theme.system') }}</button>
          </div>
          <div class="tp-label">{{ t('theme.presets') }}</div>
          <div class="tp-presets">
            <button
              v-for="p in theme.presets"
              :key="p.id"
              type="button"
              class="tp-preset"
              :class="{ on: theme.state.preset === p.id }"
              @click="theme.setPreset(p.id)"
            >
              <span class="tp-dots">
                <i :style="{ background: p.preview[0] }"></i>
                <i :style="{ background: p.preview[1] }"></i>
                <i :style="{ background: p.preview[2] }"></i>
              </span>
              <span class="tp-pname">{{ t('theme.names.' + p.id) }}</span>
            </button>
          </div>
          <div class="tp-label">{{ t('theme.accent') }}</div>
          <div class="tp-swatches">
            <button
              type="button"
              class="sw-auto"
              :class="{ on: !theme.state.customAccent }"
              :title="t('theme.followPreset')"
              @click="theme.setCustomAccent('')"
            >A</button>
            <button
              v-for="s in theme.swatches"
              :key="s.id"
              type="button"
              class="sw-dot"
              :class="{ on: theme.state.customAccent.toLowerCase() === s.hex }"
              :style="{ background: s.hex }"
              @click="theme.setCustomAccent(s.hex)"
            ></button>
            <label class="sw-picker" :title="t('theme.customColor')">
              <input
                type="color"
                :value="theme.effectiveAccent.value"
                @input="theme.setCustomAccent($event.target.value)"
              />
              <span>+</span>
            </label>
          </div>
        </div>
      </el-popover>

      <el-dropdown trigger="click" @command="onLangCommand">
        <button type="button" class="tool-btn lang-btn" :title="t('lang.switchTitle')" :aria-label="t('lang.switchTitle')">
          <svg viewBox="0 0 24 24" width="15" height="15" aria-hidden="true">
            <path d="M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20zm7.93 9h-3.02a15.3 15.3 0 0 0-1.38-5.02A8.03 8.03 0 0 1 19.93 11zM12 4c.83 1.2 1.98 3.63 2.42 7H9.58C10.02 7.63 11.17 5.2 12 4zM8.47 5.98A15.3 15.3 0 0 0 7.09 11H4.07a8.03 8.03 0 0 1 4.4-5.02zM4.07 13h3.02a15.3 15.3 0 0 0 1.38 5.02A8.03 8.03 0 0 1 4.07 13zM12 20c-.83-1.2-1.98-3.63-2.42-7h4.84C13.98 16.37 12.83 18.8 12 20zm3.53-1.98A15.3 15.3 0 0 0 16.91 13h3.02a8.03 8.03 0 0 1-4.4 5.02z" fill="currentColor"/>
          </svg>
          <span class="lang-label">{{ currentLangShort }}</span>
        </button>
        <template #dropdown>
          <el-dropdown-menu class="lang-menu">
            <el-dropdown-item command="auto" :class="{ 'is-active-lang': localePref === 'auto' }">
              <span class="lang-opt-row">
                <span>{{ t('lang.auto') }}</span>
                <span class="lang-opt-meta">
                  <span class="lang-opt-sub">{{ systemLangLabel }}</span>
                  <span v-if="localePref === 'auto'" class="lang-check">✓</span>
                </span>
              </span>
            </el-dropdown-item>
            <el-dropdown-item
              v-for="(item, idx) in langs"
              :key="item.code"
              :command="item.code"
              :divided="idx === 0"
              :class="{ 'is-active-lang': localePref === item.code }"
            >
              <span class="lang-opt-row">
                <span>{{ item.label }}</span>
                <span v-if="localePref === item.code" class="lang-check">✓</span>
              </span>
            </el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>

      <el-dropdown trigger="click" @command="onCommand">
        <span class="user-btn">
          <span class="avatar">{{ (auth.user?.username || 'U')[0].toUpperCase() }}</span>
          <span class="name">{{ auth.user?.username }}</span>
        </span>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item command="appearance">{{ t('theme.title') }}</el-dropdown-item>
            <el-dropdown-item command="settings">{{ t('nav.settings') }}</el-dropdown-item>
            <el-dropdown-item command="logout" divided>{{ t('nav.logout') }}</el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
    </div>
  </header>
</template>

<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { useAuthStore } from '@/stores/auth'
import { SUPPORTED, localePref, setLocale, resolveSystemLocale } from '@/i18n'
import { useUpdatePrefs } from '@/composables/useUpdatePrefs'
import { useTheme } from '@/composables/useTheme'
import BrandLogo from '@/components/BrandLogo.vue'

const { t, locale } = useI18n()
const router = useRouter()
const route = useRoute()
const auth = useAuthStore()
const theme = useTheme()
const q = ref(typeof route.query.q === 'string' ? route.query.q : '')
const langs = SUPPORTED
const { hasVisibleUpdate, shouldAutoCheck, runUpdateCheck } = useUpdatePrefs()

const SHORT_LABELS = {
  'zh-CN': '简', 'zh-TW': '繁', en: 'EN', ja: 'JA', vi: 'VI',
  th: 'TH', id: 'ID', ms: 'MS', tl: 'TL', ru: 'RU', de: 'DE',
}

const currentLangShort = computed(() => {
  if (localePref.value === 'auto') return t('lang.autoShort')
  return SHORT_LABELS[localePref.value] || localePref.value
})

const systemLangLabel = computed(() => {
  void locale.value
  const sys = resolveSystemLocale()
  return SUPPORTED.find((l) => l.code === sys)?.label || sys
})

function onLangCommand(cmd) { setLocale(cmd) }

function maybeAutoCheckUpdates() {
  if (auth.isLoggedIn && auth.isAdmin && shouldAutoCheck()) {
    runUpdateCheck({ force: false, silent: true })
  }
}

onMounted(() => { maybeAutoCheckUpdates() })
watch(() => auth.isAdmin, (isAdmin) => { if (isAdmin) maybeAutoCheckUpdates() })
watch(() => route.query.q, (v) => { q.value = typeof v === 'string' ? v : '' })

function goSearch() {
  const term = q.value.trim()
  router.push({ path: '/', query: term ? { q: term } : {} })
}
function clearSearch() {
  q.value = ''
  if (route.query.q) router.push({ path: '/' })
}
function onCommand(cmd) {
  if (cmd === 'logout') { auth.logout(); router.push('/login') }
  if (cmd === 'settings') { router.push('/settings') }
  if (cmd === 'appearance') { router.push('/settings?tab=appearance') }
}
</script>

<style scoped>
.header {
  background: var(--glass-bg);
  backdrop-filter: saturate(180%) blur(20px);
  -webkit-backdrop-filter: saturate(180%) blur(20px);
  border-bottom: 1px solid var(--border);
  position: sticky;
  top: 0;
  z-index: 100;
  transition: background-color 0.25s ease, border-color 0.2s ease;
}
.header-inner {
  max-width: 1680px;
  margin: 0 auto;
  display: flex;
  align-items: center;
  padding: 0 16px;
  height: var(--header-h);
  gap: 10px;
}
.logo {
  display: inline-flex;
  align-items: center;
  white-space: nowrap;
  line-height: 1;
  flex-shrink: 0;
  text-decoration: none;
  color: inherit;
}
.logo:hover { opacity: 0.9; }

.search-wrap {
  display: flex;
  align-items: center;
  flex: 1;
  max-width: 380px;
  min-width: 0;
  height: 36px;
  padding: 0 12px;
  gap: 8px;
  border: 1px solid var(--border);
  border-radius: 999px;
  background: var(--bg-surface);
  transition: border-color 0.18s ease, box-shadow 0.18s ease, background-color 0.18s ease;
}
.search-wrap:focus-within {
  border-color: var(--accent);
  background: var(--bg-elevated);
  box-shadow: 0 0 0 3px var(--accent-soft);
}
.search-ico { color: var(--text-muted); flex-shrink: 0; }
.search-input {
  flex: 1;
  min-width: 0;
  border: 0;
  background: transparent;
  color: var(--text);
  font-size: 13px;
  outline: none;
}
.search-input::placeholder { color: var(--text-muted); }
.search-clear {
  border: 0;
  background: var(--border);
  color: var(--text-dim);
  width: 18px;
  height: 18px;
  border-radius: 50%;
  cursor: pointer;
  font-size: 13px;
  line-height: 1;
  display: flex;
  align-items: center;
  justify-content: center;
}
.search-clear:hover { background: var(--accent); color: var(--accent-fg); }

.nav {
  display: flex;
  gap: 4px;
  flex-shrink: 0;
  margin-left: auto;
}
.nav-item {
  padding: 7px 12px;
  border-radius: 999px;
  color: var(--text-dim);
  font-size: 13px;
  font-weight: 600;
  transition: color 0.15s ease, background-color 0.15s ease;
  white-space: nowrap;
}
.nav-item:hover { color: var(--text); background: var(--bg-hover); }
.nav-item.active { color: var(--accent); background: var(--accent-soft); }
.nav-console { position: relative; display: inline-flex; align-items: center; gap: 5px; }
.update-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--accent);
  box-shadow: 0 0 6px rgba(var(--accent-rgb), 0.7);
  flex-shrink: 0;
}

.tool-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  height: 34px;
  min-width: 34px;
  padding: 0 8px;
  border: 1px solid var(--border);
  border-radius: 999px;
  background: var(--bg-elevated);
  color: var(--text-dim);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  flex-shrink: 0;
  transition: color 0.15s ease, border-color 0.15s ease, background-color 0.15s ease, transform 0.14s ease;
}
.tool-btn:hover {
  color: var(--text);
  border-color: var(--accent);
  background: var(--bg-hover);
}
.tool-btn:active { transform: scale(0.94); }
.palette-dot {
  width: 15px;
  height: 15px;
  border-radius: 50%;
  box-shadow: 0 0 0 2px var(--bg-elevated), 0 0 0 3.5px var(--border-strong);
}

.lang-label { white-space: nowrap; }
.lang-menu { max-height: 70vh; overflow-y: auto; }
.lang-opt-row {
  display: flex; align-items: center; justify-content: space-between;
  gap: 16px; min-width: 170px;
}
.lang-opt-meta { display: inline-flex; align-items: center; gap: 8px; }
.lang-opt-sub { font-size: 12px; color: var(--text-muted); }
.lang-check { color: var(--accent); font-weight: 700; }
:deep(.is-active-lang) { color: var(--accent) !important; font-weight: 600; }

.user-btn {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 3px 10px 3px 3px;
  border-radius: 999px;
  border: 1px solid var(--border);
  background: var(--bg-elevated);
  cursor: pointer;
  color: var(--text);
  flex-shrink: 0;
  transition: border-color 0.15s ease, background-color 0.15s ease;
}
.user-btn:hover { border-color: var(--accent); background: var(--bg-hover); }
.avatar {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: var(--accent);
  color: var(--accent-fg);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: 800;
}
.name { font-size: 13px; font-weight: 600; max-width: 96px; overflow: hidden; text-overflow: ellipsis; }

/* Theme quick popover */
.tp { display: flex; flex-direction: column; gap: 10px; padding: 2px; }
.tp-head { display: flex; align-items: center; justify-content: space-between; }
.tp-title { font-size: 13px; font-weight: 700; color: var(--text); }
.tp-link {
  border: 0; background: transparent; color: var(--accent);
  font-size: 12px; font-weight: 600; cursor: pointer; padding: 2px 4px;
}
.tp-link:hover { text-decoration: underline; }
.seg {
  display: grid; grid-template-columns: repeat(3, 1fr);
  background: var(--bg-surface); padding: 3px; border-radius: 10px; gap: 2px;
}
.seg-btn {
  border: 0; background: transparent; color: var(--text-dim);
  padding: 6px 0; border-radius: 8px; font-size: 12px; font-weight: 600; cursor: pointer;
  transition: background-color 0.15s ease, color 0.15s ease, box-shadow 0.15s ease;
}
.seg-btn.on {
  background: var(--bg-card-solid);
  color: var(--text);
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.14);
}
.tp-label { font-size: 11px; font-weight: 600; color: var(--text-muted); margin-top: 2px; }
.tp-presets {
  display: grid; grid-template-columns: repeat(2, 1fr); gap: 6px;
}
.tp-preset {
  display: flex; align-items: center; gap: 7px;
  padding: 7px 9px; border-radius: 10px;
  border: 1px solid var(--border); background: var(--bg-elevated);
  color: var(--text); font-size: 12px; font-weight: 600; cursor: pointer;
  transition: border-color 0.15s ease, background-color 0.15s ease;
}
.tp-preset:hover { border-color: var(--accent); }
.tp-preset.on { border-color: var(--accent); background: var(--accent-soft); }
.tp-dots { display: inline-flex; gap: 2px; flex-shrink: 0; }
.tp-dots i {
  width: 9px; height: 9px; border-radius: 50%; display: block;
  border: 1px solid rgba(128, 128, 128, 0.28);
}
.tp-pname { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.tp-swatches { display: flex; flex-wrap: wrap; align-items: center; gap: 7px; }
.sw-auto {
  width: 22px; height: 22px; border-radius: 50%;
  border: 1.5px solid var(--border-strong); background: var(--bg-surface);
  color: var(--text-dim); font-size: 11px; font-weight: 700; cursor: pointer;
}
.sw-auto.on { border-color: var(--accent); color: var(--accent); box-shadow: 0 0 0 2px var(--accent-soft); }
.sw-dot {
  width: 22px; height: 22px; border-radius: 50%; border: 2px solid transparent; cursor: pointer;
  transition: transform 0.14s ease, box-shadow 0.14s ease;
}
.sw-dot:hover { transform: scale(1.12); }
.sw-dot.on { box-shadow: 0 0 0 2px var(--bg-card-solid), 0 0 0 4px var(--accent); }
.sw-picker {
  width: 22px; height: 22px; border-radius: 50%;
  border: 1.5px dashed var(--border-strong);
  display: inline-flex; align-items: center; justify-content: center;
  cursor: pointer; position: relative; overflow: hidden;
  font-size: 13px; font-weight: 700; color: var(--text-dim);
}
.sw-picker input { position: absolute; inset: 0; opacity: 0; cursor: pointer; }

@media (max-width: 820px) {
  .name { display: none; }
  .user-btn { padding: 3px; }
  .nav-item { padding: 6px 9px; font-size: 12px; }
  .search-wrap { max-width: none; }
}
@media (max-width: 560px) {
  .nav { display: none; }
  .lang-label { display: none; }
}
</style>
