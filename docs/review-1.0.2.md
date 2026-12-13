# Temporal Rebirth 1.0.2 — poprawki po review

Punktem odniesienia jest 1.0.1 (`f28935f`). Numer 1.0.2 jest roboczy. Pierwszą wersję tego dokumentu (propozycje przed
implementacją) przygotował inny agent. Każdą tezę sprawdzono potem w kodzie i w zdekompilowanej grze (1.22.0 i 1.22.7).
Poniżej opisano, co się potwierdziło i co zmieniono. [Projekt changelogu](release-1.0.2.md) obejmuje tylko zmiany
odczuwalne dla graczy i administratorów.

| | werdykt | stan |
|---|---|---|
| P1 · dane świata po błędzie odczytu | potwierdzone, poważniejsze, niż pisało review | wdrożone, scenariusz `unreadable` |
| P2 · czas online przy krótkich sesjach | potwierdzone | wdrożone, scenariusz `short_visits_count_whole` |
| P2 · import kodów | potwierdzone, ale tylko dla kodów spoza konfiguratora | wdrożone bez limitu rozpakowania, scenariusz `badly_shaped_codes_change_nothing` |
| P2 · ostrzeżenia kompilatora | potwierdzone | wdrożone: Release bez ostrzeżeń na 1.22.0 i 1.22.7 |
| P3 · koszt zapisu | nietrafione | odrzucone |
| N1 · zapis przy zamknięciu serwera (nowe) | znalezione przy testach P2 | wdrożone |

## N1 · Zapis przy zamknięciu serwera nie docierał do moda

[TemporalRebirthModSystem.Dispose](../src/TemporalRebirthModSystem.cs) · [Afterlife.Save](../src/Afterlife.cs)

Przy `/stop` gra wywołuje `OnBeginShutdown` systemów w kolejności z `ServerMain.Systems`. `ServerSystemModHandler`
(indeks 6) robi `Dispose` modów, zanim `ServerSystemLoadAndSaveGame` wywoła `TriggerGameWorldBeingSaved`. Nasz `Dispose`
odpinał przy tym `GameWorldSave`. Zapis przy zamknięciu nigdy więc nie trafiał do moda, a na dysk szło to, co mod sam
zapisał ostatnio. Większość zmian zapisuje się od razu, ale czas online i ustawienia z `Land` mogły się różnić o jeden
interwał (5 s). Wykrył to scenariusz `short_visits_count_whole`: po restarcie było 10,1 s zamiast 12,3 s.

**Co zrobiono.** `Dispose` przed odpięciem zdarzeń wywołuje `Rebirth.OnWorldSave`, czyli dolicza czas i wykonuje `Save`.
Wyjątek trafia do logu i nie blokuje zamknięcia. `Afterlife.Save` nic nie robi przed `Load`, bo serwer, który padł przed
`SaveGameLoaded`, wpisałby inaczej puste kolekcje na niewczytane dane. Ta sama klasa błędu co P1.

## P1 · Ochrona danych świata po błędzie odczytu

[Afterlife.Read i Store](../src/Afterlife.cs) · [LifeRules.SaveUnreadable](../src/LifeRules.cs)

**Co się potwierdziło.** `Read<T>` po błędzie JSON zwracał pusty słownik. `PinOldEntries` od razu wywoływał `Save`. Review
pisało, że „trwałej utraty danych nie odtworzono”. Jest jednak gorzej. `SaveGame.StoreData` tylko podmienia bajty w słowniku
`ModData` w pamięci. Na dysk trafiają one przy najbliższym autozapisie albo przy zatrzymaniu serwera. Za każdym razem gra
wywołuje wtedy `GameWorldSave`, czyli nasz `Save`. Pusta lista graczy trafiłaby więc na dysk najpóźniej po kilku minutach.
Duchy wróciłyby wtedy do życia, bany by zniknęły, a oryginalnych bajtów nie dałoby się odzyskać.

Najbardziej prawdopodobna przyczyna to nie uszkodzony plik, tylko **cofnięcie wersji moda**. Przykład: przyszła wersja
dopisze wartość do `Phase` albo `ReturnReason`, a starszy mod przy odczycie rzuci `JsonException`. Do tego wpis `null`
(`{"uid": null}`) dawał `NullReferenceException` w `Load`, a JSON `null` traktowano jak pusty świat.

