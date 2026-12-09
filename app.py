"""
Sistema de Seguimiento de Trámites - EP-EMAPA
Login + roles (admin / invitado) + tema oscuro legible.
"""
import streamlit as st
import sqlite3
import pandas as pd
import plotly.express as px
from datetime import date, datetime, timedelta
from pathlib import Path
import re

st.set_page_config(
    page_title="Seguimiento Trámites | EP-EMAPA",
    page_icon="💧",
    layout="wide",
    initial_sidebar_state="expanded",
)

DB_PATH = Path(__file__).parent / "tramites.db"

# Credenciales
USERS = {
    "RCAMPANA": {"password": "BATTOUCH", "role": "admin"},
    "INVITADO": {"password": "INVITADO", "role": "guest"},
}

# ── Tema oscuro con buen contraste ──
st.markdown("""
<style>
    .stApp { background-color: #0e1117; color: #e6edf3; }
    section[data-testid="stSidebar"] {
        background-color: #161b22;
        border-right: 1px solid #30363d;
    }
    section[data-testid="stSidebar"] * { color: #e6edf3 !important; }
    section[data-testid="stSidebar"] .stRadio label {
        font-size: 1.05rem; padding: 0.45rem 0;
    }
    /* Botones */
    .stButton > button {
        width: 100%; min-height: 2.8rem; font-size: 1.05rem;
        border-radius: 8px; background-color: #238636; color: #ffffff !important;
        border: 1px solid #2ea043; font-weight: 600;
    }
    .stButton > button:hover {
        background-color: #2ea043; color: #ffffff !important;
    }
    /* Inputs y text areas bien visibles */
    .stTextInput input, .stNumberInput input, .stDateInput input,
    .stTextArea textarea, div[data-baseweb="select"] > div {
        background-color: #21262d !important;
        color: #f0f6fc !important;
        border: 1px solid #484f58 !important;
        border-radius: 6px !important;
    }
    .stTextArea textarea {
        min-height: 150px !important;
        font-size: 1rem !important;
        line-height: 1.5 !important;
    }
    /* Labels de formularios */
    label, .stSelectbox label, .stTextInput label, .stTextArea label,
    .stDateInput label, .stNumberInput label, .stMultiSelect label {
        color: #c9d1d9 !important;
        font-weight: 500 !important;
    }
    /* Títulos */
    h1, h2, h3, h4 { color: #f0f6fc !important; }
    p, span, div { color: #c9d1d9; }
    /* Métricas */
    [data-testid="stMetricValue"] { font-size: 1.5rem; color: #58a6ff !important; }
    [data-testid="stMetricLabel"] { color: #8b949e !important; }
    /* Código / resumen */
    code, pre, .stCode {
        background-color: #161b22 !important;
        color: #e6edf3 !important;
        border: 1px solid #30363d;
    }
    /* Dataframes */
    .stDataFrame { border: 1px solid #30363d; }
    /* Expander */
    .streamlit-expanderHeader {
        background-color: #21262d !important;
        color: #f0f6fc !important;
    }
    /* Info / warning boxes */
    .stAlert { color: #e6edf3 !important; }
    /* Placeholder más visible */
    input::placeholder, textarea::placeholder {
        color: #8b949e !important;
        opacity: 1 !important;
    }
</style>
""", unsafe_allow_html=True)

def get_conn():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def query_df(sql, params=None):
    conn = get_conn()
    df = pd.read_sql_query(sql, conn, params=params or [])
    conn.close()
    return df

def execute(sql, params=None):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(sql, params or [])
    conn.commit()
    last_id = cur.lastrowid
    conn.close()
    return last_id

def get_mes_semana(d: date):
    meses = ["ENERO","FEBRERO","MARZO","ABRIL","MAYO","JUNIO",
             "JULIO","AGOSTO","SEPTIEMBRE","OCTUBRE","NOVIEMBRE","DICIEMBRE"]
    return meses[d.month-1], f"S{(d.day-1)//7+1}"

TIPOS = ["CORTE","RECONEXION","TAPONAMIENTO DEFINITIVO","SOLICITUD DE TRABAJO",
         "REHABILITACION DE SERVICIO","TRAMITE DE SISTEMA","NOT","OTRO"]
SECTORES = ["NORTE","CENTRO","SUR"]
ESTADOS = ["EN TRAMITE","PENDIENTE","EJECUTADO"]

def get_asignados():
    df = query_df("SELECT DISTINCT asignado_a FROM tramites WHERE asignado_a IS NOT NULL ORDER BY asignado_a")
    return df["asignado_a"].tolist() if not df.empty else []

def color_estado(val):
    if val == "EJECUTADO": return "background-color:#238636;color:white"
    if val == "EN TRAMITE": return "background-color:#9e6a03;color:white"
    if val == "PENDIENTE": return "background-color:#da3633;color:white"
    return ""

