#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
翻頁書冊目錄自動建置腳本 (build_catalog.py)

功能：
1. 自動掃描 books/ 資料夾內的所有子資料夾。
2. 依子資料夾名稱「類型_規格_書名」解析 type、spec、title（不符合格式時套用預設值）。
3. 讀取子資料夾內選填的 meta.json（description、subsidyUnit、executingUnit、publishingUnit）。
4. 將子資料夾內的 JPG、PNG 圖片壓縮並轉存為 WebP（寬度上限 1600px，品質 82）；若同名 .webp 已存在則跳過。
5. 依檔名自然數字順序（1.webp, 2.webp ... 10.webp）排序圖片路徑，於根目錄生成並覆寫 books.json。
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

try:
    from PIL import Image, ImageOps
except ImportError:
    print(
        "[錯誤] 找不到 Pillow 套件 (PIL)。請先安裝 Pillow 後再執行本腳本。",
        file=sys.stderr,
    )
    sys.exit(1)

# 專案路徑與轉檔參數設定
ROOT_DIR = Path(__file__).resolve().parent
BOOKS_DIR = ROOT_DIR / "books"
OUTPUT_JSON = ROOT_DIR / "books.json"

MAX_WIDTH = 1600
WEBP_QUALITY = 82

VALID_TYPES = {"導覽手冊", "繪本"}
TYPE_ALIASES = {
    "導覽手冊": "導覽手冊",
    "互動手冊": "導覽手冊",
    "手冊": "導覽手冊",
    "繪本": "繪本",
    "生態繪本": "繪本",
}
VALID_SPECS = {
    "A4": "A4",
    "A5": "A5",
    "正方形": "正方形",
}
DEFAULT_TYPE = "導覽手冊"
DEFAULT_SPEC = "A4"

RASTER_TO_CONVERT_EXTS = {".jpg", ".jpeg", ".png"}
RESAMPLING_FILTER = getattr(Image, "Resampling", Image).LANCZOS


def natural_sort_key(name: str) -> tuple[list[int | str], str]:
    """產生自然數字排序鍵值，確保 1.webp, 2.webp ... 10.webp 按數值順序排列。"""
    parts: list[int | str] = [
        int(chunk) if chunk.isdigit() else chunk.lower()
        for chunk in re.split(r"(\d+)", name)
    ]
    return (parts, name.lower())


def parse_folder_name(folder_name: str) -> tuple[str, str, str]:
    """
    依照「類型_規格_書名」解析子資料夾名稱（相容舊名「互動手冊／生態繪本」並自動轉為「導覽手冊／繪本」）。
    若不符合格式，預設回傳 ('導覽手冊', 'A4', folder_name)。
    """
    parts = folder_name.split("_", 2)
    if len(parts) == 3:
        raw_type = parts[0].strip()
        raw_spec = parts[1].strip()
        raw_title = parts[2].strip()
        norm_type = TYPE_ALIASES.get(raw_type)
        norm_spec = VALID_SPECS.get(raw_spec.upper()) or VALID_SPECS.get(raw_spec)

        if norm_type and norm_spec and raw_title:
            return norm_type, norm_spec, raw_title

    return DEFAULT_TYPE, DEFAULT_SPEC, folder_name


def load_meta_json(book_dir: Path) -> dict[str, Any]:
    """讀取子資料夾內選填的 meta.json 欄位（支援雲端後台同步的覆寫設定與下架標記）。"""
    meta_fields: dict[str, Any] = {
        "title": "",
        "type": "",
        "spec": "",
        "description": "",
        "subsidyUnit": "",
        "executingUnit": "",
        "publishingUnit": "",
        "hidden": False,
        "pages": None,
    }
    meta_path = book_dir / "meta.json"
    if not meta_path.is_file():
        return meta_fields

    try:
        with meta_path.open("r", encoding="utf-8-sig") as f:
            data = json.load(f)
        if isinstance(data, dict):
            for key in (
                "title",
                "type",
                "spec",
                "description",
                "subsidyUnit",
                "executingUnit",
                "publishingUnit",
            ):
                val = data.get(key)
                if val is not None:
                    meta_fields[key] = str(val).strip()
            if isinstance(data.get("hidden"), bool):
                meta_fields["hidden"] = data["hidden"]
            if isinstance(data.get("pages"), list):
                meta_fields["pages"] = [
                    str(p).strip() for p in data["pages"] if str(p).strip()
                ]
        else:
            print(f"  [警告] {meta_path.relative_to(ROOT_DIR)} 內容不是 JSON 物件，已略過。")
    except Exception as exc:
        print(f"  [警告] 讀取 {meta_path.relative_to(ROOT_DIR)} 失敗：{exc}")

    return meta_fields


def convert_image_to_webp(src_path: Path, dst_path: Path) -> bool:
    """將單張 JPG/PNG 圖片等比例縮放（寬度上限 1600px）並壓縮轉存為 WebP（品質 82）。"""
    try:
        with Image.open(src_path) as raw_img:
            img = ImageOps.exif_transpose(raw_img)

            # 寬度超過上限時等比例縮小
            if img.width > MAX_WIDTH:
                ratio = MAX_WIDTH / float(img.width)
                new_height = max(1, round(img.height * ratio))
                img = img.resize((MAX_WIDTH, new_height), RESAMPLING_FILTER)

            # 轉換為 WebP 支援的色彩模式（保留透明通道或轉為 RGB）
            has_alpha = img.mode in ("RGBA", "LA") or (
                img.mode == "P" and "transparency" in img.info
            )
            if has_alpha:
                if img.mode != "RGBA":
                    img = img.convert("RGBA")
            elif img.mode != "RGB":
                img = img.convert("RGB")

            img.save(dst_path, format="WEBP", quality=WEBP_QUALITY, method=6)
        return True
    except Exception as exc:
        print(f"  [錯誤] 轉換圖片失敗 ({src_path.name})：{exc}")
        return False


