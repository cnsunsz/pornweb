<template>
  <div class="card" @click="$emit('click', item)">
    <div class="poster">
      <div v-if="!loaded && !err" class="skeleton">
        <svg viewBox="0 0 24 24" width="28" height="28"><path d="M18 4l2 4h-3l-2-4h-2l2 4h-3l-2-4H8l2 4H7L5 4H4c-1.1 0-2 .9-2 2v12c0 1.1.9 2 2 2h16c1.1 0 2-.9 2-2V4h-4z" fill="currentColor"/></svg>
      </div>
      <img
        v-if="posterSrc && !err"
        ref="imgRef"
        class="poster-img"
        :class="{ loaded }"
        :src="posterSrc"
        :alt="item.title"
        :loading="eager ? 'eager' : 'lazy'"
        decoding="async"
        @load="loaded = true"
        @error="err = true"
      />
      <div v-if="err" class="fallback">
        <span>{{ item.title }}</span>
      </div>

      <!-- Hover play overlay -->
      <div class="overlay">
        <div class="play-btn">
          <svg viewBox="0 0 24 24" width="26" height="26"><path d="M8 5v14l11-7z" fill="currentColor"/></svg>
        </div>
      </div>

      <div class="duration" v-if="durationLabel">{{ durationLabel }}</div>

      <div class="rating" v-if="item.rating">
        <svg viewBox="0 0 24 24" width="11" height="11"><path d="M12 17.27L18.18 21l-1.64-7.03L22 9.24l-7.19-.61L12 2 9.19 8.63 2 9.24l5.46 4.73L5.82 21z" fill="var(--accent)"/></svg>
        {{ Number(item.rating).toFixed(1) }}
      </div>

      <div class="progress" v-if="progress > 0">
        <div class="bar" :style="{width: progress+'%'}"></div>
      </div>
    </div>

    <div class="info">
      <div class="title" :title="item.title">{{ item.title }}</div>
      <div class="meta">
        <span v-if="item.year">{{ item.year }}</span>
        <span v-if="item.year && categoryLabel" class="dot">·</span>
        <span v-if="categoryLabel">{{ categoryLabel }}</span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch, onMounted, nextTick } from 'vue'
import { useI18n } from 'vue-i18n'
import { getPosterUrl } from '@/api/media'

const props = defineProps({
  item: { type: Object, required: true },
  eager: { type: Boolean, default: false },
})
defineEmits(['click'])
const { t } = useI18n()

const imgRef = ref(null)
const loaded = ref(false)
const err = ref(false)

const posterSrc = computed(() => {
  if (!props.item) return ''
  if (props.item.poster_url || props.item.id) return getPosterUrl(props.item.id)
  return ''
})

function syncImgComplete() {
  const el = imgRef.value
  if (el && el.complete && el.naturalWidth > 0) {
    loaded.value = true
    err.value = false
  }
}

onMounted(() => {
  syncImgComplete()
})

watch(posterSrc, () => {
  loaded.value = false
  err.value = false
  nextTick(syncImgComplete)
})

const progress = computed(() => {
  const dur = Number(props.item.duration) || 0
  const pos = Number(props.item.progress) || parseFloat(localStorage.getItem('mv_pos_' + props.item.id) || '0')
  if (dur > 0 && pos > 0) return Math.min(100, (pos / dur) * 100)
  return 0
})

const durationLabel = computed(() => {
  const s = Number(props.item.duration) || 0
  if (s <= 0) return ''
  const h = Math.floor(s / 3600)
  const m = Math.floor((s % 3600) / 60)
  const sec = Math.floor(s % 60)
  if (h > 0) return `${h}:${String(m).padStart(2, '0')}:${String(sec).padStart(2, '0')}`
  return `${m}:${String(sec).padStart(2, '0')}`
})

const categoryLabel = computed(() => {
  if (props.item.category === 'tvshow') return t('home.show')
  if (props.item.category === 'movie') return t('home.movie')
  return ''
})
</script>

<style scoped>
.card {
  cursor: pointer;
  border-radius: var(--radius);
  transition: transform 0.24s var(--ease-spring);
}
.card:hover { transform: translateY(-3px); }

.poster {
  position: relative;
  aspect-ratio: 2/3;
  background: var(--bg-surface);
  border-radius: var(--radius);
  overflow: hidden;
  border: 1px solid var(--border);
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.14);
  transition: border-color 0.2s ease, box-shadow 0.24s var(--ease-spring);
}
.card:hover .poster {
  border-color: var(--accent);
  box-shadow: 0 12px 28px rgba(0, 0, 0, 0.22), 0 0 0 1px var(--accent-soft);
}
.poster img.poster-img {
  position: relative;
  z-index: 1;
  width: 100%; height: 100%; object-fit: cover; display: block;
  opacity: 0;
  transition: opacity 0.22s ease, transform 0.35s var(--ease-spring);
}
.poster img.poster-img.loaded { opacity: 1; }
.card:hover .poster img.poster-img { transform: scale(1.035); }

.skeleton, .fallback {
  position: absolute; inset: 0; display: flex; align-items: center; justify-content: center;
  z-index: 0;
}
.overlay, .duration, .rating, .progress { z-index: 2; }
.skeleton { color: var(--text-muted); animation: pulse 1.5s infinite; }
@keyframes pulse { 0%,100% { opacity: 0.35; } 50% { opacity: 0.7; } }
.fallback { background: var(--bg-surface); padding: 10px; }
.fallback span {
  color: var(--text-muted); font-size: 11px; text-align: center; line-height: 1.35; word-break: break-all;
}

.overlay {
  position: absolute; inset: 0;
  background: rgba(0, 0, 0, 0.28);
  backdrop-filter: blur(2px);
  display: flex; align-items: center; justify-content: center;
  opacity: 0; transition: opacity 0.2s ease;
}
.card:hover .overlay { opacity: 1; }
.play-btn {
  width: 44px; height: 44px; border-radius: 50%;
  background: var(--accent);
  color: var(--accent-fg);
  display: flex; align-items: center; justify-content: center;
  box-shadow: 0 6px 20px rgba(0, 0, 0, 0.35);
  transform: scale(0.9);
  transition: transform 0.22s var(--ease-spring);
}
.card:hover .play-btn { transform: scale(1); }

.duration {
  position: absolute; right: 6px; bottom: 7px;
  background: rgba(0, 0, 0, 0.68);
  backdrop-filter: blur(8px);
  color: #fff;
  padding: 2px 6px; border-radius: 6px;
  font-size: 10.5px; font-weight: 700; font-variant-numeric: tabular-nums;
}

.rating {
  position: absolute; top: 6px; left: 6px;
  background: rgba(0, 0, 0, 0.68);
  backdrop-filter: blur(8px);
  color: #fff;
  padding: 2px 6px; border-radius: 6px; font-size: 10.5px; font-weight: 700;
  display: flex; align-items: center; gap: 3px;
}

.progress {
  position: absolute; bottom: 0; left: 0; right: 0; height: 3px;
  background: rgba(255, 255, 255, 0.22);
}
.bar { height: 100%; background: var(--accent); border-radius: 0 2px 2px 0; }

.info { padding: 8px 2px 0; }
.title {
  font-size: 13px; font-weight: 600; line-height: 1.3;
  letter-spacing: -0.01em;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical;
  overflow: hidden; color: var(--text);
  transition: color 0.15s ease;
}
.card:hover .title { color: var(--accent); }
.meta {
  font-size: 11px; color: var(--text-muted); margin-top: 3px;
  display: flex; align-items: center; gap: 4px;
  line-height: 1.2;
}
.dot { opacity: 0.55; }
</style>
