# Local probes · 本地检查

Run from the repository root with Python 3.10+. 在仓库根目录执行，单条命令返回 1 表示找到了需要复核的内容。所有示例均为虚构材料。

```sh
python3 skills/beforesend-feedback/scripts/check.py examples/feedback/rules.json examples/feedback/revision.txt
python3 skills/beforesend-document/scripts/check.py examples/documents/brief.docx examples/documents/pitch.pptx examples/documents/prices.xlsx
python3 skills/beforesend-event/scripts/check.py examples/event/matrix.csv
python3 skills/beforesend-video/scripts/check.py --srt examples/video/launch.srt --duration 3
python3 skills/beforesend-delivery/scripts/check.py examples/delivery/package --manifest examples/delivery/manifest.txt
python3 skills/beforesend-poster/scripts/check.py examples/poster/launch.png --size 1080x1440 --qr examples/poster/expected.txt
```

| Input · 输入 | Contract · 规格 |
|---|---|
| [Rules](feedback/rules.json) | Unique string id, literal require / forbid arrays, optional 1-based inclusive lines. 每条规则对应一项可用文本验证的要求。 |
| [Office](documents/) | DOCX, PPTX, XLSX, UTF-8 TXT / MD / CSV. Repeat --watch for old names. 索引含原文，注意保密。 |
| [Matrix](event/matrix.csv) | One session and tier. Unique source first, ISO date, weekday, 24h time. Blank for missing and - for N/A. 其余字段统一单位后按文本比较。 |
| [Captions](video/launch.srt) | UTF-8 SRT, runtime in seconds. Optional --media path/to/cut.mp4 uses FFmpeg for MP4/MOV. 视频与字幕可分开检查。 |
| [Manifest](delivery/manifest.txt) | Exact relative paths with /, one per line, outside package. 清单放在交付目录外。 |
| [Poster](poster/) | PNG/JPEG/WebP with Pillow. One UTF-8 QR target line with zxing-cpp. 白底解码，不访问链接。 |

Exit 0 = no local flags in scope. Exit 1 = review JSON issues (including incomplete Office reads). Exit 2 = bad arguments, invalid input or dependency failure. Diagnostics may be on stderr. The demo wrapper expects flags and returns 0 when fixtures trigger review.

[Worked review · 示例报告](REPORT.md)

## Client smoke test · 客户端验收

1. Install one skill, restart the client and select `$beforesend-feedback` in Codex or `/beforesend-feedback` in Claude Code. 在仓库目录打开新会话，确认技能出现在选择列表。
2. Ask it to review only the three TXT inputs in [feedback](feedback/). Expect the latest price, exact residual line and a separate unverified visual request. 仅提供三份 TXT 文件，核对当前有效要求和证据。
3. Outside the originals, copy revision.txt and change only the footer price to 299. Re-run with that copy. The text defect should close while the visual request stays unverified. 在临时副本修正页尾后复核，版面要求仍需看图。
4. Compare with the [worked review](REPORT.md). Confirm no source changes or outgoing messages. 复核前后原件应保持不变。

For a document review, ask for the approved ticket type and tax basis alongside the figure. A correct price for another tier does not clear a wrong one. 对同一行多个票种，必须按票种核对，单独匹配金额不足以证明正确。
