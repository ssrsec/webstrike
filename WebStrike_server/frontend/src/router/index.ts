/**
 * Vue Router 配置（登录路由在 main.ts 中按站点配置动态注册）
 */
import { createRouter, createWebHistory } from 'vue-router'
import AgentList from '../views/AgentList.vue'
import AgentDetail from '../views/AgentDetail.vue'
import AgentGenerator from '../views/AgentGenerator.vue'
import ExtensionTemplates from '../views/ExtensionTemplates.vue'
import RealtimeControl from '../views/RealtimeControl.vue'
import CookieTakeover from '../views/CookieTakeover.vue'
import TaskDispatch from '../views/TaskDispatch.vue'
import AgentDataHub from '../views/AgentDataHub.vue'
import ConsoleSettings from '../views/ConsoleSettings.vue'
import AuditLogs from '../views/AuditLogs.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/',
      name: 'Root',
      component: () => import('../views/RootEntry.vue'),
      meta: { public: true },
    },
    {
      path: '/agents',
      name: 'AgentList',
      component: AgentList,
      meta: { requiresAuth: true },
    },
    {
      path: '/agents/:agentId',
      name: 'AgentDetail',
      component: AgentDetail,
      meta: { requiresAuth: true },
    },
    {
      path: '/extension-templates',
      name: 'ExtensionTemplates',
      component: ExtensionTemplates,
      meta: { requiresAuth: true },
    },
    {
      path: '/generator',
      name: 'AgentGenerator',
      component: AgentGenerator,
      meta: { requiresAuth: true },
    },
    { path: '/proxy', redirect: '/' },
    {
      path: '/http-console',
      redirect: (to) => ({
        path: '/control/task-dispatch',
        query: { ...to.query, tab: 'http' },
      }),
    },
    {
      path: '/control/realtime',
      name: 'RealtimeControl',
      component: RealtimeControl,
      meta: { requiresAuth: true },
    },
    { path: '/realtime', redirect: '/control/realtime' },
    {
      path: '/control/cookie-takeover',
      name: 'CookieTakeover',
      component: CookieTakeover,
      meta: { requiresAuth: true },
    },
    {
      path: '/control/task-dispatch',
      name: 'TaskDispatch',
      component: TaskDispatch,
      meta: { requiresAuth: true },
    },
    {
      path: '/agent-data',
      name: 'AgentDataHub',
      component: AgentDataHub,
      meta: { requiresAuth: true },
    },
    {
      path: '/audit-logs',
      name: 'AuditLogs',
      component: AuditLogs,
      meta: { requiresAuth: true },
    },
    {
      path: '/settings',
      name: 'ConsoleSettings',
      component: ConsoleSettings,
      meta: { requiresAuth: true },
    },
  ],
})

export default router
