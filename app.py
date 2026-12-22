import streamlit as st
import pandas as pd
import numpy as np
from supabase import create_client
import bcrypt
from datetime import date, datetime, timedelta

import os

# MEC company letterhead background (A4) and PDF report generation.
from io import BytesIO
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.utils import ImageReader
from reportlab.platypus import PageBreak, KeepTogether, Image as PDFImage
from reportlab.lib.units import inch
import matplotlib.pyplot as plt

def dataframe_pdf(df, title, filename=None):
    """Render a dataframe/report onto the MEC letterhead PDF template."""
    buff=BytesIO()
    doc=SimpleDocTemplate(buff,pagesize=A4,leftMargin=32,rightMargin=32,topMargin=88,bottomMargin=52)
    styles=getSampleStyleSheet()
    story=[Paragraph(title,styles["Title"]),Spacer(1,10)]
    if df is None or df.empty:
        story.append(Paragraph("No records to display.",styles["Normal"]))
    else:
        data=[[str(c) for c in df.columns]]
        for _,row in df.iterrows():
            data.append([str(v) if pd.notna(v) else "—" for v in row.tolist()])
        usable=A4[0]-64
        widths=[usable/max(1,len(df.columns))]*len(df.columns)
        table=Table(data,colWidths=widths,repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND",(0,0),(-1,0),colors.HexColor("#7D2427")),
            ("TEXTCOLOR",(0,0),(-1,0),colors.white),
            ("FONTNAME",(0,0),(-1,-1),"Helvetica"),
            ("FONTSIZE",(0,0),(-1,-1),7),
            ("LEADING",(0,0),(-1,-1),9),
            ("GRID",(0,0),(-1,-1),0.35,colors.HexColor("#B8B8B8")),
            ("VALIGN",(0,0),(-1,-1),"TOP"),
            ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#F7EEEE")]),
            ("LEFTPADDING",(0,0),(-1,-1),4),("RIGHTPADDING",(0,0),(-1,-1),4),
        ]))
        story.append(table)
    doc.build(story, onFirstPage=_letterhead, onLaterPages=_letterhead)
    return buff.getvalue()


def master_project_report_pdf(project_rows, summary_sections, final_breakdown, actual_head_totals, report_title):
    """Portrait A4 comprehensive project report with compact cards and wrapped tables."""
    buff=BytesIO()
    doc=SimpleDocTemplate(buff,pagesize=A4,leftMargin=30,rightMargin=30,topMargin=88,bottomMargin=48)
    styles=getSampleStyleSheet()
    styles.add(ParagraphStyle(name="MECSection",parent=styles["Heading2"],textColor=colors.HexColor("#7D2427"),fontSize=11,leading=14,spaceBefore=8,spaceAfter=5))
    styles.add(ParagraphStyle(name="MECBodySmall",parent=styles["BodyText"],fontSize=7.5,leading=9))
    story=[Paragraph(report_title,styles["Title"]),Spacer(1,8)]

    def cell(v):
        if isinstance(v,(float,np.floating)):
            txt=f"{v:,.2f}"
        elif isinstance(v,(int,np.integer)):
            txt=f"{v:,}"
        elif pd.isna(v):
            txt="—"
        else:
            txt=str(v)
        return Paragraph(txt.replace("&","&amp;").replace("<","&lt;").replace(">","&gt;"),styles["MECBodySmall"])

    def add_table(df, widths=None):
        if df is None or df.empty:
            story.append(Paragraph("No records available.",styles["MECBodySmall"]))
            return
        data=[[cell(c) for c in df.columns]]
        data.extend([[cell(v) for v in row] for row in df.itertuples(index=False,name=None)])
        avail=A4[0]-60
        if widths is None:
            widths=[avail/len(df.columns)]*len(df.columns)
        t=Table(data,colWidths=widths,repeatRows=1,hAlign="LEFT")
        t.setStyle(TableStyle([
            ("BACKGROUND",(0,0),(-1,0),colors.HexColor("#7D2427")),
            ("TEXTCOLOR",(0,0),(-1,0),colors.white),
            ("FONTNAME",(0,0),(-1,-1),"Helvetica"),
            ("FONTSIZE",(0,0),(-1,-1),7),
            ("GRID",(0,0),(-1,-1),0.35,colors.HexColor("#C9C9C9")),
            ("VALIGN",(0,0),(-1,-1),"TOP"),
            ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#F7EEEE")]),
            ("LEFTPADDING",(0,0),(-1,-1),4),("RIGHTPADDING",(0,0),(-1,-1),4),
            ("TOPPADDING",(0,0),(-1,-1),4),("BOTTOMPADDING",(0,0),(-1,-1),4),
        ]))
        story.append(t); story.append(Spacer(1,7))

    story.append(Paragraph("Project Details",styles["MECSection"]))
    project_df=pd.DataFrame(project_rows or [])
    if not project_df.empty:
        preferred=[("project_id","Project ID"),("project_name","Project Name"),("client","Client"),("po_no","PO No."),("status","Status"),("number_of_tanks","No. of Tanks"),("order_value","Order Value (₹)")]
        chosen=[(key,label) for key,label in preferred if key in project_df.columns]
        if not chosen:
            chosen=[(c,c.replace("_"," ").title()) for c in project_df.columns[:6]]
        project_detail=project_df[[k for k,l in chosen]].copy()
        project_detail.columns=[l for k,l in chosen]
        add_table(project_detail)
    else:
        story.append(Paragraph("No project details found.",styles["MECBodySmall"]))

    story.append(Paragraph("Actual Heads — Pie Chart",styles["MECSection"]))
    labels=[str(k) for k,v in actual_head_totals.items() if n(v)>0]
    values=[n(v) for k,v in actual_head_totals.items() if n(v)>0]
    if values:
        fig,ax=plt.subplots(figsize=(5.2,3.3))
        ax.pie(values,labels=labels,autopct="%1.1f%%",startangle=90,textprops={"fontsize":7})
        ax.axis("equal")
        chart=BytesIO(); fig.savefig(chart,format="png",dpi=150,bbox_inches="tight"); plt.close(fig); chart.seek(0)
        story.append(PDFImage(chart,width=4.7*inch,height=2.9*inch))
        story.append(Spacer(1,6))
    else:
        story.append(Paragraph("No actual cost values available for the chart.",styles["MECBodySmall"]))

    story.append(Paragraph("Actual Heads — Detailed Summary",styles["MECSection"]))
    for section_title,df in summary_sections:
        story.append(Paragraph(section_title,styles["Heading3"]))
        if df is not None and not df.empty:
            cols=list(df.columns)
            # portrait-friendly: compact four-column report tables, wrapping labels.
            avail=A4[0]-60
            if len(cols)==4:
                widths=[avail*.31,avail*.20,avail*.22,avail*.27]
            elif len(cols)==3:
                widths=[avail*.42,avail*.25,avail*.33]
            else:
                widths=[avail/len(cols)]*len(cols)
            add_table(df,widths)
        else:
            story.append(Paragraph("No records available.",styles["MECBodySmall"]))
            story.append(Spacer(1,5))

    story.append(Paragraph("Final Project Cost Breakdown",styles["MECSection"]))
    add_table(final_breakdown,[ (A4[0]-60)*.40,(A4[0]-60)*.20,(A4[0]-60)*.20,(A4[0]-60)*.20 ])
    doc.build(story,onFirstPage=_letterhead,onLaterPages=_letterhead)
    return buff.getvalue()


