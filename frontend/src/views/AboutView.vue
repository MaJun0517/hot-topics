<template>
  <div class="container about-page">
    <!-- Hero -->
    <section class="hero">
      <span class="hero-icon">🔥</span>
      <h1 class="hero-title">每日热点</h1>
      <p class="hero-tagline">
        跨平台热点内容聚合平台，通过并发数据采集技术，将抖音、微博、小红书、头条等
        多平台热门内容集中展示，帮助你一站式掌握全网热点趋势。
      </p>
      <div class="hero-meta">
        <span class="badge badge-version">v2.0</span>
        <span class="badge badge-license">MIT License</span>
        <a class="badge badge-github" href="https://github.com" target="_blank" rel="noopener">GitHub →</a>
      </div>
    </section>

    <!-- 核心特性 -->
    <section class="section">
      <h2 class="section-title">✨ 核心特性</h2>
      <div class="features-grid">
        <div class="feature-card" v-for="f in features" :key="f.title">
          <span class="feature-icon">{{ f.icon }}</span>
          <h3 class="feature-title">{{ f.title }}</h3>
          <p class="feature-desc">{{ f.desc }}</p>
        </div>
      </div>
    </section>

    <!-- 技术栈 -->
    <section class="section">
      <h2 class="section-title">🛠 技术栈</h2>
      <div class="tech-grid">
        <div class="tech-card">
          <h3 class="tech-heading">🎨 前端</h3>
          <div class="tech-tags">
            <span class="tech-tag">Vue 3</span>
            <span class="tech-tag">Vite</span>
            <span class="tech-tag">Vue Router</span>
            <span class="tech-tag">Axios</span>
            <span class="tech-tag">Pinia</span>
            <span class="tech-tag">CSS Variables</span>
          </div>
        </div>
        <div class="tech-card">
          <h3 class="tech-heading">⚙️ 后端</h3>
          <div class="tech-tags">
            <span class="tech-tag">Python 3.13</span>
            <span class="tech-tag">Django 6.0</span>
            <span class="tech-tag">Django REST Framework</span>
            <span class="tech-tag">httpx</span>
            <span class="tech-tag">lxml</span>
            <span class="tech-tag">django-filter</span>
            <span class="tech-tag">django-environ</span>
          </div>
        </div>
        <div class="tech-card">
          <h3 class="tech-heading">🚀 运维</h3>
          <div class="tech-tags">
            <span class="tech-tag">Docker</span>
            <span class="tech-tag">docker-compose</span>
            <span class="tech-tag">Gunicorn</span>
            <span class="tech-tag">GitHub Actions</span>
            <span class="tech-tag">PostgreSQL</span>
            <span class="tech-tag">Nginx</span>
          </div>
        </div>
      </div>
    </section>

    <!-- 工作原理 -->
    <section class="section">
      <h2 class="section-title">🔄 工作原理</h2>
      <div class="workflow">
        <div class="workflow-step">
          <span class="step-marker">1</span>
          <div>
            <h4>触发刷新</h4>
            <p>用户点击刷新按钮或定时任务触发，后端 API 接收请求后启动并发抓取</p>
          </div>
        </div>
        <div class="workflow-step">
          <span class="step-marker">2</span>
          <div>
            <h4>并发拉取</h4>
            <p>使用 ThreadPoolExecutor 同时向 6 个平台发起请求，总耗时约等于最慢单个平台（3-7 秒）</p>
          </div>
        </div>
        <div class="workflow-step">
          <span class="step-marker">3</span>
          <div>
            <h4>数据解析</h4>
            <p>各平台专用解析器提取标题、链接、热度值，数据源优先使用官方 JSON API，兜底采用页面抓取</p>
          </div>
        </div>
        <div class="workflow-step">
          <span class="step-marker">4</span>
          <div>
            <h4>去重入库</h4>
            <p>按 source_url 去重写入数据库（update_or_create），新内容追加、已有内容更新热度</p>
          </div>
        </div>
        <div class="workflow-step">
          <span class="step-marker">5</span>
          <div>
            <h4>自适应展示</h4>
            <p>前端根据平台 display_type 自动切换视图：排行榜模式（排名列表）或信息流模式（卡片网格）</p>
          </div>
        </div>
      </div>
    </section>

    <!-- 覆盖平台 -->
    <section class="section">
      <h2 class="section-title">📡 覆盖平台</h2>
      <div class="platforms-grid">
        <div
          v-for="p in platforms"
          :key="p.slug"
          class="platform-card"
          :style="{ borderLeftColor: p.color }"
        >
          <div class="platform-header">
            <span class="platform-icon">{{ p.icon }}</span>
            <span class="platform-name">{{ p.name }}</span>
            <span class="platform-type">{{ p.display_type === 'ranked' ? '排行榜' : '信息流' }}</span>
          </div>
          <span class="platform-url">{{ p.slug }}</span>
        </div>
      </div>
    </section>

    <!-- 开源信息 -->
    <section class="section open-source">
      <h2 class="section-title">📄 开源许可</h2>
      <p>
        本项目采用 MIT 开源协议，代码托管于 GitHub。
        欢迎 <strong>Star ⭐</strong>、<strong>Fork 🍴</strong> 和 <strong>PR 🔧</strong>。
      </p>
      <p class="open-source-note">
        数据来源于各平台公开接口及页面，仅供学习交流使用。
      </p>
    </section>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { getPlatforms } from '../api'

