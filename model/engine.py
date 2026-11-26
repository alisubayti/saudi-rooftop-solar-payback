"""Financial engine for Saudi rooftop PV payback after the Jan-2027 tariff change.

Two independent implementations (engine_a: month-by-month loops; engine_b: vectorised
annual arrays rebuilt from the tariff algebra). They must reconcile to the cent.

Five cases:
  A/B/C  residential (small, mid, large villa) - VAT 15% is payable and not reclaimable,
         export credit 7 halala
  D/E    commercial (supermarket, office/showroom) - VAT-registered (VAT reclaimable, so
         cash flows are modelled ex-VAT), export credit 5 halala, commercial tariff
         22/32 -> 25/35 halala
"""
import json
import numpy as np

TIER = 6000.0
YIELD = 1620.0
DEG_Y1 = 0.01
DEG_LIN = 0.004
CAPEX_KW = 3500.0
SOFT_SMALL = 700.0 + 700.0      # <=50 kWp: utility 150+550, consultant 200+500
SOFT_LARGE = 2300.0 + 700.0     # >50 kWp: utility 500+1,800 (WERA slide 14), consultant 700
OM_KW = 37.0
INV_YEAR = 13
INV_KW = 400.0
DISC = 0.08
LIFE = 25

RES_OLD = {"r1": 0.18, "r2": 0.30}
RES_NEW = {"r1": 0.21, "r2": 0.33}
COM_OLD = {"r1": 0.22, "r2": 0.32}
COM_NEW = {"r1": 0.25, "r2": 0.35}

HOUSE = {
    "A": {"vat": 0.15, "export": 0.07, "tariff": "res", "amps": 100, "cap": 12, "roof": 12, "disc": 0.04,
          "label": "small villa / duplex, ~200 m2, 3-4 occupants"},
    "B": {"vat": 0.15, "export": 0.07, "tariff": "res", "amps": 150, "cap": 24, "roof": 24, "disc": 0.04,
          "label": "mid-size villa, ~320 m2, family of 5"},
    "C": {"vat": 0.15, "export": 0.07, "tariff": "res", "amps": 200, "cap": 40, "roof": 40, "disc": 0.04,
          "label": "large villa, ~550 m2, two floors, 8 occupants"},
    "D": {"vat": 0.0, "export": 0.05, "tariff": "com", "amps": 150, "cap": 100, "roof": 120, "disc": 0.08,
          "label": "standalone supermarket, ~1,300 m2 sales floor, Dammam, trades 07:00-23:00 daily, "
                   "refrigeration ~50% of load"},
    "E": {"vat": 0.0, "export": 0.05, "tariff": "com", "amps": 100, "cap": 60, "roof": 40, "disc": 0.08,
          "label": "standalone office/showroom, ~500 m2, 40 staff, Sun-Thu 08:00-17:00"},
}

import os
SC = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "sc_table.json")))
PROFILES = SC["profiles"]

# monthly PV output shape: PVGIS-SARAH3 multi-year average (2005-2023) at 20 deg tilt, Dammam,
# not a single weather year. The intra-day shape used for self-consumption still comes from one
# hourly year (2020), which is noted in the workbook.
# PVGIS-SARAH3 monthly output shares for Dammam at 20 deg tilt (normalised below)
_E = [0.073004, 0.073196, 0.085258, 0.082229, 0.089682, 0.090728, 0.090565, 0.092983, 0.091129, 0.087996, 0.070993, 0.072237]
MONTHLY_PV_SHARE = np.array(_E) / sum(_E)


def tier_bill(kwh, rates):
    return min(kwh, TIER) * rates["r1"] + max(0.0, kwh - TIER) * rates["r2"]


def degradation(year):
    return 1.0 - DEG_Y1 if year == 1 else 1.0 - DEG_Y1 - DEG_LIN * (year - 1)


def soft_cost(kwp):
    return SOFT_SMALL if kwp <= 50 else SOFT_LARGE


def capex_of(kwp, house):
    return (kwp * CAPEX_KW + soft_cost(kwp)) * (1 + house["vat"])


