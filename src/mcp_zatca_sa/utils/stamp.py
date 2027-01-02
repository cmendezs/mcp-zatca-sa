"""Cryptographic stamp: XAdES enveloped signature as ZATCA expects it.

The layout follows the signed samples of the ZATCA SDK 3.4.9. The signed
properties digest depends on the exact whitespace of the block, so the template
below must not be reformatted.

Keys are read from PEM bytes, used in memory and never returned.
"""

from __future__ import annotations

import base64
import hashlib
from datetime import datetime
from xml.sax.saxutils import escape

from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from lxml import etree
from mcp_einvoicing_core import load_pem_signing_material, sign_data

from mcp_zatca_sa.utils import qr
from mcp_zatca_sa.utils.hashing import invoice_digest
from mcp_zatca_sa.utils.xml import NS, nodes, parse, text, to_bytes

_SIG_ID = "urn:oasis:names:specification:ubl:signature:Invoice"
_XADES_NS = f' xmlns:xades="{NS["xades"]}"'
_DS_NS = f' xmlns:ds="{NS["ds"]}"'

_SIGNED_PROPERTIES = """<xades:SignedProperties Id="xadesSignedProperties">
                                    <xades:SignedSignatureProperties>
                                        <xades:SigningTime>{signing_time}</xades:SigningTime>
                                        <xades:SigningCertificate>
                                            <xades:Cert>
                                                <xades:CertDigest>
                                                    <ds:DigestMethod Algorithm="http://www.w3.org/2001/04/xmlenc#sha256"/>
                                                    <ds:DigestValue>{cert_digest}</ds:DigestValue>
                                                </xades:CertDigest>
                                                <xades:IssuerSerial>
                                                    <ds:X509IssuerName>{issuer}</ds:X509IssuerName>
                                                    <ds:X509SerialNumber>{serial}</ds:X509SerialNumber>
                                                </xades:IssuerSerial>
                                            </xades:Cert>
                                        </xades:SigningCertificate>
                                    </xades:SignedSignatureProperties>
                                </xades:SignedProperties>"""  # noqa: E501

_XPATH = "http://www.w3.org/TR/1999/REC-xpath-19991116"
_C14N11 = "http://www.w3.org/2006/12/xml-c14n11"
_SHA256 = "http://www.w3.org/2001/04/xmlenc#sha256"

_TRANSFORMS = (
    "".join(
        f'<ds:Transform Algorithm="{_XPATH}"><ds:XPath>not(//ancestor-or-self::{step})'
        "</ds:XPath></ds:Transform>"
        for step in (
            "ext:UBLExtensions",
            "cac:Signature",
            "cac:AdditionalDocumentReference[cbc:ID='QR']",
        )
    )
    + f'<ds:Transform Algorithm="{_C14N11}"/>'
)


def _b64_hex_sha256(data: str) -> str:
    """Base64 of the hex SHA-256, the encoding ZATCA uses for XAdES digests."""
    return base64.b64encode(hashlib.sha256(data.encode()).hexdigest().encode()).decode()


def signed_properties_digest(block: str) -> str:
    """Digest of the signed properties block, with its namespace declarations."""
    block = block.replace("\r\n", "\n")
    block = block.replace("<xades:SignedProperties ", f"<xades:SignedProperties{_XADES_NS} ", 1)
    for tag in ("DigestMethod", "DigestValue", "X509IssuerName", "X509SerialNumber"):
        block = block.replace(f"<ds:{tag}", f"<ds:{tag}{_DS_NS}")
    return _b64_hex_sha256(block)


