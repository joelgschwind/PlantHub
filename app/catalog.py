"""Built-in knowledge in German: categories, common species and tips.

All numbers are starting points from common practice. Every value can be changed in the app.
Light scale, as on plant labels: 1 schattig, 2 halbschattig, 3 hell, 4 sonnig.
Months are written for the northern hemisphere and shifted for homes in the south.
"""
import csv
from pathlib import Path


def _cat(key, name, icon, examples, rule, ws, ww, lmin, lmax, tmin, feed, fdays, fmonths,
         rdays, rmonths, pmonths, note):
    return dict(key=key, name=name, icon=icon, examples=examples, rule=rule, water_summer=ws,
                water_winter=ww, light_min=lmin, light_max=lmax, min_temp=tmin, feed_text=feed,
                feed_days=fdays, feed_months=fmonths, repot_days=rdays, repot_months=rmonths,
                prune_months=pmonths, care_note=note)


MAR_SEP, APR_AUG, APR_SEP = "3,4,5,6,7,8,9", "4,5,6,7,8", "4,5,6,7,8,9"
SPRING = "2,3,4,5"

CATEGORIES = [
    _cat("tropisch", "Tropische Blattpflanzen", "🌿", "Monstera, Efeutute, Philodendron",
         "Giessen, wenn die obersten 2–3 cm trocken sind", 7, 13, 2, 3, 15,
         "Grünpflanzendünger, halbe Dosis", 30, MAR_SEP, 730, SPRING, "3,4,5",
         "Hell, aber ohne Mittagssonne."),
    _cat("feucht", "Feuchtigkeitsliebende", "🍃", "Calathea, Farn, Einblatt",
         "Giessen, wenn die Oberfläche gerade antrocknet", 4, 7, 2, 2, 16,
         "Grünpflanzendünger, halbe Dosis", 30, MAR_SEP, 730, SPRING, "",
         "Kalkarmes Wasser und hohe Luftfeuchtigkeit tun gut."),
    _cat("baum", "Zimmerbäume", "🌳", "Gummibaum, Ficus, Drachenbaum",
         "Giessen, wenn zwei Drittel der Erde trocken sind", 10, 18, 2, 3, 15,
         "Grünpflanzendünger, halbe Dosis", 30, MAR_SEP, 1095, SPRING, "3,4,5",
         "Mag keinen häufigen Platzwechsel."),
    _cat("robust", "Sehr Robuste", "🪴", "Bogenhanf, Glücksfeder (ZZ)",
         "Giessen, wenn die Erde ganz durchgetrocknet ist", 16, 35, 1, 3, 13,
         "Grünpflanzendünger, halbe Dosis", 60, APR_SEP, 1095, SPRING, "",
         "Zu viel Wasser ist fast die einzige Gefahr."),
    _cat("sukkulent", "Sukkulenten", "🪷", "Echeveria, Aloe, Geldbaum",
         "Giessen, wenn die Erde ganz trocken ist", 14, 30, 3, 4, 8,
         "Kakteendünger", 30, APR_AUG, 1095, SPRING, "",
         "So hell wie möglich, durchlässige Erde."),
    _cat("kaktus", "Kakteen", "🌵", "Wüstenkakteen",
         "Giessen, wenn die Erde ganz trocken ist", 18, 60, 3, 4, 8,
         "Kakteendünger", 30, APR_AUG, 1095, SPRING, "",
         "Kühle, fast trockene Winterruhe bei 8–12 °C fördert Blüten."),
    _cat("orchidee", "Orchideen", "🦋", "Phalaenopsis",
         "Tauchen, wenn die Wurzeln silbrig werden, dann gut abtropfen lassen", 7, 10, 2, 3, 16,
         "Orchideendünger", 18, "", 730, SPRING, "",
         "Nie im Wasser stehen lassen, kein Wasser ins Herz. Im Winter halbe Düngerdosis."),
    _cat("bluehend", "Blühende Zimmerpflanzen", "🌺", "Anthurie, Usambaraveilchen, Begonie",
         "Giessen, wenn die obersten 2 cm trocken sind", 6, 10, 2, 3, 16,
         "Blühpflanzendünger", 14, MAR_SEP, 730, SPRING, "",
         "Verblühtes regelmässig entfernen."),
    _cat("winter", "Winterblüher", "❄️", "Alpenveilchen, Weihnachtskaktus",
         "Giessen, wenn die obersten 2 cm trocken sind", 12, 6, 2, 3, 10,
         "Blühpflanzendünger", 18, "10,11,12,1,2,3", 730, "4,5,6", "",
         "Wächst im Winter, ruht im Sommer. Hell und kühl stellen."),
    _cat("mediterran", "Mediterrane Kübelpflanzen", "🍋", "Olive, Zitrone, Oleander",
         "Giessen, wenn die obersten 3 cm trocken sind", 3, 14, 3, 4, 5,
         "Zitrus- oder Kübelpflanzendünger", 10, APR_AUG, 1095, SPRING, "2,3",
         "Winterquartier hell und kühl bei 5–10 °C, dann kaum giessen."),
    _cat("kraeuter", "Küchenkräuter", "🌱", "Basilikum, Petersilie, Minze, Schnittlauch",
         "Giessen, wenn die Oberfläche antrocknet", 2, 4, 3, 4, 10,
         "Bio-Kräuterdünger", 24, APR_SEP, 365, "3,4,5", "",
         "Regelmässig ernten hält sie buschig."),
    _cat("balkon", "Balkonblumen", "🌸", "Geranie, Petunie",
         "Giessen, wenn die Oberfläche antrocknet", 1, None, 3, 4, 3,
         "Balkonblumendünger", 7, "5,6,7,8,9", None, "", "",
         "Saisonpflanzen: im Winter macht der Hub Pause."),
    _cat("winterhart", "Winterharte Kübel", "🌲", "Buchs, Lavendel, kleine Sträucher",
         "Giessen, wenn die obersten 3 cm trocken sind", 3, 21, 2, 4, -15,
         "Langzeitdünger", 365, "3,4", 1095, "3,4", "3,4,8",
         "Auch im Winter an frostfreien Tagen etwas giessen."),
    _cat("fleisch", "Fleischfressende", "🪰", "Venusfliegenfalle, Sonnentau",
         "Nie austrocknen lassen, nur Regenwasser oder destilliertes Wasser", 2, 5, 3, 4, 3,
         "", None, "", 730, "2,3", "",
         "Nie düngen. Die Venusfliegenfalle braucht eine kühle Winterruhe."),
]

