"""Allowlist небольших SVG без исполняемого или внешнего содержимого."""

import re
import xml.etree.ElementTree as ET

NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", NS)
TAGS = {
    "svg",
    "g",
    "path",
    "rect",
    "circle",
    "ellipse",
    "line",
    "polyline",
    "polygon",
    "text",
    "tspan",
    "title",
    "desc",
}
ATTRS = {
    "viewBox",
    "width",
    "height",
    "x",
    "y",
    "x1",
    "y1",
    "x2",
    "y2",
    "cx",
    "cy",
    "rx",
    "ry",
    "r",
    "d",
    "points",
    "fill",
    "stroke",
    "stroke-width",
    "stroke-linecap",
    "stroke-linejoin",
    "opacity",
    "fill-opacity",
    "stroke-opacity",
    "transform",
    "font-size",
    "text-anchor",
    "font-weight",
}


def sanitize_svg(value: str) -> str:
    if len(value.encode()) > 32768 or re.search(r"<!|<\?", value):
        raise ValueError("Недопустимый размер или структура SVG")
    root = ET.fromstring(value)
    count = 0

    def visit(node, depth):
        nonlocal count
        count += 1
        if count > 100 or depth > 12:
            raise ValueError("SVG слишком сложный")
        tag = node.tag.removeprefix(f"{{{NS}}}")
        if tag not in TAGS or ("{" in node.tag and not node.tag.startswith(f"{{{NS}}}")):
            raise ValueError("Недопустимый элемент SVG")
        node.tag = f"{{{NS}}}{tag}"
        for key, value in node.attrib.items():
            if key not in ATTRS or re.search(
                r"url\s*\(|https?:|javascript:|data:|[<>]", value, re.I
            ):
                raise ValueError("Небезопасный атрибут SVG")
        for child in node:
            visit(child, depth + 1)

    if root.tag not in {"svg", f"{{{NS}}}svg"} or "viewBox" not in root.attrib:
        raise ValueError("Ожидается корневой SVG с viewBox")
    visit(root, 0)
    return ET.tostring(root, encoding="unicode")
