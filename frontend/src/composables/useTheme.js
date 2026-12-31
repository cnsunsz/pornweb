import { reactive, computed } from 'vue'

const STORAGE_KEY = 'mv_theme_prefs_v1'

export const THEME_PRESETS = [
  {
    id: 'classic',
    preview: ['#f5f5f7', '#1c1c1e', '#ff9500'],
    light: {
      bg: '#f2f2f7',
      bgElevated: '#ffffff',
      bgCard: 'rgba(255, 255, 255, 0.86)',
      bgCardSolid: '#ffffff',
      bgHover: 'rgba(0, 0, 0, 0.045)',
      bgSurface: '#e8e8ee',
      glassBg: 'rgba(255, 255, 255, 0.76)',
      border: 'rgba(60, 60, 67, 0.13)',
      borderStrong: 'rgba(60, 60, 67, 0.22)',
      text: '#1c1c1e',
      textDim: '#48484a',
      textMuted: '#8e8e93',
      accent: '#ff9500',
      shadow: '0 6px 24px rgba(0, 0, 0, 0.06)',
    },
    dark: {
      bg: '#0a0a0d',
      bgElevated: '#141418',
      bgCard: 'rgba(28, 28, 32, 0.82)',
      bgCardSolid: '#1c1c20',
      bgHover: 'rgba(255, 255, 255, 0.07)',
      bgSurface: '#242429',
      glassBg: 'rgba(20, 20, 24, 0.76)',
      border: 'rgba(255, 255, 255, 0.10)',
      borderStrong: 'rgba(255, 255, 255, 0.18)',
      text: '#f5f5f7',
      textDim: '#a1a1a6',
      textMuted: '#6e6e73',
      accent: '#ffa31a',
      shadow: '0 10px 32px rgba(0, 0, 0, 0.48)',
    },
  },
  {
    id: 'ocean',
    preview: ['#f0f5fc', '#0f172a', '#007aff'],
    light: {
      bg: '#f0f5fc',
      bgElevated: '#ffffff',
      bgCard: 'rgba(255, 255, 255, 0.88)',
      bgCardSolid: '#ffffff',
      bgHover: 'rgba(0, 122, 255, 0.06)',
      bgSurface: '#e4ecf7',
      glassBg: 'rgba(248, 251, 255, 0.80)',
      border: 'rgba(15, 23, 42, 0.11)',
      borderStrong: 'rgba(15, 23, 42, 0.20)',
      text: '#0f172a',
      textDim: '#475569',
      textMuted: '#7c8ea6',
      accent: '#007aff',
      shadow: '0 6px 24px rgba(15, 23, 42, 0.07)',
    },
    dark: {
      bg: '#0b1120',
      bgElevated: '#111a2e',
      bgCard: 'rgba(21, 32, 54, 0.84)',
      bgCardSolid: '#152036',
      bgHover: 'rgba(56, 152, 255, 0.10)',
      bgSurface: '#1c2b47',
      glassBg: 'rgba(14, 22, 39, 0.78)',
      border: 'rgba(148, 163, 184, 0.14)',
      borderStrong: 'rgba(148, 163, 184, 0.24)',
      text: '#f1f5f9',
      textDim: '#94a3b8',
      textMuted: '#64748b',
      accent: '#3898ff',
      shadow: '0 10px 32px rgba(0, 0, 0, 0.52)',
    },
  },
  {
    id: 'catppuccin',
    preview: ['#eff1f5', '#1e1e2e', '#8839ef'],
    light: {
      bg: '#eff1f5',
      bgElevated: '#ffffff',
      bgCard: 'rgba(255, 255, 255, 0.86)',
      bgCardSolid: '#ffffff',
      bgHover: 'rgba(136, 57, 239, 0.06)',
      bgSurface: '#e6e9ef',
      glassBg: 'rgba(239, 241, 245, 0.82)',
      border: 'rgba(76, 79, 105, 0.13)',
      borderStrong: 'rgba(76, 79, 105, 0.22)',
      text: '#4c4f69',
      textDim: '#6c6f85',
      textMuted: '#8c8fa1',
      accent: '#8839ef',
      shadow: '0 6px 24px rgba(76, 79, 105, 0.07)',
    },
    dark: {
      bg: '#181825',
      bgElevated: '#1e1e2e',
      bgCard: 'rgba(36, 39, 58, 0.85)',
      bgCardSolid: '#24273a',
      bgHover: 'rgba(203, 166, 247, 0.09)',
      bgSurface: '#313244',
      glassBg: 'rgba(24, 24, 37, 0.80)',
      border: 'rgba(205, 214, 244, 0.11)',
      borderStrong: 'rgba(205, 214, 244, 0.20)',
      text: '#cdd6f4',
      textDim: '#a6adc8',
      textMuted: '#7f849c',
      accent: '#cba6f7',
      shadow: '0 10px 32px rgba(10, 10, 20, 0.55)',
    },
  },
  {
    id: 'nord',
    preview: ['#eceff4', '#2e3440', '#88c0d0'],
    light: {
      bg: '#eceff4',
      bgElevated: '#f8fafc',
      bgCard: 'rgba(255, 255, 255, 0.86)',
      bgCardSolid: '#ffffff',
      bgHover: 'rgba(94, 129, 172, 0.07)',
      bgSurface: '#e5e9f0',
      glassBg: 'rgba(236, 239, 244, 0.82)',
      border: 'rgba(46, 52, 64, 0.12)',
      borderStrong: 'rgba(46, 52, 64, 0.22)',
      text: '#2e3440',
      textDim: '#4c566a',
      textMuted: '#7b88a1',
      accent: '#5e81ac',
      shadow: '0 6px 24px rgba(46, 52, 64, 0.07)',
    },
    dark: {
      bg: '#242933',
      bgElevated: '#2e3440',
      bgCard: 'rgba(59, 66, 82, 0.82)',
      bgCardSolid: '#3b4252',
      bgHover: 'rgba(136, 192, 208, 0.09)',
      bgSurface: '#434c5e',
      glassBg: 'rgba(40, 46, 57, 0.80)',
      border: 'rgba(236, 239, 244, 0.11)',
      borderStrong: 'rgba(236, 239, 244, 0.20)',
      text: '#eceff4',
      textDim: '#d8dee9',
      textMuted: '#9aa5b8',
      accent: '#88c0d0',
      shadow: '0 10px 32px rgba(15, 19, 26, 0.50)',
    },
  },
  {
    id: 'tokyonight',
    preview: ['#e9ecf4', '#1a1b26', '#7aa2f7'],
    light: {
      bg: '#e9ecf4',
      bgElevated: '#f7f8fc',
      bgCard: 'rgba(255, 255, 255, 0.88)',
      bgCardSolid: '#ffffff',
      bgHover: 'rgba(41, 89, 170, 0.06)',
      bgSurface: '#dfe4f0',
      glassBg: 'rgba(233, 236, 244, 0.82)',
      border: 'rgba(52, 59, 88, 0.13)',
      borderStrong: 'rgba(52, 59, 88, 0.22)',
      text: '#343b58',
      textDim: '#565a6e',
      textMuted: '#8990b3',
      accent: '#2959aa',
      shadow: '0 6px 24px rgba(52, 59, 88, 0.07)',
    },
    dark: {
      bg: '#16161e',
      bgElevated: '#1a1b26',
      bgCard: 'rgba(31, 35, 53, 0.84)',
      bgCardSolid: '#1f2335',
      bgHover: 'rgba(122, 162, 247, 0.10)',
      bgSurface: '#292e42',
      glassBg: 'rgba(22, 22, 30, 0.80)',
      border: 'rgba(169, 177, 214, 0.12)',
      borderStrong: 'rgba(169, 177, 214, 0.22)',
      text: '#c0caf5',
      textDim: '#a9b1d6',
      textMuted: '#68709a',
      accent: '#7aa2f7',
      shadow: '0 10px 32px rgba(8, 9, 16, 0.55)',
    },
  },
  {
    id: 'rosepine',
    preview: ['#faf4ed', '#191724', '#eb6f92'],
    light: {
      bg: '#faf4ed',
      bgElevated: '#fffaf3',
      bgCard: 'rgba(255, 250, 243, 0.88)',
      bgCardSolid: '#fffaf3',
      bgHover: 'rgba(180, 99, 122, 0.07)',
      bgSurface: '#f2e9e1',
      glassBg: 'rgba(250, 244, 237, 0.82)',
      border: 'rgba(87, 82, 121, 0.13)',
      borderStrong: 'rgba(87, 82, 121, 0.22)',
      text: '#575279',
      textDim: '#797593',
      textMuted: '#9893a5',
      accent: '#b4637a',
      shadow: '0 6px 24px rgba(87, 82, 121, 0.07)',
    },
    dark: {
      bg: '#191724',
      bgElevated: '#1f1d2e',
      bgCard: 'rgba(38, 35, 58, 0.84)',
      bgCardSolid: '#26233a',
      bgHover: 'rgba(235, 111, 146, 0.10)',
      bgSurface: '#312e48',
      glassBg: 'rgba(25, 23, 36, 0.80)',
      border: 'rgba(224, 222, 244, 0.11)',
      borderStrong: 'rgba(224, 222, 244, 0.20)',
      text: '#e0def4',
      textDim: '#908caa',
      textMuted: '#6e6a86',
      accent: '#eb6f92',
      shadow: '0 10px 32px rgba(10, 8, 18, 0.55)',
    },
  },
  {
    id: 'everforest',
    preview: ['#fdf6e3', '#232a2e', '#a7c080'],
    light: {
      bg: '#f8f2e0',
      bgElevated: '#fdf9ee',
      bgCard: 'rgba(255, 252, 244, 0.88)',
      bgCardSolid: '#fffcf4',
      bgHover: 'rgba(107, 142, 35, 0.07)',
      bgSurface: '#efe8d3',
      glassBg: 'rgba(248, 242, 224, 0.84)',
      border: 'rgba(92, 106, 114, 0.14)',
      borderStrong: 'rgba(92, 106, 114, 0.24)',
      text: '#47545b',
      textDim: '#647279',
      textMuted: '#8d9b94',
      accent: '#6b8e23',
      shadow: '0 6px 24px rgba(71, 84, 91, 0.07)',
    },
    dark: {
      bg: '#232a2e',
      bgElevated: '#2d353b',
      bgCard: 'rgba(52, 63, 68, 0.84)',
      bgCardSolid: '#343f44',
      bgHover: 'rgba(167, 192, 128, 0.10)',
      bgSurface: '#3d484d',
      glassBg: 'rgba(35, 42, 46, 0.82)',
      border: 'rgba(211, 198, 170, 0.12)',
      borderStrong: 'rgba(211, 198, 170, 0.22)',
      text: '#e4dac3',
      textDim: '#b8b09c',
      textMuted: '#859289',
      accent: '#a7c080',
      shadow: '0 10px 32px rgba(14, 18, 20, 0.50)',
    },
  },
  {
    id: 'sakura',
    preview: ['#fff5f8', '#1b1218', '#fb7185'],
    light: {
      bg: '#fff5f8',
      bgElevated: '#ffffff',
      bgCard: 'rgba(255, 255, 255, 0.88)',
      bgCardSolid: '#ffffff',
      bgHover: 'rgba(225, 29, 72, 0.06)',
      bgSurface: '#fbe8ef',
      glassBg: 'rgba(255, 245, 248, 0.82)',
      border: 'rgba(136, 19, 55, 0.11)',
      borderStrong: 'rgba(136, 19, 55, 0.20)',
      text: '#2d1620',
      textDim: '#6b4252',
      textMuted: '#9e7485',
      accent: '#e11d48',
      shadow: '0 6px 24px rgba(136, 19, 55, 0.07)',
    },
    dark: {
      bg: '#160f14',
      bgElevated: '#1f151c',
      bgCard: 'rgba(39, 27, 35, 0.85)',
      bgCardSolid: '#271b23',
      bgHover: 'rgba(251, 113, 133, 0.10)',
      bgSurface: '#34232e',
      glassBg: 'rgba(24, 16, 22, 0.80)',
      border: 'rgba(255, 228, 236, 0.11)',
      borderStrong: 'rgba(255, 228, 236, 0.20)',
      text: '#fdf2f5',
      textDim: '#caa5b3',
      textMuted: '#8d6978',
      accent: '#fb7185',
      shadow: '0 10px 32px rgba(10, 5, 8, 0.55)',
    },
  },
]

