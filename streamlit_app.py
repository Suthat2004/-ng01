import io
import json
from datetime import datetime
import urllib.parse
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="NG Part & BOI-CAT Audit System (TO-BE)",
    page_icon="📦",
    layout="wide",
)


def init_boi_master() -> pd.DataFrame:
    """สร้างตารางรหัส BOI-CAT 001-236 และราคาต่อหน่วย (บาท)"""
    rows = []
    for i in range(1, 237):
        code = f"{i:03d}"
        if i <= 60:
            group = "001-060: Optical Glass / Lens"
            price = round(180.0 + ((i * 37) % 470) + ((i * 13) % 100) / 100, 2)
        elif i <= 120:
            group = "061-120: Ground / Polished Parts"
            price = round(320.0 + ((i * 53) % 630) + ((i * 19) % 100) / 100, 2)
        elif i <= 180:
            group = "121-180: Coating & Chemical"
            price = round(120.0 + ((i * 29) % 360) + ((i * 7) % 100) / 100, 2)
        else:
            group = "181-236: Body / Audio / Dashcam Parts"
            price = round(250.0 + ((i * 41) % 950) + ((i * 17) % 100) / 100, 2)
        rows.append(
            {
                "boi_cat": code,
                "group": group,
                "unit_price": price,
            }
        )
    return pd.DataFrame(rows)


def build_baseline_summary() -> pd.DataFrame:
    """ข้อมูลสรุปของเสีย 3 เดือน แยกตามแผนก (อ้างอิงข้อมูลของเสีย CL, Body, AU/AC)"""
    data = [
        {"dept": "CL", "dept_name": "ผลิตเลนส์กล้องถ่ายรูป", "m1": 4689, "m2": 4236, "m3": 4756, "avg_price": 545.86},
        {"dept": "Body", "dept_name": "ผลิตตัวกล้องถ่ายรูป", "m1": 2367, "m2": 2156, "m3": 2653, "avg_price": 797.39},
        {"dept": "AU/AC", "dept_name": "เครื่องเสียง / กล้องติดรถยนต์", "m1": 1246, "m2": 1438, "m3": 1356, "avg_price": 653.22},
    ]
    df = pd.DataFrame(data)
    df["total_qty"] = df["m1"] + df["m2"] + df["m3"]
    df["est_value_thb"] = (df["total_qty"] * df["avg_price"]).round(2)
    return df


def render_qr_card(payload: dict):
    """แสดง QR Code แบบพร้อมสแกนและพิมพ์แปะกล่อง (ไม่ต้องพึ่งแพ็กเกจภายนอก)"""
    encoded = urllib.parse.quote(json.dumps(payload, ensure_ascii=False))
    qr_url = f"https://api.qrserver.com/v1/create-qr-code/?size=220x220&data={encoded}"
    st.image(qr_url, caption=f"QR Code กล่อง: {payload['box_id']}", width=220)


# Initialize State
if "boi_df" not in st.session_state:
    st.session_state.boi_df = init_boi_master()

if "scans" not in st.session_state:
    st.session_state.scans = []

if "serials" not in st.session_state:
    st.session_state.serials = set()

if "boxes" not in st.session_state:
    st.session_state.boxes = {}

if "audits" not in st.session_state:
    st.session_state.audits = []

price_map = st.session_state.boi_df.set_index("boi_cat")["unit_price"].to_dict()
boi_list = st.session_state.boi_df["boi_cat"].tolist()
baseline_df = build_baseline_summary()

# Header
st.title("📦 NG Part & BOI-CAT Audit System (TO-BE)")
st.caption("ระบบลดการคีย์ซ้ำและลดความผิดพลาดในการนับ/บันทึก BOI-CAT รายกล่อง สำหรับแผนก CL, Body และ AU/AC")

df_scans = pd.DataFrame(st.session_state.scans)
scanned_qty = int(df_scans["qty"].sum()) if not df_scans.empty else 0
scanned_val = float(df_scans["total_value"].sum()) if not df_scans.empty else 0.0
dup_blocked = int(st.session_state.get("dup_count", 0))

m1, m2, m3, m4 = st.columns(4)
m1.metric("ยอดสแกนรับเข้า (ชิ้น)", f"{scanned_qty:,}")
m2.metric("มูลค่ารวมที่สแกน (บาท)", f"{scanned_val:,.2f}")
m3.metric("จำนวนกล่องที่สร้าง QR", f"{len(st.session_state.boxes):,}")
m4.metric("จำนวนครั้งที่บล็อกคีย์ซ้ำ", f"{dup_blocked:,}")

