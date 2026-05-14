URUCHOMIENIE KROK PO KROKU

TO JEST WERSJA Z PRAWDZIWĄ SYNCHRONIZACJĄ
- Admin może działać na jednym urządzeniu
- Telebim może działać na drugim urządzeniu
- Oba urządzenia muszą być w tej samej sieci

KROK 1
Rozpakuj ZIP do folderu, np:
C:\telebim_sync

KROK 2
Otwórz cmd w tym folderze i wpisz:
pip install -r requirements.txt
python app.py

KROK 3
Na komputerze operatora otwórz:
http://localhost:8000/admin

KROK 4
W cmd wpisz:
ipconfig
Znajdź adres IPv4, np:
192.168.1.50

KROK 5
Na drugim urządzeniu otwórz:
http://192.168.1.50:8000/telebim?mode=full

KROK 6
Na telebimie wciśnij F11

ZMIANY W TEJ WERSJI
- tytuł: Spartakiada Gmin
- ciaśniejszy telebim, żeby mieścił się bez przesuwania
- usunięte napisy „Zatwierdzona” i „Nie pokazuj”
- ciaśniejszy układ Admin
- bardziej czytelne nazwy drużyn u góry

WAŻNE
- Jeśli Windows zapyta o zaporę, kliknij Zezwól.
- Telebim odświeża się automatycznie co 2 sekundy.


DODATKOWA POPRAWKA PEŁNEGO EKRANU
- link /telebim?mode=full od razu uruchamia układ pełnoekranowy strony
- w telebimie jest przycisk „Pełny ekran”, który przełącza przeglądarkę w prawdziwy fullscreen
- nadal możesz użyć F11
