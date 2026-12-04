"""Test processes must never contact a provider, even when a mock is stale.

HTTP fixtures intercept the SDK transport before these socket entry points.
Loopback/bind resolution remains available for the existing browser mock server.
"""
import ipaddress
import socket
import httpx

_connect = socket.socket.connect
_connect_ex = socket.socket.connect_ex
_getaddrinfo = socket.getaddrinfo
_handle_request = httpx.HTTPTransport.handle_request


def _local(host, *, binding=False):
    if host == "localhost":
        return True
    try:
        address = ipaddress.ip_address(host)
        return address.is_loopback or (binding and address.is_unspecified)
    except ValueError:
        return False


def _guarded_connect(client, address):
    if isinstance(address, tuple) and _local(address[0]):
        return _connect(client, address)
    raise RuntimeError("External network is disabled in tests; use the offline HTTP transport")


def _guarded_connect_ex(client, address):
    if isinstance(address, tuple) and _local(address[0]):
        return _connect_ex(client, address)
    raise RuntimeError("External network is disabled in tests; use the offline HTTP transport")


def _guarded_getaddrinfo(host, *args, **kwargs):
    if host is None or _local(host, binding=True):
        return _getaddrinfo(host, *args, **kwargs)
    raise RuntimeError("External DNS is disabled in tests; use the offline HTTP transport")


def _guarded_request(transport, request):
    # Check the destination URL as well as sockets: a loopback proxy must not
    # turn a missed fixture into an external provider request.
    if _local(request.url.host):
        return _handle_request(transport, request)
    raise RuntimeError("External HTTP is disabled in tests; use the offline HTTP transport")


socket.socket.connect = _guarded_connect
socket.socket.connect_ex = _guarded_connect_ex
socket.getaddrinfo = _guarded_getaddrinfo
httpx.HTTPTransport.handle_request = _guarded_request
