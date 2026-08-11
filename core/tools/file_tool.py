"""File / Drive tool — searches a local workspace (docs, pdf, txt, md).
Also hosts the knowledge-base (RAG) tools."""
import re
import sqlite3
from datetime import datetime

from core import config, audit, llm, embeddings

FILE_EXTS = {".pdf", ".txt", ".md", ".json", ".csv", ".py", ".html"}


def _index_files() -> list[dict]:
    files = []
    for p in config.WORKSPACE_DIR.rglob("*"):
        if p.is_file() and p.suffix.lower() in FILE_EXTS:
            size = p.stat().st_size
            files.append({"path": str(p), "name": p.name, "size": size,
                          "modified": datetime.fromtimestamp(p.stat().st_mtime)
                          .strftime("%Y-%m-%d %H:%M")})
    return sorted(files, key=lambda f: f["modified"], reverse=True)


def search(query: str) -> dict:
    audit.log(f"files.search called: {query}")
    q = query.lower()
    tokens = [t for t in re.findall(r"\w+", q) if t not in
              {"find", "my", "the", "latest", "search", "for", "document", "file", "report", "and", "of"}]
    matches = []
    for f in _index_files():
        score = 0
        name = f["name"].lower()
        if any(t in name for t in tokens) or (tokens and any(
                t in f["path"].lower() for t in tokens)):
            score += sum(3 if t in name else 1 for t in tokens)
        if query in name:
            score += 5
        if score > 0:
            f["score"] = score
            matches.append(f)
    matches.sort(key=lambda x: -x["score"])
    audit.log(f"files.search found {len(matches)} files")
    return {"files": matches[:10], "query": query}


def read(path: str) -> dict:
    audit.log(f"files.read called: {path}")
    try:
        if not path.startswith(str(config.WORKSPACE_DIR)):
            path = str(config.WORKSPACE_DIR / path)
        p = config.BASE_DIR / path
        if p.suffix.lower() == ".pdf":
            from pypdf import PdfReader
            text = "\n".join(page.extract_text() or "" for page in PdfReader(str(p)).pages)
        else:
            text = p.read_text(encoding="utf-8", errors="ignore")
        audit.log(f"files.read ok ({len(text)} chars)")
        return {"path": str(p), "name": p.name, "content": text[:20000]}
    except Exception as e:
        audit.log(f"files.read failed: {e}", "error")
        return {"error": str(e), "content": ""}


def summarize(path: str, query: str = "Summarize this document briefly.") -> dict:
    audit.log(f"files.summarize called: {path}")
    data = read(path)
    if data.get("error") or not data.get("content"):
        return {"error": data.get("error", "empty file")}
    summary = llm.complete(
        f"Summarize the following document in 4-6 bullet points, answering: {query}\n\n{data['content']}",
        temperature=0.2, max_tokens=300)
    audit.log(f"files.summarize done for {data['name']}")
    return {"name": data["name"], "summary": summary}


def create(name: str, content: str) -> dict:
    audit.log(f"files.create called: {name}")
    safe = re.sub(r"[^\w.\- ]", "_", name)
    p = config.WORKSPACE_DIR / safe
    p.write_text(content, encoding="utf-8")
    audit.log(f"files.create saved: {p.name}")
    return {"path": str(p), "name": p.name, "saved": True}


# ---------------- Knowledge base (personal RAG) ----------------

def kb_search(query: str, top_k: int = 3) -> dict:
    audit.log(f"kb.search called: {query}")
    qv = embeddings.embed(query)
    conn = sqlite3.connect(config.DB_PATH)
    conn.execute("""CREATE TABLE IF NOT EXISTS kb_docs (
        id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, content TEXT, embedding TEXT)""")
    rows = conn.execute("SELECT id, title, content, embedding FROM kb_docs").fetchall()
    conn.close()
    scored = []
    for rid, title, content, emb_json in rows:
        try:
            import json
            ev = json.loads(emb_json)
        except Exception:
            ev = [0.0]
        scored.append((embeddings.cosine(qv, ev), rid, title, content))
    scored.sort(key=lambda x: -x[0])
    hits = [{"score": round(s, 3), "title": t, "snippet": c[:500]}
            for s, _, t, c in scored[:top_k] if s > 0.05]
    audit.log(f"kb.search returned {len(hits)} chunks")
    return {"query": query, "hits": hits}


def kb_add(title: str, content: str) -> dict:
    audit.log(f"kb.add called: {title}")
    conn = sqlite3.connect(config.DB_PATH)
    conn.execute("""CREATE TABLE IF NOT EXISTS kb_docs (
        id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, content TEXT, embedding TEXT)""")
    import json
    for i, chunk in enumerate(_chunk(content)):
        emb = json.dumps(embeddings.embed(chunk))
        conn.execute("INSERT INTO kb_docs (title, content, embedding) VALUES (?,?,?)",
                     (f"{title} #{i + 1}", chunk, emb))
    conn.commit()
    conn.close()
    audit.log(f"kb.add indexed {title}")
    return {"title": title, "indexed": True}


def kb_list() -> list[str]:
    conn = sqlite3.connect(config.DB_PATH)
    conn.execute("""CREATE TABLE IF NOT EXISTS kb_docs (
        id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, content TEXT, embedding TEXT)""")
    rows = conn.execute("SELECT DISTINCT title FROM kb_docs").fetchall()
    conn.close()
    return [r[0] for r in rows]


def _chunk(text: str, size: int = 800, overlap: int = 100) -> list[str]:
    text = re.sub(r"\s+", " ", text)
    return [text[i:i + size] for i in range(0, len(text), size - overlap)] if text else []
