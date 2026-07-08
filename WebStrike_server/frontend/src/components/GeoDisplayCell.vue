<template>
  <span
    class="geo-display"
    :class="{ 'geo-display--click': clickable, 'geo-display--wrap': wrap }"
    role="text"
    :title="wrap ? undefined : label"
    @click="onClick"
  >
    <span class="geo-display__icon" aria-hidden="true">
      <!-- 内网：本地化内联 SVG，不请求外链 -->
      <svg
        v-if="variant === 'lan'"
        class="geo-svg geo-svg--lan"
        viewBox="0 0 24 24"
        xmlns="http://www.w3.org/2000/svg"
      >
        <rect x="2" y="6" width="20" height="12" rx="2" fill="none" stroke="currentColor" stroke-width="1.5" />
        <path
          d="M6 10h4v4H6zm8 0h4v4h-4zM12 8v8"
          fill="none"
          stroke="currentColor"
          stroke-width="1.2"
          stroke-linecap="round"
        />
        <circle cx="8" cy="12" r="1.2" fill="currentColor" />
        <circle cx="16" cy="12" r="1.2" fill="currentColor" />
      </svg>
      <!-- 无国家数据（非公网定位）：地球线稿 SVG -->
      <svg
        v-else-if="variant === 'globe'"
        class="geo-svg geo-svg--globe"
        viewBox="0 0 24 24"
        xmlns="http://www.w3.org/2000/svg"
      >
        <circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="1.5" />
        <ellipse cx="12" cy="12" rx="4" ry="9" fill="none" stroke="currentColor" stroke-width="1.2" />
        <path
          d="M3 12h18M12 3c2.5 3 2.5 15 0 18M12 3c-2.5 3-2.5 15 0 18"
          fill="none"
          stroke="currentColor"
          stroke-width="1.2"
          stroke-linecap="round"
        />
      </svg>
      <!-- 有国家码：Unicode 区旗（由系统字体渲染，无外部图片请求） -->
      <span v-else class="geo-display__flag" :title="countryCode || ''">{{ flagEmoji }}</span>
    </span>
    <span class="geo-display__text">{{ label }}</span>
  </span>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { AgentInfo } from '../types'
import {
  formatAgentGeoLine,
  isoCountryCodeToFlagEmoji,
  isLikelyPrivateOrLocalIp,
  effectiveIpForGeoDisplay,
} from '../utils/timezoneDisplay'

const props = withDefaults(
  defineProps<{
    agent: Pick<
      AgentInfo,
      'ip' | 'geo_country' | 'geo_country_name' | 'geo_region' | 'geo_city' | 'public_ip'
    >
    clickable?: boolean
    /** 列表等场景：多行换行全量展示，不占一行省略 */
    wrap?: boolean
  }>(),
  { clickable: false, wrap: false },
)

const emit = defineEmits<{
  navigate: []
}>()

const countryCode = computed(() => (props.agent.geo_country || '').trim().toUpperCase())

const hasGeo = computed(() => {
  const c = (props.agent.geo_country || '').trim()
  const n = (props.agent.geo_country_name || '').trim()
  return Boolean(c || n)
})

const effectiveIp = computed(() => effectiveIpForGeoDisplay(props.agent))

/** lan | globe | flag（国家数据已由服务端按公网出口解析） */
const variant = computed(() => {
  if (hasGeo.value && /^[A-Z]{2}$/.test(countryCode.value)) return 'flag'
  if (hasGeo.value) return 'globe' // 有名称但码异常时仍用地球+文字
  if (isLikelyPrivateOrLocalIp(effectiveIp.value)) return 'lan'
  return 'globe'
})

const flagEmoji = computed(() => {
  if (variant.value !== 'flag') return ''
  return isoCountryCodeToFlagEmoji(countryCode.value)
})

const label = computed(() => formatAgentGeoLine(props.agent))

function onClick() {
  if (!props.clickable) return
  emit('navigate')
}
</script>

<style scoped>
.geo-display {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  vertical-align: middle;
  width: 100%;
  max-width: 100%;
  min-width: 0;
  box-sizing: border-box;
}

.geo-display--click {
  cursor: pointer;
}

.geo-display--click:hover .geo-display__text {
  color: var(--el-color-primary);
}

.geo-display__icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 1.25em;
  height: 1.1em;
  flex-shrink: 0;
  color: #64748b;
}

.geo-svg {
  width: 1.15em;
  height: 1.15em;
  display: block;
}

.geo-display__flag {
  font-size: 1.1em;
  line-height: 1;
}

.geo-display__text {
  font-size: inherit;
  min-width: 0;
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.geo-display--wrap {
  align-items: flex-start;
}

.geo-display--wrap .geo-display__icon {
  margin-top: 0.15em;
}

.geo-display--wrap .geo-display__text {
  white-space: normal;
  word-break: break-word;
  overflow: visible;
  text-overflow: unset;
  line-height: 1.45;
}
</style>
