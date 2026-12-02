# Stan Studio 5

- Etap: FOUNDATION-00 (pakiet startowy, aplikacja jeszcze nie istnieje).
- KOD: pliki startowe przygotowane lokalnie; SHA po imporcie do GitHub.
- VERIFY: lokalne testy bramki — wynik zapisany w VALIDATION.md; CI GitHub i ochrona main niezweryfikowane.
- PROD: brak; żadnego runnera, sekretów ani danych produkcyjnych.
- Następne: właściciel tworzy puste publiczne repozytorium i daje dostęp; import startowy, potwierdzenie checków i reguł gałęzi; dopiero potem FOUNDATION-01.
- Aktualny zakres statycznej kontroli: Python AST, ścieżki chronione, nazwy plików potencjalnie prywatnych. TS/JS we frontendzie zablokowany do wdrożenia analizatora. Nie wykrywa dowolnej logiki domenowej, SQL, sekretów ani obchodzenia przez dowolne wykonywanie kodu. Nie przedstawiać jako pełnego audytu.
