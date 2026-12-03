import datetime
from zoneinfo import ZoneInfo

import matplotlib.pyplot as plt
import requests
import streamlit as st


def guardar_respuesta(fila: dict) -> tuple[bool, str]:
    """Envía una respuesta a la hoja de Google Sheets.

    Usa la URL de la aplicación web de Apps Script guardada en los
    "Secrets" de Streamlit con el nombre SHEETS_WEBHOOK_URL. Si todavía
    no está configurada, la app sigue funcionando y solo avisa que no se guardó.
    Devuelve (se_guardó, motivo_si_falló).
    """
    try:
        url = str(st.secrets["SHEETS_WEBHOOK_URL"]).strip()
    except Exception:
        return False, "Falta SHEETS_WEBHOOK_URL en los Secrets de Streamlit."
    if not url.startswith("https://script.google.com/macros/s/") or not url.endswith("/exec"):
        return False, "La URL en Secrets no es la de la aplicación web (debe empezar con https://script.google.com/macros/s/ y terminar en /exec)."
    try:
        r = requests.post(url, json=fila, timeout=20)
    except requests.RequestException as e:
        return False, f"No hubo conexión con Google ({type(e).__name__})."
    texto = r.text.strip()
    if r.ok and texto.lower() == "ok":
        return True, ""
    if "accounts.google.com" in r.url or "<html" in texto.lower()[:200]:
        return False, (f"Google respondió con una página en lugar de 'ok' (código {r.status_code}). "
                       "Revisa que la implementación tenga acceso para 'Cualquier usuario' "
                       "y que el código de apps_script.gs esté guardado en esa versión.")
    return False, f"Respuesta de Google: {texto[:200]} (código {r.status_code})"


# Configuración de la página
st.set_page_config(
    page_title="Diagnóstico de Impacto Digital — UNRC",
    page_icon="📱",
    layout="centered"
)

# Encabezado
st.title("📱 Diagnóstico de Impacto Digital (UNRC / CDMX)")
st.caption("Basado en datos de ENDUTIH y MOCIBA (INEGI) | Jóvenes de 15 a 24 años")
st.divider()

# Formulario con campos de texto libre
with st.form("formulario_diagnostico"):
    st.subheader("Ingresa tus datos")

    col1, col2 = st.columns(2)
    with col1:
        nombre = st.text_input("¿Cuál es tu nombre?", placeholder="Ej. Georgina")
        genero_libre = st.text_input(
            "¿Cuál es tu género?",
            placeholder="Ej. HOMBRE, MUJER, OTRO"
        )
    with col2:
        edad = st.number_input(
            "Edad (15 a 24 años)",
            min_value=15,
            max_value=24,
            value=20,
            step=1
        )
        alcaldia = st.text_input(
            "¿De qué alcaldía de la CDMX vienes?",
            placeholder="Ej. Gustavo A. Madero"
        )

    horas_diarias = st.number_input(
        "Promedio diario de uso en redes sociales (horas):",
        min_value=0.0,
        max_value=24.0,
        value=4.5,
        step=0.5,
        help="Ejemplo: 4.5 equivale a 4 horas y 30 minutos al día."
    )

    enviado = st.form_submit_button(
        "Generar Diagnóstico",
        width="stretch",
        type="primary"
    )

