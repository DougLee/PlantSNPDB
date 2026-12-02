/**
 * Pipeline task API (Slice1). Submit async task → poll status → fetch result.
 * Slice2 will add auth header; Slice3 adds upload (intermediate tsv).
 */
import { http } from './http'

export type TaskState = 'pending' | 'running' | 'succeeded' | 'failed'

export interface TaskStatus {
  task_id: string
  status: TaskState
  progress: number
  error: string | null
}

export async function submitTask(
  type: string,
  payload?: string,
  inputId?: string
): Promise<{ task_id: string; status: string }> {
  const res = await http.post('/api/pipeline/submit', { type, payload, input_id: inputId })
  return res.data
}

export async function uploadPiTable(file: File): Promise<{ input_id: string }> {
  const form = new FormData()
  form.append('file', file)
  const res = await http.post('/api/pipeline/upload', form)
  return res.data
}

export async function fetchTaskStatus(taskId: string): Promise<TaskStatus> {
  const res = await http.get(`/api/pipeline/${taskId}/status`)
  return res.data
}

export async function fetchTaskResult(taskId: string): Promise<any> {
  const res = await http.get(`/api/pipeline/${taskId}/result`)
  return res.data
}
