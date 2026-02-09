"""
DXF generation utilities (engineering export).

We generate lightweight DXF outputs from the same parametric primitives used for SVG
rendering. Units are meters unless otherwise specified.
"""

from __future__ import annotations

import io
from typing import Any, Iterable

try:
    import ezdxf  # type: ignore
except ModuleNotFoundError:  # optional in some local dev envs; required in Docker images
    ezdxf = None  # type: ignore[assignment]

LAYER_CURB = "LAYER_CURB"
LAYER_STRIPING = "LAYER_STRIPING"
LAYER_STOPBAR = "LAYER_STOPBAR"
LAYER_PAVEMENT = "LAYER_PAVEMENT"
LAYER_ANNOTATION = "LAYER_ANNOTATION"


def _ensure_layers(doc: Any) -> None:
    # Idempotent layer creation.
    for name, color in (
        (LAYER_PAVEMENT, 8),     # gray
        (LAYER_CURB, 7),         # white
        (LAYER_STRIPING, 2),     # yellow
        (LAYER_STOPBAR, 1),      # red
        (LAYER_ANNOTATION, 3),   # green
    ):
        if name not in doc.layers:
            doc.layers.new(name=name, dxfattribs={"color": color})


def _layer_for_primitive(prim: dict[str, Any]) -> str:
    # Default conservative mapping.
    explicit = prim.get("layer")
    if isinstance(explicit, str) and explicit.strip():
        return explicit.strip()

    if prim.get("type") == "text":
        return LAYER_ANNOTATION
    return LAYER_PAVEMENT


def build_dxf_from_primitives(
    primitives: Iterable[dict[str, Any]],
    *,
    units: str = "m",
) -> bytes:
    """
    Convert recorded SVG primitives (cartesian x/y) to a DXF file.

    Supported primitive types: line, polyline, circle, arc, rect, text.
    """
    if ezdxf is None:
        raise RuntimeError("DXF export requires 'ezdxf' (missing dependency).")

    doc = ezdxf.new(dxfversion="R2018")
    try:
        # "m" is common for engineering drawings; keep unit hint best-effort.
        if units.lower().startswith("m"):
            doc.units = ezdxf.units.M  # type: ignore[attr-defined]
    except Exception:
        pass

    _ensure_layers(doc)
    msp = doc.modelspace()

    for prim in primitives:
        if not isinstance(prim, dict):
            continue
        ptype = prim.get("type")
        layer = _layer_for_primitive(prim)

        try:
            if ptype == "line":
                x1 = float(prim["x1"]); y1 = float(prim["y1"])
                x2 = float(prim["x2"]); y2 = float(prim["y2"])
                msp.add_line((x1, y1), (x2, y2), dxfattribs={"layer": layer})
            elif ptype == "polyline":
                pts = prim.get("points") or []
                points = []
                for item in pts:
                    if isinstance(item, (list, tuple)) and len(item) >= 2:
                        points.append((float(item[0]), float(item[1])))
                if len(points) >= 2:
                    closed = bool(prim.get("closed"))
                    msp.add_lwpolyline(points, close=closed, dxfattribs={"layer": layer})
            elif ptype == "rect":
                x = float(prim["x"]); y = float(prim["y"])
                w = float(prim["width"]); h = float(prim["height"])
                points = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
                msp.add_lwpolyline(points, close=True, dxfattribs={"layer": layer})
            elif ptype == "circle":
                cx = float(prim["cx"]); cy = float(prim["cy"]); r = float(prim["r"])
                if r > 0:
                    msp.add_circle((cx, cy), r, dxfattribs={"layer": layer})
            elif ptype == "arc":
                cx = float(prim["cx"]); cy = float(prim["cy"]); r = float(prim["r"])
                start = float(prim.get("start_angle", 0.0))
                end = float(prim.get("end_angle", 0.0))
                if r > 0:
                    msp.add_arc((cx, cy), r, start_angle=start, end_angle=end, dxfattribs={"layer": layer})
            elif ptype == "text":
                x = float(prim["x"]); y = float(prim["y"])
                text = str(prim.get("text") or "").strip()
                if not text:
                    continue
                rotation = float(prim.get("rotation") or 0.0)
                # Default text height in meters (conceptual drawings, not IFC-grade).
                msp.add_text(
                    text,
                    dxfattribs={"layer": layer, "height": 2.5, "rotation": rotation},
                ).set_pos((x, y), align="MIDDLE_CENTER")
        except Exception:
            # Skip malformed primitives rather than failing the export.
            continue

    buf = io.BytesIO()
    doc.write(buf)
    return buf.getvalue()
