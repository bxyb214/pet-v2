# data-src — 学习数据源

> 本目录放**口语**、**数学**的结构化源数据，以及**英语内容资料与词书**（KET/PET/FCE、初中英语）。
> 英语词库已接入模板与教材词书（`tools/build_wordlib.py`），阅读/听力仍读取上级旧站 `../PET/js/*.js`。
> 产物统一输出到 `frontend/public/data/*.json`（不入 git）。运行期 JSON 是生成文件，不要手改。

```text
data-src/
├─ speak/      part1_85 / part1_130 / patterns / rubric / toc_zhen2 / toc_zhen34 / demos / curriculum_v4
├─ math/       yongle.json（李永乐一课通关课程清单）
└─ english/    ket|pet|fce × words/reading/grammar/listening/speaking.xlsx（模板，待接入）
```

## 构建链

| 数据 | 命令 | 源 | 产物 |
|---|---|---|---|
| 词库（PET / KET / 初中英语） | `python tools/build_data.py` | `../PET/js/data.js`、`ket-data.js`；PET 核心词书、`data-src/教材/初中英语/*.json`（本地） | `banks.json` |
| 单词总库（跨级别） | `python tools/build_wordlib.py` | `data-src/english/{ket,pet,fce}/words.xlsx`（必默/高频）+ `data-src/教材/初中英语/*.json` | `wordlib.json` |
| 阅读 | `node tools/build_reading_v2.js` | `../PET/js/reading-data.js` | `reading.json` |
| 听力 | `node tools/build_listening_v2.js` | `../PET/js/listening-data.js` | `listening.json` |
| 口语 | `node tools/build_speak_v4.js` | `data-src/speak/*.json` | `speak.json`（schema 5） |
| 数学 | `node tools/build_math.js` | `data-src/math/yongle.json` | `math.json`（schema 2） |
| 英语模板（PET 已回填） | `tools/check_content.py` | `data-src/english/<exam>/*.xlsx` | —（校验） |
| KET 阅读/语法/听力 | `python tools/build_ket_content.py --exam ket` | `data-src/english/ket/{reading,grammar,listening}.xlsx` | `data/ket/reading.json`、`data/ket/listening.json` |
| 单词评测题库 | `python tools/build_vocab_test.py` | `data-src/english/{ket,pet}/words.xlsx` + `data-src/教材/*真题`（仅本地）；释义优先取 PET 核心词书 | `vocab-test.json`；待补清单 `_work/真题生词待补.md` |
| 阅读全文 + 分析/词表 | `python tools/build_reading_full.py <extract\|analyze\|emit\|check\|all>` | `data-src/教材/{KET,PET}/01-*-真题/**/Test<N>_阅读*.md`（仅本地）+ `data-src/english/reading-full-catalog.json` | `reading-full-index.json`、`reading-full/<testNo>.json`、`reading-vocab.json`（KET 在 `ket/` 下）；分析/词表缓存在 `data-src/english/reading-ai/{pet,ket}/` |
| 阅读精读句子/测验 | `python tools/build_reading_study.py --exam pet` | 生产 `reading_texts` 整理后的 Trainer 1/2 全文（本地导出 `_work/pet-reading-study/fulltext.json`） | `data-src/english/reading-study/pet/<testNo>.json`；`tools/build_reading_v2.js` 构建 `reading.json` 时覆盖旧站句子 |
| 模板回填现有数据 | `tools/export_content.py` | `frontend/public/data/*.json` | 写回 `data-src/english/pet|ket/*.xlsx` |

- 脚本支持 `--dry`（只校验、不写文件）。
- 评测题库只取 `words.xlsx` 的必默/高频/固搭（同义不计入）；`data-src/教材/` 不入库，缺失时真题标注为 0、构建仍成功，前端回退 `banks.json` 抽样。
- 音频/图片（`frontend/public/audio`、`public/img`）体积大，不进 git，由部署阶段整目录同步。
- 详细口语数据说明见 [speak/README.md](speak/README.md)。

## 阅读全文（reading-full）

`tools/build_reading_full.py` 读本地真题 Markdown，预生成「全文 + Part 语法分析 + 重点短语 + 级别词表」：

1. `extract --exam all`：解析/校验 48 套（KET 24 套 5 Part、PET 24 套 6 Part），并做 OCR 粘连词修复
   （`tools/reading_full/segment.py`：可信词表 + 原文空格共现证据，只在有把握时切分）。
2. `analyze --exam all`：离线调用 LLM，按 Part 生成分析/短语（10–20 条），并补齐全文词形释义；
   缓存按文本 hash 判断过期，可断点续跑，人工改过的条目加 `reviewed: true` 后默认不覆盖。
   LLM 凭据优先取 `ANTHROPIC_AUTH_TOKEN` + `ANTHROPIC_BASE_URL`（Claude Code 环境，模型名取
   `ANTHROPIC_DEFAULT_*_MODEL`），其次 `PET_LLM_API_KEY`（OpenAI 兼容）；key/令牌只在内存中使用，不落盘。
