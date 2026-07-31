import streamlit as st
import pandas as pd
import pdfplumber
import re
from io import BytesIO

# ==========================
# PAGE CONFIG + STYLING
# ==========================

st.set_page_config(
    page_title="Indofast FIR / NCR Extractor",
    page_icon="📄",
    layout="wide"
)

st.markdown("""
<style>

.stApp{
background:#000000;
}

/* Title */

.main-title{
font-size:42px;
font-weight:700;
color:#E65A00;
margin-top:10px;
margin-bottom:5px;
}

/* text */

label,p,div,h1,h2,h3,h4{
color:white !important;
}

/* uploader */

section[data-testid="stFileUploader"]{
background:#111111;
padding:22px;
border-radius:16px;
border:1px solid #2b2b2b;
margin-bottom:20px;
}

/* process button */

.stButton button{
width:100%;
height:55px;
background:#E65A00 !important;
color:white !important;
font-size:18px;
font-weight:600;
border:none;
border-radius:12px;
}

.stButton button:hover{
background:#FF7A1A !important;
}

/* download button */

.stDownloadButton button{
width:100%;
height:55px;
background:#FF7A1A !important;
color:white !important;
font-size:16px;
font-weight:600;
border:none;
border-radius:12px;
}

/* dataframe */

[data-testid="stDataFrame"]{
background:#111111;
padding:15px;
border-radius:15px;
border:1px solid #2b2b2b;
}

/* success box */

[data-testid="stSuccess"]{
background:#111111;
border:1px solid #E65A00;
border-radius:12px;
}

</style>
""", unsafe_allow_html=True)

# ==========================
# HEADER
# ==========================

col1,col2 = st.columns([1,5])

with col1:

    st.image(
        "indofast_logo.png",
        width=110
    )

with col2:

    st.markdown(
        '<div class="main-title">FIR / NCR / Complaint Extractor</div>',
        unsafe_allow_html=True
    )

files = st.file_uploader(
    "Upload FIR / NCR PDFs",
    type=["pdf"],
    accept_multiple_files=True
)

rows = []

def get(pattern, text):
    m = re.search(pattern, text, re.I | re.S)
    if m:
        return m.group(1).strip()
    return ""

def after_last_colon(line):
    """
    Grab everything after the last colon on a line,
    then cut off at any cid junk / next field
    """
    if ':' not in line:
        return ""

    value = line.rsplit(':', 1)[-1].strip()

    value = re.split(
        r'\s*\(cid:',
        value
    )[0].strip()

    value = re.split(
        r'\s+\d{2}/\d{2}/\d{4}',
        value
    )[0].strip()

    return value


