import time

from dotenv import load_dotenv
load_dotenv()
from anthropic import Anthropic, RateLimitError, APIConnectionError, InternalServerError

client = Anthropic()
model="claude-haiku-4-5"

# Sliding window: chỉ gửi 2 tin intro + MAX_HISTORY tin gần nhất (10 lượt x 2 tin).
MAX_HISTORY = 20

messages = []
total_input_tokens = 0
total_output_tokens = 0


def add_user_message(messages, message):
    messages.append({"role": "user", "content": message})

def add_assistant_message(messages, message):
    messages.append({"role": "assistant", "content": message})

def chat(messages):
    global total_input_tokens, total_output_tokens

    response = client.messages.create(
        model=model,
        messages=messages,
        max_tokens=1000,
    )

    total_input_tokens += response.usage.input_tokens
    total_output_tokens += response.usage.output_tokens

    print(f"Total input tokens: {total_input_tokens}")
    print(f"Total output tokens: {total_output_tokens}")

    if response.stop_reason == "max_tokens":
        print("Warning: The response was cut off due to reaching the maximum token limit.")

    return response.content[0].text


def window_messages(messages, max_history=MAX_HISTORY):
    """Sliding window: giữ 2 tin intro + `max_history` tin gần nhất.

    Không sửa list gốc, chỉ trả về bản để gửi đi (lịch sử đầy đủ vẫn còn trong `messages`).
    """
    if len(messages) <= max_history + 2:
        return messages
    intro, rest = messages[:2], messages[2:]
    tail = rest[-max_history:]
    # Sau intro (user, assistant) phải là "user", nếu không role sẽ bị trùng liền nhau.
    if tail and tail[0]["role"] == "assistant":
        tail = tail[1:]
    return intro + tail


def validate_messages(messages):
    """Kiểm tra: tin đầu là user và các role xen kẽ nhau. Sai thì raise ValueError."""
    if not messages:
        return
    if messages[0]["role"] != "user":
        raise ValueError("First message must be user")
    for i in range(1, len(messages)):
        if messages[i]["role"] == messages[i - 1]["role"]:
            raise ValueError(f"Role not alternating at index {i}")


def chat_with_retry(messages, max_retries=3):
    """Gọi chat(); thử lại khi lỗi tạm thời (rate limit, mạng, lỗi 5xx của server).

    Lỗi do mình gửi sai (ví dụ 400) thì KHÔNG thử lại, vì thử lại cũng vẫn sai.
    Hết số lần thử thì raise lỗi cuối cùng.
    """
    for attempt in range(max_retries):
        try:
            return chat(messages)
        except (RateLimitError, APIConnectionError, InternalServerError) as e:
            if attempt == max_retries - 1:
                raise
            wait = 2 ** attempt  # exponential backoff: 1s, 2s, 4s...
            print(f"  {type(e).__name__}. Thử lại sau {wait}s... ({attempt + 1}/{max_retries - 1})")
            time.sleep(wait)


def travel_assian():
    messages = []

    # Giới thiệu scope qua prompt đầu
    intro = """Bạn là Travel Assistant. Chỉ trả lời câu hỏi về du lịch:
    - Gợi ý địa điểm
    - Lập lịch trình
    - Gợi ý ẩm thực địa phương
    - Mẹo du lịch

    Nếu user hỏi chủ đề khác (code, finance, relationship...), 
    hãy lịch sự từ chối và hướng về chủ đề du lịch."""

    # Cách "hack": đưa intro vào user message đầu + assistant ack
    add_user_message(messages, intro)
    add_assistant_message(messages, 
        "Chào bạn! Tôi là Travel Assistant. Hãy hỏi tôi về du lịch — điểm đến, lịch trình, ẩm thực. Bạn cần tư vấn chuyến đi nào?")
    
    print("🧭 Travel Assistant đã sẵn sàng. Gõ 'quit' để thoát.\n")
    print(messages[-1]["content"])
    print()

    while True:
        user_input = input("You: ").strip()
        if user_input.lower() in ("quit", "exit", "bye"):
            break
        if not user_input:
            print("  (input rỗng, skip)")
            continue
        
        add_user_message(messages, user_input)
        
        try:
            validate_messages(messages)                 # lịch sử đầy đủ phải hợp lệ
            to_send = window_messages(messages)         # chỉ gửi phần gần nhất
            validate_messages(to_send)                  # bản cắt cũng phải hợp lệ
            answer = chat_with_retry(to_send)
            add_assistant_message(messages, answer)
            print(f"\nTravel Assistant: {answer}\n")
        except Exception as e:
            print(f"  ❌ Lỗi: {e}")
            # Remove user message cuối để giữ history hợp lệ
            messages.pop()

    # Thống kê cuối
    print("\n" + "=" * 50)
    print(f"Session ended.")
    print(f"Total turns: {(len(messages) - 2) // 2}")  # trừ 2 intro message
    print(f"Total tokens: input={total_input_tokens}, output={total_output_tokens}")
    
    # Cost estimate (Haiku 4.5: $1 / 1M token input, $5 / 1M token output)
    cost = (total_input_tokens * 1 + total_output_tokens * 5) / 1_000_000
    print(f"Estimated cost: ${cost:.4f}")


if __name__ == "__main__":
    travel_assian()