def _rates(house, regime):
    com = house["tariff"] == "com"
    if regime == "new":
        return COM_NEW if com else RES_NEW
    return COM_OLD if com else RES_OLD


# ------------------------------------------------------- engine A: explicit loops
def engine_a(profile, kwp, regime="new", sc_override=None, esc=0.0, disc=None, life=LIFE,
             capex_mult=1.0, policy="billing", tariff_mult=1.0):
    h = HOUSE[profile]
    disc = h["disc"] if disc is None else disc
    monthly = PROFILES[profile]["monthly"]
    _row = PROFILES[profile]["by_size"][kwp - 1]
    sc_m = [sc_override] * 12 if sc_override is not None else _row["sc_m"]
    sc = sc_override if sc_override is not None else _row["sc"]
    capex = capex_of(kwp, h) * capex_mult
    gen_y1 = kwp * YIELD
    base = _rates(h, regime)
    flows = [-capex]
    detail = []
    monthly_annual_cap = sum(monthly)          # net-metering credits capped at annual consumption
    for y in range(1, life + 1):
        credited = [0.0] * 12
        mult = degradation(y)
        esc_mult = (1 + esc) ** (y - 1)
        save_y = 0.0
        exp_y = 0.0
        tier1_y = 0.0
        tier2_y = 0.0
        for m in range(12):
            gen_m = gen_y1 * MONTHLY_PV_SHARE[m] * mult
            selfc = gen_m * sc_m[m]
            exp_kwh = gen_m - selfc
            cons = monthly[m]
            imp = max(0.0, cons - selfc)
            r = {"r1": base["r1"] * esc_mult * tariff_mult,
                 "r2": base["r2"] * esc_mult * tariff_mult}
            gross = tier_bill(cons, r)
            if policy == "metering":
                surplus = gen_m - cons
                if surplus >= 0:
                    net = 0.0
                    rate = r["r2"] if cons > TIER else r["r1"]
                    credit_kwh = min(surplus, max(0.0, monthly_annual_cap - credited[m]))
                    credited[m] += credit_kwh
                    exp_y += (credit_kwh * rate * (1 + h["vat"])
                              + (surplus - credit_kwh) * h["export"])
                else:
                    net = tier_bill(cons - gen_m, r)
            else:
                net = tier_bill(imp, r)
            save_y += (gross - net) * (1 + h["vat"])
            if policy != "metering":
                exp_y += exp_kwh * h["export"]
            tier1_y += min(cons, TIER) - min(imp, TIER)
            tier2_y += max(0.0, cons - TIER) - max(0.0, imp - TIER)
        om = OM_KW * kwp * (1 + h["vat"])
        cf = save_y + exp_y - om
        if y == INV_YEAR:
            cf -= INV_KW * kwp * (1 + h["vat"])
        flows.append(cf)
        detail.append({"year": y, "savings": save_y, "export": exp_y, "om": om,
                       "cf": cf, "gen": gen_y1 * mult, "sc": sc,
                       "tier1_kwh": tier1_y, "tier2_kwh": tier2_y})
    npv = sum(cf / (1 + disc) ** t for t, cf in enumerate(flows))
    return {"capex": capex, "npv": npv, "irr": _irr(flows), "payback": _payback(flows),
            "y1_save": detail[0]["savings"], "y1_exp": detail[0]["export"],
            "y1_cf": detail[0]["cf"], "sc": sc, "flows": flows, "detail": detail,
            "tier1_kwh": detail[0]["tier1_kwh"], "tier2_kwh": detail[0]["tier2_kwh"]}


def _irr(flows, lo=-0.95, hi=2.0):
    def f(r):
        return sum(cf / (1 + r) ** t for t, cf in enumerate(flows))
    if f(lo) * f(hi) > 0:
        return float("nan")
    for _ in range(300):
        mid = (lo + hi) / 2
        if f(lo) * f(mid) <= 0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


def _payback(flows):
    """Cumulative payback: the year in which cumulative net cash flow first turns >= 0.

    Includes the inverter replacement and degradation, because they are inside `flows`.
    Returns float('inf') if it never turns positive inside the assessment period.
    """
    cum = 0.0
    for t, cf in enumerate(flows):
        cum += cf
        if t > 0 and cum >= 0:
            return float(t)
    return float("inf")


