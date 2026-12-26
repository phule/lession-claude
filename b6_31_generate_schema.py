"""Nhờ Claude viết khai báo công cụ (tool schema) từ mã nguồn của một hàm, rồi kiểm tra.

Khác b6_31_get_price.py: ở đó schema viết tay và được dùng để Claude gọi tool.
Ở đây schema do Claude SINH RA làm bản nháp. Kết quả cần được kiểm tra trước khi dùng.
"""
import inspect
import json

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


def generate_tool_schema(func) -> dict:
    """Đưa mã nguồn của `func` cho Claude, nhận về schema dạng dict."""
    request_text = (
        "Viết khai báo công cụ cho hàm dưới đây theo dạng JSON của Claude API, gồm name, "
        "description (3 đến 4 câu, có nói khi nào không dùng) và input_schema. "
        "Không ghi giá hay dữ liệu cụ thể vào description. Chỉ trả về JSON.\n\n"
        f"<ham>\n{inspect.getsource(func)}</ham>"
    )
    response = client.messages.create(
        model=model, max_tokens=4000, temperature=0,
        messages=[{"role": "user", "content": request_text}],
    )
    text = "".join(b.text for b in response.content if b.type == "text").strip()
    if text.startswith("```"):      # Claude hay bọc JSON trong rào ```json
        text = text.strip("`").removeprefix("json").strip()
    return json.loads(text)


def check_schema(schema: dict, func) -> list[str]:
    """So khai báo với chữ ký hàm thật. Trả về danh sách lỗi (rỗng = khớp).

    Chỉ kiểm tra name và tham số, KHÔNG đánh giá chất lượng description.
    """
    loi = []
    for key in ("name", "description", "input_schema"):
        if key not in schema:
            loi.append(f"thiếu '{key}'")
    if loi:
        return loi
    if schema["name"] != func.__name__:
        loi.append(f"name là '{schema['name']}', hàm tên '{func.__name__}'")
    sig = inspect.signature(func).parameters
    props = schema["input_schema"].get("properties", {})
    required = set(schema["input_schema"].get("required", []))
    for name, p in sig.items():
        if name not in props:
            loi.append(f"thiếu tham số '{name}' trong properties")
        must = p.default is inspect.Parameter.empty        # không có giá trị mặc định -> bắt buộc
        if must and name not in required:
            loi.append(f"'{name}' bắt buộc nhưng không có trong required")
        if not must and name in required:
            loi.append(f"'{name}' có giá trị mặc định nhưng bị đặt là required")
    for name in props:
        if name not in sig:
            loi.append(f"có tham số '{name}' không tồn tại trong hàm")
    return loi


if __name__ == "__main__":
    schema = generate_tool_schema(get_price)
    print(json.dumps(schema, ensure_ascii=False, indent=2))

    loi = check_schema(schema, get_price)
    print("\n✅ Khớp với hàm" if not loi else "\n❌ " + "; ".join(loi))
