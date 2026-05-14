from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import Chroma
from langchain_ollama import OllamaEmbeddings
from langchain_core.documents import Document

EMBED_MODEL = "nomic-embed-text"

class RagStore:
    def __init__(self, persist_dir="./chroma_db"):
        self.embeddings = OllamaEmbeddings(model=EMBED_MODEL)
        self.persist_dir = persist_dir
        self.splitter = RecursiveCharacterTextSplitter(chunk_size=1500, chunk_overlap=300)

    def build_collection(self, text: str, collection_name: str):
        """Cắt văn bản và lưu vào ChromaDB."""
        docs = [Document(page_content=chunk) for chunk in self.splitter.split_text(text)]
        
        vectorstore = Chroma.from_documents(
            documents=docs,
            embedding=self.embeddings,
            collection_name=collection_name,
            persist_directory=self.persist_dir
        )
        return vectorstore

    def retrieve_context(self, collection_name: str, query: str, top_k: int = 5) -> str:
        """Kéo dữ liệu từ collection đã lưu."""
        vectorstore = Chroma(
            collection_name=collection_name, 
            embedding_function=self.embeddings, 
            persist_directory=self.persist_dir
        )
        
        retriever = vectorstore.as_retriever(search_kwargs={"k": top_k})
        docs = retriever.invoke(query)
        return "\n\n".join(d.page_content for d in docs)