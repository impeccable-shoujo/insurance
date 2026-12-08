"""检索时页码对齐：把父块内容对齐回条款 PDF 的原始页码。

设计取舍（见 2026-12-08/S档功能开发文档.md §3.2）：
- 页码在检索时计算而不是入库时打标——LLM 改写会重排内容，入库标记易丢，
  且检索时对齐不需要重新入库；对齐对象是原始 PDF 文本，天然免疫改写。
- 策略：取父块内容的首句/末句，归一化（去空白、去 Markdown 标记）后逐页
  子串匹配。匹配失败返回 None——宁可缺省不可错标。
- 每份条款逐页文本做进程内缓存（条款 PDF 只读，永不变）。
"""
import re
from pathlib import Path

from core.config import APP_ROOT
from core.logging import get_logger

logger = get_logger(__name__)

SENTENCE_RE = re.compile(r"[^。！？.!?]+[。！？.!?]?")
MIN_PROBE_LENGTH = 10
MAX_PROBE_LENGTH = 40


class PageLocator:
    def __init__(self) -> None:
        self._cache: dict[str, list[str]] = {}

    def pages(self, clause_name: str) -> list[str]:
        """1-based 语义下每页的归一化文本，下标 i 即第 i+1 页。"""
        cached = self._cache.get(clause_name)
        if cached is not None:
            return cached
        try:
            from pypdf import PdfReader

            file_path = Path(APP_ROOT) / "data" / "raw" / "kb" / clause_name
            reader = PdfReader(str(file_path))
            pages = [_normalize(page.extract_text() or "") for page in reader.pages]
        except Exception as exc:  # noqa: BLE001 - 文件缺失/损坏只影响页码展示
            logger.warning("page locator cannot read pdf", clause_name=clause_name, error=str(exc)[:200])
            pages = []
        self._cache[clause_name] = pages
        return pages

    def locate(self, clause_name: str, content: str) -> tuple[int, int] | None:
        """返回 1-based 页码区间；对不齐返回 None。"""
        pages = self.pages(clause_name)
        if not pages:
            return None
        normalized = _normalize(_strip_markdown(content))
        head = _probe_text(normalized, from_start=True)
        tail = _probe_text(normalized, from_start=False)
        if not head:
            return None

        start = _first_page_containing(pages, head)
        if start is None:
            return None
        end = _first_page_containing(pages, tail, start) if tail else start
        return (start, end if end is not None else start)


def _strip_markdown(content: str) -> str:
    """去掉标题行与常见 Markdown 标记，避免污染探针文本。"""
    lines = []
    for line in content.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            continue
        lines.append(stripped)
    return " ".join(lines).strip().replace("**", "").replace("__", "")


def _normalize(text: str) -> str:
    return re.sub(r"\s+", "", text)


def _probe_text(normalized: str, from_start: bool) -> str | None:
    """取首（或末）句拼出探针：太短不可靠则合并下一句，太长则截断。"""
    sentences = [s for s in SENTENCE_RE.findall(normalized) if s]
    if not sentences:
        return None
    ordered = sentences if from_start else list(reversed(sentences))
    probe = ""
    for sentence in ordered:
        probe += sentence
        if len(probe) >= MIN_PROBE_LENGTH:
            break
    return probe[:MAX_PROBE_LENGTH]


def _first_page_containing(pages: list[str], probe: str, start_at: int = 1) -> int | None:
    for index in range(start_at - 1, len(pages)):
        if probe in pages[index]:
            return index + 1
    return None
