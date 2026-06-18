"""
MinerU layout.json → Markdown 转换工具
用法：python layout_to_markdown.py <layout.json路径> <输出.md路径>
示例：python layout_to_markdown.py my_file_layout.json output.md

支持的 block 类型：
  title / text / list / image / table / interline_equation
支持的 span 类型：
  text / inline_equation / interline_equation / image / table
"""

import json
import sys
import os
import re


def html_table_to_markdown(html: str) -> str:
    """把 <table>...</table> 的 HTML 转成 Markdown 表格"""
    rows = re.findall(r"<tr>(.*?)</tr>", html, re.DOTALL | re.IGNORECASE)
    if not rows:
        return html

    md_rows = []
    is_first_row = True
    for row in rows:
        cells = re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.DOTALL | re.IGNORECASE)
        cells = [re.sub(r"<[^>]+>", "", c).strip().replace("\n", " ").replace("|", "\\|") for c in cells]
        if not cells:
            continue
        md_rows.append("| " + " | ".join(cells) + " |")
        if is_first_row:
            md_rows.append("| " + " | ".join(["---"] * len(cells)) + " |")
            is_first_row = False

    return "\n".join(md_rows)


def get_text_from_lines(lines: list) -> str:
    """遍历 lines → spans，text 直接拼，inline_equation 用 $...$ 包裹"""
    result = []
    for line in lines:
        line_parts = []
        for span in line.get("spans", []):
            stype = span.get("type", "")
            content = span.get("content", "").strip()
            if stype == "text" and content:
                line_parts.append(content)
            elif stype == "inline_equation":
                if content:
                    line_parts.append(f"${content}$")
        if line_parts:
            result.append(" ".join(line_parts))
    return "\n".join(result)


def block_to_markdown(block: dict, max_h: float, min_h: float) -> str:
    btype = block.get("type", "")

    # ── 标题 ──
    if btype == "title":
        text = get_text_from_lines(block.get("lines", []))
        if not text.strip():
            return ""
        bbox = block.get("bbox", [0, 0, 0, 0])
        height = bbox[3] - bbox[1] if len(bbox) >= 4 else 0
        level = 2
        if max_h > 0:
            mid_h = (max_h + min_h) / 2
            if height >= max_h * 0.9:
                level = 1
            elif height >= mid_h:
                level = 2
            else:
                level = 3
        return "#" * level + " " + text.replace("\n", " ")

    # ── 正文 ──
    elif btype == "text":
        return get_text_from_lines(block.get("lines", []))

    # ── 列表 ──
    elif btype == "list":
        lines_out = []
        for sub_block in block.get("blocks", []):
            text = get_text_from_lines(sub_block.get("lines", []))
            if text.strip():
                stripped = text.strip()
                if stripped and stripped[0].isdigit() and len(stripped) > 1 and stripped[1] in ".、)":
                    lines_out.append(stripped)
                else:
                    lines_out.append("- " + stripped)
        return "\n".join(lines_out)

    # ── 图片 ──
    elif btype == "image":
        parts = []
        for sub_block in block.get("blocks", []):
            sub_btype = sub_block.get("type", "")
            if sub_btype == "image_body":
                for line in sub_block.get("lines", []):
                    for span in line.get("spans", []):
                        if span.get("type") == "image":
                            img_path = span.get("image_path", "")
                            if img_path:
                                parts.append(f"![图片]({img_path})")
            elif sub_btype in ("image_caption", "text"):
                caption = get_text_from_lines(sub_block.get("lines", []))
                if caption.strip():
                    parts.append(f"*{caption.strip()}*")
        return "\n\n".join(parts)

    # ── 表格 ──
    elif btype == "table":
        parts = []
        for sub_block in block.get("blocks", []):
            sub_btype = sub_block.get("type", "")
            if sub_btype == "table_caption":
                caption = get_text_from_lines(sub_block.get("lines", []))
                if caption.strip():
                    parts.append(f"**{caption.strip()}**")
            elif sub_btype == "table_body":
                for line in sub_block.get("lines", []):
                    for span in line.get("spans", []):
                        if span.get("type") == "table":
                            html = span.get("html", "")
                            if html:
                                parts.append(html_table_to_markdown(html))
                            else:
                                img_path = span.get("image_path", "")
                                if img_path:
                                    parts.append(f"![表格]({img_path})")
        return "\n\n".join(parts)

    # ── 块级公式 ──
    elif btype == "interline_equation":
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                if span.get("type") == "interline_equation":
                    content = span.get("content", "").strip()
                    if content:
                        return f"$$\n{content}\n$$"
                    img_path = span.get("image_path", "")
                    if img_path:
                        return f"![公式]({img_path})"
        return ""

    return ""



