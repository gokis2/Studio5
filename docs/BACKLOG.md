# Backlog — stan bieżący, nie kronika

| ID | Zakres | Kryterium odbioru | Status |
|---|---|---|---|
| FOUNDATION-00 | Zasady, gate i repo | Testy negatywne, PR check, ochrona main potwierdzone | lokalnie, GitHub otwarte |
| FOUNDATION-01 | Pakiet backend/API, konfiguracja testowa | minimalny health, izolowany lifecycle, test architektury | otwarte |
| FOUNDATION-02 | PostgreSQL, migracje, owner/access | role i migracje, test dwóch właścicieli | otwarte |
| FOUNDATION-03 | Trwałe zadania i worker | claim/lease/fencing/cancel/recovery, test restartu | otwarte |
| FOUNDATION-04 | Media, ledger i outbox | zapis wyniku, idempotencja i recovery crash | otwarte |
| FOUNDATION-05 | Frontend i granice TS | AST gate z testami negatywnymi, shell, sesja, SSE | otwarte |
| PHOTO-01 | Pierwsza pionowa ścieżka generacji | fake provider → realny izolowany test GPU po zgodzie, wynik i rozliczenie | otwarte |
| SCALE-01 | Baseline i awarie | pomiar p50/p95, CPU/RAM, SQL/API, restart i obciążenie 1/5/10; 25/50 według potrzeb | otwarte |

Nowe polecenie właściciela nie wymaga ID. Agent przypisuje istniejące albo nowe ID, zakres i test odbioru; nie przeskakuje niezbędnych zależności. Nie oznacza PROD na podstawie samego merge.
