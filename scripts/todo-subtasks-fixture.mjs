// 真正的解析、桌面/手机共用写回和插件 records API；只模拟原生数据库边界。
import { build } from 'esbuild'
import { mkdtemp, rm } from 'node:fs/promises'
import { pathToFileURL } from 'node:url'
import path from 'node:path'
const directory = await mkdtemp(path.resolve('node_modules/.cache/todo-subtasks-'))
try {
  const outfile = path.join(directory, 'fixture.mjs')
  await build({entryPoints: ['scripts/todo-subtasks-cases.tsx'], outfile, bundle: true, packages: 'external', platform: 'node', format: 'esm', jsx: 'automatic', plugins: [{
    name: 'native-record-boundaries', setup(builder) {
      const mocks = {
        '@/db/marks': `export const getMarkById = async () => structuredClone(globalThis.__todoTest.mark);
          export const insertMark = async value => { globalThis.__todoTest.mark = {...value, id: 1, createdAt: 1, deleted: 0}; return {lastInsertId: 1} };
          export const updatePluginTextRecord = async (before, next, guard) => {await guard(); globalThis.__todoTest.mark = next; return true};
          export const attachMarkTagIds = async rows => rows; export const RECORD_TAG_MATCH_SQL = 'true';`,
        '@/stores/mark': `export default {getState: () => ({
          updateMark: async mark => { globalThis.__todoTest.mark = mark },
          updateMarkIfCurrent: async (mark, previous) => {
            if (JSON.stringify(previous) !== JSON.stringify(globalThis.__todoTest.mark)) return false;
            globalThis.__todoTest.mark = mark; return true;
          }, fetchMarkPreviews: async () => {}, fetchTrashMarkPreviews: async () => {}
        })};`,
        '@/db': `export const getDb = async () => ({select: async () => [{id: 1}]});`,
      }
      builder.onResolve({filter: /^@\/(?:db(?:\/marks)?|stores\/mark)$/}, args => ({path: args.path, namespace: 'mock-records'}))
      builder.onLoad({filter: /.*/, namespace: 'mock-records'}, args => ({contents: mocks[args.path], loader: 'js'}))
    },
  }]})
  await import(pathToFileURL(outfile).href)
} finally { await rm(directory, {recursive: true, force: true}) }
