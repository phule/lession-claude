from dotenv import load_dotenv
load_dotenv()
from anthropic import Anthropic

client = Anthropic()
model = "claude-haiku-4-5"

# System prompt: định vai trò cho Claude (không cần giả lập bằng tin nhắn đầu như travel_assian).
SYSTEM_PROMPT = """Bạn là Writer Assistant, trợ lý viết lách.
Bạn giúp người dùng: viết bài, chỉnh sửa và làm mượt văn bản, tóm tắt, đổi giọng văn,
gợi ý tiêu đề và ý tưởng. Trả lời bằng ngôn ngữ người dùng đang dùng, ngắn gọn và rõ ràng."""


def add_user_message(messages, message):
    messages.append({"role": "user", "content": message})


def add_assistant_message(messages, message):
    messages.append({"role": "assistant", "content": message})


def chat_stream(messages, system=SYSTEM_PROMPT, max_tokens=1000, temperature=0.7):
    """Gọi Claude ở chế độ STREAMING.

    Chữ hiện ra từng đoạn ngay khi Claude viết, thay vì chờ cả câu trả lời xong.
    In ra màn hình trong lúc nhận, và trả về toàn bộ câu trả lời (chuỗi) để lưu vào lịch sử.
    Nếu API lỗi giữa chừng thì để lỗi nổi lên (raise), người gọi sẽ bỏ lượt user vừa thêm.
    """
    chunks = []
    with client.messages.stream(
        model=model,
        system=system,
        messages=messages,
        max_tokens=max_tokens,
        temperature=temperature,
    ) as stream:
        for text in stream.text_stream:
            if text:          # mỗi `text` là một đoạn chữ nhỏ
                print(text, end="", flush=True)      # end="" để không xuống dòng, flush để hiện ngay
                chunks.append(text)
        final_message = stream.get_final_message()   # có stop_reason và usage

    print()  # xuống dòng sau khi stream xong
    if final_message.stop_reason == "max_tokens":
        print("Warning: The response was cut off due to reaching the maximum token limit.")

    return "".join(chunks)


def writer_assistant():
    messages = []
    
    while True:
        draft = input("\nPaste draft (or 'quit'):\n").strip()
        if draft == "quit":
            break
        
        add_user_message(messages, 
            f"Review draft này, đề xuất 3 cải thiện cụ thể:\n\n{draft}")
        
        print("\n🖋️ Assistant review:\n")
        print("-" * 40)
        
        try:
            answer = chat_stream(messages, max_tokens=2000)   # in từng đoạn + trả về cả câu trả lời
            add_assistant_message(messages, answer)
        except Exception as e:
            print(f"\n  ❌ Lỗi: {e}")
            messages.pop()   # bỏ lượt user cuối để lịch sử vẫn hợp lệ

        print("-" * 40)


if __name__ == "__main__":
    writer_assistant()
