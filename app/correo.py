"""Envío del informe. La respuesta del destinatario vuelve al buzón remitente."""

from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr
from pathlib import Path

from app.config import Config


def enviar(cfg: Config, destinatarios: list[str], asunto: str, html: str, texto: str, pdfs: list[Path]) -> None:
    if not cfg.smtp_listo:
        raise RuntimeError(
            "Falta SMTP_HOST, SMTP_USER o SMTP_PASSWORD en .env. "
            "El informe quedó guardado y no se envió."
        )
    if not destinatarios:
        raise RuntimeError(
            "No hay destinatarios. Copia destinatarios.example.txt a destinatarios.txt y agrega los correos."
        )

    mensaje = EmailMessage()
    mensaje["Subject"] = asunto
    mensaje["From"] = formataddr((cfg.smtp_from_name, cfg.smtp_from))
    mensaje["To"] = ", ".join(destinatarios)
    mensaje["Reply-To"] = cfg.smtp_from
    mensaje.set_content(texto)
    mensaje.add_alternative(html, subtype="html")
    for pdf in pdfs:
        mensaje.add_attachment(
            pdf.read_bytes(),
            maintype="application",
            subtype="pdf",
            filename=pdf.name,
        )

    if cfg.smtp_port == 465 and not cfg.smtp_use_tls:
        contexto = ssl.create_default_context()
        with smtplib.SMTP_SSL(cfg.smtp_host, cfg.smtp_port, context=contexto, timeout=40) as smtp:
            smtp.login(cfg.smtp_user, cfg.smtp_password)
            smtp.send_message(mensaje)
        return

    with smtplib.SMTP(cfg.smtp_host, cfg.smtp_port, timeout=40) as smtp:
        smtp.ehlo()
        if cfg.smtp_use_tls:
            smtp.starttls(context=ssl._create_unverified_context())
            smtp.ehlo()
        else:
            smtp.starttls(context=ssl.create_default_context())
            smtp.ehlo()
        smtp.login(cfg.smtp_user, cfg.smtp_password)
        smtp.send_message(mensaje)
