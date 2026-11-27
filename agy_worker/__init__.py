"""AGY-Worker: Multi-backend delegation engine bundled with AGY-Hud."""

try:
    from agy_hud import __version__
except Exception:
    __version__ = "1.8.0"

__all__ = ["__version__"]
