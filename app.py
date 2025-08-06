

import streamlit as st
import pymupdf4llm
import zipfile
import tempfile
import os
import re
import pandas as pd
import io
import time
from pathlib import Path

# # ---- FUNCIONES ----
# def cut_txt(md_text):
#     patron = r'''(?im)
#         ^
#         (\s*(\*\*+)?\s*\d{0,2}[.)]?\s*)?
#         (
#             agradecimientos|reconocimientos|créditos|
#             acknowledg(e)?ments?|acknowledg(e)?ment|thanks?|thank\s+you|credits|
#             referencias|bibliografía|
#             references|literature\s+cited|bibliography|works\s+cited|cited\s+literature
#         )
#         (\s*\*\*+)? 
#         \s*$
#     '''
#     match = re.search(patron, md_text, re.VERBOSE)
#     if match:
#         corte = match.start()
#         return md_text[:corte].rstrip()
#     else:
#         return md_text

# def process_pdf(uploaded_file, temp_dir):
#     temp_pdf_path = os.path.join(temp_dir, uploaded_file.name)
#     with open(temp_pdf_path, "wb") as f:
#         f.write(uploaded_file.getbuffer())
#     md_text = pymupdf4llm.to_markdown(temp_pdf_path)
#     return cut_txt(md_text)
# import re

# def count_tables_images(text):

#     table_matches = re.findall(r'\b(?:Tab\.?|Table|Tabla)\s*(\d+)', md_nuevo, re.IGNORECASE)
#     n_tabs = max(map(int, table_matches)) if table_matches else 0

#     fig_matches = re.findall(r'\b(?:Fig\.?|Figure|Figura)\s*(\d+)', md_nuevo, re.IGNORECASE)
#     n_figs = max(map(int, fig_matches)) if fig_matches else 0

#     return n_tabs, n_figs

# def extract_summary(text):
#     n_tablas, n_imagenes = count_tables_images(text)
#     n_palabras = len(re.findall(r'\b\w+\b', text))
#     return n_tablas, n_imagenes, n_palabras

# ---- FUNCIONES ----
def cut_txt(md_text):
    # Elimina la sección de referencias en el texto convertido a Markdown
    patron = r'''(?im)
        ^
        (\s*(\*\*+)?\s*\d{0,2}[.)]?\s*)?
        (
            agradecimientos|reconocimientos|créditos|
            acknowledg(e)?ments?|acknowledg(e)?ment|thanks?|thank\s+you|credits|
            referencias|bibliografía|
            references|literature\s+cited|bibliography|works\s+cited|cited\s+literature
        )
        (\s*\*\*+)? 
        \s*$
    '''
    match = re.search(patron, md_text, re.VERBOSE)
    return md_text[:match.start()].rstrip() if match else md_text

def process_pdf(uploaded_file, temp_dir):
    # Guarda el archivo PDF temporalmente y lo convierte a Markdown usando pymupdf4llm
    temp_pdf_path = os.path.join(temp_dir, uploaded_file.name)
    with open(temp_pdf_path, "wb") as f:
        f.write(uploaded_file.getbuffer())
    md_text = pymupdf4llm.to_markdown(temp_pdf_path)
    return cut_txt(md_text)

def count_tables_images(text):
    # Cuenta el número máximo de tablas y figuras referenciadas en el texto
    table_matches = re.findall(r'\b(?:Tab\.?|Table|Tabla)\s*(\d+)', text, re.IGNORECASE)
    n_tabs = max(map(int, table_matches)) if table_matches else 0

    fig_matches = re.findall(r'\b(?:Fig\.?|Figure|Figura)\s*(\d+)', text, re.IGNORECASE)
    n_figs = max(map(int, fig_matches)) if fig_matches else 0

    return n_tabs, n_figs

def extract_summary(text):
    # Devuelve el conteo de tablas, figuras y palabras
    n_tablas, n_imagenes = count_tables_images(text)
    n_palabras = len(re.findall(r'\b\w+\b', text))
    return n_tablas, n_imagenes, n_palabras