def check_login():
    if "logged_in" not in st.session_state:
        st.session_state.logged_in = False
        st.session_state.role = None
        st.session_state.username = None

    if st.session_state.logged_in:
        return True

    st.markdown("## 💧 Seguimiento de Trámites — EP-EMAPA")
    st.markdown("### Iniciar sesión")
    with st.form("login_form"):
        user = st.text_input("Usuario")
        pwd = st.text_input("Contraseña", type="password")
        ok = st.form_submit_button("Entrar", type="primary")
        if ok:
            u = user.strip().upper()
            if u in USERS and USERS[u]["password"] == pwd:
                st.session_state.logged_in = True
                st.session_state.role = USERS[u]["role"]
                st.session_state.username = u
                st.rerun()
            else:
                st.error("Usuario o contraseña incorrectos")
    st.caption("Usuarios: RCAMPANA (completo) · INVITADO (solo lectura)")
    st.stop()

def generar_pdf_resumen(texto, titulo="Resumen de Trámites"):
    try:
        from fpdf import FPDF
        pdf = FPDF()
        pdf.add_page()
        pdf.set_font("Helvetica", "B", 16)
        pdf.cell(0, 12, titulo, ln=True, align="C")
        pdf.set_font("Helvetica", "", 10)
        pdf.cell(0, 8, f"Generado: {datetime.now().strftime('%d/%m/%Y %H:%M')}", ln=True, align="C")
        pdf.ln(8)
        pdf.set_font("Helvetica", "", 11)
        for line in texto.split("\n"):
            pdf.multi_cell(0, 7, line)
        return bytes(pdf.output())
    except Exception:
        return texto.encode("utf-8")