**Co zrobiono.**

- `Read` odróżnia brak klucza (nowy świat) od wartości nieczytelnej: błąd JSON, `null`, wpis `null`, nieznana wartość enuma.
  Taki klucz trafia do `unreadable`. `Store` nigdy go nie nadpisuje aż do restartu serwera. Blokada obejmuje migrację,
  zapis co 5 s, zmiany na żywo i `GameWorldSave`, bo wszystkie przechodzą przez `Store`. Log podaje klucz, przyczynę
  i sposób naprawy (kopia świata albo wersja moda, która umie to odczytać).
- Nieczytelna lista graczy (`temporalrebirth-ghosts`) ustawia `LifeRules.SaveUnreadable`. Mod działa wtedy jak przy
  nieudanej łatce `RespawnPatch`: życia są nieograniczone, a duchy, bany i rytuały są wyłączone. Review zostawiało to do
  uzgodnienia. Wybrano wariant „wyłączone zamiast połowicznie działające”, zgodny z zasadą z `CLAUDE.md`. Skutek dla
  administratora: zbanowani mogą wejść, a gracze w trybie obserwatora nim zostają, dopóki zapisu się nie naprawi. Bez listy
  i tak nie wiadomo, kogo to dotyczy.
- Nieczytelne punkty albo czasy rytuałów nie wyłączają moda. Zmiany w nich w tej sesji przepadną przy restarcie, o czym
  mówi log.
- `Load` uzupełnia też nazwę `null`, nie tylko pustą.

**Nie zrobiono:** zapisu tylko zmienionych rekordów po migracji. Blokada całego klucza wystarcza, a zapis rekordów
z osobna wymagałby zmiany formatu.

**Test** (`lives.py`, grupa `unreadable`): helper `/trt corrupt` wpisuje `{oops` pod listę graczy i `null` pod punkty,
po zapisie moda. Następnie: restart, komunikaty w logu, pusty rejestr, oznaczenie punktu, `/autosavenow` i drugi
restart. Na końcu porównujemy bajty obu kluczy z wejściem. Klucz rytuałów, który dało się odczytać, nadal jest zapisywany.
Nie sprawdzono migracji z 0.6.1 na uszkodzonym świecie. Czysty świat i migrację pokrywają istniejące grupy `old*`.

## P2 · Czas online przy krótkich sesjach

[Afterlife.CountOnline, StartCount, StopCount](../src/Afterlife.cs) · [Rebirth.OnPlayerDisconnect, OnWorldSave](../src/Rebirth.cs)

**Co się potwierdziło.** `StartCount` przy logowaniu usuwał znacznik. Pierwszy pomiar dopiero go ustawiał. Wyjście przed
kolejnym pomiarem gubiło resztę. Każda sesja traciła od 0 do 5 s, a wizyta krótsza niż 5 s mogła nie dodać nic.

**Co zrobiono.** Rozwiązanie jest prostsze niż w propozycji, bez osobnego zegara monotonicznego:

- logowanie ustawia znacznik na „teraz”, więc liczy się czas od wejścia;
- `PlayerDisconnect` dolicza czas do chwili wyjścia i usuwa znacznik, więc nic nie zostaje w `counted`;
- `GameWorldSave` dolicza czas wszystkim obecnym przed zapisem, a przy zatrzymaniu serwera robi to `Dispose` (zob. N1).
  Podwójnego naliczenia nie ma, bo każdy pomiar przesuwa znacznik;
- `MaxGap` (10 s) zostaje jako ochrona przed zawieszonym serwerem.

Początek fazy Serving po śmierci bez przelogowania już działał. Pomiary trwają też w fazie Dying (bez doliczania), więc
nadwyżka wynosi najwyżej jeden interwał. To pominięto.

**Test** (`returns.py`, `short_visits_count_whole`): duch z `Time.Offline=false`, trzy wizyty po około 4,5 s i 8 s
przerwy. Przyrost `OnlineSeconds` ma wynieść 9–20 s: bez poprawki byłoby bliżej 0, a liczenie przerw dałoby ponad 30 s.
Wartość przetrwa restart. Istniejący `only_time_online_counts` nadal przechodzi.

