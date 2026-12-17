# Presentation PDF export and verification

The approved [PowerPoint](../presentation/AppPrivacy.pptx) is the source. It contains manual changes. In the export examined for this release, PowerPoint omitted 11 SVG graphics and substituted Calibri for Inter. The alternative uses an isolated LibreOffice Impress profile and bundled Inter Regular and Bold. Impress renders the SVGs, including vector paths. For six images that Impress omits, the exporter takes the original PDF stream from the Office EMF container and places it at the rectangle specified in the slide. Those six images are on pages 8, 9, 11, 12, 14 and 24.

The exporter checks the SHA-256 of the supported PowerPoint before conversion. This exact revision requires a PDF text-width adjustment on pages 21 and 24. LibreOffice lays out their titles wider than the approved version, so the exporter adjusts horizontal text scaling on those two draws only, to approximately 84% in each case. The right edge is taken from the reviewed PowerPoint rendering. The text, font, point size and baseline come from the converted PDF. A different PowerPoint revision causes the exporter to stop before applying either correction.

## Dependencies and command

Use Python 3.12 and the packages pinned by the [validation requirements](../requirements-validation.txt). Install [LibreOffice](https://www.libreoffice.org/download/) and a build of [Poppler](https://poppler.freedesktop.org/) that provides `pdftoppm` on your PATH. On macOS with Homebrew, Poppler can be installed with `brew install poppler`. The exporter supplies a private fontconfig profile pointing to the project’s Inter files, so the LibreOffice build needs to honor `FONTCONFIG_FILE`. It checks embedded fonts during validation.

~~~sh
python -m pip install -c constraints-verified.txt -r requirements-validation.txt
python -B src/export_presentation_pdf.py
~~~

If `soffice` is outside PATH, pass its executable path explicitly. For a standard macOS application bundle this is typically:

~~~sh
python -B src/export_presentation_pdf.py \
  --soffice /Applications/LibreOffice.app/Contents/MacOS/soffice \
  --output build/AppPrivacy.pdf
~~~

The validated PDF defaults to `build/AppPrivacy.pdf`. The exporter generates it from the PowerPoint and reads the [approved PDF](../presentation/AppPrivacy.pdf) as a visual reference. The reference stays in `presentation/`. The exporter writes the destination only after successful validation. Change the official PDF and its digest as a separate review and release action.

## Validation and supported environment

Validation checks the PPTX hash and ZIP integrity, the 26-page count with notes excluded, the 17-graphic SVG/EMF inventory, Inter embedding and all 21 link destinations and annotation rectangles. Poppler renders all 26 pages at a maximum dimension of 1,000 pixels and compares them pixel for pixel with the approved PDF. This covers figure placement, text clipping and the appearance of the two adjusted titles. The PDF’s binary digest can differ because export metadata and PDF internals can vary.

The release was tested on macOS 27.2.1 arm64, CPython 3.12.16, LibreOfficeDev 26.8.0.0.alpha0 (build `2c87e51eeaa2b413ff4ae097b2705eea1995d8e5`) and Poppler 26.11.0. A missing executable or substituted font requires checking the local installation. A changed input hash or mismatched page requires reviewing the source revision, converter and reference before making a new release. No other LibreOffice build or platform has been verified for identical rendering.

Run `python -B src/verifica_presentazione.py presentation` to check the published link destinations independently. Availability of external sites is separate from checking the recorded links.
