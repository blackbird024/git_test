"""Especificaciones de contrato (CME). Valores públicos; verificar con el bróker antes de operar."""
from dataclasses import dataclass


@dataclass(frozen=True)
class ContractSpec:
    symbol: str
    tick_size: float
    tick_value: float          # USD por tick

    @property
    def point_value(self) -> float:
        return self.tick_value / self.tick_size


SPECS = {
    "MNQ": ContractSpec("MNQ", 0.25, 0.50),   # 2 USD por punto
    "NQ": ContractSpec("NQ", 0.25, 5.00),     # 20 USD por punto
}
