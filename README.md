# MinerU Translate

将 [MinerU](https://github.com/opendatalab/MinerU) 解析 PDF 后生成的 `layout.json` 进行整体中文翻译，**完整保留公式（行内 `$...$`、块级 `$$...$$`、LaTeX `\(...\)`）和排版坐标**，翻译完成后可直接放回 MinerU 客户端的项目文件夹中重新渲染，得到一份保留原始排版与公式的中文 PDF/网页。

## 功能特点

- 调用大模型（默认 DeepSeek）逐条翻译 `layout.json` 中的文本 span，跳过公式、图片、表格、代码块
- 翻译前用占位符保护公式内容，翻译后还原，避免公式被破坏或误译
- 内置提示词注入防护，过滤翻译结果中可能泄露的占位符
- 多线程并发请求 + 本地缓存（`translation_cache.json`），重复内容/中断后重跑不会重复计费
- 按学科选择术语风格（计算机/数学、物理、化学、生物医学、经济金融、通用学术、自定义）
- 附带 `tools/layout_to_markdown.py`，可将 `layout.json` 转成 Markdown 预览

## 文件结构

```
mineru_translate/
├── translate4.py              # 主程序：翻译 layout.json
├── tools/
│   └── layout_to_markdown.py  # 辅助工具：layout.json -> Markdown
├── requirements.txt           # Python 依赖
├── .gitignore
└── README.md
```

运行时会在项目根目录生成（均已加入 `.gitignore`，不会被提交）：
- `layout.json` —— 你从 MinerU 放进来的原始文件
- `translation_cache.json` —— 翻译缓存（文本 -> 译文）
- `layout_translated.json` —— 翻译结果

## 安装

```bash
pip install -r requirements.txt
```

## 使用步骤

1. 在 MinerU 客户端中打开要翻译的 PDF 解析结果页面
2. 找到该文档对应的项目文件夹，把里面的 `layout.json` 复制到本项目根目录（覆盖已有的 `layout.json`）
3. **删除该项目文件夹里的 `block_list` 文件**（否则 MinerU 重新加载时可能用旧数据覆盖你的翻译结果）
4. 运行：
   ```bash
   python translate4.py
   ```
5. 按提示选择学科（直接回车使用默认的计算机/数学），可选填写自定义翻译指令（例如术语统一规则）
6. 翻译完成后会在根目录生成 `layout_translated.json`
7. 将 `layout_translated.json` 拷贝回原 MinerU 项目文件夹，**改名为 `layout.json`**，覆盖原文件
8. 回到 MinerU 客户端刷新该文档即可看到中文翻译结果，公式与排版保持不变

也支持非交互方式直接传参，便于脚本化调用：

```bash
python translate4.py --subject 1 --custom-instruction "遇到 'spike' 统一译为 '尖峰'"
```

`--subject` 对应学科编号：`1` 计算机/数学，`2` 物理，`3` 化学，`4` 生物/医学，`5` 经济/金融，`6` 通用学术（编号 7 自定义学科仅支持交互输入，不支持命令行）。

## 配置 API Key（重要：不要把你的 Key 提交到 GitHub）

程序按以下优先级获取 DeepSeek API Key，**不会把 Key 写入任何文件**：

1. 命令行参数 `--api-key`
2. 环境变量 `DEEPSEEK_API_KEY`
3. 如果都没有，运行时会在终端提示你手动输入（仅本次进程内存中使用，不落盘）

推荐使用环境变量，这样以后每次运行都不用重新输入：

**Windows（PowerShell，当前会话临时生效）**
```powershell
$env:DEEPSEEK_API_KEY = "你的key"
python translate4.py
```

**Windows（PowerShell，永久写入用户环境变量）**
```powershell
[System.Environment]::SetEnvironmentVariable("DEEPSEEK_API_KEY", "你的key", "User")
```
设置后需要重新打开一个终端窗口才会生效。

**Windows（cmd）**
```cmd
set DEEPSEEK_API_KEY=你的key
python translate4.py
```

**macOS / Linux（bash/zsh，写入 `~/.bashrc` 或 `~/.zshrc` 可永久生效）**
```bash
export DEEPSEEK_API_KEY="你的key"
python translate4.py
```

> ⚠️ 不要把含有真实 Key 的命令、`.env` 文件或终端截图提交/粘贴到 GitHub 仓库、Issue 或 PR 里。`.gitignore` 已排除 `.env`，但环境变量本身只存在于你自己的系统中，不会出现在任何项目文件里，是最安全的方式。

## 辅助工具：layout.json 转 Markdown

```bash
python tools/layout_to_markdown.py layout.json output.md
```

可用于快速预览翻译前后的内容，不影响主流程。

## 注意事项

- `app.asar`、`app_extracted/` 是 MinerU 客户端本身解包出的参考文件，**不属于本项目代码**，已加入 `.gitignore`，不会被提交，也不需要随项目分发
- 默认模型为 DeepSeek，如需更换模型/接口，修改 `translate4.py` 顶部的 `API_URL` 与 `MODEL_NAME`
