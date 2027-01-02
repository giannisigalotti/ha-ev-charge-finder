# EV Charge Finder

🇬🇧 *[Read in English](README.md)*

Le colonnine per la tua auto elettrica in Home Assistant: intorno all'auto, o lungo la strada
verso la destinazione, con quelle raggiungibili con la carica attuale. Per qualsiasi marca.
Senza registrarsi e senza chiavi.

**Questa prima versione copre solo l'Italia.**

| Qui vicino | In viaggio |
|:--:|:--:|
| ![Mappa ed elenco delle colonnine intorno a due auto](docs/images/nearby.jpg) | ![Colonnine lungo un viaggio da Milano a Bologna](docs/images/trip.jpg) |

*Auto inventate. Mappa © OpenStreetMap contributors.*

## Che cosa non sa

- **Libera o occupata**: nessuna fonte aperta lo dice per l'Italia, quindi non viene mai indicato.
- **Il prezzo esatto**: i prezzi sono i listini pubblici a consumo di alcune reti, letti il
  29 dicembre 2026, e sono sempre indicati come stime. La tua app o il tuo contratto possono
  essere diversi. Dove manca il listino il prezzo è *ignoto*.
- **Tutte le colonnine**: i dati arrivano da volontari. Alcune mancano, altre non esistono più e
  per molte non si conosce la rete o la potenza. Controlla prima di contare su una sola.

Non pianifica le soste: ne stima solo il numero minimo.

## Requisiti

- Home Assistant 2026.10 o successivo.
- Un'auto già presente in Home Assistant, con qualsiasi integrazione, che dia **livello di
  carica** e **posizione** (un tracker o una persona). Autonomia e destinazione sono facoltative.

## Installazione

[![Apri questo repository nel tuo Home Assistant.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=giannisigalotti&repository=ha-ev-charge-finder&category=integration)

Il pulsante aggiunge questo repository ad HACS come personalizzato. Installa **EV Charge Finder**
e riavvia Home Assistant.

**A mano:** copia `custom_components/ev_charge_finder` nella tua cartella `custom_components` e
riavvia.

## Configurazione

1. *Impostazioni → Dispositivi e servizi → Aggiungi integrazione → EV Charge Finder*. Le Tesla di
   Tesla Fleet, Teslemetry o Tessie vengono proposte; per le altre auto scegli le entità. Una voce
   per ogni auto.
2. Ricarica la pagina, poi *Impostazioni → Dashboard → Aggiungi dashboard → EV Charge Finder*.

Raggio, potenza minima, prese, reti da escludere, carica da conservare all'arrivo, percorso e
simboli sono nelle opzioni di ogni auto.

## Le schede

La dashboard le contiene entrambe; puoi anche usarle da sole.

```yaml
type: custom:ev-charge-finder-nearby-card   # oppure custom:ev-charge-finder-trip-card
car: <id della voce>                        # facoltativo: senza, l'auto si sceglie nella scheda
```

- **Più auto** sono tutte sulla mappa; toccane una per sceglierla.
- **In viaggio** usa la destinazione impostata nell'auto. Se manca, cerca un luogo per nome o tocca
  la mappa. Le tue zone sono sempre suggerite; per gli altri luoghi serve la ricerca online, nelle opzioni.
- **Segui l'auto** la tiene al centro della mappa e la muove appena cambia la sua posizione in Home
  Assistant. Trascina la mappa per smettere.
  Il pulsante con la bussola gira la mappa nella direzione dell'auto.
- **L'elenco** può essere intero, una colonna stretta o nascosto, con il pulsante sulla mappa. Quello
  sotto cambia lo sfondo. Ogni browser ricorda la sua scelta.
- **La carica all'arrivo** si calcola su quanto l'auto ha consumato negli ultimi chilometri, quando è
  diverso da quello che dichiara. Non conosce salite, vento né velocità dei prossimi: tieni un margine.
- **Un'auto che dorme** conserva l'ultima posizione e carica fino a 7 giorni, con l'ora.
- **Simboli**: ogni rete può avere un'icona, o una tua immagine dalla cartella `www`. Anche ogni auto.
- **Apri nelle mappe** passa la colonnina all'app di mappe del telefono.

## Entità e azione

Per ogni auto: colonnina adatta più vicina, colonnine raggiungibili, carica all'arrivo, carica
sufficiente. Le ultime due richiedono una destinazione dall'auto o dall'entità scelta.

`ev_charge_finder.find_stations` restituisce le colonnine a script e automazioni:

```yaml
action: ev_charge_finder.find_stations
data:
  config_entry_id: <id della voce>
  min_power: 50
  reachable_only: true
  limit: 5
response_variable: trovate
```

## Da dove arrivano i dati

I file di tutta l'Italia vengono preparati ogni settimana in
[ev-charge-finder-data](https://github.com/giannisigalotti/ev-charge-finder-data). Home Assistant li
scarica al primo avvio, controlla ogni 12 ore e li riscarica quando hanno più di 7 giorni. Le ricerche
si fanno sulla tua copia: se lo scaricamento non riesce, restano in uso gli ultimi file validi.

### Che cosa esce da Home Assistant

| Verso | Che cosa | Quando |
|:--|:--|:--|
| GitHub | la richiesta dei file del Paese | circa una volta a settimana |
| Sfondo della mappa, tramite Home Assistant | la zona sullo schermo | con una mappa aperta |
| Servizio di percorso (OSRM) | partenza e arrivo, arrotondati a circa 100 m | solo se scegli la strada vera |
| Servizio di ricerca (Photon) | il testo che scrivi e la zona dell'auto, arrotondata a circa 10 km | solo se lo attivi, mentre scrivi una destinazione |
| Servizio di indirizzi (Nominatim) | la posizione di una colonnina senza indirizzo | solo se lo attivi, quando la apri |

I server pubblici di percorso, ricerca e indirizzi non danno garanzie e sono per un uso personale leggero.
Nelle opzioni puoi scrivere l'indirizzo di un tuo server.

## Licenza

[MIT](LICENSE) per il codice. I dati conservano le loro licenze e non fanno parte di questo
repository: © contributori di [OpenStreetMap](https://www.openstreetmap.org/copyright), ODbL, e
contributori di [Open Charge Map](https://openchargemap.org), CC BY 4.0. I nomi di reti e auto sono
marchi dei rispettivi proprietari; il progetto non è affiliato a nessuno di loro.
