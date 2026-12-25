# Compare temperatures during a cook

On your dashboard, choose **Edit dashboard → Add card → History graph** and select the temperature entities from the same receiver. Start with a four-hour window. Include an ambient reading to see how the air around the probe changes before the tip does.

For YAML mode, replace these example entity IDs with the ones on your device page. Delete the pair for any receiver you do not use.

```yaml
type: history-graph
title: Cooking temperatures
hours_to_show: 4
entities:
  - entity: sensor.meatmeet_zone_1
    name: Meatmeet zone 1
  - entity: sensor.meatmeet_ambient
    name: Meatmeet ambient
  - entity: sensor.ninja_wp100_tip
    name: Ninja tip
  - entity: sensor.ninja_wp100_ambient
    name: Ninja ambient
```

Put the two Meatmeet battery entities and the Ninja **Last temperature packet** diagnostic on a separate Entities card. The timestamp is updated at most once per 15 seconds during continuous reception. A long gap can indicate a phone connection or poor radio coverage.

Home Assistant records state changes. A flat line can mean repeated identical measurements. A gap or an unavailable value needs investigation. Check the physical probe before relying on a reading.
