"""
Windows ProactorEventLoop Accept Resilience Guard (`server/services/windows_proactor_resilience.py`).

Root Cause Prevented:
  On Windows (including Python 3.14), `asyncio.proactor_events.BaseProactorEventLoop._start_serving`
  runs an IOCP `AcceptEx` callback (`loop(f)`) that catches ANY `OSError` from `f.result()` and
  unconditionally calls `sock.close()` on the server's listening socket!
  When a client disconnects while queued in TCP backlog (e.g. during a brief CPU/GC pause), Windows
  completes `AcceptEx` with:
    - WinError 64   (ERROR_NETNAME_DELETED: "The specified network name is no longer available")
    - WinError 1236 (ERROR_CONNECTION_ABORTED)
    - WinError 10054 (WSAECONNRESET)
    - WinError 10053 (WSAECONNABORTED)
    - WinError 995  (ERROR_OPERATION_ABORTED, when not closing)
  Closing the listening socket kills port 8000 permanently while the Python/Uvicorn process stays alive!

This module patches `BaseProactorEventLoop._start_serving` (idempotently, win32-only) so transient
per-connection accept errors are absorbed and logged without closing the listening socket, and the
accept loop immediately re-arms `self._proactor.accept(sock)`.
"""

import asyncio
import errno
import logging
import sys
import time
from typing import Any, Set

logger = logging.getLogger("rehydrate")

# Per-client transient Windows accept errors that must NEVER close the server's listening socket.
TRANSIENT_ACCEPT_WINERRORS: Set[int] = {
    64,     # ERROR_NETNAME_DELETED ("The specified network name is no longer available")
    1236,   # ERROR_CONNECTION_ABORTED
    10053,  # WSAECONNABORTED
    10054,  # WSAECONNRESET
    10057,  # WSAENOTCONN
}

TRANSIENT_ACCEPT_ERRNOS: Set[int] = {
    errno.ECONNRESET,
    errno.ECONNABORTED,
    getattr(errno, "ENOTCONN", -1),
}

_guard_installed: bool = False
_transient_accept_error_count: int = 0
_last_transient_log_mono: float = 0.0


def is_transient_accept_oserror(exc: BaseException) -> bool:
    """Return True if `exc` is a transient per-client accept error (not a dead listening socket)."""
    if not isinstance(exc, OSError):
        return False
    winerr = getattr(exc, "winerror", None)
    if winerr in TRANSIENT_ACCEPT_WINERRORS:
        return True
    err_no = getattr(exc, "errno", None)
    if err_no in TRANSIENT_ACCEPT_ERRNOS:
        return True
    msg = str(exc).lower()
    if "winerror 64" in msg or "network name is no longer available" in msg:
        return True
    if "winerror 10054" in msg or "winerror 1236" in msg or "winerror 10053" in msg:
        return True
    return False


def get_proactor_guard_stats() -> dict[str, Any]:
    return {
        "installed": _guard_installed,
        "platform": sys.platform,
        "transient_accept_errors_absorbed": _transient_accept_error_count,
    }


def install_windows_proactor_accept_guard() -> bool:
    """
    Idempotently patch `asyncio.proactor_events.BaseProactorEventLoop._start_serving` on Windows
    so transient per-client `AcceptEx` errors (e.g. WinError 64) never close the listening socket.
    Returns True if the patch is active on this platform.
    """
    global _guard_installed
    if sys.platform != "win32":
        return False
    if _guard_installed:
        return True

    from asyncio import exceptions as asyncio_exceptions
    from asyncio import proactor_events
    from asyncio import trsock

    base_cls = proactor_events.BaseProactorEventLoop
    orig_start_serving = getattr(base_cls, "_start_serving", None)
    if orig_start_serving is None:
        return False

    def _resilient_start_serving(
        self,
        protocol_factory,
        sock,
        sslcontext=None,
        server=None,
        backlog=100,
        ssl_handshake_timeout=None,
        ssl_shutdown_timeout=None,
    ):
        def loop(f=None):
            global _transient_accept_error_count, _last_transient_log_mono
            try:
                if f is not None:
                    try:
                        conn, addr = f.result()
                    except OSError as accept_exc:
                        if (
                            is_transient_accept_oserror(accept_exc)
                            and not self.is_closed()
                            and sock.fileno() != -1
                        ):
                            _transient_accept_error_count += 1
                            now_m = time.monotonic()
                            if (now_m - _last_transient_log_mono) >= 15.0:
                                _last_transient_log_mono = now_m
                                logger.warning(
                                    "[ProactorGuard] Absorbed transient client accept error (%s; total=%d) — keeping listening socket open",
                                    accept_exc,
                                    _transient_accept_error_count,
                                )
                            # Immediately re-arm AcceptEx without closing `sock`!
                            if not self.is_closed() and sock.fileno() != -1:
                                next_f = self._proactor.accept(sock)
                                self._accept_futures[sock.fileno()] = next_f
                                next_f.add_done_callback(loop)
                            return
                        raise

                    if self._debug:
                        logger.debug("%r got a new connection from %r: %r", server, addr, conn)
                    protocol = protocol_factory()
                    if sslcontext is not None:
                        self._make_ssl_transport(
                            conn,
                            protocol,
                            sslcontext,
                            server_side=True,
                            extra={"peername": addr},
                            server=server,
                            ssl_handshake_timeout=ssl_handshake_timeout,
                            ssl_shutdown_timeout=ssl_shutdown_timeout,
                        )
                    else:
                        self._make_socket_transport(
                            conn,
                            protocol,
                            extra={"peername": addr},
                            server=server,
                        )
                if self.is_closed():
                    return
                f = self._proactor.accept(sock)
            except OSError as exc:
                if sock.fileno() != -1:
                    self.call_exception_handler(
                        {
                            "message": "Accept failed on a socket",
                            "exception": exc,
                            "socket": trsock.TransportSocket(sock),
                        }
                    )
                    sock.close()
                elif self._debug:
                    logger.debug("Accept failed on socket %r", sock, exc_info=True)
            except asyncio_exceptions.CancelledError:
                sock.close()
            else:
                self._accept_futures[sock.fileno()] = f
                f.add_done_callback(loop)

        self.call_soon(loop)

    base_cls._start_serving = _resilient_start_serving  # type: ignore[method-assign]
    _guard_installed = True
    logger.info("[ProactorGuard] Installed Windows ProactorEventLoop resilient accept guard (WinError 64/1236/10054 protected)")
    return True