# ------------------------------------------------------- engine B: vectorised
def engine_b(profile, kwp, regime="new", sc_override=None, esc=0.0, disc=None, life=LIFE,
             capex_mult=1.0, policy="billing", tariff_mult=1.0):
    h = HOUSE[profile]
    disc = h["disc"] if disc is None else disc
    monthly = np.array(PROFILES[profile]["monthly"], dtype=float)
    _row = PROFILES[profile]["by_size"][kwp - 1]
    sc_m = np.full(12, sc_override) if sc_override is not None else np.array(_row["sc_m"])
    sc = sc_override if sc_override is not None else _row["sc"]
    capex = capex_of(kwp, h) * capex_mult
    rates = _rates(h, regime)
    years = np.arange(1, life + 1)
    mult = np.where(years == 1, 1 - DEG_Y1, 1 - DEG_Y1 - DEG_LIN * (years - 1))
    escv = (1 + esc) ** (years - 1)
    gen = kwp * YIELD * mult[:, None] * MONTHLY_PV_SHARE[None, :]
    selfc = gen * sc_m[None, :]
    imp = np.maximum(0.0, monthly[None, :] - selfc)

    def bill(kwh, r1, r2):
        return np.minimum(kwh, TIER) * r1 + np.maximum(0.0, kwh - TIER) * r2
    r1 = rates["r1"] * escv[:, None] * tariff_mult
    r2 = rates["r2"] * escv[:, None] * tariff_mult
    gross = bill(np.broadcast_to(monthly, gen.shape), r1, r2)
    net = bill(imp, r1, r2)
    if policy == "metering":
        surplus = gen - monthly[None, :]
        surplus_kwh = np.maximum(surplus, 0.0)
        cap = monthly.sum()
        capped = np.minimum(np.cumsum(surplus_kwh, axis=1), cap)
        credited = np.diff(np.concatenate([np.zeros((gen.shape[0], 1)), capped], axis=1), axis=1)
        rate_m = np.where(monthly[None, :] > TIER, r2, r1)
        bill_m = np.where(surplus >= 0, 0.0, np.minimum(np.maximum(monthly[None, :] - gen, 0.0), TIER) * r1
                          + np.maximum(np.maximum(monthly[None, :] - gen, 0.0) - TIER, 0.0) * r2)
        save = (gross - bill_m).sum(axis=1) * (1 + h["vat"])
        exp = (credited * rate_m * (1 + h["vat"])).sum(axis=1) \
            + (np.maximum(surplus, 0.0) - credited).sum(axis=1) * h["export"]
    else:
        save = (gross - net).sum(axis=1) * (1 + h["vat"])
        exp = (gen - selfc).sum(axis=1) * h["export"]
    cf = save + exp - OM_KW * kwp * (1 + h["vat"])
    cf[INV_YEAR - 1] -= INV_KW * kwp * (1 + h["vat"])
    flows = list(np.concatenate(([-capex], cf)))
    npv = sum(f / (1 + disc) ** t for t, f in enumerate(flows))
    return {"capex": capex, "npv": npv, "irr": _irr(flows), "payback": _payback(flows),
            "y1_save": float(save[0]), "y1_exp": float(exp[0]), "y1_cf": float(cf[0]),
            "sc": sc, "flows": flows}


def cap_of(profile):
    return HOUSE[profile]["cap"]


def sweep(profile, regime="new", sc_override=None, step=1):
    out = []
    for kwp in range(step, int(cap_of(profile)) + 1, step):
        r = engine_a(profile, kwp, regime=regime, sc_override=sc_override)
        r["kwp"] = kwp
        out.append(r)
    return out


if __name__ == "__main__":
    for p in "ABCD":
        a = engine_a(p, 10)
        b = engine_b(p, 10)
        print(f"{p}: npv {a['npv']:,.2f} vs {b['npv']:,.2f}  d={a['npv']-b['npv']:.9f}  "
              f"pb {a['payback']:.4f}/{b['payback']:.4f}")
