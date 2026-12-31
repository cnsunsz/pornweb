<template>
  <div class="dash">
    <aside class="side">
      <div class="side-title">{{ t('dash.title') }}</div>
      <button class="side-item" :class="{on: tab==='server'}" v-if="auth.isAdmin" @click="tab='server'">{{ t('dash.server') }}</button>
      <button class="side-item" :class="{on: tab==='users'}" v-if="auth.isAdmin" @click="tab='users'">{{ t('dash.users') }}</button>
      <button class="side-item" :class="{on: tab==='invite'}" v-if="auth.isAdmin" @click="tab='invite'">{{ t('dash.invite') }}</button>
      <button class="side-item" :class="{on: tab==='libraries'}" v-if="auth.isAdmin" @click="tab='libraries'">{{ t('dash.libraries') }}</button>
      <div class="side-title">{{ t('dash.account') }}</div>
      <button class="side-item" :class="{on: tab==='appearance'}" @click="tab='appearance'">{{ t('theme.title') }}</button>
      <button class="side-item" :class="{on: tab==='playback'}" @click="tab='playback'">{{ t('playback.title') }}</button>
      <button class="side-item" :class="{on: tab==='account'}" @click="tab='account'">{{ t('dash.myAccount') }}</button>
    </aside>

    <section class="pane">
      <div v-if="tab==='server' && auth.isAdmin">
        <h2>{{ t('dash.server') }}</h2>
        <p class="hint">{{ t('dash.serverHint') }}</p>
        <el-card>
          <template #header><span class="ch">{{ t('dash.network') }}</span></template>
          <el-form label-width="140px" style="max-width:560px">
            <el-form-item :label="t('dash.httpPort')">
              <el-input-number v-model="form.http_port" :min="1" :max="65535" :step="1" controls-position="right" />
              <span class="note">{{ t('dash.httpPortHint') }}</span>
            </el-form-item>
            <el-form-item :label="t('dash.bind')">
              <el-select v-model="form.bind_host" style="width:220px">
                <el-option :label="t('dash.bindLocal')" value="127.0.0.1" />
                <el-option :label="t('dash.bindLan')" value="0.0.0.0" />
              </el-select>
              <span class="note">{{ t('dash.bindHint') }}</span>
            </el-form-item>
            <el-form-item :label="t('dash.publicPort')">
              <el-input-number v-model="form.public_port" :min="1" :max="65535" controls-position="right" />
              <span class="note">{{ t('dash.publicHint') }}</span>
            </el-form-item>
            <el-form-item>
              <el-button type="primary" :loading="saving" @click="saveServer">{{ t('dash.save') }}</el-button>
            </el-form-item>
          </el-form>
        </el-card>
        <el-card style="margin-top:16px">
          <template #header><span class="ch">{{ t('dash.paths') }}</span></template>
          <el-form label-width="140px" style="max-width:720px">
            <el-form-item :label="t('dash.mediaRoot')">
              <el-input v-model="form.media_root" :placeholder="t('dash.mediaRootPh')" />
            </el-form-item>
            <el-form-item :label="t('dash.envFile')">
              <span class="mono">{{ form.env_file }}</span>
            </el-form-item>
            <el-form-item>
              <el-button type="primary" :loading="saving" @click="saveServer">{{ t('dash.save') }}</el-button>
            </el-form-item>
          </el-form>
        </el-card>

        <el-card style="margin-top:16px">
          <template #header><span class="ch">{{ t('dash.autoScan') }}</span></template>
          <p class="sub-hint">{{ t('dash.autoScanHint') }}</p>
          <el-form label-width="140px" style="max-width:560px">
            <el-form-item :label="t('dash.autoScanEnabled')">
              <el-switch v-model="form.auto_scan_enabled" />
              <span class="note">{{ t('dash.autoScanEnabledHint') }}</span>
            </el-form-item>
            <el-form-item :label="t('dash.autoScanInterval')">
              <el-input-number v-model="form.auto_scan_interval_minutes" :min="1" :max="1440" :step="5" controls-position="right" />
              <span class="note">{{ t('dash.autoScanIntervalHint') }}</span>
            </el-form-item>
            <el-form-item>
              <el-button type="primary" :loading="saving" @click="saveServer">{{ t('dash.save') }}</el-button>
            </el-form-item>
          </el-form>
        </el-card>


        <el-card style="margin-top:16px">
          <template #header><span class="ch">{{ t('dash.payment') }}</span></template>
          <p class="sub-hint">{{ t('dash.paymentHint') }}</p>
          <el-form label-width="140px" style="max-width:720px">
            <el-form-item :label="t('dash.usdtEnabled')">
              <el-switch v-model="form.usdt_pay_enabled" />
              <span class="note">{{ t('dash.usdtEnabledHint') }}</span>
            </el-form-item>
            <el-form-item :label="t('dash.usdtServer')">
              <el-input
                v-model="form.usdt_pay_server"
                :placeholder="t('dash.usdtServerPh')"
                :disabled="!form.usdt_pay_enabled"
              />
              <span class="note block">{{ t('dash.usdtServerHint') }}</span>
            </el-form-item>
            <el-form-item>
              <el-button type="primary" :loading="saving" @click="saveServer">{{ t('dash.save') }}</el-button>
            </el-form-item>
          </el-form>
        </el-card>

        <!-- Emby / Jellyfin-style metadata settings (admin-only; already gated by tab) -->
        <el-card style="margin-top:16px" class="meta-card">
          <template #header><span class="ch">{{ t('dash.metadata') }}</span></template>
          <p class="sub-hint">{{ t('dash.metadataHint') }}</p>

          <div class="switch-list meta-top">
            <div class="switch-row" @click="form.scraper_prefer_local = !form.scraper_prefer_local">
              <div class="switch-copy">
                <span class="switch-label">{{ t('dash.preferLocal') }}</span>
                <span class="switch-desc">{{ t('dash.preferLocalHint') }}</span>
              </div>
              <el-switch v-model="form.scraper_prefer_local" @click.stop />
            </div>
            <div class="switch-row" @click="form.scraper_internet_enabled = !form.scraper_internet_enabled">
              <div class="switch-copy">
                <span class="switch-label">{{ t('dash.internetProviders') }}</span>
                <span class="switch-desc">{{ t('dash.internetProvidersHint') }}</span>
              </div>
              <el-switch v-model="form.scraper_internet_enabled" @click.stop />
            </div>
            <div class="switch-row static">
              <div class="switch-copy">
                <span class="switch-label">{{ t('dash.metaLanguage') }}</span>
                <span class="switch-desc">{{ t('dash.metaLanguageHint') }}</span>
              </div>
              <el-select v-model="form.scraper_metadata_language" style="width:160px" @click.stop>
                <el-option label="简体中文 (zh-CN)" value="zh-CN" />
                <el-option label="繁體中文 (zh-TW)" value="zh-TW" />
                <el-option label="English (en-US)" value="en-US" />
                <el-option label="日本語 (ja-JP)" value="ja-JP" />
                <el-option label="한국어 (ko-KR)" value="ko-KR" />
              </el-select>
            </div>
            <div class="switch-row" @click="form.scraper_save_artwork = !form.scraper_save_artwork">
              <div class="switch-copy">
                <span class="switch-label">{{ t('dash.saveArtwork') }}</span>
                <span class="switch-desc">{{ t('dash.saveArtworkHint') }}</span>
              </div>
              <el-switch v-model="form.scraper_save_artwork" @click.stop />
            </div>
          </div>

          <div class="provider-block" :class="{ dim: !form.scraper_internet_enabled }">
            <div class="provider-title">{{ t('dash.providersTitle') }}</div>
            <p class="provider-note">{{ t('dash.providersNote') }}</p>

            <div class="provider-row">
              <div class="provider-main" @click="expandTmdb = !expandTmdb">
                <div class="provider-info">
                  <span class="provider-name">TMDB</span>
                  <span class="provider-desc">{{ t('dash.scraperTmdbHint') }}</span>
                </div>
                <el-switch v-model="form.scraper_tmdb_enabled" :disabled="!form.scraper_internet_enabled" @click.stop />
              </div>
              <div v-show="expandTmdb || form.scraper_tmdb_enabled" class="provider-detail">
                <label class="detail-label">{{ t('dash.tmdbApiKey') }}</label>
                <el-input
                  v-model="form.tmdb_api_key"
                  type="password"
                  show-password
                  :placeholder="t('dash.tmdbApiKeyPh')"
                  :disabled="!form.scraper_internet_enabled"
                />
              </div>
            </div>

            <div class="provider-row">
              <div class="provider-main">
                <div class="provider-info">
                  <span class="provider-name">{{ t('dash.scraperDoubanName') }}</span>
                  <span class="provider-desc">{{ t('dash.scraperDoubanHint') }}</span>
                </div>
                <el-switch v-model="form.scraper_douban_enabled" :disabled="!form.scraper_internet_enabled" />
              </div>
            </div>

            <div class="provider-row">
              <div class="provider-main">
                <div class="provider-info">
                  <span class="provider-name">JavDB</span>
                  <span class="provider-desc">{{ t('dash.scraperJavdbHint') }}</span>
                </div>
                <el-switch v-model="form.scraper_javdb_enabled" :disabled="!form.scraper_internet_enabled" />
              </div>
            </div>
          </div>

          <el-collapse class="adv-collapse">
            <el-collapse-item :title="t('dash.metaAdvanced')" name="adv">
              <el-form label-width="140px" style="max-width:560px">
                <el-form-item :label="t('dash.scraperOrder')">
                  <el-input v-model="form.scraper_order" :placeholder="t('dash.scraperOrderPh')" />
                  <span class="note block">{{ t('dash.scraperOrderHint') }}</span>
                </el-form-item>
                <el-form-item :label="t('dash.scraperProxy')">
                  <el-input v-model="form.scraper_proxy" :placeholder="t('dash.scraperProxyPh')" />
                </el-form-item>
                <el-form-item :label="t('dash.scraperTimeout')">
                  <el-input-number v-model="form.scraper_timeout_seconds" :min="2" :max="30" :step="1" controls-position="right" />
                  <span class="note">{{ t('dash.scraperTimeoutHint') }}</span>
                </el-form-item>
                <el-form-item :label="t('dash.actorPhotoScrape')">
                  <el-button type="primary" plain :loading="actorPhotoScraping" @click="scrapeActorPhotosNow">{{ t('dash.actorPhotoScrapeBtn') }}</el-button>
                  <span class="note block">{{ t('dash.actorPhotoScrapeHint') }}</span>
                </el-form-item>
                <el-form-item :label="t('dash.doubanCookie')">
                  <el-input v-model="form.scraper_douban_cookie" type="textarea" :rows="2" :placeholder="t('dash.cookiePh')" />
                </el-form-item>
                <el-form-item :label="t('dash.javdbCookie')">
                  <el-input v-model="form.scraper_javdb_cookie" type="textarea" :rows="2" :placeholder="t('dash.cookiePh')" />
                </el-form-item>
              </el-form>
            </el-collapse-item>
          </el-collapse>

          <div style="margin-top:14px">
            <el-button type="primary" :loading="saving" @click="saveServer">{{ t('dash.save') }}</el-button>
          </div>
        </el-card>

        <!-- Update options card (admin-only; aligned with Android AppUpdater) -->
        <el-card id="update-card" style="margin-top:16px" class="update-card">
          <template #header>
            <div class="update-header">
              <span class="ch">{{ t('update.title') }}</span>
              <div class="update-badges">
                <el-tag v-if="displayCurrentVersion" size="small" type="info">v{{ displayCurrentVersion }}</el-tag>
                <el-tag size="small" :type="updateStatusTagType">{{ updateStatusLabel }}</el-tag>
                <el-tag v-if="updateState.result?.cached" size="small" effect="plain" type="info">{{ t('update.cached') }}</el-tag>
              </div>
            </div>
          </template>
          <p class="sub-hint">{{ t('update.hint') }}</p>

          <div class="switch-list update-switches">
            <div class="switch-row" @click="updatePrefs.autoCheck = !updatePrefs.autoCheck">
              <div class="switch-copy">
                <span class="switch-label">{{ t('update.autoCheck') }}</span>
                <span class="switch-desc">{{ t('update.autoCheckHint') }}</span>
              </div>
              <el-switch v-model="updatePrefs.autoCheck" @click.stop />
            </div>
            <div class="switch-row static">
              <div class="switch-copy">
                <span class="switch-label">{{ t('update.interval') }}</span>
                <span class="switch-desc">{{ t('update.intervalHint') }}</span>
              </div>
              <el-select v-model="updatePrefs.intervalHours" :disabled="!updatePrefs.autoCheck" style="width:190px" @click.stop>
                <el-option v-for="opt in intervalOptions" :key="opt.value" :label="opt.label" :value="opt.value" />
              </el-select>
            </div>
          </div>

          <div class="update-meta-row">
            <span class="update-meta-text">{{ t('update.lastChecked') }}：{{ lastCheckedLabel }}</span>
            <span v-if="updateState.result?.published_at" class="update-meta-text">
              {{ t('update.publishedAt', { time: formatDateTime(updateState.result.published_at) }) }}
            </span>
          </div>

          <div class="update-actions">
            <el-button type="primary" :loading="updateState.checking" @click="onCheckUpdates(true)">
              {{ updateState.checking ? t('update.checking') : t('update.checkNow') }}
            </el-button>
            <a
              class="el-button el-button--default update-link-btn"
              :href="safeReleaseUrl"
              target="_blank"
              rel="noopener noreferrer"
            >
              {{ updateState.result?.latest_version ? t('update.openRelease') : t('update.openReleases') }}
            </a>
            <el-button
              v-if="canIgnoreCurrentUpdate"
              text
              @click="onIgnoreUpdate"
            >
              {{ t('update.ignoreVersion') }}
            </el-button>
          </div>

          <el-alert
            v-if="updateState.error"
            type="warning"
            :closable="false"
            show-icon
            style="margin-top:14px"
            :title="updateErrorMessage"
          />

          <el-alert
            v-else-if="updateState.result?.status === 'no_release'"
            type="info"
            :closable="false"
            show-icon
            style="margin-top:14px"
            :title="t('update.noReleaseHint')"
          />

          <div v-else-if="updateState.result && updateState.result.latest_version" class="update-release-box" :class="{ 'has-new': updateState.result.status === 'available' }">
            <div class="release-head">
              <div class="release-ver-wrap">
                <template v-if="updateState.result.status === 'available'">
                  <span class="release-ver">v{{ displayCurrentVersion || updateState.result.current_version }} → v{{ updateState.result.latest_version }}</span>
                </template>
                <template v-else>
                  <span class="release-ver">v{{ updateState.result.latest_version }}</span>
                </template>
                <el-tag v-if="updateState.result.prerelease" size="small" type="warning">{{ t('update.prerelease') }}</el-tag>
              </div>
              <span v-if="isCurrentUpdateIgnored" class="ignored-note">
                {{ t('update.ignoredHint', { version: updateState.result.latest_version }) }}
              </span>
            </div>
            <div class="changelog-label">{{ t('update.changelogTitle') }}</div>
            <pre class="changelog-box">{{ updateState.result.release_notes || t('update.noChangelog') }}</pre>
          </div>

          <el-collapse class="adv-collapse">
            <el-collapse-item :title="t('update.upgradeTitle')" name="upgrade">
              <p class="upgrade-intro">{{ t('update.upgradeIntro') }}</p>
              <ol class="upgrade-steps">
                <li>{{ t('update.upgradeStep1') }}</li>
                <li>{{ t('update.upgradeStep2') }}</li>
                <li>{{ t('update.upgradeStep3') }}</li>
                <li>{{ t('update.upgradeStep4') }}</li>
              </ol>
            </el-collapse-item>
          </el-collapse>
        </el-card>

        <el-alert v-if="restartHint" :title="t('dash.restartAlert')" type="warning" show-icon style="margin-top:16px" />
      </div>

      <div v-if="tab==='users' && auth.isAdmin">
        <UserManagement />
      </div>

      <div v-if="tab==='invite' && auth.isAdmin">
        <InviteCodes />
      </div>

      <div v-if="tab==='libraries' && auth.isAdmin">
        <Admin />
      </div>

      <!-- Appearance & Theme settings (all users) -->
      <div v-if="tab==='appearance'" class="appearance-pane">
        <h2>{{ t('theme.title') }}</h2>
        <p class="hint">{{ t('theme.hint') }}</p>

        <el-card>
          <template #header><span class="ch">{{ t('theme.mode') }}</span></template>
          <div class="mode-seg" role="tablist">
            <button
              type="button"
              class="mode-seg-btn"
              :class="{ on: themeState.mode === 'light' }"
              @click="setMode('light')"
            >
              <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41"/></svg>
              <span>{{ t('theme.light') }}</span>
            </button>
            <button
              type="button"
              class="mode-seg-btn"
              :class="{ on: themeState.mode === 'dark' }"
              @click="setMode('dark')"
            >
              <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>
              <span>{{ t('theme.dark') }}</span>
            </button>
            <button
              type="button"
              class="mode-seg-btn"
              :class="{ on: themeState.mode === 'system' }"
              @click="setMode('system')"
            >
              <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/></svg>
              <span>{{ t('theme.system') }}</span>
            </button>
          </div>
        </el-card>

        <el-card style="margin-top:16px">
          <template #header><span class="ch">{{ t('theme.presets') }}</span></template>
          <p class="sub-hint">{{ t('theme.presetHint') }}</p>
          <div class="preset-grid">
            <button
              v-for="p in themePresets"
              :key="p.id"
              type="button"
              class="preset-card"
              :class="{ on: themeState.preset === p.id }"
              @click="setPreset(p.id)"
            >
              <div
                class="preset-swatch-bar"
                :style="{
                  background: isDark ? p.dark.bg : p.light.bg,
                  borderColor: isDark ? p.dark.border : p.light.border,
                }"
              >
                <span class="swatch-surface" :style="{ background: isDark ? p.dark.bgCardSolid : p.light.bgCardSolid }"></span>
                <span class="swatch-accent" :style="{ background: isDark ? p.dark.accent : p.light.accent }"></span>
              </div>
              <div class="preset-card-foot">
                <span class="preset-card-name">{{ t('theme.names.' + p.id) }}</span>
                <span class="preset-dots">
                  <i v-for="(c, idx) in p.preview" :key="idx" :style="{ background: c }"></i>
                </span>
              </div>
              <span v-if="themeState.preset === p.id" class="preset-check" aria-hidden="true">✓</span>
            </button>
          </div>
        </el-card>

        <el-card style="margin-top:16px">
          <template #header><span class="ch">{{ t('theme.accent') }}</span></template>
          <p class="sub-hint">{{ t('theme.accentHint') }}</p>
          <div class="accent-controls">
            <button
              type="button"
              class="chip"
              :class="{ on: !themeState.customAccent }"
              @click="setCustomAccent('')"
            >{{ t('theme.followPreset') }}</button>
            <div class="swatch-row">
              <button
                v-for="sw in accentSwatches"
                :key="sw.id"
                type="button"
                class="swatch-dot"
                :class="{ on: themeState.customAccent?.toLowerCase() === sw.hex.toLowerCase() }"
                :style="{ background: sw.hex }"
                :title="sw.hex"
                @click="setCustomAccent(sw.hex)"
              ></button>
              <label class="color-picker-btn" :title="t('theme.customColor')">
                <input
                  type="color"
                  :value="effectiveAccent"
                  @input="setCustomAccent($event.target.value)"
                />
                <span class="color-picker-swatch" :style="{ background: effectiveAccent }"></span>
                <span class="color-picker-label">{{ t('theme.customColor') }}</span>
                <code class="color-hex">{{ effectiveAccent.toUpperCase() }}</code>
              </label>
            </div>
          </div>

          <div class="preview-strip">
            <div class="preview-label">{{ t('theme.previewTitle') }}</div>
            <div class="preview-row">
              <el-button type="primary" size="small">{{ t('theme.previewBtn') }}</el-button>
              <span class="preview-pill">{{ t('theme.previewTag') }}</span>
              <el-button size="small" plain @click="resetTheme">{{ t('theme.reset') }}</el-button>
            </div>
          </div>
        </el-card>
      </div>

      <!-- Playback settings: chip + switch layout mirroring Android PlaybackSettingsScreen -->
      <div v-if="tab==='playback'">
        <h2>{{ t('playback.title') }}</h2>
        <p class="hint">{{ t('playback.hint') }}</p>

        <el-card>
          <template #header><span class="ch">{{ t('playback.defaultSpeed') }}</span></template>
          <div class="chip-row">
            <button
              v-for="s in speedOptions"
              :key="'ds'+s"
              type="button"
              class="chip"
              :class="{ on: prefs.defaultSpeed === s }"
              @click="prefs.defaultSpeed = s"
            >{{ s === 1 ? '1.0x' : s + 'x' }}</button>
          </div>
        </el-card>

        <el-card style="margin-top:16px">
          <template #header><span class="ch">{{ t('playback.longPressSpeed') }}</span></template>
          <p class="sub-hint">{{ t('playback.longPressHint') }}</p>
          <div class="chip-row">
            <button
              v-for="s in longPressOptions"
              :key="'lp'+s"
              type="button"
              class="chip"
              :class="{ on: prefs.longPressSpeed === s }"
              @click="prefs.longPressSpeed = s"
            >{{ s }}x</button>
          </div>
        </el-card>

        <el-card style="margin-top:16px">
          <template #header><span class="ch">{{ t('playback.skipSeconds') }}</span></template>
          <p class="sub-hint">{{ t('playback.skipHint') }}</p>
          <div class="chip-row">
            <button
              v-for="s in skipOptions"
              :key="'sk'+s"
              type="button"
              class="chip"
              :class="{ on: prefs.skipSeconds === s }"
              @click="prefs.skipSeconds = s"
            >{{ s }}s</button>
          </div>
        </el-card>

        <el-card style="margin-top:16px">
          <template #header><span class="ch">{{ t('playback.swipeSeek') }}</span></template>
          <p class="sub-hint">{{ t('playback.swipeHint') }}</p>
          <div class="chip-row">
            <button
              v-for="s in swipeOptions"
              :key="'sw'+s"
              type="button"
              class="chip"
              :class="{ on: prefs.swipeSeekSeconds === s }"
              @click="prefs.swipeSeekSeconds = s"
            >{{ s }}s</button>
          </div>
        </el-card>

        <el-card style="margin-top:16px">
          <template #header><span class="ch">{{ t('playback.switches') }}</span></template>
          <div class="switch-list">
            <div class="switch-row" @click="prefs.doubleTapSeek = !prefs.doubleTapSeek">
              <span>{{ t('playback.doubleTap') }}</span>
              <el-switch v-model="prefs.doubleTapSeek" @click.stop />
            </div>
            <div class="switch-row" @click="prefs.leftLongPressRewind = !prefs.leftLongPressRewind">
              <span>{{ t('playback.leftRewind') }}</span>
              <el-switch v-model="prefs.leftLongPressRewind" @click.stop />
            </div>
            <div class="switch-row" @click="prefs.autoFullscreen = !prefs.autoFullscreen">
              <span>{{ t('playback.autoFullscreen') }}</span>
              <el-switch v-model="prefs.autoFullscreen" @click.stop />
            </div>
            <div class="switch-row" @click="prefs.resumeOnOpen = !prefs.resumeOnOpen">
              <span>{{ t('playback.resumeOnOpen') }}</span>
              <el-switch v-model="prefs.resumeOnOpen" @click.stop />
            </div>
          </div>
        </el-card>

        <p class="foot-hint">{{ t('playback.footHint') }}</p>
      </div>

      <div v-if="tab==='account'">
        <h2>{{ t('dash.myAccount') }}</h2>
        <el-card>
          <template #header><span class="ch">{{ t('dash.profile') }}</span></template>
          <el-descriptions :column="1" border>
            <el-descriptions-item :label="t('auth.username')">{{ auth.user?.username }}</el-descriptions-item>
            <el-descriptions-item :label="t('auth.email')">{{ auth.user?.email }}</el-descriptions-item>
            <el-descriptions-item :label="t('dash.role')"><el-tag :type="auth.isAdmin?'danger':'info'" size="small">{{ auth.isAdmin ? t('dash.admin') : t('dash.user') }}</el-tag></el-descriptions-item>
            <el-descriptions-item :label="t('access.memberStatus')">
              <el-tag :type="memberStatusTag" size="small">{{ memberStatusLabel }}</el-tag>
            </el-descriptions-item>
            <el-descriptions-item :label="t('access.expiresAt')">{{ memberExpiresLabel }}</el-descriptions-item>
            <el-descriptions-item :label="t('access.daysLeft')">{{ memberDaysLabel }}</el-descriptions-item>
          </el-descriptions>
          <div v-if="showAccountRenew" class="account-renew" style="margin-top:14px">
            <el-alert :type="accountRenewAlertType" :closable="false" show-icon>
              <template #title>{{ accountRenewTitle }}</template>
              <div style="margin-top:8px">
                <p style="margin:0 0 10px;font-size:13px;color:var(--text-dim,#666)">{{ accountRenewMsg }}</p>
                <div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center">
                  <el-input
                    v-model="renewCode"
                    :placeholder="t('access.codePh')"
                    clearable
                    style="max-width:280px;flex:1;min-width:180px"
                    @keyup.enter="submitRenew"
                  />
                  <el-button type="primary" :loading="renewBusy" @click="submitRenew">{{ t('access.renewBtn') }}</el-button>
                </div>
              </div>
            </el-alert>
          </div>
          <div v-else-if="auth.isLoggedIn && auth.isAdmin" class="account-renew" style="margin-top:14px">
            <el-alert type="info" :closable="false" show-icon :title="t('access.adminNoRenew')" />
          </div>
        </el-card>
        <el-card style="margin-top:16px">
          <template #header><span class="ch">{{ t('dash.language') }}</span></template>
          <p class="hint">{{ t('dash.languageHint') }}</p>
          <el-select :model-value="localePref" style="width:260px" @change="onLang">
            <el-option :label="autoLangLabel" value="auto" />
            <el-option v-for="l in langs" :key="l.code" :label="l.label" :value="l.code" />
          </el-select>
          <p v-if="localePref === 'auto'" class="lang-detected">
            {{ t('lang.autoDetected', { lang: currentEffectiveLangLabel }) }}
          </p>
        </el-card>
        <el-card style="margin-top:16px">
          <template #header><span class="ch">{{ t('dash.changePw') }}</span></template>
          <el-form :model="pw" :rules="pwRules" ref="pwRef" label-width="80px" style="max-width:360px">
            <el-form-item :label="t('dash.oldPw')" prop="old_password"><el-input v-model="pw.old_password" type="password" show-password /></el-form-item>
            <el-form-item :label="t('dash.newPw')" prop="new_password"><el-input v-model="pw.new_password" type="password" show-password /></el-form-item>
            <el-form-item>
              <el-button type="primary" :loading="pwBusy" @click="changePw">{{ t('dash.save') }}</el-button>
            </el-form-item>
          </el-form>
        </el-card>

        <el-card v-if="auth.isLoggedIn && !auth.isAdmin" class="danger-zone" style="margin-top:16px">
          <template #header><span class="ch" style="color:#f56c6c">{{ t('dash.deleteAccount') }}</span></template>
          <p class="hint" style="color:#f56c6c;margin-top:0">{{ t('dash.deleteAccountHint') }}</p>
          <el-form :model="delForm" style="max-width:360px" @submit.prevent>
            <el-form-item :label="t('dash.deleteAccountPw')">
              <el-input v-model="delForm.password" type="password" show-password :placeholder="t('dash.deleteAccountPwPh')" autocomplete="current-password" />
            </el-form-item>
            <el-form-item>
              <el-button type="danger" :loading="delBusy" @click="confirmDeleteAccount">{{ t('dash.deleteAccountBtn') }}</el-button>
            </el-form-item>
          </el-form>
        </el-card>
      </div>
    </section>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { useAuthStore } from '@/stores/auth'
