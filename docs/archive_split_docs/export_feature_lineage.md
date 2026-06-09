# Export feature lineage

Tento dokument popisuje, odkud presne pochazeji hodnoty ve Streamlit exportu a jak se pocitaji.

## 1. Vrstvy

```text
raw CSV files
  -> stg_* tables
  -> core_* tables
  -> features_customer_current
  -> ml_customer_churn_scores
  -> mart_customer_marketing
  -> Streamlit export
```

Streamlit export cte tabulku `mart_customer_marketing`.

## 2. Apetee rezervace

### Raw schema varianty

Aktualni pipeline umi vice historickych formatu:

| Raw format | Raw sloupce | Staging mapping |
|---|---|---|
| Apetee aktualni EN | `Restaurant`, `Date`, `Time`, `Guests`, `Status`, `Table`, `Segment`, `ID` | `restaurace`, `datum`, `cas`, `osoby`, `status`, `stoly`, `segment`, `id_zakaznika` |
| Apetee CZ s restauraci | `Datum`, `Osoby`, `Stoly`, `Status`, `Klub`, `Restaurace`, `ID_customer` | `datum/cas`, `osoby`, `stoly`, `status`, `segment`, `restaurace`, `id_zakaznika` |
| Apetee starsi V Zatisi | `Datum a cas`, `Osoby`, `Stoly`, `Stav`, `Klub`, `ID_customer` | `restaurace = V Zatisi`, `datum/cas`, `osoby`, `stoly`, `status`, `segment`, `id_zakaznika` |
| Apetee minimal V Zatisi | `Datum a cas`, `Osoby`, `ID` | `restaurace = V Zatisi`, `datum/cas`, `osoby`, `id_zakaznika` |
| Apetee minimal Mlynec | `Datum a cas`, `Osoby`, `ID klic`, `Jazyk` | `restaurace = Mlynec`, `datum/cas`, `osoby`, `id_zakaznika`, `jazyk` |

### Segment normalizace

V Apetee staging vrstve:

| Raw segment | Staging segment |
|---|---|
| `Ano` | `club_old` |
| `Yes` | `club_old` |
| `Self-checked Member` | `self checked member` |
| ostatni hodnoty | ponechaji se jako text po trimu |

`club_old` znamena historicky format, kde zname jen to, ze zakaznik byl v klubu, ale nezname presnou klubovou uroven.

`self checked member` ponechavame jako vlastni segment. Prozatim se bere jako klubovy zakaznik, ale v datech zustava dohledatelne, ze slo o self-checked member.

### Core mapping

`core_reservations`:

| Core sloupec | Zdroj |
|---|---|
| `customer_id` | `stg_reservations.id_zakaznika` |
| `restaurant_name` | `stg_reservations.restaurace` |
| `reservation_datetime` | `datum + cas` |
| `reservation_date` | `stg_reservations.datum` |
| `reservation_time` | `stg_reservations.cas` |
| `party_size` | `stg_reservations.osoby` |
| `reservation_status` | `stg_reservations.status` |
| `raw_segment` | `stg_reservations.segment` |

### Reservation feature pravidla

`reservation_status` se lowercasuje a vytvari se priznaky:

| Priznak | Pravidlo |
|---|---|
| `is_completed` | status obsahuje `completed`, `zaplaceno`, `confirmed`, `potvrzeno`, `seated` |
| `is_cancelled_or_no_show` | status obsahuje `nedorazil`, `no.show`, `cancel` |
| `is_waitlist` | status obsahuje `cekaci`, `waitlist` |
| `is_analytical_reservation` | neni waitlist a neni cancelled/no-show |

Pozor: prazdny nebo neznamy status se dnes bere jako analyticka rezervace, pokud nespadne do waitlist/cancel/no-show pravidla. Definitivni Apetee status mapping je otevreny bod pro marketing/provoz.

### Exportni rezervacni sloupce

