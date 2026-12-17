import os

search_text = "تم التنفيذ بنجاح"
found = False
for root, dirs, files in os.walk("."):
    if ".git" in root:
        continue
    for file in files:
        filepath = os.path.join(root, file)
        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                for line_num, line in enumerate(f, 1):
                    if search_text in line:
                        print(f"الملف: {filepath} | السطر {line_num}: {line.strip()}")
                        found = True
        except Exception:
            pass

if not found:
    print("لم يتم العثور على أي مطابقة في الملفات الحالية.")
