"""A sheet of a report's cited frames, in time order, each labelled with its citation id (and camera on a site):
for reading a report against what its frames show (OMNI-1406, OMNI-1408).

Run inside the reporter container; it writes one JPEG per report:

    docker compose exec -T reporter uv run --package omnisight-reporter python - 24 25 < scripts/report_frame_sheet.py
    docker cp phase-b-reporter-1:/tmp/sheet_24.jpg .
"""

import argparse
import os

from PIL import Image, ImageDraw
from reporter.settings import settings
from sqlalchemy import create_engine, text

ROWS = text("""
    SELECT rc.cite_id, s.frame_path, m.position, rc.timestamp_s + COALESCE(m.offset_s, 0) AS t
    FROM report_citations rc JOIN segments s ON s.id = rc.segment_id
    LEFT JOIN site_members m ON m.video_id = rc.video_id OR m.camera_id = rc.camera_id
    WHERE rc.report_id = :r ORDER BY t, m.position
""")
W, H, LABEL = 448, 252, 22


def sheet(rows, out_path: str) -> None:
    image = Image.new("RGB", (W * 4, (H + LABEL) * ((len(rows) + 3) // 4)), "white")
    draw = ImageDraw.Draw(image)
    for i, row in enumerate(rows):
        path = row.frame_path if os.path.isabs(row.frame_path) else os.path.join("/data", row.frame_path)
        frame = Image.open(path).convert("RGB")
        frame.thumbnail((W, H))
        x, y = (i % 4) * W, (i // 4) * (H + LABEL)
        image.paste(frame, (x, y + LABEL))
        camera = f"camera {row.position}  " if row.position is not None else ""
        draw.text((x + 4, y + 4), f"{camera}{row.cite_id}", fill="black")
    image.save(out_path, quality=85)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("reports", type=int, nargs="+")
    parser.add_argument("--out", default="/tmp")
    args = parser.parse_args()
    engine = create_engine(settings.database_url)
    with engine.connect() as conn:
        for report_id in args.reports:
            rows = conn.execute(ROWS, {"r": report_id}).all()
            sheet(rows, os.path.join(args.out, f"sheet_{report_id}.jpg"))
            print(report_id, len(rows))


if __name__ == "__main__":
    main()