| Export sloupec | Feature sloupec | Vypocet |
|---|---|---|
| `posledni_rezervace` | `last_reservation_date` | max datum analyticke rezervace |
| `dny_od_posledni_rezervace` | `days_since_last_reservation` | `feature_date - last_reservation_date` |
| `pocet_rezervaci` | `reservation_count` | pocet analytickych rezervaci |
| `pocet_rezervacnich_pozadavku` | `reservation_request_count` | pocet vsech Apetee radku |
| `pocet_rezervaci_30d/90d/180d/365d` | stejne | pocet analytickych rezervaci v danem okne |
| `cekaci_listina_rezervace` | `waitlist_reservation_count` | pocet waitlist radku |
| `dokoncene_rezervace` | `completed_reservation_count` | pocet completed/zaplaceno/confirmed/potvrzeno/seated |
| `zrusene_nebo_nedorazil` | `cancelled_or_no_show_reservation_count` | pocet cancel/no-show radku |
| `celkovy_pocet_osob` | `total_party_size` | soucet `party_size` z analytickych rezervaci |
| `prumerna_velikost_skupiny` | `avg_party_size` | prumer `party_size` z analytickych rezervaci |
| `oblibena_restaurace` | `favorite_restaurant` | nejcastejsi restaurace z analytickych rezervaci, fallback POS restaurace |
| `oblibeny_casovy_usek` | `favorite_visit_time` | nejcastejsi casovy usek z Apetee casu, fallback POS lunch/dinner |

## 3. Septim / POS navstevy

### Raw soubory v aktualnim vyvoji

`objednavky.csv` je redundantni.

| Soubor | Obsah | Rozhodnuti |
|---|---|---|
| `data/raw/objednavky.csv` | 2025-01-02 az 2026-04-14 | nepouzivat pro aktualni build, je prekryty druhym souborem |
| `data/raw/objednavky_2.csv` | 2024-01-01 az 2026-03-31, ocisteno o nulove polozky | pouzivat jako hlavni POS zdroj |

Duplikace neni radkova chyba v tom smyslu, ze dve stejne polozky mohou znamenat objednani 2x stejne veci. Problem je zde prekryv souboru v case a obsahu. Pro aktualni dataset se ma pouzit jen `objednavky_2.csv`.

### Raw to staging mapping

| Raw sloupec | Staging sloupec | Poznamka |
|---|---|---|
| `Date` | `datum` | datum POS uctu/polozky |
| `ID_customer` | `id_zakaznika` | zakaznicky klic |
| `RecordNumber` | `ucet` | cislo POS uctu/navstevy |
| `City` | `mesto` | mesto, volitelne |
| `SourceKey` nebo `CenterKey` | `source_key` | klic restaurace |
| `RecipeDescription` | `polozka` | nazev polozky |
| `PriceCategoryKey` | `cenova_kategorie` | cenova kategorie |
| `Segment` nebo `Name` | `segment` | segment zakaznika; neni logicky zavisly na SourceKey/CenterKey |
| `AmountWithVAT` | `utrata` | cena polozky |
| `DinnerLunchKey` | `obed_vecere` | `0 = obed`, `1 = vecere` |
| `Language` | `jazyk` | jazyk |
| `NumberOfCovers` | `number_of_covers` | vyznam neni potvrzeny |

Segment sloupec se vybira takto:

```text
pokud existuje Segment -> pouzij Segment
jinak pokud existuje Name -> pouzij Name
jinak chyba
```

### POS restaurant mapping

| `SourceKey` / `CenterKey` | Restaurace |
|---|---|
| `121` | `V Zatisi` |
| `1211` | `V Zatisi` |
| `123` | `Mlynec` |
| `1231` | `Mlynec` |
| jine | unknown/null |

### POS lunch/dinner mapping

| `DinnerLunchKey` | Feature hodnota |
|---|---|
| `0` | `lunch` |
| `1` | `dinner` |
| jine/null | `unknown` |

### Core POS mapping

`core_orders` je uctova/navstevova uroven.

`order_id`:

```text
hash(id_zakaznika, datum, ucet, source_key)
```

`core_orders.total_amount`:

```text
sum(stg_orders.utrata) for same order_id
```

`core_orders.restaurant_name`:

```text
restaurant_from_source_key(source_key)
```

`core_orders.visit_time_bucket`:

```text
DinnerLunchKey 0/1 -> lunch/dinner
```