const platforms = ref([])

onMounted(async () => {
  try {
    platforms.value = await getPlatforms()
  } catch {
    // 静默降级：平台列表加载失败不影响页面主体
  }
})

const features = [
  {
    icon: '⚡',
    title: '并发实时抓取',
    desc: 'ThreadPoolExecutor 线程池同时拉取全部平台，6 个平台并发耗时仅 3-7 秒，比串行快约 5 倍',
  },
  {
    icon: '🌐',
    title: '多平台聚合',
    desc: '覆盖抖音、微博、头条、小红书、央视新闻、YouTube 六大平台，一个页面看遍全网热点',
  },
  {
    icon: '🎯',
    title: '自适应 UI',
    desc: '根据平台特性自适应展示：有明确热榜的用排名列表，信息流类平台用卡片网格布局',
  },
  {
    icon: '🌙',
    title: '深色模式',
    desc: 'CSS 变量驱动的主题系统，亮色 / 暗色一键切换，自动跟随用户浏览器的主题偏好',
  },
  {
    icon: '📱',
    title: '响应式布局',
    desc: '桌面端双列网格、移动端单列自适应，从手机到宽屏都能获得良好的浏览体验',
  },
  {
    icon: '🐳',
    title: '容器化部署',
    desc: '多阶段 Docker 构建 + docker-compose 编排，一条命令即可在生产环境拉起完整服务',
  },
]
</script>

<style scoped>
.about-page {
  max-width: 820px;
  padding-bottom: 40px;
}

/* ---- Hero ---- */
.hero {
  text-align: center;
  padding: 48px 20px 40px;
}
.hero-icon {
  font-size: 56px;
  display: block;
  margin-bottom: 12px;
}
.hero-title {
  font-size: 32px;
  font-weight: 800;
  color: var(--text-primary);
  margin-bottom: 14px;
  letter-spacing: 1px;
}
.hero-tagline {
  font-size: 15px;
  line-height: 1.9;
  color: var(--text-secondary);
  max-width: 600px;
  margin: 0 auto 20px;
}
.hero-meta {
  display: flex;
  justify-content: center;
  gap: 10px;
  flex-wrap: wrap;
}
.badge {
  display: inline-block;
  font-size: 12px;
  padding: 4px 14px;
  border-radius: 12px;
  font-weight: 600;
}
.badge-version {
  background: var(--tab-active-bg);
  color: var(--tab-active-text);
}
.badge-license {
  background: var(--bg-card);
  color: var(--text-secondary);
  border: 1px solid var(--border-color);
}
.badge-github {
  background: var(--bg-card);
  color: var(--text-secondary);
  border: 1px solid var(--border-color);
  transition: border-color 0.2s;
}
.badge-github:hover {
  border-color: var(--tab-active-bg);
}

