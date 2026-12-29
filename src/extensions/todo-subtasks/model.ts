/** 与独立 Todo Adapter / Chrome 扩展共用的持久化字段。 */
export type TodoSubtask = {
  id: string
  title: string
  completed: boolean
  order: number
  createdAt: number
  updatedAt: number
}

export function parseTodoSubtasks(value: unknown): TodoSubtask[] {
  if (!Array.isArray(value)) return []
  const seen = new Set<string>()
  return value.flatMap((item, index) => {
    if (!item || typeof item !== 'object') return []
    const candidate = item as Partial<TodoSubtask>
    const id = typeof candidate.id === 'string' && candidate.id.trim() ? candidate.id.trim() : ''
    const title = typeof candidate.title === 'string' ? candidate.title.trim() : ''
    if (!id || !title || seen.has(id)) return []
    seen.add(id)
    const now = Date.now()
    return [{
      id,
      title,
      completed: candidate.completed === true,
      order: Number.isInteger(candidate.order) && Number(candidate.order) >= 0 ? Number(candidate.order) : index,
      createdAt: typeof candidate.createdAt === 'number' ? candidate.createdAt : now,
      updatedAt: typeof candidate.updatedAt === 'number' ? candidate.updatedAt : now,
    }]
  }).sort((left, right) => left.order - right.order || left.id.localeCompare(right.id))
}
