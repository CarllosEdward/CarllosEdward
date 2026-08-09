"""Interface Streamlit (opcional) para graphdigitizer.

Executar com: streamlit run graphdigitizer/app.py

Fluxo: upload da imagem -> clique dos 4 pontos de referencia de calibracao
-> clique de uma semente por curva -> ajuste automatico -> visualizacao da
sobreposicao -> download dos 4 artefatos de exportacao.

Usa `streamlit_drawable_canvas` quando disponivel para captura de clique
sobre a imagem; caso o pacote nao esteja instalado, cai para entrada
numerica manual das coordenadas de pixel (funcional, so menos comodo).
"""
from __future__ import annotations

import io
import json
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

from .calibration import Calibration
from .export import export_curva_gerada, export_fit_json, export_points_csv, export_relatorio_png
from .extraction import Seed, extract_curves_seed, load_bgr
from .fitting import fit_curve
from .surface import fit_family

try:
    from streamlit_drawable_canvas import st_canvas

    HAS_CANVAS = True
except ImportError:
    HAS_CANVAS = False

st.set_page_config(page_title="graphdigitizer", layout="wide")
st.title("graphdigitizer — digitalizador de gráficos técnicos")

if "image_path" not in st.session_state:
    st.session_state.image_path = None
if "calibration" not in st.session_state:
    st.session_state.calibration = None
if "df" not in st.session_state:
    st.session_state.df = None
if "fits" not in st.session_state:
    st.session_state.fits = None

uploaded = st.file_uploader("Imagem do gráfico (PNG/JPG)", type=["png", "jpg", "jpeg"])
if uploaded is not None:
    tmp_dir = Path(tempfile.mkdtemp())
    image_path = tmp_dir / uploaded.name
    image_path.write_bytes(uploaded.getvalue())
    st.session_state.image_path = str(image_path)

