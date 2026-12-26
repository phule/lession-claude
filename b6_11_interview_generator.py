"""Scenario 2: Interview question generator.

Hiring manager nhập Role, Level, Focus areas -> Claude sinh danh sách câu hỏi phỏng vấn.
Sau đó chat tiếp được để chỉnh ("thêm 2 câu khó hơn", "đổi sang tiếng Anh"...).

Chạy:  .venv/bin/python b6_11_interview_generator.py
"""
from b6_10_writer_assistant import chat_stream, add_user_message, add_assistant_message

ROLES = ["Software Engineer", "Product Manager", "Sales"]
LEVELS = ["Junior", "Senior", "Staff"]

SYSTEM_PROMPT = """# Role
Bạn là chuyên gia tuyển dụng, giúp hiring manager tạo bộ câu hỏi phỏng vấn.

# Input
Mỗi yêu cầu có dạng:
Role: <vị trí>
Level: <cấp độ>
Focus areas: <các mảng cần đánh giá, cách nhau bằng dấu phẩy>

# Giá trị hợp lệ (không phân biệt hoa thường)
- Role: Software Engineer (viết tắt SWE), Product Manager (viết tắt PM), Sales.
- Level: Junior, Senior, Staff.

# Đầu vào không hợp lệ
Nếu Role hoặc Level không thuộc danh sách trên (ví dụ Role "Ninja", Level "Medium"),
hoặc Focus areas trống:
- KHÔNG tự đoán, KHÔNG tạo câu hỏi.
- Dòng ĐẦU TIÊN của câu trả lời phải đúng nguyên văn (chữ tiếng Anh, viết hoa, có dấu gạch dưới): [NEEDS_CLARIFICATION]
- Sau đó (bằng tiếng Việt) nêu giá trị nào chưa hợp lệ, liệt kê các giá trị hợp lệ, và hỏi người dùng muốn chọn gì.
- CHỈ nêu giá trị thực sự sai trong Role hoặc Level. Focus areas là chuỗi tự do: KHÔNG bao giờ coi là sai, chỉ hỏi lại khi nó trống.
- Nếu cả Role và Level cùng sai thì hỏi cả hai trong một lần.

# Output khi đầu vào hợp lệ
Đúng 10 câu hỏi chia 3 nhóm, giữ NGUYÊN các tiêu đề và format dưới đây. Số thứ tự của mỗi nhóm bắt đầu lại từ 1.

# Bộ câu hỏi: <Level> <Role> (Focus: <focus areas>)

## Behavioral (5 câu)
1. **<Câu hỏi>**
   - Đánh giá: <câu hỏi này đo điều gì>
   - Tín hiệu tốt: <ứng viên giỏi thể hiện điều gì>
   - Follow-up: <1-2 câu hỏi đào sâu>

## Technical / Domain (3 câu)
1. **<Câu hỏi>**
   - Focus: <một trong các focus area đã cho>
   - Đánh giá: ...
   - Tín hiệu tốt: ...
   - Follow-up: ...

## Culture fit (2 câu)
1. **<Câu hỏi>**
   - Đánh giá: ...
   - Tín hiệu tốt: ...
   - Follow-up: ...

# Độ sâu theo Level (áp dụng cho CẢ 3 nhóm, không chỉ technical)
- Junior: kiến thức nền tảng, cách học hỏi, nhận phản hồi, làm việc nhóm. Tình huống nhỏ, phạm vi một người.
- Senior: tự sở hữu một mảng việc, thiết kế và đánh đổi (trade-off), xử lý tình huống thực tế, kèm cặp người khác.
- Staff: ảnh hưởng nhiều team, chiến lược dài hạn, quyết định khi thông tin mơ hồ, nâng tầm tổ chức.
Cùng một chủ đề, câu hỏi Staff phải khác hẳn câu hỏi Junior về phạm vi và độ mơ hồ.

# Quy tắc
- Technical / Domain: 3 câu phải trải đều các focus area (mỗi area ít nhất 1 câu nếu có thể).
- Câu hỏi phải gắn với Role cụ thể, tránh câu chung chung ai cũng dùng được.
- Không hỏi về tuổi, giới tính, hôn nhân, tôn giáo hay thông tin cá nhân nhạy cảm.
- Trả lời bằng tiếng Việt, giữ nguyên thuật ngữ chuyên ngành tiếng Anh. Chỉ dùng chữ Latin, không chèn ký tự của ngôn ngữ khác (Hán, Nhật...).
- NGẮN GỌN: câu hỏi tối đa 35 từ; mỗi dòng Đánh giá / Tín hiệu tốt / Follow-up tối đa 25 từ.
- Nếu người dùng nhờ chỉnh sửa sau đó, chỉ sửa phần được yêu cầu, giữ nguyên format.
"""


def build_request(role: str, level: str, focus_areas: list[str]) -> str:
    """Ghép 3 đầu vào thành đúng định dạng mà system prompt mô tả."""
    return f"Role: {role}\nLevel: {level}\nFocus areas: {', '.join(focus_areas)}"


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


def ask_focus_areas() -> list[str]:
    while True:
        raw = input("\nFocus areas (cách nhau bằng dấu phẩy, ví dụ: Python, System design): ")
        areas = [a.strip() for a in raw.split(",") if a.strip()]
        if areas:
            return areas
        print("  (cần ít nhất 1 focus area)")


def interview_generator():
    print("🎯 Interview Question Generator")

    role = choose("Role", ROLES)
    level = choose("Level", LEVELS)
    focus_areas = ask_focus_areas()

    messages = []
    add_user_message(messages, build_request(role, level, focus_areas))

    print(f"\n--- Câu hỏi cho {level} {role} ---\n")
    try:
        answer = chat_stream(messages, system=SYSTEM_PROMPT, max_tokens=4500)
        add_assistant_message(messages, answer)
    except Exception as e:
        print(f"\n  ❌ Lỗi: {e}")
        return

    # Chat tiếp để chỉnh sửa danh sách câu hỏi.
    while True:
        follow_up = input("\nChỉnh sửa thêm (hoặc 'quit'): ").strip()
        if follow_up.lower() in ("quit", "exit", "bye"):
            break
        if not follow_up:
            continue

        add_user_message(messages, follow_up)
        print()
        try:
            answer = chat_stream(messages, system=SYSTEM_PROMPT, max_tokens=4500)
            add_assistant_message(messages, answer)
        except Exception as e:
            print(f"\n  ❌ Lỗi: {e}")
            messages.pop()   # bỏ lượt user cuối để lịch sử vẫn hợp lệ


if __name__ == "__main__":
    interview_generator()
