# Todo 子任务兼容

子任务由独立 Todo Adapter / Chrome 扩展维护，持久化于 Todo 内容 JSON 的 subtasks 数组。主应用展示完成进度；缺失或错误字段按空数组显示。model.ts 的规范化仅用于显示，不作为覆盖原始 JSON 的保存来源。

宿主解析器提供 subtasks；列表与桌面/手机共用详情组件接入进度。修改父任务应使用上游 patchTodoMarkContent + useRecordDetailSave，对最新记录只写改动字段，保留子任务、外部扩展字段和 Markdown 格式。旧弹窗也走同一个保存队列；插件 records API 保留原始对象的展开写回。

验证：HTML_EMBED_DOM_MODULE=/仓库外/jsdom/lib/api.js node scripts/todo-subtasks-fixture.mjs。测试只模拟数据库边界，执行真实解析器、共享保存 hook 与插件 records API；包含外部新增子任务后的旧界面编辑、正文替换、完成状态、旧记录、并发修订拒绝和双语进度。不能替代 Android/iOS 真机验收。
