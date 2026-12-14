"""Regenerate text-layer invoices without extra dependencies."""
from pathlib import Path


def write_pdf(path: Path, rows: list[tuple[int, int, str]]) -> None:
    commands = ["BT /F1 11 Tf"]
    for x, y, text in rows:
        escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        commands.append(f"1 0 0 1 {x} {y} Tm ({escaped}) Tj")
    stream = "\n".join([*commands, "ET"]).encode("ascii")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>",
        f"<< /Length {len(stream)} >>\nstream\n".encode() + stream + b"\nendstream",
    ]
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, obj in enumerate(objects, 1):
        offsets.append(len(pdf))
        pdf.extend(f"{index} 0 obj\n".encode() + obj + b"\nendobj\n")
    xref = len(pdf)
    pdf.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010} 00000 n \n".encode())
    pdf.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    path.write_bytes(pdf)


if __name__ == "__main__":
    root = Path(__file__).parent
    write_pdf(root / "golden.pdf", [
        (48, 744, "NORTHLINE OFFICE SUPPLY"),
        (48, 720, "INVOICE INV-2024-010"),
        (48, 700, "Invoice date: 2024-10-12       Currency: USD"),
        (48, 664, "Description                     Qty     Unit price      Line total"),
        (48, 645, "Archival folders                  2         125.00          250.00"),
        (48, 627, "Desk lamp                         1          75.00           75.00"),
        (347, 586, "Subtotal       325.00"),
        (347, 568, "Tax             26.00"),
        (347, 550, "Grand total    351.00"),
    ])
    write_pdf(root / "messy.pdf", [
        (45, 752, "HARBORLIGHT STUDIO SUPPLY"),
        (350, 750, "Accounting copy / page 1"),
        (45, 731, "82 Dock Lane, Port Mason"),
        (332, 714, "Invoice no.   HLS-1042"),
        (45, 700, "Ship to: Cedar Street Gallery"),
        (312, 691, "Invoice date: 12th of Oct, 2024"),
        (45, 674, "PO: CSG-771"),
        (312, 670, "Due: 11th of Nov, 2024"),
        (45, 650, "All charges in USD"),
        (45, 612, "ITEM / DESCRIPTION"),
        (313, 612, "QTY      EACH         EXTENDED"),
        (45, 585, "Modular display plinth"),
        (313, 585, "  2     $499.75        $999.50"),
        (45, 570, "  finish: matte slate"),
        (45, 544, "LED track light kit"),
        (313, 544, "  1     $250.00        $250.00"),
        (45, 497, "Receiving: use east door"),
        (345, 486, "Subtotal       $1,249.50"),
        (345, 468, "Sales tax         $99.96"),
        (345, 447, "Grand total    $1,349.46"),
        (45, 388, "Separate prior invoice balance: $40.00"),
        (45, 366, "Include HLS-1042 on remittance."),
    ])
