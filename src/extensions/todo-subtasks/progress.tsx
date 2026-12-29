'use client'

import { useTranslations } from 'next-intl'
import type { TodoSubtask } from './model'

/** 主应用展示进度；只编辑父任务时，不重写外部扩展维护的子任务。 */
export function TodoSubtaskProgress({ subtasks }: { subtasks: TodoSubtask[] }) {
  const t = useTranslations('todoSubtasks')
  if (subtasks.length === 0) return null
  return <span className="mt-1 block text-xs text-muted-foreground">{t('progress', {
    completed: subtasks.filter(item => item.completed).length, total: subtasks.length,
  })}</span>
}