# first: days until the first round, so that a new hub does not start with four extra jobs.
HOUSE_TASKS = [
    dict(kind="schaedlinge", title="Schädlings-Check: Blattunterseiten und Blattachseln ansehen",
         interval_days=14, months="", first=4),
    dict(kind="blaetter", title="Blätter abstauben: hilft Zimmerpflanzen, mehr Licht aufzunehmen",
         interval_days=45, months="", first=12),
    dict(kind="fotorunde", title="Fotorunde: jede Pflanze einmal fotografieren",
         interval_days=30, months="", first=30),
    dict(kind="spuelen", title="Erde durchspülen: nur wo viel gedüngt oder hart gegossen wurde",
         interval_days=120, months="", first=60),
]

RULES = {"o": "Giessen, wenn die Oberfläche gerade antrocknet",
         "t": "Giessen, wenn die obersten 2–3 cm trocken sind",
         "z": "Giessen, wenn zwei Drittel der Erde trocken sind",
         "g": "Giessen, wenn die Erde ganz trocken ist"}


def _load_species():
    """species.csv: a value is only filled in where a species differs from its category.

    light: "2-3" · days: "7/13" summer and winter, "2/-" for a winter break · rule: letter from RULES or own text
    """
    def num(v):
        return float(v) if v not in ("", "-") else None

    out = []
    with open(Path(__file__).parent / "species.csv", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f, delimiter="|"):
            own = {}
            if r["light"]:
                own["light_min"], own["light_max"] = map(int, r["light"].split("-"))
            if r["min_temp"]:
                own["min_temp"] = num(r["min_temp"])
            if r["days"]:
                own["water_summer"], own["water_winter"] = map(num, r["days"].split("/"))
            if r["rule"]:
                own["rule"] = RULES.get(r["rule"], r["rule"])
            out.append(dict(name=r["name"], botanical=r["botanical"], category=r["category"], toxic=r["toxic"],
                            aliases=[a.strip() for a in r["aliases"].split(",") if a.strip()], own=own))
    return out


SPECIES = _load_species()
_BY_NAME = {}
for _s in SPECIES:
    for _n in (_s["name"], _s["botanical"]):
        _BY_NAME[_n.lower()] = _s
for _s in SPECIES:
    for _n in _s["aliases"]:
        _BY_NAME.setdefault(_n.lower(), _s)


