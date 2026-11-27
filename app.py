"""
Sistema de Seguimiento de Trámites - EP-EMAPA
Web app optimizada para celular y escritorio.
"""
import streamlit as st
import sqlite3
import pandas as pd
import plotly.express as px
from datetime import date
from pathlib import Path
import re

DB_PATH = Path(__file__).parent / "tramites.db"

# ───────────────────────── Config página ─────────────────────────
st.set_page_config(
    page_title="Seguimiento Trámites | EP-EMAPA",
    page_icon="💧",
    layout="wide",
    initial_sidebar_state="collapsed",   # mejor en celular
)

# CSS para que se vea bien en el celular
st.markdown("""
<style>
    /* Botones más grandes y fáciles de tocar */
    .stButton > button {
        width: 100%;
        min-height: 3rem;
        font-size: 1.05rem;
        border-radius: 10px;
    }
    /* Métricas más legibles */
    [data-testid="stMetricValue"] {
        font-size: 1.6rem;
    }
    /* Espaciado más cómodo en móvil */
    .block-container {
        padding-top: 1rem;
        padding-bottom: 2rem;
    }
    /* Tablas con scroll horizontal en celular */
    .stDataFrame {
        overflow-x: auto;
    }
    /* Sidebar más limpia */
    section[data-testid="stSidebar"] .stRadio label {
        font-size: 1.05rem;
        padding: 0.35rem 0;
    }
</style>
""", unsafe_allow_html=True)

# ───────────────────────── Helpers DB ─────────────────────────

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
    meses = ["ENERO", "FEBRERO", "MARZO", "ABRIL", "MAYO", "JUNIO",
             "JULIO", "AGOSTO", "SEPTIEMBRE", "OCTUBRE", "NOVIEMBRE", "DICIEMBRE"]
    mes = meses[d.month - 1]
    semana = f"S{(d.day - 1) // 7 + 1}"
    return mes, semana

# ───────────────────────── Catálogos ─────────────────────────

TIPOS = [
    "CORTE", "RECONEXION", "TAPONAMIENTO DEFINITIVO",
    "SOLICITUD DE TRABAJO", "REHABILITACION DE SERVICIO",
    "TRAMITE DE SISTEMA", "NOT", "OTRO",
]
SECTORES = ["NORTE", "CENTRO", "SUR"]
ESTADOS = ["EN TRAMITE", "PENDIENTE", "EJECUTADO"]

def get_asignados():
    df = query_df("SELECT DISTINCT asignado_a FROM tramites WHERE asignado_a IS NOT NULL ORDER BY asignado_a")
    return df["asignado_a"].tolist() if not df.empty else []

# ───────────────────────── Dashboard ─────────────────────────

