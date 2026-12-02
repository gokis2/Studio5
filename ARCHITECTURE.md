# Studio 5 — kontrakt architektury v0.1

Status: zatwierdzenie fundamentu przez właściciela jeszcze wymagane. Wybory projektowe są punktem startowym, nie dowodem wydajności.

## Topologia i granice

Modularny monolit logiczny, osobne procesy API i wykonawców w miarę potrzeb. Python/FastAPI, React/TypeScript/Vite, PostgreSQL jako trwały magazyn stanu; lokalny magazyn plików przez port, opcjonalny S3. Jeden host wystarcza na początek. Nie wprowadzaj mikroserwisów, brokera, Redis ani Kubernetes bez pomiarów i decyzji. API nie uruchamia ciężkich zadań. Workery GPU/CPU/integracji/harmonogramów mają niezależne cykle życia i wspólny kontrakt zadań. GPU ma jedno logiczne źródło decyzji o przydziale per urządzenie/host, egzekwowane także przy awarii.

Kod backendu: `backend/studio/{apps,core,modules,adapters,contracts}`. Reguły zależności w `architecture/rules.json`. `apps` to composition roots (wiring, lifecycle, transport), nie logika biznesowa. `contracts` to stabilne typy i porty; `core/<capability>` to mechanizmy wspólne; `modules/<domain>` posiada logikę biznesową i dane; `adapters/<provider>` implementuje porty. Pakiety mają jawne publiczne powierzchnie `api.py` lub `contracts.py`; `__init__.py` nie jest ukrytym publicznym API. Warstwy nie odwołują się cyklicznie. Domena nie importuje adaptera; wstrzykiwanie przez port. Bez dynamicznych importów we własnym kodzie bez decyzji architektonicznej. Frontend ma app shell, core, design system, modules; granice TS muszą zostać egzekwowane przez analizator AST przed pierwszym modułem UI (bramka obecnie blokuje pliki JS/TS w frontendzie).

## Kontrakty, które muszą powstać zanim będą używane

- Access: identyfikacja z sesji, domyślna odmowa, jawne uprawnienia; każdy odczyt/zapis jest owner-scoped. Osobne schematy PostgreSQL i role z minimalnymi uprawnieniami; migracje wersjonowane. Testy dwóch właścicieli i odmowy. Bramka statyczna nie dowodzi izolacji SQL.
- Jobs: trwały zapis, typ, owner, idempotency key, stan, attempt/fencing token, lease, heartbeat, resource demand; claim w transakcji, CAS dla zmian stanu. Jawne dozwolone przejścia stanów, cancel, expiry i recovery; bounded retries tylko dla bezpiecznych operacji. Po niepewnym skutku zewnętrznym stan UNCERTAIN, reconciliation przed retry. Działający proces może wymagać potwierdzenia zatrzymania przed zwolnieniem GPU. Nie obiecujemy exactly-once dla zewnętrznych usług.
- Billing: niezmienny ledger, rezerwacja/settlement/release z unikalną referencją, transakcja z zadaniem tam gdzie to możliwe; reconcile po awarii. Nigdy nie obciążaj dwa razy za tę samą próbę rozliczenia.
- Media: asset ID, owner, wersja, checksum, źródło, storage key, status i retencja; niezmienne pliki, zapis tymczasowy i potwierdzony commit; DB i storage nie są jedną transakcją, recovery usuwa lub uzgadnia orphaned artifacts.
- Events: fakty po commit przez transactional outbox; komendy i zapytania przez jawne API. Konsumenci idempotentni. SSE owner-scoped z resync, bez prywatnych payloadów w publicznym cache. Nie używaj SSE jako trwałej kolejki.
- Workflow: wersjonowany graf i checkpointy kroków; trwały harmonogram, jawny consent dla publikacji, bounded retries oraz przewidywalna anulowalność. Najpierw konkretny pionowy scenariusz, nie uniwersalny silnik na zapas.
- Resource/integration: ograniczony CPU/GPU/VRAM/RAM/disk, fairness, backpressure, rate limits, timeouts, jawne klasy retry, pomiary przed optymalizacją.

## Definicja gotowości

W pierwszym pionowym scenariuszu trzeba udowodnić całą ścieżkę: sesja → zadanie → worker → wynik → rozliczenie → SSE; test restartu API podczas zadania, awarii workerów i duplikatu żądania. Kolejne mechanizmy dodawaj dopiero, gdy scenariusz ich potrzebuje. CI nie daje gwarancji wydajności, jakości obrazu ani poprawności produkcji. Testy 1/5/10/25/50 sesji z izolowanymi fixture dopiero na gotowym środowisku testowym; bez płatnych providerów i danych produkcji.

## Zmiana architektury

Osobna ADR, uzasadnienie, konsekwencje, testy i rollback. Właściciel zatwierdza, nie agent. Zasady chronione przez zaufaną bramkę bazową; patrz OWNER_SETUP. Testy statyczne to zabezpieczenie częściowe, nie sandbox ani dowód bezpieczeństwa.
