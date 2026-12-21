"""Carga y validación de configuración.

Regla de diseño: ningún parámetro de estrategia, riesgo, stop loss, take profit o
costes tiene valor por defecto. Si falta (``null``) la validación lo reporta como
PENDIENTE y el motor se niega a ejecutar.
"""
from __future__ import annotations

import json
from typing import Any, Iterable

COMPONENTS = ("valid_high", "idm", "poi", "premium_zone")
EVENT_TYPES = ("idm_sweep", "poi_touch", "poi_mitigation")
INVALIDATION_RULES = ("close_above_valid_high", "wick_above_valid_high",
                      "close_above_poi_high", "wick_above_poi_high")


class ConfigError(Exception):
    def __init__(self, issues: list[str]):
        self.issues = issues
        super().__init__("Configuración incompleta o inválida:\n  - " + "\n  - ".join(issues))


def load_config(path: str) -> dict:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def get(cfg: dict, path: str, default: Any = None) -> Any:
    cur: Any = cfg
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return default
        cur = cur[part]
    return cur


class _Validator:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.issues: list[str] = []

    def _pending(self, path: str, desc: str) -> None:
        self.issues.append(f"PENDIENTE {path}: {desc}")

    def choice(self, path: str, choices: Iterable[str], desc: str):
        choices = tuple(choices)
        v = get(self.cfg, path)
        if v is None:
            self._pending(path, f"{desc} Opciones: {', '.join(choices)}")
            return None
        if v not in choices:
            self.issues.append(f"INVÁLIDO {path}={v!r}. Opciones: {', '.join(choices)}")
            return None
        return v

    def boolean(self, path: str, desc: str):
        v = get(self.cfg, path)
        if v is None:
            self._pending(path, f"{desc} (true/false)")
            return None
        if not isinstance(v, bool):
            self.issues.append(f"INVÁLIDO {path}={v!r}: debe ser true/false")
            return None
        return v

    def integer(self, path: str, desc: str, minimum: int | None = None, maximum: int | None = None):
        v = get(self.cfg, path)
        if v is None:
            self._pending(path, f"{desc} (entero"
                          + (f" >= {minimum}" if minimum is not None else "")
                          + (f" <= {maximum}" if maximum is not None else "") + ")")
            return None
        if isinstance(v, bool) or not isinstance(v, int):
            self.issues.append(f"INVÁLIDO {path}={v!r}: debe ser entero")
            return None
        if (minimum is not None and v < minimum) or (maximum is not None and v > maximum):
            self.issues.append(f"INVÁLIDO {path}={v!r}: fuera de rango [{minimum}, {maximum}]")
            return None
        return v

    def number(self, path: str, desc: str, gt: float | None = None, ge: float | None = None,
               lt: float | None = None, le: float | None = None):
        v = get(self.cfg, path)
        rng = " ".join(s for s in [f"> {gt}" if gt is not None else "", f">= {ge}" if ge is not None else "",
                                   f"< {lt}" if lt is not None else "", f"<= {le}" if le is not None else ""] if s)
        if v is None:
            self._pending(path, f"{desc} (número {rng})".replace(" )", ")"))
            return None
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            self.issues.append(f"INVÁLIDO {path}={v!r}: debe ser numérico")
            return None
        bad = ((gt is not None and not v > gt) or (ge is not None and not v >= ge)
               or (lt is not None and not v < lt) or (le is not None and not v <= le))
        if bad:
            self.issues.append(f"INVÁLIDO {path}={v!r}: debe cumplir {rng}")
            return None
        return v

    def subset(self, path: str, choices: Iterable[str], desc: str, allow_empty: bool):
        choices = tuple(choices)
        v = get(self.cfg, path)
        if v is None:
            self._pending(path, f"{desc} Lista con valores de: {', '.join(choices)}"
                          + (" (lista vacía permitida)" if allow_empty else ""))
            return None
        if not isinstance(v, list) or any(x not in choices for x in v) or len(set(v)) != len(v):
            self.issues.append(f"INVÁLIDO {path}={v!r}: lista sin repetidos de {', '.join(choices)}")
            return None
        if not v and not allow_empty:
            self.issues.append(f"INVÁLIDO {path}: no puede estar vacía")
            return None
        return v


