# Reproducibility

Start with the [README](../README.md), [results index](results_index.md) and [approved presentation](../presentation/README.md). The full reference run uses CPython 3.12.16 on macOS arm64. Preparation and basic analysis use the standard library, including SQLite.

## Environment

~~~sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -c constraints-verified.txt -r requirements-validation.txt
python -m pip check
~~~

The requirements pin NumPy, SciPy, scikit-learn, Matplotlib, Pillow, ReportLab and pypdf. ReportLab supports the standalone linked-distribution renderer. The bundled Inter font is covered by the [OFL](../presentation/fonts/OFL.txt). Tests expect the exact published bytes for pinned artifacts. The scientific replay compares numeric results with documented floating-point tolerances where needed.

## Figure replay and validation

~~~sh
work=$(mktemp -d)
export MPLCONFIGDIR="$work/mpl"
python -B src/genera_grafici.py "$PWD" "$work/figures"
for file in "$work"/figures/*; do
  cmp "$file" "figures/${file##*/}" || exit 1
done
python -B src/verifica_presentazione.py presentation
python -B -m unittest discover -s tests -v
~~~

The figure replay uses the aggregate tables and produces the exports in a new location. The approved deck is a manually composed artifact. [PDF conversion and verification](presentation_pipeline.md)

## Presentation PDF

Install LibreOffice and Poppler using the [presentation export guide](presentation_pipeline.md). Run from the repository root:

~~~sh
python -B src/export_presentation_pdf.py
~~~

The command creates a new PDF at `build/AppPrivacy.pdf`. It validates the 26 rendered pages against the approved PDF and checks all 21 link destinations. The script can run with only the files on GitHub and the documented dependencies.

## Full scientific replay

Acquire or verify the pinned inputs in `data/raw/`. Add `--download` for missing files, or place already verified originals there. Keep the replay outputs under the ignored `build/` directory. The working directory stays at the repository root.

~~~sh
python -B src/verifica_base_privacy.py --input-dir data/raw --verify-only
mkdir -p build
replay=$(mktemp -d "$PWD/build/replay.XXXXXX")
mkdir -p "$replay"/{data,presentation,results/phase1}
ln -s "$PWD/data/raw" "$replay/data/raw"
cp presentation/AppPrivacy.pptx presentation/AppPrivacy.pdf "$replay/presentation/"
python -B src/verifica_base_privacy.py --input-dir "$replay/data/raw" \
  --output-dir "$replay/data/processed" --summary-dir "$replay/results/phase1"
python -B src/analizza_privacy_fase2.py --input-dir "$replay/data/raw" \
  --database "$replay/data/processed/base_privacy.sqlite" \
  --baseline "$replay/results/phase1/verifica_privacy.json" \
  --streaming-evidence docs/streaming_evidence.json --output-dir "$replay/results/phase2"
python -B src/analizza_distribuzione_linked.py --root "$replay" --output-dir "$replay/results/linked_distribution"
python -B src/analizza_clustering_privacy.py --root "$replay" --output "$replay/results/clustering"
python -B src/riepiloghi_coorti.py --root "$replay" --output "$replay/results/figure_inputs"
python -B src/riepiloghi_clustering.py --root "$replay" --output "$replay/results/figure_inputs"
APPPRIVACY_REPLAY_ROOT="$replay" python -B -m unittest discover -s tests -v
~~~

The replay generates SQLite, raw-data-dependent results and per-app assignments locally. The clustering audit records the inputs and outputs of each run, so audit digests depend on the input files used. Numeric libraries and their BLAS backends can introduce small differences in floating-point geometry. Scientific values with integral or categorical semantics are compared exactly. Projection checks use an absolute tolerance of 2 × 10⁻¹⁰.
