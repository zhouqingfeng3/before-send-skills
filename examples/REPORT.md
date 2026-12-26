# Open Studio · 交付前核对

**暂缓发布 / Hold**　定稿中的早鸟票为 299 元。旧价格仍出现在页尾、演示稿、报名页、海报和字幕中。请先统一价格，再校对报名入口和时间。

以下为六组独立练习的人工编写示例，展示助手如何综合证据。活动 CSV 中的海报仅指该表记录的版本。各练习分别使用自己的定稿。

| 检查 | 证据与建议 / Evidence and action |
|---|---|
| [改稿](feedback/) | 09:10 撤回 269 元。首屏已改，L3 仍为 199 元，改为 299 元。蓝鲸社在新版文本已移除，标准票仍为 399 元。视觉轻重需看成稿。 |
| [文档](documents/) | Approved!B2 与 Word 正文第 2 段均为 299，PPT 第 1 页仍为 199，少 100 元。补齐 Word 第 3 段赞助商占位符，复核演讲备注与隐藏表 Archive 是否应保留。 |
| [活动](event/) | 2027-05-01 是周六，海报上方写周五。报名页 L3 将 15:00、199 元改为定稿的 14:00、299 元。 |
| [视频](video/) | 第 1 条字幕 00:00.000 的 199 改为 299。第 2 条提前 150 ms 出现，结束超出片长 100 ms。按实际口播重新对齐。缺少成片，未核验音画。 |
| [海报](poster/) | 左下角 199 改为 299。导出 960×1280，要求 1080×1440。右下码可解码但与 expected.txt 不同，替换并复扫。未验证落地页或裁切模板。 |
| [交付](delivery/) | 缺 schedule.csv。额外的 draft.txt 与 release.txt 字节相同，确认后只交清单版本。 |

## 改稿逐条验收 / Revision ledger

生效 4 项，满足 2 项、部分完成 1 项、待核验 1 项。另有 1 项已撤回，不计入完成率。按 [客户消息](feedback/brief.txt)、[旧稿](feedback/original.txt) 和 [新版](feedback/revision.txt) 逐行核对。

| ID | 来源与条件 | 旧稿 → 新稿 | 状态与动作 |
|---|---|---|---|
| F0 | 09:03 早鸟 269 元 | 09:10 明确撤回 | 已撤回，以 F1 为准 |
| F1 | 09:10 早鸟统一 299 元 | L1 199 → 299，L3 199 → 199 | 部分完成，修改 L3 |
| F2 | 09:03 移除蓝鲸社 | 旧版 L3 有，新版 L1–3 均无 | 文本满足，导出图未查 |
| F3 | 09:10 版面轻一点 | 没有版面预览 | 待核验，请提供渲染图 |
| F4 | 09:14 保留标准票 399 元 | L2 399 → 399 | 原本满足，无需改动 |

**改稿回信草稿**　已按最新意见更新首屏，标准票保留 399 元，文字稿已移除蓝鲸社。页尾还有一处旧价需要同步。下一版会附上版面预览，方便确认视觉效果。

## English review

**Hold publication.** The approved early bird price is CNY 299. Each folder is a separate exercise with its own baseline. This worked example includes agent judgments beyond the raw script flags.

- Feedback at 09:10 supersedes 269. Fix the residual 199 on line 3. Sponsor removal and the 399 standard price are verified in text. The visual change needs artwork.
- Slide 1 is CNY 100 below Approved!B2 and Word paragraph 2. Resolve the sponsor placeholder in paragraph 3. Review notes and the hidden Archive sheet.
- May 1, 2027 is Saturday. Fix the poster weekday and change the form from 15:00 and 199 to 14:00 and 299.
- Correct cue 1. Cue 2 overlaps by 150 ms and overruns by 100 ms. Playback remains unverified.
- Replace the bottom-left price and bottom-right QR, export at 1080×1440 and rescan. No live destination or crop was checked.
- Supply schedule.csv and confirm exclusion of draft.txt, a byte-identical extra copy of release.txt.