# Easy to find in shops and easy to keep. They come first when the hub suggests plants to buy.
COMMON = set("""Monstera, Efeutute, Gefleckte Efeutute, Philodendron, Purpurtute, Grünlilie, Efeu, Dreimasterblume,
Kolbenfaden, Zimmeraralie, Ufopflanze, Zwergpfeffer, Goldfruchtpalme, Bergpalme, Steckenpalme, Zwergdattelpalme, Kroton,
Bananenpflanze, Calathea, Pfeilwurz, Einblatt, Schwertfarn, Nestfarn, Geweihfarn, Zypergras, Wachsblume, Gummibaum,
Birkenfeige, Geigenfeige, Langblättrige Feige, Chinesische Feige, Balsamapfel, Drachenbaum, Strahlenaralie, Yucca-Palme,
Strelitzie, Kentiapalme, Glückskastanie, Bogenhanf, Glücksfeder, Schusterpalme, Elefantenfuss, Echeveria, Aloe vera,
Geldbaum, Haworthie, Gasterie, Flammendes Käthchen, Christusdorn, Leuchterblume, Goldkugelkaktus, Warzenkaktus,
Säulenkaktus, Rutenkaktus, Schmetterlingsorchidee, Frauenschuh, Anthurie, Usambaraveilchen, Bromelie, Begonie,
Zimmerhibiskus, Weihnachtskaktus, Venusfliegenfalle, Basilikum, Minze, Schnittlauch, Petersilie, Zitronenmelisse, Oregano,
Olivenbaum, Zitronenbaum, Oleander, Rosmarin, Bougainvillea, Dipladenie, Tomate, Chili, Geranie, Petunie, Fuchsie,
Männertreu, Kapkörbchen, Eisbegonie, Fleissiges Lieschen, Edellieschen, Thymian, Salbei, Lavendel, Hortensie, Fächerahorn,
Funkie, Purpurglöckchen, Skimmie, Christrose, Hauswurz, Erdbeere, Rose""".replace("\n", " ").split(", "))


def match_species(name="", botanical=""):
    """Best built-in entry: exact names first, then the genus, which only tells the category."""
    for text in (botanical, name):
        found = _BY_NAME.get(text.strip().lower())
        if found:
            return found
    genus = botanical.split()[0].lower() if botanical.strip() else ""
    for s in SPECIES:
        if genus and genus == s["botanical"].split()[0].lower():
            return {**s, "toxic": "", "own": {}}
    return None


