# ===========================================================================
# b6_38_tool_v2.py: bản cập nhật của b6_38_tool.py theo bài "Fine grained tool calling"
# (b6_38_tool.py được giữ nguyên để so sánh).
#
# Khác với b6_38_tool.py:
#   1. Bật fine-grained bằng "eager_input_streaming": True TRÊN TỪNG TOOL
#      (đúng như bài học), thay vì dùng betas.
#   2. Dùng chunk.snapshot: dict tham số đã ghép được TÍNH ĐẾN HIỆN TẠI.
#   3. Bọc vòng lặp stream bằng try/except ValueError, vì khi bật fine-grained
#      API KHÔNG kiểm tra JSON nữa, có thể nhận về JSON hỏng.
# ===========================================================================

# Đọc file .env để lấy ANTHROPIC_API_KEY.
from dotenv import load_dotenv
load_dotenv()

from anthropic import Anthropic
# ToolParam: kiểu dữ liệu (thực chất là dict) dùng để khai báo một công cụ.
# Message / BetaMessage: kiểu tin nhắn của API. stream.get_final_message() trả về
# BetaMessage, nên ta cần nhận biết cả hai kiểu.
from anthropic.types import ToolParam, Message
from anthropic.types.beta import BetaMessage


# ---------------------------------------------------------------------------
# PHẦN 1: CÔNG CỤ save_article
# ---------------------------------------------------------------------------
def save_article(**kwargs):
    """Giả lập việc lưu bài báo. Ứng dụng thật sẽ ghi vào cơ sở dữ liệu hoặc file."""
    return "Article saved!"


save_article_schema = ToolParam({
    "name": "save_article",
    "description": "Saves a scholarly journal article",
    "input_schema": {
        "type": "object",
        "properties": {
            "abstract": {
                "type": "string",
                "description": "Abstract of the article. One sentence max",
            },
            "meta": {
                "type": "object",
                "description": "Metadata about the article",
                "properties": {
                    "title": {"type": "string", "description": "Title of the article"},
                    "author": {"type": "string", "description": "Name of the author"},
                    "word_count": {"type": "integer", "description": "Approximate number of words"},
                },
                "required": ["title", "author"],
            },
        },
        "required": ["abstract", "meta"],
        "additionalProperties": False,
    },
})


# ---------------------------------------------------------------------------
# PHẦN 2: CÁC HÀM TRỢ GIÚP
# ---------------------------------------------------------------------------
client = Anthropic()
model = "claude-haiku-4-5"


def add_user_message(messages, message):
    """Thêm lượt nói của NGƯỜI DÙNG (nhận chuỗi, danh sách khối hoặc Message)."""
    user_message = {
        "role": "user",
        "content": message.content if isinstance(message, (Message, BetaMessage)) else message
    }
    messages.append(user_message)


def add_assistant_message(messages, message):
    """Thêm lượt nói của CLAUDE (nhận chuỗi, danh sách khối hoặc Message)."""
    assistant_message = {
        "role": "assistant",
        "content": message.content if isinstance(message, (Message, BetaMessage)) else message
    }
    messages.append(assistant_message)


def chat_stream(messages, system=None, temperature=1.0, stop_sequences=[],
                tools=None, tool_choice=None, betas=[]):
    """Giống chat() ở b6_36_tool.py nhưng trả về một STREAM thay vì Message hoàn chỉnh.

    Dùng với `with`:  with chat_stream(...) as stream:  rồi lặp qua các chunk.
    """
    params = {
        "model": model,
        "max_tokens": 1000,
        "messages": messages,
        "temperature": temperature,
        "stop_sequences": stop_sequences,
    }

    # tool_choice: ép Claude dùng công cụ, ví dụ {"type": "tool", "name": "save_article"}.
    if tool_choice:
        params["tool_choice"] = tool_choice

    if tools:
        params["tools"] = tools

    if system:
        params["system"] = system

    # betas: tính năng thử nghiệm (cách CŨ để bật fine-grained, xem chú thích ở Phần 3).
    if betas:
        params["betas"] = betas

    # client.beta.messages.stream là phiên bản stream có hỗ trợ tham số betas.
    return client.beta.messages.stream(**params)


def run_tool(tool_name, tool_input):
    """Chạy MỘT công cụ theo tên với tham số do Claude chọn."""
    if tool_name == "save_article":
        return save_article(**tool_input)
    raise ValueError(f"Unknown tool: {tool_name}")


