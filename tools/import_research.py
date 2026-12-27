"""把站主的 GitHub 星號專案彙整與 arXiv 論文追蹤（Excel）轉成網站條目 src/data/feed-research.json。

用法（需要 openpyxl，只在本機執行，網站建置不需要）：
    python -I tools/import_research.py <GitHub星號專案彙整.xlsx> <arXiv_CS_論文追蹤.xlsx>

只收公開欄位：名稱、完整名稱或 arXiv 編號、簡介、分類、語言、星數、授權、日期、作者。
不收「與你 AI agent／公務的關聯分析」「建議」「用法／切入點」與官方標語；所有文字再濾掉信箱樣式。
全部分類都收（擁有者 2026-12-25；原本不收金融類是匯入時自加的，已拿掉）。
"""
import re
import sys
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parent))
from feed_fix import write_feed  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "src" / "data" / "feed-research.json"
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

# 原分類 → 本站議題標籤（都在「AI 技術進展」主題線）
TAGS = {
    "Agent & Harness": ["AI 代理"],
    "Coding Agents": ["AI 代理", "AI 工程實務"],
    "Skills & Prompts": ["AI 工程實務"],
    "MCP & Tools": ["AI 代理", "AI 工程實務"],
    "Memory & RAG": ["檢索與知識管理"],
    "Code Intelligence": ["AI 工程實務"],
    "Research Agents": ["AI 代理"],
    "Evaluation & Benchmarks": ["模型與評測"],
    "LLM Gateway & Clients": ["AI 基礎設施"],
    "Local LLM & Inference": ["開源模型", "AI 基礎設施"],
    "Document AI": ["檢索與知識管理"],
    "Browser & Automation": ["AI 代理"],
    "Speech & Voice": ["模型與評測"],
    "Multimedia AI": ["模型與評測"],
    "Writing & Content": ["AI 工程實務"],
    "Security & Reverse Engineering": ["AI 安全"],
    "Dev & System Utilities": ["AI 工程實務"],
    "Learning & Resources": ["AI 工程實務"],
    "Other Tools": ["AI 工程實務"],
    "Finance & Markets": ["金融應用"],
}


def clean(v):
    s = "" if v is None else str(v).strip()
    return EMAIL.sub("", s).strip()


def rows(path):
    ws = openpyxl.load_workbook(path, read_only=True, data_only=True)["全部清單"]
    it = ws.iter_rows(values_only=True)
    head = [str(h) for h in next(it)]
    return [dict(zip(head, r)) for r in it if r and r[0]]


def date_of(v):
    s = clean(v)[:10]
    return s if re.match(r"^\d{4}-\d{2}-\d{2}$", s) else None


def main():
    stars_path, arxiv_path = sys.argv[1], sys.argv[2]
    out, skipped = [], 0
    for r in rows(stars_path):
        cat, full = clean(r.get("分類")), clean(r.get("完整名稱 (owner/repo)"))
        d = date_of(r.get("最後更新"))
        if cat not in TAGS or not re.match(r"^[\w.-]+/[\w.-]+$", full) or not d:
            skipped += 1
            continue
        stars = clean(r.get("★Stars"))
        note = "｜".join(x for x in [f"★{int(stars):,}" if stars.isdigit() else "", clean(r.get("語言")), clean(r.get("授權"))] if x)
        out.append({
            "id": "gh-" + re.sub(r"[^a-z0-9]+", "-", full.lower()).strip("-"),
            "kind": "tool", "line": "aitech", "tags": TAGS[cat], "doc_type": "工具",
            "date": d, "source": "GitHub", "title": clean(r.get("專案")) or full,
            "original_title": full, "summary": clean(r.get("專案簡介（依 README 整理）")),
            "note": note, "url": f"https://github.com/{full}",
        })
    for r in rows(arxiv_path):
        cat, aid = clean(r.get("分類")), clean(r.get("完整編號 (arXiv)"))
        d = date_of(r.get("公告日期"))
        if cat not in TAGS or not re.match(r"^\d{4}\.\d{4,5}(v\d+)?$", aid) or not d:
            skipped += 1
            continue
        authors = [a.strip() for a in clean(r.get("作者")).split(",") if a.strip()]
        au = "、".join(authors[:3]) + (" 等" if len(authors) > 3 else "")
        out.append({
            "id": "arxiv-" + aid.replace(".", "-"),
            "kind": "paper", "line": "aitech", "tags": TAGS[cat], "doc_type": "論文",
            "date": d, "source": "arXiv " + clean(r.get("主分類")), "title": clean(r.get("論文")) or clean(r.get("官方標題 (Title)")),
            "original_title": clean(r.get("官方標題 (Title)")), "summary": clean(r.get("論文簡介（依摘要整理）")),
            "note": au, "url": f"https://arxiv.org/abs/{aid}",
        })
    ids = set()
    uniq = []
    for e in out:
        if e["id"] in ids:
            continue
        ids.add(e["id"])
        uniq.append(e)
    uniq.sort(key=lambda e: e["date"], reverse=True)
    write_feed(OUT, uniq)
    kinds = {k: sum(1 for e in uniq if e["kind"] == k) for k in ("tool", "paper")}
    print(f"wrote {len(uniq)} entries {kinds}; skipped {skipped}; duplicates {len(out) - len(uniq)}")


if __name__ == "__main__":
    main()