def _vertical_gap(block_a: dict, block_b: dict) -> float:
    a_bbox = block_a.get("bbox", [0, 0, 0, 0])
    b_bbox = block_b.get("bbox", [0, 0, 0, 0])
    return b_bbox[1] - a_bbox[3]


def _block_height(block: dict) -> float:
    bbox = block.get("bbox", [0, 0, 12, 12])
    h = bbox[3] - bbox[1]
    return h if h > 0 else 12


def collect_title_sizes(pages: list) -> list:
    sizes = []
    for page in pages:
        for block in page.get("para_blocks", []):
            if block.get("type") == "title":
                bbox = block.get("bbox", [0, 0, 0, 0])
                if len(bbox) >= 4:
                    sizes.append(bbox[3] - bbox[1])
    return sizes


def layout_json_to_markdown(json_path: str, output_path: str):
    try:
        with open(json_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        print(f"❌ JSON 解析失败：{e}")
        return

    pages = data.get("pdf_info", [])
    if not pages:
        print("❌ 没有找到 pdf_info 字段，请确认是 layout.json 文件")
        return

    title_sizes = collect_title_sizes(pages)
    max_h = max(title_sizes) if title_sizes else 0
    min_h = min(title_sizes) if title_sizes else 0
    md_parts = []

    for page in pages:
        blocks = page.get("para_blocks", [])
        for i, block in enumerate(blocks):
            md = block_to_markdown(block, max_h, min_h)
            if not md.strip():
                continue

            if md_parts:
                prev_block = blocks[i - 1] if i > 0 else None
                cur_type = block.get("type", "")
                prev_type = prev_block.get("type", "") if prev_block else ""

                # 标题、表格、图片、公式前后始终保留空行
                if cur_type in ("title", "table", "image", "interline_equation") or \
                   prev_type in ("title", "table", "image", "interline_equation"):
                    md_parts.append("\n\n" + md)
                else:
                    # 纵向间距小于1.5倍行高则视为同段，用单换行
                    gap = _vertical_gap(prev_block, block) if prev_block else 999
                    line_h = _block_height(block)
                    if gap < line_h * 1.2:
                        md_parts.append("\n" + md)
                    else:
                        md_parts.append("\n\n" + md)
            else:
                md_parts.append(md)

    final_md = "".join(md_parts)

    output_dir = os.path.dirname(output_path)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(final_md)

    print(f"✅ 转换完成！共处理 {len(pages)} 页")
    print(f"📄 输出文件：{output_path}")


if __name__ == "__main__":
    if len(sys.argv) >= 3:
        json_path = sys.argv[1]
        output_path = sys.argv[2]
    elif len(sys.argv) == 2:
        json_path = sys.argv[1]
        output_path = json_path.replace(".json", ".md")
    else:
        script_dir = os.path.dirname(os.path.abspath(__file__))
        json_path = os.path.join(script_dir, "layout.json")
        if not os.path.exists(json_path):
            json_path = os.path.join(os.getcwd(), "layout.json")
        if not os.path.exists(json_path):
            print("❌ 未找到 layout.json（已查找脚本目录和当前工作目录）")
            print("用法：python layout_to_markdown.py <layout.json路径> [输出.md路径]")
            sys.exit(1)
        output_path = os.path.join(os.path.dirname(json_path), "layout.md")
        print(f"🔍 自动检测到：layout.json")
        print(f"📄 输出路径：{output_path}")

    if not os.path.exists(json_path):
        print(f"❌ 找不到文件：{json_path}")
        sys.exit(1)

    layout_json_to_markdown(json_path, output_path)