export const ACCENT_SWATCHES = [
  { id: 'amber', hex: '#ff9500' },
  { id: 'blue', hex: '#007aff' },
  { id: 'indigo', hex: '#5856d6' },
  { id: 'purple', hex: '#af52de' },
  { id: 'pink', hex: '#ff2d55' },
  { id: 'crimson', hex: '#ff3b30' },
  { id: 'teal', hex: '#00b4d8' },
  { id: 'emerald', hex: '#34c759' },
]

function hexToRgb(hex) {
  const clean = String(hex || '').trim().replace(/^#/, '')
  const full = clean.length === 3
    ? clean.split('').map((c) => c + c).join('')
    : clean
  if (!/^[0-9a-fA-F]{6}$/.test(full)) return null
  return {
    r: parseInt(full.slice(0, 2), 16),
    g: parseInt(full.slice(2, 4), 16),
    b: parseInt(full.slice(4, 6), 16),
  }
}

function rgbToHex({ r, g, b }) {
  const clamp = (n) => Math.max(0, Math.min(255, Math.round(n)))
  return '#' + [clamp(r), clamp(g), clamp(b)].map((v) => v.toString(16).padStart(2, '0')).join('')
}

function mixHex(hexA, hexB, ratio) {
  const a = hexToRgb(hexA)
  const b = hexToRgb(hexB)
  if (!a || !b) return hexA
  return rgbToHex({
    r: a.r * (1 - ratio) + b.r * ratio,
    g: a.g * (1 - ratio) + b.g * ratio,
    b: a.b * (1 - ratio) + b.b * ratio,
  })
}

function contrastForeground(hex) {
  const rgb = hexToRgb(hex)
  if (!rgb) return '#ffffff'
  const toLinear = (c) => {
    const s = c / 255
    return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4)
  }
  const lum = 0.2126 * toLinear(rgb.r) + 0.7152 * toLinear(rgb.g) + 0.0722 * toLinear(rgb.b)
  return lum > 0.42 ? '#111111' : '#ffffff'
}

