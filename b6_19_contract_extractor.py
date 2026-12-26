"""Trích xuất các điều khoản mục tiêu từ một hợp đồng dài, trả về JSON.

Ý chính của ví dụ "hợp đồng 500 trang":
  - Đưa TÀI LIỆU lên trước (trong thẻ <contract>), câu hỏi/yêu cầu đặt SAU cùng.
  - Bắt Claude trích NGUYÊN VĂN kèm số điều khoản, rồi kiểm tra bằng code là đoạn trích có thật trong hợp đồng.
  - Hợp đồng quá dài thì chia theo ARTICLE, trích từng phần rồi gộp kết quả.

Chạy:  .venv/bin/python b6_19_contract_extractor.py                    (dùng b6_19_sample_contract.txt + chạy bộ kiểm tra)
       .venv/bin/python b6_19_contract_extractor.py duong_dan_file.txt  (trích từ hợp đồng của bạn)
"""
import json
import re
import sys
from pathlib import Path

from dotenv import load_dotenv
load_dotenv()

from anthropic import Anthropic

client = Anthropic()
model = "claude-haiku-4-5"

# key trong JSON -> tên điều khoản
TARGET_CLAUSES = {
    "payment_terms": "Payment terms",
    "termination_conditions": "Termination conditions",
    "ip_ownership": "IP ownership",
    "dispute_resolution": "Dispute resolution",
}

# Quá ngưỡng này thì chia nhỏ hợp đồng. 500 trang ~ 1,5 triệu ký tự ~ vượt cửa sổ ngữ cảnh 200k token.
MAX_CHARS_PER_REQUEST = 300_000

PREFILL = "```json"      # KHÔNG kết thúc bằng "\n" (API trả 400)
STOP = ["```"]


def build_prompt(contract_text: str) -> str:
    # Tài liệu đặt trước, yêu cầu đặt sau cùng (tài liệu dài thì Claude làm tốt hơn khi câu hỏi nằm cuối)
    clauses = "\n".join(f"{i}. {name} (key: {key})" for i, (key, name) in enumerate(TARGET_CLAUSES.items(), 1))
    return f"""<contract>
{contract_text}
</contract>

<target_clauses>
{clauses}
</target_clauses>

Extract each target clause from contract. Return as JSON.

Format (use exactly these keys):
{{
  "payment_terms": {{"found": true, "passages": [{{"section": "4.2", "quote": "..."}}]}},
  "termination_conditions": {{"found": false, "passages": []}},
  ...
}}

Rules:
- A clause may be spread over several sections: list every relevant passage, each with its section number.
- "quote" must be copied word for word from the contract. No paraphrase, no ellipsis, no edits.
- Only include text that really states the clause. Do not include passages that merely mention the topic in passing.
- If the contract has no such clause, use {{"found": false, "passages": []}}. Never invent text.
- The contract may be only an excerpt: report only what is in the text above."""


def normalize(text: str) -> str:
    """Gộp mọi khoảng trắng và xuống dòng thành 1 dấu cách để so sánh nguyên văn."""
    return re.sub(r"\s+", " ", text).strip()


def validate(result: dict, contract_text: str) -> None:
    """Raise ValueError nếu sai định dạng hoặc có đoạn trích KHÔNG nằm trong hợp đồng (Claude bịa)."""
    if not isinstance(result, dict) or set(result) != set(TARGET_CLAUSES):
        raise ValueError(f"Cần đúng các key {list(TARGET_CLAUSES)}, nhận được: {list(result) if isinstance(result, dict) else result!r}")
    haystack = normalize(contract_text)
    for key, item in result.items():
        if not isinstance(item, dict) or not isinstance(item.get("found"), bool) or not isinstance(item.get("passages"), list):
            raise ValueError(f"'{key}' sai cấu trúc: {item!r}")
        if item["found"] != bool(item["passages"]):
            raise ValueError(f"'{key}': found={item['found']} nhưng có {len(item['passages'])} đoạn")
        for p in item["passages"]:
            if not isinstance(p, dict) or not {"section", "quote"} <= set(p):
                raise ValueError(f"'{key}' có đoạn sai cấu trúc: {p!r}")
            if normalize(p["quote"]) not in haystack:
                raise ValueError(f"'{key}' mục {p['section']}: đoạn trích KHÔNG có nguyên văn trong hợp đồng: {p['quote'][:80]!r}")


