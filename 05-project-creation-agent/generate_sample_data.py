"""
Run this script first to generate data/sample_sow.pdf
Usage: python generate_sample_data.py
"""
import os
from fpdf import FPDF
from fpdf.enums import XPos, YPos


def generate_sow_pdf(output_path: str = "data/sample_sow.pdf") -> None:
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)

    # ── PAGE 1 ──────────────────────────────────────────────────────────────
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 20)
    pdf.cell(0, 12, "STATEMENT OF WORK", new_x=XPos.LMARGIN, new_y=YPos.NEXT, align="C")
    pdf.ln(2)

    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 8, "Digital Transformation & Cloud Migration Programme", new_x=XPos.LMARGIN, new_y=YPos.NEXT, align="C")
    pdf.ln(6)

    pdf.set_font("Helvetica", "", 11)
    pdf.set_fill_color(230, 230, 230)

    def section_header(title: str) -> None:
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, title, new_x=XPos.LMARGIN, new_y=YPos.NEXT, fill=True)
        pdf.set_font("Helvetica", "", 11)
        pdf.ln(1)

    def kv(key: str, value: str) -> None:
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(55, 7, f"{key}:", border=0)
        pdf.set_font("Helvetica", "", 11)
        pdf.cell(0, 7, value, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    def bullet(text: str) -> None:
        pdf.set_font("Helvetica", "", 11)
        pdf.cell(8)
        pdf.cell(0, 6, f"  -  {text}", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    # Project Details
    section_header("1. PROJECT DETAILS")
    kv("Client", "Acme Corp")
    kv("Project Title", "Digital Transformation & Cloud Migration Programme")
    kv("Project Type", "Digital Transformation")
    kv("Start Date", "01/09/2025")
    kv("End Date", "28/02/2026")
    kv("Budget", "450000 GBP")
    kv("Currency", "GBP")
    kv("Location", "London (Hybrid)")
    kv("Team Size", "8")
    pdf.ln(4)

    # Payment Terms
    section_header("2. PAYMENT TERMS")
    pdf.multi_cell(
        0, 7,
        "Payment Schedule: 30% upfront upon project commencement, "
        "40% at project midpoint milestone, 30% on completion and sign-off."
    )
    pdf.ln(4)

    # Deliverables
    section_header("3. DELIVERABLES")
    deliverables = [
        "Cloud Infrastructure Setup",
        "Data Migration",
        "API Development",
        "Staff Training Programme",
        "Go-Live Support",
    ]
    for d in deliverables:
        bullet(d)
    pdf.ln(4)

    # Technologies
    section_header("4. TECHNOLOGIES")
    pdf.multi_cell(0, 7, "Python, AWS, React, PostgreSQL, Docker")
    pdf.ln(4)

    # ── PAGE 2 ──────────────────────────────────────────────────────────────
    pdf.add_page()

    # Assumptions
    section_header("5. ASSUMPTIONS")
    assumptions = [
        "Client will provide timely access to existing systems and data.",
        "All third-party licences and cloud accounts will be procured by Acme Corp.",
        "A dedicated project sponsor will be available for weekly governance reviews.",
    ]
    for a in assumptions:
        bullet(a)
    pdf.ln(4)

    # Out of Scope
    section_header("6. OUT OF SCOPE")
    out_of_scope = [
        "Legacy hardware procurement and physical infrastructure upgrades.",
        "Ongoing post-go-live support beyond 3 months after project completion.",
        "Third-party software customisation outside the agreed technology stack.",
    ]
    for o in out_of_scope:
        bullet(o)
    pdf.ln(4)

    # Signatures
    section_header("7. AUTHORISATION")
    pdf.multi_cell(
        0, 7,
        "This Statement of Work is agreed and accepted by the authorised "
        "representatives of both parties.\n\n"
        "Supplier: Consulting Partners Ltd          Date: ___________\n\n"
        "Client:   Acme Corp                        Date: ___________"
    )

    pdf.output(output_path)
    print(f"Sample SoW PDF created at: {output_path}")


if __name__ == "__main__":
    generate_sow_pdf()
