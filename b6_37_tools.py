import json
from collections.abc import Callable
from types import SimpleNamespace
from typing import Any

STOCK = {"AO123": 4, "QU456": 0}
PRICES = {"AO123": 250_000, "QU456": 320_000}


def get_stock(product_id: str) -> dict:
    if product_id not in STOCK:
        raise ValueError(f"Không tìm thấy mã '{product_id}'. Mã hợp lệ: {', '.join(STOCK)}")
    return {"product_id": product_id, "con": STOCK[product_id]}


get_stock_schema = {
    "name": "get_stock",
    "description": "Tra số lượng còn của một mã hàng. Không trả giá.",
    "input_schema": {"type": "object", "properties": {"product_id": {"type": "string"}}, "required": ["product_id"]},
}


def get_price(product_id: str) -> dict:
    if product_id not in PRICES:
        raise ValueError(f"Không tìm thấy mã '{product_id}'. Mã hợp lệ: {', '.join(PRICES)}")
    return {"product_id": product_id, "gia": PRICES[product_id]}


get_price_schema = {
    "name": "gia",
    "description": "Tra giá bán của một mã hàng. Không trả số tồn.",
    "input_schema": {"type": "object", "properties": {"product_id": {"type": "string"}}, "required": ["product_id"]},
}

TOOL_FUNCTIONS: dict[str, Callable[..., Any]] = {"get_stock": get_stock, "gia": get_price}


def run_tool(name: str, input_data: dict) -> Any:
    if name not in TOOL_FUNCTIONS:
        raise ValueError(f"Không có công cụ tên {name}")
    return TOOL_FUNCTIONS[name](**input_data)


def run_tools(tool_uses: list) -> list[dict]:
    """Chạy mọi lời gọi của một lượt. Không bao giờ ném ngoại lệ."""
    results = []
    for word in tool_uses:
        try:
            output, is_error = json.dumps(run_tool(word.name, word.input), ensure_ascii=False), False
        except Exception as e:
            output, is_error = f"Error: {e}", True
        results.append({"type": "tool_result", "tool_use_id": word.id, "content": output, "is_error": is_error})
    return results


if __name__ == "__main__":
    # Giả các khối tool_use Claude gửi về, để thử mà không cần gọi API
    call_error = [
        SimpleNamespace(id="t1", name="get_stock", input={"product_id": "AO123"}),
        SimpleNamespace(id="t2", name="get_stock", input={"product_id": "XX999"}),
        SimpleNamespace(id="t3", name="gia", input={"code": "AO123"}),
    ]
    for r in run_tools(call_error):
        print(r["tool_use_id"], r["is_error"], r["content"])