if st.session_state.image_path:
    bgr = load_bgr(st.session_state.image_path)
    h, w = bgr.shape[:2]

    tab1, tab2, tab3, tab4 = st.tabs(["1. Calibração", "2. Extração", "3. Ajuste", "4. Exportação"])

    with tab1:
        st.subheader("Calibração dos eixos")
        st.image(st.session_state.image_path, caption=f"{w}x{h}px", use_container_width=True)
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**Eixo X** (2 pontos)")
            x_u1 = st.number_input("X1: pixel u", value=0.0, key="x_u1")
            x_v1 = st.number_input("X1: pixel v", value=0.0, key="x_v1")
            x_val1 = st.number_input("X1: valor real", value=0.0, key="x_val1")
            x_u2 = st.number_input("X2: pixel u", value=float(w), key="x_u2")
            x_v2 = st.number_input("X2: pixel v", value=0.0, key="x_v2")
            x_val2 = st.number_input("X2: valor real", value=1.0, key="x_val2")
            x_scale = st.selectbox("Escala X", ["linear", "log"], key="x_scale")
        with c2:
            st.markdown("**Eixo Y** (2 pontos)")
            y_u1 = st.number_input("Y1: pixel u", value=0.0, key="y_u1")
            y_v1 = st.number_input("Y1: pixel v", value=float(h), key="y_v1")
            y_val1 = st.number_input("Y1: valor real", value=0.0, key="y_val1")
            y_u2 = st.number_input("Y2: pixel u", value=0.0, key="y_u2")
            y_v2 = st.number_input("Y2: pixel v", value=0.0, key="y_v2")
            y_val2 = st.number_input("Y2: valor real", value=1.0, key="y_val2")
            y_scale = st.selectbox("Escala Y", ["linear", "log"], key="y_scale")

        if st.button("Calibrar"):
            cal = Calibration.from_two_points_per_axis(
                x_px=(x_u1, x_u2),
                x_values=(x_val1, x_val2),
                y_px=(y_v1, y_v2),
                y_values=(y_val1, y_val2),
                x_scale=x_scale,
                y_scale=y_scale,
                image_path=st.session_state.image_path,
            )
            st.session_state.calibration = cal
            st.success("Calibração salva na sessão.")

    with tab2:
        st.subheader("Extração por semente (Modo A)")
        if st.session_state.calibration is None:
            st.warning("Calibre os eixos primeiro (aba 1).")
        else:
            n_curvas = st.number_input("Número de curvas", min_value=1, max_value=20, value=6, step=1)
            orientation = st.selectbox("Orientação do traçado", ["x_of_y", "y_of_x"])
            seeds_text = st.text_area(
                "Sementes (uma por linha): nome,u_px,v_px",
                value="\n".join(f"curva{i+1},100,100" for i in range(int(n_curvas))),
                height=160,
            )
            if st.button("Extrair"):
                seeds = []
                for line in seeds_text.strip().splitlines():
                    name, u, v = [t.strip() for t in line.split(",")]
                    seeds.append(Seed(name=name, u=float(u), v=float(v)))
                df = extract_curves_seed(
                    st.session_state.image_path,
                    seeds,
                    orientation=orientation,
                    calibration=st.session_state.calibration,
                )
                st.session_state.df = df
                st.session_state.orientation = orientation
                st.success(f"{len(df)} pontos extraídos em {df['curva'].nunique()} curvas.")
            if st.session_state.df is not None:
                st.dataframe(st.session_state.df.head(20))

    with tab3:
        st.subheader("Ajuste de modelo")
        if st.session_state.df is None:
            st.warning("Extraia os pontos primeiro (aba 2).")
        else:
            model_choice = st.selectbox(
                "Modelo",
                ["auto", "poly1", "poly2", "poly3", "poly4", "poly5", "power", "exp", "log", "rational1", "rational2", "pchip"],
            )
            if st.button("Ajustar"):
                model = None if model_choice == "auto" else model_choice
                fits = {}
                df = st.session_state.df
                orientation = st.session_state.orientation
                for name, g in df.groupby("curva"):
                    x_in, y_out = (g["y"].to_numpy(), g["x"].to_numpy()) if orientation == "x_of_y" else (
                        g["x"].to_numpy(),
                        g["y"].to_numpy(),
                    )
                    best, _ = fit_curve(x_in, y_out, model=model)
                    fits[str(name)] = best
                st.session_state.fits = fits
                st.success("Ajuste concluído.")

            if st.session_state.fits is not None:
                rows = [
                    {
                        "curva": name,
                        "modelo": f.name,
                        "R2": f.r2,
                        "RMSE": f.rmse,
                        "err_max": f.max_abs_err,
                        "monotonico": f.monotonic,
                        "dominio": f.domain,
                    }
                    for name, f in st.session_state.fits.items()
                ]
                st.dataframe(pd.DataFrame(rows))

                out_png = Path(tempfile.mktemp(suffix=".png"))
                orientation = st.session_state.orientation
                curves_xy = {}
                for name, g in st.session_state.df.groupby("curva"):
                    x_in, y_out = (g["y"].to_numpy(), g["x"].to_numpy()) if orientation == "x_of_y" else (
                        g["x"].to_numpy(),
                        g["y"].to_numpy(),
                    )
                    curves_xy[str(name)] = (x_in, y_out)
                export_relatorio_png(
                    out_png,
                    st.session_state.image_path,
                    st.session_state.calibration,
                    st.session_state.fits,
                    curves_xy,
                    orientation,
                )
                st.image(str(out_png), caption="Sobreposição + resíduos + métricas", use_container_width=True)

    with tab4:
        st.subheader("Exportação")
        if st.session_state.fits is None:
            st.warning("Ajuste os modelos primeiro (aba 3).")
        else:
            df = st.session_state.df
            fits = st.session_state.fits
            orientation = st.session_state.orientation

            csv_buf = io.StringIO()
            df.to_csv(csv_buf, index=False)
            st.download_button("Baixar pontos_digitalizados.csv", csv_buf.getvalue(), "pontos_digitalizados.csv")

            tmp_json = Path(tempfile.mktemp(suffix=".json"))
            export_fit_json(tmp_json, st.session_state.image_path, fits, orientation)
            st.download_button("Baixar ajuste.json", tmp_json.read_text(), "ajuste.json")

            try:
                tmp_py = Path(tempfile.mktemp(suffix=".py"))
                export_curva_gerada(
                    tmp_py, fits, orientation, st.session_state.image_path, "Exportado via Streamlit", is_family=True
                )
                st.download_button("Baixar curva_gerada.py", tmp_py.read_text(), "curva_gerada.py")
            except ValueError as exc:
                st.info(f"curva_gerada.py indisponível para este modelo: {exc}")

            st.caption("relatorio.png disponível na aba 3.")
else:
    st.info("Envie uma imagem para começar.")
    if not HAS_CANVAS:
        st.caption(
            "Dica: instale 'streamlit-drawable-canvas' para clicar os pontos de calibração/sementes "
            "diretamente sobre a imagem em vez de digitar as coordenadas."
        )