def page_dashboard():
    st.header("📊 Dashboard")

    with st.expander("📅 Filtros de fecha y tipo", expanded=True):
        c1, c2 = st.columns(2)
        with c1:
            fecha_desde = st.date_input("Desde", value=date(2025, 9, 1), key="dash_desde")
        with c2:
            fecha_hasta = st.date_input("Hasta", value=date.today(), key="dash_hasta")
        filtro_tipo = st.multiselect("Tipo de servicio", TIPOS, default=[], key="dash_tipo")

    where = ["fecha_asignacion BETWEEN ? AND ?"]
    params = [fecha_desde.isoformat(), fecha_hasta.isoformat()]
    if filtro_tipo:
        where.append(f"tipo IN ({','.join('?'*len(filtro_tipo))})")
        params.extend(filtro_tipo)

    df = query_df(f"SELECT * FROM tramites WHERE {' AND '.join(where)} ORDER BY fecha_asignacion DESC", params)

    if df.empty:
        st.warning("No hay registros en el rango seleccionado.")
        return

    total = len(df)
    ejecutados = len(df[df["estado"] == "EJECUTADO"])
    abiertos = len(df[df["estado"].isin(["EN TRAMITE", "PENDIENTE"])])
    pct = (ejecutados / total * 100) if total else 0

    # KPIs en fila (se adaptan bien en celular)
    k1, k2, k3 = st.columns(3)
    k1.metric("Total", f"{total:,}")
    k2.metric("Ejecutados", f"{ejecutados:,}", f"{pct:.0f}%")
    k3.metric("Abiertos", f"{abiertos:,}")

    st.divider()

    # Gráfico por mes
    st.subheader("Actividades por mes")
    df["mes_ord"] = pd.to_datetime(df["fecha_asignacion"], errors="coerce").dt.to_period("M").astype(str)
    por_mes = df.groupby("mes_ord").size().reset_index(name="cantidad")
    fig = px.bar(por_mes, x="mes_ord", y="cantidad", text="cantidad",
                 color_discrete_sequence=["#0d6efd"])
    fig.update_layout(margin=dict(l=10, r=10, t=30, b=10), height=320,
                      xaxis_title=None, yaxis_title=None, showlegend=False)
    st.plotly_chart(fig, use_container_width=True)

    # Por tipo
    st.subheader("Por tipo de servicio")
    por_tipo = df["tipo"].fillna("SIN TIPO").value_counts().reset_index()
    por_tipo.columns = ["tipo", "cantidad"]
    fig = px.pie(por_tipo, names="tipo", values="cantidad", hole=0.4)
    fig.update_layout(margin=dict(l=10, r=10, t=10, b=10), height=340,
                      legend=dict(orientation="h", y=-0.15))
    st.plotly_chart(fig, use_container_width=True)

    # Por sector e inspector lado a lado en PC, apilados en celular
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Por sector")
        por_sec = df["sector"].fillna("SIN SECTOR").value_counts().reset_index()
        por_sec.columns = ["sector", "cantidad"]
        fig = px.bar(por_sec, x="sector", y="cantidad", text="cantidad",
                     color="sector", color_discrete_sequence=px.colors.qualitative.Set2)
        fig.update_layout(margin=dict(l=10, r=10, t=20, b=10), height=300, showlegend=False)
        st.plotly_chart(fig, use_container_width=True)

    with c2:
        st.subheader("Top inspectores")
        por_insp = df["asignado_a"].fillna("SIN ASIGNAR").value_counts().head(8).reset_index()
        por_insp.columns = ["inspector", "cantidad"]
        fig = px.bar(por_insp, x="cantidad", y="inspector", orientation="h", text="cantidad",
                     color_discrete_sequence=["#198754"])
        fig.update_layout(margin=dict(l=10, r=10, t=20, b=10), height=300,
                          yaxis={"categoryorder": "total ascending"})
        st.plotly_chart(fig, use_container_width=True)

    with st.expander("Ver tabla de datos del rango"):
        st.dataframe(
            df[["cuenta", "tipo", "sector", "asignado_a", "fecha_asignacion",
                "fecha_ejecucion", "estado", "observaciones"]].head(500),
            use_container_width=True, height=350
        )

# ───────────────────────── Nuevo Trámite ─────────────────────────