# Procesamiento y reporte
if enviado:
    nombre_limpio = nombre.strip()
    genero_limpio = genero_libre.strip()
    alcaldia_limpia = alcaldia.strip()

    errores = []
    if not nombre_limpio:
        errores.append("El nombre no puede estar vacío.")
    if not genero_limpio:
        errores.append("El género no puede estar vacío.")
    if not alcaldia_limpia:
        errores.append("La alcaldía no puede estar vacía.")

    if errores:
        for err in errores:
            st.error(f"⚠️ {err}")
    else:
        # Normalización de género
        g_upper = genero_limpio.upper()
        if g_upper in ("HOMBRE", "H"):
            genero = "HOMBRE"
        elif g_upper in ("MUJER", "M"):
            genero = "MUJER"
        elif g_upper in ("OTRO", "O"):
            genero = "OTRO"
        else:
            genero = genero_limpio.upper()

        # Cálculos de tiempo
        horas_semanales = horas_diarias * 7
        horas_anuales = horas_diarias * 365
        meses_anuales = horas_anuales / (24 * 30)

        # Referencias oficiales INEGI (ENDUTIH 2024 / 2025)
        promedio_diario_18_24 = 5.7
        promedio_semanal_18_24 = promedio_diario_18_24 * 7
        horas_anuales_referencia_18_24 = promedio_diario_18_24 * 365
        cobertura_internet_15_24_2025 = 97.6

        # Clasificación en 3 Etapas
        if horas_semanales < 14:
            etapa = "Etapa 1: Uso Sano (< 14 h/semana)"
            diagnostico = "Equilibrio digital saludable."
            accion = "Mantener hábitos de higiene digital."
            color_alerta = "success"
        elif horas_semanales <= 28:
            etapa = "Etapa 2: Uso Intermedio (14 a 28 h/semana)"
            diagnostico = "Distracción frecuente en estudio/descanso."
            accion = "Activar escala de grises y horarios sin pantalla."
            color_alerta = "warning"
        else:
            etapa = "Etapa 3: Uso Excesivo (> 28 h/semana)"
            diagnostico = "Afecta sueño, estudio o ánimo; mayor exposición a distracciones y riesgos digitales."
            accion = "Bloqueo voluntario de apps por 14 días (fricción consciente)."
            color_alerta = "error"

        # Guardar la respuesta una sola vez por envío (evita duplicados al
        # pulsar el botón de descarga, que vuelve a ejecutar la página)
        clave_envio = (nombre_limpio, genero, int(edad), alcaldia_limpia, float(horas_diarias))
        if st.session_state.get("ultimo_envio") != clave_envio:
            fila = {
                "fecha": datetime.datetime.now(ZoneInfo("America/Mexico_City")).strftime("%Y-%m-%d %H:%M:%S"),
                "nombre": nombre_limpio,
                "genero": genero,
                "edad": int(edad),
                "alcaldia": alcaldia_limpia,
                "horas_diarias": float(horas_diarias),
                "horas_semanales": round(horas_semanales, 2),
                "etapa": etapa,
            }
            guardado, motivo = guardar_respuesta(fila)
            if guardado:
                st.session_state["ultimo_envio"] = clave_envio
                st.toast("✅ Tu respuesta quedó registrada.")
            else:
                st.info(
                    "Tu diagnóstico se generó, pero la respuesta no se pudo registrar en la hoja del grupo.\n\n"
                    f"Detalle técnico: {motivo}"
                )

        st.divider()
        st.subheader(f"📊 Reporte de Diagnóstico Digital — {nombre_limpio}")
        st.markdown(
            f"**Perfil:** {edad} años | **Género:** {genero} | "
            f"**Alcaldía:** {alcaldia_limpia} | **Grupo:** UNRC (101)"
        )

        # Métricas principales
        m1, m2, m3 = st.columns(3)
        m1.metric(
            label="Tiempo Semanal",
            value=f"{round(horas_semanales, 2)} h",
            delta=f"{round(horas_diarias - promedio_diario_18_24, 1)} h/día vs INEGI",
            delta_color="inverse"
        )
        m2.metric(
            label="Tiempo Anual",
            value=f"{round(horas_anuales, 1)} h",
            help=f"Referencia INEGI (18-24 años): ~{round(horas_anuales_referencia_18_24, 1)} h/año"
        )
        m3.metric(
            label="Equivalente Anual",
            value=f"{round(meses_anuales, 2)} meses",
            help="Meses completos de 24 horas continuas al año"
        )

        # Diagnóstico por etapas
        texto_etapa = (
            f"**{etapa}**\n\n"
            f"* **Evaluación:** {diagnostico}\n"
            f"* **Acción recomendada:** {accion}"
        )
        if color_alerta == "success":
            st.success(texto_etapa)
        elif color_alerta == "warning":
            st.warning(texto_etapa)
        else:
            st.error(texto_etapa)

        # Gráfica comparativa
        st.subheader("📈 Comparativa Semanal vs. Referencia INEGI")
        fig, ax = plt.subplots(figsize=(7, 3.8))

        categorias = ["Tu uso semanal", "Ref. INEGI\n(18-24 años)"]
        valores = [horas_semanales, promedio_semanal_18_24]
        colores = ["#2563EB" if horas_semanales <= 28 else "#DC2626", "#64748B"]

        barras = ax.bar(categorias, valores, color=colores, width=0.45)

        ax.axhline(14, color="#16A34A", linestyle="--", linewidth=1.2, label="Límite Etapa 1 (14 h/sem)")
        ax.axhline(28, color="#D97706", linestyle="--", linewidth=1.2, label="Límite Etapa 2 (28 h/sem)")

        for barra in barras:
            altura = barra.get_height()
            ax.text(
                barra.get_x() + barra.get_width() / 2,
                altura + max(valores) * 0.03,
                f"{altura:.1f} h",
                ha="center",
                va="bottom",
                fontsize=10,
                fontweight="bold"
            )

        ax.set_ylabel("Horas por semana")
        ax.set_ylim(0, max(valores + [28]) * 1.2)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.legend(loc="upper right", fontsize=8)

        st.pyplot(fig)
        plt.close(fig)

        # Contexto INEGI y Lineamientos del Taller
        with st.expander("📌 Ver contexto INEGI y Lineamientos del Taller", expanded=True):
            st.markdown(f"""
* **Referencia INEGI (ENDUTIH 2024, 18-24 años):** {promedio_diario_18_24} h/día (~{round(horas_anuales_referencia_18_24, 1)} h/año).
* **Cobertura internet (ENDUTIH 2025, 15-24 años):** {cobertura_internet_15_24_2025}%.

---
**Lineamientos del Taller de Autorregulación Digital:**
1. **Fricción Consciente:** Reto voluntario de 14 días con escala de grises y apps de bloqueo.
2. **Contexto MOCIBA (INEGI):** 3 de cada 10 jóvenes conectados (15-24 años) son víctimas de ciberacoso, impactando ámbito académico y laboral.
3. **Idea clave:** Recuperar tiempo y atención con datos reales, sin prohibir la vida digital.
""")

        # Construcción del reporte en texto plano
        reporte_txt = f"""==================================================================
 REPORTE DE DIAGNÓSTICO DIGITAL — UNRC (GRUPO 101)
==================================================================
• Nombre: {nombre_limpio}
• Edad: {edad} años
• Género: {genero}
• Alcaldía (CDMX): {alcaldia_limpia}
• Promedio diario ingresado: {round(horas_diarias, 2)} horas/día
• Tiempo semanal: {round(horas_semanales, 2)} horas/semana
• Tiempo anual: {round(horas_anuales, 1)} horas/año
• Equivalente anual: {round(meses_anuales, 2)} meses completos al año
• Referencia INEGI (ENDUTIH 2024, 18-24 años): {round(promedio_diario_18_24, 1)} h/día (~{round(horas_anuales_referencia_18_24, 1)} h/año)
• Cobertura internet (ENDUTIH 2025, 15-24 años): {round(cobertura_internet_15_24_2025, 1)}%
• Diagnóstico: {etapa}
• Evaluación: {diagnostico}
• Acción recomendada: {accion}

Lineamientos del Taller de Autorregulación Digital:
  1. Fricción Consciente: Reto voluntario de 14 días con escala de grises y apps de bloqueo.
  2. Contexto MOCIBA (INEGI): 3 de cada 10 jóvenes conectados (15-24 años) son víctimas de ciberacoso, impactando ámbito académico y laboral.
  3. Idea clave: Recuperar tiempo y atención con datos reales, sin prohibir la vida digital.
==================================================================
"""

        # Botón de descarga del archivo .txt
        nombre_archivo = f"diagnostico_{nombre_limpio.lower().replace(' ', '_')}.txt"
        st.download_button(
            label="📥 Descargar Reporte (.txt)",
            data=reporte_txt,
            file_name=nombre_archivo,
            mime="text/plain",
            on_click="ignore",  # descargar no borra el reporte de la pantalla
            width="stretch"
        )
