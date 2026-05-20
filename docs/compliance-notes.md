# Note di conformita normativa

## FEA
- Riferimento: Regolamento (UE) 910/2014 art. 26.
- Implementazione nel progetto: autenticazione SPID, challenge WebAuthn, audit trail hash-chaining, certificato effimero.
- Valore legale: valore probatorio rafforzato secondo quadro nazionale applicabile (AgID).

## QES
- Riferimento: Regolamento (UE) 910/2014 art. 24, 25, 27, 42.
- Implementazione nel progetto: redirect verso QTSP e callback finale.
- Vincolo: senza QTSP reale, HSM qualificato e timestamp qualificato, non e possibile qualificare la firma come QES.

## Avvertenza
Questo repository fornisce un framework tecnico. La conformita finale richiede:
- accordo contrattuale con QTSP nella EU Trusted List,
- test legali/compliance,
- policy documentale e conservazione a norma.