import { scrapeActorPhotos } from '@/api/actors'
import { getServerSettings, updateServerSettings } from '@/api/settings'
import { changePassword } from '@/api/users'
import { deleteAccount } from '@/api/auth'
import { ElMessage, ElMessageBox } from 'element-plus'
import { setLocale, SUPPORTED, localePref, resolveSystemLocale, apiError } from '@/i18n'
import { usePlayerPrefs } from '@/composables/usePlayerPrefs'
import { useUpdatePrefs } from '@/composables/useUpdatePrefs'
import { useTheme } from '@/composables/useTheme'
import Admin from '@/views/Admin.vue'
import UserManagement from '@/views/UserManagement.vue'
import InviteCodes from '@/views/InviteCodes.vue'

const { t, locale } = useI18n()
const langs = SUPPORTED
const auth = useAuthStore()
const route = useRoute()
const router = useRouter()
const prefs = usePlayerPrefs()
const {
  state: themeState,
  isDark,
  effectiveAccent,
  presets: themePresets,
  swatches: accentSwatches,
  setMode,
  setPreset,
  setCustomAccent,
  resetTheme,
} = useTheme()
const {
  prefs: updatePrefs,
  state: updateState,
  intervalOptions: rawIntervalOptions,
  shouldAutoCheck,
  setCurrentVersion,
  ignoreUpdateVersion,
  runUpdateCheck,
} = useUpdatePrefs()

