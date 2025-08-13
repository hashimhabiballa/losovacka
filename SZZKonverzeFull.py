from docx import Document
import re
import json
import os

def get_ilvl(paragraph):
    """Získá úroveň číslování (ilvl) pro odstavec, pokud existuje, jinak None."""
    numPr = paragraph._p.find('w:pPr/w:numPr', paragraph._p.nsmap)
    if numPr is not None:
        ilvl = numPr.find('w:ilvl', paragraph._p.nsmap)
        if ilvl is not None:
            return int(ilvl.get('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val'))
    return None

def extract_main_questions(docx_path):
    doc = Document(docx_path)
    okruhy = []
    current_okruh = None
    collecting = False
    okruh_pattern = re.compile(r"^([A-Z0-9]{5,6})\s*[–-]\s*(.+)$")

    for para in doc.paragraphs:
        text = para.text.strip()
        okruh_match = okruh_pattern.match(text)
        if okruh_match:
            if current_okruh:
                okruhy.append(current_okruh)
            current_okruh = {
                "kod": okruh_match.group(1),
                "nazev": okruh_match.group(2),
                "otazky": [],
                "popis": "",
                "otazky_popis":[]
            }
            collecting = False
            continue
        if current_okruh:
            ilvl = get_ilvl(para)
            if ilvl == 0:
                collecting = True
                current_okruh["otazky"].append(text)
                current_okruh["otazky_popis"].append("")
            elif not collecting:
                # Ještě jsme nenarazili na první hlavní otázku
                current_okruh["popis"] += text
                continue
            else:
                # Podúroveň, odrážka, písmenko – ignorujeme
                if current_okruh["otazky_popis"]:
                    # Přidáme nový řádek, pokud už tam něco je
                    if current_okruh["otazky_popis"][-1]:
                        current_okruh["otazky_popis"][-1] += "\n" + text
                    else:
                        current_okruh["otazky_popis"][-1] = text

                continue
    if current_okruh:
        okruhy.append(current_okruh)
    return okruhy

def process_all_docx_in_dir(docx_dir, output_dir):
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
    for filename in os.listdir(docx_dir):
        if filename.lower().endswith('.docx'):
            filepath = os.path.join(docx_dir, filename)
            okruhy = extract_main_questions(filepath)
            base = os.path.splitext(filename)[0]
            data = {
                "program": base,
                "zkratka": base,
                "okruhy": okruhy
            }
            json_filename = base + '.json'
            json_path = os.path.join(output_dir, json_filename)
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            print(f"Vytvořen JSON: {json_path}")

# --- Spusť na všechny soubory ve složce ---
process_all_docx_in_dir('vstupni_docx', 'vystupni_json')
