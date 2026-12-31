import { ref } from 'vue'
import { createI18n } from 'vue-i18n'
import zhCN from './zh-CN'
import zhTW from './zh-TW'
import en from './en'
import ja from './ja'
import vi from './vi'
import th from './th'
import id from './id'
import ms from './ms'
import tl from './tl'
import ru from './ru'
import de from './de'

export const LANG_PREF_KEY = 'mv_lang'
export const SUPPORTED_CODES = ['zh-CN', 'zh-TW', 'en', 'ja', 'vi', 'th', 'id', 'ms', 'tl', 'ru', 'de']

const LOCALE_ALIASES = {
  in: 'id',
  fil: 'tl',
}

export const SUPPORTED = [
  { code: 'zh-CN', label: '简体中文' },
  { code: 'zh-TW', label: '繁體中文' },
  { code: 'en', label: 'English' },
  { code: 'ja', label: '日本語' },
  { code: 'vi', label: 'Tiếng Việt' },
  { code: 'th', label: 'ไทย' },
  { code: 'id', label: 'Bahasa Indonesia' },
  { code: 'ms', label: 'Bahasa Melayu' },
  { code: 'tl', label: 'Filipino' },
  { code: 'ru', label: 'Русский' },
  { code: 'de', label: 'Deutsch' },
]

function normalizeLocaleTag(raw) {
  const n = String(raw || '').trim().toLowerCase().replace(/_/g, '-')
  if (!n) return null
  if (n.startsWith('zh-tw') || n.startsWith('zh-hk') || n.startsWith('zh-mo') || n.includes('hant')) return 'zh-TW'
  if (n === 'zh' || n.startsWith('zh-')) return 'zh-CN'
  if (n === 'ja' || n.startsWith('ja-')) return 'ja'
  if (n === 'vi' || n.startsWith('vi-')) return 'vi'
  if (n === 'th' || n.startsWith('th-')) return 'th'
  if (n === 'id' || n.startsWith('id-') || n === 'in' || n.startsWith('in-')) return 'id'
  if (n === 'ms' || n.startsWith('ms-')) return 'ms'
  if (n === 'tl' || n.startsWith('tl-') || n === 'fil' || n.startsWith('fil-')) return 'tl'
  if (n === 'ru' || n.startsWith('ru-')) return 'ru'
  if (n === 'de' || n.startsWith('de-')) return 'de'
  if (n === 'en' || n.startsWith('en-')) return 'en'
  return null
}

function normalizePref(code) {
  if (!code) return null
  const trimmed = String(code).trim()
  const lower = trimmed.toLowerCase()
  if (lower === 'auto' || lower === 'system') return 'auto'
  const mapped = LOCALE_ALIASES[lower] || trimmed
  return SUPPORTED_CODES.includes(mapped) ? mapped : null
}

export function resolveSystemLocale() {
  if (typeof navigator === 'undefined') return 'en'
  const candidates = []
  if (navigator.language) candidates.push(navigator.language)
  if (Array.isArray(navigator.languages)) candidates.push(...navigator.languages)
  if (navigator.userLanguage) candidates.push(navigator.userLanguage)
  for (const tag of candidates) {
    const matched = normalizeLocaleTag(tag)
    if (matched) return matched
  }
  return 'en'
}

function readSavedPref() {
  try {
    const saved = localStorage.getItem(LANG_PREF_KEY)
    const normalized = normalizePref(saved)
    if (normalized) return normalized
  } catch {}
  return 'auto'
}

export const localePref = ref(readSavedPref())

export function detectLocale() {
  const pref = readSavedPref()
  return pref === 'auto' ? resolveSystemLocale() : pref
}

export const i18n = createI18n({
  legacy: false,
  locale: detectLocale(),
  fallbackLocale: 'en',
  messages: { 'zh-CN': zhCN, 'zh-TW': zhTW, en, ja, vi, th, id, ms, tl, ru, de },
})

export function setLocale(code) {
  const pref = normalizePref(code)
  if (!pref) return
  const effective = pref === 'auto' ? resolveSystemLocale() : pref
  localePref.value = pref
  i18n.global.locale.value = effective
  try {
    localStorage.setItem(LANG_PREF_KEY, pref)
  } catch {}
  if (typeof document !== 'undefined') {
    document.documentElement.lang = effective
  }
}

if (typeof window !== 'undefined' && typeof window.addEventListener === 'function') {
  window.addEventListener('languagechange', () => {
    if (localePref.value === 'auto') {
      const effective = resolveSystemLocale()
      i18n.global.locale.value = effective
      document.documentElement.lang = effective
    }
  })
}

export function apiError(e, t) {
  const d = e?.response?.data?.detail
  if (typeof d === 'string' && t) {
    const key = 'api.' + d
    const translated = t(key)
    if (translated && translated !== key) return translated
    return d
  }
  return t ? t('err.fail') : 'Error'
}
