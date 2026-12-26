"""Read an oriented PNG/JPEG/WebP with Pillow. Optional local QR comparison via zxing-cpp."""

import argparse
import json
import re
from pathlib import Path


def check():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("poster", type=Path)
    p.add_argument("--size", help="Required pixels, e.g. 1080x1440")
    p.add_argument(
        "--qr", type=Path, help="UTF-8 file containing one expected QR payload"
    )
    a = p.parse_args()
    try:
        from PIL import Image, ImageOps
    except ImportError:
        raise RuntimeError("Install Pillow for raster inspection")
    issues = []
    try:
        with Image.open(a.poster, formats=["PNG", "JPEG", "WEBP"]) as im:
            if im.width * im.height > 40000000 or getattr(im, "n_frames", 1) > 1:
                raise ValueError("Use one still up to 40 MP")
            image = ImageOps.exif_transpose(im).convert("RGBA")
    except Image.DecompressionBombError as e:
        raise ValueError(str(e))
    size = f"{image.width}x{image.height}"
    if a.size:
        if not re.fullmatch("[1-9][0-9]*x[1-9][0-9]*", a.size):
            raise ValueError("Use WIDTHxHEIGHT")
        if size != a.size:
            issues.append({"kind": "wrong_size", "expected": a.size})
    report = {"size": size, "issues": issues, "qr": "unchecked"}
    if a.qr:
        try:
            import zxingcpp
        except ImportError:
            raise RuntimeError("Install zxing-cpp for QR comparison")
        expected = a.qr.read_text(encoding="utf-8-sig").rstrip("\r\n")
        if not expected.strip() or "\n" in expected:
            raise ValueError("Expected one QR payload")
        bg = Image.new("RGBA", image.size, "white")
        bg.alpha_composite(image)
        codes = zxingcpp.read_barcodes(
            bg.convert("RGB"), formats=zxingcpp.BarcodeFormat.QRCode
        )
        report["qr"] = {
            "decoded": len(codes),
            "matches": sum(c.bytes == expected.encode() for c in codes),
        }
        if not codes:
            issues.append({"kind": "qr_not_decoded"})
        elif len(codes) != 1:
            issues.append({"kind": "multiple_codes"})
        elif not report["qr"]["matches"]:
            issues.append({"kind": "qr_mismatch"})
    return report


if __name__ == "__main__":
    import sys

    sys.stdout.reconfigure(encoding="utf-8")
    try:
        report = check()
    except (ValueError, OSError, RuntimeError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False))
        sys.exit(2)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    sys.exit(1 if report["issues"] else 0)
