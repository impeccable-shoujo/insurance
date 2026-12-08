"""从条款 PDF 首页提取注册号/备案号，输出建议的 SQL UPDATE。

用法：python scripts/extract_clause_no.py
识别不出的文件会明确列出，人工核对后再把确认值写进 init SQL 或手工 UPDATE。
"""
import re
import sys
from pathlib import Path

from pypdf import PdfReader

KB_DIR = Path(__file__).resolve().parents[1] / "data" / "raw" / "kb"

# 注册号/备案号通常出现在首页，形如"注册号：XX-XX-XXX"或"产品注册号 CXX..."
PATTERNS = [
    re.compile(r"(?:产品)?(?:注册号|备案号|报备文件号)\s*[:：]?\s*([A-Za-z0-9\-–—（）()·]+)"),
    re.compile(r"(?:注册|备案)\s*号\s*[:：]\s*([^\s，,。;；]{4,})"),
]


def extract(clause_name: str) -> str | None:
    reader = PdfReader(str(KB_DIR / clause_name))
    first_page_text = reader.pages[0].extract_text() or ""
    for page_text in (first_page_text, (reader.pages[1].extract_text() if len(reader.pages) > 1 else "")):
        for pattern in PATTERNS:
            match = pattern.search(page_text)
            if match:
                return match.group(1).strip()
    return None


def main() -> int:
    if not KB_DIR.exists():
        print(f"kb 目录不存在：{KB_DIR}")
        return 1

    found: dict[str, str] = {}
    missing: list[str] = []
    for pdf in sorted(KB_DIR.glob("*.pdf")):
        clause_no = extract(pdf.name)
        if clause_no:
            found[pdf.name] = clause_no
            print(f"{pdf.name}\n    -> {clause_no}")
        else:
            missing.append(pdf.name)
            print(f"{pdf.name}\n    -> 未识别（需人工核对）")

    if found:
        print("\n-- 建议 SQL（人工核对后使用）--")
        for clause_name, clause_no in found.items():
            safe_name = clause_name.replace("'", "''")
            safe_no = clause_no.replace("'", "''")
            print(f"UPDATE products SET clause_no = '{safe_no}' WHERE clause_name = '{safe_name}';")
    if missing:
        print(f"\n未识别 {len(missing)} 份：{missing}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