# ---- STREAMLIT INTERFACE ----
st.title("Academic PDF Processor")
st.write("Upload up to 160 PDF files. The app will process them to generate TXT files without references and a global summary CSV inside a ZIP file.")

uploaded_files = st.file_uploader("Upload your PDFs", type="pdf", accept_multiple_files=True)

if uploaded_files:
    st.write(f"Files selected: **{len(uploaded_files)}**")
    if len(uploaded_files) > 160:
        st.warning("Please upload a maximum of 160 files.")
    else:
        if st.button("Process PDFs"):
            with st.spinner("Processing files..."):
                start_time = time.time()

                # Directorio temporal
                temp_dir = tempfile.mkdtemp()
                txt_dir = os.path.join(temp_dir, "txt_files")
                os.makedirs(txt_dir, exist_ok=True)

                summary_data = []
                processed_files = 0

                progress_bar = st.progress(0)
                status_text = st.empty()

                for idx, file in enumerate(uploaded_files, start=1):
                    try:
                        status_text.text(f"Processing file {idx}/{len(uploaded_files)}: {file.name}")
                        md_nuevo = process_pdf(file, temp_dir)
                        n_tablas, n_imagenes, n_palabras = extract_summary(md_nuevo)

                        # Guardar TXT
                        txt_name = Path(file.name).stem + ".txt"
                        txt_path = os.path.join(txt_dir, txt_name)
                        with open(txt_path, "w", encoding="utf-8") as f:
                            f.write(md_nuevo)

                        # Datos para CSV
                        summary_data.append({
                            "file_name": file.name,
                            "tables_count": n_tablas,
                            "figures_count": n_imagenes,
                            "word_count": n_palabras
                        })
                        processed_files += 1
                    except Exception as e:
                        st.error(f"Error processing {file.name}: {e}")

                    progress_bar.progress(idx / len(uploaded_files))

                # Crear DataFrame y CSV
                df_summary = pd.DataFrame(summary_data)
                csv_buffer = io.StringIO()
                df_summary.to_csv(csv_buffer, index=False)
                csv_bytes = csv_buffer.getvalue().encode()

                # Crear ZIP con carpetas de 30 archivos + CSV global
                zip_path = os.path.join(temp_dir, "processed_results.zip")
                with zipfile.ZipFile(zip_path, "w") as zip_out:
                    batch_size = 30
                    for i in range(0, len(uploaded_files), batch_size):
                        batch_folder = f"batch_{i//batch_size + 1}"
                        batch_files = uploaded_files[i:i+batch_size]

                        for file in batch_files:
                            txt_name = Path(file.name).stem + ".txt"
                            txt_path = os.path.join(txt_dir, txt_name)
                            zip_out.write(txt_path, arcname=f"{batch_folder}/{txt_name}")

                    # Agregar CSV global
                    csv_temp_path = os.path.join(temp_dir, "summary.csv")
                    with open(csv_temp_path, "wb") as csv_file:
                        csv_file.write(csv_bytes)
                    zip_out.write(csv_temp_path, arcname="summary.csv")

                elapsed = time.time() - start_time

            # Mostrar resultados
            st.success(f"Processing completed! {processed_files} PDFs in {elapsed:.2f} seconds.")
            st.write("Preview of the summary (CSV):")
            st.dataframe(df_summary)

            # Botón para descargar el ZIP
            with open(zip_path, "rb") as f:
                st.download_button(
                    "📦 Download ZIP (TXT + CSV)",
                    f,
                    file_name="processed_results.zip",
                    mime="application/zip"
                )

# # ---- STREAMLIT INTERFACE ----

# #colocar fondo negro 
# st.title("Academic PDF Processor")  # Título de la aplicación
# st.write("Upload up to 30 PDF files. The app will process them to generate TXT files without references + a summary CSV inside a ZIP.")  # Instrucción inicial

# #st.markdown("<h2 style='color:blue'>Custom Header</h2>", unsafe_allow_html=True)

