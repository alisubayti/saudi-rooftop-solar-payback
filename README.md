# Saudi rooftop solar after the 2027 tariff

**Does the January 2027 electricity tariff rise make rooftop solar pay in Saudi Arabia? Not fast enough to start a mass market.**

I modelled five owner-occupied buildings in Dammam over 25 years. The new tariff shortens payback by up to four years, but no building gets near the five-year payback that drove rooftop booms in Pakistan and the Philippines.

**[Open the calculator](https://alisubayti.github.io/saudi-rooftop-solar-payback/)**: pick a building, a system size and your installer's quote.

![Payback by building vs the 5-year benchmark](charts/graph1_payback.png)

## Results (2027 tariff, NPV-maximising size, SAR 3,500/kWp assumed)

| Building | Annual use | Best size | Payback | IRR | 25-year NPV |
| --- | --- | --- | --- | --- | --- |
| Supermarket | 275,000 kWh | 45 kWp | 8 years | 12.1% | +SAR 56,570 |
| Office/showroom | 90,700 kWh | 10 kWp | 10 years | 9.2% | +SAR 3,743 |
| Large villa | 69,400 kWh | 8 kWp | 11 years | 8.0% | +SAR 15,023 |
| Mid villa | 29,000 kWh | 3 kWp | 16 years | 4.1% | +SAR 84 |
| Small villa | 15,070 kWh | 2 kWp | 18 years | 3.1% | -SAR 905 |

Net metering, where exports earn the retail rate, would make every building's typical system profitable, but payback would still be 7-15 years.

![Net billing vs net metering](charts/graph3_net_metering_payback.png)

## What's in this repository

| Path | What it is |
| --- | --- |
| `index.html` | The calculator (served by GitHub Pages). Self-contained: one file, no build step |
| `data/Saudi_Rooftop_Solar_Payback_2027.xlsx` | The full model: inputs with sources, load profiles, self-consumption tables, 25-year cash flows per building (live formulas), size sweep, sensitivities, net-metering scenario, verification |
| `data/results_by_size.csv` | Every size of every building under the 2026 and 2027 tariffs, net billing and net metering |
| `data/npv_vs_installed_cost.csv` | NPV against all-in installed price, with break-even points |
| `charts/` | The three charts and the LinkedIn carousel (PDF) |
| `model/engine.py` | Python engine (two independent implementations that agree to the cent); `sc_table.json` holds the precomputed hourly self-consumption tables |
| `SOURCES.md` | Every claim and its source |

Run the engine: `pip install -r model/requirements.txt`, then `python -c "import sys; sys.path.insert(0,'model'); import engine; print(engine.engine_a('C', 8))"`.

## Method

- **Generation:** 1,620 kWh/kWp in year 1 (PVGIS-SARAH3, Dammam, 20° tilt, less 6% soiling); 1% loss in year 1, then 0.4% a year.
- **Self-consumption:** an hourly model of solar output against each building's load, by month and by size.
- **Billing:** computed month by month, because the 6,000 kWh tier resets monthly. Self-consumed kWh save the marginal tier rate.
- **Tariffs (ex-VAT):** homes 18/30 halala/kWh until 31 Dec 2026, 21/33 from 1 Jan 2027; businesses 22/32, then 25/35. Fixed monthly charges are excluded because solar cannot reduce them.
- **Exports (net billing):** 7 halala/kWh for homes, 5 for businesses.
- **Costs:** SAR 3,500/kWp hardware (an assumption, not a quote), SAR 1,400 soft costs up to 50 kWp (SAR 3,000 above), O&M SAR 37/kWp a year, inverter SAR 400/kWp in year 13. Homes pay 15% VAT; businesses reclaim it.
- **Finance:** 25 years, cash, real terms, no battery. Discount rate 4% real for homes, 8% for businesses.

## Limitations

- The installed price is an assumption. Compare your quote with the break-even prices in the workbook or the calculator.
- Load profiles are modelled, not metered in the Eastern Province. Homes are calibrated to one monitored villa in Jeddah; the supermarket and office are synthetic.
- The hourly self-consumption shape uses one weather year (PVGIS 2020).
- The export credits come from secondary sources; the regulator's annex was not accessible.
- The Sweep, Policy and parts of the Sensitivities sheets in the workbook are static values from the engine and do not update when inputs change.
- Not modelled: batteries, financing, the grid study needed above 50 kWp, roof works.

Not financial advice. By Ali Subayti, November 2026.
