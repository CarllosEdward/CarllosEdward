"""Interface de linha de comando.

    graphdigitizer calibrate figura.png --x-px U1 U2 --x-val V1 V2 \\
        --y-px U1 U2 --y-val V1 V2 [--x-scale linear|log] [--y-scale linear|log]

    graphdigitizer extract figura.png --modo semente \\
        --seeds "0.0:120:850,0.5:130:800,..." --orientacao x_of_y

    graphdigitizer fit --modelo auto --orientacao auto [--familia]

    graphdigitizer export --todos

Cada etapa le/escreve artefatos no diretorio de trabalho (`--outdir`, padrao
`.`): calibration.json, pontos_digitalizados.csv, ajuste.json,
curva_gerada.py, relatorio.png. Isso permite reprocessar qualquer etapa sem
reclicar (ex.: `fit` e `export` reusam a mesma calibracao/extracao)."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

from .calibration import Calibration
from .export import export_curva_gerada, export_fit_json, export_points_csv, export_relatorio_png
from .extraction import Seed, extract_curves_color, extract_curves_seed, points_to_dataframe
from .fitting import fit_best_orientation, fit_curve
from .surface import fit_family


def _parse_seeds(spec: str) -> list[Seed]:
    seeds = []
    for token in spec.split(","):
        token = token.strip()
        if not token:
            continue
        name, u, v = token.split(":")
        seeds.append(Seed(name=name, u=float(u), v=float(v)))
    return seeds


def cmd_calibrate(args):
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    if args.x_px and args.x_val and args.y_px and args.y_val:
        cal = Calibration.from_two_points_per_axis(
            x_px=tuple(args.x_px),
            x_values=tuple(args.x_val),
            y_px=tuple(args.y_px),
            y_values=tuple(args.y_val),
            x_scale=args.x_scale,
            y_scale=args.y_scale,
            image_path=str(args.image),
        )
    else:
        print("Nenhum ponto de referencia fornecido; abrindo coletor interativo (matplotlib.ginput)...")
        import matplotlib.pyplot as plt

        from .extraction import load_bgr
        import cv2

        rgb = cv2.cvtColor(load_bgr(str(args.image)), cv2.COLOR_BGR2RGB)
        fig, ax = plt.subplots()
        ax.imshow(rgb)
        ax.set_title("Clique 2 pontos no eixo X (ordem: menor, maior valor)")
        fig.canvas.draw()
        x_pts = plt.ginput(2, timeout=0)
        ax.set_title("Clique 2 pontos no eixo Y (ordem: menor, maior valor)")
        fig.canvas.draw()
        y_pts = plt.ginput(2, timeout=0)
        plt.close(fig)
        x_val = [float(v) for v in input("Valores reais do eixo X (2, separados por espaco): ").split()]
        y_val = [float(v) for v in input("Valores reais do eixo Y (2, separados por espaco): ").split()]
        cal = Calibration.from_two_points_per_axis(
            x_px=(x_pts[0][0], x_pts[1][0]),
            x_values=tuple(x_val),
            y_px=(y_pts[0][1], y_pts[1][1]),
            y_values=tuple(y_val),
            x_scale=args.x_scale,
            y_scale=args.y_scale,
            image_path=str(args.image),
        )
    out_path = outdir / "calibration.json"
    cal.save(out_path)
    print(f"Calibracao salva em {out_path}")


def cmd_extract(args):
    outdir = Path(args.outdir)
    cal_path = outdir / "calibration.json"
    if not cal_path.exists():
        sys.exit(f"calibration.json nao encontrado em {outdir}. Rode 'graphdigitizer calibrate' primeiro.")
    cal = Calibration.load(cal_path)

    if args.modo == "manual":
        if not args.pontos_manuais:
            sys.exit("--modo manual exige --pontos-manuais arquivo.json com {curva: [[u,v], ...]}")
        import json

        points_px = json.loads(Path(args.pontos_manuais).read_text())
        df = points_to_dataframe(points_px, calibration=cal)
    else:
        if not args.seeds:
            sys.exit("--seeds e obrigatorio para --modo semente/cor. Formato: 'nome:u:v,nome:u:v,...'")
        seeds = _parse_seeds(args.seeds)
        if args.curvas and len(seeds) != args.curvas:
            print(f"Aviso: --curvas={args.curvas} mas {len(seeds)} sementes fornecidas.")
        if args.modo == "cor":
            df = extract_curves_color(str(args.image), seeds, orientation=args.orientacao, calibration=cal)
        else:
            df = extract_curves_seed(str(args.image), seeds, orientation=args.orientacao, calibration=cal)

    outdir.mkdir(parents=True, exist_ok=True)
    out_csv = outdir / "pontos_digitalizados.csv"
    export_points_csv(df, out_csv)
    print(f"{len(df)} pontos extraidos ({df['curva'].nunique()} curvas) -> {out_csv}")

    if args.overlay:
        from .extraction import draw_points_overlay

        overlay_path = outdir / "overlay_pontos.png"
        draw_points_overlay(str(args.image), df, str(overlay_path))
        print(f"Sobreposicao de pontos -> {overlay_path}")


def cmd_fit(args):
    outdir = Path(args.outdir)
    csv_path = outdir / "pontos_digitalizados.csv"
    if not csv_path.exists():
        sys.exit(f"{csv_path} nao encontrado. Rode 'graphdigitizer extract' primeiro.")
    df = pd.read_csv(csv_path)

    model = None if args.modelo == "auto" else args.modelo
    fits = {}
    orientations = {}
    for name, g in df.groupby("curva"):
        x, y = g["x"].to_numpy(), g["y"].to_numpy()
        if args.orientacao == "auto":
            orientation, best, _ = fit_best_orientation(xy_x_of_y=(y, x), xy_y_of_x=(x, y))
        elif args.orientacao == "x_of_y":
            best, _ = fit_curve(y, x, model=model)
            orientation = "x_of_y"
        else:
            best, _ = fit_curve(x, y, model=model)
            orientation = "y_of_x"
        fits[str(name)] = best
        orientations[str(name)] = orientation
        print(
            f"curva {name}: orientacao={orientation} modelo={best.name} R2={best.r2:.5f} "
            f"RMSE={best.rmse:.4g} dominio={best.domain}"
        )

    common_orientation = max(set(orientations.values()), key=list(orientations.values()).count)

    family_comparison = None
    if args.familia:
        # A familia (surface.py) sempre usa a convencao pressao->fracao
        # (x_of_y no jargao deste modulo, i.e. cada curva ajustada como
        # fracao=f(pressao)), independente da orientacao escolhida por
        # curva no passo anterior: e essa convencao que faz sentido para
        # "pressao no purgador" (eixo comum a todas as curvas da familia)
        # vs "fracao de flash" (o que se quer ler).
        family_model = args.modelo if args.modelo != "auto" else "poly3"
        curves = {float(name): (g["y"].to_numpy(), g["x"].to_numpy()) for name, g in df.groupby("curva")}
        common_orientation = "x_of_y"
        fam = fit_family(curves, model=family_model)
        import numpy as np

        # compara so na regiao coberta por TODAS as curvas da familia (a
        # intersecao dos dominios), para nao extrapolar nenhum ajuste
        # individual ao avaliar a superficie combinada.
        lo = max(fit.domain[0] for fit in fam.per_curve_fits.values())
        hi = min(fit.domain[1] for fit in fam.per_curve_fits.values())
        pt_grid = np.linspace(lo, hi, 20)
        family_comparison = fam.compare_methods(pt_grid, fam.params)
        print("Comparacao coeficientes vs griddata:", family_comparison)
        # substitui os ajustes individuais pelos da familia (modelo forcado, coeficientes comparaveis)
        fits = {str(k): v for k, v in fam.per_curve_fits.items()}

    export_fit_json(
        outdir / "ajuste.json",
        args.image,
        fits,
        common_orientation,
        family_comparison=family_comparison,
    )
    print(f"Ajuste salvo em {outdir / 'ajuste.json'}")


def cmd_export(args):
    import json

    outdir = Path(args.outdir)
    csv_path = outdir / "pontos_digitalizados.csv"
    ajuste_path = outdir / "ajuste.json"
    cal_path = outdir / "calibration.json"
    for p in (csv_path, ajuste_path, cal_path):
        if not p.exists():
            sys.exit(f"{p} nao encontrado. Rode calibrate/extract/fit primeiro.")

    df = pd.read_csv(csv_path)
    ajuste = json.loads(ajuste_path.read_text())
    cal = Calibration.load(cal_path)
    orientation = ajuste["orientacao"]
    image_path = ajuste["imagem_origem"]

    fits, curves_xy = {}, {}
    for name, g in df.groupby("curva"):
        model_name = ajuste["curvas"][str(name)]["modelo"]
        x_in, y_out = (g["y"].to_numpy(), g["x"].to_numpy()) if orientation == "x_of_y" else (
            g["x"].to_numpy(),
            g["y"].to_numpy(),
        )
        best, _ = fit_curve(x_in, y_out, model=model_name)
        fits[str(name)] = best
        curves_xy[str(name)] = (x_in, y_out)

    export_points_csv(df, outdir / "pontos_digitalizados.csv")
    export_fit_json(
        outdir / "ajuste.json",
        image_path,
        fits,
        orientation,
        family_comparison=ajuste.get("familia_comparacao_metodos"),
        physics_check=ajuste.get("validacao_fisica"),
    )
    try:
        export_curva_gerada(
            outdir / "curva_gerada.py",
            fits,
            orientation,
            image_path,
            source_description=f"Digitalizado de {image_path}",
            is_family="familia_comparacao_metodos" in ajuste,
        )
        print(f"Modulo autocontido -> {outdir / 'curva_gerada.py'}")
    except ValueError as exc:
        print(f"Aviso: nao foi possivel gerar curva_gerada.py ({exc})")

    raw_points = {str(name): g for name, g in df.groupby("curva")}
    export_relatorio_png(outdir / "relatorio.png", image_path, cal, fits, curves_xy, orientation, raw_points=raw_points)
    print(f"Relatorio -> {outdir / 'relatorio.png'}")
    print(f"Todos os artefatos exportados em {outdir}")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="graphdigitizer", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--outdir", default=".", help="Diretorio de trabalho para os artefatos (padrao: .)")
    sub = p.add_subparsers(dest="command", required=True)

    pc = sub.add_parser("calibrate", help="Calibra os eixos da figura")
    pc.add_argument("image")
    pc.add_argument("--x-px", type=float, nargs=2, metavar=("U1", "U2"))
    pc.add_argument("--x-val", type=float, nargs=2, metavar=("V1", "V2"))
    pc.add_argument("--y-px", type=float, nargs=2, metavar=("U1", "U2"))
    pc.add_argument("--y-val", type=float, nargs=2, metavar=("V1", "V2"))
    pc.add_argument("--x-scale", choices=["linear", "log"], default="linear")
    pc.add_argument("--y-scale", choices=["linear", "log"], default="linear")
    pc.set_defaults(func=cmd_calibrate)

    pe = sub.add_parser("extract", help="Extrai os pontos das curvas")
    pe.add_argument("image")
    pe.add_argument("--curvas", type=int, default=None, help="Numero esperado de curvas (so validacao)")
    pe.add_argument("--modo", choices=["semente", "cor", "manual"], default="semente")
    pe.add_argument("--seeds", help="'nome:u_px:v_px,nome:u_px:v_px,...' (modos semente/cor)")
    pe.add_argument("--pontos-manuais", help="JSON {curva: [[u,v],...]} (modo manual)")
    pe.add_argument("--orientacao", choices=["x_of_y", "y_of_x"], default="x_of_y")
    pe.add_argument("--overlay", action="store_true", help="Tambem salva overlay_pontos.png")
    pe.set_defaults(func=cmd_extract)

    pf = sub.add_parser("fit", help="Ajusta modelos as curvas extraidas")
    pf.add_argument("--image", required=True, help="Caminho da imagem original (registrado no ajuste.json)")
    pf.add_argument("--modelo", default="auto", help="'auto' ou nome do modelo (poly1..poly5, power, exp, log, rational1, rational2, pchip)")
    pf.add_argument("--orientacao", choices=["auto", "x_of_y", "y_of_x"], default="auto")
    pf.add_argument("--familia", action="store_true", help="Tambem ajusta a familia (surface.py)")
    pf.set_defaults(func=cmd_fit)

    px = sub.add_parser("export", help="Exporta todos os artefatos")
    px.add_argument("--todos", action="store_true", help="(padrao) exporta csv, json, modulo e relatorio")
    px.set_defaults(func=cmd_export)

    return p


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