# # Carga múltiple de archivos PDF
# uploaded_files = st.file_uploader("Upload your PDFs", type="pdf", accept_multiple_files=True)

# if uploaded_files:
#     st.write(f"Files selected: **{len(uploaded_files)}**")  # Muestra cuántos archivos seleccionó el usuario
#     if len(uploaded_files) > 160:
#         st.warning("Please upload a maximum of 160 files.")  
#     else:
#         # Botón para iniciar procesamiento
#         if st.button("Process PDFs"):
#             # Spinner que indica que se está procesando
#             with st.spinner("Processing files..."):
#                 start_time = time.time()

#                 # Directorio temporal para almacenar resultados
#                 temp_dir = tempfile.mkdtemp()
#                 txt_dir = os.path.join(temp_dir, "txt_files")
#                 os.makedirs(txt_dir, exist_ok=True)

#                 summary_data = []  # Lista para datos del CSV resumen
#                 processed_files = 0

#                 # Barra de progreso y texto dinámico
#                 progress_bar = st.progress(0)
#                 status_text = st.empty()

#                 # Procesar cada archivo PDF
#                 for idx, file in enumerate(uploaded_files, start=1):
#                     try:
#                         status_text.text(f"Processing file {idx}/{len(uploaded_files)}: {file.name}")  # Texto dinámico
#                         md_nuevo = process_pdf(file, temp_dir)  # Conversión y limpieza de referencias
#                         n_tablas, n_imagenes, n_palabras = extract_summary(md_nuevo)  # Métricas básicas

#                         # Guardar archivo TXT procesado
#                         txt_name = Path(file.name).stem + ".txt"
#                         txt_path = os.path.join(txt_dir, txt_name)
#                         with open(txt_path, "w", encoding="utf-8") as f:
#                             f.write(md_nuevo)

#                         # Agregar datos al resumen CSV
#                         summary_data.append({
#                             "file_name": file.name,
#                             "tables_count": n_tablas,
#                             "images_count": n_imagenes,
#                             "word_count": n_palabras
#                         })
#                         processed_files += 1
#                     except Exception as e:
#                         st.error(f"Error processing {file.name}: {e}")  # Error si un archivo falla

#                     # Actualizar progreso
#                     progress_bar.progress(idx / len(uploaded_files))

#                 # Generar CSV resumen
#                 df_summary = pd.DataFrame(summary_data)
#                 csv_buffer = io.StringIO()
#                 df_summary.to_csv(csv_buffer, index=False)
#                 csv_bytes = csv_buffer.getvalue().encode()

#                 # # Crear ZIP con todos los TXT y el CSV
#                 # zip_path = os.path.join(temp_dir, "processed_results.zip")
#                 # with zipfile.ZipFile(zip_path, "w") as zip_out:
#                 #     # Añadir los TXT
#                 #     for txt_file in os.listdir(txt_dir):
#                 #         zip_out.write(os.path.join(txt_dir, txt_file), arcname=f"txt_files/{txt_file}")
#                 #     # Añadir el CSV
#                 #     csv_temp_path = os.path.join(temp_dir, "summary.csv")
#                 #     with open(csv_temp_path, "wb") as csv_file:
#                 #         csv_file.write(csv_bytes)
#                 #     zip_out.write(csv_temp_path, arcname="summary.csv")

#                 # Crear ZIP con TXT organizados en carpetas de 30 archivos + CSV global
#                 zip_path = os.path.join(temp_dir, "processed_results.zip")
#                 with zipfile.ZipFile(zip_path, "w") as zip_out:
#                     batch_size = 30
#                     for i in range(0, len(uploaded_files), batch_size):
#                         batch_folder = f"batch_{i//batch_size + 1}"
#                         batch_files = uploaded_files[i:i+batch_size]

#                         for file in batch_files:
#                             txt_name = Path(file.name).stem + ".txt"
#                             txt_path = os.path.join(txt_dir, txt_name)
#                             # Guardar en carpeta específica dentro del ZIP
#                             zip_out.write(txt_path, arcname=f"{batch_folder}/{txt_name}")