`core_order_items` je polozkova uroven.

### POS exportni sloupce

| Export sloupec | Feature sloupec | Vypocet |
|---|---|---|
| `pocet_uctu` | `order_count` | pocet POS uctu/navstev v `core_orders` |
| `pocet_uctu_90d` | `order_count_90d` | pocet POS uctu v poslednich 90 dnech |
| `celkova_utrata` | `total_spend` | soucet `core_orders.total_amount` |
| `prumerna_utrata_na_ucet` | `avg_spend_per_order` | prumer `core_orders.total_amount` |
| `prumerna_utrata_na_osobu` | `avg_spend_per_cover` | `total_spend / total_covers`; otevreny bod, protoze `NumberOfCovers` nemusi znamenat pocet osob |
| `pocet_objednanych_polozek` | `order_item_count` | pocet POS polozek |
| `nejcastejsi_kategorie_polozky` | `top_item_category` | nejcastejsi odvozena kategorie polozky |

`NumberOfCovers` zatim nepovazujeme za potvrzeny pocet osob. `prumerna_utrata_na_osobu` je proto analyticky rizikova metrika a mela by se potvrdit s marketingem/provozem.

## 4. Item category mapping

Kategorie polozek jsou zatim textova pravidla nad `RecipeDescription`.

| Podminka v nazvu polozky | Kategorie |
|---|---|
| obsahuje `brunch` | `brunch` |
| obsahuje `lunch`, `obed`, `oběd` | `lunch` |
| obsahuje `vino`, `víno`, `wine`, `champagne` | `wine` |
| obsahuje `espresso`, `kava`, `káva`, `cappuccino` | `coffee` |
| obsahuje `dezert`, `dessert`, `pannacotta` | `dessert` |
| obsahuje `voda`, `purezza`, `perliv`, `neperliv` | `water` |
| obsahuje `degust`, `tasting` | `tasting` |
| jinak | `other` |

## 5. Customer master segment

`core_customers` se sklada z udalosti ze:

- Apetee rezervaci
- Septim POS

Mailkit se do zakaznickeho masteru nepouziva. Slouzi pouze jako referencni/enrichment zdroj pro emailove metriky u zakazniku, kteri uz existuji z Apetee nebo Septim/POS.

`first_seen_at` a `last_seen_at`:

```text
min/max datum napric Apetee rezervacemi a Septim/POS navstevami
```

Vyber segmentu:

1. Pokud ma zakaznik nejaky klubovy segment, vybere se klubovy segment z nejaktualnejsiho zaznamu.
2. Pokud klubovy segment nema, ale ma `private` nebo `local`, vybere se nejcastejsi private/local segment.
3. Jinak se vybere nejcastejsi neprázdny segment.

Klasifikace:

| Segment obsahuje / je | `is_club_member` | `club_segment` | `customer_segment_type` | `is_local_prospect` |
|---|---:|---|---|---:|
| prazdny | false | null | `unknown` | false |
| obsahuje `private` | false | null | `private` | true |
| obsahuje `local` | false | null | `local` | true |
| `club_old` | true | `club_old` | `club` | false |
| `self checked member` | true | `self checked member` | `club` | false |
| obsahuje `membership`, `elite`, `lover`, `gold`, `green` | true | puvodni segment | `club` | false |
| ostatni zname | false | null | `other_known` | false |

## 6. Mailkit

### Mailkit sends

| Raw/staging | Core | Feature/export |
|---|---|---|
| `id_zakaznika` | `customer_id` | customer join |
| `message_date` | `message_date` | `posledni_email` |
| `campaign_id` | `campaign_id` | `pocet_emailu`, `pocet_kampani` |

Features:

| Export sloupec | Vypocet |
|---|---|
| `pocet_emailu` | pocet send radku |
| `pocet_kampani` | pocet unikatnich kampani |
| `posledni_email` | max `message_date` |

### Mailkit responses

| Event type | Jak se pouziva |
|---|---|
| `read` | pocita se do `pocet_email_read` |
| `preview` | pocita se do `pocet_email_read` |
| `click` | pocita se do `pocet_email_click` |
| `botread` | zustava v raw/core response count, ale nepocita se jako lidsky read |
| `botclick` | zustava v raw/core response count, ale nepocita se jako lidsky click |
| obsahuje `unsubscribe` | pocita se do unsubscribe |
| `spam_report` | pocita se do spam report |

