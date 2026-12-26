# BeforeSend Skills

**在发送之前，找到漏改的那一处。** · [English](README.en.md) · [示例报告](examples/REPORT.md) · [MIT](LICENSE)

六个可独立使用的 Agent Skills，适用于 Codex 和 Claude Code。把客户反馈、定稿与准备发出的文件交给助手，拿到标有出处的修改清单。你决定何时发送。

> **暂缓交付**　早鸟票首屏已改为 299 元，页尾仍写着 199 元。<br>
> 客户在 09:10 撤回了 269 元的方案。请更新新版第 3 行，再核对导出图的页尾。<br>
> “版面再轻一点”需要看成稿，现有纯文本无法验收。

[查看这组输入](examples/feedback/)　·　[查看全部六组样例](examples/)

## 先试一次

在 GitHub 点 **Code → Download ZIP**，解压，在包含 `install.py` 的目录打开终端。以下命令用 Python 3.10+，Windows 可将 `python3` 换成 `py -3`。

```sh
python3 demo.py
```

只读仓库自带的模拟材料，无需安装、API Key 或联网。默认演示五项本地检查，预期依次看到 1、3、4、4、2 条提示。演示会主动跳过可选海报依赖。**脚本输出证据，助手根据上下文写出审核结论**。例如文档脚本会列出两个价格和出处，由助手判断它们是否属于同一票种。

## 安装到助手

按使用的客户端任选一条。安装器只复制本仓库的技能文件，遇到同名目标会停止。

```sh
python3 install.py --codex
python3 install.py --claude
```

- [Codex](https://developers.openai.com/codex/skills/) 使用 `~/.agents/skills/`。[Claude Code](https://code.claude.com/docs/en/skills) 使用 `~/.claude/skills/`。也可以直接把 `skills/` 下需要的整个子目录复制进去，保留目录名。
- 只安装改稿和活动核对可运行 `python3 install.py --codex --only feedback event`。预览加 `--dry-run`。项目内安装可用 `--dest .agents/skills` 或 `--dest .claude/skills`。
- 更新时先把旧的同名目录移到扫描路径外再安装。卸载时只移走该目录。安装后开启新会话，在仓库根目录试下面的请求。Claude Code 把开头的 `$` 换成 `/`。

```text
$beforesend-feedback 请读 examples/feedback/ 下的 brief.txt、original.txt 和 revision.txt，
按客户最新意见逐条验收。给我一段能发给客户的说明，先不要发送。
```

## 怎么选

| 我想检查 | Skill | 可直接试的材料 |
|---|---|---|
| 客户提的每一条都改了吗？ | [beforesend-feedback](skills/beforesend-feedback/SKILL.md) | [聊天、旧稿和新稿](examples/feedback/) |
| PPT 和 Excel 的报价一样吗？ | [beforesend-document](skills/beforesend-document/SKILL.md) | [以 Approved 表为准](examples/documents/) |
| 海报和报名表的时间、地点、费用是否一致？ | [beforesend-event](skills/beforesend-event/SKILL.md) | [逐渠道对照表](examples/event/matrix.csv) |
| 口播、字幕和商品资料对得上吗？ | [beforesend-video](skills/beforesend-video/SKILL.md) | [字幕和定稿，无视频](examples/video/) |
| 导出图、文案和二维码有错吗？ | [beforesend-poster](skills/beforesend-poster/SKILL.md) | [海报和目标地址](examples/poster/) |
| 交付包有没有漏件、重复件或内部稿？ | [beforesend-delivery](skills/beforesend-delivery/SKILL.md) | [清单和文件夹](examples/delivery/) |

单张海报校样选 poster，跨渠道公告选 event。核对内容选 document，清点目录选 delivery。无需手写规则，直接给助手原始材料、权威版本和要检查的范围即可。

<details>
<summary>复制其他五个示例请求</summary>

在仓库根目录打开助手，每次复制一条。

```text
$beforesend-document 以 examples/documents/prices.xlsx 的 Approved 表为准，核对同目录的演示稿和 Word 定稿，标出差额及残留内容。
```

```text
$beforesend-event 用 examples/event/matrix.csv 第一条数据做基准，按渠道列出日期、时间、场地和票价要改的地方。
```

```text
$beforesend-video 根据 examples/video/brief.txt 检查同目录字幕的票价和时序，说明哪些结论需要看成片。
```

```text
$beforesend-poster 按 examples/poster/brief.txt 和 expected.txt 检查同目录的 launch.png。只在本地核对二维码。
```

```text
$beforesend-delivery 用 examples/delivery/manifest.txt 清点同目录的 package 文件夹，给出增补和排除建议，不改动原件。
```

</details>

## 能力与边界

- 改稿文字规则、活动 CSV、Office 文本索引、目录清点和 SRT 检查只用 Python 标准库。每个 Skill 的 `scripts/check.py --help` 列出参数。[完整命令与输入规格](examples/README.md)。
- 可选海报探测需要 Pillow，二维码比对还需要 zxing-cpp。在独立虚拟环境中运行 `python3 -m pip install -r requirements-poster.txt`，再用同一解释器运行 `python3 demo.py --poster`。视频黑屏与静音检测需 PATH 中的 FFmpeg。缺少工具时仍可审阅可见材料。
- 图片文字、语音、PDF 及页面渲染依赖客户端工具。Office 索引不计算公式。字幕无法证明实际口播，二维码匹配无法证明落地页可用。看不到的内容必须标为待核验。
- 脚本本地处理，不发送文件。助手和客户端可能使用云服务。敏感材料先脱敏，勿把含全文、路径或客户数据的输出提交到公开仓库。仅在可信环境处理文件，对未知文件请使用隔离环境。
- 结果分为**暂缓、待核验、已查范围内未见阻断项**。请在发布前人工复核。

### 可选海报环境

以下命令在仓库根目录运行，无需激活虚拟环境。让助手检查你自己的海报时，告诉它使用这里的解释器。

macOS / Linux

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-poster.txt
.venv/bin/python demo.py --poster
```

Windows PowerShell

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-poster.txt
.\.venv\Scripts\python.exe demo.py --poster
```

## 参与开发

运行 `python3 -m unittest discover -s tests -v`。依赖缺失时可选测试会跳过。提交改进时请附最小化虚构样例、执行命令、预期和实际结果。修改一个 Skill 后请单独复制它测试，确保无需仓库中的其他目录。
