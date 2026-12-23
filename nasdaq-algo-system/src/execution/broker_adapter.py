"""Adaptador de bróker: NO IMPLEMENTADO a propósito. Durante el desarrollo nunca se envían órdenes reales.
La integración (Tradovate, Interactive Brokers, NinjaTrader) es la fase 12 y requiere validación en papel previa,
credenciales del usuario fuera del repositorio y su aprobación explícita."""


class BrokerAdapter:
    def place_order(self, *a, **k):
        raise PermissionError("Ejecución real desactivada: el sistema solo genera señales y opera en papel.")