3. `emit --exam all`：只用缓存生成前端 JSON，不联网（词表为空时也能先做前端联调）。
4. `check --exam all --strict`：校验分析覆盖率、词形覆盖（≥99.5%）、索引/单套/词表产物完整。

- 原文与版权教材保持 gitignore；仅 `data-src/english/reading-ai/` 的分析/词表缓存入库，便于审校。
- 当前前端只使用每 Part 的全文 `text`（按段落还原排版、选词手动加入生词本）；Part 分析与词表仍保留在缓存/产物中，暂未在界面展示。
- 管理员可在站点内对任意 Part 做富文本修订（含段落/强调），结果存数据库 `reading_texts`，不写回 `data-src`；「恢复默认」即删除覆盖记录。
- `frontend/public/data/` 是构建产物且不入 git：**发布前必须先 `emit`，再 `npm run build` / `deploy_nas.py deploy`**。
- 常用参数：`--only 201,202`、`--book teen1`、`--limit N`、`--force`、`--refresh-words`、`--dry`、
  `--concurrency 3`、`--batch-words 60`、`--max-requests N`。

## 阅读精读句子（reading-study）

`tools/build_reading_study.py` 用管理员整理后的全文重做 PET Trainer 1/2 的精读句子与测验：

- 输入是本地 `_work/pet-reading-study/fulltext.json`（从生产 `reading_texts` 覆盖 + 离线全文兜底导出的纯文本，**不入 git**）。
- 按文章长度选句：<180 词 3 句、180–299 词 4 句、≥300 词 5 句；每句给出中译、key、成分拆解、1–3 个考点与 1–2 道语法选择题。
- 输出 `data-src/english/reading-study/pet/<testNo>.json`（含文本 hash，可增量、`reviewed` 后不被覆盖），
  `tools/build_reading_v2.js` 构建 `reading.json` 时按 Part 覆盖旧站句子；原句保留旧 id，新增句用内容 hash id。
- 运行前需 `ANTHROPIC_AUTH_TOKEN` + `ANTHROPIC_BASE_URL`（或 `PET_LLM_API_KEY`）；`--dry` 只统计不联网。

## 单词总库（wordlib）

`tools/build_wordlib.py` 把同一英文跨级别、跨词书合并成一条，输出 `frontend/public/data/wordlib.json`：

- 范围：KET / PET / FCE 的「必默」「高频」，加初中英语两本词书；**只收单词，含空格的短语跳过**。
  FCE 模板当前为空（构建结果 0 词），填入 `data-src/english/fce/words.xlsx` 后会自动纳入。
- 每条含 `key / word / levels / phonetic / pos / cn / example / senses[]` 等；`senses` 保留各来源原文，
  顶层字段按 PET → KET → FCE → 初中英语取第一条有效值。
- PET / KET 单库词条会用 `data-src/教材/PET/PET核心词图解+联想巧记速练.json` 回填：
  中文释义、音标、词性以书为准，例句只补空；分类词表把相邻词条串在一起时按首个中文释义截断，
  仍不可用的脏释义保留原值并计入 `dirty_skipped`。
- `data-src/教材/` 是版权资料、不入 git：缺失时总库仍可用 xlsx 构建，只是没有初中英语与核心词书回填。
- 当前产物：2630 词 / 4209 条来源（KET 1035 · PET 995 · 初中英语 1859）；只做数据层，前端暂未接入。

## 初中英语词库（banks.json）

`tools/build_data.py` 把 `data-src/教材/初中英语/` 两本词书整理为初中英语级别的词库
（`tools/junior_source.py` + `tools/junior_clean.py`）：

| 词库 key | 书 | 词数 | 维度 |
|---|---|---|---|
| `jbimo`（必默） | 能力预备一级上词汇册-27暑 | 497 | 中→英 / 英→中 / 拼写 |
| `jgaopin`（高频） | 初中英语词汇词根+联想记忆法（23 版） | 1719 | 中→英 / 英→中 |

- 源为 OCR 结果：词头缺字母按静态修正表处理（`xample→example`、`mpty→empty`），
  一词多解时按释义关键字判断（`ven` + 烤箱 → `oven`，+ 甚至 → `even`）；仍无法判断的跳过并计数。
- 释义清除串入的音标、词性碎片与页码/练习残留；音标整体噪声过大，暂不输出。
- 只收单词：短语、含点的缩写跳过；同词多条合并，沿用原书顺序与分区。
- 源文件是版权资料，不入 git；缺失时 `banks.json` 不生成初中英语两库，其余级别不受影响。

## 约定

- 构建脚本必须校验 ID 唯一、枚举合法、计数与源一致；跳过或修正的条目要在输出中报告，**不臆造**。
- 媒体文件一律 ASCII slug（如 `t1-p1.mp3`、`sc1-1.png`）。
- 修改数据结构时同步更新对应 README 与前端 `src/core/` 的类型。