#                     # Agregar el CSV global en la raíz
#                     csv_temp_path = os.path.join(temp_dir, "summary.csv")
#                     with open(csv_temp_path, "wb") as csv_file:
#                         csv_file.write(csv_bytes)
#                     zip_out.write(csv_temp_path, arcname="summary.csv")


#                 elapsed = time.time() - start_time

#             # Mostrar mensaje de éxito y tiempo
#             st.success(f"Processing completed! {processed_files} PDFs in {elapsed:.2f} seconds.")
#             st.write("Preview of the summary (CSV):")
#             st.dataframe(df_summary)  # Mostrar la tabla resumen

#             # Botón para descargar el ZIP con todo
#             with open(zip_path, "rb") as f:
#                 st.download_button(
#                     "📦 Download ZIP (TXT + CSV)",
#                     f,
#                     file_name="processed_results.zip",
#                     mime="application/zip"
#                 )

# import streamlit as st
# import pymupdf4llm
# import zipfile
# import tempfile
# import os
# import re
# import pandas as pd
# import io
# import time
# from pathlib import Path
# from concurrent.futures import ThreadPoolExecutor

# # ---- CONFIGURACIÓN DE ESTILO (FONDO NEGRO) ----
# st.markdown("""
#     <style>
#         .stApp {
#             background-color: #000000;
#             color: #FFFFFF;
#         }
#         .css-1d391kg, .css-18e3th9 {
#             background-color: #121212;
#         }
#     </style>
# """, unsafe_allow_html=True)

# # ---- FUNCIONES AUXILIARES ----
# def cut_txt(md_text):
#     """
#     Recorta el texto en formato Markdown eliminando la sección de referencias.
#     """
#     patron = r'''(?im)
#         ^
#         (\s*(\*\*+)?\s*\d{0,2}[.)]?\s*)?
#         (
#             agradecimientos|reconocimientos|créditos|
#             acknowledg(e)?ments?|acknowledg(e)?ment|thanks?|thank\s+you|credits|
#             referencias|bibliografía|
#             references|literature\s+cited|bibliography|works\s+cited|cited\s+literature|citations
#         )
#         (\s*\*\*+)? 
#         \s*$
#     '''
#     match = re.search(patron, md_text, re.VERBOSE)
#     return md_text[:match.start()].rstrip() if match else md_text

# def process_pdf(uploaded_file, temp_dir):
#     """
#     Guarda el archivo temporalmente y convierte a Markdown usando pymupdf4llm.
#     """
#     temp_pdf_path = os.path.join(temp_dir, uploaded_file.name)
#     with open(temp_pdf_path, "wb") as f:
#         f.write(uploaded_file.getbuffer())
#     md_text = pymupdf4llm.to_markdown(temp_pdf_path)
#     return cut_txt(md_text)

# def count_tables_images(text):
#     """
#     Cuenta el número máximo de tablas y figuras referenciadas en el texto.
#     """
#     max_table = 0
#     max_figure = 0

#     for match in re.finditer(r'\b(?:Tab\.?|Table|Tabla)\s*(\d+)', text, re.IGNORECASE):
#         num = int(match.group(1))
#         if num > max_table:
#             max_table = num

#     for match in re.finditer(r'\b(?:Fig\.?|Figure|Figura)\s*(\d+)', text, re.IGNORECASE):
#         num = int(match.group(1))
#         if num > max_figure:
#             max_figure = num

#     return max_table, max_figure

# def extract_summary(text):
#     """
#     Devuelve el conteo de tablas, figuras y palabras.
#     """
#     n_tablas, n_figuras = count_tables_images(text)
#     n_palabras = len(text.split())  # Más rápido que regex
#     return n_tablas, n_figuras, n_palabras

