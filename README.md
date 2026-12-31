# VixiPress PDF

Shrink an image-heavy PDF below an upload limit — **locally**, without sending private documents to an online compressor.

VixiPress PDF was built for the familiar problem of a transcript, lease, scanned form, or other document being slightly too large for an application portal. Too many “free PDF compressor” sites ask people to upload sensitive files, then hide the result behind ads, accounts, watermarks, subscriptions, or worse. This does the job on your own computer.

It renders each page as a JPEG, progressively lowering resolution and JPEG quality until the rebuilt PDF fits under the target size or reaches the smallest built-in setting.

VixiPress PDF is the first tool under the **VixiPress** name. It may remain a single focused utility, or it may grow into a small family of local, open-source document tools if contributors want to take it there. Either way, the rule stays the same: your documents stay on your computer.

## Features

- Simple desktop GUI
- Local-only processing; no uploads, accounts, telemetry, or tracking
- Configurable target size in KiB
- Grayscale mode for smaller document files
- Optional color mode
- Progress reporting and cancellation
- Password prompt for protected PDFs
- Optional drag-and-drop when `tkinterdnd2` is installed
- Command-line mode for scripting
- Original file is never modified

## Important limitation

The compressed copy is image-based. Selectable text, links, form fields, annotations, and digital signatures are not preserved. Keep the original file, especially for signed or official documents.

VixiPress PDF works best on scanned and image-heavy PDFs. A text-native PDF may become larger or less useful if it is flattened into page images, so compare the result before submitting it anywhere.

## Windows download

Tagged releases include `VixiPress-PDF-Windows.zip`, containing a portable `VixiPress PDF` folder. It does not need Python installed and does not need to be installed itself: unzip it, open the folder, and run `VixiPress PDF.exe`. Keep the `_internal` folder beside the executable; it contains the bundled runtime and libraries.

The executable is not code-signed yet, so Windows SmartScreen may warn that it is from an unknown publisher. Download it only from this repository's Releases page and verify the accompanying SHA-256 checksum if you want to confirm the file was not altered.

## Install from source

Python 3.10 or newer is recommended.

Clone the repository, then install the dependencies:

```powershell
py -m pip install -r requirements.txt
```

On macOS or Linux, use `python3` instead of `py`:

```bash
python3 -m pip install -r requirements.txt
```

Optional drag-and-drop support:

```powershell
py -m pip install tkinterdnd2
```

## Run the GUI

```powershell
py vixipress_pdf.py
```

Choose a PDF, set the target size, and click **Compress PDF**. The default target is 950 KiB, safely below a typical 1 MB upload limit.

## Command-line use

```powershell
py vixipress_pdf.py transcript.pdf transcript-small.pdf --max-kb 950
```

Keep color instead of converting to grayscale:

```powershell
py vixipress_pdf.py document.pdf document-small.pdf --max-kb 950 --color
```

## How it works

Many oversized document PDFs are already collections of high-resolution page images. VixiPress PDF tries a sequence of settings, starting at 200 DPI and stepping down through lower resolutions and JPEG qualities. Grayscale pages also have near-white background pixels pushed to pure white, which helps JPEG compression around light watermarks and scanner noise.

## Privacy

Compression happens on your computer. VixiPress PDF does not upload documents, contact a server, or include analytics.

## Development

Run the tests with:

```bash
python -m unittest discover -s tests -v
```

Contributions are welcome. Please do not attach private documents to issues or pull requests; use a synthetic PDF that demonstrates the problem.

### Build the Windows executable

On Windows, run:

```powershell
.\build-windows.ps1
```

That installs the runtime and build dependencies, runs the tests, uses PyInstaller in one-folder mode to create `dist\VixiPress PDF`, and packages that folder with the license and notices as `release\VixiPress-PDF-Windows.zip`, creates `release\VixiPress-PDF-Source.zip` from the tracked source files, and writes SHA-256 checksums for both.

GitHub Actions also builds the portable one-folder executable on a Windows runner. Maintainers can run the **Build Windows executable** workflow manually, or push a version tag such as `v0.0.1` to publish the Windows zip, a compressed source-code zip, and checksums on the Releases page.

## License

VixiPress PDF is free software licensed under the **GNU Affero General Public License v3.0 only** (`AGPL-3.0-only`). See [LICENSE](LICENSE).

The AGPL is a share-alike license: if you distribute a modified version, or let people interact with a modified version over a network, you must make the corresponding source code available under the same license. That is deliberate. Nobody should be able to take this local privacy tool, wrap it in a closed upload site, and recreate the problem it was built to avoid.

Third-party components remain under their own licenses. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