# ── Dashboard (accesible para todos) ──
def page_dashboard(guest=False):
    st.header("📊 Dashboard")
    if guest:
        st.info("Modo invitado: solo consulta de reportes.")

    with st.expander("📅 Filtros de fecha", expanded=True):
        c1, c2 = st.columns(2)
        with c1:
            fecha_desde = st.date_input("Desde", value=date(2025, 9, 1), key="dash_desde")
        with c2:
            fecha_hasta = st.date_input("Hasta", value=date.today(), key="dash_hasta")
        # Solo admin puede filtrar por inspector y tipo
        if not guest:
            filtro_insp = st.selectbox("Inspector", ["Todos"] + get_asignados(), key="dash_insp")
            filtro_tipo = st.multiselect("Tipo de servicio", TIPOS, default=[], key="dash_tipo")
        else:
            filtro_insp = "Todos"
            filtro_tipo = []

    where = ["fecha_asignacion BETWEEN ? AND ?"]
    params = [fecha_desde.isoformat(), fecha_hasta.isoformat()]
    if filtro_tipo:
        where.append(f"tipo IN ({','.join('?'*len(filtro_tipo))})")
        params.extend(filtro_tipo)
    if filtro_insp != "Todos":
        where.append("asignado_a = ?")
        params.append(filtro_insp)

    df = query_df(f"SELECT * FROM tramites WHERE {' AND '.join(where)} ORDER BY fecha_asignacion DESC", params)
    if df.empty:
        st.warning("No hay registros en el rango seleccionado.")
        return

    total = len(df)
    ejecutados = len(df[df["estado"] == "EJECUTADO"])
    abiertos = len(df[df["estado"].isin(["EN TRAMITE", "PENDIENTE"])])
    pct = (ejecutados / total * 100) if total else 0

    hoy = date.today()
    inicio_semana = hoy - timedelta(days=hoy.weekday())
    df["_f"] = pd.to_datetime(df["fecha_asignacion"], errors="coerce").dt.date
    hoy_df = df[df["_f"] == hoy]
    sem_df = df[df["_f"] >= inicio_semana]

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Total período", f"{total:,}")
    k2.metric("Ejecutados", f"{ejecutados:,}", f"{pct:.0f}%")
    k3.metric("Abiertos", f"{abiertos:,}")
    k4.metric("Hoy", f"{len(hoy_df):,}")

    st.subheader("📌 Resumen del día y de la semana")
    cortes_hoy = len(hoy_df[hoy_df["tipo"] == "CORTE"])
    recon_hoy = len(hoy_df[hoy_df["tipo"] == "RECONEXION"])
    cortes_sem = len(sem_df[sem_df["tipo"] == "CORTE"])
    recon_sem = len(sem_df[sem_df["tipo"] == "RECONEXION"])

    resumen = (
        f"HOY ({hoy.strftime('%d/%m/%Y')})\n"
        f"  - Total tramites: {len(hoy_df)}\n"
        f"  - Cortes: {cortes_hoy}\n"
        f"  - Reconexiones: {recon_hoy}\n"
        f"  - Otros: {len(hoy_df) - cortes_hoy - recon_hoy}\n\n"
        f"ESTA SEMANA (desde {inicio_semana.strftime('%d/%m/%Y')})\n"
        f"  - Total tramites: {len(sem_df)}\n"
        f"  - Cortes: {cortes_sem}\n"
        f"  - Reconexiones: {recon_sem}\n"
        f"  - Otros: {len(sem_df) - cortes_sem - recon_sem}\n\n"
        f"PERIODO SELECCIONADO ({fecha_desde} -> {fecha_hasta})\n"
        f"  - Total: {total}\n"
        f"  - Ejecutados: {ejecutados} ({pct:.1f}%)\n"
        f"  - Abiertos: {abiertos}\n"
    )
    if filtro_insp != "Todos":
        resumen += f"  - Inspector filtrado: {filtro_insp}\n"

    st.code(resumen, language=None)

    if not guest:
        pdf_bytes = generar_pdf_resumen(resumen, "Resumen de Tramites - EP-EMAPA")
        st.download_button(
            "📄 Descargar resumen en PDF",
            data=pdf_bytes,
            file_name=f"resumen_tramites_{hoy.isoformat()}.pdf",
            mime="application/pdf",
            use_container_width=True,
        )

    st.divider()
    st.subheader("Actividades por mes")
    df["mes_ord"] = pd.to_datetime(df["fecha_asignacion"], errors="coerce").dt.to_period("M").astype(str)
    por_mes = df.groupby("mes_ord").size().reset_index(name="cantidad")
    fig = px.bar(por_mes, x="mes_ord", y="cantidad", text="cantidad", color_discrete_sequence=["#58a6ff"])
    fig.update_layout(template="plotly_dark", margin=dict(l=10,r=10,t=30,b=10), height=320,
                      xaxis_title=None, yaxis_title=None, showlegend=False,
                      paper_bgcolor="#0e1117", plot_bgcolor="#0e1117",
                      font_color="#e6edf3")
    st.plotly_chart(fig, use_container_width=True)

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Por tipo")
        por_tipo = df["tipo"].fillna("SIN TIPO").value_counts().reset_index()
        por_tipo.columns = ["tipo", "cantidad"]
        fig = px.pie(por_tipo, names="tipo", values="cantidad", hole=0.4)
        fig.update_layout(template="plotly_dark", margin=dict(l=10,r=10,t=10,b=10), height=340,
                          legend=dict(orientation="h", y=-0.15),
                          paper_bgcolor="#0e1117", plot_bgcolor="#0e1117", font_color="#e6edf3")
        st.plotly_chart(fig, use_container_width=True)
    with c2:
        st.subheader("Por sector")
        por_sec = df["sector"].fillna("SIN SECTOR").value_counts().reset_index()
        por_sec.columns = ["sector", "cantidad"]
        fig = px.bar(por_sec, x="sector", y="cantidad", text="cantidad", color="sector",
                     color_discrete_sequence=px.colors.qualitative.Set2)
        fig.update_layout(template="plotly_dark", margin=dict(l=10,r=10,t=20,b=10), height=340, showlegend=False,
                          paper_bgcolor="#0e1117", plot_bgcolor="#0e1117", font_color="#e6edf3")
        st.plotly_chart(fig, use_container_width=True)

    st.subheader("Top inspectores")
    por_insp = df["asignado_a"].fillna("SIN ASIGNAR").value_counts().head(10).reset_index()
    por_insp.columns = ["inspector", "cantidad"]
    fig = px.bar(por_insp, x="cantidad", y="inspector", orientation="h", text="cantidad",
                 color_discrete_sequence=["#3fb950"])
    fig.update_layout(template="plotly_dark", margin=dict(l=10,r=10,t=20,b=10), height=320,
                      yaxis={"categoryorder": "total ascending"},
                      paper_bgcolor="#0e1117", plot_bgcolor="#0e1117", font_color="#e6edf3")
    st.plotly_chart(fig, use_container_width=True)

    if not guest:
        with st.expander("Ver tabla del período"):
            show = df[["cuenta","tipo","sector","asignado_a","fecha_asignacion","fecha_ejecucion","estado","observaciones"]].copy()
            try:
                st.dataframe(show.style.map(color_estado, subset=["estado"]), use_container_width=True, height=350)
            except Exception:
                st.dataframe(show, use_container_width=True, height=350)


