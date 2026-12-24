from dotenv import load_dotenv
load_dotenv()

from anthropic import Anthropic
from anthropic.types import ToolParam

client = Anthropic()
model = "claude-haiku-4-5"


def create_booking(day: str, vehicle_type: str, services: list[str], customer: dict[str, str]) -> str:
    """Giữ chỗ sửa xe. Trả về câu xác nhận."""
    if not services:
        raise ValueError("Cần ít nhất một việc trong 'services'")
    return f"Đã giữ chỗ ngày {day} cho {customer['ten']} ({vehicle_type}): {', '.join(services)}"


create_booking_schema: ToolParam = {
    "name": "create_booking",
    "description": (
        "Đặt lịch sửa xe tại tiệm. Dùng khi khách đã nói rõ ngày muốn mang xe tới. "
        "Nếu chưa biết ngày hoặc loại xe, hãy hỏi trước khi gọi. "
        "Công cụ chỉ giữ chỗ, không báo giá. "
        "Chỉ cần tên khách; số điện thoại là tùy chọn, KHÔNG hỏi thêm nếu khách không nói."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "day": {"type": "string", "description": "Ngày hẹn, dạng YYYY-MM-DD"},
            "vehicle_type": {"type": "string", "enum": ["dap", "dien", "dia_hinh"]},
            "services": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Các việc cần làm, ví dụ ['vá lốp', 'chỉnh phanh']",
            },
            "customer": {
                "type": "object",
                "properties": {"ten": {"type": "string"}, "phone": {"type": "string"}},
                "required": ["ten"],
            },
        },
        "required": ["day", "vehicle_type", "services", "customer"],
    },
    "input_examples": [
        {"day": "2027-01-05", "vehicle_type": "dap", "services": ["vá lốp"], "customer": {"ten": "Hà"}},
    ],
}

# Tên tool -> hàm Python thật sự chạy
TOOLS = {"create_booking": create_booking}


def run_tool(name: str, tool_input: dict) -> tuple[str, bool]:
    """Gọi hàm thật. Trả về (nội dung, is_error). Lỗi thì báo lại cho Claude chứ không làm sập chương trình."""
    try:
        return str(TOOLS[name](**tool_input)), False
    except Exception as e:
        return f"Lỗi: {e}", True


def chat(user_text: str) -> str:
    messages = [{"role": "user", "content": user_text}]

    while True:
        response = client.messages.create(
            model=model,
            max_tokens=4000,
            tools=[create_booking_schema],
            messages=messages,
        )
        messages.append({"role": "assistant", "content": response.content})

        # Claude không đề nghị gọi tool nữa -> đây là câu trả lời cuối
        if response.stop_reason != "tool_use":
            return "".join(b.text for b in response.content if b.type == "text")

        # Chạy MỌI tool mà Claude yêu cầu, rồi gửi kết quả về trong MỘT tin nhắn user
        results = []
        for b in response.content:
            if b.type == "tool_use":
                print(f"[tool] {b.name}({b.input})")
                content, is_error = run_tool(b.name, b.input)
                print(f"[kết quả] {content}")
                results.append({
                    "type": "tool_result",
                    "tool_use_id": b.id,
                    "content": content,
                    "is_error": is_error,
                })
        messages.append({"role": "user", "content": results})


if __name__ == "__main__":
    print(chat("Em là Hà, mai em mang xe đạp qua vá lốp. Hôm nay là 2027-01-04."))