function readSaved() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (raw) {
      const parsed = JSON.parse(raw)
      return {
        mode: ['light', 'dark', 'system'].includes(parsed.mode) ? parsed.mode : 'dark',
        preset: THEME_PRESETS.some((p) => p.id === parsed.preset) ? parsed.preset : 'classic',
        customAccent: hexToRgb(parsed.customAccent) ? parsed.customAccent : '',
      }
    }
  } catch {}
  return { mode: 'dark', preset: 'classic', customAccent: '' }
}

const state = reactive(readSaved())
let mediaQuery = null
let mqAttached = false

function systemPrefersDark() {
  if (typeof window === 'undefined' || !window.matchMedia) return true
  return window.matchMedia('(prefers-color-scheme: dark)').matches
}

export function resolveIsDark() {
  if (state.mode === 'light') return false
  if (state.mode === 'dark') return true
  return systemPrefersDark()
}

export function applyTheme() {
  if (typeof document === 'undefined') return
  const isDark = resolveIsDark()
  const presetObj = THEME_PRESETS.find((p) => p.id === state.preset) || THEME_PRESETS[0]
  const palette = isDark ? presetObj.dark : presetObj.light
  const accent = hexToRgb(state.customAccent) ? state.customAccent : palette.accent
  const rgb = hexToRgb(accent) || { r: 255, g: 149, b: 0 }
  const accentHover = isDark ? mixHex(accent, '#ffffff', 0.14) : mixHex(accent, '#000000', 0.10)
  const accentPressed = isDark ? mixHex(accent, '#000000', 0.12) : mixHex(accent, '#000000', 0.18)
  const accentFg = contrastForeground(accent)
  const mixTarget = isDark ? palette.bgElevated : '#ffffff'

  const root = document.documentElement
  root.classList.toggle('dark', isDark)
  root.setAttribute('data-mode', isDark ? 'dark' : 'light')
  root.setAttribute('data-theme', presetObj.id)
  root.style.colorScheme = isDark ? 'dark' : 'light'

  const vars = {
    '--bg': palette.bg,
    '--bg-elevated': palette.bgElevated,
    '--bg-card': palette.bgCard,
    '--bg-card-solid': palette.bgCardSolid,
    '--bg-hover': palette.bgHover,
    '--bg-surface': palette.bgSurface,
    '--glass-bg': palette.glassBg,
    '--border': palette.border,
    '--border-strong': palette.borderStrong,
    '--text': palette.text,
    '--text-dim': palette.textDim,
    '--text-muted': palette.textMuted,
    '--shadow-card': palette.shadow,
    '--accent': accent,
    '--accent-hover': accentHover,
    '--accent-pressed': accentPressed,
    '--accent-fg': accentFg,
    '--accent-rgb': `${rgb.r}, ${rgb.g}, ${rgb.b}`,
    '--accent-soft': `rgba(${rgb.r}, ${rgb.g}, ${rgb.b}, ${isDark ? 0.18 : 0.13})`,
    '--accent-ring': `rgba(${rgb.r}, ${rgb.g}, ${rgb.b}, ${isDark ? 0.35 : 0.28})`,
    // Element Plus semantic tokens
    '--el-color-primary': accent,
    '--el-color-primary-light-3': mixHex(accent, mixTarget, 0.30),
    '--el-color-primary-light-5': mixHex(accent, mixTarget, 0.50),
    '--el-color-primary-light-7': mixHex(accent, mixTarget, 0.70),
    '--el-color-primary-light-8': mixHex(accent, mixTarget, 0.80),
    '--el-color-primary-light-9': mixHex(accent, mixTarget, 0.90),
    '--el-color-primary-dark-2': accentPressed,
    '--el-bg-color': palette.bgCardSolid,
    '--el-bg-color-page': palette.bg,
    '--el-bg-color-overlay': palette.bgCardSolid,
    '--el-fill-color-blank': palette.bgCardSolid,
    '--el-fill-color-light': palette.bgSurface,
    '--el-text-color-primary': palette.text,
    '--el-text-color-regular': palette.textDim,
    '--el-text-color-secondary': palette.textMuted,
    '--el-border-color': palette.border,
    '--el-border-color-light': palette.border,
    '--el-border-color-lighter': palette.border,
  }

  for (const [k, v] of Object.entries(vars)) {
    root.style.setProperty(k, v)
  }

  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify({
      mode: state.mode,
      preset: state.preset,
      customAccent: state.customAccent,
    }))
  } catch {}
}