t_dash, t_scan, t_box, t_audit, t_export = st.tabs(
    [
        "📊 ภาพรวม 3 แผนก (AS-IS)",
        "1. สแกนรับเข้า (กันคีย์ซ้ำ)",
        "2. จัดกล่อง & สร้าง QR",
        "3. iPad ตรวจนับ (Audit)",
        "4. รายงาน & ส่งออก Excel",
    ]
)

with t_dash:
    st.subheader("ภาพรวมข้อมูลของเสีย 3 เดือน (เดือนที่ 1 – เดือนที่ 3)")
    c_tbl, c_ch = st.columns([1.3, 1])
    with c_tbl:
        st.dataframe(baseline_df, use_container_width=True, hide_index=True)
        st.info(
            f"ยอดรวมทั้ง 3 แผนก: **{baseline_df['total_qty'].sum():,} รายการ** "
            f"| มูลค่าประมาณการ: **{baseline_df['est_value_thb'].sum():,.2f} บาท**"
        )
    with c_ch:
        chart_df = baseline_df.set_index("dept")[["m1", "m2", "m3"]]
        st.bar_chart(chart_df, height=280)

with t_scan:
    st.subheader("สแกนรับ Part NG เข้าฐานข้อมูลกลาง")
    with st.form("form_scan", clear_on_submit=True):
        col1, col2, col3, col4 = st.columns([2.2, 1.3, 1.5, 1])
        serial_in = col1.text_input("Serial / รหัสชิ้นงาน", placeholder="เช่น SN-CL-1001")
        dept_in = col2.selectbox("แผนก", ["CL", "Body", "AU/AC"])
        boi_in = col3.selectbox("รหัส BOI-CAT (001-236)", boi_list)
        qty_in = col4.number_input("จำนวน", min_value=1, value=1, step=1)
        go_scan = st.form_submit_button("บันทึกเข้าฐานข้อมูล", type="primary")

    if go_scan:
        s_id = serial_in.strip()
        if not s_id:
            st.error("กรุณากรอก Serial / รหัสชิ้นงานก่อนบันทึก")
        elif s_id in st.session_state.serials:
            st.session_state["dup_count"] = dup_blocked + 1
            st.warning(f"🚫 ตรวจพบการคีย์/สแกนซ้ำ: รหัส `{s_id}` มีอยู่ในระบบแล้ว ระบบบล็อกไม่ให้ยอดเกิน")
        else:
            u_price = float(price_map[boi_in])
            t_val = round(u_price * int(qty_in), 2)
            st.session_state.serials.add(s_id)
            st.session_state.scans.append(
                {
                    "เวลา": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "Serial": s_id,
                    "แผนก": dept_in,
                    "BOI-CAT": boi_in,
                    "จำนวน": int(qty_in),
                    "ราคาต่อหน่วย": u_price,
                    "total_value": t_val,
                }
            )
            st.success(f"✅ บันทึกสำเร็จ: `{s_id}` ({dept_in} | BOI-CAT {boi_in} | {qty_in} ชิ้น | {t_val:,.2f} บาท)")

    if not df_scans.empty:
        show_df = df_scans.rename(columns={"total_value": "มูลค่ารวม (บาท)"})
        st.dataframe(show_df.iloc[::-1], use_container_width=True, hide_index=True)

