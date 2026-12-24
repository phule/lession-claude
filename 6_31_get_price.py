from collections.abc import Callable
from typing import Any

from dotenv import load_dotenv
load_dotenv()

from anthropic import Anthropic

client = Anthropic()
model = "claude-haiku-4-5"


def get_price(service: str) -> str:
    """Tra giá công một việc sửa xe."""
    PRICES = {"vá lốp": 30_000, "chỉnh phanh": 50_000}
    if service not in PRICES:
        raise ValueError(f"Không có việc '{service}'. Hợp lệ: {', '.join(PRICES)}")
    return f"{service}: {PRICES[service]} đồng"


get_price_schema = {
    "name": "get_price",  # phải trùng tên trong TOOL_FUNCTIONS
    "description": "Tra giá công một việc sửa xe. Dùng khi khách hỏi giá. Không đặt lịch.",
    "input_schema": {
        "type": "object",
        "properties": {"service": {"type": "string", "description": "Ví dụ: vá lốp"}},
        "required": ["service"],
    },
}

# Gom thành từng cặp, rồi từ đó sinh ra cả hai thứ cần dùng
ALL_TOOLS: list[dict[str, Any]] = [{"schema": get_price_schema, "function": get_price}]
ALL_SCHEMAS = [t["schema"] for t in ALL_TOOLS]  # đưa vào tools=
TOOL_FUNCTIONS: dict[str, Callable[..., str]] = {t["schema"]["name"]: t["function"] for t in ALL_TOOLS}


def run_tool(name: str, input_data: dict[str, Any]) -> str:
    if name not in TOOL_FUNCTIONS:
        raise ValueError(f"Không có công cụ {name}")
    return TOOL_FUNCTIONS[name](**input_data)


# ---------------------------------------------------------------------------
# Vòng lặp tool use
# ---------------------------------------------------------------------------
def chat(user_text: str) -> str:
    messages = [{"role": "user", "content": user_text}]

    while True:
        response = client.messages.create(
            model=model, max_tokens=4000, tools=ALL_SCHEMAS, messages=messages,
        )
        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason != "tool_use":
            return "".join(b.text for b in response.content if b.type == "text")

        # Claude có thể gọi nhiều tool cùng lúc: chạy hết, gửi tất cả kết quả trong MỘT tin nhắn user
        results = []
        for b in response.content:
            if b.type == "tool_use":
                try:
                    content, is_error = run_tool(b.name, b.input), False
                except Exception as e:           # lỗi thì báo lại cho Claude, không làm sập chương trình
                    content, is_error = f"Lỗi: {e}", True
                print(f"  [tool] {b.name}({b.input}) -> {content}")
                results.append({"type": "tool_result", "tool_use_id": b.id,
                                "content": content, "is_error": is_error})
        messages.append({"role": "user", "content": results})


if __name__ == "__main__":
    print([s["name"] for s in ALL_SCHEMAS])
    print(run_tool("get_price", {"service": "vá lốp"}))  # đúng như Claude gửi: tên và input
    for cau_hoi in (
        "Vá lốp giá bao nhiêu?",
        "Cho em hỏi giá vá lốp và chỉnh phanh, tổng cộng bao nhiêu?",
        "Thay xích giá bao nhiêu?",          # không có trong bảng giá -> hàm raise ValueError
    ):
        print(f"\n== Khách: {cau_hoi}")
        print("Bot:", chat(cau_hoi))
