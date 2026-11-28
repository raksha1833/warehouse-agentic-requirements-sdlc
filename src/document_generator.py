"""Render a structured SRS as IEEE 830-style DOCX and readable Markdown."""
import json
import os
from datetime import date


class DocumentGenerator:
    def __init__(self, result: dict):
        self.result = result

    def generate_srs(self):
        r = self.result["srs"]
        lines = ["# Software Requirements Specification", f"Generated {date.today().isoformat()}", ""]
        def section(title, value):
            lines.extend([f"## {title}", str(value or "TBD"), ""])
        lines.extend(["## 1 Introduction", ""])
        section("1.1 Purpose", r.get("purpose")); section("1.2 Scope", r.get("scope"))
        section("1.3 Definitions, Acronyms and Abbreviations", self._lines(r.get("definitions")))
        section("1.4 References", self._lines(r.get("references")))
        section("1.5 Overview", "This document follows the IEEE 830-1998 SRS outline.")
        lines.extend(["## 2 Overall Description", ""])
        section("2.1 Product Perspective", self._display(r.get("product_perspective"))); section("2.2 Product Functions", self._lines(r.get("product_functions")))
        section("2.3 User Characteristics / Roles", self._table(r.get("user_roles", []), ["name", "expertise", "privileges"]))
        section("2.4 Constraints", self._table(r.get("constraints", []), ["category", "description", "source"]))
        assumptions = [{"assumption_or_dependency": self._display(x)} for x in r.get("assumptions_and_dependencies", [])]
        section("2.5 Assumptions and Dependencies", self._table(assumptions, ["assumption_or_dependency"]))
        section("2.6 Apportioning of Requirements", self._lines(r.get("apportioning_of_requirements")))
        lines.extend(["## 3 Specific Requirements", ""])
        interfaces = r.get("external_interfaces", {})
        for k, title in [("user", "User Interfaces"), ("hardware", "Hardware Interfaces"), ("software", "Software Interfaces"), ("communications", "Communications Interfaces")]:
            section(f"3.1 External Interface Requirements — {title}", self._lines(interfaces.get(k)))
        section("3.2 Functional Requirements", self._table(r.get("functional_requirements", []), ["id", "statement", "citation", "confidence"]))
        nfr = r.get("non_functional_requirements", [])
        section("3.3 Performance Requirements", self._table([x for x in nfr if isinstance(x, dict) and str(x.get("subtype", "")).lower() == "performance"], ["id", "statement", "citation", "confidence"]))
        section("3.4 Logical Database Requirements", self._lines(r.get("logical_database_requirements")))
        section("3.5 Design Constraints", self._lines(r.get("design_constraints")))
        section("3.6 Software System Attributes", self._table([x for x in nfr if isinstance(x, dict) and str(x.get("subtype", "")).lower() != "performance"], ["id", "subtype", "statement", "citation"]))
        section("Appendices", self._lines(r.get("appendices")))
        section("Requirements Traceability Matrix", self._table([*r.get("functional_requirements", []), *nfr], ["id", "statement", "citation", "needs_review"]))
        section("Missing Information", self._lines(r.get("missing_information"), bullet=True) if r.get("missing_information") else "None identified by the agent.")
        return "\n".join(lines)

    @staticmethod
    def _display(value):
        if value in (None, "", [], {}):
            return "TBD"
        if isinstance(value, (dict, list)):
            return json.dumps(value, ensure_ascii=False)
        return str(value)

    @classmethod
    def _lines(cls, values, bullet=False):
        if values is None or values == [] or values == {} or values == "":
            return "TBD"
        if not isinstance(values, list):
            values = [values]
        rendered = []
        for value in values:
            if isinstance(value, dict):
                text = "; ".join(f"{key}: {cls._display(item)}" for key, item in value.items())
            else:
                text = cls._display(value)
            rendered.append(f"- {text}" if bullet else text)
        return "\n".join(rendered) if rendered else "TBD"

    @staticmethod
    def _table(rows, keys):
        if not rows:
            return "TBD"
        if isinstance(rows, dict):
            rows = [rows]
        def cell(v):
            text = DocumentGenerator._display(v)
            return text.replace("|", "\\|").replace("\n", " ")
        normalized = []
        for row in rows:
            if isinstance(row, dict):
                normalized.append(row)
            elif len(keys) == 1:
                normalized.append({keys[0]: row})
            else:
                normalized.append({keys[0]: row})
        return "| " + " | ".join(keys) + " |\n|" + "|".join(["---"] * len(keys)) + "|\n" + "\n".join("| " + " | ".join(cell(row.get(k)) for k in keys) + " |" for row in normalized)

    def generate_ieee830_docx(self, output_path="output/SRS_IEEE830.docx"):
        from docx import Document
        from docx.shared import Inches, Pt
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        doc = Document()
        sec = doc.sections[0]; sec.top_margin = Inches(.7); sec.bottom_margin = Inches(.7)
        title = doc.add_heading("Software Requirements Specification", 0); title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p = doc.add_paragraph("Warehouse & Inventory Management\nIEEE Std 830-1998 Outline\n")
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        doc.add_paragraph(f"Generated {date.today().isoformat()} | Status: Draft for stakeholder review")
        md = self.generate_srs().splitlines()
        i = 3
        while i < len(md):
            line = md[i]
            if line.startswith("## "):
                doc.add_heading(line[3:], level=1)
            elif line.startswith("| "):
                table_lines = []
                while i < len(md) and md[i].startswith("| "):
                    current = md[i]
                    if not all(c in "|- " for c in current):
                        table_lines.append([c.strip().replace("\\|", "|") for c in current.strip("|").split("|")])
                    i += 1
                if table_lines:
                    table = doc.add_table(rows=1, cols=len(table_lines[0])); table.style = "Light Shading Accent 1"
                    for j, value in enumerate(table_lines[0]): table.rows[0].cells[j].text = value
                    for row in table_lines[1:]:
                        cells = table.add_row().cells
                        for j, value in enumerate(row[:len(cells)]): cells[j].text = value
            elif line.startswith("- "):
                doc.add_paragraph(line[2:], style="List Bullet")
            elif line.strip():
                doc.add_paragraph(line)
            i += 1
        for style in ["Normal"]:
            doc.styles[style].font.name = "Aptos"; doc.styles[style].font.size = Pt(9)
        doc.save(output_path)
        return output_path

    def save(self, output_dir="output"):
        os.makedirs(output_dir, exist_ok=True)
        md_path = os.path.join(output_dir, "SRS_IEEE830.md")
        with open(md_path, "w", encoding="utf-8") as f: f.write(self.generate_srs())
        docx_path = self.generate_ieee830_docx(os.path.join(output_dir, "SRS_IEEE830.docx"))
        with open(os.path.join(output_dir, "SDLC_Recommendation.json"), "w", encoding="utf-8") as f: json.dump(self.result.get("sdlc_recommendation", {}), f, indent=2)
        with open(os.path.join(output_dir, "SDLC_Recommendation.md"), "w", encoding="utf-8") as f: f.write(self.result.get("sdlc_markdown", ""))
        return docx_path, md_path
