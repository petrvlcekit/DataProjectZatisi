# Otevrene body pro marketing a datove zdroje

Tento dokument slouzi jako agenda pro jedno pracovni setkani s marketingem, provozem a lidmi, kteri znají zdrojove systemy Apetee, Septim a Mailkit. Cilem je potvrdit business pravidla, aby aplikace nebyla jen technicke demo, ale spolehlivy analyticky nastroj pro zakaznickou praci.

## 1. Hlavni rozhodnuti

| Oblast | Co je potreba rozhodnout | Proc je to dulezite | Aktualni stav v appce |
|---|---|---|---|
| Apetee statusy | Ktere statusy znamenaji platnou/prijatou rezervaci | Ovlivnuje pocet rezervaci, recency, churn a segmentaci | Cekaci listina se uz nepocita do hlavniho poctu rezervaci; presna mapa statusu jeste neni potvrzena |
| Storna rezervaci | Jestli storno prepise existujici zaznam, nebo vytvori novy radek se stejnymi hodnotami a statusem zruseno | Bez toho nejde spolehlive deduplikovat a urcit finalni stav rezervace | Otevreny bod |
| Cizinci / lokalni zakaznici | Jak presne poznat zakaznika, ktereho chceme do analytiky zahrnout | Appka ma primarne resit lokalni a potencialne opakovatelne zakazniky | Ve vyvojovych datech uz bylo filtrovano rucne |
| Septim segmenty | Ktere segmenty zahrnout, vyloucit nebo sledovat zvlast | Segment rozhoduje o klubovosti, korporatu, voucherech a relevantnosti pro marketing | Aktualne se segmenty nacitaji, ale business pravidla nejsou finalne potvrzena |
| Mailkit souhlasy | Co presne znamena unsubscribe, spam, bounce a pripadne znovuprihlaseni | Marketing nesmi omylem oslovovat zakazniky, kteri maily nechteji nebo je nelze dorucit | Mart ma `email_marketing_allowed` a `email_suppression_reason` |
| ML model | Kdy pretrenovat model na nove ciste vrstve | Soucasne skore je adapter nad existujicim demo modelem | Pretrenovani je odlozene |

## 2. Apetee - rezervacni system

### Potrebna pravidla

- Potvrdit seznam statusu a jejich vyznam.
- Rozdelit statusy minimalne na:
  - prijata / platna rezervace,
  - cekaci listina,
  - zruseno,
  - no-show nebo nedorazil,
  - jine / nejasne.
- Potvrdit, jestli se zruseni rezervace projevi jako novy radek, nebo zmena existujiciho zaznamu.
- Potvrdit, jestli existuje stabilni ID rezervace nebo timestamp posledni zmeny.
- Potvrdit pravidlo pro vyrazeni cizincu, pokud v produkcnich datech budou emaily, telefony, jmena a dalsi osobni udaje.
- Potvrdit limit pro velke skupiny. Navrh: rezervace s 20 a vice hosty analyzovat zvlast nebo je vynechat z churn/marketing modelu.

### Dopad na aplikaci

Apetee tvori hlavni rezervacni historii zakaznika. Z teto vrstvy se pocita pocet rezervaci, posledni rezervace, dny od posledni rezervace, oblibena restaurace a cast zakaznickych segmentu. Chybne statusy by primo zkreslily churn risk.

## 3. Septim - pokladni system

### Potrebna pravidla

- V UI a dokumentaci mluvit o pokladnich datech jako o navstevach, uctech nebo POS navstevach. Technicky nazev `orders` muze zatim zustat v kodu.
- Potvrdit mapovani restauraci:
  - `121` / `1211` = V Zatisi,
  - `123` / `1231` = Mlynec.
- Potvrdit mapovani `DinnerLunchKey`:
  - predpoklad: `0` = obed,
  - predpoklad: `1` = vecere.