def run_tools(message):
    """Chạy TẤT CẢ công cụ Claude đề nghị trong một Message, trả về các khối tool_result."""
    tool_requests = [block for block in message.content if block.type == "tool_use"]
    tool_result_blocks = []

    for tool_request in tool_requests:
        try:
            tool_output = run_tool(tool_request.name, tool_request.input)
            tool_result_block = {
                "type": "tool_result",
                "tool_use_id": tool_request.id,   # phải KHỚP id của khối tool_use
                "content": str(tool_output),
                "is_error": False,
            }
        except Exception as e:
            # Công cụ lỗi: báo lại cho Claude chứ không làm sập chương trình.
            tool_result_block = {
                "type": "tool_result",
                "tool_use_id": tool_request.id,
                "content": f"Error: {e}",
                "is_error": True,
            }
        tool_result_blocks.append(tool_result_block)

    return tool_result_blocks


# ---------------------------------------------------------------------------
# PHẦN 3: VÒNG HỘI THOẠI (có streaming)
# ---------------------------------------------------------------------------
def run_conversation(messages, tools=[], tool_choice=None, fine_grained=False):
    # --- Bật fine-grained: thêm "eager_input_streaming": True vào TỪNG tool. ---
    # {**tool, "eager_input_streaming": True} copy dict của tool và thêm một khóa,
    # nên schema gốc không bị sửa. Khi bật, API KHÔNG kiểm tra JSON và gửi mảnh
    # ngay khi Claude viết ra (không chờ đủ một cặp khóa-giá trị cấp cao nhất).
    if fine_grained:
        tools = [{**tool, "eager_input_streaming": True} for tool in tools]

    # (Cách CŨ trong video, dùng betas. Vẫn chạy được nhưng bài học dùng cách trên:)
    # betas=["fine-grained-tool-streaming-2025-05-14"] if fine_grained else []

    while True:
        # Các khóa cấp cao nhất đã thấy trong snapshot (để in mỗi khóa đúng 1 lần).
        seen_keys = []

        with chat_stream(
            messages,
            tools=tools,
            tool_choice=tool_choice,
        ) as stream:
            try:
                for chunk in stream:
                    # Chunk chữ: in ngay, không xuống dòng.
                    if chunk.type == "text":
                        print(chunk.text, end="")

                    # Bắt đầu một khối nội dung: nếu là tool_use thì in tên công cụ.
                    if chunk.type == "content_block_start":
                        if chunk.content_block.type == "tool_use":
                            print(f'\n>>> Tool Call: "{chunk.content_block.name}"')

                    # Mảnh JSON tham số của công cụ.
                    if chunk.type == "input_json" and chunk.partial_json:
                        # partial_json: mảnh THÔ vừa nhận, in ngay.
                        print(chunk.partial_json, end="")

                        # snapshot: dict tham số đã được ghép từ mọi mảnh TÍNH ĐẾN GIỜ.
                        # Khi một khóa cấp cao nhất mới xuất hiện, báo cho người dùng.
                        for key in chunk.snapshot:
                            if key not in seen_keys:
                                seen_keys.append(key)
                                print(f'\n    [snapshot] đã xuất hiện khóa "{key}"\n')

                    # Kết thúc một khối nội dung: xuống dòng.
                    if chunk.type == "content_block_stop":
                        print("\n")

            except ValueError as error:
                # Khi bật fine-grained, API không kiểm tra JSON, nên Claude có thể
                # sinh JSON hỏng (ví dụ "word_count": undefined). SDK ném ValueError.
                # Tham số chưa đầy đủ/không hợp lệ -> KHÔNG chạy công cụ với chúng.
                print(f"\n[!] JSON tham số không hợp lệ, bỏ qua lượt này: {error}")
                return messages

            # Sau khi stream xong, lấy Message HOÀN CHỈNH (gộp mọi mảnh lại).
            response = stream.get_final_message()

        # Lưu lượt nói của Claude vào lịch sử.
        add_assistant_message(messages, response)

        # Claude không đề nghị gọi công cụ nữa -> đây là câu trả lời cuối.
        if response.stop_reason != "tool_use":
            break

        # Chạy công cụ rồi gửi kết quả lại (role = "user").
        tool_results = run_tools(response)
        add_user_message(messages, tool_results)

        # Nếu đã ÉP dùng công cụ (tool_choice), dừng ở đây. Nếu cứ lặp, Claude sẽ bị
        # ép gọi công cụ đó mãi mãi và không bao giờ trả lời xong.
        if tool_choice:
            break

    return messages


# ---------------------------------------------------------------------------
# PHẦN 4: CHẠY THỬ
# ---------------------------------------------------------------------------
messages = []

add_user_message(
    messages,
    "Create and save a fake computer science article"
)

# fine_grained=True : bật eager_input_streaming (JSON đến ngay từng mảnh).
# Đổi thành fine_grained=False (hoặc bỏ dòng này) để dùng chế độ mặc định, có kiểm tra JSON.
run_conversation(
    messages,
    tools=[save_article_schema],
    fine_grained=True,
)
