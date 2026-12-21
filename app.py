import streamlit as st
import pandas as pd
import numpy as np
from supabase import create_client
import bcrypt
from datetime import date, datetime, timedelta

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
"subcontracting":[("date","Date","date"),("project_id","Project ID","project"),("activity","Activity","dropdown_subcontract"),("party_vendor","Party / Vendor","text"),("wo_invoice_no","WO / Invoice No.","text"),("qty","Qty","number"),("rate","Rate (₹/unit)","number"),("payment_status","Payment Status","select_payment"),("remarks","Remarks","text")],
"other_expenses":[("date","Date","date"),("project_id","Project ID","project"),("category","Category","dropdown_other_expense"),("description","Description","text"),("bill_ref_no","Bill / Ref No.","text"),("amount","Amount (₹)","number"),("remarks","Remarks","text")],
"daily_log":[("date","Date","date"),("project_id","Project ID","project"),("stage_activity","Stage / Activity","dropdown_stages"),("work_done_progress_update","Work Done / Progress Update","textarea"),("overall_progress_percent","Overall Progress % (cumulative)","number"),("manpower","Manpower (nos)","number"),("issues_delays","Issues / Delays","textarea"),("next_day_plan","Next Day Plan","textarea"),("remarks","Remarks","textarea"),("fitter","Fitter","number"),("welder","Welder","number"),("rigger","Rigger","number"),("helper","Helper","number"),("grinder","Grinder","number")],
}
STATUS_OPTIONS=["Not Started","In Progress","On Hold","Dispatched","Completed"]
PAYMENT_OPTIONS=["Paid","Partial","Pending"]
WORKBOOK_LISTS={
"dropdown_material":["Plates","Pipes","Flanges","Fittings & Fasteners","Structural Sections","Others"],
"dropdown_consumable":["Electrodes","Welding Wire","Gas (Argon/CO2)","Discs & Abrasives","Safety & PPE","Others"],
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

def field_widget(field,label,kind,key,project_ids,old=None):
    if kind=="project":
        opts=project_ids or [""]; idx=opts.index(old) if old in opts else 0
        return st.selectbox(label,opts,index=idx,key=key)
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

def table_filter_ui(df, project_ids, include_dates=True, prefix="flt"):
    if df.empty: return df
    cols=st.columns([1.4,1.2,1.2,1.6])
    with cols[0]:
        project_filter=st.selectbox("Project filter",["All projects"]+project_ids,key=prefix+"_project")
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

def amount_for(table, vals):
    # Excel formulas: amount = quantity * rate irrespective of unit.
    if table in ("material_summary","consumable_summary","labour_cost_summary","subcontracting"):
        qty=vals.get("qty"); rate=vals.get("rate")
        if qty is None or rate is None: return None
        return n(qty)*n(rate)
    return n(vals.get("amount"))

def editor_page(client, label, table, pk, fields, project_ids, project_rows):
    st.title("📄 "+label)
    records=fetch_all(client,table)
    df=make_df(records)
    if not df.empty:
        shown=table_filter_ui(df,project_ids,prefix="filter_"+table)
        display=shown.copy()
        if table in ("material_summary","consumable_summary","labour_cost_summary","subcontracting"):
            display["amount"]=display.apply(lambda r: amount_for(table,r.to_dict()),axis=1)
        st.dataframe(display,use_container_width=True,hide_index=True)
        st.download_button("Download filtered CSV",display.to_csv(index=False).encode("utf-8-sig"),file_name=table+"_filtered.csv",mime="text/csv")
    else: st.info("No records in this sheet yet.")
    st.divider()
    add_tab,edit_tab=st.tabs(["➕ Add row","✏️ Edit / Delete row"])
    with add_tab:
        vals={}
        c=st.columns(2)
        for i,(f,l,k) in enumerate(fields):
            with c[i%2]:
                vals[f]=field_widget(f,l,k,"add_"+table+"_"+f,project_ids)
        auto_amount=table in ("material_summary","consumable_summary","labour_cost_summary","subcontracting")
        if auto_amount:
            amt=amount_for(table,vals)
            st.metric("Calculated Amount (Qty × Rate)",money(amt) if amt is not None else "Enter Qty and Rate")
        if st.button("Add record",key="add_submit_"+table,type="primary"):
            try:
                vals={f:clean(vals[f],k) for f,l,k in fields}
                if auto_amount: vals["amount"]=amount_for(table,vals)
                client.table(table).insert(vals).execute()
                st.success("Record added."); st.rerun()
            except Exception as e: st.error(f"Add failed: {e}")
    with edit_tab:
        if df.empty: st.info("There are no records to edit or delete.")
        else:
            ids=df[pk].tolist()
            chosen=st.selectbox("Select record by ID",ids,key="choose_"+table)
            record=next(r for r in records if r.get(pk)==chosen)
            vals={}
            c=st.columns(2)
            for i,(f,l,k) in enumerate(fields):
                with c[i%2]:
                    vals[f]=field_widget(f,l,k,"edit_"+table+"_"+f,project_ids,record.get(f))
            auto_amount=table in ("material_summary","consumable_summary","labour_cost_summary","subcontracting")
            if auto_amount:
                amt=amount_for(table,vals)
                st.metric("Calculated Amount (Qty × Rate)",money(amt) if amt is not None else "Enter Qty and Rate")
            if st.button("Save changes",key="update_submit_"+table,type="primary"):
                try:
                    vals={f:clean(vals[f],k) for f,l,k in fields}
                    if auto_amount: vals["amount"]=amount_for(table,vals)
                    client.table(table).update(vals).eq(pk,chosen).execute()
                    st.success("Updated."); st.rerun()
                except Exception as e: st.error(f"Update failed: {e}")
            confirm=st.checkbox("Confirm permanent deletion",key="confirm_del_"+table)
            if st.button("🗑️ Delete selected record",key="delete_"+table,disabled=not confirm):
                try: client.table(table).delete().eq(pk,chosen).execute(); st.success("Deleted."); st.rerun()
                except Exception as e: st.error(f"Delete failed: {e}")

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
with st.sidebar:
    st.markdown("## 🏭 MEC Engineering Works")
    st.caption(f"Signed in: {user.get('display_name') or user.get('phone')} · {str(user.get('role') or 'staff').title()}")
    sheet_pages=["Dashboard","Master View","Log Report","WPR","Sheet3","Projects","Material Summary","Consumable Summary","Labour Cost Summary","Subcontracting","Other Expenses","Daily Log","Lists","WPR Calc"]
    page=st.radio("Workbook sheets",sheet_pages)
    st.divider()
    if st.button("Log out",use_container_width=True): st.session_state.pop("user",None); st.rerun()

# Pull data once per rerun for report/dashboard views
if page in ["Dashboard","Master View","Log Report","WPR","Sheet3","WPR Calc"]:
    table_data={}
    for label,(table,pk) in TABLES.items():
        try: table_data[table]=fetch_all(client,table)
        except Exception as e: st.warning(f"Could not load {label}: {e}"); table_data[table]=[]

if page=="Dashboard":
    st.title("📊 Dashboard")
    c=st.columns(4)
    project_pick=st.selectbox("Dashboard project filter",["All projects"]+project_ids,key="dashboard_project")
    status_opts=["All statuses"]+sorted({str(r.get("status") or "") for r in projects if r.get("status")})
    status_pick=st.selectbox("Status filter",status_opts,key="dashboard_status")
    pfiltered=[r for r in projects if (project_pick=="All projects" or str(r.get("project_id"))==project_pick) and (status_pick=="All statuses" or r.get("status")==status_pick)]
    pcost,catcost=get_project_costs(table_data)
    order=sum(n(r.get("order_value")) for r in pfiltered)
    actual=sum(pcost.get(str(r.get("project_id")),0) for r in pfiltered)
    c[0].metric("Projects",len(pfiltered)); c[1].metric("Order Value",money(order)); c[2].metric("Actual Cost",money(actual)); c[3].metric("Profit",money(order-actual))
    st.subheader("Portfolio / project rollup")
    rows=[]
    for r in pfiltered:
        pid=str(r.get("project_id")); cost=pcost.get(pid,0); val=n(r.get("order_value"))
        rows.append({"Project ID":pid,"Client":r.get("client"),"Scope":r.get("scope_description"),"Status":r.get("status"),"Order Value (₹)":val,"Actual Cost (₹)":cost,"Profit (₹)":val-cost,"Margin %":(val-cost)/val if val else None})
    roll=make_df(rows)
    st.dataframe(roll,use_container_width=True,hide_index=True)
    if not roll.empty:
        st.subheader("Project-wise cost/profit chart")
        st.bar_chart(roll.set_index("Project ID")[["Actual Cost (₹)","Profit (₹)"]])
    st.subheader("Cost head totals (selected projects)")
    cats=[]
    for table,label in [("material_summary","Material"),("consumable_summary","Consumables"),("labour_cost_summary","Labour"),("subcontracting","Subcontracting"),("other_expenses","Other Expenses")]:
        rs=table_data.get(table,[])
        total=sum(n(x.get("amount")) for x in rs if project_pick=="All projects" or str(x.get("project_id"))==project_pick)
        cats.append({"Cost Head":label,"Actual (₹)":total})
    st.dataframe(make_df(cats),use_container_width=True,hide_index=True)
    st.subheader("Projects sheet")
    st.dataframe(make_df(pfiltered),use_container_width=True,hide_index=True)

elif page=="Master View":
    st.title("📈 Master View")
    pick=st.selectbox("SELECT PROJECT",["ALL PROJECTS"]+project_ids,key="master_project")
    selected=[r for r in projects if pick=="ALL PROJECTS" or str(r.get("project_id"))==pick]
    pcost,catcost=get_project_costs(table_data)
    order=sum(n(r.get("order_value")) for r in selected); actual=sum(pcost.get(str(r.get("project_id")),0) for r in selected)
    tanks=sum(n(r.get("number_of_tanks")) for r in selected)
    m1,m2,m3,m4=st.columns(4); m1.metric("ORDER VALUE",money(order)); m2.metric("ACTUAL PROJECT COST",money(actual)); m3.metric("ACTUAL PROFIT",money(order-actual)); m4.metric("PROFIT MARGIN",f"{(order-actual)/order:.2%}" if order else "—")
    info=selected[0] if len(selected)==1 else {}
    a,b,c,d=st.columns(4); a.metric("Client",info.get("client","All projects")); b.metric("PO No.",info.get("po_no","—")); c.metric("Status",info.get("status","—")); d.metric("No. of tanks",tanks)
    st.subheader("Actual Cost by Head")
    breakdown=[]
    for t,label in [("material_summary","Material"),("consumable_summary","Consumables"),("labour_cost_summary","Labour"),("subcontracting","Subcontracting"),("other_expenses","Other Expenses")]:
        subtotal=sum(n(x.get("amount")) for x in table_data.get(t,[]) if pick=="ALL PROJECTS" or str(x.get("project_id"))==pick)
        budget_key={"Material":"budget_material","Consumables":"budget_consumables","Labour":"budget_labour","Subcontracting":"budget_subcontracting","Other Expenses":"budget_other_expenses"}[label]
        budget=sum(n(r.get(budget_key)) for r in selected)
        breakdown.append({"Cost Head":label,"Budget (₹)":budget,"Actual (₹)":subtotal,"Under/(Over) Budget (₹)":budget-subtotal})
    st.dataframe(make_df(breakdown),use_container_width=True,hide_index=True)
    st.subheader("Detailed project register")
    st.dataframe(make_df(selected),use_container_width=True,hide_index=True)

elif page=="Log Report":
    st.title("📝 Log Report")
    logs=make_df(table_data.get("daily_log",[]))
    if logs.empty: st.info("No Daily Log entries yet.")
    else:
        proj=st.selectbox("SELECT PROJECT",["ALL PROJECTS"]+project_ids,key="logreport_project")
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
        st.metric("Entries shown",len(report)); st.dataframe(report,use_container_width=True,hide_index=True)
        st.download_button("Download Log Report CSV",report.to_csv(index=False).encode("utf-8-sig"),"log_report.csv","text/csv")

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
            st.dataframe(subset,use_container_width=True,hide_index=True)
        st.download_button("Download WPR CSV",period.to_csv(index=False).encode("utf-8-sig"),"weekly_progress_report.csv","text/csv")

elif page=="Sheet3":
    st.title("📋 Sheet3 — Daily Progress Extract")
    st.caption("This sheet in the workbook is a simplified extract of daily progress updates. This view is built from Daily Log records.")
    logs=make_df(table_data.get("daily_log",[]))
    if not logs.empty:
        out=table_filter_ui(logs,project_ids,prefix="sheet3filter")
        show=[c for c in ["date","stage_activity","work_done_progress_update","remarks","project_id"] if c in out.columns]
        out=out[show].rename(columns={"date":"Date","stage_activity":"Stage / Activity","work_done_progress_update":"Work Done / Progress Update","remarks":"Remarks","project_id":"Project ID"})
        st.dataframe(out,use_container_width=True,hide_index=True)
        st.download_button("Download extract CSV",out.to_csv(index=False).encode("utf-8-sig"),"sheet3_extract.csv","text/csv")
    else: st.info("No entries yet.")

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
        st.dataframe(project_view[cols].rename(columns=rename),use_container_width=True,hide_index=True)
        st.download_button("Download project register CSV",project_view[cols].rename(columns=rename).to_csv(index=False).encode("utf-8-sig"),"projects_register.csv","text/csv")
        st.caption("Profit = Order Value − Actual Cost. Profit Margin % = Profit ÷ Order Value. Budget variance = Total Budget − Actual Cost.")
    editor_page(client,"Projects — Add / Edit / Delete","projects","project_id",[(f,l,k) for f,l,k,_ in PROJECT_FIELDS],project_ids,projects)

elif page in ["Material Summary","Consumable Summary","Labour Cost Summary","Subcontracting","Other Expenses","Daily Log"]:
    table,pk=TABLES[page]
    editor_page(client,page,table,pk,FIELDS[table],project_ids,projects)

elif page=="Lists":
    st.title("🧰 Lists — Excel dropdown values")
    list_labels={
      "Material Item Types":"dropdown_material","Consumable Items":"dropdown_consumable",
      "Labour Categories":"dropdown_labour","Subcontract Activities":"dropdown_subcontract",
      "Other Expense Categories":"dropdown_other_expense","Units (material / consumables)":"dropdown_units",
      "Labour Units":"dropdown_labour_units","Work Stages (Daily Log)":"dropdown_stages"
    }
    for label,key in list_labels.items():
        with st.expander(label):
            st.dataframe(pd.DataFrame({"Dropdown Values":WORKBOOK_LISTS[key]}),use_container_width=True,hide_index=True)
    with st.expander("Project Status"):
        st.dataframe(pd.DataFrame({"Dropdown Values":STATUS_OPTIONS}),use_container_width=True,hide_index=True)
    with st.expander("Payment Status"):
        st.dataframe(pd.DataFrame({"Dropdown Values":PAYMENT_OPTIONS}),use_container_width=True,hide_index=True)
    st.caption("These are matched to the Lists sheet's current dropdown entries. They are code-defined constants; editing them requires changing WORKBOOK_LISTS in app.py.")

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
        st.dataframe(make_df(stats),use_container_width=True,hide_index=True)
        st.metric("Report lines used",sum(x["Block size (rows)"] for x in stats))
    elif end<start: st.error("End date cannot precede start date.")
    else: st.info("No daily log entries.")