def wpr_cards_pdf(period_df, projects, report_title):
    """Create a portrait A4 WPR PDF with one project card and compact entry cards."""
    buff=BytesIO()
    doc=SimpleDocTemplate(buff,pagesize=A4,leftMargin=30,rightMargin=30,topMargin=88,bottomMargin=48)
    styles=getSampleStyleSheet()
    styles.add(ParagraphStyle(name="WPRProjectTitle",parent=styles["Heading2"],textColor=colors.HexColor("#7D2427"),fontSize=12,leading=15,spaceAfter=3))
    styles.add(ParagraphStyle(name="WPRLabel",parent=styles["BodyText"],fontSize=7.2,leading=9,textColor=colors.HexColor("#7D2427"),fontName="Helvetica-Bold"))
    styles.add(ParagraphStyle(name="WPRValue",parent=styles["BodyText"],fontSize=7.5,leading=10,wordWrap="CJK"))
    styles.add(ParagraphStyle(name="WPRSmall",parent=styles["BodyText"],fontSize=7,leading=9,textColor=colors.HexColor("#555555")))
    story=[Paragraph(report_title,styles["Title"]),Spacer(1,8)]
    projects_by_id={str(p.get("project_id")):p for p in (projects or [])}
    fields=[
        ("stage_activity","Stage / Activity"),
        ("work_done_progress_update","Work Done / Progress"),
        ("issues_delays","Issues / Delays"),
        ("next_day_plan","Next Day Plan"),
        ("manpower","Manpower"),
        ("remarks","Remarks"),
    ]
    avail=A4[0]-60

    def safe_para(value, style):
        if value is None or pd.isna(value) or str(value).strip()=="":
            txt="—"
        else:
            txt=str(value)
        txt=(txt.replace("&","&amp;").replace("<","&lt;").replace(">","&gt;")
               .replace("\\n","<br/>"))
        return Paragraph(txt,style)

    if period_df is None or period_df.empty:
        story.append(Paragraph("No WPR entries found for the selected period.",styles["Normal"]))
    else:
        for pid,grp in period_df.groupby("project_id",sort=True):
            project=projects_by_id.get(str(pid),{})
            proj_name=project.get("scope_description") or project.get("project_name") or "Project"
            client_name=project.get("client") or "—"
            po=project.get("po_no") or "—"
            project_header=Table([
                [Paragraph(f"{str(proj_name).replace('&','&amp;').replace('<','&lt;').replace('>','&gt;')}",styles["WPRProjectTitle"])],
                [Paragraph(f"<b>Project ID:</b> {str(pid)} &nbsp;&nbsp; <b>Client:</b> {str(client_name)} &nbsp;&nbsp; <b>PO No.:</b> {str(po)}",styles["WPRSmall"])]
            ],colWidths=[avail])
            project_header.setStyle(TableStyle([
                ("BACKGROUND",(0,0),(-1,-1),colors.HexColor("#F7EEEE")),
                ("BOX",(0,0),(-1,-1),0.8,colors.HexColor("#7D2427")),
                ("LEFTPADDING",(0,0),(-1,-1),7),("RIGHTPADDING",(0,0),(-1,-1),7),
                ("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5),
            ]))
            story.append(KeepTogether([project_header,Spacer(1,6)]))
            for idx,(row_idx,row) in enumerate(grp.sort_values("date").iterrows(),start=1):
                date_label=str(row.get("date") or "—")
                entry_rows=[[Paragraph(f"<b>Entry {idx}</b> &nbsp; | &nbsp; <b>Date:</b> {date_label}",styles["WPRValue"]), ""]]
                for field,label in fields:
                    if field in row.index:
                        entry_rows.append([safe_para(label,styles["WPRLabel"]),safe_para(row.get(field),styles["WPRValue"])])
                entry=Table(entry_rows,colWidths=[avail*.24,avail*.76],hAlign="LEFT")
                entry.setStyle(TableStyle([
                    ("SPAN",(0,0),(-1,0)),
                    ("BACKGROUND",(0,0),(-1,0),colors.HexColor("#7D2427")),
                    ("TEXTCOLOR",(0,0),(-1,0),colors.white),
                    ("BOX",(0,0),(-1,-1),0.5,colors.HexColor("#B8B8B8")),
                    ("INNERGRID",(0,1),(-1,-1),0.25,colors.HexColor("#D6D6D6")),
                    ("VALIGN",(0,0),(-1,-1),"TOP"),
                    ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#FAF6F6")]),
                    ("LEFTPADDING",(0,0),(-1,-1),5),("RIGHTPADDING",(0,0),(-1,-1),5),
                    ("TOPPADDING",(0,0),(-1,-1),4),("BOTTOMPADDING",(0,0),(-1,-1),4),
                ]))
                story.append(KeepTogether([entry,Spacer(1,6)]))
            story.append(Spacer(1,8))
    doc.build(story,onFirstPage=_letterhead,onLaterPages=_letterhead)
    return buff.getvalue()


def log_report_cards_pdf(log_df, projects, report_title):
    """Portrait log report with one card per log entry and wrapped progress content."""
    buff=BytesIO()
    doc=SimpleDocTemplate(buff,pagesize=A4,leftMargin=30,rightMargin=30,topMargin=88,bottomMargin=48)
    styles=getSampleStyleSheet()
    styles.add(ParagraphStyle(name="LogCardTitle",parent=styles["Heading3"],fontSize=9.5,leading=12,textColor=colors.HexColor("#7D2427")))
    styles.add(ParagraphStyle(name="LogCardBody",parent=styles["BodyText"],fontSize=8,leading=11,wordWrap="CJK"))
    styles.add(ParagraphStyle(name="LogCardMeta",parent=styles["BodyText"],fontSize=7.3,leading=9,textColor=colors.HexColor("#555555")))
    story=[Paragraph(report_title,styles["Title"]),Spacer(1,8)]
    project_map={str(p.get("project_id")):p for p in (projects or [])}
    width=A4[0]-60
    def para(v):
        if v is None or pd.isna(v) or not str(v).strip(): v="—"
        return Paragraph(str(v).replace("&","&amp;").replace("<","&lt;").replace(">","&gt;").replace("\\n","<br/>"),styles["LogCardBody"])
    if log_df is None or log_df.empty:
        story.append(Paragraph("No log entries for selected filters.",styles["Normal"]))
    else:
        for _,r in log_df.iterrows():
            pid=str(r.get("project_id") or "")
            p=project_map.get(pid,{})
            project_title=p.get("scope_description") or p.get("project_name") or "Project"
            date=str(r.get("date") or "—")
            stage=str(r.get("stage_activity") or "—")
            title=Paragraph(f"{date} | {project_title} (ID: {pid}) | {stage}".replace("&","&amp;").replace("<","&lt;").replace(">","&gt;"),styles["LogCardTitle"])
            content=[[title],[Paragraph("<b>Work Done / Progress</b>",styles["LogCardMeta"])],[para(r.get("work_done_progress_update"))]]
            if r.get("manpower") not in (None,""):
                content.append([Paragraph("<b>Manpower</b>",styles["LogCardMeta"])])
                content.append([para(r.get("manpower"))])
            card=Table(content,colWidths=[width],hAlign="LEFT")
            card.setStyle(TableStyle([
                ("BACKGROUND",(0,0),(-1,0),colors.HexColor("#F7EEEE")),
                ("BOX",(0,0),(-1,-1),0.7,colors.HexColor("#7D2427")),
                ("INNERGRID",(0,1),(-1,-1),0.25,colors.HexColor("#D6D6D6")),
                ("VALIGN",(0,0),(-1,-1),"TOP"),
                ("LEFTPADDING",(0,0),(-1,-1),7),("RIGHTPADDING",(0,0),(-1,-1),7),
                ("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5),
            ]))
            story.append(KeepTogether([card,Spacer(1,7)]))
    doc.build(story,onFirstPage=_letterhead,onLaterPages=_letterhead)
    return buff.getvalue()

def _letterhead(canvas, doc):
    canvas.saveState()
    bg=os.path.join(os.path.dirname(__file__),"company_template_bg.png")
    if os.path.exists(bg):
        canvas.drawImage(bg,0,0,width=A4[0],height=A4[1],preserveAspectRatio=False,mask="auto")
    canvas.restoreState()
st.set_page_config(page_title="MEC Engineering Works | Excel Tracker", page_icon="🏭", layout="wide")

# Workbook sheet names and database mappings (calculated report/helper sheets are generated in-app).
TABLES = {
    "Projects": ("projects", "project_id"),
    "Material Summary": ("material_summary", "id"),
    "Consumable Summary": ("consumable_summary", "id"),
    "Labour Cost Summary": ("labour_cost_summary", "id"),
    "Subcontracting": ("subcontracting", "id"),
    "Other Expenses": ("other_expenses", "id"),
    "Daily Log": ("daily_log", "id"),
}
PROJECT_FIELDS = [
    ("project_id","Project ID","text",True), ("client","Client","text",False),
    ("scope_description","Scope / Description","text",False), ("po_no","PO No.","text",False),
    ("number_of_tanks","No. of Tanks","number",False), ("order_value","Order Value (₹)","number",False),
    ("start_date","Start Date","date",False), ("dispatch_date","Dispatch Date","date",False),
    ("status","Status","select_status",False), ("budget_material","Budget – Material (₹)","number",False),
    ("budget_consumables","Budget – Consumables (₹)","number",False), ("budget_labour","Budget – Labour (₹)","number",False),
    ("budget_subcontracting","Budget – Subcontracting (₹)","number",False), ("budget_other_expenses","Budget – Other Expenses (₹)","number",False),
]
FIELDS = {
"material_summary":[("date","Date","date"),("project_id","Project ID","project"),("item_type","Item Type","dropdown_material"),("description","Description","text"),("material_grade","Material Grade","text"),("thickness_mm","Thickness (mm)","number"),("heat_no","Heat No.","text"),("qty","Qty","number"),("unit","Unit","dropdown_units"),("rate","Rate (₹/unit)","number"),("supplier","Supplier","text"),("invoice_grn_no","Invoice / GRN No.","text"),("remarks","Remarks","text")],
"consumable_summary":[("date","Date","date"),("project_id","Project ID","project"),("item","Item","dropdown_consumable"),("description_spec","Description / Spec","text"),("qty","Qty","number"),("unit","Unit","dropdown_units"),("rate","Rate (₹/unit)","number"),("supplier","Supplier","text"),("bill_no","Bill No.","text"),("remarks","Remarks","text")],
"labour_cost_summary":[("date","Date","date"),("project_id","Project ID","project"),("category","Category","dropdown_labour"),("worker_gang_contractor","Worker / Gang / Contractor","text"),("unit","Unit","dropdown_labour_units"),("qty","Qty (hrs/days)","number"),("rate","Rate (₹/unit)","number"),("remarks","Remarks","text")],
"subcontracting":[("date","Date","date"),("project_id","Project ID","project"),("activity","Activity","dropdown_subcontract"),("party_vendor","Party / Vendor","text"),("wo_invoice_no","WO / Invoice No.","text"),("amount","Amount (₹)","number"),("payment_status","Payment Status","select_payment"),("remarks","Remarks","text")],
"other_expenses":[("date","Date","date"),("project_id","Project ID","project"),("category","Category","dropdown_other_expense"),("description","Description","text"),("bill_ref_no","Bill / Ref No.","text"),("amount","Amount (₹)","number"),("remarks","Remarks","text")],
"daily_log":[("date","Date","date"),("project_id","Project ID","project"),("stage_activity","Stage / Activity","dropdown_stages"),("work_done_progress_update","Work Done / Progress Update","textarea"),("overall_progress_percent","Overall Progress % (cumulative)","number"),("manpower","Manpower (nos)","number"),("issues_delays","Issues / Delays","textarea"),("next_day_plan","Next Day Plan","textarea"),("remarks","Remarks","textarea"),("fitter","Fitter","number"),("welder","Welder","number"),("rigger","Rigger","number"),("helper","Helper","number"),("grinder","Grinder","number")],
}
STATUS_OPTIONS=["Not Started","In Progress","On Hold","Dispatched","Completed"]
PAYMENT_OPTIONS=["Paid","Partial","Pending"]
WORKBOOK_LISTS={
"dropdown_material":["Plates","Pipes","Flanges","Fittings & Fasteners","Structural Sections","Others"],
"dropdown_consumable":["Electrodes","Welding Wire","Gas (Argon/CO2/O2)","Discs & Abrasives","Safety & PPE","Others"],
"dropdown_labour":["Fabrication Workers","Welders","Fitters","Helpers","Supervisors","Others"],
"dropdown_subcontract":["Machining","NDT","Painting","Rolling & Bending","Heat Treatment","Others"],
"dropdown_other_expense":["Transportation","Electricity & Fuel","Testing & Certification","Packing & Forwarding","Travel & Stay","Others"],
"dropdown_units":["MT","Kg","Nos","Mtr","Sq.m","m³","Ltr","Set"],
"dropdown_labour_units":["Hrs","Days"],
"dropdown_stages":["Planning & Drawings","Material Procurement","Marking & Cutting","Rolling / Forming","Fit-up & Tacking","Welding","NDT / Testing","Surface Treatment","Painting","Dispatch / Erection","Other"],
}


def db():
    key=st.secrets.get("SUPABASE_SECRET_KEY") or st.secrets.get("SUPABASE_KEY")
    if not key: raise RuntimeError("Add SUPABASE_SECRET_KEY to Streamlit Secrets.")
    return create_client(st.secrets["SUPABASE_URL"], key)

def fetch_all(client, table, page_size=1000, max_rows=20000):
    rows=[]
    for start in range(0,max_rows,page_size):
        res=client.table(table).select("*").range(start,start+page_size-1).execute()
        chunk=res.data or []
        rows.extend(chunk)
        if len(chunk)<page_size: break
    return rows

def authenticate(client, phone, password):
    res=client.table("app_users").select("id,phone,password_hash,display_name,role").eq("phone",phone).limit(1).execute()
    if not res.data: return None
    u=res.data[0]
    try: ok=bcrypt.checkpw(password.encode(),str(u.get("password_hash","")).encode())
    except Exception: ok=False
    return {k:u.get(k) for k in ("id","phone","display_name","role")} if ok else None

def money(v):
    try: return f"₹{float(v or 0):,.2f}"
    except Exception: return "₹0.00"

def money_compact(v):
    """Compact Indian currency notation for high-level Master View totals."""
    try:
        value=float(v or 0)
    except Exception:
        value=0.0
    sign="-" if value < 0 else ""
    value=abs(value)
    if value >= 10_000_000:
        return f"{sign}₹{value/10_000_000:.2f} cr"
    if value >= 100_000:
        lakhs=value/100_000
        # Use whole lakh wording when exact; otherwise show two decimal places.
        if abs(lakhs-round(lakhs)) < 1e-9:
            return f"{sign}₹{lakhs:,.0f} lakhs"
        return f"{sign}₹{lakhs:.2f} lakhs"
    return f"{sign}₹{value:,.2f}"

def n(v):
    try: return float(v or 0)
    except Exception: return 0.0

def clean(v, kind):
    if v is None or v=="": return None
    if kind=="number":
        try: return float(v)
        except Exception: return None
    if kind=="date":
        if isinstance(v,(date,datetime)): return v.isoformat()[:10]
        return str(v)[:10]
    return v

def load_projects(client):
    rows=fetch_all(client,"projects")
    return rows, [str(r["project_id"]) for r in rows if r.get("project_id")]


def project_title(project_id, project_rows):
    """Human-readable project label while keeping project_id as the selectbox value."""
    project=next((r for r in (project_rows or []) if str(r.get("project_id"))==str(project_id)),{})
    title=str(project.get("scope_description") or project.get("project_name") or "").strip()
    client_name=str(project.get("client") or "").strip()
    if title and client_name:
        return f"{title} — {client_name}"
    return title or str(project_id)

def load_lists_from_db(client):
    """Load workbook dropdown categories and values from public.lists."""
    rows=fetch_all(client,"lists")
    grouped={}
    for row in rows:
        key=str(row.get("category_key") or "")
        value=str(row.get("item_value") or "").strip()
        if key and value:
            grouped.setdefault(key,[]).append((int(row.get("sort_order") or 0),value))
    return {key:[value for _,value in sorted(values,key=lambda pair:(pair[0],pair[1].casefold()))]
            for key,values in grouped.items()}


def field_widget(field,label,kind,key,project_ids,project_rows=None,old=None):
    if kind=="project":
        opts=project_ids or [""]; idx=opts.index(old) if old in opts else 0
        return st.selectbox(label,opts,index=idx,key=key,format_func=lambda pid:project_title(pid,project_rows))
    if kind=="date":
        try: default=date.fromisoformat(str(old)[:10]) if old else date.today()
        except Exception: default=date.today()
        return st.date_input(label,value=default,key=key)
    if kind=="number":
        try: val=float(old or 0)
        except Exception: val=0.0
        return st.number_input(label,value=val,step=1.0,key=key)
    if kind=="textarea": return st.text_area(label,value=str(old or ""),key=key)
    if kind in WORKBOOK_LISTS:
        opts=WORKBOOK_LISTS[kind]; idx=opts.index(old) if old in opts else 0
        return st.selectbox(label,opts,index=idx,key=key)
    if kind=="select_status":
        opts=STATUS_OPTIONS; idx=opts.index(old) if old in opts else 0
        return st.selectbox(label,opts,index=idx,key=key)
    if kind=="select_payment":
        opts=PAYMENT_OPTIONS; idx=opts.index(old) if old in opts else 0
        return st.selectbox(label,opts,index=idx,key=key)
    return st.text_input(label,value=str(old or ""),key=key)

def table_filter_ui(df, project_ids, project_rows=None, include_dates=True, prefix="flt"):
    if df.empty: return df
    cols=st.columns([1.4,1.2,1.2,1.6])
    with cols[0]:
        project_options=["All projects"]+project_ids
        project_filter=st.selectbox("Project filter",project_options,key=prefix+"_project",format_func=lambda pid: "All projects" if pid=="All projects" else project_title(pid,project_rows))
    with cols[1]:
        search=st.text_input("Search rows",key=prefix+"_search",placeholder="Type to search…")
    datecol="date" if "date" in df.columns else None
    start=end=None
    if include_dates and datecol:
        with cols[2]: start=st.date_input("From date",value=None,key=prefix+"_from")
        with cols[3]: end=st.date_input("To date",value=None,key=prefix+"_to")
    out=df.copy()
    if project_filter!="All projects" and "project_id" in out: out=out[out.project_id.astype(str)==project_filter]
    if search:
        mask=out.astype(str).apply(lambda c:c.str.contains(search,case=False,na=False)).any(axis=1)
        out=out[mask]
    if start and datecol: out=out[out[datecol].astype(str)>=start.isoformat()]
    if end and datecol: out=out[out[datecol].astype(str)<=end.isoformat()]
    st.caption(f"{len(out):,} rows shown · {len(df):,} total")
    return out

def get_project_costs(tables):
    cost_tables=["material_summary","consumable_summary","labour_cost_summary","subcontracting","other_expenses"]
    project_cost={}
    category_cost={}
    for t in cost_tables:
        rows=tables.get(t,[])
        amount_field="amount"
        for r in rows:
            pid=str(r.get("project_id") or "")
            amt=n(r.get(amount_field))
            project_cost[pid]=project_cost.get(pid,0)+amt
            category_cost[t]=category_cost.get(t,0)+amt
    return project_cost,category_cost

def make_df(rows): return pd.DataFrame(rows or [])

def style_negative(df):
    """Apply red styling to negative numeric cells; compatible with modern pandas."""
    if df is None or df.empty:
        return df
    def negative_red(value):
        if isinstance(value, (int, float, np.number)) and pd.notna(value) and value < 0:
            return "color: red; font-weight: 600;"
        return ""
    return df.style.map(negative_red)


def amount_for(table, vals):
    # Excel formulas: amount = quantity * rate irrespective of unit.
    if table in ("material_summary","consumable_summary","labour_cost_summary"):
        qty=vals.get("qty"); rate=vals.get("rate")
        if qty is None or rate is None: return None
        return n(qty)*n(rate)
    return n(vals.get("amount"))

def editor_page(client, label, table, pk, fields, project_ids, project_rows):
    st.title("📄 "+label)

    # A per-table generation counter resets stale widget values after every
    # successful mutation, while the live DB fetch refreshes the visible grid.
    epoch_key=f"crud_epoch_{table}"
    epoch=int(st.session_state.get(epoch_key,0))
    records=fetch_all(client,table)
    df=make_df(records)

    if not df.empty:
        shown=table_filter_ui(df,project_ids,project_rows=project_rows,prefix=f"filter_{table}_{epoch}")
        display=shown.copy()
        if table in ("material_summary","consumable_summary","labour_cost_summary"):
            display["amount"]=display.apply(lambda r: amount_for(table,r.to_dict()),axis=1)
        st.dataframe(style_negative(display),use_container_width=True,hide_index=True)
        if table != "daily_log":
            st.download_button("Download PDF",dataframe_pdf(display, label+" — filtered data"),
                               file_name=table+"_filtered.pdf",mime="application/pdf")
    else:
        st.info("No records in this sheet yet.")

    st.divider()
    add_tab,edit_tab=st.tabs(["➕ Add row","✏️ Edit / Delete row"])

    with add_tab:
        vals={}
        c=st.columns(2)
        for i,(f,l,k) in enumerate(fields):
            with c[i%2]:
                vals[f]=field_widget(f,l,k,f"add_{table}_{epoch}_{f}",project_ids,project_rows=project_rows)
        auto_amount=table in ("material_summary","consumable_summary","labour_cost_summary")
        if auto_amount:
            amt=amount_for(table,vals)
            st.metric("Calculated Amount (Qty × Rate)",money(amt) if amt is not None else "Enter Qty and Rate")

        if st.button("Add record",key=f"add_submit_{table}_{epoch}",type="primary"):
            try:
                payload={f:clean(vals[f],k) for f,l,k in fields}
                if auto_amount:
                    payload["amount"]=amount_for(table,payload)
                # Request returned row(s), so the operation is confirmed and
                # the next rerun reads the fresh table state from Supabase.
                result=client.table(table).insert(payload).select("*").execute()
                if not result.data:
                    raise RuntimeError("Supabase did not return the inserted record.")
                st.session_state[epoch_key]=epoch+1
                st.rerun()
            except Exception as e:
                st.error(f"Add failed: {e}")

    with edit_tab:
        if df.empty:
            st.info("There are no records to edit or delete.")
        else:
            ids=df[pk].tolist()
            chosen=st.selectbox("Select record",ids,key=f"choose_{table}_{epoch}",format_func=lambda record_id: project_title(record_id,project_rows) if table=="projects" else str(record_id))

            # Streamlit retains widget state for keys across reruns. When the
            # selected ID changes, advance an edit generation and rerun once so
            # every edit widget is recreated with defaults from the newly fetched
            # Supabase record (rather than values belonging to the prior ID).
            selection_key=f"edit_selected_id_{table}_{epoch}"
            edit_generation_key=f"edit_generation_{table}_{epoch}"
            previous_selected=st.session_state.get(selection_key)
            if previous_selected is None or str(previous_selected)!=str(chosen):
                st.session_state[selection_key]=chosen
                st.session_state[edit_generation_key]=int(st.session_state.get(edit_generation_key,0))+1
                st.rerun()

            edit_generation=int(st.session_state.get(edit_generation_key,0))
            record=next(r for r in records if str(r.get(pk))==str(chosen))
            vals={}
            c=st.columns(2)
            for i,(f,l,k) in enumerate(fields):
                with c[i%2]:
                    vals[f]=field_widget(f,l,k,f"edit_{table}_{epoch}_{edit_generation}_{chosen}_{f}",project_ids,project_rows=project_rows,old=record.get(f))
            auto_amount=table in ("material_summary","consumable_summary","labour_cost_summary")
            if auto_amount:
                amt=amount_for(table,vals)
                st.metric("Calculated Amount (Qty × Rate)",money(amt) if amt is not None else "Enter Qty and Rate")

            if st.button("Save changes",key=f"update_submit_{table}_{epoch}",type="primary"):
                try:
                    payload={f:clean(vals[f],k) for f,l,k in fields}
                    if auto_amount:
                        payload["amount"]=amount_for(table,payload)
                    result=client.table(table).update(payload).eq(pk,chosen).select("*").execute()
                    if not result.data:
                        raise RuntimeError("No matching record was updated. Check the selected ID and Supabase permissions.")
                    st.session_state[epoch_key]=epoch+1
                    st.rerun()
                except Exception as e:
                    st.error(f"Update failed: {e}")

            confirm=st.checkbox("Confirm permanent deletion",key=f"confirm_del_{table}_{epoch}")
            if st.button("🗑️ Delete selected record",key=f"delete_{table}_{epoch}",disabled=not confirm):
                try:
                    result=client.table(table).delete().eq(pk,chosen).select("*").execute()
                    if not result.data:
                        raise RuntimeError("No matching record was deleted. Check the selected ID and Supabase permissions.")
                    st.session_state[epoch_key]=epoch+1
                    st.rerun()
                except Exception as e:
                    st.error(f"Delete failed: {e}")

# Login
try: client=db()
except Exception as e:
    st.title("🏭 MEC Engineering Works"); st.error(str(e)); st.stop()
if not st.session_state.get("user"):
    st.title("🏭 MEC Engineering Works")
    st.caption("Excel-style Project Costing, Material, Labour and Progress Tracker")
    with st.form("login"):
        phone=st.text_input("Phone number",max_chars=10)
        password=st.text_input("Password",type="password")
        go=st.form_submit_button("Sign in",use_container_width=True)
    if go:
        if not phone.isdigit() or len(phone)!=10: st.error("Enter a valid 10-digit phone number.")
        else:
            try:
                user=authenticate(client,phone,password)
                if user: st.session_state.user=user; st.rerun()
                else: st.error("Invalid phone number or password.")
            except Exception as e: st.error(f"Login error: {e}")
    st.stop()

user=st.session_state.user
try: projects,project_ids=load_projects(client)
except Exception as e: st.error(f"Projects access failed: {e}"); st.stop()
project_df=make_df(projects)
try:
    db_lists=load_lists_from_db(client)
    if db_lists:
        for list_key in WORKBOOK_LISTS:
            if list_key in db_lists:
                WORKBOOK_LISTS[list_key]=db_lists[list_key]
        if "project_status" in db_lists: STATUS_OPTIONS=db_lists["project_status"]
        if "payment_status" in db_lists: PAYMENT_OPTIONS=db_lists["payment_status"]
    else:
        st.warning("Supabase lists table is empty; built-in defaults are in use.")
except Exception as e:
    st.warning(f"Could not load dropdown values from lists table: {e}. Built-in defaults are in use.")

with st.sidebar:
    st.markdown("## 🏭 MEC Engineering Works")
    st.caption(f"Signed in: {user.get('display_name') or user.get('phone')} · {str(user.get('role') or 'staff').title()}")
    sheet_pages=["Master View","Log Report","WPR","Projects","Material Summary","Consumable Summary","Labour Cost Summary","Subcontracting","Other Expenses","Daily Log"]
    st.markdown("""<style>
    [data-testid="stSidebar"] div[role="radiogroup"] {display:flex; flex-direction:column; gap:5px;}
    [data-testid="stSidebar"] div[role="radiogroup"] label {padding:9px 10px; border-radius:7px; border:1px solid rgba(125,36,39,.16); background:rgba(125,36,39,.035);}
    [data-testid="stSidebar"] div[role="radiogroup"] label:hover {background:rgba(125,36,39,.10);}
    </style>""",unsafe_allow_html=True)
    page=st.radio("ERP MODULES",sheet_pages,key="active_page",label_visibility="collapsed")
    st.divider()
    if st.button("Log out",use_container_width=True):
        st.session_state.pop("user",None)
        st.rerun()

page=st.session_state.get("active_page","Master View")

# Pull data once per rerun for report/dashboard views
if page in ["Master View","Log Report","WPR","WPR Calc"]:
    table_data={}
    for label,(table,pk) in TABLES.items():
        try: table_data[table]=fetch_all(client,table)
        except Exception as e: st.warning(f"Could not load {label}: {e}"); table_data[table]=[]

if page=="Master View":
    st.title("📈 Master View")
    pick=st.selectbox("SELECT PROJECT",["ALL PROJECTS"]+project_ids,key="master_project",format_func=lambda pid: "ALL PROJECTS" if pid=="ALL PROJECTS" else project_title(pid,projects))
    selected=[r for r in projects if pick=="ALL PROJECTS" or str(r.get("project_id"))==pick]
    pcost,catcost=get_project_costs(table_data)
    order=sum(n(r.get("order_value")) for r in selected); actual=sum(pcost.get(str(r.get("project_id")),0) for r in selected)
    tanks=sum(n(r.get("number_of_tanks")) for r in selected)
    m1,m2,m3,m4=st.columns(4); m1.metric("ORDER VALUE",money_compact(order)); m2.metric("ACTUAL PROJECT COST",money_compact(actual)); m3.metric("ACTUAL PROFIT",money_compact(order-actual)); m4.metric("PROFIT MARGIN",f"{(order-actual)/order:.2%}" if order else "—")
    info=selected[0] if len(selected)==1 else {}
    a,b,c,d=st.columns(4); a.metric("Client",info.get("client","All projects")); b.metric("PO No.",info.get("po_no","—")); c.metric("Status",info.get("status","—")); d.metric("No. of tanks",tanks)
    st.subheader("Actual Heads — Detailed Summary")
    def summarize_group(table_name, group_field, qty_field=None, rate_field="rate", entries_mode=False):
        rows=[r for r in table_data.get(table_name,[]) if pick=="ALL PROJECTS" or str(r.get("project_id"))==pick]
        if not rows: return pd.DataFrame()
        grouped={}
        list_key={"material_summary":"dropdown_material","consumable_summary":"dropdown_consumable","labour_cost_summary":"dropdown_labour","subcontracting":"dropdown_subcontract","other_expenses":"dropdown_other_expense"}.get(table_name)
        allowed=WORKBOOK_LISTS.get(list_key,[]) if list_key else []
        fixed_others=next((x for x in allowed if x.strip().casefold()=="others"),"Others")
        allowed_without_others=[x for x in allowed if x.strip().casefold()!="others"]
        for r in rows:
            raw=str(r.get(group_field) or "").strip()
            key=raw if raw in allowed_without_others else fixed_others
            g=grouped.setdefault(key,{"Description":key,"Entries":0,"Qty":0.0,"Amount (₹)":0.0})
            g["Entries"]+=1; g["Qty"]+=n(r.get(qty_field)) if qty_field else 0
            g["Amount (₹)"]+=n(r.get("amount"))
        total=sum(x["Amount (₹)"] for x in grouped.values())
        for x in grouped.values():
            x["Avg Rate (₹)"]=x["Amount (₹)"]/x["Qty"] if x["Qty"] else 0
            x["Share %"]=x["Amount (₹)"]/total*100 if total else 0
        return pd.DataFrame(list(grouped.values()))
    def show_summary(title, df, columns):
        st.markdown("#### "+title)
        if df.empty: st.info("No data recorded for this cost head.")
        else:
            view=df[[c for c in columns if c in df.columns]].copy()
            # Keep exact source values in DB, but present Avg Rate and Amount to 2 decimals.
            for col in ["Avg Rate (₹)","Amount (₹)"]:
                if col in view.columns:
                    view[col]=pd.to_numeric(view[col],errors="coerce").round(2)
            st.dataframe(style_negative(view).format(precision=2),use_container_width=True,hide_index=True)
    show_summary("Material Summary",summarize_group("material_summary","item_type","qty"),["Description","Qty","Avg Rate (₹)","Amount (₹)"])
    show_summary("Consumables Summary",summarize_group("consumable_summary","item","qty"),["Description","Qty","Avg Rate (₹)","Amount (₹)"])
    show_summary("Labour Cost Summary",summarize_group("labour_cost_summary","category","qty"),["Description","Qty","Avg Rate (₹)","Amount (₹)"])
    show_summary("Subcontracting Summary",summarize_group("subcontracting","activity",entries_mode=True),["Description","Entries","Share %","Amount (₹)"])
    show_summary("Other Expenses Summary",summarize_group("other_expenses","category",entries_mode=True),["Description","Entries","Share %","Amount (₹)"])
    st.subheader("Final Project Cost Breakdown")
    breakdown=[]
    heads=[("Material","material_summary","budget_material"),("Consumables","consumable_summary","budget_consumables"),("Labour","labour_cost_summary","budget_labour"),("Subcontracting","subcontracting","budget_subcontracting"),("Other Expenses","other_expenses","budget_other_expenses")]
    for label,t,budget_key in heads:
        actual_head=sum(n(x.get("amount")) for x in table_data.get(t,[]) if pick=="ALL PROJECTS" or str(x.get("project_id"))==pick)
        budget=sum(n(r.get(budget_key)) for r in selected)
        breakdown.append({"Cost Head":label,"Budget (₹)":budget,"Actual (₹)":actual_head,"Variance (₹)":budget-actual_head})
    total_budget=sum(x["Budget (₹)"] for x in breakdown); total_actual=sum(x["Actual (₹)"] for x in breakdown)
    breakdown.append({"Cost Head":"Total Project Cost","Budget (₹)":total_budget,"Actual (₹)":total_actual,"Variance (₹)":total_budget-total_actual})
    breakdown.append({"Cost Head":"Order Value","Budget (₹)":order,"Actual (₹)":order,"Variance (₹)":0})
    breakdown.append({"Cost Head":"Profit (Order Value − Total Cost)","Budget (₹)":order-total_budget,"Actual (₹)":order-total_actual,"Variance (₹)":(order-total_actual)-(order-total_budget)})
    breakdown.append({"Cost Head":"Profit Margin (%)","Budget (₹)":(order-total_budget)/order*100 if order else 0,"Actual (₹)":(order-total_actual)/order*100 if order else 0,"Variance (₹)":((order-total_actual)-(order-total_budget))/order*100 if order else 0})
    final_df=make_df(breakdown)
    st.subheader("Actual Heads — Pie Chart")
    actual_head_totals={label: sum(n(x.get("amount")) for x in table_data.get(t,[]) if pick=="ALL PROJECTS" or str(x.get("project_id"))==pick) for label,t,budget_key in heads}
    chart_labels=[k for k,v in actual_head_totals.items() if v>0]
    chart_values=[v for k,v in actual_head_totals.items() if v>0]
    if chart_values:
        fig,ax=plt.subplots(figsize=(7,4))
        ax.pie(chart_values,labels=chart_labels,autopct="%1.1f%%",startangle=90)
        ax.axis("equal")
        st.pyplot(fig,use_container_width=False)
        plt.close(fig)
    else:
        st.info("No actual cost values available for the pie chart.")
    breakdown_style=style_negative(final_df).format({
        "Budget (₹)":money_compact,
        "Actual (₹)":money_compact,
        "Variance (₹)":money_compact,
        "Budget":money_compact,
        "Actual":money_compact,
    })
    st.dataframe(breakdown_style,use_container_width=True,hide_index=True)
    report_summaries=[
        ("Material Summary",summarize_group("material_summary","item_type","qty")[["Description","Qty","Avg Rate (₹)","Amount (₹)"]] if not summarize_group("material_summary","item_type","qty").empty else pd.DataFrame()),
        ("Consumables Summary",summarize_group("consumable_summary","item","qty")[["Description","Qty","Avg Rate (₹)","Amount (₹)"]] if not summarize_group("consumable_summary","item","qty").empty else pd.DataFrame()),
        ("Labour Cost Summary",summarize_group("labour_cost_summary","category","qty")[["Description","Qty","Avg Rate (₹)","Amount (₹)"]] if not summarize_group("labour_cost_summary","category","qty").empty else pd.DataFrame()),
        ("Subcontracting Summary",summarize_group("subcontracting","activity",entries_mode=True)[["Description","Entries","Share %","Amount (₹)"]] if not summarize_group("subcontracting","activity",entries_mode=True).empty else pd.DataFrame()),
        ("Other Expenses Summary",summarize_group("other_expenses","category",entries_mode=True)[["Description","Entries","Share %","Amount (₹)"]] if not summarize_group("other_expenses","category",entries_mode=True).empty else pd.DataFrame())
    ]
    report_projects=selected if selected else []
    report_title=("MEC Engineering Works — Project Report: "+pick) if pick!="ALL PROJECTS" else "MEC Engineering Works — Complete Project Report"
    report_pdf=master_project_report_pdf(report_projects,report_summaries,final_df,actual_head_totals,report_title)
    st.download_button("📄 Download Complete Project Report (PDF)",report_pdf,"MEC_complete_project_report.pdf","application/pdf")
    st.subheader("Detailed project register")
    st.dataframe(style_negative(make_df(selected)),use_container_width=True,hide_index=True)

elif page=="Log Report":
    st.title("📝 Log Report")
    logs=make_df(table_data.get("daily_log",[]))
    if logs.empty: st.info("No Daily Log entries yet.")
    else:
        proj=st.selectbox("SELECT PROJECT",["ALL PROJECTS"]+project_ids,key="logreport_project",format_func=lambda pid: "ALL PROJECTS" if pid=="ALL PROJECTS" else project_title(pid,projects))
        datecol=st.columns(2)
        with datecol[0]: start=st.date_input("Log period start",value=None,key="logreport_start")
        with datecol[1]: end=st.date_input("Log period end",value=None,key="logreport_end")
        out=logs.copy()
        if proj!="ALL PROJECTS": out=out[out.project_id.astype(str)==proj]
        if start: out=out[out.date.astype(str)>=start.isoformat()]
        if end: out=out[out.date.astype(str)<=end.isoformat()]
        if "date" in out: out=out.sort_values("date",ascending=True)
        show_cols=[c for c in ["date","project_id","stage_activity","work_done_progress_update","manpower","issues_delays","next_day_plan","remarks"] if c in out.columns]
        report=out[show_cols].rename(columns={"date":"Date","project_id":"Project ID","stage_activity":"Stage / Activity","work_done_progress_update":"Work Done / Progress Update","manpower":"Manpower","issues_delays":"Issues / Delays","next_day_plan":"Next Day Plan","remarks":"Remarks"})
        st.metric("Entries shown",len(report)); st.dataframe(style_negative(report),use_container_width=True,hide_index=True)
        log_pdf=log_report_cards_pdf(out,projects,"MEC Engineering Works — Log Report")
        st.download_button("Download PDF",log_pdf,"log_report.pdf","application/pdf")

elif page=="WPR":
    st.title("📑 Weekly Progress Report (WPR)")
    cc=st.columns(2)
    with cc[0]: start=st.date_input("Week Start Date",value=date.today()-timedelta(days=date.today().weekday()),key="wpr_start")
    with cc[1]: end=st.date_input("Week End Date",value=date.today(),key="wpr_end")
    logs=make_df(table_data.get("daily_log",[]))
    if end<start: st.error("Week End Date is before Week Start Date.")
    elif logs.empty: st.info("No daily log entries available.")
    else:
        period=logs[(logs.date.astype(str)>=start.isoformat())&(logs.date.astype(str)<=end.isoformat())].copy()
        period=period[period.project_id.astype(str).isin(project_ids)]
        period=period.sort_values(["project_id","date"],ascending=[True,True])
        active=period.project_id.nunique()
        x,y,z=st.columns(3); x.metric("Projects with activity",active); y.metric("Log entries in period",len(period)); z.metric("Reporting Period",f"{start:%d %b %Y} – {end:%d %b %Y}")
        for pid,grp in period.groupby("project_id",sort=True):
            pr=next((r for r in projects if str(r.get("project_id"))==str(pid)),{})
            st.markdown(f"### {pid} — {pr.get('scope_description','')} ")
            st.caption(f"Client: {pr.get('client','')} · PO No.: {pr.get('po_no','')}")
            subset=grp[[c for c in ["date","stage_activity","work_done_progress_update","issues_delays","next_day_plan","manpower","remarks"] if c in grp.columns]].rename(columns={"date":"Date","stage_activity":"Stage / Activity","work_done_progress_update":"Work Done / Progress","issues_delays":"Issues / Delays","next_day_plan":"Next Day Plan","manpower":"Manpower","remarks":"Remarks"})
            st.dataframe(style_negative(subset),use_container_width=True,hide_index=True)
        wpr_title=f"MEC Engineering Works — Weekly Progress Report ({start:%d %b %Y} to {end:%d %b %Y})"
        wpr_pdf=wpr_cards_pdf(period,projects,wpr_title)
        st.download_button("Download PDF",wpr_pdf,"weekly_progress_report.pdf","application/pdf")

elif page=="Projects":
    st.title("📁 Projects Register")
    # Workbook's calculated columns: Total Budget, Actual Cost to Date, Profit,
    # Margin % (profit/order value), and Under/(Over) Budget.
    all_cost_data={}
    for tbl in ["material_summary","consumable_summary","labour_cost_summary","subcontracting","other_expenses"]:
        try: all_cost_data[tbl]=fetch_all(client,tbl)
        except Exception as e: st.warning(f"Could not load {tbl}: {e}"); all_cost_data[tbl]=[]
    actual_by_project={}
    for tbl,rows in all_cost_data.items():
        for row in rows:
            pid=str(row.get("project_id") or "")
            actual_by_project[pid]=actual_by_project.get(pid,0)+n(row.get("amount"))
    computed=[]
    for p in projects:
        pid=str(p.get("project_id") or "")
        budget=sum(n(p.get(k)) for k in ["budget_material","budget_consumables","budget_labour","budget_subcontracting","budget_other_expenses"])
        actual=actual_by_project.get(pid,0)
        order=n(p.get("order_value"))
        profit=order-actual
        computed.append({**p,"total_budget":budget,"actual_cost_to_date":actual,"profit":profit,
                        "margin_percent":(profit/order*100) if order else None,
                        "under_over_budget":budget-actual})
    project_view=make_df(computed)
    if not project_view.empty:
        cols=[c for c in ["project_id","client","scope_description","po_no","number_of_tanks","order_value","start_date","dispatch_date","status","budget_material","budget_consumables","budget_labour","budget_subcontracting","budget_other_expenses","total_budget","actual_cost_to_date","profit","margin_percent","under_over_budget"] if c in project_view.columns]
        rename={"total_budget":"Total Budget (₹)","actual_cost_to_date":"Actual Cost to Project (₹)","profit":"Profit (₹)","margin_percent":"Profit Margin %","under_over_budget":"Under / (Over) Budget (₹)"}
        st.dataframe(style_negative(project_view[cols].rename(columns=rename)),use_container_width=True,hide_index=True)
        st.download_button("Download PDF",dataframe_pdf(project_view[cols].rename(columns=rename),"MEC Engineering Works — Projects Register"),"projects_register.pdf","application/pdf")
        st.caption("Profit = Order Value − Actual Cost. Profit Margin % = Profit ÷ Order Value. Budget variance = Total Budget − Actual Cost.")
    editor_page(client,"Projects — Add / Edit / Delete","projects","project_id",[(f,l,k) for f,l,k,_ in PROJECT_FIELDS],project_ids,projects)

elif page in ["Material Summary","Consumable Summary","Labour Cost Summary","Subcontracting","Other Expenses","Daily Log"]:
    table,pk=TABLES[page]
    editor_page(client,page,table,pk,FIELDS[table],project_ids,projects)

elif page=="Lists":
    st.title("🧰 Lists — dropdown values from Supabase")
    try:
        list_rows=fetch_all(client,"lists")
        lists_df=make_df(list_rows)
        if not lists_df.empty:
            lists_df=lists_df.sort_values(["category_key","sort_order"],kind="stable")
            st.dataframe(style_negative(lists_df),use_container_width=True,hide_index=True)
            st.download_button("Download PDF — Lists",dataframe_pdf(lists_df,"MEC Engineering Works — Dropdown Lists"),"dropdown_lists.pdf","application/pdf")
        else:
            st.info("No list values found. Apply the SQL migration to seed the Lists table.")
        st.subheader("Add a dropdown value")
        category_options=list(WORKBOOK_LISTS.keys())+["project_status","payment_status"]
        category_labels={
            "dropdown_material":"Material Item Types","dropdown_consumable":"Consumable Items",
            "dropdown_labour":"Labour Categories","dropdown_subcontract":"Subcontract Activities",
            "dropdown_other_expense":"Other Expense Categories","dropdown_units":"Units (material / consumables)",
            "dropdown_labour_units":"Labour Units","dropdown_stages":"Work Stages (Daily Log)",
            "project_status":"Project Status","payment_status":"Payment Status"
        }
        selected_category=st.selectbox("List category",category_options,format_func=lambda x:category_labels.get(x,x))
        new_value=st.text_input("New dropdown value")
        if st.button("Add value",type="primary"):
            cleaned=new_value.strip()
            if not cleaned:
                st.error("Enter a dropdown value.")
            elif cleaned.casefold()=="others" and selected_category in ["dropdown_material","dropdown_consumable","dropdown_labour","dropdown_subcontract","dropdown_other_expense"]:
                st.error("'Others' is fixed in these categories and cannot be added/changed.")
            elif any(str(x.get("category_key"))==selected_category and str(x.get("item_value","")).casefold()==cleaned.casefold() for x in list_rows):
                st.error("That value already exists in this category.")
            else:
                try:
                    max_order=max([int(x.get("sort_order") or 0) for x in list_rows if x.get("category_key")==selected_category] or [0])
                    client.table("lists").insert({"category_key":selected_category,"item_value":cleaned,"sort_order":max_order+1,"is_fixed":False}).execute()
                    st.success("Dropdown value added.")
                    st.rerun()
                except Exception as e: st.error(f"Could not add value: {e}")
        st.subheader("Remove a dropdown value")
        removable=[r for r in list_rows if not r.get("is_fixed")]
        if removable:
            rowchoice=st.selectbox("Select value to remove",removable,format_func=lambda r:f"{category_labels.get(r.get('category_key'),r.get('category_key'))} — {r.get('item_value')}")
            if st.button("Remove selected value"):
                try:
                    client.table("lists").delete().eq("id",rowchoice["id"]).execute()
                    st.success("Value removed."); st.rerun()
                except Exception as e: st.error(f"Could not remove value: {e}")
        else:
            st.caption("No removable values. Fixed entries such as 'Others' are protected.")
    except Exception as e:
        st.error(f"Lists table is unavailable: {e}")

elif page=="WPR Calc":
    st.title("⚙️ WPR Calc — helper report")
    st.caption("Calculated helper equivalent. This sheet is not an editable input tab in the workbook.")
    logs=make_df(table_data.get("daily_log",[]))
    cc=st.columns(2)
    with cc[0]: start=st.date_input("Period start",value=date.today()-timedelta(days=date.today().weekday()),key="calc_start")
    with cc[1]: end=st.date_input("Period end",value=date.today(),key="calc_end")
    if not logs.empty and end>=start:
        period=logs[(logs.date.astype(str)>=start.isoformat())&(logs.date.astype(str)<=end.isoformat())]
        stats=[]
        for p in projects:
            pid=str(p.get("project_id")); grp=period[period.project_id.astype(str)==pid]
            stats.append({"Project Slot":len(stats)+1,"Project ID":pid,"Entries in period":len(grp),"Block size (rows)":len(grp)+3 if len(grp) else 0,"Start line":1})
        st.dataframe(style_negative(make_df(stats)),use_container_width=True,hide_index=True)
        st.metric("Report lines used",sum(x["Block size (rows)"] for x in stats))
        stats_df=make_df(stats)
        st.download_button("Download PDF — WPR Calc",dataframe_pdf(stats_df,"MEC Engineering Works — WPR Calc"),"wpr_calc.pdf","application/pdf")
    elif end<start: st.error("End date cannot precede start date.")
    else: st.info("No daily log entries.")
