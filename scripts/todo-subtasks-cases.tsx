import assert from 'node:assert/strict'
import { act, useLayoutEffect } from 'react'
import { createRoot } from 'react-dom/client'
import { renderToStaticMarkup } from 'react-dom/server'
import { NextIntlClientProvider } from 'next-intl'
import { parseTodoMarkContent, patchTodoMarkContent, replaceRecordBodyMarkdown } from '../src/app/core/main/mark/mark-list-item-content'
import { setRecordTodoCompleted, useRecordDetailSave } from '../src/app/core/main/mark/use-record-detail-save'
import { createRecordsApi } from '../src/lib/plugins/records'
import { TodoSubtaskProgress } from '../src/extensions/todo-subtasks/progress'
import { withExtensionMessages } from '../src/extensions/locales/messages'
import type { Mark } from '../src/db/marks'

const subtasks = [
  {id:'b', title:'Second', completed:false, order:1, createdAt:1, updatedAt:2, extra:'external'},
  {id:'a', title:'First', completed:true, order:0, createdAt:1, updatedAt:1},
]
const original = {title:'Parent', description:'**Notes**\n\nBody', completed:false, priority:'high', subtasks, external:{keep:true}}
const mark = {id:1, tagId:1, type:'todo', content:JSON.stringify(original), desc:'Parent', deleted:0, createdAt:1, url:''} as Mark
const state = {mark: structuredClone(mark)}
Object.assign(globalThis, {__todoTest: state})
assert.deepEqual(parseTodoMarkContent({...mark, content:'{}'}).subtasks, [])
assert.deepEqual(parseTodoMarkContent({...mark, content:'broken'}).subtasks, [])
assert.deepEqual(parseTodoMarkContent(mark).subtasks.map(item => item.id), ['a','b'])
assert.deepEqual(parseTodoMarkContent({...mark, content:JSON.stringify({subtasks:[null, {}, ...subtasks, subtasks[0], {id:'empty',title:' '}]})}).subtasks.map(item => item.id), ['a','b'])
assert.equal(parseTodoMarkContent(mark, {preserveFormatting:true}).description, original.description)
for (const change of [{title:'Updated'}, {description:'new\n\nnotes'}, {completed:true}, {priority:'low' as const}]) {
  const data = JSON.parse(patchTodoMarkContent(mark, change).content!)
  assert.deepEqual(data.subtasks, subtasks)
  assert.deepEqual(data.external, original.external)
}
assert.deepEqual(JSON.parse(replaceRecordBodyMarkdown(mark,'New body').content!).subtasks, subtasks)
assert.equal(await setRecordTodoCompleted(1,true), true)
assert.deepEqual(JSON.parse(state.mark.content!).subtasks, subtasks)
// 插件 API 的标题/描述/完成状态写回不得重新构造或丢弃子任务。
const api = createRecordsApi(async () => {}, () => {})
const before = await api.read(1)
await api.update({id:1, expectedRevision:before.revision, content:'Plugin title', description:'Plugin notes', completed:false})
assert.deepEqual(JSON.parse(state.mark.content!).subtasks, subtasks)
assert.deepEqual(JSON.parse(state.mark.content!).external, original.external)
await assert.rejects(() => api.update({id:1,expectedRevision:before.revision,content:'stale'}))

// 两端详情均使用真实 useRecordDetailSave。故意保留旧的界面快照，再从外部更新子任务。
const {JSDOM} = await import(process.env.HTML_EMBED_DOM_MODULE!)
const dom = new JSDOM('<!doctype html><html><body></body></html>', {url:'https://fixture.invalid/'})
Object.assign(globalThis, {window:dom.window, document:dom.window.document, IS_REACT_ACT_ENVIRONMENT:true})
const container = document.createElement('div'); document.body.append(container)
const root = createRoot(container)
let saver: ReturnType<typeof useRecordDetailSave>
function Harness() {
  const current = useRecordDetailSave(mark)
  useLayoutEffect(() => { saver = current }, [current])
  return null
}
try {
  await act(async () => root.render(<Harness />))
  const extended = [...subtasks, {id:'c', title:'Added externally', completed:false, order:2, createdAt:3, updatedAt:3}]
  state.mark = {...state.mark, content:JSON.stringify({...JSON.parse(state.mark.content!), subtasks:extended})}
  await act(async () => { assert.equal(await saver.save(latest => patchTodoMarkContent(latest,{title:'Desktop edit'})),true) })
  await act(async () => { assert.equal(await saver.replaceBodyIfUnchanged('Plugin notes','Mobile **notes**',()=>true),true) })
  assert.deepEqual(JSON.parse(state.mark.content!).subtasks, extended)
  assert.equal(JSON.parse(state.mark.content!).title, 'Desktop edit')
  state.mark = {...state.mark, deleted:1}
  assert.equal(await setRecordTodoCompleted(1,true), false)
  for (const [locale, expected] of [['zh','1/2 个子任务已完成'],['en','1/2 subtasks completed']]) {
    const html = renderToStaticMarkup(<NextIntlClientProvider locale={locale} timeZone="UTC" messages={withExtensionMessages({},locale)}>
      <TodoSubtaskProgress subtasks={parseTodoMarkContent(mark).subtasks} />
    </NextIntlClientProvider>)
    assert.ok(html.includes(expected))
    assert.equal(renderToStaticMarkup(<NextIntlClientProvider locale={locale} timeZone="UTC" messages={withExtensionMessages({},locale)}>
      <TodoSubtaskProgress subtasks={[]} />
    </NextIntlClientProvider>), '')
  }
} finally {
  await act(async () => root.unmount())
  dom.window.close()
  Reflect.deleteProperty(globalThis,'__todoTest')
}
console.log('Todo subtasks: legacy parsing, formatting, parent edits, latest-record rebasing, shared desktop/mobile save, plugin records and bilingual progress passed.')
