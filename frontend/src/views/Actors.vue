<template>
  <div class="actors">
    <!-- Actor works -->
    <template v-if="actorName">
      <div class="section-top">
        <div class="title-row">
          <el-button text @click="backToList">← {{ t('actors.back') }}</el-button>
          <h2 class="section-title">{{ actorName }}</h2>
          <span class="count" v-if="total != null">{{ t('actors.works', { n: total }) }}</span>
        </div>
        <div class="filters">
          <el-select v-model="ord" @change="loadWorks" size="small" style="width:100px">
            <el-option :label="t('home.newest')" value="newest" />
            <el-option :label="t('home.rating')" value="rating" />
            <el-option :label="t('home.year')" value="year" />
            <el-option :label="t('actors.sortTitle')" value="title" />
          </el-select>
        </div>
      </div>

      <div v-if="works.length" class="tube-grid">
        <MediaCard v-for="item in works" :key="item.id" :item="item" @click="goMedia(item)" />
      </div>
      <div v-else-if="!loading" class="empty">
        <p>{{ t('actors.noWorks') }}</p>
      </div>
      <div v-if="loading" class="loading">
        <el-icon :size="24" class="is-loading"><Loading /></el-icon>
      </div>
      <div v-if="total > pageSize" class="pager">
        <el-pagination
          :current-page="page"
          :page-size="pageSize"
          :total="total"
          layout="prev, pager, next"
          @current-change="onPage"
          background
          small
        />
      </div>
    </template>

    <!-- Actor directory -->
    <template v-else>
      <div class="section-top">
        <h2 class="section-title">{{ t('actors.title') }}</h2>
        <el-input
          v-model="q"
          :placeholder="t('actors.search')"
          clearable
          size="small"
          style="width:220px"
          @input="onFilter"
        />
      </div>

      <div v-if="filtered.length" class="actor-grid">
        <div
          v-for="a in filtered"
          :key="a.name"
          class="actor-card"
          @click="openActor(a.name)"
        >
          <div class="thumb">
            <img
              v-if="posterSrc(a)"
              :src="posterSrc(a)"
              :alt="a.name"
              @error="onImgErr($event)"
            />
            <div v-else class="ph">{{ a.name.slice(0, 1) }}</div>
          </div>
          <div class="meta">
            <div class="name">{{ a.name }}</div>
            <div class="n">{{ t('actors.works', { n: a.count }) }}</div>
          </div>
        </div>
      </div>
      <div v-else-if="!loading" class="empty">
        <p>{{ t('actors.empty') }}</p>
      </div>
      <div v-if="loading" class="loading">
        <el-icon :size="24" class="is-loading"><Loading /></el-icon>
      </div>
    </template>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { Loading } from '@element-plus/icons-vue'
import MediaCard from '@/components/MediaCard.vue'
import { getActors, getActorMedia, getActorPhotoUrl } from '@/api/actors'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()

const loading = ref(false)
const actors = ref([])
const q = ref('')
const works = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = 40
const ord = ref('newest')

const actorName = computed(() => {
  const n = route.params.name
  if (!n) return ''
  try {
    return decodeURIComponent(String(n))
  } catch {
    return String(n)
  }
})

const filtered = computed(() => {
  const s = q.value.trim().toLowerCase()
  if (!s) return actors.value
  return actors.value.filter((a) => a.name.toLowerCase().includes(s))
})

function posterSrc(a) {
  // 只走在线演员头像接口；404 / 失败由 onImgErr 藏掉，绝不拿作品海报顶替
  if (!a?.name) return ''
  return getActorPhotoUrl(a.name)
}

function onImgErr(e) {
  e.target.style.display = 'none'
}

function openActor(name) {
  router.push({ name: 'ActorDetail', params: { name } })
}

function backToList() {
  router.push({ name: 'Actors' })
}

function goMedia(item) {
  router.push('/media/' + item.id)
}

function onFilter() {
  /* client-side filter via computed */
}

async function loadActors() {
  loading.value = true
  try {
    const res = await getActors()
    actors.value = res.data.items || []
  } catch (e) {
    console.error('loadActors', e)
    actors.value = []
  } finally {
    loading.value = false
  }
}

async function loadWorks() {
  if (!actorName.value) return
  loading.value = true
  try {
    const res = await getActorMedia(actorName.value, {
      page: page.value,
      page_size: pageSize,
      sort: ord.value,
    })
    works.value = res.data.items || []
    total.value = res.data.total || 0
  } catch (e) {
    console.error('loadWorks', e)
    works.value = []
    total.value = 0
  } finally {
    loading.value = false
  }
}

function onPage(p) {
  page.value = p
  loadWorks()
}

watch(
  () => route.params.name,
  (n) => {
    page.value = 1
    if (n) loadWorks()
    else loadActors()
  }
)

onMounted(() => {
  if (actorName.value) loadWorks()
  else loadActors()
})
</script>

<style scoped>
.actors { display: flex; flex-direction: column; gap: 8px; }
.section-top {
  display: flex; align-items: center; justify-content: space-between;
  margin-bottom: 14px; flex-wrap: wrap; gap: 10px;
}
.title-row { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.section-title { font-size: 18px; font-weight: 800; margin: 0; }
.count { color: var(--text-dim); font-size: 13px; }
.filters { display: flex; gap: 8px; align-items: center; }
.actor-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(116px, 1fr));
  gap: 14px 12px;
}
.actor-card {
  cursor: pointer; border-radius: 14px; overflow: hidden;
  background: var(--bg-card); transition: transform 0.22s var(--ease-spring), border-color 0.18s ease, box-shadow 0.22s ease;
  border: 1px solid var(--border);
  box-shadow: 0 2px 10px rgba(0, 0, 0, 0.06);
}
.actor-card:hover {
  transform: translateY(-3px);
  border-color: var(--accent);
  box-shadow: var(--shadow-card);
}
.thumb {
  aspect-ratio: 2/3; background: var(--bg-surface); position: relative; overflow: hidden;
}
.thumb img { width: 100%; height: 100%; object-fit: cover; transition: transform 0.3s var(--ease-spring); }
.actor-card:hover .thumb img { transform: scale(1.04); }
.ph {
  width: 100%; height: 100%; display: flex; align-items: center; justify-content: center;
  font-size: 32px; font-weight: 800; color: var(--text-muted);
  background: var(--bg-surface);
}
.meta { padding: 8px 8px 10px; }
.name {
  font-size: 12.5px; font-weight: 700; white-space: nowrap;
  overflow: hidden; text-overflow: ellipsis; color: var(--text);
}
.actor-card:hover .name { color: var(--accent); }
.n { font-size: 11px; color: var(--text-muted); margin-top: 2px; }
.empty { text-align: center; padding: 60px 20px; color: var(--text-muted); }
.loading { display: flex; justify-content: center; padding: 40px; color: var(--accent); }
.pager { display: flex; justify-content: center; padding: 24px 0; }
</style>