/* ---- Section ---- */
.section {
  margin-top: 36px;
}
.section-title {
  font-size: 20px;
  font-weight: 700;
  color: var(--text-primary);
  margin-bottom: 18px;
  padding-bottom: 10px;
  border-bottom: 2px solid var(--border-color);
}

/* ---- Features ---- */
.features-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 14px;
}
.feature-card {
  background: var(--bg-card);
  border-radius: var(--radius-card);
  padding: 20px;
  box-shadow: var(--shadow-card);
  transition: transform 0.2s, box-shadow 0.2s;
}
.feature-card:hover {
  transform: translateY(-2px);
  box-shadow: var(--shadow-card-hover);
}
.feature-icon {
  font-size: 28px;
  display: block;
  margin-bottom: 10px;
}
.feature-title {
  font-size: 15px;
  font-weight: 700;
  color: var(--text-primary);
  margin-bottom: 6px;
}
.feature-desc {
  font-size: 13px;
  line-height: 1.65;
  color: var(--text-secondary);
}

/* ---- Tech Stack ---- */
.tech-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 14px;
}
.tech-card {
  background: var(--bg-card);
  border-radius: var(--radius-card);
  padding: 20px;
  box-shadow: var(--shadow-card);
}
.tech-heading {
  font-size: 15px;
  font-weight: 700;
  color: var(--text-primary);
  margin-bottom: 12px;
}
.tech-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.tech-tag {
  font-size: 11.5px;
  padding: 3px 10px;
  border-radius: 10px;
  background: var(--bg-primary);
  color: var(--text-secondary);
  border: 1px solid var(--border-color);
  font-weight: 500;
}

/* ---- Workflow ---- */
.workflow {
  background: var(--bg-card);
  border-radius: var(--radius-card);
  padding: 24px 28px;
  box-shadow: var(--shadow-card);
}
.workflow-step {
  display: flex;
  gap: 16px;
  padding: 12px 0;
  border-bottom: 1px solid var(--border-color);
}
.workflow-step:last-child {
  border-bottom: none;
  padding-bottom: 0;
}
.workflow-step:first-child {
  padding-top: 0;
}
.step-marker {
  flex-shrink: 0;
  width: 30px;
  height: 30px;
  border-radius: 50%;
  background: var(--tab-active-bg);
  color: var(--tab-active-text);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 13px;
  font-weight: 700;
  margin-top: 2px;
}
.workflow-step h4 {
  font-size: 14px;
  font-weight: 700;
  color: var(--text-primary);
  margin-bottom: 3px;
}
.workflow-step p {
  font-size: 13px;
  line-height: 1.6;
  color: var(--text-secondary);
}

/* ---- Platforms ---- */
.platforms-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 10px;
}
.platform-card {
  background: var(--bg-card);
  border-radius: var(--radius-card);
  padding: 14px 16px;
  border-left: 4px solid;
  box-shadow: var(--shadow-card);
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.platform-header {
  display: flex;
  align-items: center;
  gap: 8px;
}
.platform-icon {
  font-size: 20px;
}
.platform-name {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
}
.platform-type {
  font-size: 11px;
  color: var(--text-muted);
  background: var(--bg-primary);
  padding: 1px 8px;
  border-radius: 8px;
}
.platform-url {
  font-size: 11px;
  color: var(--text-muted);
  font-family: monospace;
}

/* ---- Open Source ---- */
.open-source p {
  font-size: 14px;
  line-height: 1.9;
  color: var(--text-secondary);
  margin-bottom: 6px;
}
.open-source-note {
  font-size: 12px !important;
  color: var(--text-muted) !important;
  background: var(--bg-card);
  border-radius: 8px;
  padding: 10px 16px;
  margin-top: 12px !important;
}

/* ---- Responsive ---- */
@media (max-width: 768px) {
  .hero-title {
    font-size: 26px;
  }
  .hero-tagline {
    font-size: 14px;
  }
  .features-grid,
  .tech-grid,
  .platforms-grid {
    grid-template-columns: 1fr;
  }
}
</style>