const RELEASES_FALLBACK_URL = 'https://github.com/cnsunsz/pornweb/releases'

const currentEffectiveLangLabel = computed(() => {
  void locale.value
  const sys = resolveSystemLocale()
  return SUPPORTED.find((l) => l.code === sys)?.label || sys
})
const autoLangLabel = computed(() => t('lang.autoOption', { lang: currentEffectiveLangLabel.value }))

const intervalOptions = computed(() =>
  rawIntervalOptions.map((h) => ({
    value: h,
    label: t(`update.interval${h}h`),
  }))
)

const displayCurrentVersion = computed(() => updateState.currentVersion || form.app_version || '')

const updateStatusLabel = computed(() => {
  if (updateState.checking) return t('update.statusChecking')
  if (updateState.error) return t('update.statusError')
  const status = updateState.result?.status
  if (status === 'available') return t('update.statusAvailable')
  if (status === 'up_to_date') return t('update.statusUpToDate')
  if (status === 'no_release') return t('update.statusNoRelease')
  return t('update.statusUnchecked')
})

const updateStatusTagType = computed(() => {
  if (updateState.checking) return 'info'
  if (updateState.error) return 'danger'
  const status = updateState.result?.status
  if (status === 'available') return 'warning'
  if (status === 'up_to_date') return 'success'
  return 'info'
})

