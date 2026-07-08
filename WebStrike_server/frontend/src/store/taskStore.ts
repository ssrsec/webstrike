/**
 * Task Store (Pinia)
 */
import { defineStore } from 'pinia'
import { ref } from 'vue'
import { agentApi } from '../api/agent'
import type { TaskInfo, VaultEntry, TaskActionType } from '../types'

export const useTaskStore = defineStore('task', () => {
  const tasks = ref<Record<string, TaskInfo[]>>({}) // agent_id -> tasks[]
  const vaults = ref<Record<string, VaultEntry[]>>({}) // agent_id -> vault[]
  const loading = ref(false)

  // 获取 Agent 的任务历史
  const fetchAgentTasks = async (agentId: string) => {
    loading.value = true
    try {
      const taskList = await agentApi.getAgentTasks(agentId)
      tasks.value[agentId] = taskList
    } catch (error) {
      console.error('获取任务列表失败:', error)
    } finally {
      loading.value = false
    }
  }

  // 获取 Agent 的 Vault 数据
  const fetchAgentVault = async (agentId: string) => {
    loading.value = true
    try {
      const vaultList = await agentApi.getAgentVault(agentId)
      vaults.value[agentId] = vaultList
    } catch (error) {
      console.error('获取 Vault 数据失败:', error)
    } finally {
      loading.value = false
    }
  }

  // 创建任务
  const createTask = async (agentId: string, action: TaskActionType, payload: Record<string, any>) => {
    try {
      await agentApi.createTask({ agent_id: agentId, action, payload })
      // 创建成功后刷新任务列表
      await fetchAgentTasks(agentId)
      return true
    } catch (error) {
      console.error('创建任务失败:', error)
      return false
    }
  }

  return {
    tasks,
    vaults,
    loading,
    fetchAgentTasks,
    fetchAgentVault,
    createTask,
  }
})
