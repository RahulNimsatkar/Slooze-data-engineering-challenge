import re

with open('report/generate_report.py', 'r', encoding='utf-8') as f:
    text = f.read()

# Remove the entire try-except block for TTFonts
text = re.sub(
    r'try:\s*\n\s*pdfmetrics\.registerFont.*?MONO_FONT = "Courier"\s*\n',
    'BODY_FONT = "Helvetica"\nBODY_BOLD = "Helvetica-Bold"\nBODY_ITALIC = "Helvetica-Oblique"\nMONO_FONT = "Courier"\n',
    text,
    flags=re.DOTALL
)

with open('report/generate_report.py', 'w', encoding='utf-8') as f:
    f.write(text)
