import streamlit as st
import pandas as pd
from supabase import create_client
import bcrypt
from datetime import date

st.set_page_config(page_title="MEC Engineering Works | Project Tracker", page_icon="🏭", layout="wide")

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
    ("project_id","Project ID","text",True),("client","Client","text",False),
    ("scope_description","Scope / Description","text",False),("po_no","PO No.","text",False),
    ("number_of_tanks","No. of Tanks","number",False),("order_value","Order Value (₹)","number",False),
    ("start_date","Start Date","date",False),("dispatch_date","Dispatch Date","date",False),
    ("status","Status","select",False),("budget_material","Budget – Material (₹)","number",False),
    ("budget_consumables","Budget – Consumables (₹)","number",False),("budget_labour","Budget – Labour (₹)","number",False),
    ("budget_subcontracting","Budget – Subcontracting (₹)","number",False),("budget_other_expenses","Budget – Other Expenses (₹)","number",False)
]
FIELDS = {
"material_summary":[("date","Date","date"),("project_id","Project ID","project"),("item_type","Item Type","text"),("description","Description","text"),("material_grade","Material Grade","text"),("thickness_mm","Thickness (mm)","number"),("heat_no","Heat No.","text"),("qty","Qty","number"),("unit","Unit","text"),("rate","Rate (₹/unit)","number"),("amount","Amount (₹)","number"),("supplier","Supplier","text"),("invoice_grn_no","Invoice / GRN No.","text"),("remarks","Remarks","text")],
"consumable_summary":[("date","Date","date"),("project_id","Project ID","project"),("item","Item","text"),("description_spec","Description / Spec","text"),("qty","Qty","number"),("unit","Unit","text"),("rate","Rate (₹/unit)","number"),("amount","Amount (₹)","number"),("supplier","Supplier","text"),("bill_no","Bill No.","text"),("remarks","Remarks","text")],
"labour_cost_summary":[("date","Date","date"),("project_id","Project ID","project"),("category","Category","text"),("worker_gang_contractor","Worker / Gang / Contractor","text"),("unit","Unit","text"),("qty","Qty (hrs/days)","number"),("rate","Rate (₹/unit)","number"),("amount","Amount (₹)","number"),("remarks","Remarks","text")],
"subcontracting":[("date","Date","date"),("project_id","Project ID","project"),("activity","Activity","text"),("party_vendor","Party / Vendor","text"),("wo_invoice_no","WO / Invoice No.","text"),("amount","Amount (₹)","number"),("payment_status","Payment Status","select_payment"),("remarks","Remarks","text")],
"other_expenses":[("date","Date","date"),("project_id","Project ID","project"),("category","Category","text"),("description","Description","text"),("bill_ref_no","Bill / Ref No.","text"),("amount","Amount (₹)","number"),("remarks","Remarks","text")],
"daily_log":[("date","Date","date"),("project_id","Project ID","project"),("stage_activity","Stage / Activity","text"),("work_done_progress_update","Work Done / Progress Update","textarea"),("overall_progress_percent","Overall Progress %","number"),("manpower","Manpower (nos)","number"),("issues_delays","Issues / Delays","textarea"),("next_day_plan","Next Day Plan","textarea"),("remarks","Remarks","textarea"),("fitter","Fitter","number"),("welder","Welder","number"),("rigger","Rigger","number"),("helper","Helper","number"),("grinder","Grinder","number")]
}

def db():
    return create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_SECRET_KEY"])

def fetch_all(client, table, limit=5000):
    # Supabase REST has a configured max row limit; pagination handles larger tables.
    rows, start = [], 0
    while start < limit:
        response = client.table(table).select("*").range(start, min(start+999,limit-1)).execute()
        chunk=response.data or []
        rows.extend(chunk)
        if len(chunk)<1000: break
        start+=1000
    return rows

def authenticate(client, phone, password):
    result=client.table("app_users").select("id,phone,password_hash,display_name,role").eq("phone",phone).limit(1).execute()
    if not result.data: return None
    user=result.data[0]
    hashed=user.get("password_hash","")
    try:
        valid=bcrypt.checkpw(password.encode(), hashed.encode())
    except Exception:
        valid=False
    if valid:
        return {k:user.get(k) for k in ("id","phone","display_name","role")}
    return None

def money(v):
    try: return f"₹{float(v):,.2f}"
    except (TypeError,ValueError): return "₹0.00"

def safe_value(v, kind):
    if v is None or v=="": return None
    if kind=="number":
        try: return float(v)
        except (TypeError,ValueError): return None
    if kind=="date": return str(v)
    return v

def project_options(client):
    rows=fetch_all(client,"projects")
    return rows, [r["project_id"] for r in rows if r.get("project_id")]

def render_field(field, label, kind, key, projects):
    if kind=="project":
        return st.selectbox(label, projects, key=key) if projects else st.text_input(label,key=key)
    if kind=="date":
        return st.date_input(label,value=None,key=key)
    if kind=="number":
        return st.number_input(label,value=0.0,step=1.0,key=key)
    if kind=="textarea":
        return st.text_area(label,key=key)
    if kind=="select":
        return st.selectbox(label,["In Progress","Completed","On Hold","Not Started"],key=key)
    if kind=="select_payment":
        return st.selectbox(label,["Unpaid","Partially Paid","Paid","Pending"],key=key)
    return st.text_input(label,key=key)

