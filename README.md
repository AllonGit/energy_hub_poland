# ⚡ Energy Hub Poland
## Twój inteligentny asystent kosztów energii w Home Assistant

![GitHub Release](https://img.shields.io/github/v/release/AllonGit/energy_hub_poland?style=for-the-badge&color=blue)
![License](https://img.shields.io/github/license/AllonGit/energy_hub_poland?style=for-the-badge&color=green)
![HACS](https://img.shields.io/badge/HACS-Default-blue?style=for-the-badge)
![Maintenance](https://img.shields.io/badge/Maintained%3F-yes-green.svg?style=for-the-badge)
![GitHub stars](https://img.shields.io/github/stars/AllonGit/energy_hub_poland?style=social)

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=AllonGit&repository=energy_hub_poland&category=integration)

**For the English version click [here](README_EN.md)**

<p align="center">
  <img src="custom_components/energy_hub_poland/brand/dark_logo@2x.png" width="400" alt="Energy Hub Poland Logo">
</p>

---

**Energy Hub Poland** to zaawansowana integracja dla Home Assistant, zaprojektowana specjalnie dla polskiego rynku energii. Pozwala na monitorowanie cen prądu, analizę kosztów oraz optymalizację zużycia energii w oparciu o rzeczywiste taryfy (w tym dynamiczne RCE).

Unikalną cechą jest **Tryb Porównania**, który analizuje Twoje zużycie i podpowiada, która taryfa byłaby dla Ciebie najbardziej opłacalna. Od najnowszych aktualizacji integracja udostępnia także praktyczne sensory wspierające codzienną automatyzację, takie jak status ceny, najlepsza godzina uruchomienia obciążenia i potencjał oszczędności.

## 🌟 Możliwości i Tryby Pracy

Integracja obsługuje osiem głównych trybów operacyjnych:

### 1. 📉 Tryb Dynamiczny (RCE)
Pobiera godzinowe stawki rynkowe bezpośrednio z PSE/TGE.
* Idealny dla prosumentów na zasadach net-billing.
* Prezentuje ceny netto (bez VAT i opłat dystrybucyjnych).
* Możliwość doliczenia **opłat dystrybucyjnych** (stałych i zmiennych).
* Opcjonalne automatyczne doliczanie **23% VAT**.
* Dostarcza dodatkowe sensory praktyczne: status ceny (`cheap/normal/expensive`), najlepszą godzinę uruchomienia obciążenia oraz potencjał oszczędności.

### 2. 🏠 Tryb G11
Stała taryfa jednostrefowa z ceną energii wprowadzoną przez użytkownika.
* Umożliwia doliczenie zmiennej opłaty sieciowej i VAT.

### 3. 🏠 Tryb G12
Klasyczna taryfa dwustrefowa zdefiniowana przez użytkownika.
* Możliwość ręcznego wprowadzania godzin szczytowych (np. `6-13,15-22`).
* Śledzenie kosztów w strefie drogiej i taniej.
* Sensor statusu taryfy (`peak/offpeak` – strefa szczytowa / pozaszczytowa) do automatyzacji.

### 4. 🏖️ Tryb G12w (Weekendowy)
Rozszerzona taryfa dwustrefowa, uwzględniająca polski kalendarz świąt.
* Automatycznie traktuje **soboty, niedziele oraz polskie święta ustawowe** jako strefę pozaszczytową (tanią).
* Wykorzystuje bibliotekę `holidays` do precyzyjnego wykrywania dni wolnych od pracy w Polsce.
* Sensor statusu taryfy (`peak/offpeak` – strefa szczytowa / pozaszczytowa) do automatyzacji.

### 5. 🌙 Tryb G12r
Taryfa dwustrefowa z tanią strefą codziennie w godzinach **22:00–7:00** i **13:00–16:00**.
* Używa tego samego harmonogramu przez cały tydzień, również w weekendy i święta.
* Pozwala skonfigurować stawki szczytową i pozaszczytową oraz zmienną opłatę sieciową.
* Sensor statusu taryfy (`peak/offpeak`) do automatyzacji.

### 6. 🌑 Tryb G12n
Taryfa dwustrefowa z tanią strefą w godzinach **1:00–5:00** od poniedziałku do soboty (niedziele i święta całkowicie pozaszczytowe).
* Uwzględnia polski kalendarz świąt ustawowych.
* Sensor statusu taryfy (`peak/offpeak`) do automatyzacji.

### 7. 🔺 Tryb G13
Trzystrefowa taryfa dostosowana do operatora.
* **Enea G13active:** automatyczna miesięczna tabela godzinowa dla 7 dni w tygodniu.
* **Tauron i inni operatorzy:** model letnio-zimowy z dwoma strefami szczytowymi.
* Sensor bieżącej ceny i strefy, tak jak w pozostałych taryfach strefowych.

### 8. 📊 Tryb Porównania (Eksperymentalny)
Najpotężniejsza funkcja integracji.
* Oblicza koszty zużycia energii dla **wszystkich obsługiwanych taryf jednocześnie** w czasie rzeczywistym.
* Uwzględnia zdefiniowane opłaty sieciowe, pozwalając na realne porównanie kosztów "z rachunku".
* Wskazuje potencjalne oszczędności przy zmianie taryfy.
* Wymaga podłączenia licznika energii (encja `kWh`, typ `total_increasing`).
* Możliwość wyboru aktywnych taryf do porównania w opcjach integracji.

### Taryfa G13
* **Enea (G13active):** strefy godzinowe wyliczane automatycznie wg miesięcznej tabeli operatora (3 strefy: zalecanego ograniczania, pozostałe godziny doby, zalecanego poboru) – obowiązuje 7 dni w tygodniu. Mapowanie na ceny: **zalecanego ograniczania → Strefa 1**, **pozostałe godziny → Strefa 2**, **zalecanego poboru → Strefa 3**.
* **Tauron i pozostali:** model sezonowy (lato/zima) z edytowalnymi godzinami szczytów 1 i 2; weekendy i święta liczone jako strefa tania.
* **Okres ważności tabeli:** zakodowana tabela miesięczna odpowiada taryfie dystrybucyjnej Enea Operator, pkt 2.2.11 (edycja 2026). Po każdej zmianie taryfy przez operatora wartości wymagają weryfikacji i ewentualnej aktualizacji w `tariffs.py` (`_ENEA_G13_ZONES`).

---

## 🚀 Instalacja

### Krok 1: Instalacja przez HACS

1. Otwórz **HACS** w Home Assistant.
2. Wyszukaj `Energy Hub Poland`
3. Kliknij **Pobierz**.
4. **Zrestartuj Home Assistant**.

### Krok 2: Konfiguracja

1. Przejdź do **Ustawienia** -> **Urządzenia i usługi**.
2. Kliknij przycisk **Dodaj integrację**.
3. Wyszukaj **Energy Hub Poland**.
4. Postępuj zgodnie z kreatorem konfiguracji:

---

### 🆕 Co nowego

#### Beta 2.0.0b1

* **Jednolity silnik taryf** – G11, G12, G12w, G12r, G12n i G13 korzystają z wspólnego punktu wyliczania ceny i strefy.
* **Bezpośredni tryb G13** – G13 można skonfigurować jako osobny tryb pracy, nie tylko w porównaniu.
* **Najlepszy 2-godzinny blok** – nowy sensor wskazuje najtańszy ciągły blok uruchomienia obciążenia.
* **Okno optymalnego zużycia** – binarny sensor automatycznie włącza się w najtańszym 2-godzinnym bloku.
* **Prognoza kosztu miesiąca** – ranking taryf, koszt dotychczasowy i projekcja do końca miesiąca.
* **Tryb G11** – stałą taryfę G11 można teraz skonfigurować jako osobny tryb pracy.
* **Historia kosztów miesięcznych** – coordinator zapisuje koszt i rozbicie poprzednich miesięcy w cache Home Assistant.
* **Najtańszy koszt taryfy** – nowy sensor porównawczy pokazuje bieżący minimalny koszt oraz historię miesięcy.

Najnowsze aktualizacje rozszerzają integrację o:

* **Sensor statusu ceny dla taryf G12/G12w/G12r/G12n** – nowe sensory informują o aktywnej strefie taryfy (`peak` / `offpeak`), aktualizowane co godzinę na pełnej godzinie.
* **Wybór taryf w trybie porównawczym** – w opcjach integracji można teraz włączać i wyłączać poszczególne taryfy do porównania.
* **Sensor statusu ceny w trybie dynamicznym** – klasyfikuje bieżącą cenę jako `cheap`, `normal` lub `expensive`.
* **Najlepsza godzina uruchomienia** – wskazuje najkorzystniejszą godzinę do uruchomienia obciążenia.
* **Potencjał oszczędności** – pokazuje, ile można zaoszczędzić, przesuwając zużycie na najtańszą godzinę.

Dodatkowo poprawiono stabilność logiki sensorów, usunięto duplikację kodu i rozszerzono pokrycie testami regresyjnymi.

---

## 💡 Przykłady Użycia

Oto jak możesz wykorzystać Energy Hub Poland w swoich automatyzacjach:

* **Inteligentne ładowanie:** Uruchom ładowarkę EV tylko wtedy, gdy cena w taryfie dynamicznej spadnie poniżej ustalonego progu.
* **Automatyzacje oparte na statusie ceny:** Włącz urządzenie, gdy sensor statusu ceny pokaże `cheap`, albo odłóż pracę, gdy cena jest `expensive`.
* **Powiadomienia o oszczędnościach:** Otrzymuj powiadomienie na koniec miesiąca z informacją z Trybu Porównania: *"Gdybyś używał taryfy G12w, zaoszczędziłbyś 50 PLN w tym miesiącu"*.

---

## 📈 Wizualizacja - ApexCharts

<p align="center">
  <img src="images/ApexChart.png" width="400" alt="Energy Hub Price Chart">
</p>

Aby zwizualizować ceny dynamiczne (RCE) na wykresie, zalecamy użycie karty **ApexCharts**. Poniżej znajduje się gotowy kod konfiguracyjny.

**Instrukcja:**
1. Upewnij się, że masz zainstalowany dodatek [ApexCharts Card](https://github.com/RomRider/apexcharts-card) z HACS.
2. Dodaj nową kartę "Manual" na swoim dashboardzie Lovelace.
3. Wklej poniższy kod:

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

## ⚡ Integracja z Panelem Energia
Aby Home Assistant poprawnie liczył koszty w oficjalnym panelu Energia:

1. Przejdź do Ustawienia -> Pulpity nawigacyjne -> Energia.

2. W sekcji Zużycie sieci, edytuj swoje źródło energii (licznik).

3. W polu Użyj encji z aktualną ceną wybierz: sensor.energy_hub_current_price.

4. Zapisz zmiany.


## 📖 Dokumentacja i Pomoc
Więcej szczegółów znajdziesz w dokumentacji:

🛠️ [Pełna instrukcja konfiguracji](docs/setup.md) – szczegółowy opis parametrów i opcji.

🔧 [Rozwiązywanie problemów](docs/troubleshooting.md) – najczęstsze błędy i sposoby ich naprawy.

🐛 [Zgłaszanie błędów](https://github.com/AllonGit/energy_hub_poland/issues) – jeśli znajdziesz błąd, zgłoś go tutaj.

💬 [Dyskusje](https://github.com/AllonGit/energy_hub_poland/discussions) – masz pomysł na nową funkcję? Napisz!

## 🏅 Podziękowania

Projekt rozwija się dzięki zaangażowaniu społeczności. Szczególne podziękowania dla:

* **[@abnvle](https://github.com/abnvle)** – za zaprojektowanie i wdrożenie kompleksowej architektury testowej (ponad 1500 linii kodu!). Twój wkład fundamentalnie podniósł stabilność i profesjonalizm tego repozytorium.
* **[@mkowalczuk](https://github.com/mkowalczuk)** – za dodanie sensora statusu ceny dla całej rodziny taryf G12 (G12/G12w/G12r/G12n), centralizację stałych stref oraz możliwość konfiguracji taryf w trybie porównawczym (PR #55).

## ⚖️ Licencja i Nota Prawna
Ten projekt jest licencjonowany na podstawie licencji **Apache 2.0**.

**Ograniczenie użytku komercyjnego:** Unikalna logika porównywania taryf (Comparison Mode) oraz algorytmy rekomendacji są udostępniane wyłącznie do użytku prywatnego i niekomercyjnego. Wykorzystywanie tych konkretnych modułów w produktach komercyjnych bez zgody autora jest zabronione.

Autorem integracji jest **AllonGit**. Dane rynkowe (RCE) pochodzą z publicznych API operatorów energetycznych.

*© 2026 AllonGit*
