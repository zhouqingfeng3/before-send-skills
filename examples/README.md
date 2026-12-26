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
