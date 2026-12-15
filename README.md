# THMH Monitoring

Prosty monitor ceny **Węgiel Groszek 26 PREMIUM** (cena „Luzem 1 tona") ze strony
[thmh.pl/cennik](https://www.thmh.pl/cennik/). Uruchamiany raz dziennie (cron, ok.
12:00) na VPS. Gdy cena się zmieni, zniknie ze strony („brak" / „nie ma") albo
struktura strony się posypie — dostajesz powiadomienie na Telegramie. Bez
zmian — cisza.

Czysty Python 3 (tylko biblioteka standardowa) — zero zależności do instalacji.

## Jak to działa

1. Skrypt pobiera stronę cennika.
2. Wyciąga sekcję „Węgiel Groszek 26 PREMIUM" i z niej linię `Luzem 1 tona – <cena>`.
3. Porównuje z ostatnim stanem zapisanym w `state.json`.
4. Wysyła wiadomość na Telegram tylko gdy: pierwsze uruchomienie (potwierdzenie
   startu), cena zmieniona, cena zniknęła, cena wróciła, nie można znaleźć
   ceny (zmiana struktury strony) albo błąd pobierania strony.
5. Zapisuje nowy stan i log do `monitor.log`.

## Konfiguracja Telegram

1. Na Telegramie porozmawiaj z [@BotFather](https://t.me/BotFather):
   `/newbot` → podaj nazwę → dostaniesz **token** (np. `123456789:AAF...`).
2. Wyślij dowolną wiadomość do swojego nowego bota (np. „hej").
3. Otwórz w przeglądarce:
   `https://api.telegram.org/bot<TOKEN>/getUpdates` — w odpowiedzi znajdziesz
   `"chat":{"id":123456789,...}` — to Twój **chat_id**.
4. Skopiuj `config.example.json` → `config.json` i wpisz token oraz chat_id.

Alternatywnie zamiast `config.json` możesz ustawić zmienne środowiskowe
`TELEGRAM_BOT_TOKEN` i `TELEGRAM_CHAT_ID`.

## Instalacja na VPS (Linux)

```bash
git clone https://github.com/rafalwizen/thmh-monitoring.git /opt/thmh-monitoring
cd /opt/thmh-monitoring
cp config.example.json config.json
nano config.json          # wpisz token i chat_id
python3 monitor.py        # test ręczny - powinieneś dostać wiadomość startową
```

## Cron — codziennie o 12:00

`crontab -e` i dopisz:

```cron
0 12 * * * /usr/bin/python3 /opt/thmh-monitoring/monitor.py >> /opt/thmh-monitoring/cron.log 2>&1
```

**Strefa czasowa:** cron używa czasu serwera. Sprawdź `date` i
`timedatectl`:

- Jeśli VPS stoi w `Europe/Warsaw` — powyższa linia działa jak należy.
- Jeśli VPS jest w UTC, ustaw strefę: `sudo timedatectl set-timezone Europe/Warsaw`
  (najprościej), albo przesuń godzinę ręcznie: zima to `0 11 * * *`, lato
  (CEST) to `0 10 * * *`.

## Testy

```bash
python3 -m unittest -v
```

## Zmiana produktu / ceny

W `monitor.py` na górze pliku:

- `URL` — monitorowana strona,
- `PRODUCT_NAME` — nagłówek produktu (dokładny tekst ze strony).

Parser szuka w sekcji produktu linii `Luzem 1 tona – <cena>`; myślnik może być
różny (`-`, `–`, `—`, encja HTML), cena może zawierać spacje tysięcy i „zł".

## Pliki

| Plik | Rola |
|---|---|
| `monitor.py` | cały monitor |
| `config.json` | token + chat_id (w `.gitignore`, nie trafia do repo) |
| `state.json` | ostatni odczytany stan (tworzony automatycznie) |
| `monitor.log` | log przebiegów (tworzony automatycznie) |
| `test_monitor.py` | testy parsera (offline) |
