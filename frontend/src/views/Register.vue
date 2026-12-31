<template>
  <div class="auth-page">
    <div class="auth-glow" aria-hidden="true"></div>
    <div class="auth-card">
      <div class="auth-logo">
        <BrandLogo size="lg" breathe />
        <p>{{ t('auth.registerTitle') }}</p>
      </div>
      <el-form ref="formRef" :model="f" :rules="rules" @submit.prevent="submit">
        <el-form-item prop="username">
          <el-input v-model="f.username" :placeholder="t('auth.username')" size="large" />
        </el-form-item>
        <el-form-item prop="email">
          <el-input v-model="f.email" :placeholder="t('auth.email')" size="large" />
        </el-form-item>
        <el-form-item prop="password">
          <el-input v-model="f.password" type="password" show-password :placeholder="t('auth.password')" size="large" />
        </el-form-item>
        <el-form-item prop="confirm">
          <el-input v-model="f.confirm" type="password" show-password :placeholder="t('auth.confirm')" size="large" />
        </el-form-item>
        <el-form-item prop="invite_code">
          <el-input
            v-model="f.invite_code"
            :placeholder="t('auth.inviteCode')"
            size="large"
            clearable
            @keyup.enter="submit"
          />
        </el-form-item>
        <el-button type="primary" size="large" :loading="busy" @click="submit" style="width:100%">{{ t('auth.register') }}</el-button>
      </el-form>
      <div class="auth-link">{{ t('auth.hasAccount') }}<router-link to="/login">{{ t('auth.login') }}</router-link></div>
    </div>
  </div>
</template>
<script setup>
import { ref, reactive, computed } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { useAuthStore } from '@/stores/auth'
import { ElMessage } from 'element-plus'
import { apiError } from '@/i18n'
import BrandLogo from '@/components/BrandLogo.vue'
const { t } = useI18n()
const router = useRouter(); const auth = useAuthStore()
const formRef = ref(); const busy = ref(false)
const f = reactive({ username:'', email:'', password:'', confirm:'', invite_code:'' })
const rules = computed(() => ({
  username: [{ required: true, message: t('auth.userRequired') }, { min: 2, max: 20, message: t('auth.userLen') }],
  email: [{ required: true, message: t('auth.emailRequired') }, { type: 'email', message: t('auth.emailInvalid') }],
  password: [{ required: true, message: t('auth.passRequired') }, { min: 6, message: t('auth.passMin') }],
  confirm: [{ required: true, message: t('auth.confirmRequired') }, { validator: (r, v, cb) => v !== f.password ? cb(new Error(t('auth.passMismatch'))) : cb() }],
  invite_code: [],
}))
async function submit() {
  try { await formRef.value.validate() } catch { return }
  busy.value = true
  try {
    await auth.register(f.username, f.email, f.password, f.invite_code)
    ElMessage.success(t('auth.registerOk'))
    router.push('/')
  }
  catch(e) { ElMessage.error(apiError(e, t) === t('err.fail') ? (e.response?.data?.detail || t('auth.registerFail')) : apiError(e, t)) }
  finally { busy.value = false }
}
</script>
<style scoped>
.auth-page {
  min-height: 100vh;
  display: flex; align-items: center; justify-content: center;
  background: var(--bg);
  padding: 24px;
  position: relative;
  overflow: hidden;
}
.auth-glow {
  position: absolute;
  inset: -20%;
  background:
    radial-gradient(ellipse at 32% 18%, rgba(var(--accent-rgb), 0.18), transparent 44%),
    radial-gradient(ellipse at 72% 88%, rgba(var(--accent-rgb), 0.10), transparent 42%);
  animation: glow-pulse 5.5s ease-in-out infinite;
  pointer-events: none;
}
@keyframes glow-pulse {
  0%, 100% { opacity: 0.72; transform: scale(1); }
  50% { opacity: 1; transform: scale(1.04); }
}
.auth-card {
  position: relative;
  z-index: 1;
  width: 400px; max-width: 100%;
  padding: 36px 32px;
  background: var(--bg-card);
  backdrop-filter: saturate(180%) blur(24px);
  -webkit-backdrop-filter: saturate(180%) blur(24px);
  border: 1px solid var(--border);
  border-radius: 22px;
  box-shadow: var(--shadow-card), 0 0 0 1px rgba(var(--accent-rgb), 0.05);
  animation: card-in 0.55s cubic-bezier(0.22, 1, 0.36, 1) both;
}
@keyframes card-in {
  from { opacity: 0; transform: translateY(14px) scale(0.985); }
  to { opacity: 1; transform: translateY(0) scale(1); }
}
.auth-logo { text-align: center; margin-bottom: 28px; }
.auth-logo :deep(.brand) { justify-content: center; }
.auth-logo p { color: var(--text-dim); font-size: 14px; margin-top: 16px; }
.auth-link { text-align: center; margin-top: 18px; font-size: 14px; color: var(--text-dim); }
.auth-link a { margin-left: 6px; font-weight: 700; }
@media (prefers-reduced-motion: reduce) {
  .auth-glow { animation: none; }
  .auth-card { animation: none; }
}
</style>
