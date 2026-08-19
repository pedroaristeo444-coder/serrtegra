import streamlit as st
import psycopg2
import pandas as pd
import io
import requests
from PIL import Image
from datetime import datetime

# --- 1. CONFIGURACIÓN DE LA PÁGINA ---
st.set_page_config(
    page_title="Sertegra - Inventario Industrial",
    page_icon="🗜️",
    layout="wide"
)

st.markdown("""
    <style>
    .main-title { font-size: 32px; font-weight: bold; color: #0052cc; margin-bottom: 20px; }
    </style>
""", unsafe_allow_html=True)

# --- 2. CONFIGURACIÓN DE BASE DE DATOS ---
URL_BASE_DATOS = "postgresql://postgres.bzhjjbfkrirukiytvero:AQUI_TU_CONTRASEÑA@aws-0-us-west-2.pooler.supabase.com:6543/postgres"

def conectar_db():
    return psycopg2.connect(URL_BASE_DATOS)

# Inicialización automática de tablas basada en la versión Tkinter[cite: 1]
def inicializar_base_datos():
    try:
        conexion = conectar_db()
        cursor = conexion.cursor()
        # Tabla principal
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS componentes (
                id SERIAL PRIMARY KEY, tipo TEXT NOT NULL, valor TEXT NOT NULL, 
                especificacion TEXT, cantidad INTEGER NOT NULL, categoria TEXT DEFAULT 'Sin Categoría',
                ubicacion TEXT DEFAULT '', imagen BYTEA, precio NUMERIC(10,2) DEFAULT 0.0, 
                precio_venta NUMERIC(10,2) DEFAULT 0.0, ultima_modificacion TEXT DEFAULT '', 
                imagen_url TEXT DEFAULT '', empaquetado TEXT DEFAULT '', 
                descripcion_complementaria TEXT DEFAULT '', valores_tecnicos TEXT DEFAULT ''
            )
        """)
        # Tabla de historial[cite: 1]
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS historial (
                id SERIAL PRIMARY KEY, componente_id INTEGER, tipo TEXT, 
                cantidad INTEGER, cliente TEXT, cobrado TEXT, fecha TEXT, notas TEXT DEFAULT ''
            )
        """)
        # Tabla de usuarios
        cursor.execute("CREATE TABLE IF NOT EXISTS usuarios (id SERIAL PRIMARY KEY, usuario TEXT UNIQUE NOT NULL, password TEXT NOT NULL, rol TEXT NOT NULL)")
        cursor.execute("SELECT COUNT(*) FROM usuarios")
        if cursor.fetchone()[0] == 0: 
            cursor.execute("INSERT INTO usuarios (usuario, password, rol) VALUES ('admin', 'admin123', 'admin')")
        
        conexion.commit()
        conexion.close()
    except Exception as e:
        st.error(f"Error inicializando base de datos: {e}")

inicializar_base_datos()

# --- 3. LISTAS Y FILTROS COMUNES ---
categorias_comunes = ["🗜️ Neumática y Mecánica", "🦾 Electromecánica y Control", "🛠️ Herramientas y Otros", "🔌 Conectores y Cables", "🔋 Energía y Fuentes", "⚙️ Componentes Pasivos", "⚡ Componentes Activos"]
tipos_comunes = ["CIRCUITO INTEGRADO", "TRANSISTOR", "DIODO", "CAPACITOR", "RESISTENCIA", "VALVULA SOLONOIDE", "ELECTROVALVULA", "CILINDRO/PISTON", "MOTOR", "SERVOMOTOR", "SENSOR", "FOTOCELDA", "BOTON", "DISPLAY", "Otro"]

@st.cache_data(ttl=60)
def obtener_filtros_dinamicos():
    try:
        conexion = conectar_db()
        cursor = conexion.cursor()
        cursor.execute("SELECT DISTINCT tipo FROM componentes WHERE tipo IS NOT NULL AND tipo != ''")
        tipos_db = [fila[0] for fila in cursor.fetchall() if fila[0]]
        cursor.execute("SELECT DISTINCT empaquetado FROM componentes WHERE empaquetado IS NOT NULL AND empaquetado != ''")
        emp_db = [fila[0] for fila in cursor.fetchall() if fila[0]]
        conexion.close()
        return sorted(list(set(tipos_comunes + tipos_db))), sorted(list(set(emp_db)))
    except:
        return tipos_comunes, []

