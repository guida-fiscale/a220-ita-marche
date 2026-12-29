# Marche degli A220 di ITA Airways

Per ogni giorno, i voli degli A220 di ITA Airways visti dai ricevitori ADS-B: numero di volo, marche
e primo e ultimo segnale in volo (`su` e `giu`: secondi Unix UTC, latitudine, longitudine, quota in piedi).
Non sono orari di blocco: a terra gli aerei quasi non si vedono.

- `giorni/AAAA-MM-GG.json`: i voli del giorno (UTC)
- `indice.json`: giorni disponibili e numero di voli
- `correzioni.json`: aerei reimmatricolati che l'archivio chiama ancora con il nome vecchio

Si aggiorna da solo ogni giorno (Actions > Marche A220). Da lì si può anche avviare a mano per giorni precisi.
I dati possono essere incompleti: dove manca copertura, un volo può non comparire.

## Fonte e licenza

Dati ricavati dall'archivio pubblico di [adsb.lol](https://www.adsb.lol/docs/open-data/historical/),
distribuiti con la stessa licenza [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
Progetto personale, non collegato a ITA Airways.
