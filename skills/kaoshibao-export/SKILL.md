---
name: kaoshibao-export
description: >-
  End-to-end workflow to export a Kaoshibao (考试宝, kaoshibao.com) web question
  bank from an open Chromium/Edge browser session into clean Markdown (.md),
  handling Vue/Nuxt batched pagination and 100%-exact zero-dependency TTF glyph
  contour decoding against Microsoft YaHei (msyh.ttc). Supports both automated
  windows-mcp browser control and manual DevTools fallback. Use whenever the
  user asks to download, export, or convert a Kaoshibao web question bank into
  Markdown or study notes.
---

# Kaoshibao Web Question Bank to Markdown (`kaoshibao-export`)

## Scope & Access Boundaries
- Export **only** content legitimately accessible in the user's open browser session (question stems, options, answers, public `analysis`, and question/answer images).
- **Never** export VIP-locked `ai_analysis` unless the user is a VIP member viewing it unlocked, and **never** bypass paywalls, login gates, or CAPTCHAs. If the bank requires login or purchase, pause and ask the user to sign in first.
- Intended strictly for personal offline study notes; do not redistribute copyrighted question banks.

## Step 1: Open Practice View (`/online/`)
1. **With `windows-mcp` (Windows automated mode)**:
   - Call `Snapshot(use_ui_tree=true, use_vision=false)` to locate the open Edge/Chrome window and Kaoshibao tab, then click the tab to focus it.
   - If the tab is on the overview page (`/ti/<paperId>/`), click **顺序练习** so it navigates to `/online/?paperId=<paperId>...` (the overview preview lacks options and answers).
   - Keep this tab focused during Step 2 so the browser does not sleep or reload the tab.
2. **Manual fallback (any OS / no `windows-mcp`)**:
   - Ask the user to open `/online/?paperId=<paperId>...` (**顺序练习**) in Edge/Chrome and run [scripts/extract_browser.js](./scripts/extract_browser.js) in DevTools Console.

## Step 2: Load All Questions via DevTools Console
1. Open DevTools Console (`Ctrl+Shift+J` on Windows/Linux, `Cmd+Option+J` on macOS) and ensure the console prompt is focused.
2. Paste and run [scripts/extract_browser.js](./scripts/extract_browser.js):
   - **Paste protection**: On first paste, Chromium/Edge DevTools prompts to type `允许粘贴` (Chinese UI) or `allow pasting` (English UI) + Enter before allowing `Ctrl+V`.
   - **Critical Vue pagination rule**: Always assign `vm.topicNum = i` before calling `await vm.getQuestionsByIds()`, because `resetPageInfo()` computes `pageNum = Math.floor(this.topicNum / 10) + 1` from `this.topicNum` and ignores function arguments.
   - The script steps in batches of 10 with a polite 300 ms delay, runs a single-ID fallback pass, and resets `vm.topicNum = 0` afterward.
3. Once Console logs `KSB_EXPORT_DONE`, export the JSON synchronously (DevTools `copy()` only works synchronously, not after `await`):
   ```js
   copy(window.__KSB_DONE__ ? JSON.stringify(window.__KSB_EXPORT__) : 'NOT_READY')
   ```
   *(Alternatively, trigger a local file download in the manual workflow via `Blob` + `<a download>`.)*
4. Save the clipboard to UTF-8 JSON (Windows PowerShell):
   ```powershell
   Get-Clipboard -Raw | Set-Content -Path "ksb_export.json" -Encoding UTF8
   ```
5. Close DevTools (`F12`) to leave the user's browser tidy.

## Step 3: Decode Dynamic Webfonts & Generate Markdown
Kaoshibao obfuscates `.qusetion-title` text with dynamic subsetted Microsoft YaHei `.ttf` fonts (`https://resource-cdn.kaoshibao.com/fonts/<special_font>.ttf`). Raw `glyf` byte hashes fail because Windows `msyh.ttc` includes hinting instructions stripped from the subset. [scripts/decode_to_md.py](./scripts/decode_to_md.py) parses `glyf` contour geometry (`endPts`, `xs`, `ys`, `onCurveFlags`, skipping hinting instructions) for 100%-exact matching with zero external packages.

Run with a real Python 3 interpreter (on Windows, prefer `py -3` or explicit `python.exe` over the Windows Store stub):
```powershell
py -3 "<skill_dir>/scripts/decode_to_md.py" \
  --input "ksb_export.json" \
  --output "output/<title>.md"
```

Useful optional flags:
- `--base-font <path>` — Path to Microsoft YaHei (`msyh.ttc` / `msyh.ttf`). Auto-detected at `C:\Windows\Fonts\msyh.ttc` on Windows; pass explicitly on macOS/Linux.
- `--group-by-type` — Group questions into sections by type (单选题 / 多选题 / 判断题 / ...).
- `--fold-answers` — Wrap answers and explanations in `<details>` tags for self-testing.

## Step 4: Mandatory Verification Gate
Before delivering the Markdown file, verify:
1. `loaded == total` (zero missing questions).
2. Every custom `.ttf` reports **0 unmatched glyphs** (`N/N matched`). If any glyph fails to match, inspect the TTF `name` table printed by the script to check if the site changed its base font rather than delivering garbled text.
3. `0` leftover HTML entities (`&quot;`, `&amp;`, etc.) or raw HTML tags (`<p>`, `<br>`) in the output.
4. Spot-check at least 2–3 decoded questions against visually rendered text on screen (`Screenshot`) to confirm 100% fidelity.
