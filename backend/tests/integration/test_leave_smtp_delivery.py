"""Agent 02 outbox delivery over a real SMTP conversation (local sandbox).

No real credentials or recipients are used. A self-signed, in-process SMTP
server supports EHLO/STARTTLS/AUTH LOGIN/DATA and captures the delivered
message. The worker's real sender is exercised end-to-end.
"""

from __future__ import annotations

import datetime
import socketserver
import ssl
import threading
from datetime import timedelta
from pathlib import Path

import pytest

from app.services.leave_outbox_worker import run_once
from tests.leave_fixtures import seeded_repository


def _make_cert(tmp_path: Path):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = issuer = x509.Name(
        [x509.NameAttribute(NameOID.COMMON_NAME, "localhost")]
    )
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(datetime.datetime.now(datetime.timezone.utc) - timedelta(days=1))
        .not_valid_after(datetime.datetime.now(datetime.timezone.utc) + timedelta(days=1))
        .add_extension(
            x509.SubjectAlternativeName([x509.DNSName("localhost")]), critical=False
        )
        .sign(key, hashes.SHA256())
    )
    cert_file = tmp_path / "smtp_cert.pem"
    key_file = tmp_path / "smtp_key.pem"
    cert_file.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_file.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.TraditionalOpenSSL,
            serialization.NoEncryption(),
        )
    )
    return cert_file, key_file


class _SMTPHandler(socketserver.StreamRequestHandler):
    def handle(self) -> None:
        captured = self.server.captured  # type: ignore[attr-defined]
        self.wfile.write(b"220 localhost sandbox ESMTP\r\n")
        tls = False
        while True:
            line = self.rfile.readline()
            if not line:
                break
            cmd = line.decode("utf-8", "replace").strip()
            captured.setdefault("commands", []).append(cmd[:60])
            upper = cmd.upper()
            if upper.startswith("EHLO"):
                features = b"250-localhost\r\n250-STARTTLS\r\n250-AUTH LOGIN\r\n250 SIZE 10485760\r\n"
                self.wfile.write(features)
            elif upper.startswith("HELO"):
                self.wfile.write(b"250 localhost\r\n")
            elif upper.startswith("STARTTLS"):
                self.wfile.write(b"220 Ready to start TLS\r\n")
                self.wfile.flush()
                self.connection = self.server.ssl_context.wrap_socket(  # type: ignore[attr-defined]
                    self.connection, server_side=True
                )
                self.rfile = self.connection.makefile("rb")  # type: ignore[assignment]
                self.wfile = self.connection.makefile("wb")  # type: ignore[assignment]
                tls = True
            elif upper.startswith("AUTH"):
                parts = cmd.split()
                # smtplib may send the username as an initial response.
                if len(parts) > 2:
                    user_b64 = parts[2]
                else:
                    self.wfile.write(b"334 VXNlcm5hbWU6\r\n")
                    self.wfile.flush()
                    user_b64 = self.rfile.readline().decode("ascii", "replace").strip()
                self.wfile.write(b"334 UGFzc3dvcmQ6\r\n")
                self.wfile.flush()
                password_b64 = self.rfile.readline().decode("ascii", "replace").strip()
                import base64 as _b64

                def _decode(v: str) -> str:
                    try:
                        return _b64.b64decode(v + "=" * (-len(v) % 4)).decode("utf-8")
                    except Exception:
                        return v

                captured["auth"] = (_decode(user_b64), _decode(password_b64))
                self.wfile.write(b"235 Authentication successful\r\n")
            elif upper.startswith("MAIL FROM"):
                captured["from"] = cmd
                self.wfile.write(b"250 OK\r\n")
            elif upper.startswith("RCPT TO"):
                captured["to"] = cmd
                self.wfile.write(b"250 OK\r\n")
            elif upper.startswith("DATA"):
                self.wfile.write(b"354 End data with <CR><LF>.<CR><LF>\r\n")
                self.wfile.flush()
                data: list[str] = []
                while True:
                    row = self.rfile.readline()
                    if not row or row in (b".\r\n", b".\n"):
                        break
                    data.append(row.decode("utf-8", "replace"))
                captured["message"] = "".join(data)
                captured["tls"] = tls
                self.wfile.write(b"250 Message accepted\r\n")
            elif upper.startswith("QUIT"):
                self.wfile.write(b"221 Bye\r\n")
                break
            elif upper.startswith("RSET"):
                self.wfile.write(b"250 OK\r\n")
            else:
                self.wfile.write(b"250 OK\r\n")
            self.wfile.flush()


@pytest.fixture()
def smtp_sandbox(tmp_path):
    cert_file, key_file = _make_cert(tmp_path)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(str(cert_file), str(key_file))
    server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), _SMTPHandler)
    server.ssl_context = context  # type: ignore[attr-defined]
    server.captured = {}  # type: ignore[attr-defined]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield server, server.captured  # type: ignore[attr-defined]
    server.shutdown()
    server.server_close()
    thread.join(timeout=5)


def test_real_smtp_delivery_through_worker(smtp_sandbox, monkeypatch, tmp_path):
    server, captured = smtp_sandbox
    port = server.server_address[1]
    db = tmp_path / "smtp_outbox.db"
    monkeypatch.setenv("LEAVE_AGENT_DATABASE_URL", f"sqlite:///{db.as_posix()}")
    monkeypatch.setenv("SMTP_HOST", "127.0.0.1")
    monkeypatch.setenv("SMTP_PORT", str(port))
    monkeypatch.setenv("SMTP_EMAIL", "sandbox@example.test")
    monkeypatch.setenv("SMTP_PASSWORD", "sandbox-password")
    repo = seeded_repository(db, mode="simulation")
    with repo.session_scope() as session:
        repo.enqueue_outbox(
            "leave_request.approved",
            {
                "request_id": "req-smtp",
                "employee_email": "employee@example.test",
                "explanation": "Approved in sandbox",
            },
            session,
            event_id="evt-smtp-1",
        )

    result = run_once(repo, worker_id="smtp-worker", limit=1)
    assert result["delivered"] == 1
    assert repo.outbox_stats()["delivered"] == 1
    assert captured.get("tls") is True
    assert "employee@example.test" in captured.get("to", "")
    assert "sandbox@example.test" in captured.get("from", "")
    message = captured.get("message", "")
    assert "req-smtp" in message
    assert "Approved in sandbox" in message
    assert "sandbox-password" not in message