lista_tipos, lista_empaquetados = obtener_filtros_dinamicos()

# --- 4. MANEJO DE SESIÓN Y LOGIN ---
if "es_admin" not in st.session_state:
    st.session_state.es_admin = False

def verificar_credenciales(u, p):
    try:
        con = conectar_db()
        cur = con.cursor()
        cur.execute("SELECT rol FROM usuarios WHERE usuario = %s AND password = %s", (u, p))
        res = cur.fetchone()
        con.close()
        return True if res and res[0] == 'admin' else False
    except:
        return False

# --- 5. BARRA LATERAL ---
st.sidebar.title("🔐 Acceso y Filtros")

# Bloqueo estricto de edición[cite: 1]
if not st.session_state.es_admin:
    st.sidebar.warning("👁️ MODO: SOLO LECTURA")
    st.sidebar.subheader("🔒 Panel de Administración")
    usr = st.sidebar.text_input("Usuario:", key="login_usr")
    pwd = st.sidebar.text_input("Contraseña:", type="password", key="login_pwd")
    if st.sidebar.button("🔓 Iniciar Sesión"):
        if verificar_credenciales(usr, pwd):
            st.session_state.es_admin = True
            st.rerun()
        else:
            st.sidebar.error("Usuario o contraseña incorrectos")
else:
    st.sidebar.success("🔓 MODO: EDICIÓN (ADMIN)")
    if st.sidebar.button("🔒 Cerrar Sesión"):
        st.session_state.es_admin = False
        st.rerun()

st.sidebar.markdown("---")
st.sidebar.subheader("🔍 Buscador de Almacén")
entry_buscar = st.sidebar.text_input("Buscar texto (Matrícula, descripción, ubicación...):")
combo_filtro_cat = st.sidebar.selectbox("Macro-Categoría:", ["Todas las Categorías"] + categorias_comunes)
combo_filtro_tipo = st.sidebar.selectbox("Tipo:", ["Todos los Tipos"] + lista_tipos)
combo_filtro_emp = st.sidebar.selectbox("Empaquetado:", ["Todos los Empaquetados"] + lista_empaquetados)

# Calculadora de resistencias
with st.sidebar.expander("🧮 Calculadora de Resistencias"):
    bandas = st.radio("Número de Bandas:", [3, 4, 5, 6], index=1, horizontal=True)
    val_d = {"Negro":0, "Marrón":1, "Rojo":2, "Naranja":3, "Amarillo":4, "Verde":5, "Azul":6, "Violeta":7, "Gris":8, "Blanco":9}
    val_m = {"Negro":1, "Marrón":10, "Rojo":100, "Naranja":1000, "Amarillo":10000, "Verde":100000, "Azul":1000000, "Violeta":10000000, "Gris":100000000, "Blanco":1000000000, "Oro":0.1, "Plata":0.01}
    val_t = {"Marrón":"±1%", "Rojo":"±2%", "Verde":"±0.5%", "Azul":"±0.25%", "Violeta":"±0.1%", "Gris":"±0.05%", "Oro":"±5%", "Plata":"±10%"}
    val_tc = {"Negro":"250ppm/K", "Marrón":"100ppm/K", "Rojo":"50ppm/K", "Naranja":"15ppm/K", "Amarillo":"25ppm/K", "Verde":"20ppm/K", "Azul":"10ppm/K", "Violeta":"5ppm/K", "Gris":"1ppm/K"}
    
    col1_c, col2_c = st.columns(2)
    with col1_c:
        b1 = st.selectbox("1º Dígito:", list(val_d.keys()), index=1)
        b2 = st.selectbox("2º Dígito:", list(val_d.keys()), index=0)
        b3 = st.selectbox("3º Dígito:", list(val_d.keys()), index=0) if bandas in [5, 6] else None
    with col2_c:
        mult = st.selectbox("Multiplicador:", list(val_m.keys()), index=2 if bandas in [3, 4] else 1)
        tol = st.selectbox("Tolerancia:", list(val_t.keys()), index=6) if bandas >= 4 else "±20%"
        tc = st.selectbox("Temp Coeff:", list(val_tc.keys()), index=2) if bandas == 6 else ""

    try:
        if bandas in [3, 4]:
            v = (val_d[b1] * 10 + val_d[b2]) * val_m[mult]
            t_str = val_t[tol] if bandas == 4 else "±20%"
            tc_str = ""
        else:
            v = (val_d[b1] * 100 + val_d[b2] * 10 + val_d[b3]) * val_m[mult]
            t_str = val_t[tol]
            tc_str = val_tc[tc] if bandas == 6 else ""
        r_formatted = f"{v/1000000:g}M" if v >= 1000000 else f"{v/1000:g}k" if v >= 1000 else f"{v:g}"
        st.success(f"**Valor:** {r_formatted}Ω {t_str} {tc_str}".strip())
    except: st.error("Error en el cálculo")

