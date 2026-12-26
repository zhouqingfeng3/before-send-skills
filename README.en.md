# BeforeSend Skills

[中文](README.md) · [Worked review](examples/REPORT.md) · [MIT](LICENSE)

Catch the one edit that slipped through. Six independent Agent Skills for Codex and Claude Code review evidence before you send a file or publish a campaign.

> **Hold** — The headline says 299 CNY. The footer still says 199 CNY.<br>
> The client withdrew 269 CNY at 09:10. Update line 3 and verify the exported footer.<br>
> “Make it lighter” needs a visual review. Only plain text was supplied.

## Quick start

Choose **Code → Download ZIP**, extract it and open a terminal beside `install.py`. Use Python 3.10+ (on Windows replace `python3` with `py -3`).

```sh
python3 demo.py
```

The offline demo uses synthetic data and no API keys. Expect 1, 3, 4, 4 and 2 flags across five probes. The optional poster probe is skipped. Scripts gather evidence. Your agent interprets it and writes the review.

Choose one installer or manually copy individual folders from `skills/` into the corresponding directory.

```sh
python3 install.py --codex
python3 install.py --claude
```

[Codex](https://developers.openai.com/codex/skills/) uses `~/.agents/skills/`. [Claude Code](https://code.claude.com/docs/en/skills) uses `~/.claude/skills/`. Append `--only feedback event` to limit the selection or `--dry-run` to preview. For project scope use `--dest .agents/skills` or `--dest .claude/skills` instead of a client flag. Installation stops on existing names. To uninstall, move the selected skill folder outside the search path. To upgrade, back it up there first and install again.

Open a new session at the repo root. Replace the leading `$` with `/` for Claude Code.

```text
$beforesend-feedback Audit brief.txt, original.txt and revision.txt in examples/feedback/.
Apply the latest corrections and draft a client reply in English. Do not send it.
```

| Skill | Use it for | Sample |
|---|---|---|
| [beforesend-feedback](skills/beforesend-feedback/SKILL.md) | Audit client edits, reversals and residual text | [Two revisions](examples/feedback/) |
| [beforesend-document](skills/beforesend-document/SKILL.md) | Reconcile equivalent figures across reports and decks | [Use Approved as baseline](examples/documents/) |
| [beforesend-event](skills/beforesend-event/SKILL.md) | Compare announcements, invitations and registration forms | [Channel matrix](examples/event/) |
| [beforesend-video](skills/beforesend-video/SKILL.md) | Check captions, claims, speech and technical anomalies | [SRT and brief only](examples/video/) |
| [beforesend-poster](skills/beforesend-poster/SKILL.md) | Proof one artwork, size, crop and QR payload | [Raster and brief](examples/poster/) |
| [beforesend-delivery](skills/beforesend-delivery/SKILL.md) | Find missing, extra, duplicate and internal files | [Manifest and folder](examples/delivery/) |

<details>
<summary>Try the other five reviews</summary>

Copy one request at a time from a session at the repository root.

```text
$beforesend-document Use the Approved tab in examples/documents/prices.xlsx to audit the deck and brief beside it. Locate differences and leftover edits.
```

```text
$beforesend-event Treat the first data row in examples/event/matrix.csv as approved. List edits by channel for date, time, venue and fee.
```

```text
$beforesend-video Compare the subtitles in examples/video/ against brief.txt. Check price and timing. Say what still needs playback.
```

```text
$beforesend-poster Check launch.png in examples/poster/ against brief.txt and expected.txt. Compare the QR locally.
```

```text
$beforesend-delivery Compare examples/delivery/package with examples/delivery/manifest.txt. Recommend inclusions and exclusions without changing files.
```

</details>

## Coverage and privacy

Give the agent the original material, scope and source of truth. It can prepare structured inputs for the [local probes](examples/README.md). Results are **Hold**, **Needs verification** or **No blocker found in scope**. Review evidence before release.

Text, Office indexing, inventory, CSV and SubRip probes use the standard library. For optional image checks use a virtual environment, run `python3 -m pip install -r requirements-poster.txt` then `python3 demo.py --poster`. Black and silence detection requires FFmpeg on PATH. OCR, listening, PDFs and rendering depend on the host. Office formulas are not recalculated. A matching QR payload does not verify a live destination. Unsupported checks stay unverified.

Scripts run locally without uploading inputs. Your agent provider may process data remotely. Redact sensitive inputs and keep reports containing text and paths private. Use trusted files or an isolated environment.

### Optional poster environment

From the repo root, choose the matching block. No activation is needed. Tell your agent which interpreter to use for your artwork.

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

Run `python3 -m unittest discover -s tests -v`. Optional tests skip when dependencies are unavailable. Contributions should include synthetic reproductions and expected outcomes. Test each changed skill independently outside the repo.