if st.button("PROCESS") and files:

    rows = []

    for file in files:

        text = ""

        with pdfplumber.open(file) as pdf:

            for page in pdf.pages:

                t = page.extract_text()

                if t:
                    text += t + "\n"

        full_text = text
        text = text.replace("\n", " ")
        

        # ==========================
        # DETECT COMPLAINT FORMAT
        # ==========================

        is_complaint = (
            bool(
                re.search(
                    r'Complaint\s*No\.',
                    full_text,
                    re.I
                )
            )
            and not bool(
                re.search(
                    r'FIR\s*(?:No|NO)?\s*[:\-]?\s*[0-9]',
                    text,
                    re.I
                )
            )
            and not bool(
                re.search(
                    r'NCR\s*No',
                    text,
                    re.I
                )
            )
        )

        # ==========================
        # FIR
        # ==========================

        fir = ""

        m = re.search(
            r'FIR\s*(?:No|NO)?\s*[:\-]?\s*([0-9\/]+)',
            text,
            re.I
        )

        if m:
            fir = m.group(1).strip()
        if fir == "":

            m = re.search(
                r'FIR\s*NO\..*?:\s*([0-9]{6,10})',
                full_text,
                re.I | re.S
            )

            if m:
                fir = m.group(1).strip()

        # ==========================
        # NCR
        # ==========================

        ncr = ""

        m = re.search(
            r'NCR\s*No.*?:\s*([0-9]{8}\/[0-9]{4})',
            text,
            re.I
        )

        if m:
            ncr = m.group(1).strip()

        # ==========================
        # COMPLAINT NO
        # ==========================

        complaint = ""

        if is_complaint:

            for line in full_text.splitlines():

                if re.search(
                    r'Complaint\s*No\.',
                    line,
                    re.I
                ):

                    m = re.search(
                        r'Complaint\s*No\..*?:\s*([A-Z0-9]+)\s+District',
                        line,
                        re.I
                    )

                    if m:

                        complaint = m.group(1).strip()
                        break

                    val = after_last_colon(line)

                    if val and re.match(
                        r'[A-Z0-9]{6,}',
                        val,
                        re.I
                    ):

                        complaint = val
                        break

        elif fir == "" and ncr == "":

            m = re.search(
                r'Complaint\s*No\.?\s*\([^)]*\)\s*:\s*(\d+)',
                full_text,
                re.I | re.S
            )

            if not m:

                m = re.search(
                    r'Complaint\s*(?:No|Number).*?:\s*(\d+)',
                    full_text,
                    re.I | re.S
                )

            if m:
                complaint = m.group(1).strip()

        ref = fir if fir else ncr if ncr else complaint

        # ==========================
        # PS
        # ==========================

        ps = ""

        if is_complaint:

            for line in full_text.splitlines():

                if re.search(
                    r'Police\s*Station',
                    line,
                    re.I
                ):

                    m = re.search(
                        r'Police\s*Station.*?:\s*(.*?)\s+Date\s*of\s*Complaint',
                        line,
                        re.I
                    )

                    if m:

                        ps = m.group(1)

                        ps = re.sub(
                            r'.*?\)\)\s*:\s*',
                            '',
                            ps
                        )

                        ps = re.sub(
                            r'\(cid:\d+\)',
                            '',
                            ps
                        )

                        ps = ps.strip()

                        break

                    val = after_last_colon(line)

                    if val:

                        ps = re.sub(
                            r'\(cid:\d+\)',
                            '',
                            val
                        )

                        ps = re.sub(
                            r'.*?\)\)\s*:\s*',
                            '',
                            ps
                        )

                        ps = ps.strip()

                        break

        else:

            m = re.search(
                r'P\.S.*?:\s*(.*?)\s*(?:\/|Date)',
                text,
                re.I
            )

            if m:
                ps = m.group(1).strip()

        # ==========================
        # DATE
        # ==========================

        date = ""
        date_from = ""
        date_to = ""
        time_from = ""
        time_to = ""

        if complaint != "":

            date = get(
                r'Date\s*of\s*Complaint.*?:\s*(\d{2}/\d{2}/\d{4})',
                full_text
            )

            m = re.search(
                r'Date\s*&\s*Time\s*of\s*Incident\s*From.*?(\d{2}/\d{2}/\d{4})\s+([0-9:]+)',
                full_text,
                re.I | re.S
            )

            if m:

                date_from = m.group(1)
                time_from = m.group(2)

            m = re.search(
                r'Date\s*&\s*Time\s*of\s*Incident\s*To.*?(\d{2}/\d{2}/\d{4})\s+([0-9:]+)',
                full_text,
                re.I | re.S
            )

            if m:

                date_to = m.group(1)
                time_to = m.group(2)

        else:

            date = get(
                r'Date.*?:\s*(\d{2}/\d{2}/\d{4})',
                text
            )

            date_from = get(
                r'Date\s*From\s*:\s*(\d{2}/\d{2}/\d{4})',
                text
            )

            date_to = get(
                r'Date\s*To\s*:\s*(\d{2}/\d{2}/\d{4})',
                text
            )

            time_from = get(
                r'Time\s*From\s*:\s*([0-9:]+)',
                text
            )

            time_to = get(
                r'Time\s*To\s*:\s*([0-9:]+)',
                text
            )

            if date_from == "":

                m = re.search(
                    r'From\s*:\s*(\d{2}/\d{2}/\d{4})\s+([0-9:]+)(?:\s*Hrs)?',
                    text,
                    re.I
                )

                if m:

                    date_from = m.group(1)
                    time_from = m.group(2)

            if date_to == "":

                m = re.search(
                    r'To\s*:\s*(\d{2}/\d{2}/\d{4})\s+([0-9:]+)(?:\s*Hrs)?',
                    text,
                    re.I
                )

                if m:

                    date_to = m.group(1)
                    time_to = m.group(2)
        if date_from == "":

            m = re.search(
                r'Date\s*From.*?:\s*(\d{2}/\d{2}/\d{4})',
                full_text,
                re.I
            )

            if m:
                date_from = m.group(1)
        if date_to == "":

            m = re.search(
                r'Date\s*To.*?:\s*(\d{2}/\d{2}/\d{4})',
                full_text,
                re.I
            )

            if m:
                date_to = m.group(1)
        if time_from == "":

            m = re.search(
                r'Time\s*From.*?:\s*([0-9:]+)',
                full_text,
                re.I
            )

            if m:
                time_from = m.group(1)
        if time_to == "":

            m = re.search(
                r'Time\s*To.*?:\s*([0-9:]+)',
                full_text,
                re.I
            )

            if m:
                time_to = m.group(1)

        # ==========================
        # ADDRESS
        # ==========================

        address = ""

        if is_complaint:

            for line in full_text.splitlines():

                if re.search(
                    r'Place\s*of\s*Incident',
                    line,
                    re.I
                ):

                    val = after_last_colon(line)

                    if val:

                        address = val
                        break

        elif fir != "":

            # Old FIR format
            address = get(
                r'Address\s*:\s*(.*?)\s*\(c\)',
                text
            )

            # New FIR format
            if address == "":

                m = re.search(
                    r'\(b\)\s*Address.*?:\s*(.*?)\s*\(c\)',
                    full_text,
                    re.I | re.S
                )

                if not m:
                    m = re.search(
                        r'\(b\)\s*Address.*?:\s*(.*)',
                        full_text,
                        re.I
                    )

                if m:
                    address = m.group(1).strip()

        else:

            m = re.search(
                r'5\.\s*NCR\s*Contents.*?:\s*(.*?)\s*6\.',
                full_text,
                re.I | re.S
            )

            if m:

                ncr_contents = m.group(1)

                k = re.search(
                    r'from\s+(.*?)\s+between',
                    ncr_contents,
                    re.I | re.S
                )

                if k:

                    address = k.group(1)

        address = address.replace(
            "\n",
            " "
        ).strip()

        # ==========================
        # PROPERTY
        # ==========================

        property_text = ""

        if complaint != "":

            m = re.search(
                r'Complaint\s*Description.*?(.*)',
                full_text,
                re.I | re.S
            )

            if m:
                property_text = m.group(1)

        else:

            m = re.search(
                r'(?:Property\s*Description|Description\s*of\s*Property)(.*?)(?:7\.|Details\s*of\s*Seized|$)',
                full_text,
                re.I | re.S
            )

            if m:
                property_text = m.group(1)

        property_text_raw = property_text
        property_text = property_text.replace(
            "\n",
            " "
        )

        # ==========================
        # BATTERY
        # ==========================

        battery_ids = []

        # 1️⃣ Search inside property section first
        battery_ids.extend(
            re.findall(
                r'\bINSMOMAH[A-Z0-9]+\b',
                property_text or "",
                re.I
            )
        )

        # 2️⃣ Also search whole PDF
        battery_ids.extend(
            re.findall(
                r'\bINSMOMAH[A-Z0-9]+\b',
                full_text or "",
                re.I
            )
        )

        # 3️⃣ Remove duplicates while keeping order
        battery_ids = list(
            dict.fromkeys(
                x.upper().strip()
                for x in battery_ids
            )
        )

        # Final battery value
        battery = ",".join(battery_ids)

        # ==========================
        # CHASSIS
        # ==========================

        chassis = ""

        if is_complaint:

            m = re.search(
                r'Chassis\s*No\.?\s*[:\-]?\s*\n?\s*([A-Z0-9]{6,25})',
                property_text_raw,
                re.I
            )

            if not m:

                m = re.search(
                    r'Chassis\s*No\.?\s*[:\-]?\s*([A-Z0-9]{6,25})',
                    property_text,
                    re.I
                )

            if not m:

                m = re.search(
                    r'Chassis\s*No\.?\s*[:\-]?\s*\n?\s*([A-Z0-9]{6,25})',
                    full_text,
                    re.I
                )

            if m:
                chassis = m.group(1).strip()

        else:

            # Old FIR format
            m = re.search(
                r'Chassis\s*(?:No|Number)?\s*[:\-]?\s*([A-Z0-9]{15,20})',
                property_text,
                re.I
            )

            if m:
                chassis = m.group(1).strip()

            # New FIR format
            if chassis == "":

                m = re.search(
                    r'Chassis.*?Number\s*:\s*([A-Z0-9]{15,20})',
                    property_text_raw,
                    re.I | re.S
                )

                if m:
                    chassis = m.group(1).strip()
        if chassis == "":

            m = re.search(
                r'Chassis\s*Number\s*[:\-]?\s*([A-Z0-9]{10,25})',
                property_text_raw,
                re.I
            )

            if not m:

                m = re.search(
                    r'Chassis\s*Number\s*[:\-]?\s*([A-Z0-9]{10,25})',
                    full_text,
                    re.I
                )

            if m:
                chassis = m.group(1).strip()
                
        # ==========================
        # FALLBACK CHASSIS EXTRACTION
        # WHOLE PDF SEARCH
        # ==========================

        if chassis == "":

            # Remove Battery IDs first
            search_text = re.sub(
                r'INSMOMAH[A-Z0-9]+',
                '',
                full_text.upper()
            )

            # Find all possible chassis values
            candidates = re.findall(
                r'\b[A-Z][A-Z0-9]{14,19}\b',
                search_text
            )

            cleaned = []

            for c in candidates:

                c = c.strip().upper()

                # Must contain both letters and digits
                if not (
                    re.search(r'[A-Z]', c)
                    and re.search(r'\d', c)
                ):
                    continue

                # Ignore plain words
                if c.isalpha():
                    continue

                # At least 4 digits
                if len(re.findall(r'\d', c)) < 4:
                    continue

                # Length check
                if not (15 <= len(c) <= 18):
                    continue

                cleaned.append(c)

            cleaned = list(dict.fromkeys(cleaned))

            if cleaned:
                chassis = cleaned[0]
        rows.append({

            "File": file.name,
            "PS": ps,
            "FIR/NCR/Complaint No": ref,
            "Date": date,
            "Date From": date_from,
            "Time From": time_from,
            "Date To": date_to,
            "Time To": time_to,
            "Place of Incident": address,
            "Battery ID": battery,
            "Chassis": chassis

        })

        df = pd.DataFrame(rows)

    st.success(
        f"✅ {len(df)} files processed successfully"
    )

    st.dataframe(
        df,
        use_container_width=True
    )

    output = BytesIO()

    with pd.ExcelWriter(
        output,
        engine="openpyxl"
    ) as writer:

        df.to_excel(
            writer,
            index=False
        )

    st.download_button(
        "📥 Download Excel",
        output.getvalue(),
        file_name="fir_ncr_extract.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