# --- 6. INTERFAZ PRINCIPAL Y TABLA ---
st.markdown('<div class="main-title">🗜️ Sertegra - Inventario Industrial de Planta</div>', unsafe_allow_html=True)

def obtener_imagen_componente(id_p):
    try:
        conexion = conectar_db()
        cursor = conexion.cursor()
        cursor.execute("SELECT imagen, imagen_url FROM componentes WHERE id = %s", (id_p,))
        res = cursor.fetchone()
        conexion.close()
        if res:
            img_b, url_img = res[0], res[1]
            if img_b: return Image.open(io.BytesIO(img_b))
            elif url_img and "http" in url_img:
                response = requests.get(url_img, headers={'User-Agent': 'Mozilla/5.0'}, timeout=4)
                if response.status_code == 200: return Image.open(io.BytesIO(response.content))
        return None
    except: return None

# Carga de datos
try:
    conexion = conectar_db()
    query = "SELECT id, categoria, tipo, valor, empaquetado, valores_tecnicos, descripcion_complementaria, cantidad, ubicacion, precio, precio_venta, ultima_modificacion FROM componentes WHERE 1=1"
    params = []
    if entry_buscar:
        txt_norm = entry_buscar.lower().replace('ω', 'ohm').replace('Ω', 'ohm').replace('µ', 'u').replace('μ', 'u')
        for palabra in txt_norm.split():
            condiciones = [f"REPLACE(REPLACE(REPLACE(LOWER({col}), 'ω', 'ohm'), 'µ', 'u'), 'μ', 'u') LIKE %s" for col in ["tipo", "valor", "empaquetado", "valores_tecnicos", "descripcion_complementaria", "ubicacion"]]
            query += " AND (" + " OR ".join(condiciones) + ")"
            params.extend([f"%{palabra}%"] * 6)
            
    if combo_filtro_cat != "Todas las Categorías": query += " AND categoria = %s"; params.append(combo_filtro_cat)
    if combo_filtro_tipo != "Todos los Tipos": query += " AND tipo = %s"; params.append(combo_filtro_tipo)
    if combo_filtro_emp != "Todos los Empaquetados": query += " AND empaquetado = %s"; params.append(combo_filtro_emp)
        
    query += " ORDER BY NULLIF(ubicacion, '') ASC NULLS LAST, tipo ASC, valor ASC"
    df_componentes = pd.read_sql_query(query, conexion, params=params)
    conexion.close()
except Exception as e: 
    st.error(f"Error cargando datos: {e}")
    df_componentes = pd.DataFrame()

if not df_componentes.empty:
    m1, m2, m3 = st.columns(3)
    m1.metric("Líneas de Artículos", len(df_componentes))
    m2.metric("Total en Almacén", int(df_componentes['cantidad'].sum()))
    m3.metric("Artículos sin Stock", len(df_componentes[df_componentes['cantidad'] == 0]))

col_tabla, col_detalles = st.columns([1.5, 1])

with col_tabla:
    st.subheader("📦 Lista de Ubicaciones y Stock")
    if not df_componentes.empty:
        seleccion_id = st.selectbox(
            "Selecciona un artículo para inspeccionar / gestionar:",
            options=df_componentes['id'].tolist(),
            format_func=lambda x: f"ID {x} - {df_componentes[df_componentes['id']==x]['tipo'].values[0]} {df_componentes[df_componentes['id']==x]['valor'].values[0]} (Stock: {int(df_componentes[df_componentes['id']==x]['cantidad'].values[0])} pzs)"
        )
        st.dataframe(df_componentes[['id', 'categoria', 'tipo', 'valor', 'empaquetado', 'cantidad', 'ubicacion']], use_container_width=True, hide_index=True)
        fila_sel = df_componentes[df_componentes['id'] == seleccion_id].iloc[0]
    else:
        st.info("No se encontraron componentes.")
        seleccion_id = None

