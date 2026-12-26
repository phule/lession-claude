from dotenv import load_dotenv
load_dotenv()

from anthropic import Anthropic 

client = Anthropic()
model = "claude-haiku-4-5"

messages = []

def add_user_message(messages, message):
    messages.append({"role": "user", "content": message})

def add_assistant_message(messages, message):
    messages.append({"role": "assistant", "content": message})

def trim_history(messages: list, max_turns: int = 20) -> list:
    """Cắt TẠI CHỖ: chỉ giữ `max_turns` lượt gần nhất (mỗi lượt = 2 tin nhắn).

    Tin cũ bị xoá khỏi chính list `messages` (không chỉ trong bản gửi đi).
    Tin đầu tiên còn lại luôn là "user". Trả về chính list đó cho tiện dùng.
    """
    if len(messages) > max_turns * 2:
        trimmed = messages[-max_turns * 2:]
        # Lượt đầu phải là "user"
        while trimmed and trimmed[0]["role"] != "user":
            trimmed = trimmed[1:]
        messages[:] = trimmed      # [:] = sửa đúng list gốc, không tạo list mới
    return messages

def chat(messages: list, model: str = model, max_tokens: int = 300, temperature: float = 0.7, verbose: bool = False,max_turns: int = 5) -> str:
    """
    Send a chat request to the Anthropic API and return the assistant's response.
    Nếu API lỗi thì để lỗi nổi lên (raise), không trả về gì, để khỏi lưu nhầm lỗi vào lịch sử.
    """
    trim_history(messages, max_turns=max_turns)   # cắt thẳng vào list gốc
    response = client.messages.create(
        model=model,
        messages=messages,
        max_tokens=max_tokens,          # API Messages dùng max_tokens (không phải max_tokens_to_sample)
        temperature=temperature,
    )
    if verbose:
        print(f"[usage] input={response.usage.input_tokens}, output={response.usage.output_tokens}")
    return response.content[0].text

def summarize_history(messages: list, keep_after: int = 40, chunk: int = 20):
    """Nén `chunk` tin nhắn cũ nhất thành 1 cặp tin tóm tắt khi history >= `keep_after`.

    Giả định: messages bắt đầu bằng "user" và các lượt xen kẽ user/assistant.
    Sửa trực tiếp list `messages` (không return).
    """
    if len(messages) < keep_after:
        return  # Chưa cần

    old_messages = messages[:chunk]
    # Gọi Claude tóm tắt. Nếu lỗi thì bỏ qua, history gốc vẫn còn nguyên.
    try:
        summary = chat(old_messages + [{
            "role": "user",
            "content": "Summarize the above conversation in 200 words."
        }], max_tokens=500)
    except Exception as e:
        print(f"[summarize skipped] {e}")
        return

    # Thay các tin cũ bằng 1 cặp tin tóm tắt (user rồi assistant, giữ thứ tự xen kẽ).
    messages[:chunk] = [{
        "role": "user",
        "content": f"[Context tóm tắt từ conversation cũ: {summary}]"
    }, {
        "role": "assistant",
        "content": "Understood, I'll continue with this context."
    }]

def chat_loop():

    messages = []
    
    print("chat with Claude (type 'exit' to quit)")
    
    while True:
        
        user_input = input("User: ")
        if user_input.lower() in ("exit", "quit"):
            break

        add_user_message(messages, user_input)
        summarize_history(messages)   # history dài thì nén phần cũ trước khi gửi
        answer = chat(messages)
        add_assistant_message(messages, answer)
        print(f"Assistant: {answer}")

chat_loop()