const updateErrorMessage = computed(() => {
  if (!updateState.error) return ''
  const msg = apiError(updateState.error, t)
  return msg === t('err.fail') ? t('update.toastCheckFail') : msg
})

const safeReleaseUrl = computed(() => {
  const candidate = updateState.result?.html_url || updateState.result?.releases_url || ''
  if (typeof candidate === 'string' && candidate.startsWith('https://github.com/')) {
    return candidate
  }
  return RELEASES_FALLBACK_URL
})

const isCurrentUpdateIgnored = computed(() =>
  Boolean(
    updateState.result?.status === 'available' &&
      updateState.result?.latest_version &&
      updateState.result.latest_version === updatePrefs.ignoredVersion
  )
)

const canIgnoreCurrentUpdate = computed(() =>
  Boolean(
    updateState.result?.status === 'available' &&
      updateState.result?.latest_version &&
      !isCurrentUpdateIgnored.value
  )
)

function formatDateTime(val) {
  if (!val) return ''
  try {
    const dt = new Date(val)
    if (Number.isNaN(dt.getTime())) return String(val)
    return dt.toLocaleString(locale.value || undefined)
  } catch {
    return String(val)
  }
}

const lastCheckedLabel = computed(() => {
  if (!updatePrefs.lastCheckedAt) return t('update.neverChecked')
  return formatDateTime(updatePrefs.lastCheckedAt)
})

