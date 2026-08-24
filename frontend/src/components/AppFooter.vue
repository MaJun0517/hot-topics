<template>
  <footer class="app-footer">
    <div class="container footer-inner">
      <nav class="footer-nav">
        <router-link to="/about" class="footer-link">关于</router-link>
        <span class="footer-sep">·</span>
        <router-link to="/contact" class="footer-link">联系</router-link>
      </nav>
      <p class="footer-text">🔥 每日热点 — 聚合全网热点，一页掌握趋势</p>
      <p class="footer-copy">© 2026 HotTopics. All rights reserved.</p>
    </div>
  </footer>
</template>

<script setup>
</script>

<style scoped>
.app-footer {
  background: var(--bg-footer);
  padding: 32px 0;
  margin-top: auto;
}
.footer-inner {
  text-align: center;
}
.footer-nav {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
  margin-bottom: 16px;
}
.footer-link {
  font-size: 13px;
  color: #cfe3f7;
  transition: color 0.2s;
}
.footer-link:hover {
  color: #fff;
}
.footer-sep {
  color: #5f8db0;
  font-size: 12px;
}
.footer-text {
  color: #cfe3f7;
  font-size: 14px;
  margin-bottom: 8px;
}
.footer-copy {
  color: #8fb3d9;
  font-size: 12px;
}
</style>
