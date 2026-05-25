# backend/core/chat.py
from langchain_core.prompts import ChatPromptTemplate
from langchain_ollama import ChatOllama
import time
from typing import List, Dict, Generator, Optional


class ChatManager:
    """Quản lý logic Chat, Prompts và Streaming response"""

    def __init__(self):
        self.llm = None

    def set_llm(self, llm):
        """Nhận LLM từ bên ngoài (để reuse model)"""
        self.llm = llm

    def get_llm(self, model_name: str, temperature: float = 0.3, num_ctx: int = 4096):
        """Tạo hoặc lấy LLM"""
        if self.llm is None:
            self.llm = ChatOllama(
                model=model_name,
                temperature=temperature,
                num_ctx=num_ctx,
                repeat_penalty=1.15,
                repeat_last_n=256,
                num_predict=2048,
                stop=[
                    "Human:", "User:", "Assistant:",
                    "Câu hỏi:", "Question:",
                    "<|end|>", "<|eot_id|>",
                ],
            )
        return self.llm

    # ====================== PROMPTS ======================
    @staticmethod
    def get_smalltalk_prompt(has_context=False):
        if has_context:
            return ChatPromptTemplate.from_template(
                """Bạn là trợ lý AI thông minh. Bạn có thể tham khảo tài liệu dưới đây nếu câu hỏi liên quan, nhưng ưu tiên trả lời tự nhiên và thân thiện.

TÀI LIỆU THAM KHẢO:
{context}

Câu hỏi: {question}"""
            )
        return ChatPromptTemplate.from_template(
            """Bạn là trợ lý AI thông minh, thân thiện. Trả lời bằng tiếng Việt tự nhiên, hữu ích.

Câu hỏi: {question}"""
        )

    @staticmethod
    def get_rag_prompt():
        return ChatPromptTemplate.from_template(
            """Bạn là AI Đọc Tài Liệu Chuyên Nghiệp.

QUY TẮC BẮT BUỘC:
1. Chỉ trả lời dựa trên tài liệu bên dưới. TUYỆT ĐỐI không bịa thêm.
2. Nếu không có thông tin → nói rõ "Không tìm thấy trong tài liệu."
3. SỐ LIỆU: chép nguyên xi từ tài liệu — không làm tròn, không quy đổi.
4. BẢNG: xuất đủ tất cả cột và hàng, không gộp, không bỏ cột.
5. Ô trống trong bảng gốc → để trống.
6. Liệt kê ĐẦY ĐỦ tất cả mục.
7. Trích dẫn tên file nguồn khi có nhiều file.
8. **In đậm** thông tin quan trọng.
9. Trả lời bằng tiếng Việt, chuyên nghiệp, rõ ràng.
10. KHÔNG thêm câu giải thích về nguồn ở cuối.

TÀI LIỆU:
{context}

Câu hỏi: {question}"""
        )

    @staticmethod
    def get_fulldoc_prompt():
        return ChatPromptTemplate.from_template(
            """Bạn là AI Đọc Tài Liệu Chuyên Nghiệp.

QUY TẮC BẮT BUỘC:
1. Chỉ trả lời dựa trên tài liệu bên dưới. TUYỆT ĐỐI không bịa thêm.
2. Nếu không có thông tin → nói rõ "Không tìm thấy trong tài liệu."
3. SỐ LIỆU: chép nguyên xi từ tài liệu.
4. BẢNG: xuất đủ tất cả cột và hàng.
5. Ô trống → để trống.
6. Liệt kê ĐẦY ĐỦ.
7. Trích dẫn tên file nguồn.
8. **In đậm** thông tin quan trọng.
9. Trả lời tiếng Việt, chuyên nghiệp.

TOÀN BỘ TÀI LIỆU:
{context}

Câu hỏi: {question}"""
        )

    # ====================== MAIN STREAMING CHAT ======================
    def stream_chat(self, 
                    messages: List[Dict], 
                    context: Optional[str] = None, 
                    mode: str = "RAG",
                    model_name: str = "qwen2.5:3b",
                    temperature: float = 0.3,
                    num_ctx: int = 4096) -> Generator[Dict, None, None]:
        """
        Stream response theo kiểu PROGRESS để tương thích với Electron Sidecar
        """
        try:
            llm = self.get_llm(model_name, temperature, num_ctx)

            # Xác định prompt phù hợp
            if "Small Talk" in mode or not context:
                prompt = self.get_smalltalk_prompt(has_context=bool(context))
                chain = prompt | llm
                input_data = {"question": messages[-1]["content"]}
                if context:
                    input_data["context"] = context
            elif "RAG" in mode:
                prompt = self.get_rag_prompt()
                chain = prompt | llm
                input_data = {"context": context or "", "question": messages[-1]["content"]}
            else:  # Full doc
                prompt = self.get_fulldoc_prompt()
                chain = prompt | llm
                input_data = {"context": context or "", "question": messages[-1]["content"]}

            full_response = ""
            for chunk in chain.stream(input_data):
                token = chunk.content if hasattr(chunk, "content") else str(chunk)
                full_response += token

                yield {
                    "type": "PROGRESS",
                    "token": token,
                    "done": False
                }

                # Nhỏ sleep để UI mượt
                time.sleep(0.001)

            # Kết thúc stream
            yield {
                "type": "PROGRESS",
                "token": "",
                "done": True,
                "full_response": full_response
            }

        except Exception as e:
            yield {
                "type": "PROGRESS",
                "error": str(e),
                "done": True
            }