def logged_in():
    return bool(st.session_state.get("user"))

client=db()
if not logged_in():
    st.title("🏭 MEC Engineering Works")
    st.caption("Company Project Costing & Progress Tracker")
    with st.form("login_form"):
        phone=st.text_input("Phone number",max_chars=10)
        password=st.text_input("Password",type="password")
        submit=st.form_submit_button("Sign in",use_container_width=True)
    if submit:
        if not phone.isdigit() or len(phone)!=10:
            st.error("Enter a valid 10-digit phone number.")
        else:
            try:
                user=authenticate(client,phone,password)
                if user:
                    st.session_state.user=user
                    st.rerun()
                else: st.error("Invalid phone number or password.")
            except Exception as e:
                st.error(f"Login could not be completed: {e}")
                st.info("Check that app_users is accessible to the Supabase secret key and passwords are bcrypt hashes.")
    st.stop()

user=st.session_state.user
with st.sidebar:
    st.markdown("### MEC Engineering Works")
    st.caption(f"Signed in: {user.get('display_name') or user['phone']}")
    st.caption(f"Role: {user.get('role','staff').title()}")
    page=st.radio("Navigation",["Dashboard","Projects","Data Entry","Manage Records","Daily Progress"])
    if st.button("Log out",use_container_width=True):
        st.session_state.pop("user",None)
        st.rerun()

try:
    projects, project_ids=project_options(client)
except Exception as e:
    st.error(f"Unable to load projects: {e}")
    st.stop()

if page=="Dashboard":
    st.title("Company Dashboard")
    all_tables={}
    for label,(table,pk) in TABLES.items():
        try: all_tables[table]=fetch_all(client,table)
        except Exception as e: st.warning(f"Couldn't load {label}: {e}"); all_tables[table]=[]
    proj=pd.DataFrame(projects)
    if proj.empty:
        st.info("No projects found.")
    else:
        def total(table):
            return sum(float(r.get("amount") or 0) for r in all_tables.get(table,[]))
        actual= sum(total(t) for t in ["material_summary","consumable_summary","labour_cost_summary","subcontracting","other_expenses"])
        order_value=sum(float(r.get("order_value") or 0) for r in projects)
        inprogress=sum(1 for r in projects if str(r.get("status","")).lower()=="in progress")
        c1,c2,c3,c4=st.columns(4)
        c1.metric("Projects",len(projects)); c2.metric("In Progress",inprogress)
        c3.metric("Total Order Value",money(order_value)); c4.metric("Cost Entries Total",money(actual))
        st.subheader("Projects Portfolio")
        st.dataframe(proj, use_container_width=True, hide_index=True)
        st.subheader("Actual Cost by Project")
        costs=[]
        for p in projects:
            cost=0
            for table in ["material_summary","consumable_summary","labour_cost_summary","subcontracting","other_expenses"]:
                cost+=sum(float(r.get("amount") or 0) for r in all_tables.get(table,[]) if r.get("project_id")==p["project_id"])
            costs.append({"Project ID":p["project_id"],"Client":p.get("client"),"Scope":p.get("scope_description"),"Order Value":float(p.get("order_value") or 0),"Actual Cost":cost,"Profit (order-cost)":float(p.get("order_value") or 0)-cost})
        cdf=pd.DataFrame(costs)
        st.dataframe(cdf,use_container_width=True,hide_index=True)
        if not cdf.empty: st.bar_chart(cdf.set_index("Project ID")[["Actual Cost","Profit (order-cost)"]])

elif page=="Projects":
    st.title("Projects Register")
    st.dataframe(pd.DataFrame(projects),use_container_width=True,hide_index=True)
    st.subheader("Add Project")
    with st.form("add_project"):
        values={}
        cols=st.columns(2)
        for i,(field,label,kind,pk) in enumerate(PROJECT_FIELDS):
            with cols[i%2]:
                values[field]=render_field(field,label,kind,"newp_"+field,project_ids)
        submit=st.form_submit_button("Create project")
    if submit:
        if not values.get("project_id"): st.error("Project ID is required.")
        else:
            try:
                values={k:safe_value(v, "number" if k in ["number_of_tanks","order_value","budget_material","budget_consumables","budget_labour","budget_subcontracting","budget_other_expenses"] else "date" if k in ["start_date","dispatch_date"] else "text") for k,v in values.items()}
                client.table("projects").insert(values).execute()
                st.success("Project created."); st.rerun()
            except Exception as e: st.error(f"Create failed: {e}")

