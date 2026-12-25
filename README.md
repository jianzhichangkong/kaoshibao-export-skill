# kaoshibao-export-skill

将网页版考试宝（`kaoshibao.com`）中**个人已可正常浏览的公开/自有题库**无损导出为整洁 Markdown（`.md`）笔记的 Agent Skill（兼容 Antigravity 及手动双模式）。

核心特点：
- **零第三方 Python 依赖**：仅使用 Python 3 标准库解析 TrueType `cmap` / `loca` / `glyf` / `name` 表；
- **100% 精确字体还原**：跳过 Hinting 指令直接比对矢量轮廓，解决动态微软雅黑子集字体混淆（无需 OCR，零误识）；
- **双模式支持**：既可配合 `windows-mcp` 由 AI 全自动完成，也可手动在 Chrome / Edge 控制台运行脚本后本地一键转换；
- **多种导出格式**：支持原序导出、按题型分组（`--group-by-type`）、折叠答案自测版（`--fold-answers`）。

> **免责声明 / Disclaimer**
> - 本项目仅用于**个人学习资料的本地离线笔记整理与复习**。
> - 脚本仅读取用户在浏览器中已合法可见的题干、选项、答案与公开解析，**不破解 VIP/付费内容，不绕过登录认证或人机验证**。
> - 请遵守目标平台的服务条款与著作权法规，严禁将导出的受版权保护题库用于商业用途或二次公开传播。

---

## 目录结构

```text
kaoshibao-export-skill/
├── README.md
├── LICENSE
├── .gitignore
├── skills/
│   └── kaoshibao-export/
│       ├── SKILL.md
│       └── scripts/
│           ├── extract_browser.js
│           └── decode_to_md.py
└── tests/
    └── test_decode_to_md.py
```

---

## 安装为 Antigravity Skill

将 `skills/kaoshibao-export/` 复制到全局或工作区 Skill 目录即可自动发现：

- **全局安装（所有项目生效）**：
  - Windows：`%USERPROFILE%\.gemini\config\skills\kaoshibao-export\`
  - macOS / Linux：`~/.gemini/config/skills/kaoshibao-export/`
- **单项目安装**：
  - `<你的项目根目录>/.agents/skills/kaoshibao-export/`

---

## 使用方式

### 方式一：AI 全自动模式（Windows + `windows-mcp`）
1. 在 Microsoft Edge 或 Chrome 中打开目标题库页面（如 `https://www.kaoshibao.com/ti/<paperId>/`）。
2. 直接告诉 Agent：*“帮我把这个考试宝题库转成 Markdown，我已经在浏览器里打开了”*。
3. Agent 会自动进入顺序练习、通过控制台批量加载题目、还原字体并输出 `.md` 文件。

### 方式二：手动半自动模式（任意系统 / 无需 MCP）
1. 在浏览器中打开目标题库，点击 **顺序练习** 进入 `/online/?paperId=...` 页面。
2. 按 `Ctrl+Shift+J`（macOS 为 `Cmd+Option+J`）打开控制台。
   - 若浏览器首次提示防粘贴警告，按提示输入 `允许粘贴`（或 `allow pasting`）并回车。
3. 粘贴并运行 [`skills/kaoshibao-export/scripts/extract_browser.js`](./skills/kaoshibao-export/scripts/extract_browser.js)。
4. 控制台输出 `KSB_EXPORT_DONE` 后，执行下方命令下载 JSON 文件：
   ```js
   (() => {
     const a = document.createElement('a');
     a.href = URL.createObjectURL(new Blob([JSON.stringify(window.__KSB_EXPORT__, null, 2)], { type: 'application/json' }));
     a.download = `ksb_${window.__KSB_EXPORT__.paperId || 'export'}.json`;
     a.click();
   })();
   ```
5. 使用 Python 3 运行解码转换脚本：
   ```bash
   # Windows（默认自动使用 C:\Windows\Fonts\msyh.ttc）
   py -3 skills/kaoshibao-export/scripts/decode_to_md.py \
     --input ksb_export.json \
     --output output/question_bank.md

   # macOS / Linux（需通过 --base-font 指定微软雅黑字体路径）
   python3 skills/kaoshibao-export/scripts/decode_to_md.py \
     --input ksb_export.json \
     --output output/question_bank.md \
     --base-font /path/to/msyh.ttc
   ```

### 可选参数
- `--group-by-type`：按题型（单选题 / 多选题 / 判断题等）分节输出
- `--fold-answers`：将答案与解析放入 `<details>` 折叠块中，方便自测刷题
- `--font-cache-dir <dir>`：指定下载的动态 `.ttf` 缓存目录
- `--allow-partial`：在遇到未完全加载或字形未匹配时不中断退出

---

## 输出效果示例（虚构示例题）

### 标准版
```markdown
### 1. 【单选题】以下哪一项是格律诗的基本要素之一？

- **A.** 韵律与平仄
- **B.** 自由分行
- **C.** 现代白话
- **D.** 散文节奏

**答案**：A
```

### 自测折叠版（`--fold-answers`）
```markdown
### 2. 【判断题】绝句通常由四句组成。

<details>
<summary>查看答案</summary>

**答案**：正确

</details>
```

---

## 运行单元测试

```bash
python3 -m unittest discover -s tests -v
```

---

## 常见问题

- **出现 `Unmatched glyphs` 报错**：脚本会自动打印对应 `.ttf` 的 `name` 元数据表。如果平台未来更换了底层字体（非 Microsoft YaHei），只需传入对应的新基座字体 `--base-font` 即可。
- **翻页未加载全部题目**：加载期间请保持考试宝标签页处于前台，避免浏览器自动休眠或刷新后台标签页清空 `window.__KSB_EXPORT__`。

## License

[MIT](./LICENSE)