export function initTheme() {
  applyTheme()
  if (!mqAttached && typeof window !== 'undefined' && window.matchMedia) {
    mqAttached = true
    mediaQuery = window.matchMedia('(prefers-color-scheme: dark)')
    const onChange = () => {
      if (state.mode === 'system') applyTheme()
    }
    if (mediaQuery.addEventListener) mediaQuery.addEventListener('change', onChange)
    else if (mediaQuery.addListener) mediaQuery.addListener(onChange)
  }
}

export function useTheme() {
  const isDark = computed(() => resolveIsDark())
  const effectiveAccent = computed(() => {
    const presetObj = THEME_PRESETS.find((p) => p.id === state.preset) || THEME_PRESETS[0]
    const palette = resolveIsDark() ? presetObj.dark : presetObj.light
    return hexToRgb(state.customAccent) ? state.customAccent : palette.accent
  })

  function setMode(mode) {
    if (!['light', 'dark', 'system'].includes(mode)) return
    state.mode = mode
    applyTheme()
  }

  function toggleLightDark() {
    state.mode = resolveIsDark() ? 'light' : 'dark'
    applyTheme()
  }

  function setPreset(id) {
    if (!THEME_PRESETS.some((p) => p.id === id)) return
    state.preset = id
    applyTheme()
  }

  function setCustomAccent(hex) {
    const clean = String(hex || '').trim()
    state.customAccent = hexToRgb(clean) ? clean : ''
    applyTheme()
  }

  function resetTheme() {
    state.mode = 'dark'
    state.preset = 'classic'
    state.customAccent = ''
    applyTheme()
  }

  return {
    state,
    isDark,
    effectiveAccent,
    presets: THEME_PRESETS,
    swatches: ACCENT_SWATCHES,
    setMode,
    toggleLightDark,
    setPreset,
    setCustomAccent,
    resetTheme,
  }
}