def needed_components(cfg: dict) -> set[str]:
    """Componentes H4 que otras reglas configuradas necesitan implícitamente."""
    need: set[str] = set()
    seq = get(cfg, "h4.enabling_events.sequence") or []
    if "idm_sweep" in seq:
        need.add("idm")
    if "poi_touch" in seq or "poi_mitigation" in seq:
        need.add("poi")
    sl = get(cfg, "risk.stop_loss.type")
    if sl == "h4_valid_high":
        need.add("valid_high")
    if sl == "h4_poi_high":
        need.add("poi")
    if get(cfg, "h4.structure.bullish_break_reference") == "valid_high":
        need.add("valid_high")
    if get(cfg, "h4.incentive.enabled") is True and get(cfg, "h4.incentive.entry_must_be_in_premium") is True:
        need.add("premium_zone")
    for rule in get(cfg, "h4.invalidation_rules") or []:
        need.add("valid_high" if rule.endswith("valid_high") else "poi")
    return need


def required_components(cfg: dict) -> set[str]:
    """Componentes obligatorios para declarar H4 listo (configurados + implícitos)."""
    return set(get(cfg, "h4.required_components") or []) | needed_components(cfg)


def computed_components(cfg: dict) -> set[str]:
    """Componentes que se calculan (obligatorios o con método configurado)."""
    comps = required_components(cfg)
    if get(cfg, "h4.valid_high.method"):
        comps.add("valid_high")
    if get(cfg, "h4.idm.method"):
        comps.add("idm")
    if get(cfg, "h4.poi.type"):
        comps.add("poi")
    if get(cfg, "h4.incentive.enabled") is True:
        comps.add("premium_zone")
    # dependencias de cálculo
    if "premium_zone" in comps or "poi" in comps:
        comps.add("valid_high")
    if "idm" in comps and get(cfg, "h4.idm.method") == "last_internal_swing_high_between_valid_high_and_bos":
        comps.add("valid_high")
    return comps