elif page=="Data Entry":
    st.title("Add Cost / Progress Entry")
    selected=st.selectbox("Select data sheet",list(FIELDS.keys()),format_func=lambda x: next(label for label,(table,pk) in TABLES.items() if table==x))
    fields=FIELDS[selected]
    with st.form("entry_form"):
        values={}
        cols=st.columns(2)
        for i,(field,label,kind) in enumerate(fields):
            with cols[i%2]:
                values[field]=render_field(field,label,kind,"entry_"+selected+"_"+field,project_ids)
        submit=st.form_submit_button("Save entry",use_container_width=True)
    if submit:
        if not values.get("project_id"): st.error("Select a project.")
        else:
            try:
                for field,label,kind in fields:
                    values[field]=safe_value(values[field],kind)
                # Amount formulas are mirrored in app for entry sheets where amount is quantity x rate.
                if selected=="material_summary" and values.get("amount") is None and values.get("qty") is not None and values.get("rate") is not None: values["amount"]=values["qty"]*values["rate"]
                if selected in ["consumable_summary","labour_cost_summary"] and values.get("amount") is None and values.get("qty") is not None and values.get("rate") is not None: values["amount"]=values["qty"]*values["rate"]
                client.table(selected).insert(values).execute()
                st.success("Entry saved."); st.rerun()
            except Exception as e: st.error(f"Save failed: {e}")

elif page=="Manage Records":
    st.title("Manage Records (Update / Delete)")
    table_label=st.selectbox("Choose table",list(TABLES.keys()))
    table,pk=TABLES[table_label]
    rows=fetch_all(client,table)
    df=pd.DataFrame(rows)
    if df.empty: st.info("No records found.")
    else:
        st.dataframe(df,use_container_width=True,hide_index=True)
        identifiers=df[pk].tolist()
        selected_id=st.selectbox("Choose record ID to edit/delete",identifiers)
        record=next(r for r in rows if r.get(pk)==selected_id)
        st.subheader("Update selected record")
        if table=="projects":
            fields=[(f,l,k) for f,l,k,_ in PROJECT_FIELDS if f!=pk]
        else: fields=FIELDS[table]
        with st.form("edit_form"):
            updated={}
            cols=st.columns(2)
            for i,(field,label,kind) in enumerate(fields):
                with cols[i%2]:
                    old=record.get(field)
                    if kind=="project":
                        updated[field]=st.selectbox(label,project_ids,index=project_ids.index(old) if old in project_ids else 0,key="edit_"+field)
                    elif kind=="date":
                        try: default=date.fromisoformat(str(old)[:10]) if old else None
                        except: default=None
                        updated[field]=st.date_input(label,value=default,key="edit_"+field)
                    elif kind=="number":
                        try: num=float(old or 0)
                        except: num=0.0
                        updated[field]=st.number_input(label,value=num,key="edit_"+field)
                    elif kind=="textarea": updated[field]=st.text_area(label,value=str(old or ""),key="edit_"+field)
                    elif kind=="select": updated[field]=st.selectbox(label,["In Progress","Completed","On Hold","Not Started"],index=["In Progress","Completed","On Hold","Not Started"].index(old) if old in ["In Progress","Completed","On Hold","Not Started"] else 0,key="edit_"+field)
                    elif kind=="select_payment": updated[field]=st.selectbox(label,["Unpaid","Partially Paid","Paid","Pending"],index=["Unpaid","Partially Paid","Paid","Pending"].index(old) if old in ["Unpaid","Partially Paid","Paid","Pending"] else 0,key="edit_"+field)
                    else: updated[field]=st.text_input(label,value=str(old or ""),key="edit_"+field)
            submit=st.form_submit_button("Update record")
        if submit:
            try:
                for field,label,kind in fields: updated[field]=safe_value(updated[field],kind)
                if table=="projects":
                    for field,label,kind,pkflag in PROJECT_FIELDS:
                        if field in updated: updated[field]=safe_value(updated[field],"number" if kind=="number" else "date" if kind=="date" else "text")
                client.table(table).update(updated).eq(pk,selected_id).execute()
                st.success("Record updated."); st.rerun()
            except Exception as e: st.error(f"Update failed: {e}")
        st.divider()
        confirm=st.checkbox("I understand this permanently deletes the selected record.")
        if st.button("Delete selected record",type="primary",disabled=not confirm):
            try:
                client.table(table).delete().eq(pk,selected_id).execute()
                st.success("Record deleted."); st.rerun()
            except Exception as e: st.error(f"Delete failed: {e}")

elif page=="Daily Progress":
    st.title("Daily Progress Log")
    rows=fetch_all(client,"daily_log")
    df=pd.DataFrame(rows)
    if not df.empty:
        if "date" in df.columns: df=df.sort_values("date",ascending=False,na_position="last")
        selected=st.selectbox("Filter by project",["All projects"]+project_ids)
        if selected!="All projects": df=df[df["project_id"]==selected]
        st.dataframe(df,use_container_width=True,hide_index=True)
        if "date" in df.columns and "overall_progress_percent" in df.columns:
            trend=df.dropna(subset=["date","overall_progress_percent"])
            if not trend.empty:
                st.subheader("Progress trend")
                st.line_chart(trend.set_index("date")["overall_progress_percent"])
    else: st.info("No daily log entries yet.")
