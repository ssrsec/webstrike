<template>
  <div class="nginx-decoy">
    <div class="nginx-decoy__inner">
      <h1>Welcome to nginx!</h1>
      <p>
        If you see this page, the nginx web server is successfully installed and working. Further
        configuration is required.
      </p>
      <p>
        For online documentation and support please refer to
        <a href="https://nginx.org/" rel="noopener noreferrer">nginx.org</a>.<br />
        Commercial support is available at
        <a href="https://nginx.com/" rel="noopener noreferrer">nginx.com</a>.
      </p>
      <p><em>Thank you for using nginx.</em></p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, onUnmounted } from 'vue'

const PREV_TITLE = typeof document !== 'undefined' ? document.title : ''

onMounted(() => {
  document.title = 'Welcome to nginx!'
})

onUnmounted(() => {
  document.title = PREV_TITLE || 'WebStrike'
})
</script>

<style scoped>
.nginx-decoy {
  min-height: 100vh;
  margin: 0;
  padding: 0;
  color-scheme: light dark;
  background: #fff;
  color: #000;
}

@media (prefers-color-scheme: dark) {
  .nginx-decoy {
    background: #1a1a1a;
    color: #e0e0e0;
  }
}

.nginx-decoy__inner {
  width: 35em;
  max-width: calc(100vw - 32px);
  margin: 0 auto;
  padding: 48px 16px 32px;
  font-family: Tahoma, Verdana, Arial, sans-serif;
  font-size: 15px;
  line-height: 1.5;
}

.nginx-decoy h1 {
  font-size: 1.5em;
  font-weight: 600;
  margin: 0 0 0.8em;
}

.nginx-decoy p {
  margin: 0 0 1em;
}

.nginx-decoy a {
  color: #0969da;
}

@media (prefers-color-scheme: dark) {
  .nginx-decoy a {
    color: #58a6ff;
  }
}
</style>