def page_nuevo():
    st.header("➕ Nuevo Trámite")

    cuenta = st.text_input("Cuenta *", placeholder="Ej: 53392")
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

    if st.button("💾 Guardar trámite", type="primary"):
        if not cuenta or not tipo or not asignado:
            st.error("Cuenta, Tipo y Asignado a son obligatorios.")
            return

        cuenta = re.sub(r"\s+", "", cuenta.strip())

        # Alerta historial
        prev = query_df("SELECT * FROM tramites WHERE cuenta = ? ORDER BY fecha_asignacion DESC", [cuenta])
        if not prev.empty:
            st.warning(f"⚠️ La cuenta **{cuenta}** ya tiene **{len(prev)}** trámite(s).")
            with st.expander("Ver historial", expanded=True):
                st.dataframe(
                    prev[["tipo", "asignado_a", "fecha_asignacion", "fecha_ejecucion", "estado", "observaciones"]],
                    use_container_width=True
                )
            if not prev[prev["estado"].isin(["EN TRAMITE", "PENDIENTE"])].empty:
                st.error("⛔ Tiene trámites aún abiertos.")

        if fecha_ejec:
            estado = "EJECUTADO"

        mes, semana = get_mes_semana(fecha_asig)
        execute("""
            INSERT INTO tramites (
                mes, semana, cuenta, tipo, sector, referencia, asignado_a,
                fecha_asignacion, fecha_ejecucion, estado, observaciones, valor
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            mes, semana, cuenta, tipo, sector or None, referencia or None,
            asignado.upper(), fecha_asig.isoformat(),
            fecha_ejec.isoformat() if fecha_ejec else None,
            estado, observaciones or None, valor if valor > 0 else None
        ))
        st.success(f"✅ Cuenta **{cuenta}** guardada ({estado}).")
        st.balloons()

# ───────────────────────── Carga Masiva ─────────────────────────

def page_masiva():
    st.header("📥 Carga Masiva")
    st.caption("Ideal para asignar muchas cuentas del mismo tipo a un inspector.")

    tipo = st.selectbox("Tipo de servicio *", TIPOS, key="m_tipo")
    sector = st.selectbox("Sector (opcional)", [""] + SECTORES, key="m_sector")
    referencia = st.text_input("Referencia común", key="m_ref")

    asignados = get_asignados()
    asignado_sel = st.selectbox("Asignado a *", [""] + asignados + ["OTRO..."], key="m_asig")
    asignado = st.text_input("Nombre del inspector", key="m_insp") if asignado_sel == "OTRO..." else asignado_sel

    fecha_asig = st.date_input("Fecha de asignación *", value=date.today(), key="m_fasig")
    cuentas_txt = st.text_area(
        "Cuentas (una por línea o separadas por coma)",
        height=180,
        placeholder="53392\n31332\n10206\n..."
    )
    observaciones = st.text_area("Observaciones (para todas)", key="m_obs")

    if st.button("🚀 Cargar todas", type="primary"):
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
            prev = query_df("SELECT id FROM tramites WHERE cuenta = ?", [cuenta])
            if not prev.empty:
                alertas.append(cuenta)
            execute("""
                INSERT INTO tramites (
                    mes, semana, cuenta, tipo, sector, referencia, asignado_a,
                    fecha_asignacion, fecha_ejecucion, estado, observaciones
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?)
            """, (
                mes, semana, cuenta, tipo, sector or None, referencia or None,
                asignado_up, fecha_asig.isoformat(), None, "EN TRAMITE",
                observaciones or None
            ))

        st.success(f"✅ Se cargaron **{len(cuentas)}** trámites → **{asignado_up}**")
        if alertas:
            with st.expander(f"⚠️ {len(alertas)} cuentas ya existían"):
                st.write(", ".join(alertas))

# ───────────────────────── Marcar Ejecutado ─────────────────────────

def page_actualizar():
    st.header("✅ Marcar como Ejecutado")

    f_cuenta = st.text_input("Filtrar por cuenta", key="act_cuenta")
    f_asignado = st.selectbox("Inspector", ["Todos"] + get_asignados(), key="act_asig")
    f_tipo = st.selectbox("Tipo", ["Todos"] + TIPOS, key="act_tipo")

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
        ORDER BY fecha_asignacion DESC LIMIT 150
    """, params)

    if df.empty:
        st.info("No hay trámites abiertos con esos filtros.")
        return

    st.write(f"**{len(df)}** abiertos")
    st.dataframe(df, use_container_width=True, height=280)

    ids_sel = st.multiselect(
        "Seleccione los IDs a ejecutar",
        options=df["id"].tolist(),
        format_func=lambda x: f"#{x} · {df.loc[df['id']==x,'cuenta'].values[0]} · {df.loc[df['id']==x,'tipo'].values[0]}"
    )
    fecha_ejec = st.date_input("Fecha de ejecución", value=date.today(), key="act_fejec")
    obs_extra = st.text_input("Observación adicional (opcional)")

    if st.button("✅ Marcar como EJECUTADO", type="primary"):
        if not ids_sel:
            st.warning("Seleccione al menos uno.")
            return
        for tid in ids_sel:
            obs_actual = df.loc[df["id"] == tid, "observaciones"].values[0] or ""
            nueva_obs = (obs_actual + " | " + obs_extra).strip(" |") if obs_extra else obs_actual
            execute("""
                UPDATE tramites
                SET fecha_ejecucion=?, estado='EJECUTADO',
                    observaciones=?, updated_at=CURRENT_TIMESTAMP
                WHERE id=?
            """, (fecha_ejec.isoformat(), nueva_obs or None, tid))
        st.success(f"✅ {len(ids_sel)} trámite(s) ejecutados.")
        st.rerun()