with t_box:
    st.subheader("สรุปยอดรายกล่องและสร้าง QR Code แปะหน้ากล่อง")
    if df_scans.empty:
        st.info("กรุณาบันทึกข้อมูล Part NG ในแท็บ '1. สแกนรับเข้า' ก่อนสร้างกล่อง")
    else:
        b1, b2, b3 = st.columns(3)
        box_code = b1.text_input("รหัสกล่อง (Box ID)", value=f"BOX-{len(st.session_state.boxes)+1:03d}")
        b_dept = b2.selectbox("แผนกของกล่อง", ["CL", "Body", "AU/AC"], key="box_dept")
        b_boi = b3.selectbox("รหัส BOI-CAT ของกล่อง", boi_list, key="box_boi")

        matched = df_scans[(df_scans["แผนก"] == b_dept) & (df_scans["BOI-CAT"] == b_boi)]
        sum_qty = int(matched["จำนวน"].sum()) if not matched.empty else 0
        sum_val = float(matched["total_value"].sum()) if not matched.empty else 0.0

        if st.button("ยืนยันปิดกล่องและสร้าง QR Code", type="primary"):
            if sum_qty == 0:
                st.warning("ไม่มียอดสแกนสำหรับแผนกและรหัส BOI-CAT ที่เลือก")
            else:
                payload = {
                    "box_id": box_code.strip(),
                    "dept": b_dept,
                    "boi_cat": b_boi,
                    "total_qty": sum_qty,
                    "total_value": round(sum_val, 2),
                    "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                }
                st.session_state.boxes[payload["box_id"]] = payload
                st.success(f"สร้าง QR Code สำหรับกล่อง `{payload['box_id']}` เรียบร้อยแล้ว")

        if st.session_state.boxes:
            sel_box = st.selectbox("เลือกกล่องเพื่อดู QR Code", list(st.session_state.boxes.keys()))
            p = st.session_state.boxes[sel_box]
            left_q, right_q = st.columns([1, 2])
            with left_q:
                render_qr_card(p)
            with right_q:
                st.json(p)

with t_audit:
    st.subheader("จำลองการตรวจนับหน้ากล่องผ่าน iPad (Audit Verification)")
    if not st.session_state.boxes:
        st.info("ยังไม่มีกล่องที่สร้าง QR Code สำหรับตรวจนับ")
    else:
        box_keys = list(st.session_state.boxes.keys())
        a_box = st.selectbox("เลือก Box ID (จาก QR Code)", box_keys)
        p_info = st.session_state.boxes[a_box]
        sys_q = int(p_info["total_qty"])

        c_a1, c_a2 = st.columns(2)
        c_a1.metric("ยอดในระบบ / QR Code (ชิ้น)", f"{sys_q:,}")
        actual_q = c_a2.number_input("ยอดที่ตรวจนับจริงหน้ากล่อง (ชิ้น)", min_value=0, value=sys_q, step=1)

        if st.button("บันทึกผลการตรวจนับ (Audit)", type="primary"):
            diff = int(actual_q) - sys_q
            status = "PASS" if diff == 0 else "MISMATCH"
            st.session_state.audits.append(
                {
                    "เวลาตรวจ": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "Box ID": a_box,
                    "แผนก": p_info["dept"],
                    "BOI-CAT": p_info["boi_cat"],
                    "ยอดระบบ": sys_q,
                    "ยอดนับจริง": int(actual_q),
                    "ผลต่าง": diff,
                    "สถานะ": status,
                }
            )
            if status == "PASS":
                st.success(f"✅ PASS: กล่อง `{a_box}` ยอดตรงกัน ({sys_q} ชิ้น) พร้อมส่งทำลาย")
            else:
                st.error(f"❌ MISMATCH: กล่อง `{a_box}` ยอดไม่ตรงกัน (ผลต่าง {diff:+d} ชิ้น) ต้องตรวจสอบซ้ำ")

        if st.session_state.audits:
            st.dataframe(pd.DataFrame(st.session_state.audits), use_container_width=True, hide_index=True)

with t_export:
    st.subheader("สรุปรายงานส่ง Audit / ทำลาย และดาวน์โหลดไฟล์ Excel")
    if df_scans.empty:
        st.info("ยังไม่มีข้อมูลการสแกนสำหรับสร้างรายงาน")
    else:
        rep_df = (
            df_scans.groupby(["แผนก", "BOI-CAT"], as_index=False)
            .agg(
                จำนวนรายการ=("Serial", "count"),
                ยอดรวมชิ้น=("จำนวน", "sum"),
                ราคาต่อหน่วย=("ราคาต่อหน่วย", "first"),
                มูลค่ารวมบาท=("total_value", "sum"),
            )
            .sort_values(["แผนก", "BOI-CAT"])
        )
        st.dataframe(rep_df, use_container_width=True, hide_index=True)

        out = io.BytesIO()
        with pd.ExcelWriter(out, engine="openpyxl") as writer:
            rep_df.to_excel(writer, sheet_name="Summary_BOI_CAT", index=False)
            df_scans.to_excel(writer, sheet_name="Scan_Detail", index=False)
            if st.session_state.audits:
                pd.DataFrame(st.session_state.audits).to_excel(writer, sheet_name="Audit_Log", index=False)
        out.seek(0)

        st.download_button(
            "ดาวน์โหลดรายงาน Excel (.xlsx)",
            data=out,
            file_name="TO_BE_NG_Scrap_Audit_Report.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
