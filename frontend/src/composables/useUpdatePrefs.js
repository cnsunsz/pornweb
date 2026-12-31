import { reactive, computed, watch } from 'vue'
import { checkForUpdates } from '@/api/settings'

/** Mirror Android SharedPreferences name `pw_updater` (AppUpdater.kt). */
const STORAGE_KEY = 'pw_updater'

const INTERVAL_OPTIONS = [4, 12, 24, 168]

const DEFAULTS = {
  autoCheck: true,
  intervalHours: 4,
  lastCheckedAt: 0,
  ignoredVersion: '',
}

function loadPrefs() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (!raw) return { ...DEFAULTS }
    const parsed = JSON.parse(raw)
    const interval = Number(parsed?.intervalHours)
    return {
      autoCheck: typeof parsed?.autoCheck === 'boolean' ? parsed.autoCheck : DEFAULTS.autoCheck,
      intervalHours: INTERVAL_OPTIONS.includes(interval) ? interval : DEFAULTS.intervalHours,
      lastCheckedAt: Number(parsed?.lastCheckedAt) > 0 ? Number(parsed.lastCheckedAt) : 0,
      ignoredVersion: typeof parsed?.ignoredVersion === 'string' ? parsed.ignoredVersion : '',
    }
  } catch {
    return { ...DEFAULTS }
  }
}

const prefs = reactive(loadPrefs())

watch(
  prefs,
  (v) => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({ ...v }))
    } catch {}
  },
  { deep: true }
)

const state = reactive({
  checking: false,
  result: null,
  error: null,
  currentVersion: '',
})

let inflight = null

export function shouldAutoCheck() {
  if (!prefs.autoCheck) return false
  const intervalMs = Math.max(1, Number(prefs.intervalHours) || 4) * 3600 * 1000
  return Date.now() - (Number(prefs.lastCheckedAt) || 0) >= intervalMs
}

export const hasVisibleUpdate = computed(() => {
  const res = state.result
  return Boolean(
    res &&
      res.status === 'available' &&
      res.has_update &&
      res.latest_version &&
      res.latest_version !== prefs.ignoredVersion
  )
})

export function setCurrentVersion(ver) {
  if (typeof ver === 'string' && ver.trim()) {
    state.currentVersion = ver.trim()
  }
}

export function ignoreUpdateVersion(version) {
  prefs.ignoredVersion = (version || '').trim()
}

export function clearIgnoredVersion() {
  prefs.ignoredVersion = ''
}

export async function runUpdateCheck({ force = false, silent = false } = {}) {
  if (inflight) return inflight
  if (!force && !shouldAutoCheck()) {
    return { ok: true, skipped: true, data: state.result }
  }
  state.checking = true
  if (!silent) state.error = null
  inflight = (async () => {
    try {
      const res = await checkForUpdates(force)
      const data = res?.data || null
      state.result = data
      state.error = null
      if (data?.current_version) {
        state.currentVersion = data.current_version
      }
      prefs.lastCheckedAt = Date.now()
      return { ok: true, skipped: false, data }
    } catch (e) {
      if (!silent) {
        state.error = e
      }
      return { ok: false, skipped: false, error: e }
    } finally {
      state.checking = false
      inflight = null
    }
  })()
  return inflight
}

export function useUpdatePrefs() {
  return {
    prefs,
    state,
    intervalOptions: INTERVAL_OPTIONS,
    hasVisibleUpdate,
    shouldAutoCheck,
    setCurrentVersion,
    ignoreUpdateVersion,
    clearIgnoredVersion,
    runUpdateCheck,
  }
}

export { DEFAULTS, INTERVAL_OPTIONS, STORAGE_KEY }