# ── Trámites Abiertos ──
def page_abiertos():
    st.header("📂 Trámites Abiertos")
    st.caption("Solo se marcan como EJECUTADO los que tengan el check ✓ activado.")

    c1, c2, c3 = st.columns(3)
    with c1:
        f_cuenta = st.text_input("Filtrar por cuenta", key="ab_cuenta", placeholder="Escribe número...")
    with c2:
        f_asignado = st.selectbox("Inspector", ["Todos"] + get_asignados(), key="ab_asig")
    with c3:
        f_tipo = st.selectbox("Tipo", ["Todos"] + TIPOS, key="ab_tipo")

    where = ["estado IN ('EN TRAMITE', 'PENDIENTE')"]
    params = []
    if f_cuenta:
        where.append("cuenta LIKE ?")
        params.append(f"%{f_cuenta.strip()}%")
    if f_asignado != "Todos":
        where.append("asignado_a = ?")
        params.append(f_asignado)
    if f_tipo != "Todos":
        where.append("tipo = ?")
        params.append(f_tipo)

    df = query_df(f"""
        SELECT id, cuenta, tipo, sector, asignado_a, fecha_asignacion, estado, observaciones
        FROM tramites WHERE {" AND ".join(where)}
        ORDER BY fecha_asignacion DESC LIMIT 300
    """, params)

    if df.empty:
        st.success("No hay trámites abiertos con esos filtros.")
        return

    st.write(f"**{len(df)}** trámites abiertos")

    # Botones marcar / desmarcar todos (más seguro que un checkbox pegajoso)
    b1, b2, b3 = st.columns(3)
    with b1:
        if st.button("☑ Marcar todos", use_container_width=True):
            st.session_state["ab_force_all"] = True
            st.session_state["ab_force_none"] = False
            # forzar recarga del editor
            st.session_state.pop("editor_abiertos", None)
            st.rerun()
    with b2:
        if st.button("☐ Desmarcar todos", use_container_width=True):
            st.session_state["ab_force_all"] = False
            st.session_state["ab_force_none"] = True
            st.session_state.pop("editor_abiertos", None)
            st.rerun()
    with b3:
        st.caption("Usa los checks de cada fila para elegir solo algunos.")

    force_all = st.session_state.get("ab_force_all", False)
    force_none = st.session_state.get("ab_force_none", False)
    default_sel = True if force_all else False

    df_sel = df.copy()
    df_sel.insert(0, "Seleccionar", default_sel)

    edited = st.data_editor(
        df_sel,
        column_config={
            "Seleccionar": st.column_config.CheckboxColumn("✓", default=False),
            "id": st.column_config.NumberColumn("ID", disabled=True),
            "cuenta": st.column_config.TextColumn("Cuenta", disabled=True),
            "tipo": st.column_config.TextColumn("Tipo", disabled=True),
            "sector": st.column_config.TextColumn("Sector", disabled=True),
            "asignado_a": st.column_config.TextColumn("Inspector", disabled=True),
            "fecha_asignacion": st.column_config.TextColumn("Asignación", disabled=True),
            "estado": st.column_config.TextColumn("Estado", disabled=True),
            "observaciones": st.column_config.TextColumn("Observaciones previas", disabled=True),
        },
        hide_index=True,
        use_container_width=True,
        height=380,
        key="editor_abiertos",
    )

    # SOLO los que quedaron en True en el editor
    seleccionados = edited.loc[edited["Seleccionar"] == True, "id"].astype(int).tolist()
    n = len(seleccionados)

    st.info(f"Se cerrarán **{n}** trámite(s). Los que no tengan ✓ no se modifican.")

    st.divider()
    st.subheader("Finalizar seleccionados")
    st.caption("La observación se guarda solo en los trámites que marques como EJECUTADO.")

    fecha_ejec = st.date_input("Fecha de ejecución", value=date.today(), key="ab_fejec")
    obs_extra = st.text_area(
        "Observación de ejecución (se guarda al finalizar)",
        key="ab_obs",
        height=100,
        placeholder="Ej: Cerrada llave de corte, lectura 1234...",
    )

    if st.button(f"✅ Marcar {n} seleccionado(s) como EJECUTADO", type="primary", disabled=n == 0):
        if n == 0:
            st.warning("No hay filas con el check activado.")
        else:
            cerrados = 0
            for tid in seleccionados:
                row = df[df["id"] == tid].iloc[0]
                val = row["observaciones"]
                if val is None or (isinstance(val, float) and pd.isna(val)):
                    obs_actual = ""
                else:
                    obs_actual = str(val).strip()
                    if obs_actual.lower() in ("none", "nan"):
                        obs_actual = ""
                extra = (obs_extra or "").strip()
                if extra:
                    nueva_obs = (obs_actual + " | " + extra).strip(" |") if obs_actual else extra
                else:
                    nueva_obs = obs_actual or None
                execute("""
                    UPDATE tramites
                    SET fecha_ejecucion=?, estado='EJECUTADO',
                        observaciones=?, updated_at=CURRENT_TIMESTAMP
                    WHERE id=? AND estado IN ('EN TRAMITE', 'PENDIENTE')
                """, (fecha_ejec.isoformat(), nueva_obs, int(tid)))
                cerrados += 1
            # limpiar flags de selección
            st.session_state["ab_force_all"] = False
            st.session_state["ab_force_none"] = False
            st.session_state.pop("editor_abiertos", None)
            st.success(f"✅ {cerrados} trámite(s) marcados como EJECUTADO. El resto no se tocó.")
            st.rerun()

