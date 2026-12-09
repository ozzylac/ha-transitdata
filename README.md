# TransitData for Home Assistant

Live public transport departures in Home Assistant for 18 networks in Europe and Australia, powered by [TransitData API](https://transitdata-api.ozzylac.workers.dev/docs-en).

**Supported networks:** Norway, Finland, Sweden, Czechia, Germany (trains), London, Vienna, Lisbon, Zagreb, and in France: Montpellier, Toulon, Bordeaux, Rennes, Nantes, Nice, Angers, Toulouse; and Brisbane / Gold Coast / Sunshine Coast in Australia.

Each configured stop creates a **Next departure** sensor (timestamp) with the line, direction, minutes left, delay, and the next 10 departures as attributes. Set up entirely from the UI: no YAML.

## Installation

### HACS (custom repository)

1. HACS → ⋮ → **Custom repositories**
2. Add `https://github.com/ozzylac/ha-transitdata`, category **Integration**
3. Install **TransitData**, then restart Home Assistant

### Manual

Copy `custom_components/transitdata` into your `config/custom_components/` folder and restart.

## Setup

1. Get a free API key at https://transitdata-api.ozzylac.workers.dev/signup (1,000 requests/month on the free plan)
2. **Settings → Devices & services → Add integration → TransitData**
3. Paste your key, pick a network, type a stop name, choose the stop

Add the integration again for each stop you want.

## Request budget

The sensor refreshes every 5 minutes by default (about 8,600 requests a month per stop). Change it in the integration's **Configure** menu (minimum 60 s).

| Refresh | Requests / month / stop |
|---|---|
| 5 min | ~8,600 |
| 30 min | ~1,440 |
| 60 min | ~720 |

The free plan suits one stop refreshed hourly. For a live departure board, the Starter plan ($2.99/month, 25,000 requests) covers one stop every 2 minutes.

## Examples

### Dashboard card

```yaml
type: markdown
content: >
  {% for d in state_attr('sensor.oslo_s_next_departure', 'departures')[:5] %}
  **{{ d.line }}** → {{ d.direction }} · {{ d.minutes }} min{% if d.delay_minutes > 0 %} (+{{ d.delay_minutes }}){% endif %}
  {% endfor %}
```

### Notify when it's time to leave

```yaml
automation:
  - alias: "Leave for the bus"
    trigger:
      - platform: template
        value_template: "{{ state_attr('sensor.oslo_s_next_departure', 'minutes') == 8 }}"
    action:
      - service: notify.mobile_app_phone
        data:
          message: >
            {{ state_attr('sensor.oslo_s_next_departure', 'line') }} leaves in 8 min
```

## Attributes

| Attribute | Description |
|---|---|
| `line` | Line of the next departure |
| `direction` | Destination |
| `minutes` | Minutes until departure |
| `delay_minutes` | Current delay |
| `departures` | Next 10 departures (`line`, `direction`, `platform`, `departure`, `minutes`, `delay_minutes`) |
| `attribution` | Data source credit |

Canceled departures are skipped.

## License

MIT. Departure data belongs to each transit operator; attribution is returned by the API.
