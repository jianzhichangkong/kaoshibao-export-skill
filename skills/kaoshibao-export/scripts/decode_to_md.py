#!/usr/bin/env python3
"""Decode Kaoshibao exported JSON (including dynamic TTF font obfuscation) into Markdown.

Zero external dependencies: uses only Python 3 standard library to parse TrueType
`cmap`, `loca`, `glyf`, and `name` tables and match vector contour geometry
(skipping hinting instructions) against a local Microsoft YaHei font file.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import struct
import sys
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

FONT_CDN_TEMPLATE = "https://resource-cdn.kaoshibao.com/fonts/{font_name}.ttf"
DEFAULT_BASE_FONT_CANDIDATES = (
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\msyh.ttf",
    "/mnt/c/Windows/Fonts/msyh.ttc",
    "/mnt/c/Windows/Fonts/msyh.ttf",
)
DEFAULT_TYPE_NAMES = {
    "1": "单选题",
    "2": "多选题",
    "3": "判断题",
    "4": "填空题",
    "5": "简答题",
    "9": "案例分析",
    "10": "绘图题",
    "11": "论述题",
    "12": "计算题",
    "14": "不定项选择题",
    "15": "排序题",
    "16": "连线题",
    "21": "名词解释",
    "22": "翻译题",
    "23": "作文题",
    "24": "阅读理解",
    "25": "材料题",
}


def parse_glyf_contours(gb: bytes) -> tuple | None:
    """Extract hinting-independent contour geometry from a TrueType `glyf` record."""
    if not gb or len(gb) < 10:
        return None
    n_contours, x_min, y_min, x_max, y_max = struct.unpack(">hhhhh", gb[:10])
    if n_contours <= 0:
        return ("composite", n_contours, x_min, y_min, x_max, y_max)

    end_pts = struct.unpack(f">{n_contours}H", gb[10 : 10 + 2 * n_contours])
    pos = 10 + 2 * n_contours
    inst_len = struct.unpack(">H", gb[pos : pos + 2])[0]
    pos += 2 + inst_len  # Skip hinting instructions so subsets match system fonts 1:1

    num_pts = end_pts[-1] + 1
    flags: list[int] = []
    while len(flags) < num_pts:
        fl = gb[pos]
        pos += 1
        flags.append(fl)
        if fl & 0x08:  # Repeat flag
            rep = gb[pos]
            pos += 1
            flags.extend([fl] * rep)

    xs: list[int] = []
    x = 0
    for fl in flags:
        if fl & 0x02:
            dx = gb[pos]
            pos += 1
            x += dx if (fl & 0x10) else -dx
        elif not (fl & 0x10):
            dx = struct.unpack(">h", gb[pos : pos + 2])[0]
            pos += 2
            x += dx
        xs.append(x)

    ys: list[int] = []
    y = 0
    for fl in flags:
        if fl & 0x04:
            dy = gb[pos]
            pos += 1
            y += dy if (fl & 0x20) else -dy
        elif not (fl & 0x20):
            dy = struct.unpack(">h", gb[pos : pos + 2])[0]
            pos += 2
            y += dy
        ys.append(y)

    on_curve = tuple(fl & 0x01 for fl in flags)
    return (end_pts, tuple(xs), tuple(ys), on_curve)


def _read_ttf_tables(data: bytes, offset: int = 0) -> dict[str, tuple[int, int]]:
    _, num_tables = struct.unpack(">IH", data[offset : offset + 6])
    tables: dict[str, tuple[int, int]] = {}
    for i in range(num_tables):
        tag, _, off, length = struct.unpack(
            ">4sIII", data[offset + 12 + i * 16 : offset + 28 + i * 16]
        )
        tables[tag.decode("ascii", "replace")] = (off, length)
    return tables


def read_ttf_name_records(data: bytes, offset: int = 0) -> dict[int, str]:
    """Read human-readable font metadata from the TrueType `name` table for diagnostics."""
    tables = _read_ttf_tables(data, offset)
    if "name" not in tables:
        return {}
    off, _ = tables["name"]
    _, count, str_off = struct.unpack(">HHH", data[off : off + 6])
    names: dict[int, str] = {}
    for i in range(count):
        pid, _, _, nid, slen, soff = struct.unpack(
            ">HHHHHH", data[off + 6 + i * 12 : off + 18 + i * 12]
        )
        raw = data[off + str_off + soff : off + str_off + soff + slen]
        try:
            txt = raw.decode("utf-16-be") if pid in (0, 3) else raw.decode("latin1")
        except Exception:
            continue
        if nid not in names or pid == 3:
            names[nid] = txt
    return names


def load_ttf_contours(data: bytes, font_index: int = 0) -> dict[int, tuple]:
    """Load Unicode codepoint -> glyph contour signature from a `.ttf` or `.ttc` binary."""
    offset = 0
    if data[:4] == b"ttcf":
        _, _, num_fonts = struct.unpack(">4sII", data[:12])
        if font_index >= num_fonts:
            raise ValueError(f"font_index {font_index} out of range (num_fonts={num_fonts})")
        offsets = struct.unpack(f">{num_fonts}I", data[12 : 12 + 4 * num_fonts])
        offset = offsets[font_index]

    tables = _read_ttf_tables(data, offset)
    loc_fmt = struct.unpack(">H", data[tables["head"][0] + 50 : tables["head"][0] + 52])[0]
    num_glyphs = struct.unpack(">H", data[tables["maxp"][0] + 4 : tables["maxp"][0] + 6])[0]
    loca_off = tables["loca"][0]

    if loc_fmt == 0:
        locs = [
            x * 2
            for x in struct.unpack(
                f">{num_glyphs + 1}H", data[loca_off : loca_off + 2 * (num_glyphs + 1)]
            )
        ]
    else:
        locs = list(
            struct.unpack(
                f">{num_glyphs + 1}I", data[loca_off : loca_off + 4 * (num_glyphs + 1)]
            )
        )

    glyf_off = tables["glyf"][0]
    cmap_off = tables["cmap"][0]
    _, num_sub = struct.unpack(">HH", data[cmap_off : cmap_off + 4])

    c2g: dict[int, int] = {}
    for i in range(num_sub):
        _, _, sub_off = struct.unpack(
            ">HHI", data[cmap_off + 4 + i * 8 : cmap_off + 12 + i * 8]
        )
        st = cmap_off + sub_off
        fmt = struct.unpack(">H", data[st : st + 2])[0]
        if fmt == 4:
            seg_count = struct.unpack(">H", data[st + 6 : st + 8])[0] // 2
            end_codes = struct.unpack(f">{seg_count}H", data[st + 14 : st + 14 + 2 * seg_count])
            start_codes = struct.unpack(
                f">{seg_count}H", data[st + 16 + 2 * seg_count : st + 16 + 4 * seg_count]
            )
            id_deltas = struct.unpack(
                f">{seg_count}h", data[st + 16 + 4 * seg_count : st + 16 + 6 * seg_count]
            )
            iro_pos = st + 16 + 6 * seg_count
            id_range_offs = struct.unpack(f">{seg_count}H", data[iro_pos : iro_pos + 2 * seg_count])
            for s in range(seg_count):
                if start_codes[s] == 0xFFFF:
                    continue
                for cp in range(start_codes[s], end_codes[s] + 1):
                    if id_range_offs[s] == 0:
                        gid = (cp + id_deltas[s]) & 0xFFFF
                    else:
                        addr = iro_pos + 2 * s + id_range_offs[s] + 2 * (cp - start_codes[s])
                        gid = struct.unpack(">H", data[addr : addr + 2])[0]
                        if gid != 0:
                            gid = (gid + id_deltas[s]) & 0xFFFF
                    if gid:
                        c2g[cp] = gid
        elif fmt == 12:
            n_groups = struct.unpack(">I", data[st + 12 : st + 16])[0]
            for g in range(n_groups):
                s0, e0, sg = struct.unpack(">III", data[st + 16 + g * 12 : st + 28 + g * 12])
                for cp in range(s0, e0 + 1):
                    c2g[cp] = sg + (cp - s0)

    out: dict[int, tuple] = {}
    for cp, gid in c2g.items():
        if gid < num_glyphs:
            sig = parse_glyf_contours(data[glyf_off + locs[gid] : glyf_off + locs[gid + 1]])
            if sig is not None:
                out[cp] = sig
    return out


def build_base_reverse_index(base_font_path: Path, font_index: int = 0) -> dict[tuple, list[str]]:
    raw = base_font_path.read_bytes()
    contours = load_ttf_contours(raw, font_index=font_index)
    rev: dict[tuple, list[str]] = defaultdict(list)
    for cp, sig in contours.items():
        rev[sig].append(chr(cp))
    return rev


def build_font_char_map(
    obf_ttf_bytes: bytes, base_rev: dict[tuple, list[str]]
) -> tuple[dict[str, str], list[str], list[tuple[str, list[str], str]]]:
    obf = load_ttf_contours(obf_ttf_bytes)
    mapping: dict[str, str] = {}
    unmatched: list[str] = []
    ambiguous: list[tuple[str, list[str], str]] = []
    for cp, sig in obf.items():
        cands = base_rev.get(sig)
        if not cands:
            unmatched.append(chr(cp))
            continue
        cjk = [c for c in cands if 0x4E00 <= ord(c) <= 0x9FFF]
        chosen = cjk[0] if cjk else cands[0]
        if len(cands) > 1:
            ambiguous.append((chr(cp), cands, chosen))
        mapping[chr(cp)] = chosen
    return mapping, unmatched, ambiguous


def clean_text(text: str | None) -> str:
    if not text:
        return ""
    prev = None
    cur = text
    while prev != cur:
        prev = cur
        cur = html.unescape(cur)
    return cur.replace("\u00a0", " ").replace("\r\n", "\n").replace("\r", "\n").strip()


def clean_html_text(text: str | None) -> str:
    if not text:
        return ""
    cur = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
    cur = re.sub(r"</p>\s*<p[^>]*>", "\n", cur, flags=re.IGNORECASE)
    cur = re.sub(r"<[^>]+>", "", cur)
    return clean_text(cur)


def decode_question_text(text: str | None, font_name: str | None, font_maps: dict[str, dict[str, str]]) -> str:
    cleaned = clean_html_text(text)
    mp = font_maps.get(font_name or "", {})
    return "".join(mp.get(ch, ch) for ch in cleaned)


def parse_options(raw_options: Any) -> list[dict[str, str]]:
    if not raw_options:
        return []
    if isinstance(raw_options, str):
        try:
            parsed = json.loads(raw_options)
        except json.JSONDecodeError:
            return []
    elif isinstance(raw_options, list):
        parsed = raw_options
    else:
        return []
    return [o for o in parsed if isinstance(o, dict)]


def collect_image_urls(item: dict[str, Any], field_str: str, field_list: str) -> list[str]:
    urls: list[str] = []
    raw_str = (item.get(field_str) or "").strip()
    if raw_str:
        for part in re.split(r"[,;\s]+", raw_str):
            if part.startswith("http"):
                urls.append(part)
    raw_list = item.get(field_list) or []
    if isinstance(raw_list, list):
        for entry in raw_list:
            if isinstance(entry, str) and entry.startswith("http") and entry not in urls:
                urls.append(entry)
    return urls


def render_question_block(
    it: dict[str, Any],
    font_maps: dict[str, dict[str, str]],
    type_names: dict[str, str],
    fold_answers: bool = False,
) -> tuple[list[str], list[tuple[int, str, str]]]:
    idx = it["idx"]
    qt = str(it.get("qtype", ""))
    qt_label = type_names.get(qt) or it.get("type_name") or f"题型{qt}"
    q_text = decode_question_text(it.get("question"), it.get("special_font"), font_maps)

    entity_re = re.compile(r"&[a-zA-Z0-9#]+;")
    warnings: list[tuple[int, str, str]] = []
    if entity_re.search(q_text):
        warnings.append((idx, "question", q_text))

    opts = parse_options(it.get("options"))
    ans_raw = clean_text(it.get("answer"))
    analysis = clean_html_text(it.get("analysis"))
    q_imgs = collect_image_urls(it, "question_images", "ques_imgs")
    a_imgs = collect_image_urls(it, "answer_images", "ans_img")

    lines: list[str] = []
    q_heading = q_text.replace("\n", "  \n")
    lines.append(f"### {idx}. 【{qt_label}】{q_heading}")
    lines.append("")

    for img_url in q_imgs:
        lines.append(f"![]({img_url})")
    if q_imgs:
        lines.append("")

    if qt == "3":
        opt_map = {str(o.get("Key", "")): clean_html_text(o.get("Value")) for o in opts}
        ans_display = opt_map.get(ans_raw, ans_raw)
    else:
        for o in opts:
            val = clean_html_text(o.get("Value"))
            if entity_re.search(val):
                warnings.append((idx, f"opt_{o.get('Key')}", val))
            lines.append(f"- **{o.get('Key', '')}.** {val}")
        if opts:
            lines.append("")
        ans_display = ans_raw

    ans_lines: list[str] = [f"**答案**：{ans_display}"]
    if analysis:
        ans_lines.append("")
        ans_lines.append(f"**解析**：{analysis}")
    for img_url in a_imgs:
        ans_lines.append("")
        ans_lines.append(f"![]({img_url})")

    if fold_answers:
        lines.append("<details>")
        lines.append("<summary>查看答案</summary>")
        lines.append("")
        lines.extend(ans_lines)
        lines.append("")
        lines.append("</details>")
    else:
        lines.extend(ans_lines)

    lines.append("")
    return lines, warnings


def generate_markdown(
    data: dict[str, Any],
    font_maps: dict[str, dict[str, str]],
    group_by_type: bool = False,
    fold_answers: bool = False,
) -> tuple[str, list[tuple[int, str, str]]]:
    items = data.get("items", [])
    type_names = {**DEFAULT_TYPE_NAMES, **(data.get("types") or {})}
    counts = Counter(str(x.get("qtype", "")) for x in items)

    lines: list[str] = []
    title = clean_text(data.get("title") or "考试宝题库")
    paper_id = str(data.get("paperId") or "").strip()

    lines.append(f"# {title}")
    lines.append("")
    if paper_id:
        lines.append(f"- **来源**：https://www.kaoshibao.com/ti/{paper_id}/")
    summary_parts = [
        f"{type_names.get(qt, qt)} {cnt} 题"
        for qt, cnt in sorted(counts.items(), key=lambda kv: int(kv[0]) if kv[0].isdigit() else 999)
    ]
    lines.append(f"- **总题数**：{len(items)} 题（{'、'.join(summary_parts)}）")
    lines.append("")
    lines.append("---")
    lines.append("")

    all_warnings: list[tuple[int, str, str]] = []
    if group_by_type:
        grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for it in items:
            grouped[str(it.get("qtype", ""))].append(it)
        for qt in sorted(grouped.keys(), key=lambda k: int(k) if k.isdigit() else 999):
            qt_label = type_names.get(qt, f"题型{qt}")
            lines.append(f"## {qt_label}（{len(grouped[qt])} 题）")
            lines.append("")
            for it in grouped[qt]:
                block, warns = render_question_block(it, font_maps, type_names, fold_answers)
                lines.extend(block)
                all_warnings.extend(warns)
    else:
        for it in items:
            block, warns = render_question_block(it, font_maps, type_names, fold_answers)
            lines.extend(block)
            all_warnings.extend(warns)

    return "\n".join(lines), all_warnings


def find_default_base_font(candidates: tuple[str, ...] = DEFAULT_BASE_FONT_CANDIDATES) -> Path | None:
    """Auto-detect Microsoft YaHei on native Windows or WSL."""
    for candidate in candidates:
        p = Path(candidate)
        if p.exists():
            return p
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Decode Kaoshibao exported JSON with dynamic TTF fonts into clean Markdown."
    )
    parser.add_argument("--input", "-i", required=True, help="Path to ksb_export.json")
    parser.add_argument("--output", "-o", required=True, help="Output Markdown (.md) path")
    parser.add_argument(
        "--base-font",
        default=None,
        help="Path to Microsoft YaHei font (.ttc/.ttf). Auto-detected on Windows and WSL (/mnt/c/Windows/Fonts/msyh.ttc).",
    )
    parser.add_argument(
        "--font-cache-dir",
        default=None,
        help="Directory to cache downloaded Kaoshibao .ttf files (defaults to input JSON directory).",
    )
    parser.add_argument("--group-by-type", action="store_true", help="Group output by question type.")
    parser.add_argument("--fold-answers", action="store_true", help="Wrap answers in <details> blocks.")
    parser.add_argument("--no-download", action="store_true", help="Do not download missing .ttf files.")
    parser.add_argument(
        "--allow-partial",
        action="store_true",
        help="Do not fail if unmatched glyphs or incomplete question counts are detected.",
    )
    args = parser.parse_args(argv)

    input_path = Path(args.input)
    output_path = Path(args.output)
    cache_dir = Path(args.font_cache_dir) if args.font_cache_dir else input_path.parent
    cache_dir.mkdir(parents=True, exist_ok=True)

    data = json.loads(input_path.read_text(encoding="utf-8-sig"))
    items = data.get("items", [])
    fonts = [f for f in (data.get("fonts") or []) if f]

    loaded = sum(1 for x in items if x.get("question"))
    total = data.get("total", len(items))
    print(f"Loaded questions: {loaded} / {total}")
    if loaded != total and not args.allow_partial:
        print(f"ERROR: Incomplete export ({loaded}/{total}). Pass --allow-partial to override.", file=sys.stderr)
        return 2

    font_maps: dict[str, dict[str, str]] = {}
    if fonts:
        base_font = Path(args.base_font) if args.base_font else find_default_base_font()
        if base_font is None or not base_font.exists():
            tried = args.base_font or ", ".join(DEFAULT_BASE_FONT_CANDIDATES)
            print(
                f"ERROR: Base font not found (checked: {tried}). "
                "On macOS/Linux, pass --base-font /path/to/msyh.ttc (or msyh.ttf).",
                file=sys.stderr,
            )
            return 2
        base_rev = build_base_reverse_index(base_font, font_index=0)
        for fn in fonts:
            ttf_path = cache_dir / f"{fn}.ttf"
            if not ttf_path.exists():
                if args.no_download:
                    print(f"ERROR: Missing cached font {ttf_path} (--no-download set).", file=sys.stderr)
                    return 2
                url = FONT_CDN_TEMPLATE.format(font_name=fn)
                print(f"Downloading font: {url}")
                urllib.request.urlretrieve(url, ttf_path)
            raw_ttf = ttf_path.read_bytes()
            mp, unmatched, ambiguous = build_font_char_map(raw_ttf, base_rev)
            print(f"Font {fn}: {len(mp)}/{len(mp) + len(unmatched)} matched, ambiguous={len(ambiguous)}")
            if unmatched:
                names = read_ttf_name_records(raw_ttf)
                print(f"  WARNING: Unmatched glyphs ({len(unmatched)}): {unmatched[:20]}", file=sys.stderr)
                print(f"  Font metadata (name table): {names}", file=sys.stderr)
                if not args.allow_partial:
                    return 3
            font_maps[fn] = mp

    md_text, entity_warnings = generate_markdown(
        data,
        font_maps=font_maps,
        group_by_type=args.group_by_type,
        fold_answers=args.fold_answers,
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(md_text, encoding="utf-8")

    missing_ans = [x["idx"] for x in items if not clean_text(x.get("answer"))]
    print(f"Saved Markdown: {output_path} ({output_path.stat().st_size} bytes)")
    print(f"Missing answers: {len(missing_ans)} | Leftover HTML entity warnings: {len(entity_warnings)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
