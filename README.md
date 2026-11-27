# 💧 Seguimiento de Trámites – EP-EMAPA (Web)

Aplicación web para gestionar cortes, reconexiones y solicitudes.  
**Funciona en celular y computadora.** Puedes abrirla desde cualquier lugar.

---

## Opción 1 – Usar en tu red (oficina / casa)

```bash
cd seguimiento_tramites
pip install -r requirements.txt
streamlit run app.py --server.address 0.0.0.0
```

Luego en el celular (misma red WiFi):

1. Averigua la IP de tu PC (ej. `192.168.1.25`)
2. Abre el navegador del celular y escribe:  
   `http://192.168.1.25:8501`

---

## Opción 2 – Link público (recomendado para abrir desde cualquier parte)

La forma más fácil y gratis es **Streamlit Community Cloud**:

1. Crea una cuenta gratis en https://share.streamlit.io
2. Sube la carpeta `seguimiento_tramites` a un repositorio de GitHub
3. En Streamlit Cloud: **New app** → elige el repo → archivo `app.py`
4. Te dan un link permanente tipo:  
   `https://tu-app.streamlit.app`

Ese link lo abres desde el celular, la tablet o cualquier computadora, sin instalar nada.

> La base de datos (`tramites.db`) también debe estar en el repo para que carguen los datos.

---

## Qué puedes hacer desde el celular

| Pantalla | Uso |
|----------|-----|
| **Dashboard** | Ver reportes y gráficos al instante (por mes, tipo, sector, inspector) |
| **Consulta Cuenta** | Escribir un número de cuenta y ver todo su historial |
| **Nuevo Trámite** | Registrar un trabajo nuevo |
| **Carga Masiva** | Pegar muchas cuentas de una sola vez |
| **Marcar Ejecutado** | Cerrar trámites pendientes |
| **Listado** | Filtrar y descargar CSV |

---

## Primera vez (importar el Excel)

```bash
python import_data.py
```

Esto carga los ~4.500 trámites del Excel a la base SQLite.