async function onCheckUpdates(force = true) {
  const res = await runUpdateCheck({ force, silent: false })
  if (!res || res.skipped) return
  if (!res.ok) {
    ElMessage.error(updateErrorMessage.value || t('update.toastCheckFail'))
    return
  }
  const data = res.data
  if (!data) return
  if (data.status === 'available') {
    ElMessage.success(t('update.toastAvailable', { version: data.latest_version }))
  } else if (data.status === 'up_to_date') {
    ElMessage.success(t('update.toastUpToDate', { version: data.current_version || displayCurrentVersion.value }))
  } else if (data.status === 'no_release') {
    ElMessage.info(t('update.toastNoRelease'))
  }
}

function onIgnoreUpdate() {
  const ver = updateState.result?.latest_version
  if (!ver) return
  ignoreUpdateVersion(ver)
  ElMessage.info(t('update.toastIgnored', { version: ver }))
}
const tab = ref('account')
const renewCode = ref('')
const renewBusy = ref(false)

const memberStatusLabel = computed(() => {
  if (auth.isAdmin) return t('access.statusAdmin')
  if (!auth.accessActive || auth.accessDaysLeft === 0) return t('access.statusExpired')
  if (auth.accessDaysLeft === null) return t('access.statusPermanent')
  return t('access.statusActive')
})
const memberStatusTag = computed(() => {
  if (auth.isAdmin) return 'success'
  if (!auth.accessActive || auth.accessDaysLeft === 0) return 'danger'
  return 'success'
})
const memberExpiresLabel = computed(() => {
  if (auth.isAdmin || !auth.accessExpiresAt) return t('access.permanent')
  try {
    return new Date(auth.accessExpiresAt).toLocaleString()
  } catch {
    return String(auth.accessExpiresAt)
  }
})
const memberDaysLabel = computed(() => {
  if (auth.isAdmin) return t('access.adminUnlimited')
  if (auth.accessDaysLeft === null) return t('access.permanent')
  if (auth.accessDaysLeft === 0 || !auth.accessActive) return t('access.expired')
  return t('access.daysLeftN', { n: auth.accessDaysLeft })
})
const showAccountRenew = computed(() => auth.isLoggedIn && !auth.isAdmin)
const accountRenewAlertType = computed(() => (!auth.accessActive || auth.accessDaysLeft === 0) ? 'warning' : 'info')
const accountRenewTitle = computed(() => (!auth.accessActive || auth.accessDaysLeft === 0) ? t('access.expiredTitle') : t('access.renewTitle'))
const accountRenewMsg = computed(() => (!auth.accessActive || auth.accessDaysLeft === 0) ? t('access.expiredMsg') : t('access.renewMsg'))