# cats: only these categories; no: never these; months: only then; when: condition on plant or spot;
# countries: only there.
TIPS = [
    dict(text="Die Tage werden länger: jetzt langsam wieder mit halber Dosis düngen.", months=[3],
         no=["fleisch", "winter", "balkon", "winterhart"]),
    dict(text="Im Winter wächst sie kaum. Lieber einen Tag zu spät giessen als einen zu früh.",
         months=[11, 12, 1, 2], no=["winter", "fleisch", "balkon"], when="indoor"),
    dict(text="Beim Giessen den Topf eine Vierteldrehung weiterdrehen, dann wächst sie gerade.", when="indoor",
         no=["winter", "orchidee"]),
    dict(text="Nach 30 Minuten das Wasser aus dem Untersetzer oder Übertopf leeren.", no=["fleisch"]),
    dict(text="Heizkörper in der Nähe: auf braune Blattspitzen und Spinnmilben achten.",
         months=[10, 11, 12, 1, 2, 3], when="heater"),
    dict(text="Sprühen hilft nur kurz. Pflanzen zusammenstellen oder ein Luftbefeuchter wirkt besser.",
         months=[11, 12, 1, 2], cats=["feucht", "tropisch"]),
    dict(text="Eingerollte Blätter heissen meist: zu trockene Luft oder zu trockene Erde.", cats=["feucht"]),
    dict(text="Braune Spitzen kommen oft von Kalk. Regenwasser oder gefiltertes Wasser probieren.", cats=["feucht"]),
    dict(text="Luftwurzeln nicht abschneiden. Sie dürfen in die Erde oder an einen Moosstab.", cats=["tropisch"]),
    dict(text="Lange, dünne Triebe mit kleinen Blättern: Die Pflanze sucht Licht.", cats=["tropisch", "sukkulent"]),
    dict(text="Blattfall nach einem Umzug ist normal. Stehen lassen und nicht mehr giessen als sonst.", cats=["baum"]),
    dict(text="Milchsaft kann die Haut reizen. Beim Schneiden Handschuhe tragen.", cats=["baum"]),
    dict(text="Weiche, gelbe Blätter am Ansatz sind fast immer zu viel Wasser.", cats=["robust", "sukkulent"]),
    dict(text="Runzlige Blätter: durstig. Glasige, weiche Blätter: zu nass.", cats=["sukkulent"]),
    dict(text="Nicht über die Rosette giessen, stehendes Wasser lässt sie faulen.", cats=["sukkulent"]),
    dict(text="Kühl und fast trocken überwintern, dann blüht der Kaktus im Frühling eher.",
         cats=["kaktus"], months=[10, 11, 12, 1, 2]),
    dict(text="Nach dem Winter langsam an die Sonne gewöhnen, sonst gibt es Sonnenbrand.",
         cats=["kaktus", "sukkulent", "mediterran"], months=[3, 4, 5]),
    dict(text="Grüne Wurzeln haben genug Wasser, silbergraue möchten getaucht werden.", cats=["orchidee"]),
    dict(text="Nach der Blüte über dem zweiten oder dritten Auge schneiden, oft treibt sie dort neu.",
         cats=["orchidee"]),
    dict(text="Verblühte Stiele ganz unten entfernen, das spart Kraft für neue Knospen.", cats=["bluehend"]),
    dict(text="Von unten giessen und nach 20 Minuten abgiessen, dann faulen Blätter und Knolle nicht.",
         cats=["winter", "bluehend"]),
    dict(text="Weihnachtskaktus mit Knospen nicht mehr drehen, sonst wirft er sie ab.",
         cats=["winter"], months=[10, 11, 12]),
    dict(text="Nach der Blüte ruhen lassen: weniger giessen, nicht düngen.", cats=["winter"], months=[4, 5]),
    dict(text="Winterquartier: je kühler sie steht, desto weniger Wasser braucht sie.",
         cats=["mediterran"], months=[11, 12, 1, 2]),
    dict(text="Gelbe Blätter mit grünen Adern deuten auf Eisenmangel hin. Zitrusdünger hilft.", cats=["mediterran"]),
    dict(text="Erst nach den Eisheiligen Mitte Mai dauerhaft nach draussen.",
         cats=["mediterran", "balkon", "kraeuter"], months=[4, 5],
         countries=["CH", "DE", "AT", "LI"]),
    dict(text="Vor dem Einräumen auf Schädlinge prüfen und zwei Wochen getrennt stellen.",
         months=[9, 10], when="outdoor", no=["winterhart", "balkon"]),
    dict(text="Basilikum immer triebweise über einem Blattpaar ernten, nicht einzelne Blätter zupfen.",
         cats=["kraeuter"]),
    dict(text="An heissen Tagen morgens giessen, nicht in der Mittagssonne.", months=[6, 7, 8], when="outdoor"),
    dict(text="Verblühtes ausputzen, dann blühen Balkonblumen bis zum Frost.", cats=["balkon"], months=[6, 7, 8, 9]),
    dict(text="Immergrüne verdursten im Winter eher, als dass sie erfrieren. An frostfreien Tagen giessen.",
         cats=["winterhart"], months=[12, 1, 2]),
    dict(text="Topf auf Füsschen oder Holz stellen, damit das Wasser ablaufen kann und nichts durchfriert.",
         cats=["winterhart"], months=[10, 11, 12]),
    dict(text="Kein Leitungswasser: Kalk schadet den Wurzeln auf Dauer.", cats=["fleisch"]),
    dict(text="Fallen nicht zum Spass auslösen, jedes Zuschnappen kostet Kraft.", cats=["fleisch"]),
    dict(text="Frisch umgetopft: zwei Wochen keine direkte Sonne und sechs Wochen nicht düngen.", when="repotted"),
    dict(text="Neu bei euch: ein bis zwei Wochen getrennt stellen und auf Schädlinge achten.", when="new"),
    dict(text="Dreimal in Folge noch feucht: Ist der Topf zu gross oder der Platz zu dunkel?", when="streak"),
    dict(text="Der Abstand hat sich stark verändert. Prüfe Topfgrösse, Licht und Abflussloch.", when="limit"),
    dict(text="Kein Abflussloch: nur wenig giessen und nach dem Giessen immer Restwasser ausleeren.", when="nodrain"),
    dict(text="Hinter sonnigen Fenstern kann die Sommersonne Blätter verbrennen. Ein dünner Vorhang genügt.",
         months=[5, 6, 7, 8], when="sunny", no=["kaktus", "sukkulent", "mediterran", "fleisch", "kraeuter", "balkon"]),
]