# ── Nuevo Trámite ──
def page_nuevo():
    st.header("➕ Nuevo Trámite")

    cuenta = st.text_input("Cuenta *", placeholder="Ej: 53392", key="n_cuenta")
    if cuenta and len(cuenta.strip()) >= 3:
        prev_preview = query_df(
            "SELECT tipo, estado, fecha_asignacion, asignado_a FROM tramites WHERE cuenta LIKE ? ORDER BY fecha_asignacion DESC LIMIT 5",
            [f"%{cuenta.strip()}%"]
        )
        if not prev_preview.empty:
            st.info(f"Trámites recientes relacionados ({len(prev_preview)}):")
            st.dataframe(prev_preview, use_container_width=True, hide_index=True)

    tipo = st.selectbox("Tipo de servicio *", TIPOS)
    sector = st.selectbox("Sector", [""] + SECTORES)
    referencia = st.text_input("Referencia", placeholder="OT / Zimbra / TE-xxxx")

    asignados = get_asignados()
    asignado_sel = st.selectbox("Asignado a *", [""] + asignados + ["OTRO..."])
    asignado = st.text_input("Nombre del inspector") if asignado_sel == "OTRO..." else asignado_sel

    c1, c2 = st.columns(2)
    with c1:
        fecha_asig = st.date_input("Fecha asignación *", value=date.today())
    with c2:
        fecha_ejec = st.date_input("Fecha ejecución", value=None)

    estado = st.selectbox("Estado", ESTADOS, index=0)
    valor = st.number_input("Valor ($)", min_value=0.0, step=0.01, value=0.0)
    observaciones = st.text_area("Observaciones")

    col_btn1, col_btn2 = st.columns(2)
    with col_btn1:
        guardar = st.button("💾 Guardar trámite", type="primary", use_container_width=True)
    with col_btn2:
        duplicar = st.button("📋 Guardar y duplicar", use_container_width=True)

    if guardar or duplicar:
        if not cuenta or not tipo or not asignado:
            st.error("Cuenta, Tipo y Asignado a son obligatorios.")
            return
        cuenta_clean = re.sub(r"\s+", "", cuenta.strip())
        prev = query_df("SELECT * FROM tramites WHERE cuenta = ? ORDER BY fecha_asignacion DESC", [cuenta_clean])
        if not prev.empty:
            st.warning(f"⚠️ La cuenta **{cuenta_clean}** ya tiene **{len(prev)}** trámite(s).")
            with st.expander("Ver historial", expanded=True):
                st.dataframe(prev[["tipo","asignado_a","fecha_asignacion","fecha_ejecucion","estado","observaciones"]],
                             use_container_width=True)
        if fecha_ejec:
            estado = "EJECUTADO"
        mes, semana = get_mes_semana(fecha_asig)
        execute("""
            INSERT INTO tramites (
                mes, semana, cuenta, tipo, sector, referencia, asignado_a,
                fecha_asignacion, fecha_ejecucion, estado, observaciones, valor
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            mes, semana, cuenta_clean, tipo, sector or None, referencia or None,
            asignado.upper(), fecha_asig.isoformat(),
            fecha_ejec.isoformat() if fecha_ejec else None,
            estado, observaciones or None, valor if valor > 0 else None
        ))
        st.success(f"✅ Cuenta **{cuenta_clean}** guardada ({estado}).")
        if not duplicar:
            st.balloons()

# ── Carga Masiva ──
def page_masiva():
    st.header("📥 Carga Masiva")
    st.markdown("Pega muchas cuentas del mismo tipo para un inspector.")
    st.markdown("---")

    tipo = st.selectbox("Tipo de servicio *", TIPOS, key="m_tipo")
    sector = st.selectbox("Sector (opcional)", [""] + SECTORES, key="m_sector")
    referencia = st.text_input("Referencia común", key="m_ref", placeholder="OT00000xxx / ZIMBRA...")

    asignados = get_asignados()
    asignado_sel = st.selectbox("Asignado a *", [""] + asignados + ["OTRO..."], key="m_asig")
    asignado = st.text_input("Nombre del inspector", key="m_insp") if asignado_sel == "OTRO..." else asignado_sel

    fecha_asig = st.date_input("Fecha de asignación *", value=date.today(), key="m_fasig")

    st.markdown("**Lista de cuentas** (una por línea o separadas por coma)")
    cuentas_txt = st.text_area(
        "Cuentas",
        height=200,
        placeholder="53392\n31332\n10206\n76895\n...",
        key="m_cuentas",
        label_visibility="collapsed",
    )
    observaciones = st.text_area("Observaciones (se aplican a todas)", key="m_obs", height=80)

    if st.button("🚀 Cargar todas las cuentas", type="primary"):
        if not tipo or not asignado or not cuentas_txt.strip():
            st.error("Tipo, Asignado a y la lista de cuentas son obligatorios.")
            return
        raw = re.split(r"[\n,;]+", cuentas_txt)
        cuentas = list(dict.fromkeys([re.sub(r"\s+", "", c.strip()) for c in raw if c.strip()]))
        if not cuentas:
            st.error("No se detectaron cuentas válidas.")
            return
        mes, semana = get_mes_semana(fecha_asig)
        asignado_up = asignado.upper()
        alertas = []
        for cuenta in cuentas:
            if not query_df("SELECT id FROM tramites WHERE cuenta = ?", [cuenta]).empty:
                alertas.append(cuenta)
            execute("""
                INSERT INTO tramites (
                    mes, semana, cuenta, tipo, sector, referencia, asignado_a,
                    fecha_asignacion, fecha_ejecucion, estado, observaciones
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?)
            """, (mes, semana, cuenta, tipo, sector or None, referencia or None,
                  asignado_up, fecha_asig.isoformat(), None, "EN TRAMITE", observaciones or None))
        st.success(f"✅ Se cargaron **{len(cuentas)}** trámites → **{asignado_up}**")
        if alertas:
            with st.expander(f"⚠️ {len(alertas)} cuentas ya existían"):
                st.write(", ".join(alertas))

# ── Consulta ──
def page_consulta():
    st.header("🔍 Consulta por Cuenta")
    cuenta = st.text_input("Número de cuenta", placeholder="Escribe y busca...", key="q_cuenta")
    if not cuenta or len(cuenta.strip()) < 2:
        st.info("Escribe al menos 2 dígitos para buscar.")
        return
    cuenta_q = re.sub(r"\s+", "", cuenta.strip())
    df = query_df("""
        SELECT id, tipo, sector, referencia, asignado_a,
               fecha_asignacion, fecha_ejecucion, estado, observaciones, valor
        FROM tramites WHERE cuenta LIKE ?
        ORDER BY fecha_asignacion DESC, id DESC
    """, [f"%{cuenta_q}%"])
    if df.empty:
        st.warning(f"No hay trámites para **{cuenta_q}**.")
        return
    st.success(f"**{len(df)}** registro(s) encontrados")
    c1, c2, c3 = st.columns(3)
    c1.metric("Total", len(df))
    c2.metric("Ejecutados", len(df[df["estado"] == "EJECUTADO"]))
    c3.metric("Abiertos", len(df[df["estado"].isin(["EN TRAMITE", "PENDIENTE"])]))
    try:
        st.dataframe(df.style.map(color_estado, subset=["estado"]), use_container_width=True, height=320)
    except Exception:
        st.dataframe(df, use_container_width=True, height=320)
    st.subheader("Línea de tiempo")
    for _, r in df.iterrows():
        icon = "✅" if r["estado"] == "EJECUTADO" else ("🔴" if r["estado"] == "PENDIENTE" else "🟡")
        st.markdown(
            f"{icon} **{r['fecha_asignacion']}** — {r['tipo']} ({r['estado']})  \n"
            f"&nbsp;&nbsp;&nbsp;&nbsp;{r['asignado_a'] or 'Sin asignar'}  \n"
            f"&nbsp;&nbsp;&nbsp;&nbsp;_{r['observaciones'] or 'Sin observaciones'}_"
        )

# ── Listado ──
def page_listado():
    st.header("📋 Listado / Filtros")
    c1, c2 = st.columns(2)
    with c1:
        f_desde = st.date_input("Desde", value=date(2025, 9, 1), key="l_desde")
    with c2:
        f_hasta = st.date_input("Hasta", value=date.today(), key="l_hasta")
    f_estado = st.multiselect("Estado", ESTADOS, key="l_est")
    f_tipo = st.multiselect("Tipo", TIPOS, key="l_tipo")
    f_sector = st.multiselect("Sector", SECTORES, key="l_sec")
    f_asig = st.multiselect("Inspector", get_asignados(), key="l_asig")
    where = ["fecha_asignacion BETWEEN ? AND ?"]
    params = [f_desde.isoformat(), f_hasta.isoformat()]
    if f_estado:
        where.append(f"estado IN ({','.join('?'*len(f_estado))})")
        params.extend(f_estado)
    if f_tipo:
        where.append(f"tipo IN ({','.join('?'*len(f_tipo))})")
        params.extend(f_tipo)
    if f_sector:
        where.append(f"sector IN ({','.join('?'*len(f_sector))})")
        params.extend(f_sector)
    if f_asig:
        where.append(f"asignado_a IN ({','.join('?'*len(f_asig))})")
        params.extend(f_asig)
    df = query_df(f"""
        SELECT id, cuenta, tipo, sector, asignado_a,
               fecha_asignacion, fecha_ejecucion, estado, observaciones, valor
        FROM tramites WHERE {" AND ".join(where)}
        ORDER BY fecha_asignacion DESC LIMIT 2000
    """, params)
    st.write(f"**{len(df)}** registros")
    if not df.empty:
        try:
            st.dataframe(df.style.map(color_estado, subset=["estado"]), use_container_width=True, height=420)
        except Exception:
            st.dataframe(df, use_container_width=True, height=420)
        csv = df.to_csv(index=False).encode("utf-8-sig")
        st.download_button("⬇️ Descargar CSV", csv, "tramites.csv", "text/csv")


# ── Respaldo / Restaurar ──
def page_respaldo():
    st.header("💾 Respaldo y restauración")
    st.markdown(
        "Usa esta pantalla para **guardar una copia en tu celular o computadora** "
        "y para **volver a cargar** los datos si Streamlit se reinicia y se pierden."
    )
    st.warning(
        "⚠️ En Streamlit Cloud los datos se pueden borrar al reiniciar la app. "
        "Descarga un respaldo cada vez que ingreses trámites importantes."
    )

    total = query_df("SELECT COUNT(*) as n FROM tramites").iloc[0]["n"]
    abiertos = query_df(
        "SELECT COUNT(*) as n FROM tramites WHERE estado IN ('EN TRAMITE','PENDIENTE')"
    ).iloc[0]["n"]
    k1, k2 = st.columns(2)
    k1.metric("Registros actuales", f"{total:,}")
    k2.metric("Abiertos", f"{abiertos:,}")

    st.divider()
    st.subheader("1️⃣ Descargar respaldo (guardar en tu equipo)")
    st.caption("Se descarga un archivo CSV con TODOS los trámites. Guárdalo en Descargas, Drive o WhatsApp.")

    df_all = query_df("""
        SELECT id, mes, semana, cuenta, tipo, sector, referencia, asignado_a,
               fecha_asignacion, fecha_ejecucion, estado, observaciones, valor,
               created_at, updated_at
        FROM tramites
        ORDER BY id
    """)

    if df_all.empty:
        st.info("No hay datos para respaldar.")
    else:
        csv_bytes = df_all.to_csv(index=False).encode("utf-8-sig")
        nombre = f"respaldo_tramites_{date.today().isoformat()}.csv"
        st.download_button(
            f"⬇️ Descargar respaldo completo ({len(df_all):,} registros)",
            data=csv_bytes,
            file_name=nombre,
            mime="text/csv",
            type="primary",
            use_container_width=True,
        )
        # También Excel si es posible
        try:
            import io
            from openpyxl import Workbook
            buf = io.BytesIO()
            with pd.ExcelWriter(buf, engine="openpyxl") as writer:
                df_all.to_excel(writer, index=False, sheet_name="tramites")
            st.download_button(
                f"⬇️ Descargar respaldo en Excel ({len(df_all):,} registros)",
                data=buf.getvalue(),
                file_name=f"respaldo_tramites_{date.today().isoformat()}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )
        except Exception:
            pass

    st.divider()
    st.subheader("2️⃣ Restaurar desde un archivo")
    st.caption(
        "Sube un CSV o Excel que hayas descargado antes. "
        "Puedes **agregar** solo los que falten o **reemplazar todo**."
    )

    modo = st.radio(
        "Modo de restauración",
        [
            "Agregar solo registros nuevos (recomendado)",
            "Reemplazar TODA la base con el archivo",
        ],
        key="restore_mode",
    )
    archivo = st.file_uploader(
        "Elegir archivo de respaldo (.csv o .xlsx)",
        type=["csv", "xlsx", "xls"],
        key="restore_file",
    )

    if archivo is not None and st.button("🔄 Restaurar ahora", type="primary", use_container_width=True):
        try:
            name = (archivo.name or "").lower()
            if name.endswith(".csv"):
                df_up = pd.read_csv(archivo, dtype=str)
            else:
                df_up = pd.read_excel(archivo, dtype=str)

            # Normalizar nombres de columnas
            colmap = {c: c.strip().lower().replace(" ", "_") for c in df_up.columns}
            df_up = df_up.rename(columns=colmap)

            required = ["cuenta"]
            if "cuenta" not in df_up.columns:
                st.error("El archivo debe tener una columna **cuenta**.")
                return

            # Columnas opcionales
            def col(name, default=None):
                return name if name in df_up.columns else None

            n_ok = 0
            n_skip = 0

            if "Reemplazar" in modo:
                execute("DELETE FROM tramites")
                st.info("Base anterior borrada. Cargando archivo...")

            existing_ids = set()
            if "Agregar" in modo:
                try:
                    existing_ids = set(
                        query_df("SELECT id FROM tramites")["id"].astype(int).tolist()
                    )
                except Exception:
                    existing_ids = set()

            for _, row in df_up.iterrows():
                cuenta = str(row.get("cuenta") or "").strip()
                if not cuenta or cuenta.lower() in ("nan", "none"):
                    continue

                rid = row.get("id")
                try:
                    rid_int = int(float(rid)) if rid is not None and str(rid).strip() not in ("", "nan") else None
                except Exception:
                    rid_int = None

                if "Agregar" in modo and rid_int is not None and rid_int in existing_ids:
                    n_skip += 1
                    continue

                def g(key):
                    v = row.get(key)
                    if v is None or (isinstance(v, float) and pd.isna(v)):
                        return None
                    s = str(v).strip()
                    if s.lower() in ("", "nan", "none"):
                        return None
                    return s

                tipo = g("tipo")
                sector = g("sector")
                referencia = g("referencia")
                asignado = g("asignado_a")
                f_asig = g("fecha_asignacion")
                f_ejec = g("fecha_ejecucion")
                estado = g("estado") or ("EJECUTADO" if f_ejec else "EN TRAMITE")
                obs = g("observaciones")
                mes = g("mes")
                semana = g("semana")
                valor = g("valor")
                try:
                    valor_f = float(valor) if valor else None
                except Exception:
                    valor_f = None

                if not mes and f_asig:
                    try:
                        d = date.fromisoformat(f_asig[:10])
                        mes, semana = get_mes_semana(d)
                    except Exception:
                        pass

                if "Reemplazar" in modo and rid_int is not None:
                    execute("""
                        INSERT INTO tramites (
                            id, mes, semana, cuenta, tipo, sector, referencia, asignado_a,
                            fecha_asignacion, fecha_ejecucion, estado, observaciones, valor
                        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
                    """, (
                        rid_int, mes, semana, cuenta, tipo, sector, referencia, asignado,
                        f_asig, f_ejec, estado, obs, valor_f
                    ))
                else:
                    execute("""
                        INSERT INTO tramites (
                            mes, semana, cuenta, tipo, sector, referencia, asignado_a,
                            fecha_asignacion, fecha_ejecucion, estado, observaciones, valor
                        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
                    """, (
                        mes, semana, cuenta, tipo, sector, referencia, asignado,
                        f_asig, f_ejec, estado, obs, valor_f
                    ))
                n_ok += 1

            st.success(f"✅ Restauración lista: **{n_ok}** registros cargados" + (f", {n_skip} ya existían (omitidos)." if n_skip else "."))
            st.balloons()
            st.rerun()
        except Exception as e:
            st.error(f"No se pudo restaurar el archivo: {e}")


# ── Main ──
def main():
    if not DB_PATH.exists():
        st.error("Base de datos no encontrada.")
        st.stop()

    check_login()

    role = st.session_state.get("role", "admin")
    username = st.session_state.get("username", "")

    st.sidebar.title("💧 Trámites EMAPA")
    st.sidebar.caption(f"Usuario: **{username}**" + (" (solo lectura)" if role == "guest" else ""))

    if st.sidebar.button("Cerrar sesión"):
        st.session_state.logged_in = False
        st.session_state.role = None
        st.session_state.username = None
        st.rerun()

    if role == "guest":
        # Invitado solo ve Dashboard
        menu = "📊 Dashboard"
        st.sidebar.markdown("---")
        st.sidebar.info("Acceso limitado: solo Dashboard")
    else:
        menu = st.sidebar.radio(
            "Menú",
            ["📊 Dashboard", "📂 Trámites Abiertos", "🔍 Consulta Cuenta",
             "➕ Nuevo Trámite", "📥 Carga Masiva", "📋 Listado", "💾 Respaldo"],
            label_visibility="collapsed",
        )

    st.sidebar.divider()
    total = query_df("SELECT COUNT(*) as n FROM tramites").iloc[0]["n"]
    abiertos = query_df("SELECT COUNT(*) as n FROM tramites WHERE estado IN ('EN TRAMITE','PENDIENTE')").iloc[0]["n"]
    st.sidebar.metric("Total", f"{total:,}")
    st.sidebar.metric("Abiertos", f"{abiertos:,}")

    if role != "guest":
        st.sidebar.markdown("---")
        st.sidebar.caption("Respaldo rápido")
        df_side = query_df("""
            SELECT id, mes, semana, cuenta, tipo, sector, referencia, asignado_a,
                   fecha_asignacion, fecha_ejecucion, estado, observaciones, valor
            FROM tramites ORDER BY id
        """)
        if not df_side.empty:
            st.sidebar.download_button(
                "⬇️ Guardar respaldo CSV",
                data=df_side.to_csv(index=False).encode("utf-8-sig"),
                file_name=f"respaldo_tramites_{date.today().isoformat()}.csv",
                mime="text/csv",
                use_container_width=True,
                key="sidebar_backup",
            )

    if menu == "📊 Dashboard":
        page_dashboard(guest=(role == "guest"))
    elif menu == "📂 Trámites Abiertos":
        page_abiertos()
    elif menu == "🔍 Consulta Cuenta":
        page_consulta()
    elif menu == "➕ Nuevo Trámite":
        page_nuevo()
    elif menu == "📥 Carga Masiva":
        page_masiva()
    elif menu == "📋 Listado":
        page_listado()
    elif menu == "💾 Respaldo":
        page_respaldo()

if __name__ == "__main__":
    main()