async function submitRenew() {
  const c = (renewCode.value || '').trim()
  if (!c) {
    ElMessage.warning(t('access.codeRequired'))
    return
  }
  renewBusy.value = true
  try {
    const data = await auth.activate(c)
    ElMessage.success(data?.message || t('access.renewOk'))
    renewCode.value = ''
    await auth.fetchMe()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || t('access.renewFail'))
  } finally {
    renewBusy.value = false
  }
}

const actorPhotoScraping = ref(false)
const saving = ref(false)
const restartHint = ref(false)
const form = reactive({
  app_name: 'PornWeb',
  http_port: 8099,
  bind_host: '127.0.0.1',
  public_port: 80,
  media_root: '',
  auto_scan_enabled: true,
  auto_scan_interval_minutes: 15,
  scraper_prefer_local: true,
  scraper_internet_enabled: true,
  scraper_metadata_language: 'zh-CN',
  scraper_save_artwork: false,
  scraper_douban_enabled: false,
  scraper_tmdb_enabled: false,
  scraper_javdb_enabled: false,
  tmdb_api_key: '',
  scraper_order: 'nfo,tmdb,douban,javdb',
  scraper_douban_cookie: '',
  scraper_javdb_cookie: '',
  scraper_proxy: '',
  scraper_timeout_seconds: 8,
  usdt_pay_enabled: true,
  usdt_pay_server: '',
  app_version: '',
  env_file: ''
})
const expandTmdb = ref(false)

const speedOptions = [0.75, 1.0, 1.25, 1.5, 2.0]
const longPressOptions = [2, 3, 4]
const skipOptions = [5, 10, 15, 30]
const swipeOptions = [60, 90, 120, 180]

const pwRef = ref()
const pwBusy = ref(false)
const delForm = reactive({ password: '' })
const delBusy = ref(false)

const pw = reactive({ old_password: '', new_password: '' })
const pwRules = computed(() => ({
  old_password: [{ required: true, message: t('dash.oldPwReq') }],
  new_password: [{ required: true, message: t('auth.passRequired') }, { min: 6, message: t('auth.passMin') }]
}))

function onLang(code) { setLocale(code) }

function applyTab(q) {
  const key = Array.isArray(q) ? q[0] : q
  const allowed = auth.isAdmin
    ? ['server', 'users', 'invite', 'libraries', 'appearance', 'playback', 'account']
    : ['appearance', 'playback', 'account']
  tab.value = allowed.includes(key) ? key : (auth.isAdmin ? 'server' : 'account')
}

watch(() => route.query.tab, (q) => applyTab(q), { immediate: true })
watch(tab, (v) => {
  if (route.query.tab !== v) router.replace({ path: '/settings', query: { tab: v } })
})

watch(tab, async (v) => {
  if (v === 'account' && auth.isLoggedIn) {
    try { await auth.fetchMe() } catch (e) { console.error(e) }
  }
  if (v === 'server' && auth.isAdmin && shouldAutoCheck()) {
    runUpdateCheck({ force: false, silent: true })
  }
})

onMounted(async () => {
  if (auth.isLoggedIn) {
    try { await auth.fetchMe() } catch (e) { console.error(e) }
  }
  if (auth.isAdmin) {
    try {
      const res = await getServerSettings()
      Object.assign(form, res.data)
      if (res.data?.app_version) setCurrentVersion(res.data.app_version)
    } catch (e) {
      console.error(e)
    }
    if (tab.value === 'server' && shouldAutoCheck()) {
      runUpdateCheck({ force: false, silent: true })
    }
  }
})

