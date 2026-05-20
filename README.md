# FirmaKit (VB.NET + Python)

Progetto rigenerato da zero per una piattaforma di firma con due flussi:
- FEA: SPID + WebAuthn + certificati effimeri + audit trail.
- QES: redirect e callback verso QTSP (es. Poste Italiane), con integrazione API.

Include ora:
- modulo firma PAdES reale lato backend (pyHanko),
- integrazione QTSP "real-ready" a provider configurabile,
- export pacchetto evidenze audit (JSON/CSV/ZIP).

## Struttura
- `FirmaKit.sln`: soluzione Visual Studio.
- `src/FirmaKit.Desktop`: client desktop WPF in VB.NET (WebView2).
- `backend`: API FastAPI per SPID, FEA, QES e audit.
- `docs/compliance-notes.md`: mappa normativa e limiti legali.

## Requisiti
- .NET 8 SDK (Windows per la GUI WPF)
- Runtime WebView2
- Python 3.11+

## Avvio backend
1. Copia `.env.example` in `.env`:
```bash
cd backend
cp .env.example .env
```
2. Installa dipendenze e avvia:
```bash
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8106
```

## Avvio desktop
Apri `FirmaKit.sln` in Visual Studio su Windows e avvia `FirmaKit.Desktop`.

## Flusso operativo
1. L'utente clicca "Entra con SPID" (webview integrata).
2. Seleziona PDF.
3. Sceglie FEA o QES.
4. FEA: backend genera challenge WebAuthn e registra audit.
5. FEA complete: backend firma il PDF in PAdES e salva artefatto in `ARTIFACTS_DIR`.
6. QES: backend crea transaction request e redirige al QTSP.


## Endpoint nuovi
- `GET http://127.0.0.1:8106/audit/events`
- `GET http://127.0.0.1:8106/audit/export?format=json|csv|zip`
- `GET http://127.0.0.1:8106/signature/qes/result/{transaction_id}`

## Note importanti
- QES pienamente valida richiede QTSP reale, certificati qualificati e HSM qualificato.
- Per chiamata reale QTSP imposta `QTSP_MOCK_MODE=false` e configura URL/field mapping nel `.env`.
- La verifica WebAuthn lato FEA e le policy di conservazione devono essere completate prima della produzione.
