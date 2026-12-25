# 考试宝题库导出 Markdown（Agent Skill / kaoshibao-export）

将网页版 **考试宝（`kaoshibao.com`）** 中个人已可正常浏览的公开/自有题库无损导出为整洁 Markdown（`.md`）笔记的跨平台 Agent Skill。

全面兼容 **Codex CLI**、**Claude Code**、**Antigravity**、**Cursor**、**OpenCode** 及任何遵循开放 **Agent Skills（`SKILL.md`）** 标准或支持脚本调用的 Agent / 工具流（含 Windows 原生、WSL、macOS、Linux）。

### 核心特点
- **跨 Agent 通用**：遵循开放 `Agent Skills` 标准，内置 3 种自适应模式（Browser/CDP MCP、Windows GUI MCP、零 MCP 通用回退）。
- **零第三方 Python 依赖**：仅用 Python 3 标准库解析 TrueType `cmap` / `loca` / `glyf` / `name` 表，无需安装 `fonttools` / `Pillow` / OCR。
- **100% 精确字体还原**：跳过 Hinting 指令直接比对矢量轮廓，精确还原考试宝动态微软雅黑子集字体（支持 Windows 与 WSL 自动探测 `msyh.ttc`）。
- **灵活输出格式**：支持原序导出、按题型分组（`--group-by-type`）、折叠答案自测刷题版（`--fold-answers`）。

> **免责声明 / Disclaimer**
> - 本项目仅用于**个人学习资料的本地离线笔记整理与复习**。
> - 脚本仅读取用户在浏览器中已合法可见的题干、选项、答案与公开解析，**不破解 VIP/付费内容，不绕过登录认证或人机验证**。
> - 请遵守目标平台的服务条款与著作权法规，严禁将导出的受版权保护题库用于商业用途或二次公开传播。

---

## 快速安装（支持多款 AI Agent）

### 方式一：使用 `skills` CLI 一键安装（推荐）
```bash
# 安装到 Codex
npx skills add jianzhichangkong/kaoshibao-export-skill -a codex

# 安装到 Claude Code
npx skills add jianzhichangkong/kaoshibao-export-skill -a claude-code

# 安装到全部已检测 Agent
npx skills add jianzhichangkong/kaoshibao-export-skill
```

### 方式二：手动复制到对应 Skill 目录
将本仓库中的 `skills/kaoshibao-export/` 目录复制到你所用工具的 Skills 路径即可自动生效：

| Agent / 工具 | 全局目录（所有项目生效） | 项目级目录（当前仓库生效） |
| :--- | :--- | :--- |
| **Codex CLI** | `~/.codex/skills/kaoshibao-export/` | `.agents/skills/kaoshibao-export/` |
| **Claude Code** | `~/.claude/skills/kaoshibao-export/` | `.claude/skills/kaoshibao-export/` |
| **Antigravity** | `~/.gemini/config/skills/kaoshibao-export/` | `.agents/skills/kaoshibao-export/` |
| **Cursor / OpenCode / 其他** | 对应全局 `skills/` 目录 | `.agents/skills/kaoshibao-export/` |

> 如果你使用其他自定义 Agent 或纯命令行流程，也可以直接调用 `skills/kaoshibao-export/scripts/` 下的两个独立脚本，无需依赖任何 Agent 框架。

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

## 使用方式

### 模式 A / B：AI Agent 自动提取（配合 Browser / CDP MCP 或 `windows-mcp`）
1. 在 Edge 或 Chrome 中打开考试宝题库页面（如 `https://www.kaoshibao.com/ti/<paperId>/`）。
2. 直接告诉你的 Agent（Codex / Claude Code / Antigravity 等）：
   > “帮我把这个考试宝题库转成 Markdown，我已经在浏览器里打开了”
3. Agent 会自动按当前环境选择 `chrome-devtools` / `playwright` MCP、`windows-mcp` 或引导模式完成抓取、字体还原与 Markdown 生成。

### 模式 C：零 MCP 通用模式（任意系统 / 任意 Agent 均可直接运行）
1. 在浏览器中打开目标题库，点击 **顺序练习** 进入 `/online/?paperId=...` 页面。
2. 按 `Ctrl+Shift+J`（macOS 为 `Cmd+Option+J`）打开控制台。
   - 若首次粘贴被浏览器拦截，按提示输入 `允许粘贴`（英文界面为 `allow pasting`）并回车。
3. 粘贴并运行 [`skills/kaoshibao-export/scripts/extract_browser.js`](./skills/kaoshibao-export/scripts/extract_browser.js)。
4. 控制台输出 `KSB_EXPORT_DONE` 后，在控制台执行下方命令保存 JSON：
   ```js
   (() => {
     const a = document.createElement('a');
     a.href = URL.createObjectURL(new Blob([JSON.stringify(window.__KSB_EXPORT__, null, 2)], { type: 'application/json' }));
     a.download = `ksb_${window.__KSB_EXPORT__.paperId || 'export'}.json`;
     a.click();
   })();
   ```
5. 运行零依赖解码脚本转换为 Markdown：
   ```bash
   # Windows（自动使用 C:\Windows\Fonts\msyh.ttc）
   py -3 skills/kaoshibao-export/scripts/decode_to_md.py \
     --input ksb_export.json \
     --output output/question_bank.md

   # WSL（自动探测 /mnt/c/Windows/Fonts/msyh.ttc，无需额外参数）
   python3 skills/kaoshibao-export/scripts/decode_to_md.py \
     --input ksb_export.json \
     --output output/question_bank.md

   # macOS / 原生 Linux（通过 --base-font 指定微软雅黑字体文件）
   python3 skills/kaoshibao-export/scripts/decode_to_md.py \
     --input ksb_export.json \
     --output output/question_bank.md \
     --base-font /path/to/msyh.ttc
   ```

### 可选参数
- `--group-by-type`：按题型（单选题 / 多选题 / 判断题等）分节输出
- `--fold-answers`：将答案与解析放入 `<details>` 折叠块中，方便自测刷题
- `--base-font <path>`：手动指定微软雅黑（`msyh.ttc` / `msyh.ttf`）路径
- `--font-cache-dir <dir>`：指定下载的动态 `.ttf` 缓存目录
- `--allow-partial`：遇到未完全加载或字形未匹配时不中断退出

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
