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
    path: '/ai',
    name: 'ai-workbench',
    component: () => import('../views/WorkbenchView.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/collection',
    name: 'collection',
    component: () => import('../views/CollectionView.vue'),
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

// 需要登录的路由：未登录跳回首页并带 ?login=1（MainLayout 检测后弹出登录框）
router.beforeEach((to) => {
  if (to.meta?.requiresAuth && !localStorage.getItem('auth_token')) {
    return { name: 'home', query: { login: '1' } }
  }
  return true
})

export default router