async function saveServer() {
  saving.value = true
  try {
    const res = await updateServerSettings({
      http_port: form.http_port,
      bind_host: form.bind_host,
      public_port: form.public_port,
      media_root: form.media_root,
      app_name: form.app_name,
      auto_scan_enabled: form.auto_scan_enabled,
      auto_scan_interval_minutes: form.auto_scan_interval_minutes,
      scraper_prefer_local: form.scraper_prefer_local,
      scraper_internet_enabled: form.scraper_internet_enabled,
      scraper_metadata_language: form.scraper_metadata_language,
      scraper_save_artwork: form.scraper_save_artwork,
      scraper_douban_enabled: form.scraper_douban_enabled,
      scraper_tmdb_enabled: form.scraper_tmdb_enabled,
      scraper_javdb_enabled: form.scraper_javdb_enabled,
      tmdb_api_key: form.tmdb_api_key,
      scraper_order: form.scraper_order,
      scraper_douban_cookie: form.scraper_douban_cookie,
      scraper_javdb_cookie: form.scraper_javdb_cookie,
      scraper_proxy: form.scraper_proxy,
      scraper_timeout_seconds: form.scraper_timeout_seconds,
      usdt_pay_enabled: form.usdt_pay_enabled,
      usdt_pay_server: form.usdt_pay_server
    })
    Object.assign(form, res.data)
    restartHint.value = !!res.data.restart_required
    ElMessage.success(res.data.restart_required ? t('dash.savedRestart') : t('dash.saved'))
  } catch (e) {
    ElMessage.error(apiError(e, t))
  } finally { saving.value = false }
}

async function changePw() {
  try { await pwRef.value.validate() } catch { return }
  pwBusy.value = true
  try {
    await changePassword({ old_password: pw.old_password, new_password: pw.new_password })
    ElMessage.success(t('dash.pwOk'))
    pw.old_password = ''
    pw.new_password = ''
  } catch (e) {
    ElMessage.error(apiError(e, t))
  } finally { pwBusy.value = false }
}

async function confirmDeleteAccount() {
  if (!delForm.password) {
    ElMessage.warning(t('dash.deleteAccountPwReq'))
    return
  }
  try {
    await ElMessageBox.confirm(
      t('dash.deleteAccountConfirm'),
      t('dash.deleteAccount'),
      { type: 'warning', confirmButtonText: t('dash.deleteAccountBtn'), cancelButtonText: t('users.cancel'), confirmButtonClass: 'el-button--danger' }
    )
  } catch {
    return
  }
  delBusy.value = true
  try {
    await deleteAccount(delForm.password)
    ElMessage.success(t('dash.deleteAccountOk'))
    auth.logout()
    router.push('/login')
  } catch (e) {
    ElMessage.error(apiError(e, t))
  } finally {
    delBusy.value = false
  }
}

</script>

<style scoped>
.dash { display:flex; gap:0; min-height:calc(100vh - 56px); }
.side {
  width: 224px; flex-shrink:0;
  background: var(--bg-elevated);
  border-right:1px solid var(--border);
  padding: 20px 10px;
}
.side-title { font-size:11px; letter-spacing:.08em; color:var(--text-muted); padding:14px 12px 6px; text-transform:uppercase; font-weight:700; }
.side-item {
  display:block; width:100%; text-align:left; background:transparent; border:0; color:var(--text-dim);
  padding:10px 12px; border-radius:10px; cursor:pointer; font-size:14px; font-weight:500;
  transition: background 0.16s ease, color 0.16s ease;
  margin-bottom: 2px;
}
.side-item:hover { background:var(--bg-hover); color:var(--text); }
.side-item.on { background: var(--accent-soft); color: var(--accent); font-weight:700; }
.pane { flex:1; padding: 24px 28px; overflow:auto; max-width: 1120px; }
.pane h2 { font-size:22px; font-weight:800; margin-bottom:8px; letter-spacing:-0.01em; }
.hint { color:var(--text-dim); font-size:13px; margin-bottom:16px; }
.sub-hint { color:var(--text-muted); font-size:12px; margin: -4px 0 12px; }
.foot-hint { color:var(--text-muted); font-size:12px; margin-top:16px; line-height:1.6; }
.ch { font-weight:700; }
.note { margin-left:12px; color:var(--text-muted); font-size:12px; }
.mono { font-family: ui-monospace, Consolas, monospace; font-size:12px; color:var(--text-dim); word-break:break-all; }

/* Appearance & Theme pane */
.appearance-pane { max-width: 820px; }
.mode-seg {
  display: inline-flex;
  padding: 4px;
  gap: 4px;
  border-radius: 12px;
  background: var(--bg-surface);
  border: 1px solid var(--border);
}
.mode-seg-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 8px 18px;
  border: 0;
  border-radius: 9px;
  background: transparent;
  color: var(--text-dim);
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s var(--ease-spring);
}
.mode-seg-btn:hover { color: var(--text); }
.mode-seg-btn.on {
  background: var(--bg-card-solid);
  color: var(--text);
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.14);
}

.preset-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(168px, 1fr));
  gap: 12px;
}
.preset-card {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 12px;
  border-radius: 14px;
  border: 1.5px solid var(--border);
  background: var(--bg-elevated);
  cursor: pointer;
  text-align: left;
  transition: transform 0.2s var(--ease-spring), border-color 0.18s ease, box-shadow 0.2s ease;
}
.preset-card:hover {
  transform: translateY(-2px);
  border-color: var(--border-strong);
}
.preset-card.on {
  border-color: var(--accent);
  box-shadow: 0 0 0 3px var(--accent-soft);
}
.preset-swatch-bar {
  height: 46px;
  border-radius: 10px;
  border: 1px solid transparent;
  padding: 8px;
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 8px;
}
.swatch-surface {
  flex: 1;
  height: 18px;
  border-radius: 6px;
  opacity: 0.92;
}
.swatch-accent {
  width: 22px;
  height: 18px;
  border-radius: 6px;
  flex-shrink: 0;
}
.preset-card-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}
.preset-card-name {
  font-size: 13px;
  font-weight: 700;
  color: var(--text);
}
.preset-dots {
  display: inline-flex;
  gap: 3px;
}
.preset-dots i {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  border: 1px solid rgba(128, 128, 128, 0.25);
}
.preset-check {
  position: absolute;
  top: 8px;
  right: 8px;
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: var(--accent);
  color: var(--accent-fg);
  font-size: 11px;
  font-weight: 800;
  display: flex;
  align-items: center;
  justify-content: center;
}

