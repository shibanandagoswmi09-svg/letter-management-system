import streamlit as st
import sqlite3
import datetime
import os
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
import pandas as pd

# Folder setup for generated PDFs
PDF_FOLDER = "generated_letters"
if not os.path.exists(PDF_FOLDER):
    os.makedirs(PDF_FOLDER)

# Find Letterhead Image (check common names & extensions)
def get_letterhead_image_path():
    possible_names = ["letterhead.jpg", "letterhead.jpeg", "letterhead.png", "Letterhead.jpg", "LETTERHEAD.JPG"]
    for name in possible_names:
        if os.path.exists(name):
            return name
    return None

LETTERHEAD_IMAGE = get_letterhead_image_path()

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
    img_path = get_letterhead_image_path()
    if img_path:
        # Standard Letter size: 612 x 792 points
        canvas_obj.drawImage(img_path, 0, 0, width=612, height=792)
    canvas_obj.restoreState()

# PDF Creator
def create_pdf(serial_no, date, recipient, subject, body, prepared_by):
    file_path = os.path.join(PDF_FOLDER, f"{serial_no.replace('/', '_')}.pdf")
    
    doc = SimpleDocTemplate(
        file_path,
        pagesize=letter,
        leftMargin=50,
        rightMargin=50,
        topMargin=150,    # Top gap for Letterhead Logo & Header
        bottomMargin=90    # Bottom gap for Letterhead Footer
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
    right_style = ParagraphStyle(
        'RightCustom',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=11,
        leading=16,
        alignment=2 # Right align
    )
    
    story = []
    
    # 1. Ref No & Date Row using Table for clean alignment
    ref_p = Paragraph(f"<b>Ref No:</b> {serial_no}", normal_style)
    date_p = Paragraph(f"<b>Date:</b> {date}", right_style)
    ref_date_table = Table([[ref_p, date_p]], colWidths=[250, 262])
    ref_date_table.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(ref_date_table)
    story.append(Spacer(1, 20))
    
    # 2. Recipient
    formatted_recipient = recipient.replace('\n', '<br/>')
    story.append(Paragraph(f"<b>To,</b><br/>{formatted_recipient}", normal_style))
    story.append(Spacer(1, 15))
    
    # 3. Subject
    story.append(Paragraph(f"<b>Subject: {subject}</b>", bold_style))
    story.append(Spacer(1, 18))
    
    # 4. Body Content
    formatted_body = body.replace("\n", "<br/>")
    story.append(Paragraph(formatted_body, normal_style))
    story.append(Spacer(1, 40))
    
    # 5. Signatory Footer
    sign_text = f"<b>Prepared By:</b> {prepared_by}<br/><b>PaschimBanga Rajya Pratibandhi Sammilani</b>"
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
        
    if submitted:
        if recipient and subject and body:
            pdf_path = create_pdf(auto_serial, today_date, recipient, subject, body, prepared_by)
            
            c.execute('''
                INSERT INTO letters (serial_no, date, recipient, subject, body, prepared_by, pdf_path)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (auto_serial, today_date, recipient, subject, body, prepared_by, pdf_path))
            conn.commit()
            
            st.success(f"Letter Generated Successfully! Serial Number: **{auto_serial}**")
            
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