def extract_chunk(contract_text: str, retries: int = 2) -> dict:
    """Trích điều khoản từ một đoạn hợp đồng vừa cửa sổ ngữ cảnh. Thử lại nếu JSON sai hoặc có trích dẫn bịa."""
    prompt = build_prompt(contract_text)
    last_error = None
    for _ in range(retries + 1):
        response = client.messages.create(
            model=model,
            max_tokens=3000,
            temperature=0,
            messages=[{"role": "user", "content": prompt}, {"role": "assistant", "content": PREFILL}],
            stop_sequences=STOP,
        )
        if response.stop_reason == "max_tokens":
            last_error = ValueError("Kết quả bị cắt vì hết max_tokens")
            continue
        try:
            result = json.loads(response.content[0].text.strip())
            validate(result, contract_text)
            return result
        except (json.JSONDecodeError, ValueError) as e:
            last_error = e
    raise last_error


def split_by_article(contract_text: str, max_chars: int) -> list[str]:
    """Chia hợp đồng thành các khối <= max_chars, cắt ở ranh giới 'ARTICLE n'. Phần mở đầu đi cùng khối đầu."""
    parts = re.split(r"(?m)^(?=ARTICLE \d+)", contract_text)
    chunks, current = [], ""
    for part in parts:
        if current and len(current) + len(part) > max_chars:
            chunks.append(current)
            current = ""
        current += part
    if current:
        chunks.append(current)
    return chunks


def extract_clauses(contract_text: str, max_chars: int = MAX_CHARS_PER_REQUEST) -> dict:
    """Hợp đồng ngắn: một lần gọi. Hợp đồng dài: chia khối, trích từng khối rồi gộp."""
    if len(contract_text) <= max_chars:
        return extract_chunk(contract_text)

    merged = {key: {"found": False, "passages": []} for key in TARGET_CLAUSES}
    chunks = split_by_article(contract_text, max_chars)
    print(f"  (hợp đồng {len(contract_text):,} ký tự, chia thành {len(chunks)} khối)")
    for chunk in chunks:
        for key, item in extract_chunk(chunk).items():
            merged[key]["passages"].extend(item["passages"])
            merged[key]["found"] = merged[key]["found"] or item["found"]
    return merged


def show(result: dict) -> None:
    for key, name in TARGET_CLAUSES.items():
        item = result[key]
        print(f"\n■ {name}: {'có' if item['found'] else 'KHÔNG tìm thấy'}")
        for p in item["passages"]:
            print(f"   [{p['section']}] {p['quote']}")


# ---------------------------------------------------------------------------
# Bộ kiểm tra trên hợp đồng mẫu
# ---------------------------------------------------------------------------
def self_test(contract_text: str) -> None:
    def sections(result, key):
        return sorted(p["section"] for p in result[key]["passages"])

    print("\n===== Kiểm tra 1: hợp đồng đầy đủ =====")
    r = extract_clauses(contract_text)
    show(r)
    print("\nĐối chiếu với đáp án:")
    expected = {
        "payment_terms": {"4.2"},                      # 4.1, 4.3 cũng có thể được tính, nhưng 4.2 bắt buộc có
        "termination_conditions": {"8.2", "8.3"},
        "ip_ownership": {"7.2"},
        "dispute_resolution": {"11.2", "11.3"},
    }
    for key, must in expected.items():
        got = set(sections(r, key))
        print(f"  {'✅' if must <= got else '❌'} {key:<24} có {sorted(got)}  (bắt buộc {sorted(must)})")

    print("\n===== Kiểm tra 2: xóa Điều 7 (IP): phải báo KHÔNG tìm thấy, không được bịa =====")
    no_ip = re.sub(r"(?ms)^ARTICLE 7\..*?(?=^ARTICLE 8\.)", "", contract_text)
    r2 = extract_clauses(no_ip)
    print(f"  {'✅' if not r2['ip_ownership']['found'] else '❌'} ip_ownership found = {r2['ip_ownership']['found']}  "
          f"{sections(r2, 'ip_ownership')}")

    print("\n===== Kiểm tra 3: ép chia khối (max 2.500 ký tự) rồi gộp kết quả =====")
    r3 = extract_clauses(contract_text, max_chars=2_500)
    for key in TARGET_CLAUSES:
        print(f"  {'✅' if r3[key]['found'] else '❌'} {key:<24} {sorted(p['section'] for p in r3[key]['passages'])}")


if __name__ == "__main__":
    path = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).with_name("b6_19_sample_contract.txt"))
    text = path.read_text(encoding="utf-8")
    if len(sys.argv) > 1:
        show(extract_clauses(text))
    else:
        self_test(text)
