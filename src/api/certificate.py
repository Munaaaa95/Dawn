"""Make the certificate that phone mode needs: python src/api/certificate.py 192.168.1.67

Phones only allow the camera on an https page. This certificate is made on this computer and is not known to
phones, so they show a warning the first time. Files go to data/app (ignored by git); never share dawn-key.pem.
"""
import ipaddress
import sys
from datetime import datetime, timedelta, timezone

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

from accounts import FOLDER

DAYS = 365


def still_good(path, address):
    if not path.exists() or not path.with_name("dawn-key.pem").exists():
        return False
    cert = x509.load_pem_x509_certificate(path.read_bytes())
    names = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    return (address in names.get_values_for_type(x509.IPAddress)
            and cert.not_valid_after_utc > datetime.now(timezone.utc) + timedelta(days=7))


def make(address, folder=FOLDER):
    address, path = ipaddress.ip_address(address), folder / "dawn-cert.pem"
    if still_good(path, address):
        return path
    folder.mkdir(parents=True, exist_ok=True)
    key = ec.generate_private_key(ec.SECP256R1())
    name, now = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Dawn on this computer")]), datetime.now(timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(days=1)).not_valid_after(now + timedelta(days=DAYS))
            .add_extension(x509.SubjectAlternativeName([x509.IPAddress(address), x509.DNSName("localhost")]), False)
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), True)
            .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), False)
            .sign(key, hashes.SHA256()))
    path.with_name("dawn-key.pem").write_bytes(key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    return path


if __name__ == "__main__":
    print(make(sys.argv[1]))
