<!--
  TaskProgress:轮询异步任务状态,展示进度条 + 状态 + 错误。
  Slice1 起复用:传入 taskId,组件自动轮询到终态(succeeded/failed),
  succeeded 时 emit('done', result)。
-->
<template>
  <div class="task-progress">
    <div class="row">
      <el-tag :type="tagType" size="small">{{ statusText }}</el-tag>
      <span class="task-id">任务 {{ taskId }}</span>
    </div>
    <el-progress
      :percentage="percentage"
      :status="progressStatus"
      :stroke-width="10"
    />
    <div v-if="props.status?.error" class="error">
      失败:{{ props.status.error }}
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { TaskStatus } from '../api/tasks'

const props = defineProps<{
  taskId: string
  status: TaskStatus | null
}>()

const percentage = computed(() => Math.round((props.status?.progress ?? 0) * 100))

const tagType = computed(() => {
  switch (props.status?.status) {
    case 'succeeded': return 'success'
    case 'failed': return 'danger'
    case 'running': return 'warning'
    default: return 'info'
  }
})

const statusText = computed(() => {
  const map: Record<string, string> = {
    pending: '排队中',
    running: '计算中',
    succeeded: '完成',
    failed: '失败',
  }
  return map[props.status?.status ?? 'pending'] ?? '未知'
})

const progressStatus = computed(() => {
  if (props.status?.status === 'succeeded') return 'success'
  if (props.status?.status === 'failed') return 'exception'
  return undefined
})
</script>

<style scoped>
.task-progress { padding: 8px 0; }
.row { display: flex; align-items: center; gap: 8px; margin-bottom: 8px; }
.task-id { color: #64748b; font-size: 12px; }
.error { color: #dc2626; font-size: 13px; margin-top: 6px; }
</style>
