<template>
  <div class="admin">
    <h2>{{ t('lib.title') }}</h2>

    <!-- Sticky compact progress strip while any library is scanning -->
    <div v-if="stickyScan" class="scan-sticky">
      <div class="scan-sticky-head">
        <span class="scan-sticky-title">{{ stickyScan.name || t('lib.scanning') }}</span>
        <span class="scan-sticky-pct" v-if="scanPercent(stickyScan.status) != null">{{ scanPercent(stickyScan.status) }}%</span>
      </div>
      <el-progress
        :percentage="scanPercent(stickyScan.status) ?? 0"
        :indeterminate="scanPercent(stickyScan.status) == null"
        :stroke-width="8"
        :show-text="false"
        striped
        striped-flow
        status="success"
      />
      <div class="scan-meta">
        <span v-if="phaseText(stickyScan.status)">{{ phaseText(stickyScan.status) }}</span>
        <span v-if="stickyScan.status.current" class="scan-current">{{ stickyScan.status.current }}</span>
        <span class="scan-counts">{{ formatCounts(stickyScan.status) }}</span>
      </div>
    </div>

    <el-card>
      <template #header><span class="ch">{{ t('lib.add') }}</span></template>
      <div class="add-form">
        <div class="path-picker-group">
          <el-input v-model="libPath" :placeholder="t('lib.pathPh')" size="large" clearable>
            <template #prepend>{{ t('lib.path') }}</template>
          </el-input>
          <el-button size="large" class="browse-trigger" @click="openBrowser">
            <svg viewBox="0 0 24 24" width="16" height="16" style="margin-right:5px" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/></svg>
            {{ t('browse.btn') }}
          </el-button>
        </div>
        <el-input v-model="libName" :placeholder="t('lib.namePh')" size="large" style="width:180px" />
        <el-select v-model="libType" size="large" style="width:100px">
          <el-option :label="t('home.movie')" value="movie" /><el-option :label="t('home.show')" value="tvshow" /><el-option :label="t('lib.mixed')" value="mixed" />
        </el-select>
        <el-button type="primary" size="large" :loading="scanning" :disabled="scanning" @click="doScan">{{ t('lib.scan') }}</el-button>
      </div>
      <el-alert v-if="scanResult && !isRunningStatus(scanResult)" :title="scanText" :type="scanAlertType" show-icon style="margin-top:12px" @close="scanResult=null" />
    </el-card>

    <el-card v-if="libs.length">
      <template #header><span class="ch">{{ t('lib.libraries') }}</span></template>
      <div class="lib-list">
        <div v-for="lib in libs" :key="lib.id || lib.path" class="lib-item" :class="{ scanning: isLibScanning(lib) }">
          <div class="lib-main">
            <div class="lib-info">
              <svg viewBox="0 0 24 24" width="20" height="20"><path d="M10 4H4c-1.1 0-2 .9-2 2v12c0 1.1.9 2 2 2h16c1.1 0 2-.9 2-2V8c0-1.1-.9-2-2-2h-8l-2-2z" fill="var(--accent)"/></svg>
              <div class="lib-text">
                <div class="lib-name">{{ lib.name }}</div>
                <div class="lib-path">{{ lib.path }} · {{ lib.count || 0 }} {{ t('lib.itemsShort') }}{{ isLibScanning(lib) ? ' · ' + t('lib.scanning') : '' }}</div>
              </div>
            </div>
            <div class="lib-acts">
              <el-tag :type="lib.type==='movie'?'primary':'warning'" size="small">{{ lib.type==='movie'?t('home.movie'):lib.type==='tvshow'?t('home.show'):t('lib.mixed') }}</el-tag>
              <el-button size="small" @click="renameLib(lib)" :disabled="isLibScanning(lib)">{{ t('lib.rename') }}</el-button>
              <el-button size="small" @click="rescan(lib)" :loading="!!lib._sc || isLibScanning(lib)" :disabled="isLibScanning(lib)">{{ t('lib.rescan') }}</el-button>
              <el-button size="small" type="danger" text @click="removeLib(lib)" :disabled="isLibScanning(lib)">{{ t('lib.remove') }}</el-button>
            </div>
          </div>

          <!-- Per-library Emby/Jellyfin-style scan progress -->
          <div v-if="statusFor(lib)" class="lib-scan">
            <div class="lib-scan-row">
              <span class="lib-scan-phase">{{ phaseText(statusFor(lib)) }}</span>
              <span v-if="scanPercent(statusFor(lib)) != null" class="lib-scan-pct">{{ scanPercent(statusFor(lib)) }}%</span>
            </div>
            <el-progress
              :percentage="scanPercent(statusFor(lib)) ?? (isRunningStatus(statusFor(lib)) ? 100 : 0)"
              :indeterminate="isRunningStatus(statusFor(lib)) && scanPercent(statusFor(lib)) == null"
              :stroke-width="10"
              :show-text="false"
              striped
              :striped-flow="isRunningStatus(statusFor(lib))"
              :status="statusFor(lib).status === 'error' ? 'exception' : (statusFor(lib).status === 'done' ? 'success' : undefined)"
            />
            <div class="scan-meta">
              <span v-if="statusFor(lib).current" class="scan-current">{{ statusFor(lib).current }}</span>
              <span class="scan-counts">{{ formatCounts(statusFor(lib)) }}</span>
            </div>
          </div>
        </div>
      </div>
    </el-card>

    <el-card>
      <template #header><span class="ch">{{ t('lib.list') }} <el-tag type="info" size="small" style="margin-left:8px">{{ t('lib.total', { n: store.total }) }}</el-tag></span></template>
      <el-table :data="store.items" stripe v-loading="store.loading" size="small">
        <el-table-column :label="t('lib.titleCol')" min-width="180" show-overflow-tooltip>
          <template #default="{row}">
            <div style="display:flex;align-items:center;gap:8px">
              <img v-if="row.id" :src="posterUrl(row.id)" style="width:28px;height:42px;object-fit:cover;border-radius:3px" @error="$event.target.style.display='none'" />
              <span>{{ row.title }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column :label="t('lib.type')" width="70">
          <template #default="{row}"><el-tag :type="row.category==='tvshow'?'warning':'primary'" size="small">{{ row.category==='tvshow'?t('home.show'):t('home.movie') }}</el-tag></template>
        </el-table-column>
        <el-table-column prop="year" :label="t('lib.year')" width="65" />
        <el-table-column :label="t('lib.rating')" width="60">
          <template #default="{row}"><span v-if="row.rating" style="color:var(--accent);font-weight:700">{{ row.rating.toFixed(1) }}</span><span v-else style="color:var(--text-muted)">-</span></template>
        </el-table-column>
        <el-table-column :label="t('lib.size')" width="80">
          <template #default="{row}">{{ fmtSize(row.file_size) }}</template>
        </el-table-column>
        <el-table-column :label="t('lib.filePath')" min-width="220" show-overflow-tooltip>
          <template #default="{row}">
            <span class="media-file-path" :title="row.file_path || ''">{{ row.file_path || '-' }}</span>
          </template>
        </el-table-column>
        <el-table-column :label="t('lib.actions')" width="60" fixed="right">
          <template #default="{row}"><el-button type="danger" size="small" text @click="del(row)">{{ t('lib.delete') }}</el-button></template>
        </el-table-column>
      </el-table>
      <div v-if="store.total>0" style="display:flex;justify-content:center;margin-top:16px">
        <el-pagination :current-page="pg" :page-size="store.pageSize" :total="store.total" layout="total,prev,pager,next" @current-change="p=>{pg=p;store.page=p;store.fetchList()}" background small />
      </div>
    </el-card>

    <!-- Server Directory Browser Dialog -->
    <el-dialog
      v-model="browseOpen"
      :title="t('browse.title')"
      width="620px"
      class="browse-dialog"
      :close-on-click-modal="true"
    >
      <div class="browse-wrap" v-loading="browseLoading">
        <div v-if="browseData.roots.length" class="browse-roots">
          <div class="browse-section-label">{{ t('browse.roots') }}</div>
          <div class="root-chips">
            <button
              v-for="r in browseData.roots"
              :key="r.path"
              type="button"
              class="root-chip"
              :class="{ on: browseData.path === r.path || (r.path !== '/' && browseData.path.startsWith(r.path + '/')) }"
              @click="loadBrowseDir(r.path)"
            >
              <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2"><ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M21 12c0 1.66-4 3-9 3s-9-1.34-9-3"/><path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"/></svg>
              <span>{{ r.label }}</span>
            </button>
          </div>
        </div>

        <div class="browse-bar">
          <el-button
            size="small"
            :disabled="!browseData.parent"
            @click="browseData.parent && loadBrowseDir(browseData.parent)"
          >
            ↑ {{ t('browse.up') }}
          </el-button>
          <div class="browse-path" :title="browseData.path">{{ browseData.path || '/' }}</div>
          <span v-if="browseData.video_count > 0" class="browse-vid-badge">
            {{ t('browse.videosHere', { n: browseData.video_count }) }}
          </span>
        </div>

        <div class="browse-list">
          <button
            v-for="d in browseData.dirs"
            :key="d.path"
            type="button"
            class="dir-row"
            @click="loadBrowseDir(d.path)"
          >
            <svg class="dir-ic" viewBox="0 0 24 24" width="18" height="18"><path d="M10 4H4c-1.1 0-2 .9-2 2v12c0 1.1.9 2 2 2h16c1.1 0 2-.9 2-2V8c0-1.1-.9-2-2-2h-8l-2-2z" fill="var(--accent)"/></svg>
            <span class="dir-name">{{ d.name }}</span>
            <svg class="dir-arrow" viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="9 18 15 12 9 6"/></svg>
          </button>
          <div v-if="!browseLoading && !browseData.dirs.length" class="browse-empty">
            {{ t('browse.empty') }}
          </div>
        </div>
      </div>
      <template #footer>
        <div class="browse-foot">
          <span class="browse-foot-path">{{ t('browse.current') }}: <code>{{ browseData.path }}</code></span>
          <div class="browse-foot-btns">
            <el-button @click="browseOpen = false">{{ t('browse.cancel') }}</el-button>
            <el-button type="primary" :disabled="!browseData.path" @click="confirmBrowseDir">
              {{ t('browse.selectCurrent') }}
            </el-button>
          </div>
        </div>
      </template>
    </el-dialog>
  </div>
</template>
<script setup>
import { ref, computed, reactive, onMounted } from 'vue'
import { useI18n } from 'vue-i18n'
import { useMediaStore } from '@/stores/media'
import { scanMedia, deleteMedia, getPosterUrl, getLibraries, createLibrary, deleteLibrary, scanLibrary, updateLibrary, getScanStatus, browseDirectories } from '@/api/media'
import { ElMessage, ElMessageBox } from 'element-plus'
const { t } = useI18n()
const store = useMediaStore()
const libs = ref([])
const libPath = ref(''); const libName = ref(''); const libType = ref('movie')
const scanning = ref(false); const scanResult = ref(null); const pg = ref(1)
const browseOpen = ref(false)
const browseLoading = ref(false)
const browseData = reactive({
  path: '',
  parent: null,
  roots: [],
  dirs: [],
  video_count: 0,
})

async function openBrowser() {
  browseOpen.value = true
  await loadBrowseDir(libPath.value.trim())
}

async function loadBrowseDir(targetPath = '') {
  browseLoading.value = true
  try {
    const res = await browseDirectories(targetPath)
    const d = res.data || {}
    browseData.path = d.path || ''
    browseData.parent = d.parent || null
    browseData.roots = d.roots || []
    browseData.dirs = d.dirs || []
    browseData.video_count = Number(d.video_count) || 0
  } catch (e) {
    // If typed path didn't exist, fall back to default root
    if (targetPath) {
      try {
        const res2 = await browseDirectories('')
        const d2 = res2.data || {}
        browseData.path = d2.path || ''
        browseData.parent = d2.parent || null
        browseData.roots = d2.roots || []
        browseData.dirs = d2.dirs || []
        browseData.video_count = Number(d2.video_count) || 0
        return
      } catch {}
    }
    ElMessage.error(e.response?.data?.detail || t('browse.loadFail'))
  } finally {
    browseLoading.value = false
  }
}

function confirmBrowseDir() {
  if (!browseData.path) return
  libPath.value = browseData.path
  if (!libName.value.trim()) {
    const parts = browseData.path.replace(/[\\/]+$/, '').split(/[\\/]/).filter(Boolean)
    if (parts.length) libName.value = parts[parts.length - 1]
  }
  browseOpen.value = false
}
/** @type {import('vue').Reactive<Record<string|number, object>>} */
const scanByLib = reactive({})
const polling = new Set()

const scanText = computed(() => {
  if (scanResult.value?.error) return scanResult.value.error
  if (scanResult.value?.message) return scanResult.value.message
  return t('lib.scanDone', { added: scanResult.value?.added||0, updated: scanResult.value?.updated||0, removed: scanResult.value?.removed||0 })
})
const scanAlertType = computed(() => {
  if (scanResult.value?.error || scanResult.value?.status === 'error') return 'error'
  if (scanResult.value?.status === 'running') return 'info'
  return 'success'
})

const stickyScan = computed(() => {
  for (const lib of libs.value || []) {
    const st = statusFor(lib)
    if (st && isRunningStatus(st)) return { name: lib.name, status: st }
  }
  for (const [id, st] of Object.entries(scanByLib)) {
    if (isRunningStatus(st)) {
      const lib = (libs.value || []).find(l => String(l.id) === String(id))
      return { name: lib?.name || t('lib.scanning'), status: st }
    }
  }
  return null
})

function posterUrl(id) { return getPosterUrl(id) }

function isRunningStatus(st) {
  return st && st.status === 'running'
}

function statusFor(lib) {
  if (!lib) return null
  const key = lib.id != null ? lib.id : lib.path
  return scanByLib[key] || null
}

function isLibScanning(lib) {
  if (lib?.scan_status === 'running') return true
  const st = statusFor(lib)
  return isRunningStatus(st) || !!lib?._sc
}


/** Human-readable phase / message for Emby-style progress UI. */
function phaseText(st) {
  if (!st) return ''
  if (st.message) return st.message
  const map = {
    discover: 'lib.phaseDiscover',
    metadata: 'lib.phaseMetadata',
    scrape: 'lib.phaseScrape',
    cleanup: 'lib.phaseCleanup',
    done: 'lib.phaseDone',
  }
  if (st.phase && map[st.phase]) return t(map[st.phase])
  return t('lib.scanning')
}

/** Determinate % from processed/found (or current numeric), else null → indeterminate. */
function scanPercent(st) {
  if (!st) return null
  if (st.status === 'done' || st.phase === 'done') return 100
  const found = Number(st.found) || 0
  const processed = Number(st.processed) || 0
  // Metadata phase: processed climbs 1..found — show determinate bar.
  if ((st.phase === 'metadata' || st.phase === 'scrape') && found > 0) {
    return Math.min(100, Math.round((processed / found) * 100))
  }
  // Discover: counts grow but we don't know total yet → indeterminate.
  if (st.phase === 'discover') return null
  if (found > 0) return Math.min(100, Math.round((processed / found) * 100))
  return null
}

function formatCounts(st) {
  if (!st) return ''
  const parts = []
  if (st.found != null) parts.push(t('lib.scanFound', { n: st.found }))
  if (st.processed != null) parts.push(t('lib.scanProcessed', { n: st.processed }))
  if (st.added != null) parts.push(t('lib.scanAdded', { n: st.added }))
  if (st.updated != null) parts.push(t('lib.scanUpdated', { n: st.updated }))
  if (st.removed != null) parts.push(t('lib.scanRemoved', { n: st.removed }))
  return parts.join(' · ')
}

async function loadLibs() {
  try {
    const res = await getLibraries()
    libs.value = res.data || []
  } catch (e) {
    console.error(e)
  }
}

async function migrateLocal() {
  const saved = JSON.parse(localStorage.getItem('mv_libraries') || '[]')
  if (!saved.length || libs.value.length) return
  for (const s of saved) {
    try {
      await createLibrary({ name: s.name || s.path, path: s.path, type: s.type || 'movie' })
    } catch {}
  }
  localStorage.removeItem('mv_libraries')
  await loadLibs()
}

function setScanStatus(libId, data) {
  if (libId == null) return
  scanByLib[libId] = data
  scanResult.value = data
}

async function pollScan(libId, after) {
  const key = libId != null ? libId : '_tmp'
  if (polling.has(key)) {
    if (after) after()
    return
  }
  polling.add(key)
  setScanStatus(key, { status: 'running', added: 0, updated: 0, removed: 0, found: 0, processed: 0, message: t('lib.scanning') })
  try {
    for (let i = 0; i < 3600; i++) {
      try {
        const res = libId ? await getScanStatus(libId) : null
        const data = res && res.data
        if (data) setScanStatus(key, data)
        await loadLibs()
        await store.fetchList()
        const st = data && data.status
        if (st === 'done' || st === 'error' || st === 'idle') {
          if (st === 'error') ElMessage.error((data && (data.error || data.message)) || t('lib.scanFail'))
          else if (st === 'done') ElMessage.success(t('lib.scanOk'))
          break
        }
      } catch {}
      await new Promise(r => setTimeout(r, 1500))
    }
  } finally {
    polling.delete(key)
    if (after) after()
  }
}

async function doScan() {
  if (!libPath.value.trim()) { ElMessage.warning(t('lib.pathReq')); return }
  if (!libName.value.trim()) { ElMessage.warning(t('lib.nameReq')); return }
  scanning.value = true; scanResult.value = null
  try {
    const created = await createLibrary({ name: libName.value.trim(), path: libPath.value.trim(), type: libType.value })
    libPath.value=''; libName.value=''
    await scanLibrary(created.data.id)
    await pollScan(created.data.id, () => { scanning.value = false })
  } catch(e) {
    const detail = e.response?.data?.detail
    if (typeof detail === 'string' && detail.includes('已添加')) {
      try {
        const r = await scanMedia(libPath.value.trim())
        const jobLib = r.data && r.data.library_id
        await pollScan(jobLib, () => { scanning.value = false })
      } catch (e2) {
        scanResult.value = { error: e2.response?.data?.detail || t('lib.scanFail') }
        scanning.value = false
      }
    } else {
      scanResult.value = { error: detail || t('lib.scanFail') }
      scanning.value = false
    }
  }
}
async function rescan(lib) {
  if (isLibScanning(lib)) return
  lib._sc = true
  try {
    if (lib.id) await scanLibrary(lib.id)
    else await scanMedia(lib.path)
    await pollScan(lib.id || lib.path, () => { lib._sc = false })
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || t('lib.scanFail'))
    lib._sc = false
  }
}
async function removeLib(lib) {
  await ElMessageBox.confirm(t('lib.confirmRemove', { name: lib.name }), t('lib.confirm'))
  try {
    if (lib.id) await deleteLibrary(lib.id)
    await Promise.all([loadLibs(), store.fetchList(), store.fetchGenres().catch(() => {})])
    ElMessage.success(t('lib.removed'))
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || t('lib.scanFail'))
  }
}
async function del(row) {
  try {
    await ElMessageBox.confirm(t('lib.confirmDel', { name: row.title }), t('lib.confirm'), { type: 'warning' })
    await deleteMedia(row.id)
    ElMessage.success(t('lib.deleted'))
    store.fetchList()
  } catch {}
}
async function renameLib(lib) {
  if (!lib.id) { ElMessage.warning(t('lib.needAdd')); return }
  try {
    const { value } = await ElMessageBox.prompt(t('lib.newName'), t('lib.rename'), { inputValue: lib.name, confirmButtonText: t('dash.save') })
    const name = (value || '').trim()
    if (!name) return
    await updateLibrary(lib.id, { name })
    ElMessage.success(t('lib.renamed'))
    await loadLibs()
  } catch {}
}
function fmtSize(b) {
  if (!b) return '-'
  const u = ['B', 'KB', 'MB', 'GB', 'TB']
  let i = 0, s = b
  while (s >= 1024 && i < u.length - 1) { s /= 1024; i++ }
  return s.toFixed(1) + ' ' + u[i]
}
onMounted(async () => {
  store.pageSize = 50
  await store.fetchList()
  await loadLibs()
  await migrateLocal()
  const run = (libs.value || []).find(l => l.scan_status === 'running')
  if (run) {
    scanning.value = true
    pollScan(run.id, () => { scanning.value = false })
  }
})
</script>
<style scoped>
.admin { display:flex; flex-direction:column; gap:20px; max-width:1100px; }
.admin h2 { font-size:22px; }
.ch { font-weight:600; }
.add-form { display:flex; gap:10px; flex-wrap:wrap; align-items:center; }
.path-picker-group { display:flex; gap:8px; flex:1; min-width:260px; align-items:center; }
.path-picker-group .el-input { flex:1; min-width:160px; }
.browse-trigger { flex-shrink:0; display:inline-flex; align-items:center; }
.lib-list { display:flex; flex-direction:column; gap:10px; }
.lib-item {
  display:flex; flex-direction:column; gap:10px;
  padding:14px 16px; background:var(--bg-elevated); border-radius:12px; border:1px solid var(--border);
}
.lib-item.scanning { border-color: rgba(var(--accent-rgb), 0.45); box-shadow: 0 0 0 1px rgba(var(--accent-rgb), 0.14); }
.lib-main { display:flex; align-items:center; justify-content:space-between; gap:12px; flex-wrap:wrap; }
.lib-info { display:flex; align-items:center; gap:12px; min-width:0; }
.lib-text { min-width:0; }
.lib-name { font-weight:600; font-size:14px; }
.lib-path { font-size:12px; color:var(--text-muted); margin-top:2px; word-break:break-all; }
.media-file-path { font-size:12px; color:var(--text-muted); font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace; }
.lib-acts { display:flex; align-items:center; gap:8px; flex-wrap:wrap; }
.lib-scan { padding-top:2px; }
.lib-scan-row { display:flex; justify-content:space-between; align-items:center; margin-bottom:6px; gap:8px; }
.lib-scan-phase { font-size:12px; color:var(--text-dim); overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.lib-scan-pct { font-size:12px; font-weight:600; color:var(--accent); font-variant-numeric:tabular-nums; }
.scan-meta {
  display:flex; flex-wrap:wrap; gap:8px 14px; margin-top:6px;
  font-size:11px; color:var(--text-muted);
}
.scan-current { max-width:100%; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.scan-counts { font-variant-numeric:tabular-nums; }

.scan-sticky {
  position: sticky; top: 0; z-index: 20;
  padding: 12px 14px; border-radius: 12px;
  background: var(--glass-bg); border: 1px solid rgba(var(--accent-rgb), 0.35);
  backdrop-filter: saturate(180%) blur(18px);
  -webkit-backdrop-filter: saturate(180%) blur(18px);
}
.scan-sticky-head { display:flex; justify-content:space-between; align-items:center; margin-bottom:8px; }
.scan-sticky-title { font-size:13px; font-weight:600; color:var(--accent); }
.scan-sticky-pct { font-size:13px; font-weight:700; color:var(--accent); font-variant-numeric:tabular-nums; }

/* Directory browser modal */
.browse-wrap { display:flex; flex-direction:column; gap:12px; min-height:240px; }
.browse-section-label { font-size:11.5px; font-weight:700; color:var(--text-muted); margin-bottom:6px; letter-spacing:0.03em; }
.root-chips { display:flex; flex-wrap:wrap; gap:6px; }
.root-chip {
  display:inline-flex; align-items:center; gap:5px;
  padding:5px 11px; border-radius:999px;
  border:1px solid var(--border); background:var(--bg-surface);
  color:var(--text-dim); font-size:12px; font-weight:600; cursor:pointer;
  transition: all 0.16s ease;
}
.root-chip:hover { border-color:var(--accent); color:var(--text); }
.root-chip.on { background:var(--accent-soft); border-color:var(--accent); color:var(--accent); }

.browse-bar {
  display:flex; align-items:center; gap:8px; flex-wrap:wrap;
  padding:8px 10px; border-radius:10px;
  background:var(--bg-surface); border:1px solid var(--border);
}
.browse-path {
  flex:1; min-width:140px;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size:12.5px; color:var(--text);
  overflow:hidden; text-overflow:ellipsis; white-space:nowrap;
}
.browse-vid-badge {
  font-size:11px; font-weight:700;
  padding:2px 9px; border-radius:999px;
  background:var(--accent-soft); color:var(--accent);
  white-space:nowrap;
}

.browse-list {
  max-height:300px; overflow-y:auto;
  border:1px solid var(--border); border-radius:12px;
  background:var(--bg-elevated);
  padding:4px;
}
.dir-row {
  display:flex; align-items:center; gap:10px;
  width:100%; padding:9px 12px; border:0; border-radius:9px;
  background:transparent; color:var(--text);
  cursor:pointer; text-align:left; font-size:13.5px; font-weight:500;
  transition: background 0.14s ease;
}
.dir-row:hover { background:var(--bg-hover); }
.dir-ic { flex-shrink:0; }
.dir-name { flex:1; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.dir-arrow { flex-shrink:0; color:var(--text-muted); }
.browse-empty {
  text-align:center; padding:36px 16px; font-size:13px; color:var(--text-muted);
}

.browse-foot {
  display:flex; align-items:center; justify-content:space-between; gap:10px; flex-wrap:wrap; width:100%;
}
.browse-foot-path {
  font-size:12px; color:var(--text-muted);
  max-width:300px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;
}
.browse-foot-path code {
  color:var(--text);
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
}
.browse-foot-btns { display:flex; gap:8px; margin-left:auto; }
</style>
