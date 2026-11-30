# Mist Automation for Home Assistant

[![Validate](https://github.com/kamortimer/MistAutomation-HA/actions/workflows/validate.yml/badge.svg)](https://github.com/kamortimer/MistAutomation-HA/actions/workflows/validate.yml)
[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/docs/faq/custom_repositories)

Brings your **ROC Automation Hub** dashboard into Home Assistant: energy used and saved by
Juniper Mist power saving, money and CO₂ saved, potential savings, projections for the month
and live Wi-Fi client counts.

Home Assistant never talks to Juniper Mist directly. It reads one customer's figures from the
hub's read-only dashboard API with a customer API key, so your Mist API token stays in the hub.
Nothing in Home Assistant can change your network.

## What you get

One device per hub customer, with these sensors (entity IDs start `sensor.mist_automation_`):

| Sensor                                 | Entity ID suffix     | Unit       |
| -------------------------------------- | -------------------- | ---------- |
| Energy used (7 days)                   | `energy_used`        | kWh        |
| Energy cost (7 days)                   | `energy_cost`        | GBP        |
| Energy saved (7 days)                  | `energy_saved`       | kWh        |
| Money saved (7 days)                   | `money_saved`        | GBP        |
| CO₂ saved (7 days)                     | `co2_saved`          | kg         |
| Potential energy / money / CO₂ savings | `potential_*`        | kWh/GBP/kg |
| Projected monthly energy / cost / CO₂  | `projected_*`        | kWh/GBP/kg |
| CO₂ equivalent                         | `co2_equivalent`     | trees, cars or charges |
| Wi-Fi clients (with clients per floor) | `wifi_clients`       | clients    |
| Busiest floor / busiest network        | `busiest_floor`, `busiest_network` | |
| Peak Wi-Fi clients today (with 7-day trend) | `peak_clients_today` | clients |
| Energy price, Figures updated (diagnostic) | `price_per_kwh`, `figures_updated` | |

All energy and savings figures cover the **last 7 days**, the same window as the hub's customer
dashboard. Potential savings are estimates, not realised savings.

## Install

### HACS (recommended)

1. In HACS, open ⋮ → **Custom repositories**, add `https://github.com/kamortimer/MistAutomation-HA`
   with type **Integration**.
2. Search for **Mist Automation**, download it and restart Home Assistant.

### Manual

Copy `custom_components/mist_automation` into your Home Assistant `config/custom_components/`
folder and restart.

## Set up

1. Ask a Roc administrator to open **Customers → API access** for your customer in the hub.
   They give you the **customer ID** and generate an **API key** (starts with `rah_`, shown once).
2. In Home Assistant go to **Settings → Devices & services → Add integration → Mist Automation**.
3. Enter the hub address (defaults to `https://mistautomation.conceptforge.tech`), the customer
   ID and the API key.

Each customer can be added once. To add several customers, repeat with each customer's ID and
key; the second customer's entity IDs end in `_2`, and so on.

**Options:** the update interval defaults to 5 minutes, as the hub asks. It can't be set below
60 seconds.

If a key is revoked, Home Assistant stops polling and asks for a new one
(**Settings → Devices & services → Mist Automation → Reconfigure**).

## Dashboard

[`dashboards/mist_automation.yaml`](dashboards/mist_automation.yaml) is a ready-made dashboard
using only built-in cards: savings, potential savings, power and projections, Wi-Fi clients with
a per-floor table, and history.

1. **Settings → Dashboards → Add dashboard → New dashboard from scratch**, name it *Mist*.
2. Open it, then ⋮ → **Edit dashboard** → ⋮ → **Raw configuration editor**.
3. Replace the contents with the file and save.

## How it talks to the hub

```
GET https://<hub>/api/public/v1/customers/{customerId}/dashboard
Authorization: Bearer rah_…
```

| Hub answer | What Home Assistant does                                        |
| ---------- | --------------------------------------------------------------- |
| 200        | Updates the sensors                                             |
| 401        | Stops polling and asks for a new key                            |
| 429        | Keeps the last values and waits for `Retry-After`               |
| 503        | Marks sensors unavailable and retries after `Retry-After`       |

The key is sent only in the `Authorization` header, stored only in the config entry and removed
from diagnostics. The API is documented in the hub repository (`docs/dashboard-api.md` on the
`Mist-Only` branch).

## Publishing checklist

- The repository must be **public** for HACS users to add it.
- Create a GitHub release (for example `v0.1.0`) whose tag matches `version` in
  `custom_components/mist_automation/manifest.json`.
- To appear in the default HACS list (not just as a custom repository), add a brand icon to
  [home-assistant/brands](https://github.com/home-assistant/brands) and submit the repository to
  [hacs/default](https://github.com/hacs/default).

## Development

```sh
python3.13 -m venv .venv && . .venv/bin/activate
pip install -r requirements_test.txt ruff
ruff check . && ruff format --check .
pytest
```

CI runs hassfest, HACS validation, ruff and the tests on every pull request.

[`docs/proposed-control-api.md`](docs/proposed-control-api.md) sketches hub endpoints that would
let a later version control PoE ports, floor power saving, restarts and firmware. They don't
exist in the hub yet.

## License

MIT
