<img src="custom_components/wellness_project/brand/icon.png" width="84" alt="Wellness Project">

# Wellness Project for Home Assistant

Put your daily steps next to your step goal on a Home Assistant dashboard. Press **Refresh steps** to update both sensors together, or schedule a refresh with an automation.

You need a [Wellness Project account](https://wellnessproject.ai), Home Assistant 2026.12 or later, and internet access. This custom integration supports one account per Home Assistant instance.

## Install

1. As a Home Assistant administrator, [open Wellness Project in the Marketplace](https://my.home-assistant.io/redirect/marketplace_repository/?owner=turnnoblindeye&repository=home-assistant-wellness-project&category=integration). Connect GitHub if prompted to add the custom repository.
2. Select **Install** and confirm the version. Restart Home Assistant if prompted.
3. Start setup when it opens. You can also go to **Settings → Devices & services → Add integration** and search for **Wellness Project**.
4. Sign in on Wellness Project and approve read-only access. Home Assistant registers automatically and refreshes its credentials. You do not need an API key.
5. Open the Wellness Project service in Home Assistant and press **Refresh steps**. Add the sensors and button to your dashboard.

To add the repository yourself, open **Settings → Marketplace → Add from link**, paste `https://github.com/turnnoblindeye/home-assistant-wellness-project` and choose **Add**. If asked for a type, select **Integration**. Open Wellness Project and continue from step 2.

For a manual install, download the source archive from the [latest release](https://github.com/turnnoblindeye/home-assistant-wellness-project/releases/latest), copy the entire `custom_components/wellness_project` directory to `config/custom_components/wellness_project`, restart Home Assistant and continue from step 3.

## Read the sensors

| Entity | What it shows |
| --- | --- |
| Daily steps | Your step count for the day of the last refresh, using your Wellness Project data source preferences. A recorded zero stays zero. |
| Daily step goal | The goal in effect for that day. It stays unknown if you have no active step goal. |
| Refresh steps | A button that requests one snapshot for both sensors. |

The sensors start as **unknown** after setup or restart. They keep the last snapshot until you refresh again, including across midnight. Check the `measurement_date` attribute for the date in your Wellness Project time zone. A missing count stays unknown. A failed refresh makes both sensors unavailable.

Each refresh can count toward your plan's daily analysis allowance, which is shared with chat. There is no automatic background polling.

## Schedule an evening refresh

Create an automation in Home Assistant, choose **Edit in YAML**, and paste the following. Replace the button ID if yours differs. The trigger uses Home Assistant's local time.

```yaml
alias: Refresh evening steps
triggers:
  - trigger: time
    at: "19:00:00"
actions:
  - action: button.press
    target:
      entity_id: button.wellness_project_refresh_steps
```

## Privacy and troubleshooting

Home Assistant stores OAuth credentials. The read-only permission covers Wellness Project records more broadly than steps. This integration requests only the seven-day step chart and keeps the current day's count, goal and date as sensor data. People with access to your Home Assistant instance, history or backups may see that data.

- **Sign-in fails**. Enable [My Home Assistant](https://www.home-assistant.io/integrations/my/) or open Home Assistant over HTTPS. If prompted to reconnect, use the same Wellness Project account.
- **Missing steps**. Check that Wellness Project has steps for the current day, then press **Refresh steps**.
- **Unavailable sensors**. Check your internet connection and daily analysis allowance. Reconnect if prompted, then refresh again.
- **Disconnect**. Delete the integration under **Settings → Devices & services**. In [Wellness Project settings](https://wellnessproject.ai/settings/devices), find Home Assistant and choose **Disconnect** to revoke its access.

[Report an issue](https://github.com/turnnoblindeye/home-assistant-wellness-project/issues) with your Home Assistant and integration versions. Leave out health data, credentials and sign-in URLs.

The integration code and documentation use the [MIT license](LICENSE). Wellness Project LLC retains its trademarks, brand artwork and hosted service.
