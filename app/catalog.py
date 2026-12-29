"""Built-in knowledge in German: categories, common species and tips.

All numbers are starting points from common practice. Every value can be changed in the app.
Light scale: 1 dunkel, 2 halbschattig, 3 mässig hell, 4 hell, 5 volle Sonne.
"""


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
         "Giessen, wenn die obersten 2–3 cm trocken sind", 7, 13, 3, 4, 15,
         "Grünpflanzendünger, halbe Dosis", 30, MAR_SEP, 730, SPRING, "3,4,5",
         "Hell, aber ohne Mittagssonne."),
    _cat("feucht", "Feuchtigkeitsliebende", "🍃", "Calathea, Farn, Einblatt",
         "Giessen, wenn die Oberfläche gerade antrocknet", 4, 7, 2, 3, 16,
         "Grünpflanzendünger, halbe Dosis", 30, MAR_SEP, 730, SPRING, "",
         "Kalkarmes Wasser und hohe Luftfeuchtigkeit tun gut."),
    _cat("baum", "Zimmerbäume", "🌳", "Gummibaum, Ficus, Drachenbaum",
         "Giessen, wenn zwei Drittel der Erde trocken sind", 10, 18, 3, 4, 15,
         "Grünpflanzendünger, halbe Dosis", 30, MAR_SEP, 1095, SPRING, "3,4,5",
         "Mag keinen häufigen Platzwechsel."),
    _cat("robust", "Sehr Robuste", "🪴", "Bogenhanf, Glücksfeder (ZZ)",
         "Giessen, wenn die Erde ganz durchgetrocknet ist", 16, 35, 1, 4, 13,
         "Grünpflanzendünger, halbe Dosis", 60, APR_SEP, 1095, SPRING, "",
         "Zu viel Wasser ist fast die einzige Gefahr."),
    _cat("sukkulent", "Sukkulenten", "🪷", "Echeveria, Aloe, Geldbaum",
         "Giessen, wenn die Erde ganz trocken ist", 14, 30, 4, 5, 8,
         "Kakteendünger", 30, APR_AUG, 1095, SPRING, "",
         "So hell wie möglich, durchlässige Erde."),
    _cat("kaktus", "Kakteen", "🌵", "Wüstenkakteen",
         "Giessen, wenn die Erde ganz trocken ist", 18, 60, 4, 5, 8,
         "Kakteendünger", 30, APR_AUG, 1095, SPRING, "",
         "Kühle, fast trockene Winterruhe bei 8–12 °C fördert Blüten."),
    _cat("orchidee", "Orchideen", "🦋", "Phalaenopsis",
         "Tauchen, wenn die Wurzeln silbrig werden, dann gut abtropfen lassen", 7, 10, 3, 4, 16,
         "Orchideendünger", 18, "", 730, SPRING, "",
         "Nie im Wasser stehen lassen, kein Wasser ins Herz. Im Winter halbe Düngerdosis."),
    _cat("bluehend", "Blühende Zimmerpflanzen", "🌺", "Anthurie, Usambaraveilchen, Begonie",
         "Giessen, wenn die obersten 2 cm trocken sind", 6, 10, 3, 4, 16,
         "Blühpflanzendünger", 14, MAR_SEP, 730, SPRING, "",
         "Verblühtes regelmässig entfernen."),
    _cat("winter", "Winterblüher", "❄️", "Alpenveilchen, Weihnachtskaktus",
         "Giessen, wenn die obersten 2 cm trocken sind", 12, 6, 3, 4, 10,
         "Blühpflanzendünger", 18, "10,11,12,1,2,3", 730, "4,5,6", "",
         "Wächst im Winter, ruht im Sommer. Hell und kühl stellen."),
    _cat("mediterran", "Mediterrane Kübelpflanzen", "🍋", "Olive, Zitrone, Oleander",
         "Giessen, wenn die obersten 3 cm trocken sind", 3, 14, 4, 5, 5,
         "Zitrus- oder Kübelpflanzendünger", 10, APR_AUG, 1095, SPRING, "2,3",
         "Winterquartier hell und kühl bei 5–10 °C, dann kaum giessen."),
    _cat("kraeuter", "Küchenkräuter", "🌱", "Basilikum, Petersilie, Minze, Schnittlauch",
         "Giessen, wenn die Oberfläche antrocknet", 2, 4, 4, 5, 10,
         "Bio-Kräuterdünger", 24, APR_SEP, 365, "3,4,5", "",
         "Regelmässig ernten hält sie buschig."),
    _cat("balkon", "Balkonblumen", "🌸", "Geranie, Petunie",
         "Giessen, wenn die Oberfläche antrocknet", 1, None, 4, 5, 3,
         "Balkonblumendünger", 7, "5,6,7,8,9", None, "", "",
         "Saisonpflanzen: im Winter macht der Hub Pause."),
    _cat("winterhart", "Winterharte Kübel", "🌲", "Buchs, Lavendel, kleine Sträucher",
         "Giessen, wenn die obersten 3 cm trocken sind", 3, 21, 2, 5, -15,
         "Langzeitdünger", 365, "3,4", 1095, "3,4", "3,4,8",
         "Auch im Winter an frostfreien Tagen etwas giessen."),
    _cat("fleisch", "Fleischfressende", "🪰", "Venusfliegenfalle, Sonnentau",
         "Nie austrocknen lassen, nur Regenwasser oder destilliertes Wasser", 2, 5, 4, 5, 3,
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

G, U = "giftig", "ungiftig"
# (German name, botanical name, category, toxicity). Toxicity is left out when unsure.
_SPECIES = [
    ("Monstera", "Monstera deliciosa", "tropisch", G), ("Fensterblatt", "Monstera adansonii", "tropisch", G),
    ("Efeutute", "Epipremnum aureum", "tropisch", G), ("Philodendron", "Philodendron hederaceum", "tropisch", G),
    ("Purpurtute", "Syngonium podophyllum", "tropisch", G), ("Dieffenbachie", "Dieffenbachia seguine", "tropisch", G),
    ("Pfeilblatt", "Alocasia amazonica", "tropisch", G), ("Grünlilie", "Chlorophytum comosum", "tropisch", U),
    ("Efeu", "Hedera helix", "tropisch", G), ("Dreimasterblume", "Tradescantia zebrina", "tropisch", ""),
    ("Kolbenfaden", "Aglaonema commutatum", "tropisch", G), ("Zimmeraralie", "Fatsia japonica", "tropisch", ""),
    ("Bananenpflanze", "Musa acuminata", "tropisch", U), ("Ufopflanze", "Pilea peperomioides", "tropisch", U),
    ("Zwergpfeffer", "Peperomia obtusifolia", "tropisch", U), ("Wachsblume", "Hoya carnosa", "baum", U),
    ("Calathea", "Goeppertia orbifolia", "feucht", U), ("Pfeilwurz", "Maranta leuconeura", "feucht", U),
    ("Einblatt", "Spathiphyllum wallisii", "feucht", G), ("Schwertfarn", "Nephrolepis exaltata", "feucht", U),
    ("Frauenhaarfarn", "Adiantum raddianum", "feucht", U), ("Nestfarn", "Asplenium nidus", "feucht", U),
    ("Zypergras", "Cyperus alternifolius", "feucht", ""), ("Mosaikpflanze", "Fittonia albivenis", "feucht", U),
    ("Gummibaum", "Ficus elastica", "baum", G), ("Birkenfeige", "Ficus benjamina", "baum", G),
    ("Geigenfeige", "Ficus lyrata", "baum", G), ("Drachenbaum", "Dracaena marginata", "baum", G),
    ("Strahlenaralie", "Schefflera arboricola", "baum", G), ("Yucca-Palme", "Yucca elephantipes", "baum", G),
    ("Strelitzie", "Strelitzia nicolai", "baum", G), ("Kentiapalme", "Howea forsteriana", "baum", U),
    ("Goldfruchtpalme", "Dypsis lutescens", "tropisch", U), ("Bergpalme", "Chamaedorea elegans", "tropisch", U),
    ("Zimmertanne", "Araucaria heterophylla", "baum", ""), ("Glückskastanie", "Pachira aquatica", "baum", ""),
    ("Bogenhanf", "Dracaena trifasciata", "robust", G), ("Glücksfeder", "Zamioculcas zamiifolia", "robust", G),
    ("Schusterpalme", "Aspidistra elatior", "robust", U), ("Elefantenfuss", "Beaucarnea recurvata", "robust", U),
    ("Echeveria", "Echeveria elegans", "sukkulent", U), ("Aloe vera", "Aloe vera", "sukkulent", G),
    ("Geldbaum", "Crassula ovata", "sukkulent", G), ("Haworthie", "Haworthiopsis attenuata", "sukkulent", U),
    ("Erbsenpflanze", "Curio rowleyanus", "sukkulent", G), ("Flammendes Käthchen", "Kalanchoe blossfeldiana", "sukkulent", G),
    ("Leuchterblume", "Ceropegia woodii", "sukkulent", ""), ("Wolfsmilch", "Euphorbia trigona", "sukkulent", G),
    ("Goldkugelkaktus", "Echinocactus grusonii", "kaktus", ""), ("Feigenkaktus", "Opuntia microdasys", "kaktus", ""),
    ("Warzenkaktus", "Mammillaria hahniana", "kaktus", ""), ("Säulenkaktus", "Cereus repandus", "kaktus", ""),
    ("Schmetterlingsorchidee", "Phalaenopsis amabilis", "orchidee", U), ("Dendrobium", "Dendrobium nobile", "orchidee", ""),
    ("Frauenschuh", "Paphiopedilum insigne", "orchidee", ""),
    ("Anthurie", "Anthurium andraeanum", "bluehend", G), ("Usambaraveilchen", "Saintpaulia ionantha", "bluehend", U),
    ("Begonie", "Begonia rex", "bluehend", G), ("Bromelie", "Guzmania lingulata", "bluehend", U),
    ("Zimmerhibiskus", "Hibiscus rosa-sinensis", "bluehend", ""), ("Amaryllis", "Hippeastrum vittatum", "bluehend", G),
    ("Clivie", "Clivia miniata", "winter", G),
    ("Alpenveilchen", "Cyclamen persicum", "winter", G), ("Weihnachtskaktus", "Schlumbergera truncata", "winter", U),
    ("Weihnachtsstern", "Euphorbia pulcherrima", "winter", G), ("Zimmerazalee", "Rhododendron simsii", "winter", G),
    ("Olivenbaum", "Olea europaea", "mediterran", U), ("Zitronenbaum", "Citrus limon", "mediterran", ""),
    ("Oleander", "Nerium oleander", "mediterran", G), ("Feigenbaum", "Ficus carica", "mediterran", G),
    ("Bougainvillea", "Bougainvillea glabra", "mediterran", ""), ("Engelstrompete", "Brugmansia suaveolens", "mediterran", G),
    ("Hanfpalme", "Trachycarpus fortunei", "winterhart", U),
    ("Basilikum", "Ocimum basilicum", "kraeuter", U), ("Petersilie", "Petroselinum crispum", "kraeuter", ""),
    ("Minze", "Mentha spicata", "kraeuter", ""), ("Schnittlauch", "Allium schoenoprasum", "kraeuter", ""),
    ("Rosmarin", "Salvia rosmarinus", "mediterran", U), ("Thymian", "Thymus vulgaris", "winterhart", U),
    ("Salbei", "Salvia officinalis", "winterhart", U), ("Tomate", "Solanum lycopersicum", "balkon", ""),
    ("Geranie", "Pelargonium zonale", "balkon", ""), ("Petunie", "Petunia hybrida", "balkon", U),
    ("Fuchsie", "Fuchsia magellanica", "balkon", U), ("Stiefmütterchen", "Viola wittrockiana", "balkon", U),
    ("Buchs", "Buxus sempervirens", "winterhart", G), ("Lavendel", "Lavandula angustifolia", "winterhart", ""),
    ("Hortensie", "Hydrangea macrophylla", "winterhart", G), ("Japanischer Ahorn", "Acer palmatum", "winterhart", ""),
    ("Kirschlorbeer", "Prunus laurocerasus", "winterhart", G), ("Funkie", "Hosta sieboldiana", "winterhart", ""),
    ("Rose", "Rosa chinensis", "winterhart", U), ("Heidekraut", "Calluna vulgaris", "winterhart", ""),
    ("Venusfliegenfalle", "Dionaea muscipula", "fleisch", U), ("Sonnentau", "Drosera capensis", "fleisch", U),
    ("Kannenpflanze", "Nepenthes alata", "fleisch", U),
]
SPECIES = [dict(name=n, botanical=b, category=c, toxic=t) for n, b, c, t in _SPECIES]


def match_species(name="", botanical=""):
    """Best built-in entry: exact names first, then the genus (toxicity only on an exact match)."""
    n, b = name.strip().lower(), botanical.strip().lower()
    for s in SPECIES:
        if (n and n == s["name"].lower()) or (n and n == s["botanical"].lower()) \
                or (b and b == s["botanical"].lower()):
            return s
    genus = b.split()[0] if b else ""
    for s in SPECIES:
        if genus and genus == s["botanical"].split()[0].lower():
            return {**s, "toxic": ""}
    return None


# cats: only these categories; no: never these; months: only then; when: condition on plant or spot.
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
         cats=["mediterran", "balkon", "kraeuter"], months=[4, 5]),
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
    dict(text="Hinter Südfenstern kann die Sommersonne Blätter verbrennen. Ein dünner Vorhang genügt.",
         months=[5, 6, 7, 8], when="sunny", no=["kaktus", "sukkulent", "mediterran", "fleisch", "kraeuter", "balkon"]),
]