def _extension(digest: str, props_digest: str, signature: str, cert: str, props: str) -> str:
    return f"""<ext:UBLExtensions xmlns:ext="{NS["ext"]}" xmlns:cbc="{NS["cbc"]}">
    <ext:UBLExtension>
        <ext:ExtensionURI>urn:oasis:names:specification:ubl:dsig:enveloped:xades</ext:ExtensionURI>
        <ext:ExtensionContent>
            <sig:UBLDocumentSignatures xmlns:sig="urn:oasis:names:specification:ubl:schema:xsd:CommonSignatureComponents-2" xmlns:sac="urn:oasis:names:specification:ubl:schema:xsd:SignatureAggregateComponents-2" xmlns:sbc="urn:oasis:names:specification:ubl:schema:xsd:SignatureBasicComponents-2">
                <sac:SignatureInformation>
                    <cbc:ID>urn:oasis:names:specification:ubl:signature:1</cbc:ID>
                    <sbc:ReferencedSignatureID>{_SIG_ID}</sbc:ReferencedSignatureID>
                    <ds:Signature xmlns:ds="{NS["ds"]}" Id="signature">
                        <ds:SignedInfo>
                            <ds:CanonicalizationMethod Algorithm="{_C14N11}"/>
                            <ds:SignatureMethod Algorithm="http://www.w3.org/2001/04/xmldsig-more#ecdsa-sha256"/>
                            <ds:Reference Id="invoiceSignedData" URI="">
                                <ds:Transforms>{_TRANSFORMS}</ds:Transforms>
                                <ds:DigestMethod Algorithm="{_SHA256}"/>
                                <ds:DigestValue>{digest}</ds:DigestValue>
                            </ds:Reference>
                            <ds:Reference Type="http://www.w3.org/2000/09/xmldsig#SignatureProperties" URI="#xadesSignedProperties">
                                <ds:DigestMethod Algorithm="{_SHA256}"/>
                                <ds:DigestValue>{props_digest}</ds:DigestValue>
                            </ds:Reference>
                        </ds:SignedInfo>
                        <ds:SignatureValue>{signature}</ds:SignatureValue>
                        <ds:KeyInfo>
                            <ds:X509Data>
                                <ds:X509Certificate>{cert}</ds:X509Certificate>
                            </ds:X509Data>
                        </ds:KeyInfo>
                        <ds:Object>
                            <xades:QualifyingProperties xmlns:xades="{NS["xades"]}" Target="signature">
                                {props}
                            </xades:QualifyingProperties>
                        </ds:Object>
                    </ds:Signature>
                </sac:SignatureInformation>
            </sig:UBLDocumentSignatures>
        </ext:ExtensionContent>
    </ext:UBLExtension>
</ext:UBLExtensions>"""  # noqa: E501


def stamp(
    xml: str | bytes,
    key_pem: bytes,
    cert_pem: bytes,
    password: bytes | None = None,
    signing_time: datetime | None = None,
) -> tuple[bytes, str, str]:
    """Sign an unsigned invoice. Returns the signed XML, invoice hash and QR payload."""
    root = parse(xml)
    if nodes(root, "ext:UBLExtensions|cac:Signature|cac:AdditionalDocumentReference[cbc:ID='QR']"):
        raise ValueError("The invoice already carries a signature or a QR code.")
    supplier = nodes(root, "cac:AccountingSupplierParty")
    if not supplier:
        raise ValueError("The invoice has no AccountingSupplierParty.")

    material = load_pem_signing_material(key_pem, cert_pem, password)
    key = material.private_key
    if not isinstance(key, ec.EllipticCurvePrivateKey) or key.curve.name != "secp256k1":
        raise ValueError("ZATCA requires an ECDSA key on the secp256k1 curve.")
    certificate = x509.load_der_x509_certificate(material.certificate_der)

    digest = invoice_digest(xml)
    digest_b64 = base64.b64encode(digest).decode()
    signature = base64.b64encode(sign_data(key, digest)).decode()
    cert_b64 = base64.b64encode(material.certificate_der).decode()
    props = _SIGNED_PROPERTIES.format(
        signing_time=(signing_time or datetime.now()).strftime("%Y-%m-%dT%H:%M:%S"),
        cert_digest=_b64_hex_sha256(cert_b64),
        issuer=escape(", ".join(rdn.rfc4514_string() for rdn in reversed(certificate.issuer.rdns))),
        serial=certificate.serial_number,
    )

    values = qr.invoice_values(xml)
    values[7] = signature.encode()
    values[8] = material.public_key_der
    values[9] = material.certificate_signature
    payload = qr.encode(values)

    cac, cbc = NS["cac"], NS["cbc"]
    reference = etree.Element(f"{{{cac}}}AdditionalDocumentReference")
    etree.SubElement(reference, f"{{{cbc}}}ID").text = "QR"
    attachment = etree.SubElement(reference, f"{{{cac}}}Attachment")
    binary = etree.SubElement(
        attachment, f"{{{cbc}}}EmbeddedDocumentBinaryObject", mimeCode="text/plain"
    )
    binary.text = payload
    marker = etree.Element(f"{{{cac}}}Signature")
    etree.SubElement(marker, f"{{{cbc}}}ID").text = _SIG_ID
    etree.SubElement(
        marker, f"{{{cbc}}}SignatureMethod"
    ).text = "urn:oasis:names:specification:ubl:dsig:enveloped:xades"
    # UBL order: document references, then ProjectReference, then Signature.
    (nodes(root, "cac:ProjectReference") or supplier)[0].addprevious(reference)
    supplier[0].addprevious(marker)
    extension = etree.fromstring(
        _extension(digest_b64, signed_properties_digest(props), signature, cert_b64, props)
    )
    root.insert(0, extension)

    signed = to_bytes(root)
    if invoice_digest(signed) != digest:
        raise RuntimeError("Signing changed the invoice hash.")
    return signed, digest_b64, payload


