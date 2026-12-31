<template>
  <el-config-provider :locale="elLocale">
    <div class="app-container">
      <AppHeader v-if="authStore.isLoggedIn" />
      <main
        class="app-main"
        :class="{
          'app-main-wide': $route.path.startsWith('/settings'),
          'app-main-auth': !authStore.isLoggedIn,
        }"
      >
        <AccessRenewBanner />
        <router-view />
      </main>
    </div>
  </el-config-provider>
</template>

<script setup>
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { useAuthStore } from '@/stores/auth'
import AppHeader from '@/components/AppHeader.vue'
import AccessRenewBanner from '@/components/AccessRenewBanner.vue'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import zhTw from 'element-plus/es/locale/lang/zh-tw'
import en from 'element-plus/es/locale/lang/en'
import ja from 'element-plus/es/locale/lang/ja'
import vi from 'element-plus/es/locale/lang/vi'
import th from 'element-plus/es/locale/lang/th'
import id from 'element-plus/es/locale/lang/id'
import ms from 'element-plus/es/locale/lang/ms'
import ru from 'element-plus/es/locale/lang/ru'
import de from 'element-plus/es/locale/lang/de'

const authStore = useAuthStore()
const { locale } = useI18n()
// Element Plus does not ship a tl/fil locale pack; Filipino falls back to English.
const elLocale = computed(() => ({
  'zh-CN': zhCn,
  'zh-TW': zhTw,
  en,
  ja,
  vi,
  th,
  id,
  ms,
  ru,
  de,
}[locale.value] || en))
</script>

<style scoped>
.app-container {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  background: var(--bg);
}
.app-main {
  flex: 1;
  padding: 12px 14px 24px; /* Emby denser page chrome */
  max-width: 1680px;
  margin: 0 auto;
  width: 100%;
}
.app-main-wide {
  max-width: 100%;
  padding: 0;
}
.app-main-auth {
  max-width: 100%;
  padding: 0;
}
@media (min-width: 900px) {
  .app-main { padding: 14px 18px 32px; }
}
</style>