# --- 7. PANEL DE DETALLES Y OPERACIONES DE ADMIN ---
with col_detalles:
    if seleccion_id is not None:
        st.subheader(f"🔍 Ficha: {fila_sel['tipo']} {fila_sel['valor']}")
        
        img_preview = obtener_imagen_componente(seleccion_id)
        if img_preview: st.image(img_preview, width=200)
        
        st.markdown(f"""
        * **Categoría:** {fila_sel['categoria']}  
        * **Empaquetado:** {fila_sel['empaquetado']}  
        * **Valores Téc:** {fila_sel['valores_tecnicos']}  
        * **Ubicación:** 📍 **{fila_sel['ubicacion']}**  
        * **Stock:** 📦 **{int(fila_sel['cantidad'])} pzs**  
        * **Última Modificación:** {fila_sel['ultima_modificacion']}
        """)

        # CONTROLES ADMINISTRATIVOS BLOQUEADOS POR SESIÓN[cite: 1]
        if st.session_state.es_admin:
            st.divider()
            tabs = st.tabs(["⚡ Entradas/Salidas", "✏️ Editar", "📜 Bitácora", "🗑️ Eliminar"])
            
            # PESTAÑA 1: Movimientos (Recibir / Vender / Tomar)[cite: 1]
            with tabs[0]:
                mov_tipo = st.radio("Tipo de Movimiento:", ["Salida (Vender/Tomar)", "Entrada (Recibir)"], horizontal=True)
                with st.form("form_movimiento"):
                    mov_cant = st.number_input("Cantidad", min_value=1, step=1)
                    mov_cliente = st.text_input("Cliente / Reporte / Motivo")
                    mov_pago = st.selectbox("Estado del Pago", ["❌ Pendiente", "✅ Pagado/Cobrado", "No aplica"])
                    mov_notas = st.text_input("Notas adicionales")
                    btn_mov = st.form_submit_button("💾 Registrar Movimiento")
                    
                    if btn_mov:
                        stock_actual = int(fila_sel['cantidad'])
                        fecha = datetime.now().strftime("%d/%m/%Y %H:%M")
                        
                        if "Salida" in mov_tipo:
                            if mov_cant > stock_actual:
                                st.error("No hay suficiente stock.")
                            else:
                                n_stock = stock_actual - mov_cant
                                conn = conectar_db(); cur = conn.cursor()
                                cur.execute("UPDATE componentes SET cantidad=%s, ultima_modificacion=%s WHERE id=%s", (n_stock, fecha, seleccion_id))
                                cur.execute("INSERT INTO historial (componente_id, tipo, cantidad, cliente, cobrado, fecha, notas) VALUES (%s, %s, %s, %s, %s, %s, %s)", (seleccion_id, "Salida", mov_cant, mov_cliente, mov_pago, fecha, mov_notas))
                                conn.commit(); conn.close()
                                st.success("Salida registrada."); st.rerun()
                        else:
                            n_stock = stock_actual + mov_cant
                            conn = conectar_db(); cur = conn.cursor()
                            cur.execute("UPDATE componentes SET cantidad=%s, ultima_modificacion=%s WHERE id=%s", (n_stock, fecha, seleccion_id))
                            cur.execute("INSERT INTO historial (componente_id, tipo, cantidad, cliente, cobrado, fecha, notas) VALUES (%s, %s, %s, %s, %s, %s, %s)", (seleccion_id, "Entrada", mov_cant, mov_cliente, mov_pago, fecha, mov_notas))
                            conn.commit(); conn.close()
                            st.success("Entrada registrada."); st.rerun()

            # PESTAÑA 2: Edición del Artículo
            with tabs[1]:
                with st.form("form_editar"):
                    e_cat = st.selectbox("Categoría", categorias_comunes, index=categorias_comunes.index(fila_sel['categoria']) if fila_sel['categoria'] in categorias_comunes else 0)
                    e_ubi = st.text_input("Ubicación", value=str(fila_sel['ubicacion'] or ""))
                    e_pc = st.number_input("Costo ($)", value=float(fila_sel['precio'] or 0.0))
                    e_pv = st.number_input("Venta ($)", value=float(fila_sel['precio_venta'] or 0.0))
                    btn_actualizar = st.form_submit_button("💾 Actualizar Datos")
                    if btn_actualizar:
                        conn = conectar_db(); cur = conn.cursor()
                        cur.execute("UPDATE componentes SET categoria=%s, ubicacion=%s, precio=%s, precio_venta=%s, ultima_modificacion=%s WHERE id=%s", (e_cat, e_ubi, e_pc, e_pv, datetime.now().strftime("%d/%m/%Y %H:%M"), seleccion_id))
                        conn.commit(); conn.close()
                        st.success("Actualizado"); st.rerun()

            # PESTAÑA 3: Bitácora del Artículo[cite: 1]
            with tabs[2]:
                st.write("**Historial de Movimientos**")
                conn = conectar_db()
                df_hist = pd.read_sql_query("SELECT fecha, tipo, cantidad, cliente, cobrado, notas FROM historial WHERE componente_id = %s ORDER BY id DESC", conn, params=(int(seleccion_id),))
                conn.close()
                if not df_hist.empty: st.dataframe(df_hist, hide_index=True)
                else: st.info("Sin movimientos registrados.")

            # PESTAÑA 4: Eliminar[cite: 1]
            with tabs[3]:
                st.warning("⚠️ Esta acción borrará el artículo y su historial.")
                if st.button("🗑️ Eliminar Definitivamente"):
                    conn = conectar_db(); cur = conn.cursor()
                    cur.execute("DELETE FROM historial WHERE componente_id = %s", (seleccion_id,))
                    cur.execute("DELETE FROM componentes WHERE id = %s", (seleccion_id,))
                    conn.commit(); conn.close()
                    st.success("Eliminado"); st.rerun()

