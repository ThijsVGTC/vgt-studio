# VGT Studio · Voorbeeldzinnen

Testbranch `feature/voorbeeldzinnen-react`. Vertrekt van main a8e3e60 en bevat ook de lokale voorbereiding 92c23ef. Geen productie-installatie of push uitgevoerd.

## Branch importeren op de Mac

Pak het zipbestand uit. Start Terminal in de uitgepakte map en voer uit

```sh
bundle="$PWD/voorbeeldzinnen.bundle"
cd ~/vgt_studio_current
git bundle verify "$bundle"
git fetch "$bundle" refs/heads/feature/voorbeeldzinnen-react:refs/heads/feature/voorbeeldzinnen-react
git worktree add ../vgt-voorbeeldzinnen-test feature/voorbeeldzinnen-react
cd ../vgt-voorbeeldzinnen-test
mkdir -p data
source ../vgt_studio_current/.venv/bin/activate
python manage.py check
python manage.py test recordings.test_paired
```

De nieuwe werkmap heeft een eigen database nodig. Gebruik voor handmatige tests een kopie van de Studio-database in data/db.sqlite3 en een aparte kopie van Signbank. Controleer de Google-loginconfiguratie van de testomgeving. De React-build is inbegrepen. Voor een nieuwe build gebruik je binnen frontend `npm ci && npm run build`. Een nieuwe build overschrijft de gegenereerde JS inclusief de commentaarversie van de oude bundle.

## Handmatig testen

Gebruik enkel testgegevens. Goedkeuren schrijft werkelijk naar de ingestelde Signbank, ook als publiceren uit staat. De standaard Docker-configuratie verwijst naar servermappen. Gebruik die niet ongewijzigd voor een test. Lokaal moet ffmpeg op het pad staan. De Dockerfile installeert dit al.

Zet een kopie van de Signbank-database in data/signbank-test.db. Kopieer voor vervanging ook de bestaande vbzvideo-map naar data/vbzvideo. Controleer dat de kopieën geen symlinks naar productie bevatten.

```sh
export SIGNBANK_DB_PATH="$PWD/data/signbank-test.db"
export SIGNBANK_EXAMPLESENTENCEVIDEO_ROOT="$PWD/data/vbzvideo"
export SIGNBANK_EXAMPLESENTENCE_ARCHIVE_ROOT="$PWD/data/vbz-archief"
python manage.py migrate
python manage.py runserver 127.0.0.1:8000
```

1. Log in met een toegelaten bewerker met actieve Signbank-koppeling. Open /signbank/voorbeeldzinnen/ en zoek een gloss of ID. Bekijk de paren en plan een nieuwe zin met vertaling.
2. Open Opnames → Voorbeeldzinnen. Kies Opnemen, gebruik de camera of kies een videobestand. Bekijk de opname en dien ze in.
3. Keur af met een reden. Controleer de opmerking in Opnames. Neem opnieuw op en keur goed. Nieuwe paren starten ongepubliceerd. Bij vervanging is de bestaande publicatiestatus vooraf ingevuld en aanpasbaar.
4. Controleer in de testdatabase de rollen vbzvideo en vbzvertaling met hetzelfde count-nummer. Controleer ook een heropname van een bestaand paar. Een verouderde versie mag niet overschrijven.
5. Bij ‘Opslag controleren’ moet een beheerder eerst de Signbank-gegevens vergelijken met de opname. Er is geen automatische herhaling bij een onbekende schrijfuitkomst.

De URL voor afgewerkte video's komt uit de voorlopige instellingen en verwijst naar de Signbank-site. Lokaal aangemaakte video's zijn daar niet beschikbaar. De preview vóór goedkeuring wordt door Studio geleverd. Controleer de mediapaden en de rechten vóór ingebruikname.

## Waar en wat

| Bestand | Wijziging |
|---|---|
| frontend/paired-workspace.jsx | React-lijst, zoeken, tabs, opnamedialoog, bestaande camera, upload, afkeuren, goedkeuren en feedback. |
| frontend/studio-header.jsx | Drie menulinks en één React-portal. |
| recordings/templates/recordings/base.html en paired.html | Routes en koppelpunt voor React, cacheversie bijgewerkt. |
| recordings/static/recordings/js/studio-header.js | Gebouwde frontend inclusief oude versie in commentaar. |
| recordings/urls.py | Nieuwe routes. Rechtstreeks toevoegen geblokkeerd om controle te behouden. |
| recordings/models.py en migrations/0014_paired_recording.py | PairedRecording voor planning, versie, aanvrager, beoordelaar, reden en status. |
| recordings/paired_views.py | PairedWorkflow, afgeschermde videobestanden en overdracht naar Signbank na goedkeuring. |
| recordings/test_paired.py | Zes geïsoleerde tests met echte SQLite-paaropslag. Video-omzetting, identiteit en nasynchronisatie zijn gesimuleerd. |
| recordings/services/etymology_video_storage.py | Eerdere code in commentaar bewaard bij de gedeelde opslag uit de voorlopige commit. |

De voorbereiding van 10 december omvat ook recordings/example_sentence_forms.py, example_sentence_pair_views.py, services/example_sentence_video_storage.py, signbank_example_sentence_pairs.py, paired_content_types.py, paired_content_pairs.py, paired_video_storage.py en studio/settings.py. Formulier, rollen, opslag en archiefpaden blijven actief. De drie overbodige modules example_sentence_pair_views.py, example_sentence_video_storage.py en signbank_example_sentence_pairs.py zijn volledig bewaard als commentaar. De nieuwe werkstroom gebruikt de gedeelde get_pairs en save_pair. De oorspronkelijke directe schrijffunctie blijft bewaard en is niet aan een actieve route gekoppeld.

Voor een volgend type zoals betekenis zijn een typeconfiguratie, formulier, routes, labels en een eigen workflow-instantie nodig. De bestaande etymologiewerkstroom behoudt haar eigen schermen. Bulk-upload en opnamereeksen voor voorbeeldzinnen zijn niet inbegrepen.

## Naar GitHub

Na import vanuit de nieuwe werkmap, met schrijfrechten op de repository

```sh
git push -u origin feature/voorbeeldzinnen-react
```


## Optimalisaties

- frontend/etymology-camera.jsx exporteert RecordingCamera met een instelbare bestandsnaam. De bestaande export blijft beschikbaar voor de twee oude formulieren.
- recordings/paired_views.py beperkt de zoekopdracht tot ID en gloss en vermijdt opnieuw ophalen na het reserveren van een opname. Beide detailroutes gebruiken dezelfde functie. De voorlopige POST-route geeft HTTP 409 om rechtstreeks schrijven buiten de videocontrole te voorkomen.
- recordings/services/paired_content_pairs.py bewaart de ongebruikte functie delete_pair in commentaar. De functies voor etymologie met actieve aanroepers blijven behouden.
- De controle op ongebruikte code is beperkt tot de aangepaste werkstroom en de betrokken etymologiemodules. Dynamisch aangeroepen Django-code elders in Studio is ongemoeid gelaten.
- De map wijzigingen bevat leesbare bestanden. Alleen de toevoegingen in studio/settings.py staan als patch om de bestaande toegangsgegevens buiten deze map te houden. De Git-bundle bevat de volledige wijzigingen.
