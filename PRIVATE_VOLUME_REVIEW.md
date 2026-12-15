# Privécontrole van Vuurland Vol. 1–4

Dit is een lokaal hulpmiddel, geen Spotify-integratie. Het gebruikt de bestaande
smaakregels uit de repository, inclusief de nieuwe uitsluitingen. Het beoordeelt
alle CSV-regels, maar is geen menselijke of AI-beoordeling van muziek.

## Gebruik op Mac

1. Download de GitHub-repository als ZIP en pak deze uit.
2. Zorg dat je vier CSV-bestanden hebt die je rechtmatig lokaal mag gebruiken,
   in de volgorde Vol. 1, 2, 3, 4. Bewaar ze **buiten** de uitgepakte repository.
   Elke CSV heeft een kolom voor artiest en een voor titel (bijv. Artist, Title).
   Gebruik geen exportdienst die toegang vraagt tot je Spotify-wachtwoord.
3. Open Terminal en ga naar de uitgepakte map (typ `cd ` en sleep de map in Terminal).
4. Typ dit commando, met de echte paden naar je bestanden:

```bash
python3 scripts/private_volume_review.py ~/Downloads/vol1.csv ~/Downloads/vol2.csv ~/Downloads/vol3.csv ~/Downloads/vol4.csv --out ~/Documents/Vuurland-controle
```

De uitvoermap moet nieuw zijn. Er zijn geen externe Python-pakketten nodig.

## Resultaten

- summary.json: aantallen per volume en gezamenlijk.
- vol1_review.csv t/m vol4_review.csv: kandidaten volgens bestaande uitsluitingen.
- vol1_all.csv t/m vol4_all.csv: alle nummers in oorspronkelijke volgorde, met
  status en reden. 'Niet gemarkeerd' betekent **niet** automatisch geschikt.
- 'Onvolledig': ontbrekende artiest of titel.

Open de rapporten lokaal in Numbers of Excel. Verwijder kandidaten alleen in
Spotify zelf nadat je ze hebt nagekeken. Het script wijzigt geen playlist,
bestaande CSV, GitHub-state, wachtrij, duplicatenhistorie of API-budget.
De rapporten en invoerbestanden mogen niet geüpload of gecommit worden.

De eerdere Spotify-compliancebeperkingen blijven van kracht.