## P2 · Import konfiguracji bez przypadkowego resetu ustawień

[ConfigFile.ReadCode](../src/Config/ConfigFile.cs)

**Co się potwierdziło.** `json["s"] as JObject ?? []` traktowało `s` złego typu jak pusty zestaw zmian, więc import
przywracał preset. `(string?)json["part"]` i `json["p"]` rzucały wyjątek poza `try`, gdy pole nie było tekstem. Część
`settings` przyjmowała komunikaty. Konfigurator (`commands` w `logic.js`) zawsze jednak pisze `s` jako obiekt i nigdy nie
miesza części. Problem dotyczy więc tylko kodów ręcznie zmienionych albo z innego narzędzia, a uszkodzony wklejony kod
wywraca się wcześniej, na base64, deflate albo JSON.

**Co zrobiono.**

- `part` i `p` muszą być tekstem albo ich nie ma, a `s` obiektem albo go nie ma. Inaczej import zwraca „cannot be read”
  i niczego nie zmienia. Brak `s` nadal oznacza „sam preset”.
- `settings` pomija komunikaty, a `messages` pomija ustawienia, z osobnym komunikatem „does not belong in this part”.
  Nieznane klucze i `fileOnly` działają jak dotąd.

**Odrzucono:** limit bajtów przy rozpakowaniu. Komenda ma najwyżej 1000 znaków (czat obcina do 1024, konsola odrzuca
dłuższe linie), więc po base64 to około 750 B. Deflate rozpakowuje najwyżej około 1032 razy więcej, czyli poniżej 1 MB.
Komenda wymaga też uprawnień administratora.

**Test** (`config.py`, `badly_shaped_codes_change_nothing`): cztery kody złego kształtu nie zmieniają pliku. Część
`settings` z komunikatem zmienia tylko ustawienia, a część `messages` z ustawieniem zmienia tylko komunikat.

## P2 · Ostrzeżenia kompilatora

- `DrifterStones.TopUp`: przy szukaniu wolnego miejsca sloty `null` są pomijane, a stos jest brany do zmiennej lokalnej
  przed `StackSize++`. Zachowanie się nie zmienia.
- `Rituals` (zwrot wskrzeszonego): w obu obsługiwanych wydaniach `Entity.ServerPos` to `[Obsolete] public EntityPos
  ServerPos => Pos;`, co sprawdzono dekompilacją 1.22.0 i 1.22.7. Przypisania przez `ServerPos` były drugim zapisem tego
  samego pola, więc usunięcie ich nic nie zmienia. Nie trzeba sprawdzać tego na kliencie.

Na 1.22.0 kompilator zgłaszał tylko jedno z dwóch CS8602, bo adnotacje API różnią się między wersjami. Teraz oba buildy
Release kończą się bez ostrzeżeń i bez ich wyciszania.

## P3 · Koszt zapisu i sprawdzania powrotów — odrzucone

Review liczyło „720 wywołań okresowego zapisu na godzinę i 2160 serializacji” jako koszt do zmniejszenia. `StoreData`
jednak nie dotyka dysku: wstawia `byte[]` do `ConcurrentDictionary` w pamięci (`SaveGame.StoreData`, 1.22.7). Na dysk
trafia to tylko przy autozapisie świata, a tego zmiana w modzie nie przyspieszy. Szacunek: 1000 wpisów offline po około
300 B to około 300 KB JSON, czyli pojedyncze milisekundy co 5 s. Przy typowych kilku wpisach to mikrosekundy. Podział
zapisu, śledzenie zmian rekordu (`Travelling`, `Start`, `AtSpawn`, `LandedAtUtc`) i iterowanie po graczach online
wprowadziłyby nowe miejsca na błędy utraty stanu w zamian za niemierzalny zysk. Wrócić do tego tylko wtedy, gdy profil
serwera wskaże `Afterlife.Save`.

## Do zrobienia przed wydaniem

- Pełny przebieg testów 2026-12-13: 146 ok, 0 błędów. Wersja w `modinfo.json` to 1.0.2. Zostaje wydanie (GitHub, ModDB).
- Changelog: [release-1.0.2.md](release-1.0.2.md).
