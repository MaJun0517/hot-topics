<template>
  <div class="container not-found-page">
    <div class="code">404</div>
    <h1 class="title">页面不存在</h1>
    <p class="desc">你访问的页面可能已被移除或链接错误</p>
    <router-link to="/" class="home-link">← 返回首页</router-link>
  </div>
</template>

<style scoped>
.not-found-page {
  text-align: center;
  padding: 100px 20px;
}
.code {
  font-size: 80px;
  font-weight: 800;
  color: var(--tab-active-bg);
  opacity: 0.6;
  line-height: 1;
}
.title {
  font-size: 24px;
  font-weight: 700;
  color: var(--text-primary);
  margin: 16px 0 8px;
}
.desc {
  font-size: 14px;
  color: var(--text-muted);
  margin-bottom: 24px;
}
.home-link {
  display: inline-block;
  font-size: 14px;
  color: var(--tab-active-bg);
  padding: 8px 20px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  transition: all 0.2s;
}
.home-link:hover {
  border-color: var(--tab-active-bg);
}
</style>
