"""Write a :class:`~san.ptnet.PTNet` as PNML (P/T net grammar), importable by TAPAAL.

PNML P/T nets have no read arcs, so a read arc (p, t) is written as the self-loop
p -> t -> p with weight 1 (merged with any existing arcs between p and t).
"""

from __future__ import annotations

import math
import xml.etree.ElementTree as ET
from pathlib import Path

from san.ptnet import PTNet

PTNET_TYPE = "http://www.pnml.org/version-2009/grammar/ptnet"


def _text(parent: ET.Element, tag: str, value: str) -> None:
    ET.SubElement(ET.SubElement(parent, tag), "text").text = value


def _position(parent: ET.Element, x: int, y: int) -> None:
    g = ET.SubElement(parent, "graphics")
    ET.SubElement(g, "position", x=str(x), y=str(y))


def to_pnml(net: PTNet) -> ET.ElementTree:
    root = ET.Element("pnml", xmlns="http://www.pnml.org/version-2009/grammar/pnml")
    xnet = ET.SubElement(root, "net", id=net.name, type=PTNET_TYPE)
    _text(xnet, "name", net.name)
    page = ET.SubElement(xnet, "page", id="page0")

    # Simple grid layout: places on the left block, transitions on the right.
    cols = max(1, math.ceil(math.sqrt(len(net.places) + len(net.transitions))))
    for n, (p, tokens) in enumerate(net.places.items()):
        el = ET.SubElement(page, "place", id=p)
        _text(el, "name", p)
        _position(el, 100 + 150 * (n % cols), 100 + 150 * (n // cols))
        if tokens:
            _text(el, "initialMarking", str(tokens))
    offset = 100 + 150 * (math.ceil(len(net.places) / cols) + 1)
    for n, t in enumerate(net.transitions):
        el = ET.SubElement(page, "transition", id=t)
        _text(el, "name", t)
        _position(el, 100 + 150 * (n % cols), offset + 150 * (n // cols))

    arc_no = 0
    for t in net.transitions:
        pre = dict(net.pre[t])
        post = dict(net.post[t])
        for p in net.read[t]:
            pre[p] = pre.get(p, 0) + 1
            post[p] = post.get(p, 0) + 1
        for src, dst, w in [(p, t, w) for p, w in pre.items()] + [(t, p, w) for p, w in post.items()]:
            el = ET.SubElement(page, "arc", id=f"a{arc_no}", source=src, target=dst)
            arc_no += 1
            if w != 1:
                _text(el, "inscription", str(w))

    tree = ET.ElementTree(root)
    ET.indent(tree, space="  ")
    return tree


def write_pnml(net: PTNet, path: str | Path) -> None:
    to_pnml(net).write(str(path), encoding="utf-8", xml_declaration=True)
