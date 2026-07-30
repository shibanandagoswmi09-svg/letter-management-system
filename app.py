import streamlit as st
import sqlite3
import datetime
import os
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
import pandas as pd

# Folder setup for generated PDFs
PDF_FOLDER = "generated_letters"
if not os.path.exists(PDF_FOLDER):
    os.makedirs(PDF_FOLDER)

# Path to letterhead image
LETTERHEAD_IMAGE = "letterhead.jpg"

# Database Setup
conn = sqlite3.connect("letters.db", check_same_thread=False)
c = conn.cursor()
c.execute('''
    CREATE TABLE IF NOT EXISTS letters (
        serial_no TEXT PRIMARY KEY,
        date TEXT,
        recipient TEXT,
        subject TEXT,
        body TEXT,
        prepared_by TEXT,
        pdf_path TEXT
    )
''')
conn.commit()

# Auto Serial Number Generator
def generate_serial_number():
    year = datetime.datetime.now().strftime("%Y")
    c.execute("SELECT COUNT(*) FROM letters WHERE serial_no LIKE ?", (f"PBRPS/{year}/%",))
    count = c.fetchone()[0] + 1
    return f"PBRPS/{year}/{count:04d}"

# Background Overlay for Letterhead
def add_letterhead_background(canvas_obj, doc):
    canvas_obj.saveState()
    if os.path.exists(LETTERHEAD_IMAGE):
        canvas_obj.drawImage(LETTERHEAD_IMAGE, 0, 0, width=612, height=792)
    canvas_obj.restoreState()

# PDF Creator
def create_pdf(serial_no, date, recipient, subject, body, prepared_by):
    file_path = os.path.join(PDF_FOLDER, f"{serial_no.replace('/', '_')}.pdf")
    
    doc = SimpleDocTemplate(
        file_path,
        pagesize=letter,
        leftMargin=50,
        rightMargin=50,
        topMargin=150,    # Space for Header
        bottomMargin=100   # Space for Footer
    )
    
    styles = getSampleStyleSheet()
    normal_style = ParagraphStyle(
        'NormalCustom',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=11,
        leading=16
    )
    bold_style = ParagraphStyle(
        'BoldCustom',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=11,
        leading=16
    )
    
    story = []
    
    # Ref No & Date Row
    ref_date_text = f"<b>Ref No:</b> {serial_no} &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; <b>Date:</b> {date}"
    story.append(Paragraph(ref_date_text, normal_style))
    story.append(Spacer(1, 15))
    
    # Recipient
    story.append(Paragraph(f"<b>To,</b><br/>{recipient.replace('\n', '<br/>')}", normal_style))
    story.append(Spacer(1, 12))
    
    # Subject
    story.append(Paragraph(f"<b>Subject: {subject}</b>", bold_style))
    story.append(Spacer(1, 15))
    
    # Body
    formatted_body = body.replace("\n", "<br/>")
    story.append(Paragraph(formatted_body, normal_style))
    story.append(Spacer(1, 40))
    
    # Signatory Footer
    sign_text = f"<br/><br/><b>Prepared By:</b> {prepared_by}<br/><b>PaschimBanga Rajya Pratibandhi Sammilani</b>"
    story.append(Paragraph(sign_text, normal_style))
    
    doc.build(story, onFirstPage=add_letterhead_background, onLaterPages=add_letterhead_background)
    return file_path

# --- Streamlit UI ---
st.set_page_config(page_title="PBRPS Letter Dispatch System", layout="wide")
st.title("✉️ PaschimBanga Rajya Pratibandhi Sammilani")
st.caption("Letter Management & Auto-Serial Tracking Portal")

menu = ["Generate New Letter", "Search & View Letters"]
choice = st.sidebar.selectbox("Navigation", menu)

if choice == "Generate New Letter":
    st.subheader("📝 Create New Letter")
    
    auto_serial = generate_serial_number()
    st.info(f"**Auto Generated Serial Number:** `{auto_serial}`")
    
    # Form Container
    with st.form("letter_form", clear_on_submit=False):
        col1, col2 = st.columns(2)
        with col1:
            recipient = st.text_area("Recipient Details (To)", placeholder="Name / Designation\nAddress...")
            prepared_by = st.text_input("Prepared By (Your Name)")
        with col2:
            subject = st.text_input("Subject of the Letter")
            today_date = st.date_input("Date", datetime.date.today()).strftime("%d/%m/%Y")
            
        body = st.text_area("Letter Body Content", height=220)
        
        submitted = st.form_submit_button("Generate & Save Letter")
        
    # Actions AFTER Form Submission (OUTSIDE st.form to fix download_button error)
    if submitted:
        if recipient and subject and body:
            pdf_path = create_pdf(auto_serial, today_date, recipient, subject, body, prepared_by)
            
            c.execute('''
                INSERT INTO letters (serial_no, date, recipient, subject, body, prepared_by, pdf_path)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (auto_serial, today_date, recipient, subject, body, prepared_by, pdf_path))
            conn.commit()
            
            st.success(f"Letter Generated Successfully! Serial Number: **{auto_serial}**")
            
            # Download Button placed OUTSIDE the form
            with open(pdf_path, "rb") as file:
                st.download_button(
                    label="📄 Download Printable PDF Letter",
                    data=file,
                    file_name=os.path.basename(pdf_path),
                    mime="application/pdf"
                )
        else:
            st.error("Please fill in Recipient, Subject, and Letter Body!")

elif choice == "Search & View Letters":
    st.subheader("🔍 Search Issued Letters")
    
    search_query = st.text_input("Search by Serial No, Recipient, or Subject:")
    
    c.execute("SELECT serial_no, date, recipient, subject, prepared_by, pdf_path FROM letters")
    records = c.fetchall()
    
    if records:
        df = pd.DataFrame(records, columns=["Serial No", "Date", "Recipient", "Subject", "Prepared By", "PDF Path"])
        
        if search_query:
            filtered_df = df[
                df["Serial No"].str.contains(search_query, case=False, na=False) |
                df["Recipient"].str.contains(search_query, case=False, na=False) |
                df["Subject"].str.contains(search_query, case=False, na=False)
            ]
        else:
            filtered_df = df
            
        st.dataframe(filtered_df[["Serial No", "Date", "Recipient", "Subject", "Prepared By"]], use_container_width=True)
        
        st.write("---")
        st.subheader("📥 Download Specific Letter PDF")
        selected_serial = st.selectbox("Select Serial Number:", filtered_df["Serial No"].tolist())
        
        if selected_serial:
            row = df[df["Serial No"] == selected_serial].iloc[0]
            file_p = row["PDF Path"]
            if os.path.exists(file_p):
                with open(file_p, "rb") as f:
                    st.download_button(
                        label=f"Download PDF for {selected_serial}",
                        data=f,
                        file_name=os.path.basename(file_p),
                        mime="application/pdf"
                    )
    else:
        st.info("No letters found in database.")