def process_book_folder(book_dir: Path) -> tuple[dict[str, Any] | None, int, int]:
    """處理單一書籍子資料夾，回傳 (書籍資料字典或 None, 新轉檔數量, 跳過轉檔數量)。"""
    book_type, book_spec, book_title = parse_folder_name(book_dir.name)
    meta = load_meta_json(book_dir)

    # 若 meta.json 有雲端後台儲存的標題、類型或規格覆寫值，優先採用
    if meta["title"]:
        book_title = meta["title"]
    if meta["type"]:
        norm_meta_type = TYPE_ALIASES.get(meta["type"])
        if norm_meta_type:
            book_type = norm_meta_type
    if meta["spec"]:
        norm_meta_spec = VALID_SPECS.get(meta["spec"].upper()) or VALID_SPECS.get(meta["spec"])
        if norm_meta_spec:
            book_spec = norm_meta_spec

    converted_count = 0
    skipped_count = 0

    # 1. 掃描非 WebP 圖片 (JPG / PNG) 並轉存為 WebP
    all_files = sorted(
        (p for p in book_dir.iterdir() if p.is_file() and not p.name.startswith(".")),
        key=lambda p: natural_sort_key(p.name),
    )

    for file_path in all_files:
        ext = file_path.suffix.lower()
        if ext in RASTER_TO_CONVERT_EXTS:
            target_webp = file_path.with_suffix(".webp")
            # 若同名 .webp 已存在且修改時間不早於原圖，則跳過；若原圖已更新則重新轉檔覆寫
            if target_webp.exists() and target_webp.stat().st_mtime >= file_path.stat().st_mtime:
                skipped_count += 1
            else:
                if convert_image_to_webp(file_path, target_webp):
                    converted_count += 1

    # 若於雲端後台標記為下架隱藏，保留所有原始與轉檔圖片，但不列入公開 books.json
    if meta["hidden"]:
        print(f"  - [已下架隱藏] 《{book_title}》：依 meta.json 設定略過公開目錄（圖片完整保留）")
        return None, converted_count, skipped_count

    # 2. 收集所有 WebP 圖片並依自然數字順序排序
    webp_files = sorted(
        (
            p
            for p in book_dir.iterdir()
            if p.is_file()
            and not p.name.startswith(".")
            and p.suffix.lower() == ".webp"
        ),
        key=lambda p: natural_sort_key(p.name),
    )

    available_posix = {p.relative_to(ROOT_DIR).as_posix() for p in webp_files}
    if meta["pages"]:
        valid_custom_pages = [p for p in meta["pages"] if p in available_posix]
        pages = valid_custom_pages if valid_custom_pages else [p.relative_to(ROOT_DIR).as_posix() for p in webp_files]
    else:
        pages = [p.relative_to(ROOT_DIR).as_posix() for p in webp_files]

    book_entry: dict[str, Any] = {
        "id": book_dir.name,
        "title": book_title,
        "type": book_type,
        "spec": book_spec,
        "description": meta["description"],
        "subsidyUnit": meta["subsidyUnit"],
        "executingUnit": meta["executingUnit"],
        "publishingUnit": meta["publishingUnit"],
        "pages": pages,
    }
    return book_entry, converted_count, skipped_count


def build_catalog() -> None:
    """掃描 books/ 並生成 books.json。"""
    if not BOOKS_DIR.exists():
        BOOKS_DIR.mkdir(parents=True, exist_ok=True)
        print(f"[提示] 已自動建立空資料夾：{BOOKS_DIR.relative_to(ROOT_DIR).as_posix()}/")

    subfolders = sorted(
        (p for p in BOOKS_DIR.iterdir() if p.is_dir() and not p.name.startswith(".")),
        key=lambda p: natural_sort_key(p.name),
    )

    catalog: list[dict[str, Any]] = []
    total_converted = 0
    total_skipped = 0

    print(f"開始掃描目錄：{BOOKS_DIR.relative_to(ROOT_DIR).as_posix()}/ （共 {len(subfolders)} 個子資料夾）")

    for folder in subfolders:
        entry, converted, skipped = process_book_folder(folder)
        total_converted += converted
        total_skipped += skipped
        if entry is None:
            continue
        catalog.append(entry)
        print(
            f"  - [{entry['type']} | {entry['spec']}] 《{entry['title']}》："
            f"共 {len(entry['pages'])} 頁（新轉檔 {converted} 張，已存在跳過 {skipped} 張）"
        )

    with OUTPUT_JSON.open("w", encoding="utf-8") as f:
        json.dump(catalog, f, ensure_ascii=False, indent=2)
        f.write("\n")

    print(
        f"\n建置完成！共收錄 {len(catalog)} 本書冊 "
        f"（合計新轉檔 {total_converted} 張、跳過 {total_skipped} 張），"
        f"已輸出至 {OUTPUT_JSON.name}。"
    )


if __name__ == "__main__":
    build_catalog()
