from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import pymupdf as fitz

from vixipress_pdf import compress_pdf


class CompressPdfTests(unittest.TestCase):
    def make_pdf(self, path: Path) -> None:
        document = fitz.open()
        page = document.new_page(width=612, height=792)
        page.insert_text((72, 72), "VixiPress PDF test document", fontsize=18)
        page.draw_rect(fitz.Rect(72, 110, 540, 500), color=(0, 0, 0), width=2)
        document.save(path)
        document.close()

    def test_compresses_to_target_and_preserves_original(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            source = directory / "source.pdf"
            output = directory / "output.pdf"
            self.make_pdf(source)
            original_bytes = source.read_bytes()

            result = compress_pdf(source, output, max_bytes=200 * 1024)

            self.assertTrue(output.is_file())
            self.assertEqual(source.read_bytes(), original_bytes)
            self.assertTrue(result.reached_target)
            self.assertLessEqual(result.size_bytes, 200 * 1024)
            self.assertEqual(result.page_count, 1)

            with fitz.open(output) as compressed:
                self.assertEqual(len(compressed), 1)
                self.assertAlmostEqual(compressed[0].rect.width, 612)
                self.assertAlmostEqual(compressed[0].rect.height, 792)

    def test_refuses_to_overwrite_input(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            source = Path(temporary_directory) / "source.pdf"
            self.make_pdf(source)

            with self.assertRaises(ValueError):
                compress_pdf(source, source, max_bytes=200 * 1024)


if __name__ == "__main__":
    unittest.main()
