# Temporal Rebirth 1.0.2 — projekt changelogu

Poprawki względem 1.0.1. Szczegóły i uzasadnienia: [review-1.0.2.md](review-1.0.2.md).

## Poprawki

- Gdy zapisu moda w świecie nie da się odczytać (np. po powrocie do starszej wersji moda), mod nie zapisuje nic w jego
  miejsce. Oryginał zostaje nietknięty do czasu przywrócenia kopii, a log mówi, co zrobić. Jeśli nieczytelna jest lista
  graczy bez żyć, mechanika żyć jest do tego czasu wyłączona, zamiast po cichu uwolnić wszystkie duchy i zdjąć bany.
- Przy `Time.Offline=false` czas online liczy się od wejścia do wyjścia z gry. Wcześniej każda wizyta traciła do 5 s,
  a bardzo krótkie wizyty nie liczyły się wcale.
- Zatrzymanie serwera zapisuje stan moda z ostatnich sekund, który wcześniej mógł przepaść.
- `/rebirth import` odrzuca kody o złej budowie i niczego wtedy nie zmienia. Wcześniej taki kod mógł przywrócić ustawienia
  presetu. Część kodu z ustawieniami nie zmienia komunikatów, a część z komunikatami nie zmienia ustawień.
