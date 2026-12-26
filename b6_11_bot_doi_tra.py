"""Bot chăm sóc khách hàng: trả lời về chính sách đổi trả hàng.

Chính sách nằm trong system prompt RETURN_BOT_SYSTEM (b6_20_prompts.py).
Chạy:  .venv/bin/python b6_11_bot_doi_tra.py     (gõ 'quit' để thoát)
"""
import time
import anthropic
from b6_10_writer_assistant import chat_stream, add_user_message, add_assistant_message
from b6_20_prompts import RETURN_BOT_SYSTEM

MAX_RETRIES = 3     # số lần thử lại khi mạng chậm / đứt kết nối
MAX_HISTORY = 20    # chỉ gửi tối đa 20 tin gần nhất (10 lượt) cho Claude


def window(messages, max_history=MAX_HISTORY):
    """Lấy tối đa `max_history` tin cuối và đảm bảo tin đầu là "user"."""
    tail = messages[-max_history:]
    while tail and tail[0]["role"] != "user":
        tail = tail[1:]
    return tail


def reply(messages, user_text):
    """Thêm câu hỏi của khách, gọi Claude (streaming), lưu câu trả lời.

    Timeout / mất kết nối: tự thử lại tối đa MAX_RETRIES lần. Lỗi cuối cùng thì bỏ lượt user vừa thêm.
    """
    add_user_message(messages, user_text)
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            answer = chat_stream(window(messages), system=RETURN_BOT_SYSTEM, max_tokens=1000, temperature=0.3)
            break
        except (anthropic.APITimeoutError, anthropic.APIConnectionError):
            if attempt == MAX_RETRIES:
                messages.pop()
                raise
            print(f"\n  ⏳ Mạng chậm, thử lại ({attempt}/{MAX_RETRIES - 1})...\nBot: ", end="", flush=True)
            time.sleep(2 * attempt)
        except Exception:
            messages.pop()
            raise
    add_assistant_message(messages, answer)
    return answer


def bot_doi_tra():
    print("🛍️  Chăm sóc khách hàng: chính sách đổi trả (gõ 'quit' để thoát)\n")
    print("Bot: Chào bạn! Mình có thể giúp bạn về đổi trả, hoàn tiền hoặc phí vận chuyển. Bạn cần hỏi gì ạ?\n")

    messages = []
    while True:
        text = input("Khách: ").strip()
        if text.lower() in ("quit", "exit", "bye"):
            print("Bot: Cảm ơn bạn đã liên hệ, chúc bạn một ngày tốt lành!")
            break
        if not text:
            continue
        print("Bot: ", end="", flush=True)
        try:
            reply(messages, text)
        except Exception as e:
            print(f"\n  ❌ Lỗi: {e}")
        print()


if __name__ == "__main__":
    bot_doi_tra()