def verify(xml: str | bytes) -> list[str]:
    """Check the stamp of a signed invoice against itself.

    Returns a list of problems, empty when hashes, signature and QR agree,
    including the seller, time and totals of QR tags 1 to 5. The
    certificate is not validated against the ZATCA certificate authority.
    """
    data = xml.encode() if isinstance(xml, str) else xml
    root = parse(data)
    info = "ext:UBLExtensions//ds:Signature/"
    references = info + "ds:SignedInfo/ds:Reference"
    digest_b64 = text(root, references + "[@Id='invoiceSignedData']/ds:DigestValue")
    signature_b64 = text(root, info + "ds:SignatureValue")
    cert_b64 = text(root, info + "ds:KeyInfo/ds:X509Data/ds:X509Certificate")
    if not (digest_b64 and signature_b64 and cert_b64):
        return ["The invoice carries no cryptographic stamp."]

    problems: list[str] = []
    digest = invoice_digest(data)
    if base64.b64encode(digest).decode() != digest_b64:
        problems.append("The invoice hash does not match the signed digest.")
    try:
        der = base64.b64decode("".join(cert_b64.split()), validate=True)
        certificate = x509.load_der_x509_certificate(der)
        public = certificate.public_key()
        if not isinstance(public, ec.EllipticCurvePublicKey):
            return [*problems, "The certificate does not hold an elliptic curve key."]
        public.verify(
            base64.b64decode(signature_b64), base64.b64decode(digest_b64), ec.ECDSA(hashes.SHA256())
        )
    except InvalidSignature:
        problems.append("The signature does not verify with the embedded certificate.")
        return problems
    except ValueError:
        return [*problems, "The certificate or signature cannot be decoded."]

    cert_digest = text(root, info + "ds:Object//xades:CertDigest/ds:DigestValue")
    if cert_digest != _b64_hex_sha256("".join(cert_b64.split())):
        problems.append("The certificate digest does not match the certificate.")
    source = data.decode("utf-8-sig")
    start = source.find("<xades:SignedProperties")
    end = source.find("</xades:SignedProperties>")
    expected = text(root, references + "[@URI='#xadesSignedProperties']/ds:DigestValue")
    block = source[start : end + len("</xades:SignedProperties>")]
    if start < 0 or end < 0 or signed_properties_digest(block) != expected:
        problems.append("The signed properties digest does not match.")

    try:
        values = qr.decode(qr.embedded(data))
    except ValueError:
        return [*problems, "The QR code is missing or cannot be decoded."]
    spki = public.public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    checks = {6: digest_b64.encode(), 7: signature_b64.encode(), 8: spki}
    if text(root, "cbc:InvoiceTypeCode/@name").startswith("02"):
        checks[9] = certificate.signature
    for tag, value in checks.items():
        if values.get(tag) != value:
            problems.append(f"QR tag {tag} does not match the stamp.")
    return problems + qr.mismatches(data, values)
