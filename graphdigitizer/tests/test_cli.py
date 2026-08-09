from __future__ import annotations

import json
import subprocess
import sys

def test_cli_full_pipeline(tmp_path, synthetic_figure_path, calibration_truth):
    """Reproduz o fluxo calibrate -> extract -> fit --familia -> export
    via linha de comando (subprocessos reais), como um usuario faria."""
    outdir = tmp_path / "run"
    outdir.mkdir()
    img = str(synthetic_figure_path)

    x_axis = calibration_truth["x_axis"]
    y_axis = calibration_truth["y_axis"]
    seeds = calibration_truth["seed_px"]
    seeds_arg = ",".join(f"{name}:{u:.4f}:{v:.4f}" for name, (u, v) in seeds.items())

    def run(args):
        result = subprocess.run(
            [sys.executable, "-m", "graphdigitizer.cli", "--outdir", str(outdir), *args],
            capture_output=True,
            text=True,
            timeout=120,
        )
        assert result.returncode == 0, f"cmd {args} failed:\nSTDOUT={result.stdout}\nSTDERR={result.stderr}"
        return result

    run(
        [
            "calibrate",
            img,
            "--x-px",
            str(x_axis["px_u"][0]),
            str(x_axis["px_u"][1]),
            "--x-val",
            str(x_axis["values"][0]),
            str(x_axis["values"][1]),
            "--y-px",
            str(y_axis["px_v"][0]),
            str(y_axis["px_v"][1]),
            "--y-val",
            str(y_axis["values"][0]),
            str(y_axis["values"][1]),
        ]
    )
    assert (outdir / "calibration.json").exists()

    run(["extract", img, "--curvas", "6", "--modo", "semente", "--seeds", seeds_arg, "--orientacao", "x_of_y"])
    assert (outdir / "pontos_digitalizados.csv").exists()

    run(["fit", "--image", img, "--modelo", "poly3", "--orientacao", "x_of_y", "--familia"])
    ajuste = json.loads((outdir / "ajuste.json").read_text())
    assert ajuste["orientacao"] == "x_of_y"
    assert "familia_comparacao_metodos" in ajuste

    run(["export", "--todos"])
    assert (outdir / "curva_gerada.py").exists()
    assert (outdir / "relatorio.png").exists()
    assert (outdir / "relatorio.png").stat().st_size > 10_000

    import importlib.util

    spec = importlib.util.spec_from_file_location("cli_curva_gerada", outdir / "curva_gerada.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    val = float(mod.x_de_y(4.0, curva="0.0")[0])
    assert 0.095 < val < 0.105
