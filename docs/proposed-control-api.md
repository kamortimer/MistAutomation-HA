# Proposed: hub control API for Home Assistant

The Mist Automation integration never calls Juniper Mist itself. It talks only to the
ROC Automation Hub (`roc-hivemind-hub`, `Mist-Only` branch), which keeps owning the Mist
token, the PoE port-range logic, floor power saving, the power lock and webhook wake-ups.

**Status: proposal only.** The hub today serves only the read-only dashboard API
(`GET /api/public/v1/customers/{customerId}/dashboard`), which the integration uses. This sketches
endpoints that would let a later version show per-device status and control PoE ports, floor power
saving, restarts and firmware. Nothing here is implemented in the hub or the integration.

## Authentication

Every request sends a per-customer hub key:

```
Authorization: Bearer <key>
```

- Reuse the existing customer API keys (`rah_…`, SHA-256 hash stored, shown once, revocable).
- Add a scope per key: `read` (status only) or `control` (status plus every write below).
  A `control` key acts like a customer user with full access, so writes pass the same rules as
  `assertCanChange`, and module checks match `resolveCustomer` (the module must be enabled).
- Actions are written to the customer's audit log (`automation_runs`) with the label
  `Home Assistant` and the key's name, the same way scheduled actions use `automation_label`.
- Failed authentications are rate-limited per IP like `/api/public/hooks/mist-events`.

## Errors

Errors return JSON `{"error": "<safe message>"}`:

| Status | Meaning                                                                     |
| ------ | --------------------------------------------------------------------------- |
| 400    | Invalid body or path value                                                  |
| 401    | Missing, unknown or revoked key                                             |
| 403    | Key is `read` only, the module is not enabled, or the customer is not Mist  |
| 404    | Site, device, floor or AP not found for this customer                       |
| 409    | The customer's power lock is busy; retry shortly                            |
| 429    | Rate-limited; honour `Retry-After` (seconds)                                |
| 502    | Mist failed or timed out behind the hub                                     |

## `GET /api/public/v1/customers/{customerId}/status`

One call returns everything Home Assistant shows. Device status, firmware, client counts and
power come from the hub's latest Mist reads; floor and AP power-saving fields come from
`floor_plans` and `ap_details`.

```json
{
  "api_version": 1,
  "generated_at": "2026-11-30T09:00:00Z",
  "customer": { "id": "6f1c…", "name": "Roc HQ" },
  "scope": "control",
  "modules": ["inventory", "firmware", "poe", "wifi_clients", "power_insights"],
  "sites": [{ "id": "a1b2…", "name": "Head office" }],
  "devices": [
    {
      "id": "00000000-0000-0000-1000-5c5b35000001",
      "site_id": "a1b2…",
      "type": "ap",
      "name": "AP-1F-East",
      "mac": "5c5b35000001",
      "model": "AP45",
      "serial": "A0123",
      "status": "connected",
      "version": "0.14.29313",
      "latest_version": "0.14.29543",
      "uptime_s": 86400,
      "num_clients": 12,
      "map_id": "f1…",
      "power_w": null,
      "poe_power_w": null,
      "ap": {
        "is_master": false,
        "switch_name": "SW-1F",
        "switch_port": "ge-0/0/4",
        "poe_off": false,
        "manual_off": false
      }
    },
    {
      "id": "00000000-0000-0000-1000-5c5b35000002",
      "site_id": "a1b2…",
      "type": "switch",
      "name": "SW-1F",
      "mac": "5c5b35000002",
      "model": "EX2300-48MP",
      "status": "connected",
      "version": "23.4R2-S2.4",
      "latest_version": "23.4R2-S2.4",
      "uptime_s": 1209600,
      "num_clients": null,
      "map_id": null,
      "power_w": 182.5,
      "poe_power_w": 96.2,
      "ap": null
    }
  ],
  "ports": [
    {
      "device_id": "00000000-0000-0000-1000-5c5b35000002",
      "site_id": "a1b2…",
      "port_id": "ge-0/0/4",
      "up": true,
      "enabled": true,
      "poe_on": true,
      "poe_power_w": 9.8,
      "ap_mac": "5c5b35000001"
    }
  ],
  "floors": [
    {
      "map_id": "f1…",
      "site_id": "a1b2…",
      "name": "First floor",
      "total_clients": 12,
      "ssid_counts": { "Corp": 10, "Guest": 2 },
      "counted_at": "2026-11-30T08:45:00Z",
      "power_managed": true,
      "power_ssids": ["Corp"],
      "asleep_aps": 0,
      "last_power_action": "Clients back: turned on AP-1F-West on First floor",
      "last_power_action_at": "2026-11-30T07:30:00Z",
      "blocker": null
    }
  ]
}
```

Field notes:

- `type` is `ap`, `switch` or `gateway`; `status` is Mist's (`connected`, `disconnected`, …).
- `latest_version` is the newest version Mist offers for the model at that site, or `null`.
- `ports` lists switch ports matching `^(ge|mge|xe)-\d+/\d+/\d+$`. `enabled` is the port's
  configured state as the hub's PoE control sees it (off = the customer's disable profile,
  `AP-disabled` or `disabled`); `poe_on` and `poe_power_w` are Mist's live readings.
- `floors[].blocker` is why power saving cannot run on the floor (for example "no master AP
  with a known switch port"), or `null`.
- Fields for modules that are not enabled are `null` (for example `num_clients` without
  `wifi_clients`, `latest_version` without `firmware`).

## `POST /api/public/v1/customers/{customerId}/ports`

Turns switch ports (and their PoE) on or off with the hub's `applyPortState`, under the
customer's power lock, recording `manualPortFlags` on the APs cabled to those ports, exactly
like the PoE page. Requires the `poe` module.

```json
{ "site_id": "a1b2…", "device_id": "00000000-…02", "ports": ["ge-0/0/4"], "enable": false }
```

Response `200`:

```json
{ "name": "SW-1F", "changes": [{ "port": "ge-0/0/4", "before": "ap", "after": "AP-disabled" }] }
```

## `POST /api/public/v1/customers/{customerId}/devices/{device_id}/restart`

Body `{"site_id": "…"}`. Restarts an AP, switch or gateway. Response `202 {}`.
Requires the `inventory` module.

## `POST /api/public/v1/customers/{customerId}/devices/{device_id}/upgrade`

Body `{"site_id": "…", "version": "0.14.29543"}`. Same as the Firmware page's upgrade.
Response `202 {}`. Requires the `firmware` module.

## `PATCH /api/public/v1/customers/{customerId}/floors/{map_id}`

Body `{"power_managed": true}`. Turns floor power saving on or off. Turning it off first turns
back on any APs power saving switched off on that floor (under the power lock), so no floor is
left dark. Response `200` with the floor object. Requires `wifi_clients`.

## `PATCH /api/public/v1/customers/{customerId}/aps/{ap_mac}`

Body `{"is_master": true}`. Marks an AP as the floor's master (always kept on, so client joins
can wake the floor). Unmarking the last live master of a sleeping floor wakes that floor first.
Response `200` with the device's `ap` object. Requires `wifi_clients`.

## `POST /api/public/v1/customers/{customerId}/power-saving/run`

Runs `runPowerManagement` for the customer now. Response `200 {"actions": 2}`.
Requires `wifi_clients`.