# --- 8. GLOBAL ADMIN: CREAR NUEVO Y BITÁCORA GENERAL ---
if st.session_state.es_admin:
    st.markdown("---")
    c_izq, c_der = st.columns(2)
    
    with c_izq:
        with st.expander("➕ Registrar Nuevo Artículo"):
            with st.form("form_nuevo"):
                n_cat = st.selectbox("Categoría", categorias_comunes)
                n_tipo = st.text_input("Tipo (ej. SENSOR)")
                n_valor = st.text_input("Matrícula / Valor")
                n_emp = st.text_input("Empaquetado")
                n_cant = st.number_input("Cantidad Inicial", min_value=0, step=1)
                n_ubi = st.text_input("Ubicación")
                n_url = st.text_input("URL Imagen (Opcional)")
                
                if st.form_submit_button("📝 Registrar"):
                    if n_tipo and n_valor:
                        fecha = datetime.now().strftime("%d/%m/%Y %H:%M")
                        conn = conectar_db(); cur = conn.cursor()
                        cur.execute("INSERT INTO componentes (categoria, tipo, valor, empaquetado, cantidad, ubicacion, imagen_url, ultima_modificacion) VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id", (n_cat, n_tipo, n_valor, n_emp, n_cant, n_ubi, n_url, fecha))
                        nuevo_id = cur.fetchone()[0]
                        cur.execute("INSERT INTO historial (componente_id, tipo, cantidad, cliente, cobrado, fecha, notas) VALUES (%s, %s, %s, %s, %s, %s, %s)", (nuevo_id, "Entrada Inicial", n_cant, "Inventario Inicial", "N/A", fecha, "Alta en sistema"))
                        conn.commit(); conn.close()
                        st.success("Artículo registrado."); st.rerun()
                    else:
                        st.error("Tipo y Matrícula son obligatorios.")
                        
    with c_der:
        with st.expander("📜 Ver Bitácora General (Historial completo)"):
            conn = conectar_db()
            df_hist_gral = pd.read_sql_query("SELECT h.fecha, c.tipo, c.valor, h.tipo as mov, h.cantidad, h.cliente, h.cobrado FROM historial h LEFT JOIN componentes c ON h.componente_id = c.id ORDER BY h.id DESC LIMIT 100", conn)
            conn.close()
            st.dataframe(df_hist_gral, hide_index=True, use_container_width=True)
