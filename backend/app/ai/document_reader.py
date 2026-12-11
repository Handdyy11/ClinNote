"""Read uploaded patient reports on this computer and pick out the important lines.

Text comes from the PDF itself where it can, otherwise from local OCR. Results outside
their reference range are found by code, not by the language model, so the figures are
exactly what the report says.
"""
import re
import zipfile
from functools import lru_cache
from pathlib import Path
from statistics import median
from xml.etree import ElementTree

IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".webp"}
SUPPORTED_DOCUMENTS = IMAGE_TYPES | {".pdf", ".docx", ".txt"}
MAX_PAGES = 15
MAX_TEXT_CHARS = 20000
MAX_FINDINGS = 15


class DocumentUnreadable(RuntimeError):
    pass


@lru_cache(maxsize=1)
def _ocr_engine():
    try:
        from rapidocr_onnxruntime import RapidOCR
    except ImportError as exc:
        raise DocumentUnreadable("Reading photos and scans needs rapidocr-onnxruntime (see requirements.txt).") from exc
    return RapidOCR()


def _rows(boxes) -> str:
    """Join OCR boxes that sit on the same line, so a result stays with its test name and range."""
    # A tilted photo would otherwise split one row, so level the boxes by their typical slope first.
    slope = median((box[1][1] - box[0][1]) / max(box[1][0] - box[0][0], 1) for box, _text, _score in boxes)
    items = []
    for box, text, _score in boxes:
        ys = [point[1] for point in box]
        centre_x = sum(point[0] for point in box) / len(box)
        height = abs(box[3][1] - box[0][1])
        items.append(((min(ys) + max(ys)) / 2 - slope * centre_x, height, min(point[0] for point in box), text))
    rows: list[list] = []
    for centre, height, left, text in sorted(items):
        if rows and abs(centre - rows[-1][0]) < height * 0.6:
            rows[-1][1].append((left, text))
        else:
            rows.append([centre, [(left, text)]])
    return "\n".join(" ".join(text for _, text in sorted(cells)) for _, cells in rows)


def _ocr(image) -> str:
    result, _ = _ocr_engine()(image)
    return _rows(result) if result else ""


def _read_pdf(path: Path) -> str:
    import numpy
    import pypdfium2

    pages = []
    document = pypdfium2.PdfDocument(path)
    try:
        for index in range(min(len(document), MAX_PAGES)):
            page = document[index]
            text = page.get_textpage().get_text_range()
            if len(text.strip()) < 20:  # a scanned page has no text of its own
                text = _ocr(numpy.array(page.render(scale=2).to_pil().convert("RGB"))[:, :, ::-1])
            pages.append(text)
    finally:
        document.close()
    return "\n".join(pages)


def _read_docx(path: Path) -> str:
    namespace = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    with zipfile.ZipFile(path) as archive:
        if archive.getinfo("word/document.xml").file_size > 5_000_000:
            raise DocumentUnreadable("The Word document is too large to read.")
        root = ElementTree.fromstring(archive.read("word/document.xml"))

    def words(element):
        return "".join(node.text or "" for node in element.iter(f"{namespace}t"))

    lines = []
    for element in root.find(f"{namespace}body"):
        if element.tag == f"{namespace}tbl":
            for row in element.iter(f"{namespace}tr"):
                lines.append(" ".join(words(cell) for cell in row.iter(f"{namespace}tc")))
        else:
            lines.append(words(element))
    return "\n".join(lines)


def extract_text(path: Path) -> str:
    suffix = path.suffix.lower()
    try:
        if suffix == ".pdf":
            text = _read_pdf(path)
        elif suffix == ".docx":
            text = _read_docx(path)
        elif suffix == ".txt":
            text = path.read_text(encoding="utf-8", errors="replace")
        else:
            import numpy
            from PIL import Image, ImageOps

            with Image.open(path) as picture:
                # Phone photos are often stored sideways with a rotation tag.
                upright = ImageOps.exif_transpose(picture).convert("RGB")
                upright.thumbnail((2600, 2600))
                text = _ocr(numpy.array(upright)[:, :, ::-1])
    except DocumentUnreadable:
        raise
    except Exception as exc:  # damaged, password protected or mislabelled files
        raise DocumentUnreadable("The file could not be read. It may be damaged or password protected.") from exc
    text = "\n".join(line.strip() for line in text.replace("\r", "\n").split("\n") if line.strip())
    if not text:
        raise DocumentUnreadable("No text was found in this file.")
    return text[:MAX_TEXT_CHARS]


NUMBER = r"\d+(?:\.\d+)?"
# A number standing on its own, not part of a name or unit such as B12 or 10^3/uL.
VALUE = re.compile(rf"(?<![\w.^/\-]){NUMBER}(?![\w.^/\-])")
RANGE = re.compile(rf"(?<![\w.])({NUMBER})\s*(?:-|–|—|to)\s*({NUMBER})(?![\w.\-])")
LIMIT = re.compile(rf"(<=|>=|<|>|≤|≥|up ?to|below|above)\s*({NUMBER})", re.IGNORECASE)
FLAG = re.compile(r"(?<![\w/])(HIGH|LOW|H|L)(?![\w/])")


def _status(line: str) -> str | None:
    """'high' or 'low' when a result line is outside its own printed range."""
    plain = re.sub(r"(?<=\d),(?=\d{2,3}\b)", "", line)  # 1,50,000 and 150,000
    reference = RANGE.search(plain) or LIMIT.search(plain)
    before = plain[: reference.start()] if reference else plain
    value = VALUE.search(before)
    if not value or not re.search(r"[A-Za-z]{2}", before[: value.start()]):
        return None
    number = float(value.group())
    if reference and reference.re is RANGE:
        low, high = float(reference.group(1)), float(reference.group(2))
        if low >= high:
            return None
        return "low" if number < low else "high" if number > high else None
    if reference:
        sign, limit = reference.group(1).lower(), float(reference.group(2))
        if sign in {"<", "<=", "≤", "below", "up to", "upto"}:
            return "high" if number > limit or (sign == "<" and number == limit) else None
        return "low" if number < limit or (sign == ">" and number == limit) else None
    # No range printed: trust the laboratory's own H or L mark next to the value.
    flag = FLAG.search(plain[value.end():][:20])
    return ("high" if flag.group(1).startswith("H") else "low") if flag else None


def abnormal_results(text: str) -> list[str]:
    found = []
    for line in text.split("\n"):
        status = _status(line) if len(line) <= 200 else None
        if status:
            found.append(f"{' '.join(line.split())} [{status}]")
    return found[:MAX_FINDINGS]


def impression(text: str) -> str:
    """The report's own conclusion, copied as written."""
    lines = text.split("\n")
    heading = re.compile(r"^(impression|conclusion|interpretation|opinion|final diagnosis|diagnosis)\b\s*[:\-]?\s*", re.IGNORECASE)
    for index, line in enumerate(lines):
        match = heading.match(line)
        if not match:
            continue
        collected = [line[match.end():].strip()]
        for following in lines[index + 1 : index + 5]:
            # Stop at the next heading or the signature block.
            if re.match(r"^([A-Z][\w /]{2,30}:|dr\.?\s|pathologist|radiologist|\*|-{3}|end of)", following, re.IGNORECASE):
                break
            collected.append(following)
        return " ".join(part for part in collected if part)[:600]
    return ""
