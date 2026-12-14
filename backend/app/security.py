import ipaddress
import socket
from urllib.parse import urlsplit


class UrlRejected(ValueError):
    def __init__(self, user_message: str):
        super().__init__(user_message)
        self.user_message = user_message


def _is_unsafe(ip: ipaddress._BaseAddress) -> bool:
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_reserved
        or ip.is_multicast
        or ip.is_unspecified
    )


def validate_public_url(url: str, resolver=socket.getaddrinfo) -> str:
    url = (url or "").strip()
    if not url:
        raise UrlRejected("Cole o link de um vídeo.")
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https"):
        raise UrlRejected("Use um link que comece com http:// ou https://.")
    host = parts.hostname
    if not host:
        raise UrlRejected("O link não parece válido.")
    try:
        addresses = [ipaddress.ip_address(host)]
    except ValueError:
        try:
            infos = resolver(host, None)
        except OSError:
            raise UrlRejected("Não foi possível encontrar esse endereço.")
        addresses = [ipaddress.ip_address(info[4][0]) for info in infos]
    if not addresses or any(_is_unsafe(ip) for ip in addresses):
        raise UrlRejected("Esse endereço não é permitido.")
    return url
