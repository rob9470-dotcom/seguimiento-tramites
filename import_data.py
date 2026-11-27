"""
Importa los datos del Excel original a una base SQLite limpia.
"""
import sqlite3
import pandas as pd
from pathlib import Path
from datetime import datetime
import openpyxl
import re

EXCEL_PATH = Path("/home/workdir/attachments/SEGUIMIENTO TRAMITES 2026 N(Recuperado automáticamente)(Recuperado automáticamente).xlsx")
DB_PATH = Path(__file__).parent / "tramites.db"

def clean_str(val):
    if val is None:
        return None
    s = str(val).strip()
    return s if s and s.lower() not in ("none", "nan", "") else None

def parse_date(val):
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.date().isoformat()
    s = str(val).strip()
    if not s or s.lower() in ("none", "nan", ""):
        return None
    # formatos comunes
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(s[:19], fmt).date().isoformat()
        except ValueError:
            continue
    return None

def get_mes_semana(fecha_str):
    """Devuelve MES y SEMANA a partir de una fecha ISO."""
    if not fecha_str:
        return None, None
    try:
        d = datetime.fromisoformat(fecha_str)
        meses = ["ENERO", "FEBRERO", "MARZO", "ABRIL", "MAYO", "JUNIO",
                 "JULIO", "AGOSTO", "SEPTIEMBRE", "OCTUBRE", "NOVIEMBRE", "DICIEMBRE"]
        mes = meses[d.month - 1]
        # Semana del mes (aprox)
        semana = f"S{(d.day - 1) // 7 + 1}"
        return mes, semana
    except Exception:
        return None, None

def create_db():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("DROP TABLE IF EXISTS tramites")
    cur.execute("""
        CREATE TABLE tramites (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            mes TEXT,
            semana TEXT,
            cuenta TEXT NOT NULL,
            tipo TEXT,
            sector TEXT,
            referencia TEXT,
            asignado_a TEXT,
            fecha_asignacion TEXT,
            fecha_ejecucion TEXT,
            estado TEXT DEFAULT 'EN TRAMITE',
            observaciones TEXT,
            valor REAL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cur.execute("CREATE INDEX idx_cuenta ON tramites(cuenta)")
    cur.execute("CREATE INDEX idx_fecha_asig ON tramites(fecha_asignacion)")
    cur.execute("CREATE INDEX idx_estado ON tramites(estado)")
    cur.execute("CREATE INDEX idx_tipo ON tramites(tipo)")
    cur.execute("CREATE INDEX idx_asignado ON tramites(asignado_a)")
    conn.commit()
    return conn

def import_from_excel():
    print("Leyendo Excel...")
    wb = openpyxl.load_workbook(EXCEL_PATH, data_only=True)
    ws = wb["SEGUIMIENTO  TRAMITES"]

    conn = create_db()
    cur = conn.cursor()

    rows_to_insert = []
    for row in ws.iter_rows(min_row=12, max_row=ws.max_row, values_only=True):
        cuenta = clean_str(row[2])
        if not cuenta:
            continue
        # limpiar cuenta (quitar espacios, R al final, etc. pero conservar lo que tenga)
        cuenta = re.sub(r"\s+", "", cuenta)

        tipo = clean_str(row[3])
        if tipo:
            tipo = tipo.upper().strip()
            # normalizar
            if "RECONEX" in tipo:
                tipo = "RECONEXION"
            elif tipo.startswith("CORTE"):
                tipo = "CORTE"
            elif "TAPONAMIENTO" in tipo:
                tipo = "TAPONAMIENTO DEFINITIVO"
            elif "SOLICITUD" in tipo:
                tipo = "SOLICITUD DE TRABAJO"
            elif "REHABILIT" in tipo:
                tipo = "REHABILITACION DE SERVICIO"
            elif "TRAMITE" in tipo:
                tipo = "TRAMITE DE SISTEMA"

        sector = clean_str(row[4])
        if sector:
            sector = sector.upper().strip()

        referencia = clean_str(row[5])
        asignado = clean_str(row[6])
        if asignado:
            asignado = asignado.upper().strip()

        f_asig = parse_date(row[7])
        f_ejec = parse_date(row[8])
        estado = clean_str(row[9])
        if estado:
            estado = estado.upper().strip()
            if "EJECUT" in estado:
                estado = "EJECUTADO"
            elif "PEND" in estado:
                estado = "PENDIENTE"
            else:
                estado = "EN TRAMITE"
        else:
            estado = "EJECUTADO" if f_ejec else "EN TRAMITE"

        obs = clean_str(row[10])
        valor = None
        try:
            if row[11] is not None:
                valor = float(row[11])
        except (ValueError, TypeError):
            pass

        mes = clean_str(row[0])
        semana = clean_str(row[1])
        if not mes and f_asig:
            mes, semana = get_mes_semana(f_asig)

        rows_to_insert.append((
            mes, semana, cuenta, tipo, sector, referencia, asignado,
            f_asig, f_ejec, estado, obs, valor
        ))

    print(f"Insertando {len(rows_to_insert)} registros...")
    cur.executemany("""
        INSERT INTO tramites (
            mes, semana, cuenta, tipo, sector, referencia, asignado_a,
            fecha_asignacion, fecha_ejecucion, estado, observaciones, valor
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
    """, rows_to_insert)
    conn.commit()
    conn.close()
    print(f"Base de datos creada en: {DB_PATH}")
    print(f"Total importado: {len(rows_to_insert)}")

if __name__ == "__main__":
    import_from_excel()
