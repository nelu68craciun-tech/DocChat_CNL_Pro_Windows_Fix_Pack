# DocChat CNL Pro — reconstrucție desktop nativă (Windows)

Această ramură este o aplicație desktop PySide6. Nu folosește HTML, browser, server HTTP local sau WebView. Interfața este construită integral cu widget-uri Qt.

## Funcții incluse în această bază
- Chat local prin `llama-cpp-python` și modelul Qwen 1.5B Q4_K_M.
- Biblioteca Medicina V5.15 inclusă și import de fișiere `.md` / `.txt`.
- Căutare locală lexicală de fragmente (Top 5–35).
- Setări persistente: tokeni, Top-K, context, Temperature, Top-P, fire CPU.
- Registru de pacienți cu seif local criptat (Fernet + PBKDF2); atașare și export de copii ale analizelor/documentelor în interiorul seifului.
- Build PyInstaller `onedir`, fără consolă, cu colectarea explicită a DLL-urilor llama.cpp și verificare pentru `base_library.zip` și `encodings` (`.py` sau `.pyc`).

## Construire
1. Deschide proiectul în GitHub.
2. Înlocuiește conținutul repository-ului cu acest proiect, păstrând `.github/workflows/build-windows.yml`.
3. Rulează Actions → Build DocChat CNL Pro Native Windows → Run workflow.
4. Descarcă artifact-ul `DocChat-CNL-Pro-Windows-Portable` și extrage integral arhiva. Nu copia doar EXE.

Scriptul descarcă modelul GGUF la construire, astfel încât acesta este inclus în folderul portabil rezultat. Prima compilare necesită internet; utilizarea aplicației după instalare nu necesită internet.

## Cerințe / limitări cunoscute ale Alpha
- Modelul curent are context configurat la 4096. Opțiunile 8192–16000 sunt pregătite pentru modele viitoare și sunt limitate la 4096 în această versiune.
- Indexarea este lexicală (nu embeddings), fără dependențe cloud.
- Seiful pacienților este criptat local; parola nu poate fi recuperată. Păstrează o copie de siguranță a fișierelor `patients.vault` și `patients.salt`.
- Acesta este un prototip tehnic, nu un sistem clinic certificat. Nu introduce date reale ale pacienților înainte de audit de securitate, testare de recuperare/backup și validare clinică.
- Android nu este inclus în acest livrabil; va avea o interfață nativă separată și va reutiliza formatele și regulile comune după stabilizarea Windows.

## Corecții în această revizie
- Rezolvarea importului lipsă `shutil` la importul bibliotecilor.
- Căutare diagnostică a modelului Qwen în căile posibile ale pachetului și în directorul local al aplicației.
- Înregistrarea directoarelor DLL înainte de importul `llama_cpp` în build-ul PyInstaller.
- Importul DLL-urilor native `llama_cpp` în mod explicit la construire.
- Gestionare biblioteci: înlocuire, redenumire și ștergere a fișierelor importate; baza inclusă implicit rămâne protejată.
- Atașamente pentru pacienți (PDF, imagini, TXT, MD), criptate împreună cu seiful; limită de 20 MB per fișier.

Notă: această revizie nu poate confirma singură că DLL-urile și modelul pornesc pe fiecare sistem Windows. Testul real trebuie făcut pe ThinkPad, iar mesajul complet al motorului trebuie păstrat dacă încărcarea eșuează. Atașamentele sunt păstrate criptat, dar funcția rămâne prototip și necesită audit înainte de date medicale reale.