def validate(cfg: dict) -> list[str]:
    """Devuelve la lista de parámetros pendientes/invalidos. Lista vacía = OK."""
    v = _Validator(cfg)

    # ---------------- datos
    v.choice("data.timestamp_refers_to", ("open", "close"),
             "¿La marca de tiempo del CSV es la apertura o el cierre de la vela?")
    src = v.choice("data.h4_source", ("resample", "file"),
                   "Origen de las velas H4: remuestrear M15 o fichero H4 propio.")
    if src == "resample":
        v.integer("data.h4_resample_offset_minutes",
                  "Desfase en minutos del inicio de cada vela H4 respecto a 00:00 de la zona horaria de los datos (alineación del broker).",
                  minimum=0, maximum=239)

    # ---------------- estructura H4
    for side in ("swing_left", "swing_right"):
        v.integer(f"h4.structure.{side}", f"Velas a la {'izquierda' if side == 'swing_left' else 'derecha'} para confirmar un swing H4 (fractal).", minimum=1)
    v.choice("h4.structure.tie_rule", ("strict", "non_strict"), "Tratamiento de máximos/mínimos iguales en swings H4.")
    v.choice("h4.structure.break_source", ("close", "wick"), "Qué rompe estructura H4: cierre o mecha.")
    v.integer("h4.structure.min_consecutive_bearish_breaks",
              "Número de rupturas bajistas consecutivas para considerar H4 bajista (1 = la última ruptura manda).", minimum=1)
    v.choice("h4.structure.bullish_break_reference", ("most_recent_swing_high", "valid_high"),
             "Nivel cuya ruptura alcista anula la tendencia bajista H4.")

    req = v.subset("h4.required_components", COMPONENTS,
                   "Componentes H4 obligatorios además de la estructura bajista.", allow_empty=True)
    seq = v.subset("h4.enabling_events.sequence", EVENT_TYPES,
                   "Evento(s) H4 habilitante(s), en orden.", allow_empty=False)
    v.choice("h4.enabling_events.timeframe", ("H4", "M15"),
             "Temporalidad en la que se detecta el evento habilitante sobre niveles H4.")
    sl_type = v.choice("risk.stop_loss.type", ("m15_leg_high", "h4_valid_high", "h4_poi_high", "fixed_distance"),
                       "Referencia del stop loss.")

    inc = v.boolean("h4.incentive.enabled", "¿Se usa zona de incentivo premium/discount?")
    if inc:
        v.choice("h4.incentive.range_low", ("bos_bar_low", "lowest_low_since_bos"),
                 "Extremo inferior del rango para calcular premium.")
        v.number("h4.incentive.premium_fraction",
                 "Fracción del rango (desde el mínimo) a partir de la cual el precio está en premium.", gt=0, lt=1)
        v.boolean("h4.incentive.poi_must_be_in_premium", "¿El POI debe estar íntegramente en premium?")
        v.boolean("h4.incentive.entry_must_be_in_premium", "¿El precio de entrada debe estar en premium?")

    v.subset("h4.invalidation_rules", INVALIDATION_RULES,
                     "Reglas que invalidan el setup H4.", allow_empty=True)

    comps = computed_components(cfg)
    need = needed_components(cfg)
    if req is not None:
        missing = need - set(req)
        if missing:
            v.issues.append("INCOHERENTE h4.required_components: debe incluir "
                            + ", ".join(sorted(missing))
                            + " porque lo usan el evento habilitante, el stop loss, la invalidación o la zona de incentivo.")
    if "premium_zone" in (set(req or []) | need) and inc is not True:
        v.issues.append("INCOHERENTE: premium_zone es obligatorio pero h4.incentive.enabled no es true.")

    if "valid_high" in comps:
        v.choice("h4.valid_high.method",
                 ("highest_high_of_leg", "last_swing_high_before_bos", "highest_swing_high_of_leg"),
                 "Definición del alto válido asociado al BOS bajista.")
    if "idm" in comps:
        v.choice("h4.idm.method",
                 ("last_internal_swing_high_between_valid_high_and_bos", "first_internal_swing_high_after_bos"),
                 "Definición del IDM (inducement) bajista.")
        v.integer("h4.idm.swing_left", "Fractal izquierdo para swings internos (IDM).", minimum=1)
        v.integer("h4.idm.swing_right", "Fractal derecho para swings internos (IDM).", minimum=1)
        v.choice("h4.idm.tie_rule", ("strict", "non_strict"), "Empates en swings internos.")
    if "poi" in comps:
        ptype = v.choice("h4.poi.type", ("order_block", "fvg"), "Tipo de POI de oferta H4.")
        if ptype == "order_block":
            v.choice("h4.poi.ob_zone", ("high_low", "open_high"), "Límites del order block (vela alcista).")
            v.integer("h4.poi.ob_lookback_bars", "Velas hacia atrás desde el alto válido para buscar el order block.", minimum=0)
        elif ptype == "fvg":
            v.choice("h4.poi.fvg_selection", ("first_in_leg", "last_in_leg"), "Qué FVG bajista del tramo se usa.")

    if seq:
        if "idm_sweep" in seq:
            v.choice("h4.enabling_events.sweep_mode", ("wick_above", "wick_above_close_below"),
                     "Qué cuenta como toma de liquidez sobre el IDM.")
        if "poi_mitigation" in seq:
            mm = v.choice("h4.enabling_events.mitigation_mode", ("penetration_fraction", "close_inside"),
                          "Qué cuenta como mitigación del POI.")
            if mm == "penetration_fraction":
                v.number("h4.enabling_events.mitigation_fraction",
                         "Fracción del POI (desde su límite inferior) que el máximo debe alcanzar.", gt=0, le=1)

    # ---------------- M15
    v.integer("m15.window_max_bars", "Máximo de velas M15 tras el evento para buscar confirmación.", minimum=1)
    v.integer("m15.swing_left", "Fractal izquierdo M15.", minimum=1)
    v.integer("m15.swing_right", "Fractal derecho M15.", minimum=1)
    v.choice("m15.tie_rule", ("strict", "non_strict"), "Empates en swings M15.")
    v.choice("m15.confirmation.type", ("structure_break_down",), "Tipo de confirmación M15.")
    v.choice("m15.confirmation.break_source", ("close", "wick"), "Qué rompe el swing low M15: cierre o mecha.")
    v.choice("m15.confirmation.reference_swing",
             ("most_recent_unbroken_swing_low", "swing_low_formed_after_event"),
             "Qué swing low M15 debe romperse para confirmar.")
    v.choice("m15.leg_high", ("highest_high_from_event_bar", "last_swing_high_before_break"),
             "Máximo de referencia del tramo M15 (para SL y zonas de entrada).")
    etype = v.choice("m15.entry.type", ("market_next_open", "limit_at_zone"), "Tipo de entrada M15.")
    if etype == "limit_at_zone":
        zt = v.choice("m15.entry.zone_type", ("order_block", "fvg"), "Zona M15 donde se coloca la orden límite.")
        if zt == "order_block":
            v.choice("m15.entry.ob_zone", ("high_low", "open_high"), "Límites del order block M15.")
        v.choice("m15.entry.zone_level", ("proximal", "midpoint", "distal"), "Nivel de la zona para la orden límite.")
        v.integer("m15.entry.expiry_bars", "Velas M15 de validez de la orden límite.", minimum=1)

    # ---------------- riesgo
    v.number("risk.initial_equity", "Capital inicial simulado.", gt=0)
    sm = v.choice("risk.sizing_mode", ("percent_equity", "fixed_quantity"), "Modo de dimensionamiento.")
    if sm == "percent_equity":
        v.number("risk.risk_percent", "Porcentaje del capital arriesgado por operación.", gt=0, le=100)
    elif sm == "fixed_quantity":
        v.number("risk.fixed_quantity", "Cantidad fija por operación.", gt=0)
    v.number("risk.point_value", "Valor monetario de 1 unidad de precio por 1 unidad de cantidad.", gt=0)
    v.number("risk.quantity_step", "Paso de redondeo de la cantidad (0 = sin redondeo).", ge=0)
    v.number("risk.stop_loss.buffer", "Margen añadido por encima de la referencia del SL (unidades de precio).", ge=0)
    if sl_type == "fixed_distance":
        v.number("risk.stop_loss.distance", "Distancia fija del SL (unidades de precio).", gt=0)
    tp = v.choice("risk.take_profit.type", ("rr_multiple", "h4_range_low", "fixed_distance"), "Referencia del take profit.")
    if tp in ("rr_multiple", "fixed_distance"):
        v.number("risk.take_profit.value", "Múltiplo R o distancia fija del TP.", gt=0)

    # ---------------- costes y ejecución simulada
    v.choice("costs.price_basis", ("bid", "mid"), "Qué precio representan los datos.")
    v.number("costs.spread", "Spread en unidades de precio.", ge=0)
    v.number("costs.slippage", "Deslizamiento en órdenes a mercado/stop (unidades de precio).", ge=0)
    v.number("costs.commission_per_unit_per_side", "Comisión por unidad y lado.", ge=0)
    v.choice("execution.same_bar_sl_tp_policy", ("sl_first", "tp_first"),
             "Si SL y TP se tocan en la misma vela M15, cuál se asume primero.")
    v.integer("execution.max_open_trades", "Máximo de operaciones abiertas + órdenes pendientes.", minimum=1)
    v.boolean("execution.one_signal_per_setup", "¿Solo una señal por setup H4?")
    v.choice("execution.after_window_expiry", ("consume_setup", "rearm_events"),
             "Qué ocurre si expira la ventana M15 sin confirmación.")

    return v.issues


def validate_or_raise(cfg: dict) -> None:
    issues = validate(cfg)
    if issues:
        raise ConfigError(issues)