.accent-controls {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
}
.swatch-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
}
.swatch-dot {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  border: 2px solid transparent;
  cursor: pointer;
  transition: transform 0.16s var(--ease-spring), box-shadow 0.16s ease;
  box-shadow: inset 0 0 0 1px rgba(0, 0, 0, 0.12);
}
.swatch-dot:hover { transform: scale(1.12); }
.swatch-dot.on {
  border-color: var(--text);
  box-shadow: 0 0 0 3px var(--accent-soft);
}
.color-picker-btn {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 5px 12px 5px 8px;
  border-radius: 999px;
  border: 1px solid var(--border);
  background: var(--bg-surface);
  cursor: pointer;
  font-size: 12.5px;
  color: var(--text);
  transition: border-color 0.16s ease;
}
.color-picker-btn:hover { border-color: var(--accent); }
.color-picker-btn input[type="color"] {
  position: absolute;
  width: 1px;
  height: 1px;
  opacity: 0;
  pointer-events: none;
}
.color-picker-swatch {
  width: 18px;
  height: 18px;
  border-radius: 50%;
  border: 1px solid rgba(128, 128, 128, 0.3);
}
.color-picker-label { font-weight: 600; }
.color-hex {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 11px;
  color: var(--text-muted);
}

.preview-strip {
  margin-top: 18px;
  padding: 14px 16px;
  border-radius: 12px;
  background: var(--bg-surface);
  border: 1px solid var(--border);
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
}
.preview-label { font-size: 12.5px; font-weight: 700; color: var(--text-dim); }
.preview-row { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.preview-pill {
  padding: 4px 12px;
  border-radius: 999px;
  background: var(--accent-soft);
  color: var(--accent);
  font-size: 12px;
  font-weight: 700;
}

.danger-zone { border-color: rgba(255, 69, 58, 0.38) !important; }

.chip-row { display:flex; flex-wrap:wrap; gap:8px; }
.chip {
  border: 1px solid var(--border); background: var(--bg-elevated); color: var(--text-dim);
  padding: 8px 14px; border-radius: 999px; cursor: pointer; font-size: 13px; font-weight: 600;
  transition: all 0.16s ease;
}
.chip:hover { border-color: var(--accent); color: var(--text); }
.chip.on { background: var(--accent-soft); border-color: var(--accent); color: var(--accent); }

.switch-list { display:flex; flex-direction:column; }
.switch-row {
  display:flex; align-items:center; justify-content:space-between; gap:16px;
  padding: 12px 0; border-bottom: 1px solid var(--border); cursor: pointer; font-size: 14px;
}
.switch-row:last-child { border-bottom: 0; }
.switch-row.static { cursor: default; }
.switch-copy { display:flex; flex-direction:column; gap:2px; min-width:0; flex:1; }
.switch-label { font-size:14px; color:var(--text); }
.switch-desc { font-size:12px; color:var(--text-muted); line-height:1.45; }
.meta-top { margin-bottom: 8px; }
.provider-block { margin-top: 12px; border:1px solid var(--border); border-radius:12px; padding:12px 14px; background:var(--bg-surface); }
.provider-block.dim { opacity: 0.55; pointer-events: none; }
.provider-title { font-weight:700; font-size:13px; margin-bottom:4px; }
.provider-note { font-size:12px; color:var(--text-muted); margin:0 0 10px; line-height:1.5; }
.provider-row { border-top:1px solid var(--border); padding:10px 0; }
.provider-row:first-of-type { border-top:0; padding-top:4px; }
.provider-main { display:flex; align-items:center; justify-content:space-between; gap:16px; cursor:pointer; }
.provider-info { display:flex; flex-direction:column; gap:2px; min-width:0; }
.provider-name { font-weight:700; font-size:14px; }
.provider-desc { font-size:12px; color:var(--text-muted); }
.provider-detail { margin-top:10px; padding:10px 12px; background:var(--bg-hover); border-radius:10px; }
.detail-label { display:block; font-size:12px; color:var(--text-dim); margin-bottom:6px; }
.adv-collapse { margin-top:14px; border:none; }
.note.block { display:block; margin:6px 0 0; margin-left:0; }
.lang-detected { margin:10px 0 0; font-size:12px; color:var(--text-muted); }

.update-header { display:flex; align-items:center; justify-content:space-between; gap:12px; flex-wrap:wrap; }
.update-badges { display:flex; align-items:center; gap:6px; flex-wrap:wrap; }
.update-switches { margin-bottom:10px; }
.update-meta-row { display:flex; flex-wrap:wrap; gap:8px 20px; margin:8px 0 14px; font-size:12px; color:var(--text-muted); }
.update-actions { display:flex; align-items:center; flex-wrap:wrap; gap:10px; }
.update-link-btn { text-decoration:none; }
.update-release-box {
  margin-top:14px;
  border:1px solid var(--border);
  border-radius:12px;
  padding:12px 14px;
  background:var(--bg-surface);
}
.update-release-box.has-new { border-color: rgba(var(--accent-rgb), 0.5); }
.release-head { display:flex; align-items:center; justify-content:space-between; gap:10px; flex-wrap:wrap; margin-bottom:10px; }
.release-ver-wrap { display:flex; align-items:center; gap:8px; }
.release-ver { font-weight:700; font-size:14px; color:var(--accent); }
.ignored-note { font-size:12px; color:var(--text-muted); }
.changelog-label { font-size:12px; color:var(--text-dim); margin-bottom:6px; font-weight:600; }
.changelog-box {
  margin:0;
  padding:10px 12px;
  max-height:220px;
  overflow:auto;
  border-radius:10px;
  background:var(--bg-elevated);
  border:1px solid var(--border);
  color:var(--text);
  font-family: ui-monospace, Consolas, "Courier New", monospace;
  font-size:12px;
  line-height:1.55;
  white-space:pre-wrap;
  word-break:break-word;
}
.upgrade-intro { margin:0 0 8px; font-size:13px; color:var(--text-dim); }
.upgrade-steps { margin:0; padding-left:20px; font-size:13px; color:var(--text-dim); line-height:1.7; }

@media (max-width: 768px) {
  .dash { flex-direction: column; }
  .side {
    width: 100%;
    border-right: 0;
    border-bottom: 1px solid var(--border);
    padding: 12px 12px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 4px;
  }
  .side-title { width: 100%; padding: 6px 4px 2px; }
  .side-item { width: auto; padding: 7px 12px; font-size: 13px; }
  .pane { padding: 18px 14px; }
}
</style>
