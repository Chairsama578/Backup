# backend/core/rag.py
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import Chroma
from langchain_core.documents import Document
import os
import gc
from typing import List, Optional

TABLE_CHUNK_ROWS = 50
_FULLFILE_KEYWORDS = (
    "toàn bộ", "tất cả", "liệt kê", "trích", "danh sách",
    "bảng", "xuất", "đầy đủ", "hết", "list", "table",
    "tổng hợp", "thống kê",
)


class RAGManager:
    """Quản lý RAG: Split documents, Vectorstore (Chroma), Retrieve & Build Context"""

    def __init__(self):
        self.vectorstore = None
        self.embeddings = None

    def set_embeddings(self, embeddings):
        """Set OllamaEmbeddings từ bên ngoài"""
        self.embeddings = embeddings

    def reset_vectorstore(self):
        """Xóa vectorstore cũ"""
        if self.vectorstore is not None:
            try:
                self.vectorstore.delete_collection()
            except:
                pass
            try:
                if hasattr(self.vectorstore, "_client"):
                    self.vectorstore._client.reset()
            except:
                pass
            self.vectorstore = None
        gc.collect()

    # ====================== SPLITTING ======================
    def _chunk_text(self, text: str, source: str) -> List[Document]:
        if not text.strip():
            return []
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=500,
            chunk_overlap=100,
            separators=["\n\n", "\n", ". ", " ", ""]
        )
        return splitter.split_documents([
            Document(page_content=text, metadata={"source": source})
        ])

    def _flush_table(self, table_text: str, source: str, chunks: list):
        if not table_text or not table_text.strip():
            return
        lines = table_text.strip().split("\n")
        if len(lines) < 2:
            return
        header = lines[:2]
        if len(lines) > TABLE_CHUNK_ROWS + 2:
            data = lines[2:]
            for i in range(0, len(data), TABLE_CHUNK_ROWS):
                batch = data[i:i + TABLE_CHUNK_ROWS]
                chunks.append(Document(
                    page_content="\n".join(header + batch),
                    metadata={"source": source, "type": "table",
                              "rows": f"{i+1}-{i+len(batch)}"}
                ))
        else:
            chunks.append(Document(
                page_content=table_text,
                metadata={"source": source, "type": "table"}
            ))

    def split_with_table_aware(self, doc: Document) -> List[Document]:
        """Split thông minh, giữ nguyên bảng"""
        text = doc.page_content
        source = doc.metadata.get("source", "")
        chunks = []
        cur = []
        in_table = False

        for line in text.split("\n"):
            is_tbl = line.strip().startswith("|") and "|" in line

            if is_tbl and not in_table:
                if cur:
                    chunks.extend(self._chunk_text("\n".join(cur).strip(), source))
                    cur = []
                in_table = True

            if not is_tbl and in_table:
                self._flush_table("\n".join(cur).strip(), source, chunks)
                cur = []
                in_table = False

            cur.append(line)

        if cur:
            block = "\n".join(cur).strip()
            if block:
                if in_table:
                    self._flush_table(block, source, chunks)
                else:
                    chunks.extend(self._chunk_text(block, source))

        return chunks

    def split_docs(self, docs: List[Document]) -> List[Document]:
        """Split toàn bộ danh sách documents"""
        all_chunks = []
        for doc in docs:
            source = doc.metadata.get("source", "")
            if source.lower().endswith(".pdf"):
                # Xử lý đặc biệt PDF theo trang
                raw = doc.page_content
                pages = raw.split("\n\n-----\n\n")
                if len(pages) <= 1:
                    pages = raw.split("\n\n=== Trang ")
                
                for j, page in enumerate(pages):
                    if page.strip():
                        prefix = "" if j == 0 else "=== Trang "
                        for chunk in self._chunk_text(prefix + page, source):
                            chunk.metadata["type"] = "pdf_page"
                            all_chunks.append(chunk)
            else:
                all_chunks.extend(self.split_with_table_aware(doc))

        return all_chunks

    # ====================== RETRIEVE & CONTEXT ======================
    def retrieve(self, query: str, vs=None, k: int = 6) -> List[Document]:
        if not vs:
            vs = self.vectorstore
        if not vs:
            return []

        query_lower = query.lower()
        want_full = any(kw in query_lower for kw in _FULLFILE_KEYWORDS)

        try:
            top_docs = vs.similarity_search_with_score(query, k=k)
            top_docs_sorted = [d for d, _ in sorted(top_docs, key=lambda x: x[1])]

            if not want_full:
                return top_docs_sorted

            # Want full document → lấy tất cả chunks của source
            top_sources = {d.metadata.get("source") for d in top_docs_sorted[:3] if d.metadata.get("source")}

            all_chunks = []
            for src in top_sources:
                if src:
                    src_docs = vs.similarity_search(query, k=200, filter={"source": src})
                    all_chunks.extend(src_docs)

            # Deduplicate
            seen = set()
            unique = []
            for d in all_chunks:
                key = d.page_content[:100]
                if key not in seen:
                    seen.add(key)
                    unique.append(d)

            # Sort naturally
            def _sort_key(d):
                src = d.metadata.get("source", "")
                rows = d.metadata.get("rows", "0-0")
                pg = d.metadata.get("page", 0)
                try:
                    start = int(rows.split("-")[0])
                except:
                    start = 0
                return (src, pg, start)

            unique.sort(key=_sort_key)
            return unique if unique else top_docs_sorted

        except Exception:
            # Fallback
            return vs.similarity_search(query, k=k) if vs else []

    def build_context(self, docs: List[Document], max_length: int = 30000) -> str:
        if not docs:
            return "Không tìm thấy tài liệu liên quan."

        parts = []
        total = 0

        for d in docs:
            src = d.metadata.get("source", "unknown")
            src_label = os.path.basename(src) if src else "unknown"
            content = d.page_content.strip()
            if not content:
                continue

            doc_type = d.metadata.get("type", "")
            pg = d.metadata.get("page", "")

            if doc_type == "table":
                tag = "[BẢNG]"
            elif doc_type == "pdf_page" and pg:
                tag = f"[Trang {pg}]"
            elif doc_type == "pdf_page":
                tag = "[Trang]"
            else:
                tag = ""

            hdr = f"\n\n=== Nguồn: {src_label} {tag}==="
            chunk = hdr + "\n" + content

            if total + len(chunk) > max_length:
                rem = max_length - total
                if rem > 500:
                    parts.append(chunk[:rem] + "\n...(còn tiếp)")
                break

            parts.append(chunk)
            total += len(chunk)

        result = "".join(parts)
        if total >= max_length:
            result += "\n\n...(Đã cắt bớt)"
        return result