Features:

| Export sloupec | Vypocet |
|---|---|
| `pocet_email_reakci` | pocet vsech response eventu, vcetne bot eventu |
| `pocet_email_read` | pocet `read` + `preview` |
| `pocet_email_click` | pocet `click` |
| `pocet_email_unsubscribe` | pocet eventu obsahujicich `unsubscribe` |
| `pocet_email_spam_report` | pocet `spam_report` |
| `posledni_email_reakce` | max `event_date` |

### Mailkit bounces

| Export sloupec | Vypocet |
|---|---|
| `pocet_bounce` | pocet bounce radku |
| `email_bounce_rate` | `pocet_bounce / pocet_emailu` |

### Email rates

| Export sloupec | Vypocet |
|---|---|
| `email_response_rate` | `pocet_email_reakci / pocet_emailu`, max 1 |
| `email_click_rate` | `pocet_email_click / pocet_emailu`, max 1 |
| `email_bounce_rate` | `pocet_bounce / pocet_emailu`, max 1 |

### Email suppression

| Podminka | `email_suppression_reason` | `email_marketing_allowed` |
|---|---|---:|
| spam report > 0 | `spam_report` | false |
| unsubscribe > 0 | `unsubscribe` | false |
| bounce > 0 | `bounce` | false |
| jinak | `allowed` | true |

Priorita je v tomto poradi: spam report, unsubscribe, bounce, allowed.

## 7. ML scoring

`score_customers_from_features.py` bere `features_customer_current`, transformuje ji do legacy vstupu pro existujici modely a rozdeli zakazniky:

| Podminka | Model |
|---|---|
| `is_club_member = True` | `churn_model_club_random_forest.joblib` |
| jinak | `churn_model_nonclub_random_forest.joblib` |

Vystupy:

| Export sloupec | Vypocet |
|---|---|
| `pravdepodobnost_navratu` | `predict_proba(...)[1]` |
| `churn_risk` | `1 - pravdepodobnost_navratu` |
| `churn_segment` | cut podle `churn_risk`: nizke/stredni/vysoke |
| `model_pouzity` | `club` nebo `nonclub` |

## 8. Campaign rules

`kampanovy_segment`:

| Pravidlo | Segment |
|---|---|
| brunch share >= 25 % nebo top category brunch | `brunch` |
| lunch share >= 25 % nebo top category lunch | `lunch` |
| wine share >= 20 % nebo top category wine | `vino` |
| coffee+dessert share >= 30 % nebo top category coffee/dessert | `kava_dezert` |
| nonclub a `reservation_count <= 1` | `neklubovy_jednorazovy` |
| favorite time obed | `obed` |
| favorite time vecere | `vecere` |
| favorite time odpoledne | `odpoledni_navsteva` |
| fallback | `obecna_reaktivace` |

`priorita_kontaktu`:

| Pravidlo | Priorita |
|---|---|
| vysoke riziko + club + utrata > 30000 | velmi vysoka |
| vysoke riziko + club | vysoka |
| vysoke riziko + rezervace >= 2 | vysoka |
| vysoke riziko + posledni rezervace <= 365 dni | stredni |
| vysoke riziko | nizsi |
| stredni riziko | nizsi |
| jinak | nizka |

## 9. Otevrene body

- Potvrdit Apetee status mapping: ktere statusy jsou skutecne platna rezervace.
- Potvrdit, jestli Apetee pri stornu vytvari novy radek, nebo meni existujici zaznam.
- `NumberOfCovers` nepouzivat bez potvrzeni jako pocet osob.
- Rozhodnout, jestli `prumerna_utrata_na_osobu` ma zustat v UI/exportu.
- Potvrdit, jestli `DinnerLunchKey 0/1` opravdu vzdy znamena obed/vecere.
- Udrzovat `objednavky_2.csv` jako aktualni historicky POS zdroj a `objednavky.csv` nepouzivat pro aktualni build.