# ───────────────────────── Consulta por Cuenta ─────────────────────────

def page_consulta():
    st.header("🔍 Consulta por Cuenta")

    cuenta = st.text_input("Número de cuenta", placeholder="Ej: 53392", key="q_cuenta")
    if not cuenta:
        st.info("Escribe el número de cuenta para ver su historial.")
        return

    cuenta = re.sub(r"\s+", "", cuenta.strip())
    df = query_df("""
        SELECT id, tipo, sector, referencia, asignado_a,
               fecha_asignacion, fecha_ejecucion, estado, observaciones, valor
        FROM tramites WHERE cuenta = ?
        ORDER BY fecha_asignacion DESC, id DESC
    """, [cuenta])

    if df.empty:
        st.warning(f"No hay trámites para la cuenta **{cuenta}**.")
        return

    st.success(f"Cuenta **{cuenta}** · {len(df)} registro(s)")

    c1, c2, c3 = st.columns(3)
    c1.metric("Total", len(df))
    c2.metric("Ejecutados", len(df[df["estado"] == "EJECUTADO"]))
    c3.metric("Abiertos", len(df[df["estado"].isin(["EN TRAMITE", "PENDIENTE"])]))

    st.dataframe(df, use_container_width=True, height=320)

    st.subheader("Línea de tiempo")
    for _, r in df.iterrows():
        icon = "✅" if r["estado"] == "EJECUTADO" else "🔄"
        st.markdown(
            f"{icon} **{r['fecha_asignacion']}** — {r['tipo']} ({r['estado']})  \n"
            f"&nbsp;&nbsp;&nbsp;&nbsp;{r['asignado_a'] or 'Sin asignar'}  \n"
            f"&nbsp;&nbsp;&nbsp;&nbsp;_{r['observaciones'] or 'Sin observaciones'}_"
        )

# ───────────────────────── Listado ─────────────────────────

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
    st.dataframe(df, use_container_width=True, height=420)

    if not df.empty:
        csv = df.to_csv(index=False).encode("utf-8-sig")
        st.download_button("⬇️ Descargar CSV", csv, "tramites.csv", "text/csv")

# ───────────────────────── Main ─────────────────────────

def main():
    if not DB_PATH.exists():
        st.error("Base de datos no encontrada. Ejecuta primero: `python import_data.py`")
        st.stop()

    st.sidebar.title("💧 Trámites EMAPA")
    st.sidebar.caption("Reportes y seguimiento")

    menu = st.sidebar.radio(
        "Menú",
        [
            "📊 Dashboard",
            "🔍 Consulta Cuenta",
            "➕ Nuevo Trámite",
            "📥 Carga Masiva",
            "✅ Marcar Ejecutado",
            "📋 Listado",
        ],
        label_visibility="collapsed",
    )

    st.sidebar.divider()
    total = query_df("SELECT COUNT(*) as n FROM tramites").iloc[0]["n"]
    abiertos = query_df("SELECT COUNT(*) as n FROM tramites WHERE estado IN ('EN TRAMITE','PENDIENTE')").iloc[0]["n"]
    st.sidebar.metric("Total", f"{total:,}")
    st.sidebar.metric("Abiertos", f"{abiertos:,}")

    if menu == "📊 Dashboard":
        page_dashboard()
    elif menu == "🔍 Consulta Cuenta":
        page_consulta()
    elif menu == "➕ Nuevo Trámite":
        page_nuevo()
    elif menu == "📥 Carga Masiva":
        page_masiva()
    elif menu == "✅ Marcar Ejecutado":
        page_actualizar()
    elif menu == "📋 Listado":
        page_listado()

if __name__ == "__main__":
    main()
