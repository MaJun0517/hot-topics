<template>
  <div class="container static-page">
    <div class="static-card">
      <h1>关于 每日热点</h1>
      <p>每日热点是一个跨平台热点内容聚合网站，汇聚抖音、小红书、油管、新闻等多平台实时热点话题。</p>
      <p>我们通过实时数据采集技术，将各个平台的热门内容集中展示，帮助你一站式掌握全网热点趋势。</p>
      <h2>数据来源</h2>
      <p>目前覆盖以下平台的热点内容：</p>
      <ul>
        <li>🎵 抖音 — 热门话题与挑战</li>
        <li>📕 小红书 — 爆款笔记与打卡</li>
        <li>▶️ 油管 — 热门视频与创作</li>
        <li>📰 新闻 — 实时新闻与政策</li>
      </ul>
    </div>
  </div>
</template>

<style scoped>
.static-page {
  max-width: 780px;
}
.static-card {
  background: var(--bg-card);
  border-radius: var(--radius-card);
  padding: 32px;
  box-shadow: var(--shadow-card);
}
.static-card h1 {
  font-size: 22px;
  margin-bottom: 16px;
  color: var(--text-primary);
}
.static-card h2 {
  font-size: 18px;
  margin: 24px 0 12px;
  color: var(--text-primary);
}
.static-card p {
  font-size: 15px;
  line-height: 1.8;
  color: var(--text-secondary);
  margin-bottom: 8px;
}
.static-card ul {
  padding-left: 20px;
}
.static-card li {
  font-size: 14px;
  line-height: 2;
  color: var(--text-secondary);
}
</style>
