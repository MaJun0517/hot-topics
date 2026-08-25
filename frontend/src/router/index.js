import { createRouter, createWebHistory } from 'vue-router'

const routes = [
  {
    path: '/',
    name: 'home',
    component: () => import('../views/HomeView.vue'),
  },
  {
    path: '/article/:id',
    name: 'article-detail',
    component: () => import('../views/DetailView.vue'),
  },
  {
    path: '/workbench',
    name: 'workbench',
    component: () => import('../views/WorkbenchView.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/about',
    name: 'about',
    component: () => import('../views/AboutView.vue'),
  },
  {
    path: '/contact',
    name: 'contact',
    component: () => import('../views/ContactView.vue'),
  },
  {
    path: '/:pathMatch(.*)*',
    name: 'not-found',
    component: () => import('../views/NotFoundView.vue'),
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

// 需要登录的路由：未登录跳回首页（登录弹窗由首页触发）
router.beforeEach((to) => {
  if (to.meta?.requiresAuth && !localStorage.getItem('auth_token')) {
    return { name: 'home' }
  }
  return true
})

export default router
