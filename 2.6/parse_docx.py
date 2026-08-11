from docx import Document
import re

doc = Document(r"D:\TIM\Filev\Formula1：世界一级方程式赛车锦标赛.docx")

output = []
for para in doc.paragraphs:
    text = para.text.strip()
    if text:
        output.append(text)

# Also extract tables
for i, table in enumerate(doc.tables):
    output.append(f"\n--- TABLE {i+1} ---")
    for row in table.rows:
        cells = [cell.text.strip() for cell in row.cells]
        output.append(" | ".join(cells))

full_text = "\n".join(output)
print(full_text)