# # ---- PROCESAMIENTO EN PARALELO ----
# def process_single_pdf(file, temp_dir):
#     """
#     Procesa un PDF y devuelve la información necesaria para CSV y TXT.
#     """
#     md_nuevo = process_pdf(file, temp_dir)
#     n_tablas, n_figuras, n_palabras = extract_summary(md_nuevo)
#     return {
#         "file_name": file.name,
#         "text": md_nuevo,
#         "n_tablas": n_tablas,
#         "n_figuras": n_figuras,
#         "n_palabras": n_palabras
#     }

# # ---- INTERFAZ STREAMLIT ----
# st.title("Academic PDF Processor")
# st.write("Upload up to 200 PDFs. The app will process them to generate TXT files (without references) and a global CSV inside a ZIP file.")

# uploaded_files = st.file_uploader("Upload your PDFs", type="pdf", accept_multiple_files=True)

# if uploaded_files:
#     st.write(f"Files selected: **{len(uploaded_files)}**")
#     if len(uploaded_files) > 200:
#         st.warning("Please upload a maximum of 200 files.")
#     else:
#         if st.button("Process PDFs"):
#             with st.spinner("Processing files..."):
#                 start_time = time.time()

#                 # Crear directorios temporales
#                 temp_dir = tempfile.mkdtemp()
#                 txt_dir = os.path.join(temp_dir, "txt_files")
#                 os.makedirs(txt_dir, exist_ok=True)

#                 # Barra de progreso
#                 progress_bar = st.progress(0)
#                 status_text = st.empty()

#                 # Procesar en paralelo
#                 with ThreadPoolExecutor(max_workers=4) as executor:
#                     results = list(executor.map(lambda f: process_single_pdf(f, temp_dir), uploaded_files))

#                 # Guardar TXT y preparar datos para CSV
#                 summary_data = []
#                 for idx, result in enumerate(results, start=1):
#                     txt_name = Path(result["file_name"]).stem + ".txt"
#                     txt_path = os.path.join(txt_dir, txt_name)
#                     with open(txt_path, "w", encoding="utf-8") as f:
#                         f.write(result["text"])

#                     summary_data.append({
#                         "file_name": result["file_name"],
#                         "tables_count": result["n_tablas"],
#                         "figures_count": result["n_figuras"],
#                         "word_count": result["n_palabras"]
#                     })

#                     progress_bar.progress(idx / len(results))
#                     status_text.text(f"Processed {idx}/{len(results)} files")

#                 # Generar CSV
#                 df_summary = pd.DataFrame(summary_data)
#                 csv_buffer = io.StringIO()
#                 df_summary.to_csv(csv_buffer, index=False)
#                 csv_bytes = csv_buffer.getvalue().encode()

#                 # Crear ZIP con carpetas de 30 archivos + CSV global
#                 zip_path = os.path.join(temp_dir, "processed_results.zip")
#                 with zipfile.ZipFile(zip_path, "w") as zip_out:
#                     batch_size = 30
#                     for i in range(0, len(results), batch_size):
#                         batch_folder = f"batch_{i//batch_size + 1}"
#                         batch_files = results[i:i+batch_size]
#                         for result in batch_files:
#                             txt_name = Path(result["file_name"]).stem + ".txt"
#                             txt_path = os.path.join(txt_dir, txt_name)
#                             zip_out.write(txt_path, arcname=f"{batch_folder}/{txt_name}")

#                     # Añadir CSV
#                     csv_temp_path = os.path.join(temp_dir, "summary.csv")
#                     with open(csv_temp_path, "wb") as csv_file:
#                         csv_file.write(csv_bytes)
#                     zip_out.write(csv_temp_path, arcname="summary.csv")

#                 elapsed_time = time.time() - start_time

#             # Mostrar resultados
#             st.success(f"Processing completed! {len(results)} PDFs in {elapsed_time:.2f} seconds.")
#             st.write("Preview of summary (CSV):")
#             st.dataframe(df_summary)

#             # Botón para descargar ZIP
#             with open(zip_path, "rb") as f:
#                 st.download_button(
#                     "📦 Download ZIP (TXT + CSV)",
#                     f,
#                     file_name="processed_results.zip",
#                     mime="application/zip"
#                 )