"""Trích xuất thông tin có cấu trúc từ nhiều CV (file .txt) rồi xuất ra Excel.

Chạy:  .venv/bin/python b6_15_filter_cv.py [thư_mục_cv] [file_excel]
       (mặc định: cvs/  ->  b6_15_cv_data.xlsx)
"""
import json
import sys
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from anthropic import Anthropic

load_dotenv()
client = Anthropic()


def load_cvs_from_folder(folder: str) -> dict[str, str]:
    """Đọc mọi file .txt trong thư mục. Trả về {tên_file: nội_dung}."""
    files = sorted(Path(folder).glob("*.txt"))
    if not files:
        raise FileNotFoundError(f"Không có file .txt nào trong '{folder}'")
    return {f.name: f.read_text(encoding="utf-8") for f in files}


def extract_cv(cv_text: str) -> dict:
    messages = [
        {"role": "user", "content": f"""Extract structured data from this CV:

<cv>
{cv_text}
</cv>

Return JSON with fields:
- name: string
- email: string
- years_experience: integer
- skills: list of strings
- current_role: string

If a field is not stated in the CV, use null. Do not guess."""},
        # Prefill: không được kết thúc bằng khoảng trắng/xuống dòng (API trả 400)
        {"role": "assistant", "content": "```json"}
    ]

    msg = client.messages.create(
        model="claude-haiku-4-5",  # Haiku đủ cho task này
        max_tokens=500,
        messages=messages,
        stop_sequences=["```"],
        temperature=0
    )

    return json.loads(msg.content[0].text.strip())


def main(folder: str = "cvs/", output: str = "b6_15_cv_data.xlsx"):
    cvs = load_cvs_from_folder(folder)

    # Batch process: 1 CV lỗi không làm hỏng cả lô
    results, failed = [], []
    for filename, cv_text in cvs.items():
        try:
            data = extract_cv(cv_text)
        except Exception as e:
            failed.append((filename, e))
            print(f"  ❌ {filename}: {e}")
            continue
        data["file"] = filename
        # Excel không chứa được list: nối kỹ năng thành chuỗi
        if isinstance(data.get("skills"), list):
            data["skills"] = ", ".join(data["skills"])
        results.append(data)
        print(f"  ✅ {filename}")

    # Dump to Excel
    df = pd.DataFrame(results)
    df.to_excel(output, index=False)
    print(f"\nĐã ghi {len(results)}/{len(cvs)} CV vào {output}")
    if failed:
        print(f"Lỗi {len(failed)} CV: {[name for name, _ in failed]}")
    print(df.to_string(index=False))


if __name__ == "__main__":
    main(*sys.argv[1:3])
