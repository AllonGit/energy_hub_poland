# ⚡ Energy Hub Poland
## Your intelligent energy cost assistant for Home Assistant

![GitHub Release](https://img.shields.io/github/v/release/AllonGit/energy_hub_poland?style=for-the-badge&color=blue)
![License](https://img.shields.io/github/license/AllonGit/energy_hub_poland?style=for-the-badge&color=green)
![HACS](https://img.shields.io/badge/HACS-Default-blue?style=for-the-badge)
![Maintenance](https://img.shields.io/badge/Maintained%3F-yes-green.svg?style=for-the-badge)
![GitHub stars](https://img.shields.io/github/stars/AllonGit/energy_hub_poland?style=social)

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=AllonGit&repository=energy_hub_poland&category=integration)

**For the Polish version click [here](README.md)**

<p align="center">
  <img src="custom_components/energy_hub_poland/brand/dark_logo@2x.png" width="400" alt="Energy Hub Poland Logo">
</p>

---

**Energy Hub Poland** is an advanced Home Assistant integration designed specifically for the Polish energy market. It allows you to monitor electricity prices, analyze costs, and optimize energy consumption based on actual tariffs (including dynamic RCE rates).

A unique feature is the **Comparison Mode**, which analyzes your consumption patterns and recommends the most cost-effective tariff for your household. Recent updates also add practical sensors for everyday automations, including price status, the best hour to run a load, and savings potential.

## 🌟 Features and Operation Modes

The integration supports eight main operational modes:

### 1. 📉 Dynamic Mode (RCE)
Fetches hourly market rates directly from PSE/TGE (Polish Power Exchange).
* Perfect for prosumers on net-billing.
* Displays net prices (excluding VAT and distribution fees).
* Includes practical sensors such as price status (`cheap/normal/expensive`), the best hour to run a load, and savings potential.

### 2. 🏠 G11 Mode
Single-zone flat tariff with an energy price configured by the user.
* Supports an additional variable network fee and VAT.

### 3. 🏠 G12 Mode
Classic Time-of-Use (ToU) tariff defined by the user.
* Allows manual entry of peak hours ranges (e.g., `6-13,15-22`).
* Tracks costs separately for peak and off-peak zones.
* Tariff status sensor (`peak/offpeak` zone) for automations.

### 4. 🏖️ G12w Mode (Weekend)
Extended ToU tariff that accounts for the Polish holiday calendar.
* Automatically treats **Saturdays, Sundays, and Polish statutory holidays** as off-peak zones.
* Uses the `holidays` library for precise detection of non-working days in Poland.
* Tariff status sensor (`peak/offpeak` zone) for automations.

### 5. 🌙 G12r Mode
Two-zone tariff with off-peak hours every day from **22:00–7:00** and **13:00–16:00**.
* Uses the same schedule throughout the week, including weekends and holidays.
* Allows configuration of peak and off-peak rates and the variable network fee.
* Tariff status sensor (`peak/offpeak` zone) for automations.

### 6. 🌑 G12n Mode
Two-zone tariff with off-peak hours from **1:00–5:00** Monday to Saturday (Sundays and holidays are fully off-peak).
* Accounts for the Polish statutory holiday calendar.
* Tariff status sensor (`peak/offpeak` zone) for automations.

### 7. 🔺 G13 Mode
Three-zone tariff adapted to the selected provider.
* **Enea G13active:** automatic monthly hourly table for all seven days.
* **Tauron and other providers:** summer/winter model with two peak zones.
* Current-price and tariff-zone sensors.

### 8. 📊 Comparison Mode (Experimental)
The integration's most powerful feature.
* Calculates energy costs for **all supported tariffs simultaneously** in real-time.
* Indicates potential savings if you were to switch tariffs.
* Requires a connected energy meter sensor (kWh, `total_increasing` type).
* Tariffs included in the comparison can be configured in the integration options.

---

### 🆕 What's New

#### Beta 2.0.0b1

* **Unified tariff engine** – G11, G12, G12w, G12r, G12n and G13 share one price and zone calculation entry point.
* **Direct G13 mode** – G13 can be configured as a standalone operation mode.
* **Best 2-hour usage block** – a new sensor identifies the cheapest continuous load window.
* **Monthly cost history** – the coordinator persists cost totals and breakdowns for previous months.
* **Cheapest monthly tariff cost** – a comparison sensor exposes current minimum cost and monthly history.
* **Optimal usage window** – a binary sensor activates during the cheapest 2-hour dynamic-price block.
* **Monthly cost projection** – tariff ranking, month-to-date costs and projected month-end totals.
* **G11 mode** – G11 can now be configured as a direct operation mode.

Recent updates add:

* **Price status sensor for G12/G12w/G12r/G12n tariffs** – new sensors report the active tariff zone (`peak` / `offpeak`), updated every hour on the hour.
* **Configurable tariffs in Comparison Mode** – you can now enable or disable individual tariffs in the integration options.
* **Price status sensor for Dynamic Mode** – classifies the current price as `cheap`, `normal`, or `expensive`.
* **Best usage hour** – suggests the most favorable hour to run a load.
* **Savings potential** – shows how much can be saved by shifting usage to the cheapest hour.

The sensor logic was also refactored to remove code duplication and expanded with regression tests.

---

## 🚀 Installation

### Step 1: Installation via HACS

1. Open **HACS** in Home Assistant.
2. Search for `Energy Hub Poland`.
3. Click **Download**.
4. **Restart Home Assistant**.

### Step 2: Configuration

1. Go to **Settings** -> **Devices & Services**.
2. Click the **Add Integration** button.
3. Search for **Energy Hub Poland**.
4. Follow the configuration wizard:
   * Select your default operation mode.
   * Input your energy meter entity (required for cost calculations).
   * Define peak hours (if using G12).

---

## 💡 Usage Examples

Here is how you can leverage Energy Hub Poland in your automations:

* **Smart Charging:** Start your EV charger only when the dynamic tariff price drops below a certain threshold.
* **Automation based on price status:** Switch on a device when the price status sensor reports `cheap`, or delay it when it reports `expensive`.
* **Savings Alerts:** Receive a notification at the end of the month with insights from Comparison Mode: *"If you used the G12w tariff, you would have saved 50 PLN this month."*
* **Visual Indicators:** Change your living room light color to red when the current energy price is in the daily peak range.

---

## 📈 Visualization - ApexCharts

To visualize dynamic prices (RCE) on a chart, we recommend using the **ApexCharts** card. Below is the ready-to-use configuration code.

**Instructions:**
1. Ensure you have the [ApexCharts Card](https://github.com/RomRider/apexcharts-card) installed via HACS.
2. Add a new "Manual" card to your Lovelace dashboard.
3. Paste the following code:

```yaml
type: custom:apexcharts-card
experimental:
  color_threshold: true
header:
  show: true
  title: Ceny Energii (Dziś + Jutro)
  show_states: true
  colorize_states: true
  standard_format: false
now:
  show: true
  label: TERAZ
  color: "#29B6F6"
graph_span: 48h
span:
  start: day
yaxis:
  - min: 0
    decimals: 2
    apex_config:
      forceNiceScale: true
apex_config:
  stroke:
    curve: smooth
    width: 2
  xaxis:
    labels:
      format: HH:mm
  annotations:
    xaxis:
      - x: <%= new Date().setHours(24,0,0,0) %>
        strokeDashArray: 4
        borderColor: "#e74c3c"
        borderWidth: 2
        label:
          text: JUTRO
          style:
            color: "#fff"
            background: "#e74c3c"
series:
  - entity: sensor.energy_hub_aktualna_cena_dynamiczna
    name: Aktualna
    color: "#03A9F4"
    show:
      in_header: true
      in_chart: false
  - entity: sensor.energy_hub_minimalna_cena_dzis
    name: Min Dziś
    color: "#00E676"
    show:
      in_header: true
      in_chart: false
  - entity: sensor.energy_hub_maksymalna_cena_dzis
    name: Max Dziś
    color: "#FF1744"
    show:
      in_header: true
      in_chart: false
  - entity: sensor.energy_hub_aktualna_cena_dynamiczna
    name: Cena
    type: area
    show:
      in_header: false
    color_threshold:
      - value: 0
        color: "#2ecc71"
      - value: 0.4
        color: "#f39c12"
      - value: 0.7
        color: "#e74c3c"
    data_generator: |
      const data = [];
      const today = entity.attributes.today_prices;
      const tomorrow = entity.attributes.tomorrow_prices;
      const startTs = new Date().setHours(0, 0, 0, 0);

      if (today) {
        Object.entries(today).forEach(([hour, price]) => {
          data.push([startTs + (parseInt(hour) * 3600000), price]);
        });
      }

      if (tomorrow && Object.keys(tomorrow).length > 0) {
        Object.entries(tomorrow).forEach(([hour, price]) => {
          data.push([startTs + 86400000 + (parseInt(hour) * 3600000), price]);
        });
      }
      return data.sort((a, b) => a[0] - b[0]);
```

### ⚡ Energy Dashboard Integration
To ensure Home Assistant correctly calculates costs in the official Energy dashboard:

Go to Settings -> Dashboards -> Energy.

In the Grid Consumption section, edit your energy source (meter).

In the Use an entity with current price field, select: sensor.energy_hub_current_price.

Save changes.

### 📖 Documentation and Help
I invite you to the [forum](https://community.home-assistant.io/t/custom-component-pge-datahub-poland-dynamic-electricity-prices/970823)

Found a bug? Report it in the [Issues](https://github.com/AllonGit/energy_hub_poland/issues).

Discussions and feature requests: [Discussions](https://github.com/AllonGit/energy_hub_poland/discussions).

## 🏅 Credits & Acknowledgments

This project thrives thanks to community involvement. Special thanks to:

* **[@abnvle](https://github.com/abnvle)** – for designing and implementing a comprehensive testing architecture (over 1,500 lines of code!). Your contribution has fundamentally improved the stability and professionalism of this repository.
* **[@mkowalczuk](https://github.com/mkowalczuk)** – for adding the price status sensor for the entire G12 tariff family (G12/G12w/G12r/G12n), centralizing zone constants, and enabling configurable tariff selection in Comparison Mode (PR #55).

### ⚖️ License and Legal Notice
This project is licensed under the **Apache 2.0** license.

Commercial Use Restriction: The unique tariff comparison logic (Comparison Mode) and recommendation algorithms are provided for private, non-commercial use only. Using these specific modules in commercial products without the author's permission is prohibited.

Created by AllonGit. Market data (RCE) is sourced from public APIs of energy operators.

*© 2026 AllonGit*