- Projit hodnoty `Name` / `Segment` s marketingem a rozhodnout:
  - klubove segmenty,
  - private/local segmenty,
  - korporatni segmenty,
  - voucher/akce,
  - segmenty mimo cilovou marketingovou analytiku.
- Potvrdit pravidlo pro polozky s nulovou cenou. Navrh: polozky s `AmountWithVAT = 0` nezapocitavat do utraty, ale idealne si ponechat audit, kolik jich bylo.
- Potvrdit limit pro velke navstevy. Navrh: navstevy s 20 a vice hosty vynechat z personalizovane zakaznicke analytiky nebo oznacit jako group/corporate.

### Dopad na aplikaci

Septim dava realne navstevy a utratu. Je dulezity pro hodnotu zakaznika, oblibene typy objednavek, obed/vecere chovani a segmentaci podle konzumace. Nejde ho automaticky povazovat za rezervaci, protoze zakaznik muze prijit i bez rezervace.

## 4. Mailkit - emailovy system

### Potrebna pravidla

- `botread` a `botclick` nebrat jako lidsky engagement.
- Lidsky engagement pocitat hlavne z realnych `read`, `preview` a `click` udalosti.
- `unsubscribe`, `timeout-unsubscribe`, `spam_report` a bounce udalosti pouzit jako signal pro omezeni kontaktovani.
- Potvrdit, jestli Mailkit export obsahuje udalost znovuprihlaseni nebo aktualni stav souhlasu.
- Potvrdit, jestli bounce znamena docasny problem, nebo trvale nedorucitelny kontakt.
- Potvrdit, jak bude v produkci probihat propojeni Mailkit zaznamu na `customer_id`.

### Aktualni aplikacni logika

V marketing martu jsou pripraveny sloupce:

- `email_marketing_allowed` - boolean, jestli je zakaznika mozne oslovit emailem podle dostupnych signalu.
- `email_suppression_reason` - duvod omezeni: `allowed`, `unsubscribe`, `spam_report`, nebo `bounce`.

Toto zatim neni pravni consent management. Je to analyticky bezpecnostni priznak nad daty, ktera mame.

## 5. UX a workflow

### Co uz je v aplikaci

- Streamlit ma oddelenou analytickou cast a import dat.
- Import kontroluje typ souboru, zakladni validitu, duplicitu souboru a prekryv casoveho obdobi.
- Po importu se prepocita databaze, features, scoring a marketing mart.

### Co jeste zlepsit

- Importni obrazovku udelat vic jako pruvodce: vybrat soubory, zkontrolovat, potvrdit, zobrazit report.
- Dodat srozumitelny report po importu:
  - kolik radku prislo,
  - kolik radku bylo vyrazeno,
  - proc byly vyrazeny,
  - jake obdobi batch pokryva,
  - jestli byly duplicity nebo prekryv.
- V analytice jasne oddelit:
  - churn explorer,
  - segmentaci,
  - email kontaktovatelnost,
  - customer 360,
  - export kampane.
- Vysvetlit uzivateli rozdil mezi rezervacemi z Apetee a POS navstevami ze Septimu.

## 6. ML a scoring

Soucasne scoringove vystupy jsou napojene na existujici demo model a feature layer. Pro dalsi fazi je potreba:

- vycistit a stabilizovat pravidla stage/core vrstvy,
- potvrdit business definici churnu,
- vybrat trenovaci okno a target,
- pretrenovat model na nove feature tabulce,
- doplnit vysvetlitelnost skore pro marketing,
- oddelit modelove skore od business priority kontaktu.

## 7. Navrh prubehu schuzky

1. Projit Apetee statusy a storna.
2. Projit Septim segmenty a mapovani restauraci/casu.
3. Projit Mailkit suppression pravidla.
4. Potvrdit pravidla vyrazeni radku z analytiky.
5. Potvrdit, co ma marketing videt v hlavnim dashboardu a exportu.
6. Sepsat finalni rozhodnuti do datovych kontraktu a nasledne je propsat do pipeline.
