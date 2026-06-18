<template>
  <div class="container static-page">
    <div class="static-card">
      <h1>联系我们</h1>
      <p>如果你有任何问题、建议或合作意向，欢迎通过以下方式联系我们。</p>
      <div class="contact-info">
        <div class="contact-item">
          <span class="contact-label">邮箱</span>
          <span>743379974@qq.com</span>
        </div>
        <div class="contact-item">
          <span class="contact-label">GitHub</span>
          <a href="https://github.com" target="_blank" rel="noopener">github.com/hot-topics</a>
        </div>
      </div>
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
.static-card p {
  font-size: 15px;
  line-height: 1.8;
  color: var(--text-secondary);
  margin-bottom: 24px;
}
.contact-info {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.contact-item {
  display: flex;
  gap: 16px;
  align-items: center;
}
.contact-label {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-muted);
  min-width: 60px;
}
.contact-item span,
.contact-item a {
  font-size: 14px;
  color: var(--text-primary);
}
.contact-item a:hover {
  text-decoration: underline;
}
</style>
