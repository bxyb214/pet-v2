# 数学课程数据源

`yongle.json` 是「李永乐一课通关」课程清单（schema v2）：

- `course`：课程信息（标题、简介）。
- `books[]`：按年级分册的教材。现在三年级（`yongle-g3`，13 节）与四年级（`yongle-g4`，51 节）
  已上线；五年级（`yongle-g5`）只有占位，`comingSoon: true`、`lessons: []`，
  页面显示「即将上线」，上传视频后把课时补进来、去掉 `comingSoon` 即自动上线。

视频文件不在这里，也不进 git：位于 NAS 的
`/vol2/1000/media/felix/math/<mediaDir>/`（三年级 `grade_3/`，四年级 `grade_4/`），
由 nginx 以 `/media/math/` 只读直出；**取流需要登录**（`?mt=` 短时效媒体令牌，见 [docs/06](../../docs/06-部署与运维.md)）。

- `file` 必须与 NAS 上的真实文件名完全一致（保留中文、空格、半角括号）；页面会做 URL 编码。
- `tag` 是难度/类型胶囊；文件名没标注难度的课留空字符串，页面不显示，不臆造难度。
- 课时 `id` 跨年级必须唯一（进度键是 `math:v:<lessonId>`）。
- 新增/调整课程：
  1. 改本文件（`group` 决定分组顺序；新年级补一节 `books[]` 项）；
  2. `node tools/build_math.js` 生成 `frontend/public/data/math.json`；
  3. `cd frontend && npm run build` 后部署；
  4. 在 NAS 上补读权限：`sudo chmod -R a+rX /vol2/1000/media/felix/math`。

进度不需要在这里配置：前端按 `math:v:<lessonId>` 写入同步的 `progress`，
播放到结尾才记 `done`，否则只记已看秒数。

## 高思导引（三年级）

`gaosi-grade3/` 是「高思学校竞赛数学导引（三年级）」的题目与详解：

- `jsonl/questions*.jsonl`：题目；`solutions*.jsonl`：整理后的详解（字段 `knowledge/analysis/steps/verification/answer`）；
  `answers_ref*.jsonl`：书末答案。301、302 为手工整理；303–323 已按书末详解重写，每题统一按
  「知识点 / 思路 / 步骤 / 检验 / 答案」组织。部分讲次题干仍有 OCR 截断、题号粘连或章节标题混入题目，
  属源数据问题，待后续单独重建题库。
- 题级可选字段 `options`：让首屏直接变选择题（答案存选项字母，按 A/B/C…判分）。
  交互式分步引导已移除，解析步骤仍保留在 `solutions*.jsonl` 的 `steps` 里。
- `images/`：题内插图；`reading-324.html`：第 324 讲「数学万花筒」阅读原文。
- `figures.json`：题内插图的来源页与裁切框（页图由 OCR 流程输出，不入库）；
  改框后运行 `python tools/crop_gaosi_figures.py --pages <页面图目录> --apply` 重新裁图并回写
  `questions*.jsonl` 的 `images` 字段。
- 收录 301–323 正式讲 + 324 阅读专题，共 670 题（316 讲 7 条「课前知识梳理 / 内容概述」卡片已剔除）；**399 阶段测评暂不收录**
  （源 OCR 把 4 套试卷的题目混切在一起，需单独整理）。
- 构建：`python tools/build_gaosi_math.py`
  → `frontend/public/data/math/gaosi.json`（目录）+ `gaosi/<no>.json`（单讲）
  + `frontend/public/img/gaosi/`（插图）。
- 构建时去掉 `$…$` 与少量 OCR 残留的 LaTeX 命令；唯一小问与题干重复时去掉 `items`，避免题干显示两遍。
- 年级偏好（三/四/五/六）只存本机 localStorage（`pet_math_grade:<username>`），不进数据库。
- 高思做题记录与错题也按账号存本机（`pet_gaosi_practice:<username>`）：作答、对错、错题本与历史记录都在里面；
  重做答对会自动移出错题本，不走同步合并。高思答案可见性由服务端 `users.gaosi_answer_enabled` 控制，
  管理员在「用户与额度」按人开通（管理员始终可看）。
