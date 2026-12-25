---
name: kaoshibao-export
description: >-
  考试宝（kaoshibao.com）网页题库无损导出 Markdown 工具链。Cross-agent skill (compatible
  with Codex, Claude Code, Antigravity, Cursor, and any Agent Skills runner) to
  export a Kaoshibao web question bank from an open browser session into clean
  Markdown (.md), handling Vue/Nuxt batched pagination and 100%-exact
  zero-dependency TTF glyph contour decoding against Microsoft YaHei (msyh.ttc,
  auto-detected on Windows and WSL). Use whenever the user asks to download,
  export, or convert a Kaoshibao (考试宝) question bank into Markdown or study notes.
---

# 考试宝网页题库导出 Markdown（`kaoshibao-export`）

## Scope & Access Boundaries
- Export **only** content legitimately accessible in the user's open browser session (question stems, options, answers, public `analysis`, and question/answer images).
- **Never** export VIP-locked `ai_analysis` unless the user is a VIP member viewing it unlocked, and **never** bypass paywalls, login gates, or CAPTCHAs. If the bank requires login or purchase, pause and ask the user to sign in first.
- Intended strictly for personal offline study notes; do not redistribute copyrighted question banks.

## Step 1: Choose Browser Extraction Mode (Adaptive by Agent Capabilities)
Ensure the user's browser is on the practice view `/online/?paperId=<paperId>...` (**顺序练习**) — the overview page `/ti/<paperId>/` only previews stems without options or answers. Keep the Kaoshibao tab in the foreground during the ~10–15s fetch loop so the browser does not sleep or reload the tab.

Pick the best available path for your current agent runtime:

### Mode A: Browser/CDP MCP (`chrome-devtools`, `playwright`, etc. — ideal for Codex / Claude Code / Cursor)
1. Locate or navigate the active tab to `/online/?paperId=<paperId>...`.
2. Evaluate [scripts/extract_browser.js](./scripts/extract_browser.js) in the page context and wait until `window.__KSB_DONE__ === true`.
3. Read `JSON.stringify(window.__KSB_EXPORT__)` back from the page and write it to `ksb_export.json` (UTF-8).

### Mode B: Desktop GUI MCP (`windows-mcp` — ideal for Windows Antigravity)
1. Call `Snapshot(use_ui_tree=true, use_vision=false)` to locate the open Edge/Chrome window and Kaoshibao tab; click the tab and click **顺序练习** if currently on `/ti/<paperId>/`.
2. Open DevTools Console (`Ctrl+Shift+J`), copy [scripts/extract_browser.js](./scripts/extract_browser.js) to clipboard, paste (`Ctrl+V`), and press `Enter`.
   - **First-time paste protection**: If Chromium/Edge prompts for `允许粘贴` (Chinese) or `allow pasting` (English), type that phrase + `Enter`, then paste again.
3. Once `window.__KSB_DONE__ === true`, run synchronously in Console (DevTools `copy()` only works synchronously, not after `await`):
   ```js
   copy(window.__KSB_DONE__ ? JSON.stringify(window.__KSB_EXPORT__) : 'NOT_READY')
   ```
4. Save clipboard to UTF-8 JSON and close DevTools (`F12`):
   ```powershell
   Get-Clipboard -Raw | Set-Content -Path "ksb_export.json" -Encoding UTF8
   ```

### Mode C: Universal Zero-MCP Fallback (works on ANY Agent: Codex, Claude Code, CLI agents, etc.)
If you have no browser/GUI MCP tool, instruct the user to:
1. Open the question bank in Edge/Chrome, click **顺序练习**, and press `Ctrl+Shift+J` (`Cmd+Option+J` on macOS).
2. Paste and run [scripts/extract_browser.js](./scripts/extract_browser.js) in Console (typing `允许粘贴` / `allow pasting` first if prompted).
3. After Console prints `KSB_EXPORT_DONE`, run the one-line JSON download command in Console:
   ```js
   (() => { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([JSON.stringify(window.__KSB_EXPORT__, null, 2)], {type: 'application/json'})); a.download = `ksb_${window.__KSB_EXPORT__.paperId || 'export'}.json`; a.click(); })()
   ```
4. Provide the downloaded `ksb_<paperId>.json` path so you can proceed to Step 2.

> **Critical Vue pagination detail (already handled in `scripts/extract_browser.js`)**:
> Kaoshibao's `resetPageInfo()` computes `pageNum = Math.floor(this.topicNum / 10) + 1` from `vm.topicNum` and ignores arguments passed to `getQuestionsByIds()`. Always assign `vm.topicNum = i` before `await vm.getQuestionsByIds()` (step 10, ~300 ms polite delay), then restore `vm.topicNum = 0`.

## Step 2: Decode Dynamic Webfonts & Generate Markdown
Kaoshibao obfuscates `.qusetion-title` text with dynamic subsetted Microsoft YaHei `.ttf` fonts (`https://resource-cdn.kaoshibao.com/fonts/<special_font>.ttf`). Raw `glyf` byte hashes fail because Windows `msyh.ttc` includes hinting instructions stripped from the subset. [scripts/decode_to_md.py](./scripts/decode_to_md.py) parses `glyf` contour geometry (`endPts`, `xs`, `ys`, `onCurveFlags`, skipping hinting instructions) for 100%-exact matching with **zero external Python packages**.

Run with Python 3 (on Windows prefer `py -3` over bare `python` to avoid the Windows Store stub; on macOS/Linux/WSL use `python3`):
```bash
# Windows (PowerShell) — auto-detects C:\Windows\Fonts\msyh.ttc
py -3 "<skill_dir>/scripts/decode_to_md.py" --input "ksb_export.json" --output "output/<title>.md"

# WSL (Linux on Windows) — auto-detects /mnt/c/Windows/Fonts/msyh.ttc
python3 "<skill_dir>/scripts/decode_to_md.py" --input "ksb_export.json" --output "output/<title>.md"

# macOS / native Linux — pass Microsoft YaHei font path explicitly
python3 "<skill_dir>/scripts/decode_to_md.py" --input "ksb_export.json" --output "output/<title>.md" --base-font "/path/to/msyh.ttc"
```

Optional flags:
- `--group-by-type` — Group questions into sections by type (单选题 / 多选题 / 判断题 / ...).
- `--fold-answers` — Wrap answers and explanations in `<details>` tags for self-testing.

## Step 3: Mandatory Verification Gate
Before delivering the `.md` file, verify:
1. `loaded == total` (zero missing questions).
2. Every custom `.ttf` reports **0 unmatched glyphs** (`N/N matched`). If any glyph fails to match, inspect the TTF `name` table printed by the script to check if the site switched its base font rather than delivering garbled text.
3. `0` leftover HTML entities (`&quot;`, `&amp;`, etc.) or raw HTML tags (`<p>`, `<br>`) in the output.
4. Spot-check at least 2–3 decoded questions against the browser UI to confirm 100% fidelity.
