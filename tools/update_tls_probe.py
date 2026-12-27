"""Excluded loopback PKI for APP-UPDATE-TLS-A regression and Windows dispatch."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
import socket
import ssl
import tempfile

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec


def credentials(directory):
    now = datetime.now(timezone.utc)

    def issue(name, *, issuer=None, key=None, expired=False, host=None, usage=None):
        key = key or ec.generate_private_key(ec.SECP256R1())
        subject = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, name)])
        parent, signer = issuer or (None, key)
        certificate = (x509.CertificateBuilder().subject_name(subject)
                       .issuer_name(parent.subject if parent else subject).public_key(key.public_key())
                       .serial_number(x509.random_serial_number())
                       .not_valid_before(now - timedelta(days=3))
                       .not_valid_after(now + timedelta(days=-1 if expired else 3))
                       .add_extension(x509.BasicConstraints(ca=not host, path_length=None), critical=True)
                       .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False)
                       .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(signer.public_key()), critical=False)
                       .add_extension(x509.KeyUsage(True, False, False, False, False, not host, not host,
                                                    False, False), critical=True))
        if host:
            certificate = (certificate.add_extension(x509.SubjectAlternativeName([x509.DNSName(host)]), critical=False)
                           .add_extension(x509.ExtendedKeyUsage([usage or x509.ExtendedKeyUsageOID.SERVER_AUTH]),
                                          critical=False))
        return certificate.sign(signer, hashes.SHA256()), key

    root = issue('test root')
    other = issue('other root')
    valid = issue('intermediate', issuer=root)
    stale = issue('intermediate', issuer=other, key=valid[1], expired=True)
    leaf = issue('server', issuer=valid, host='api.github.com')
    key_path = directory / 'key.pem'
    chain_path = directory / 'chain.pem'

    def server(identity, chain):
        key_path.write_bytes(identity[1].private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                                      serialization.NoEncryption()))
        chain_path.write_bytes(b''.join(pair[0].public_bytes(serialization.Encoding.PEM) for pair in (identity, *chain)))
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(chain_path, key_path)
        return context

    def der(pair):
        return pair[0].public_bytes(serialization.Encoding.DER)

    return [der(root), der(other), der(stale), der(valid)], {
        'valid': server(leaf, [valid]),
        'expired-only': server(leaf, [stale]),
        'expired-leaf': server(issue('expired', issuer=valid, expired=True, host='api.github.com'), [valid]),
        'wrong-host': server(issue('alien', issuer=valid, host='example.invalid'), [valid]),
        'unknown': server(leaf, [valid]),
        'broken': server(leaf, [issue('intermediate', issuer=root)]),
        'wrong-purpose': server(issue('client', issuer=valid, host='api.github.com',
                                      usage=x509.ExtendedKeyUsageOID.CLIENT_AUTH), [valid]),
    }


@contextmanager
def laboratory():
    with tempfile.TemporaryDirectory() as name:
        certificates, servers = credentials(Path(name))
    yield certificates, servers


@contextmanager
def loopback(context):
    def serve():
        conn, _ = listener.accept()
        with conn:
            conn.settimeout(8)
            try:
                with context.wrap_socket(conn, server_side=True) as tls:
                    request = b''
                    while b'\r\n\r\n' not in request:
                        block = tls.recv(4096)
                        if not block or len(request) > 16384:
                            raise ValueError('Missing bounded HTTP request')
                        request += block
                    tls.sendall(b'HTTP/1.1 200 OK\r\nContent-Length: 2\r\nConnection: close\r\n\r\n[]')
                    return request
            except (ssl.SSLError, ConnectionResetError):
                return b''

    with socket.socket() as listener, ThreadPoolExecutor(max_workers=1) as pool:
        listener.bind(('127.0.0.1', 0))
        listener.settimeout(12)
        listener.listen(1)
        result = pool.submit(serve)
        yield listener.getsockname(), result
