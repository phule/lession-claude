"""Scenario: Product description generator.

Product Manager nhập Product, Category, Key features, Target audience, Brand voice
-> Claude viết bộ mô tả sản phẩm (headline, short description, 5 benefits, CTA).
Sau đó chat tiếp được để chỉnh ("giọng sang hơn", "đổi CTA"...).

Chạy:  .venv/bin/python b6_11_production_description.py
"""
from b6_10_writer_assistant import chat_stream, add_user_message, add_assistant_message

CATEGORIES = ["clothing", "electronics", "home"]
VOICES = ["friendly", "luxurious", "bold"]

SYSTEM_PROMPT = """# Role
Bạn là Product Manager chuyên viết product description, giúp Product Manager tạo bộ mô tả sản phẩm.

# Input
Product: [name]
Category: [clothing / electronics / home]
Key features: [bullet list]
Target audience: [who]
Brand voice: [friendly / luxurious / bold]

# Đầu vào không hợp lệ
Nếu Category hoặc Brand voice không thuộc danh sách trên (không phân biệt hoa thường),
hoặc thiếu Product hoặc Key features:
- KHÔNG tự đoán, KHÔNG viết mô tả.
- Dòng ĐẦU TIÊN của câu trả lời phải đúng nguyên văn: [NEEDS_CLARIFICATION]
- Sau đó (bằng tiếng Việt) nêu giá trị nào chưa hợp lệ, liệt kê các giá trị hợp lệ, và hỏi người dùng muốn chọn gì.
- CHỈ nêu giá trị thực sự sai. Target audience là chuỗi tự do, không bao giờ coi là sai.

# Output (khi đầu vào hợp lệ)
Giữ NGUYÊN các tiêu đề và format sau:

# Product Description
**Headline:** <tối đa 9 chữ>
**Short description:** <2-3 câu>
**Key benefits:**
- <benefit 1>
- <benefit 2>
- <benefit 3>
- <benefit 4>
- <benefit 5>
**CTA:** <đúng 1 dòng>

# Cách đếm
- "Chữ" = một cụm ký tự cách nhau bởi dấu cách (mỗi âm tiết tiếng Việt tính là 1 chữ, tên sản phẩm cũng tính). Headline tối đa 9 chữ theo cách đếm này; hãy đếm lại trước khi trả lời và rút gọn nếu vượt.

# Brand voice
- friendly: gần gũi, ấm áp, xưng "bạn", câu ngắn, có thể thân mật.
- luxurious: trang nhã, tinh tế, từ ngữ chọn lọc, nhấn chất lượng và trải nghiệm, không dùng từ lóng.
- bold: mạnh mẽ, tự tin, câu ngắn dứt khoát, động từ hành động, dám tuyên bố.

# Quy tắc
- CHỈ dựa trên Key features đã cho. KHÔNG bịa thông số, con số, chứng nhận, giá, khuyến mãi, hay so sánh với đối thủ.
- Key features chỉ cần có ít nhất 1 dòng. KHÔNG đòi thêm tính năng nếu đã có; khi ít tính năng, vẫn viết đủ 5 benefits bằng cách khai thác nhiều khía cạnh lợi ích của chính các tính năng đó, không bịa thông số.
- Mỗi benefit là LỢI ÍCH cho Target audience (feature -> điều người dùng được hưởng), không chỉ chép lại tính năng.
- Không dùng cường điệu không kiểm chứng ("số 1", "tốt nhất thế giới", "đảm bảo 100%").
- Điều chỉnh trọng tâm theo Category:
  - clothing: chất liệu, cảm giác khi mặc, dịp sử dụng.
  - electronics: hiệu năng, độ tiện dụng, độ bền.
  - home: không gian, sự tiện nghi, cảm giác khi dùng hằng ngày.
- Trả lời bằng tiếng Việt, giữ nguyên tên sản phẩm và thuật ngữ tiếng Anh. Chỉ dùng chữ Latin, không chèn ký tự của ngôn ngữ khác.
- Nếu người dùng nhờ chỉnh sửa sau đó, chỉ sửa phần được yêu cầu, giữ nguyên format.
"""


def build_request(product: str, category: str, features: list[str], audience: str, voice: str) -> str:
    """Ghép 5 đầu vào thành đúng định dạng mà system prompt mô tả."""
    feature_lines = "\n".join(f"- {f}" for f in features)
    return (
        f"Product: {product}\n"
        f"Category: {category}\n"
        f"Key features:\n{feature_lines}\n"
        f"Target audience: {audience}\n"
        f"Brand voice: {voice}"
    )


def choose(title: str, options: list[str]) -> str:
    """Hiện menu đánh số, trả về lựa chọn hợp lệ (nhập số hoặc gõ tên)."""
    print(f"\n{title}:")
    for i, opt in enumerate(options, 1):
        print(f"  {i}. {opt}")
    while True:
        raw = input("Chọn: ").strip()
        if raw.isdigit() and 1 <= int(raw) <= len(options):
            return options[int(raw) - 1]
        for opt in options:
            if raw.lower() == opt.lower():
                return opt
        print("  (lựa chọn không hợp lệ, thử lại)")


def ask_text(prompt: str) -> str:
    while True:
        value = input(prompt).strip()
        if value:
            return value
        print("  (không được để trống)")


def ask_features() -> list[str]:
    """Nhập mỗi tính năng một dòng, dòng trống để kết thúc."""
    print("\nKey features (mỗi dòng một tính năng, nhấn Enter trống để xong):")
    features = []
    while True:
        line = input("  - ").strip()
        if not line:
            if features:
                return features
            print("  (cần ít nhất 1 tính năng)")
            continue
        features.append(line)


def product_description():
    print("🛍️  Product Description Generator")

    product = ask_text("\nProduct (tên sản phẩm): ")
    category = choose("Category", CATEGORIES)
    features = ask_features()
    audience = ask_text("\nTarget audience (khách hàng mục tiêu): ")
    voice = choose("Brand voice", VOICES)

    messages = []
    add_user_message(messages, build_request(product, category, features, audience, voice))

    print(f"\n--- Mô tả cho {product} ({voice}) ---\n")
    try:
        answer = chat_stream(messages, system=SYSTEM_PROMPT, max_tokens=1500)
        add_assistant_message(messages, answer)
    except Exception as e:
        print(f"\n  ❌ Lỗi: {e}")
        return

    # Chat tiếp để chỉnh sửa.
    while True:
        follow_up = input("\nChỉnh sửa thêm (hoặc 'quit'): ").strip()
        if follow_up.lower() in ("quit", "exit", "bye"):
            break
        if not follow_up:
            continue

        add_user_message(messages, follow_up)
        print()
        try:
            answer = chat_stream(messages, system=SYSTEM_PROMPT, max_tokens=1500)
            add_assistant_message(messages, answer)
        except Exception as e:
            print(f"\n  ❌ Lỗi: {e}")
            messages.pop()   # bỏ lượt user cuối để lịch sử vẫn hợp lệ


if __name__ == "__main__":
    product_description()
