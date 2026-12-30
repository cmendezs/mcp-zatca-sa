"""Namespaces and small XML helpers."""

from __future__ import annotations

from lxml import etree
from mcp_einvoicing_core.xml_utils import safe_fromstring

NS = {
    "ubl": "urn:oasis:names:specification:ubl:schema:xsd:Invoice-2",
    "cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
    "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
    "ext": "urn:oasis:names:specification:ubl:schema:xsd:CommonExtensionComponents-2",
    "ds": "http://www.w3.org/2000/09/xmldsig#",
    "xades": "http://uri.etsi.org/01903/v1.3.2#",
}


def parse(xml: str | bytes) -> etree._Element:
    """Parse untrusted XML with entity and network access disabled."""
    return safe_fromstring(xml.encode() if isinstance(xml, str) else xml)


def text(element: etree._Element, path: str) -> str:
    """String value of the first match of *path*, stripped. Empty when absent."""
    return str(element.xpath(f"string({path})", namespaces=NS)).strip()


def nodes(element: etree._Element, path: str) -> list[etree._Element]:
    """Elements matching *path*."""
    return list(element.xpath(path, namespaces=NS))  # type: ignore[arg-type]


def drop(element: etree._Element) -> None:
    """Remove *element* and keep the text that follows it, as an XPath filter would."""
    parent = element.getparent()
    assert parent is not None
    previous = element.getprevious()
    tail = element.tail or ""
    if previous is not None:
        previous.tail = (previous.tail or "") + tail
    else:
        parent.text = (parent.text or "") + tail
    parent.remove(element)


def to_bytes(root: etree._Element) -> bytes:
    """Serialise without reformatting, so that the invoice hash stays stable."""
    return bytes(etree.tostring(root, xml_declaration=True, encoding="UTF-8"))
