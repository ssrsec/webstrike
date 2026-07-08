"""动态站点证书（思路与 ProxyInBrowser / 原 Go 版一致）。"""
from __future__ import annotations

import ssl
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID


def create_ca(cert_file: Path, key_file: Path) -> None:
    key = rsa.generate_private_key(public_exponent=65537, key_size=4096)
    subject = issuer = x509.Name(
        [x509.NameAttribute(NameOID.COMMON_NAME, "WebStrike Operator MITM CA")]
    )
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(datetime.now(timezone.utc))
        .not_valid_after(datetime.now(timezone.utc) + timedelta(days=3650))
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .add_extension(
            x509.KeyUsage(
                digital_signature=True,
                content_commitment=False,
                key_encipherment=True,
                data_encipherment=False,
                key_agreement=False,
                key_cert_sign=True,
                crl_sign=True,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        )
        .sign(key, hashes.SHA256())
    )
    cert_file.parent.mkdir(parents=True, exist_ok=True)
    cert_file.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_file.write_bytes(
        key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    cert_file.chmod(0o640)
    key_file.chmod(0o600)


def _load_ca_pair(cert_file: Path, key_file: Path) -> tuple[x509.Certificate, rsa.RSAPrivateKey]:
    cert_pem = cert_file.read_bytes()
    key_pem = key_file.read_bytes()
    ca_cert = x509.load_pem_x509_certificate(cert_pem)
    key = serialization.load_pem_private_key(key_pem, password=None)
    if not isinstance(key, rsa.RSAPrivateKey):
        raise TypeError("CA 私钥须为 RSA")
    return ca_cert, key


def _safe_host_filename(hostname: str) -> str:
    return "".join(c if c.isalnum() or c in ".-_" else "_" for c in hostname)[:200]


class HostCertFactory:
    """按主机名签发叶子证书并缓存到 certdir/cache。"""

    def __init__(self, ca_cert_path: Path, ca_key_path: Path, cert_dir: Path) -> None:
        self._ca_cert, self._ca_key = _load_ca_pair(ca_cert_path, ca_key_path)
        self._cache_dir = cert_dir / "cache"
        self._cache_dir.mkdir(parents=True, exist_ok=True)
        self._ssl_ctx: dict[str, ssl.SSLContext] = {}
        self._lock = threading.Lock()

    def ssl_context_for_host(self, hostname: str) -> ssl.SSLContext:
        # 多 CONNECT 并发同一 host 时，无锁会同时写 cache 下同一对 pem → KEY_VALUES_MISMATCH
        with self._lock:
            if hostname in self._ssl_ctx:
                return self._ssl_ctx[hostname]
            return self._ssl_context_for_host_locked(hostname)

    def _ssl_context_for_host_locked(self, hostname: str) -> ssl.SSLContext:
        if hostname in self._ssl_ctx:
            return self._ssl_ctx[hostname]
        leaf_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        now = datetime.now(timezone.utc)
        leaf_cert = (
            x509.CertificateBuilder()
            .subject_name(
                x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, hostname)])
            )
            .issuer_name(self._ca_cert.subject)
            .public_key(leaf_key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(minutes=5))
            .not_valid_after(now + timedelta(days=90))
            .add_extension(
                x509.SubjectAlternativeName([x509.DNSName(hostname)]),
                critical=False,
            )
            .add_extension(
                x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]),
                critical=False,
            )
            .add_extension(
                x509.KeyUsage(
                    digital_signature=True,
                    content_commitment=False,
                    key_encipherment=True,
                    data_encipherment=False,
                    key_agreement=False,
                    key_cert_sign=False,
                    crl_sign=False,
                    encipher_only=False,
                    decipher_only=False,
                ),
                critical=True,
            )
            .sign(self._ca_key, hashes.SHA256())
        )
        base = self._cache_dir / _safe_host_filename(hostname)
        cert_path = base.with_suffix(".crt.pem")
        key_path = base.with_suffix(".key.pem")
        cert_path.write_bytes(leaf_cert.public_bytes(serialization.Encoding.PEM))
        key_path.write_bytes(
            leaf_key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.PKCS8,
                encryption_algorithm=serialization.NoEncryption(),
            )
        )
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(str(cert_path), str(key_path))
        # 与 Go 版一致：仅 HTTP/1.1，减少 ALPN 协商差异
        ctx.set_alpn_protocols(["http/1.1"])
        self._ssl_ctx[hostname] = ctx
        return ctx
