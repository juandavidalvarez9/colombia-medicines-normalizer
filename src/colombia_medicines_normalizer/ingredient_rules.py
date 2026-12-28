"""Rules that read an active ingredient of the CUM, one text at a time.

INVIMA writes in one field the substance of the product, its salt, its
amount and what it is equivalent to: "BESILATO DE AMLODIPINO 13.889 MG
EQUIVALENTE A AMLODIPINO". `Reader.read` takes that apart. It never guesses:
a text it cannot read comes back flagged and without an ingredient.

The rules look at one text at a time. What they need to know about the rest
of the CUM is a vocabulary: the words other texts use, which is how
"FUMARATOEQUIVALENTEAQUETIAPINA" is read as four words.
"""

import re
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace

# Words -------------------------------------------------------------------------

# Another way to write a salt, and the one the list uses.
SALT_SYNONYMS = {
    "HCL": "CLORHIDRATO",
    "CLOHIDRATO": "CLORHIDRATO",
    "CLORHIDRAT": "CLORHIDRATO",
    "CLORHIDRATE": "CLORHIDRATO",
    "HYDROCHLORIDE": "CLORHIDRATO",
    "HIDROCLORURO": "CLORHIDRATO",
    "HIDROCLORATO": "CLORHIDRATO",
    "DIHIDROCLORURO": "DICLORHIDRATO",
    "DIHCL": "DICLORHIDRATO",
    "HIDROBROMURO": "BROMHIDRATO",
    "METANOSULFONATO": "MESILATO",
    "METANSULFONATO": "MESILATO",
    "METILSULFONATO": "MESILATO",
    "BENCENOSULFONATO": "BESILATO",
    "BENCENSULFONATO": "BESILATO",
    "BENZENOSULFONATO": "BESILATO",
    "BESYLATO": "BESILATO",
    "IODURO": "YODURO",
    "ORTOFOSFATO": "FOSFATO",
    "MEDOXOMIL": "MEDOXOMILO",
    "CILEXETIL": "CILEXETILO",
    "AXETIL": "AXETILO",
    "PROXETIL": "PROXETILO",
    "PIVOXIL": "PIVOXILO",
    "DISOPROXIL": "DISOPROXILO",
    "MOFETIL": "MOFETILO",
    "ALAFENAMIDE": "ALAFENAMIDA",
    "TROMETAMINA": "TROMETAMOL",
    "TERBUTILAMINA": "ERBUMINA",
    "TERTBUTILAMINA": "ERBUMINA",
    "DIETILAMONIO": "DIETILAMINA",
    "ESTANNOSO": "ESTANOSO",
    "POTACIO": "POTASIO",
    "SOLDIO": "SODIO",
    "MAGNESION": "MAGNESIO",
    "MAGNSIO": "MAGNESIO",
    "CLACIO": "CALCIO",
    "CACLIO": "CALCIO",
    "BENZILO": "BENCILO",
    "FERRROSO": "FERROSO",
    "CURPICO": "CUPRICO",
    "SODICA": "SODICO",
    "MONOSODICA": "SODICO",
    "MONOSODICO": "SODICO",
    "DISODICA": "DISODICO",
    "POTASICA": "POTASICO",
    "MONOPOTASICO": "POTASICO",
    "CALCICA": "CALCICO",
    "MAGNESICA": "MAGNESICO",
    "BENZATINICA": "BENZATINA",
    "PROCAINICA": "PROCAINA",
    "BROMOHIDRATO": "BROMHIDRATO",
    "2HCL": "DICLORHIDRATO",
    "DICLOROHIDRATO": "DICLORHIDRATO",
    "DICLORHIDRATRO": "DICLORHIDRATO",
    "DICLORURO": "DICLORHIDRATO",
    "BROMIHIDRATO": "BROMHIDRATO",
    "DIPIVOXIL": "DIPIVOXILO",
    "MONOACETATO": "ACETATO",
    "HBR": "BROMHIDRATO",
    "ZINZ": "ZINC",
    "HIDROCLORHIDRATO": "CLORHIDRATO",
    "BICLORHIDRATO": "DICLORHIDRATO",
    "CHLORIDE": "CLORURO",
    "HYDROBROMIDE": "BROMHIDRATO",
}
# The names of elements and compounds that some texts give in English.
ENGLISH = {
    "SODIUM": "SODIO", "POTASSIUM": "POTASIO", "CALCIUM": "CALCIO",
    "MAGNESIUM": "MAGNESIO", "ALUMINUM": "ALUMINIO", "CHLORIDE": "CLORURO",
    "OXIDE": "OXIDO", "HYDROXIDE": "HIDROXIDO", "BROMIDE": "BROMURO",
    "FLUORIDE": "FLUORURO", "MONOHYDRATE": "MONOHIDRATO", "HYDRATE": "HIDRATO",
    "DIHYDRATE": "DIHIDRATO", "TRIHYDRATE": "TRIHIDRATO", "ANHYDROUS": "ANHIDRO",
    "SULPHATE": "SULFATO", "ANTIGEN": "ANTIGENO", "EXTRACT": "EXTRACTO",
    "COPPER": "COBRE",
    "FERROUS": "FERROSO", "CUPRIC": "CUPRICO", "ACETYL": "ACETIL",
    "STANNOUS": "ESTANOSO", "CARBONATE": "CARBONATO",
}  # fmt: skip
ENGLISH_ENDINGS = (
    ("ATE", "ATO"), ("INE", "INA"), ("IN", "INA"), ("IDE", "IDA"), ("IDE", "IDO"),
    ("ONE", "ONA"), ("OLE", "OL"), ("ENE", "ENO"),
)  # fmt: skip
# The part of a salt or an ester that is not the active one.
SALTS = frozenset(
    """
    CLORHIDRATO DICLORHIDRATO TRICLORHIDRATO BROMHIDRATO DIBROMHIDRATO CLORURO
    BROMURO YODURO SULFATO BISULFATO HEMISULFATO DISULFATO FOSFATO DIFOSFATO
    NITRATO MONONITRATO MALEATO DIMALEATO BIMALEATO HIDROGENOMALEATO FUMARATO
    HEMIFUMARATO DIFUMARATO TARTRATO BITARTRATO HEMITARTRATO DITARTRATO CITRATO
    DICITRATO MESILATO DIMESILATO BESILATO TOSILATO DITOSILATO SUCCINATO
    HEMISUCCINATO ETILSUCCINATO ACETATO DIACETATO OXALATO XINAFOATO PAMOATO
    EMBONATO ESTEARATO MALATO GLUCONATO DIGLUCONATO PROPIONATO DIPROPIONATO
    VALERATO FUROATO BENZOATO PALMITATO ESTOLATO EDISILATO NAPSILATO DECANOATO
    ENANTATO CIPIONATO UNDECANOATO CAPROATO ESILATO MUCATO TEOCLATO HICLATO
    OROTATO ACEPONATO BUTIRATO ISETIONATO CAMSILATO TRIFENATATO ETANOLATO
    POLISTIREX RESINATO PIVALATO TEBUTATO LACTATO ADIPATO TANATO NICOTINATO
    HIDROXINAFTOATO TRIFLUOROACETATO FENDIZOATO METILSULFATO DIPIVOXILO ACETOFENIDO
    GLUCEPTATO LISINATO LISETILO
    MEDOXOMILO CILEXETILO AXETILO PROXETILO PIVOXILO DISOPROXILO MOFETILO
    ETEXILATO ALAFENAMIDA ACETONIDO HEXACETONIDO
    """.split()  # noqa: SIM905
)
LONG_SALTS = sorted(salt for salt in SALTS if len(salt) >= 9)
# The other half of a salt whose active part is an acid.
CATIONS = frozenset(
    """
    SODICO DISODICO TRISODICO POTASICO DIPOTASICO CALCICO MAGNESICO TROMETAMOL
    MEGLUMINA DIMEGLUMINA LISINA ARGININA ERBUMINA DIETILAMINA EPOLAMINA
    BENZATINA CLEMIZOL PROCAINA OLAMINA DIOLAMINA COLINA HEMICALCICO
    """.split()  # noqa: SIM905
)
# A salt of one of these is the ingredient itself: sodium chloride.
METALS = frozenset(
    """
    SODIO POTASIO CALCIO MAGNESIO ZINC HIERRO COBRE MANGANESO ALUMINIO LITIO
    PLATA SELENIO CROMO AMONIO BARIO BISMUTO ESTANO ESTRONCIO TITANIO SILICIO
    YODO AZUFRE BORO COBALTO GALIO TECNECIO RUBIDIO SAMARIO LUTECIO RADIO TALIO
    ITRIO INDIO ORO MERCURIO NIQUEL VANADIO HIDROGENO
    """.split()  # noqa: SIM905
)
# What has no salt, whatever a misspelled hydrate looks like.
SUGARS = frozenset({"GLUCOSA", "DEXTROSA", "LACTOSA", "SACAROSA"})
# Words that say which salt of a metal: "FOSFATO TRICALCICO", "SULFATO FERROSO".
METAL_ADJECTIVES = frozenset(
    """
    FERROSO FERRICO CUPRICO ESTANOSO ZINCICO MANGANOSO CROMICO SODICO DISODICO
    TRISODICO POTASICO DIPOTASICO CALCICO MONOCALCICO DICALCICO BICALCICO
    TRICALCICO MAGNESICO MONOBASICO DIBASICO TRIBASICO BIBASICO MONOSODICO
    AMONICO TETRASODICO MONOPOTASICO
    """.split()  # noqa: SIM905
)
# What an equivalence gives when it counts an element.
METAL_OF = {
    "SODICO": "SODIO", "POTASICO": "POTASIO", "CALCICO": "CALCIO",
    "MAGNESICO": "MAGNESIO", "AMONICO": "AMONIO", "CUPRICO": "COBRE",
    "ZINCICO": "ZINC", "DISODICO": "SODIO",
}  # fmt: skip
LONG_METALS = "|".join(sorted(word for word in METALS if len(word) > 4))
ELEMENTS = METALS | {
    "FLUOR", "CLORO", "FOSFORO", "MOLIBDENO", "IODO", "FLUORURO", "MAGNESIO",
    "ION", "IONES", "CARBONO",
}  # fmt: skip
# Salts of an acid that the CUM also names as the acid.
ACID_OF = {
    "ASCORBATO": "ACIDO ASCORBICO",
    "CLAVULANATO": "ACIDO CLAVULANICO",
    "CLAVUNATO": "ACIDO CLAVULANICO",
    "VALPROATO": "ACIDO VALPROICO",
    "DIVALPROATO": "ACIDO VALPROICO",
    "ALENDRONATO": "ACIDO ALENDRONICO",
    "RISEDRONATO": "ACIDO RISEDRONICO",
    "IBANDRONATO": "ACIDO IBANDRONICO",
    "PAMIDRONATO": "ACIDO PAMIDRONICO",
    "ZOLEDRONATO": "ACIDO ZOLEDRONICO",
    "MICOFENOLATO": "ACIDO MICOFENOLICO",
    "FOLINATO": "ACIDO FOLINICO",
    "PANTOTENATO": "ACIDO PANTOTENICO",
    "FUSIDATO": "ACIDO FUSIDICO",
    "CROMOGLICATO": "ACIDO CROMOGLICICO",
    "HIALURONATO": "ACIDO HIALURONICO",
    "ACETILSALICILATO": "ACIDO ACETILSALICILICO",
    "UNDECILENATO": "ACIDO UNDECILENICO",
    "CLONIXINATO": "CLONIXINA",
}
AMINO_ACIDS = frozenset(
    """
    ALANINA ARGININA ASPARAGINA CISTEINA CISTINA GLUTAMINA HISTIDINA ISOLEUCINA
    LEUCINA LISINA METIONINA FENILALANINA PROLINA SERINA TREONINA TRIPTOFANO
    TIROSINA VALINA ORNITINA
    """.split()  # noqa: SIM905
)
WATER = re.compile(
    r"\b(?:(?:MONO|DI|TRI|TETRA|PENTA|HEXA|HEPTA|OCTA|NONA|DECA|DODECA|SESQUI|HEMI|"
    r"DISESQUI|HEMIPENTA)?H?ID?RAT(?:O|AD[OA])|HEMIDRATO|DESHIDRATAD[OA]|"
    r"ANHID?R(?:IC)?[OA]|ANIDR[OA])\b|[.+ ]*(?:\bX ?)?\b\d* ?H2[O0]\b"
)
# Words about the quality, the shape or the maker's process, not the substance.
QUALITY = re.compile(
    r"\b(?:CD(?! ?\d)|SOL|BHT|CAMBIO|NATURAL|MICROFIN[OA]|ULTRAPESAD[OA]|USP|BP|EP|"
    r"NF|DAB|JP|DCI|FEUM|PH ?EUR|COMPAP|DC|CWS|PDM|"
    r"MIC?RONIZAD[OA]S?|HUMED[OA]|LCT|FEU|SLF|ALTAMENTE|MICRONIZED|GEL(?: (?:HUMEDO|"
    r"FLUIDO|SECO))?(?: DE)?|SOLUCION(?: DE)?|GRANULAD[OA]S?|GRANULAR|GRANULOS|"
    r"MICROGRANULOS?|MICROGRANULAD[OA]|MICROESFERAS|ESFERAS|PELLETS?|PELETS|"
    r"POLVO|LIOFILIZAD[OA]|ESTERIL|APIROGEN(?:IC)?[OA]|MIN|IMPALPABLE|"
    r"(?:DE )?COMPRESION(?: DIRECTA)?|COMPRESIBLE|TRITURAD[OA]|TRITURACION|"
    r"RECUBIERT[OA]S?|CUBIERT[OA]S?|COMPACTAD[OA]|PRECOMPACTAD[OA]|"
    r"BUFF?ER\w*AD[OA](?: (?:EN|CON) .*)?|DE HUMEDAD|DE CUBIERTA ?ENTERICA|"
    r"AMORF[OA]|CRISTALIN[OA]|CRISTALIZAD[OA]|CRISTALES|"
    r"MACERAD[OA]|LICUAD[OA]|DILUID[OA]|POLICRISTALIN[OA]|MICROPULVERIZAD[OA]|"
    r"MATERIA PRIMA|"
    r"(?<!PARAFINA )(?<!VASELINA )(?<!PETROLATO )(?<!GLUCOSA )LIQUID[OA](?! AM)|"
    r"PUR[OA]|REFINAD[OA]|LIVIAN[OA]|LIGER[OA]|PESAD[OA]|PRECIPITAD[OA]|"
    r"ANH|POL|FIN|PULVERIZAD[OA]|DESECAD[OA]|MICROENCAPSULAD[OA]|ENCAPSULAD[OA]|"
    r"MACROCRISTALES|BASE|LIBRE|MEZCLA(?: DE)?|ACTIV[OA]|ELEMENTAL|TOTAL(?:ES)?|"
    r"GRADO|INYECTABLE|MEDICINAL|OFICIAL|SAL|RACEMIC[OA]|NUCLEOS?|"
    r"ACIDO ?LIBRE|VALOR NOMINAL|NOMINALMENTE|"
    r"PREMEZCLA|DISPERSION|SOLIDA|CONCENTRAD[OA]|"
    r"DE LIBERACION (?:PROLONGADA|INMEDIATA|PROGRAMADA|RETARDADA|MODIFICADA|"
    r"CONTROLADA|SOSTENIDA|LENTA)|GASTROR?RESISTENTES?|"
    r"DE ORIGEN \w+|IHS|FARMACO|CAPSULAS?(?: (?:BLANDA|DURA)S?)?|TABLETAS?|"
    r"COMPRIMIDOS?)\b"
)
# "U.S.P.", "CL.OZ.AP.IN.A": letters with a period between them.
DOTTED = re.compile(r"(?<![A-Z\d])(?:[A-Z]{1,4}\.+){2,}[A-Z]{0,4}(?![A-Z\d])")
# Excipients that the CUM adds to the active ingredient: "METFORMINA + ESTEARATO".
CARRIER = re.compile(
    r"(?: ?\+ ?| MAS )(?:ESTEARATO DE MAGNESIO|DIOXIDO DE SILICI?O|SYLOID|AVICEL|"
    r"CELULOSA MICROCRISTALINA)\b[^+A-Z]*"
)
# From here on, the text is about the product and not about the substance.
TAIL = re.compile(
    r"[ (,.;:*]*\b(?:(?:CON |MAS )?(?:UN )?(?:EL )?[\d.,]*%? ?(?:DE )?(?:EXCESO|"
    r"SOBREDOSIFICACION|SOBREDOSIS)|MINIMO(?!.{0,9}VENENO)|NO ?MENOS|"
    r"(?<!\()CEPA(?:S|RIX)?\b|"
    r"DERIVAD[OA]S? DE (?:LA CEPA|SANGRE)|MAYOR O I+GUAL|IGUAL O MAYOR|OBTENID[OA]S?|"
    r"(?:CON|EN) CANTIDADES|ESTANDARIZAD[OA] A|(?:LA|EL) CUAL|CONTIENEN?|"
    r"CON UNA? |CON ACTIVIDAD|EN CONCENTRACION|VITAMINA \w+$|MICRO ?\d+$|"
    r"(?:LIOFILIZAD[OA]S? )?EN LECHE\b|"
    r"Y?EXCIPIENTES|SABOR|SE (?:DEBE|ADICIONA|FORMA|INCLUYE|AJUSTA|AGREGA)|"
    r"LA CANTIDAD|INCLUYE|COMPOSICION|CONTENIDO|CONTENIENDO|"
    r"QUE (?:CONTIENEN?|APORTAN?|DETERMINA|EQUIVALEN?|CORRESPONDEN?|SE)|"
    r"(?:NO|MENOS) MAS|(?:CON )?(?:POR LO|AL) MENOS(?!.{0,9}VENENO)|EL VALOR|"
    r"-?COMPONENTE \d|LIBRE DE|PROMEDIO|ENTRE\b|"
    r"DESDE\b|(?:RADIO)?ACTIVIDAD\b|UNA CANTIDAD|DESPUES DE|UNA VEZ|EN COMPLEJO|"
    r"BASAD[OA] EN|NLT\b|"
    r"CONSTITUID[OA]|"
    r"POR (?:CADA |TABLETA|CAPSULA|DOSIS|VIAL|ML|AMPOLLA|PELLETS?)|"
    r"CALCULAD[OA]|AJUSTE|POTENCIA|DE POTENCIA|EXPRESAD[OA]|CSP|C ?S ?P|"
    r"EN (?:FORMA|GRANULOS|PELLETS?|MICROGRANULOS|LA|EL|BASE|POLVO|SOLUCION)|"
    r"(?:CADA|PARA) )"
)
HEAD = re.compile(
    r"^(?=[^:]{0,60}\b(?:PRESENTACION|PELICULA|MEZCLA|MEDICAMENTO|AMPOLLA|CAMARA|"
    r"COMPARTI\w{2,5}TO|BLISTER|BOLSA|GRANUDIAL|PARTE|CREMA|SUSPENSION|FORMULA|"
    r"MATERIALES|AMINOACIDOS|SOBRE|INTRAGRANULAR|EXTRAGRANULAR|CAPA|NUCLEO|COMPONENTE|"
    r"COMPO[SC]ICION|PRINCIPIO|"
    r"LIBERACION|FASE|CUBIERTA|COMPRIMIDO|TABLETA)\b)[^:]{0,60}:[ :]*|"
    r"^(?:[\d.]+ ?G DE )?(?:PREMEZCLA DE MINERALES \w+|MEZCLA NATURAL) QUE CONTIENE |"
    r"^JERINGA PRELLENADA (?:DE )?|^VIAL \(?\d\)?[^A-Z]{0,8}|"
    r"^(?:MARRON|BLANCA|AMARILLA|ROSADA|AZUL|VERDE|ROJA) ?: *|"
    r"^AMPOLLA (?:[IVX]+|[AB12])\b[ .:\-]*|"
    r"^CADA [\d.,]+ ?(?:G|MG|ML) DE (?:SOLUCION|GRANULADO|SUSPENSION|POLVO)"
    r"(?: AL [\d.,]+ ?%)? DE |"
    r"^(?:(?:DOS|TRES) (?:TABLETA|CAPSULA|COMPRIMIDO)S\b.{0,30}?)?"
    r"(?:(?:CADA|UNA?)\b.{0,60}?CONTIENEN?|DOSIS \w+|CONTIENEN?|PRINCIPIO ACTIVO|"
    r"(?:TABLETA|COMPRIMIDO|CAPSULA|GRAGEA|NUCLEO|CAPA|VIAL|FASE)S?(?: \w+)? ?:)"
    r"[ :]*|^(?:COMPRIMIDO|GRANULADO|GRAGEA|TABLETA)?S? ?(?:COLOR|SABOR) "
    r"[A-Z ]{3,30}: *"
    r"|^(?:MICRO)?GRANULOS (?:CON|DE) RECUBRIMIENTO ENTERICO\b[^A-Z]*(?:AL [^A-Z]*)?"
    r"(?:\([^)]*\) *)?(?:CON|DE) "
)
# "SULFATO FERROSO7 H2OEQUIVALENTE A HIERRO", "CLORURO DE CALCIO ION CALCIO".
GLUED_WATER = re.compile(
    r"[ .]*\d{0,2} ?H2O(?=[A-Z])|"
    r"(?<=[A-Z\d)]) ION(?:ES)? (?:CALCIO|MAGNESIO|SODIO|POTASIO|CLORURO)\b|"
    r"\b(?:COMO |EN ?)?BASE SECA\b|\bGRADO REACTIVO\b"
)
# "GENTAMICINA (EN FORMA DE SULFATO)": what follows is the salt.
FORM = re.compile(r"\bEN ?FORMA DEL? ([^()/]+)")
EQUIVALENT = re.compile(
    r"[ (,.;:\-*=]*\b(?:(?:QUE |ES )?E[QC]\w{0,3}VA(?:L|M|N)\w*|EQUIVA|EUIVALENTES?|"
    r"(?:EXPRESAD|CALCULAD)[OA]S? COMO|"
    r"E[QC]\w{0,6}L\w{0,2}[NB]\w{0,2}TE?S?|EQUIV|EQU?|CORRESPOND\w+|"
    r"QUE APORTAN?|APORTAN?|APORTANDO)\b[ .:*(]*(?:(?:A|DE|AL|TO|ADE)\b[ :.*(]*)*"
)
AS = re.compile(
    r"[ (,.;:]*\bCOMO\b(?! (?:MINIMO|PROTEINA TRANSPORTADORA|EXCIPIENTE))[ :]*"
)
UNITS = {
    "MG": "mg", "MGS": "mg", "MILIGRAMOS": "mg", "G": "g", "GR": "g", "GRS": "g",
    "GM": "g", "GRAMOS": "g", "GRAMO": "g", "MCG": "ug", "UG": "ug", "KG": "kg",
    "MICROGRAMOS": "ug", "UI": "[iU]", "IU": "[iU]", "U.I": "[iU]",
    "U.I.": "[iU]", "MMOL": "mmol", "MEQ": "meq",
}  # fmt: skip
NUMBER = r"\d+(?:[.,]\d+)*"
AMOUNT = re.compile(
    rf"(?<![A-Z\d\-])({NUMBER}(?: ?- ?{NUMBER})?)\.?\s*"
    r"(MMOL|MEQ|MILIGRAMOS|MICROGRAMOS|GRAMOS?|MCG|MGS|MG|UG|KG|GRS|GR|GM|G|U\.I\.?|"
    r"UI|IU)"
    r"(?![A-Z])\.?"
)
MEASURE = re.compile(
    rf"(?:\b(?:AL|DEL|EN UN|CON UN) )?(?:[<>=+\-]|MENOS DE|NO MENOS DE|MINIMO|"
    rf"APROX\w*)?\s*(?<![A-Z\d]){NUMBER}"
    r"\s*(?:-\s*\d[\d.,]*\s*)?"
    r"(?:%|(?:MILIGRAMOS|MICROGRAMOS|MILLONES(?: DE UNIDADES)?|"
    r"GRAMOS?|MCG|MGS?|UG|KG|GRS?|GM|G|"
    r"U\.I\.?|UI|IU|UFC|ML|L|MEQ|MMOL|NMOL|MUI|MCI|MBQ|GBQ|KBQ|NG|"
    r"(?:DE )?UNIDADES|KCAL|LF|CC|U|M)(?![A-Z]))"
    r"\.?(?:\s*/\s*(?:[\d.,]*\s*)?(?:CAPSULAS?|CAP|TABLETAS?|TAB|DOSIS|ML|MG|G|L|"
    r"P|V|VIAL|AMPOLLA)\b\.?)?(?:\s*(?:P ?/ ?P|P ?/ ?V|V ?/ ?V|W ?/ ?W|W ?/ ?V)\b)?"
)
RATIO = re.compile(r"\(?\b\d+ ?: ?\d+\b\)?|\b\d[\d.,]* ?X ?10\S*(?: ?EXP ?\d+)?")
# A number that is part of the name: vitamin B12, type 3, macrogol 4000.
NAMED = re.compile(
    r"(?:TIPO|SEROTIPO|SEROGRUPO|NO|N|CI|OMEGA|MACROGOL|PEG|POLIETILENGLICOL|"
    r"POLISORBATO|NONOXINOL|VPH|ALFA|BETA|GAMMA|Q|POLOXAMERO|FACTOR|CD|CEPA|VITAMINA|"
    r"TWEEN|DEXTRAN|CARBOMERO|TIPOS)[ \-]?$"
)
NOT_ACTIVE = re.compile(
    r"^OSMOLARIDAD\b|\bOPADRY\b|^(?:CALORIAS|EXCESO|EXCIPIENTES?|SABOR|SABORIZANTE|"
    r"AROMA|COLOR|"
    r"COLORANTE|OPADRY|"
    r"PROSOLV|LACA|ESTEARATO DE MAGNESIO|MAGNESIO ESTEARATO|"
    r"CROSCARMELOSA|CROSPOVIDONA|ALMIDON GLICOLATO|GLICOLATO SODICO DE ALMIDON|"
    r"BUTILHIDROXITOLUENO|BUTILHIDROXIANISOL|METILPARABENO|PROPILPARABENO|"
    r"CELULOSA MICROCRISTALINA|DIOXIDO DE SILICIO|DIOXIDO DE TITANIO|"
    r"AMARILLO|ROJO|AZUL BRILLANTE|EUTANOL|RECUBRIMIENTO)\b"
)
STRAIN = re.compile(
    r"^(?:[(]?(?:CEPA |VIRUS )?.{0,40}?)?\b([AB])\s*/\s*[A-Z .]{3,}\s*/\s*[\w\-]+"
    r"\s*/?\s*(?:19|20)?\d\d"
)
# Where a text goes from one ingredient to the next: "A + B", "A. B" and
# "ACETATO DE CALCIO Y SULFATO DE ALUMINIO".
PIECES = re.compile(
    r"\+|(?<=[A-Z]{2})\. | MAS (?=ACEITE)| Y (?=[A-Z]+(?:AT|IT|UR|XID)O (?:DE )?(?:"
    + "|".join(sorted(METALS))
    + r")\b)"
)
# "PROTEINA PLASMATICA CON AL MENOS 96% DE ALBUMINA HUMANA": the protein it is.
PLASMA_PROTEIN = re.compile(
    r"^PROTEINAS?\b(?!.*(?:FUSION|CONEJO|ANTI))(?=.*(?:PLASM|HUMAN)).{0,70}?"
    r"(ALBUMINA|INMUNOGLOBULINA)"
)
# Radioactive iodine: "YODURO DE SODIO (131I)" is not the salt of the diet.
RADIOIODINE = re.compile(
    r"\b(?:YODO|IODO|I) ?-? ?(12[35]|131)\b|\b(12[35]|131) ?-?I(?:\b|(?=EQUIV))"
)
MOLYBDENUM_99 = re.compile(r"\b99 ?-?MO\b|\bMO ?-? ?99\b")
SMALL = frozenset(
    "DE DEL Y EN CON LA EL LAS LOS A AL O POR PARA E".split()  # noqa: SIM905
)
# Names the CUM writes in too many ways to list them one by one.
FAMILIES = (
    (re.compile(r"^OXIGENO"), "OXIGENO"),
    # "PROTEINA S" and "PROTEINAS" have the same letters.
    (re.compile(r"^PROTEINA S$"), "PROTEINA S HUMANA"),
    (re.compile(r"^(?!.*(?:GAMMA|DELTA|MIXT)).*TOCO ?FER"), "ALFA TOCOFEROL"),
    (re.compile(r"^(?=.*HIOSC?IN)(?=.*BUTIL)"), "BUTILBROMURO DE HIOSCINA"),
    (re.compile(r"^(?!.*(?:ALFA|BETA)).*ERITROPOYETINA"), "ERITROPOYETINA"),
    (re.compile(r"^(?:ALCO\w* ?)?ETILICO"), "ALCOHOL ETILICO"),
    (re.compile(r"\b[YI]?ODO ?-?PO(?:LI)?VI|YODO POVIDONA"), "YODOPOVIDONA"),
    (re.compile(r"\bGI+N[KG]+O"), "EXTRACTO DE GINKGO BILOBA"),
    (
        re.compile(r"^(?=.*HIERRO)(?=.*POLIMALTOS)"),
        "HIDROXIDO DE HIERRO III POLIMALTOSADO",
    ),
    (
        re.compile(r"^ACIDOS (?:GRASOS )?(?:POLI\w*SATURADOS )?OMEGA[ -]?3$"),
        "OMEGA 3",
    ),
)
ONE_VITAMIN = re.compile(
    r"^(VITAMINA [A-Z]\d*)\b(?!.*\b(?:VITAMINA [A-Z]|[ADEK]\d*\b))"
)
VITAMINS = {
    "TIAMINA": "B1", "RIBOFLAVINA": "B2", "PIRIDOXINA": "B6",
    "CIANOCOBALAMINA": "B12", "HIDROXOCOBALAMINA": "B12", "NICOTINAMIDA": "B3",
    "NIACINAMIDA": "B3", "ACIDO ASCORBICO": "C", "RETINOL": "A",
    "COLECALCIFEROL": "D3", "ERGOCALCIFEROL": "D2",
}  # fmt: skip
VITAMIN = re.compile(
    r"\bVIT(?:AMINA)?[. ]*(?:(B)[ \-]*(\d+)|([ACE])|([DK])(?:[ \-]?(\d))?)\b"
)
# Beginnings of chemical names: never a word of their own when words are glued.
PREFIXES = frozenset(
    """
    ACETIL METIL ETIL BUTIL BENZOIL BENCIL DIMETIL DIETIL TRIMETIL PROPIL FENIL
    ISOPROPIL HIDROXI CARBOXI POLI GLICERIL LAURIL
    """.split()  # noqa: SIM905
)
ENDINGS = (
    "DICLORHIDRATO", "CLORHIDRATO", "BROMHIDRATO", "MONOHIDRATO", "DIHIDRATO",
    "TRIHIDRATO", "MALEATO", "FUMARATO", "SUCCINATO", "TARTRATO", "MESILATO",
    "BESILATO", "ACETATO", "SULFATO", "CITRATO", "HEMIHIDRATO", "USP", "HCL",
    "COMO", "CALCICO", "MAGNESICO", "MAGNESICA", "MICRONIZADO", "MICRONIZADA",
    "SODICA", "SODICO", "POTASICO",
    "CALCICA", "BASE", "DICLORURO",
)  # fmt: skip
GLUE = frozenset("A DE MG G MCG UG UI AL EN CON Y".split())  # noqa: SIM905
# A second sentence with one of these words does not name another ingredient.
ABOUT = frozenset(
    [
        "VITAMINA",
        "SINTETICA",
        "VIVO",
        "VIVOS",
        "ATENUADO",
        "TIPO",
        "MICRO",
        "CONTIENE",
        "EXCESO",
        "AJUSTE",
        "CEPA",
        "FORMA",
        "HUMANO",
        "RECOMBINANTE",
        "MINIMO",
        "DERIVADO",
        "ELECTROLITOS",
        "ES",
        "QUE",
        "EXCIPIENTES",
        "COMPOSICION",
        "ACTIVIDAD",
    ]
)
# Names that change with the letter after them.
LETTERED = frozenset({"PENICILINA", "POLIMIXINA", "ANFOTERICINA", "MITOMICINA"})
# Names that say little without the word after them.
KINDS = frozenset({"INSULINA", "INTERFERON", "INMUNOGLOBULINA"})
GROUPS = frozenset({"AMINOACIDOS", "VITAMINAS", "MINERALES", "ELECTROLITOS"})
# Words of an equivalence that count or describe, and name no substance.
NO_SUBSTANCE = SMALL | frozenset(
    """
    DOSIS UNIDAD UNIDADES INTERNACIONALES INTERNACIONAL TABLETA TABLETAS CAPSULA
    CAPSULAS VIAL VIALES AMPOLLA AMPOLLAS ML SPRAY INHALACION INHALACIONES
    APLICACION PULVERIZACION DISPARO CADA FRASCO SOBRE PARCHE UNA UN TOTAL DESPUES
    RECONSTITUCION
    """.split()  # noqa: SIM905
)
# What a substance is counted as, when the text names the substance first.
CLASSES = frozenset(
    "FRACCION FLAVONOIDE FLAVONOIDES FLAVONOICA GLUCOSIDOS TOTALES".split()  # noqa: SIM905
)
# The four letters that tell a biosimilar in the United States: "-CBQV".
BIOSIMILAR = re.compile(r"(?<=MAB|TIM|EPT)-[A-Z]{4}$")
ANTIBODY_PIECES = re.compile(
    r"^FRAGMENTOS? (?:F\S* ?2? )?(?:DE |DEL )?(?:LAS? )?(?=INMUNOGLOBULINA)"
)
# The code a maker gives to an extract or a molecule: "PY102", "TAK-390 MR".
# An isotope, "I-131", looks the same and stays.
CODE = re.compile(
    r"(?<!GRUPO)(?<!TIPO) "
    r"(?!(?:MV|I|TC|LU|GA|RA|SM|TL|Y|XE|IN|CR|P|SR|ZR|CU|F|E|CI|CRM|MDX)-?\d)"
    r"[A-Z]{1,4}-?\d{3,}(?:NF|USP)?(?: [A-Z]{2})?$"
)
# How the substance was prepared, when it closes the name.
STATE = re.compile(r"(?:SEC|PURIFICAD|ADSORBID|CONCENTRAD)[OA]S?")
WORDS_OF_A_NAME = 10
# A word in this many registrations or fewer may be a misspelling of one in
# at least that many. These are the real words that look like another.
RARE, COMMON = 2, 20
# In a word shorter than this, one letter tells medicines apart: "TACRINA" is not
# "TAURINA". Only these are corrected there; a medicine goes in the overrides.
SHORT = 9
PLAIN_WORDS = (
    SALTS
    | CATIONS
    | METALS
    | METAL_ADJECTIVES
    | frozenset(
        """
        ACTIVO ALCOHOL ANHIDRA ANHIDRO ANTIGENO ASCORBICO BILOBA CELULOSA CITRICO
        COMPLEJO CONTIENE DESECADO DIOXIDO ELEMENTAL ESTERIL ETILICO EXTRACTO
        GLICERILO GRAGEA GRANULOS HEPATITIS HIDROXIDO HUMANA MILLONES NUCLEO
        OXIGENO PELLETS QUELATO REFINADO SODICA SOLUCION TOXOIDE VITAMINA
        """.split()  # noqa: SIM905
    )
)
# From this length on, a rare word may also be two letters away. In shorter ones
# two letters tell medicines apart: "CEFTAROLINA" is not "CEFAZOLINA".
LONG = 13
NOT_A_TYPO = frozenset(
    """
    ALFENTANILO BENZILO BISULFITO POLIMIXINAB TEBENTAFUSP CEFALOZINA CELULASA CETILICO
    CISTINA GLICERICO GLUCONA
    HOMATROPINA INULINA LACTONA MANGANESIO METIMAZOL MOLIBDANO NEFAZOLINA
    PROTAMINA RETINILO SULFITO TIROXINA DINITRATO ACETONICO BSULFATO
    HIDROXICLORURO DIMETICONA ACTIVADOR INACTIVADOR POTENCIAL
    """.split()  # noqa: SIM905
)
KNOWN = (
    NOT_A_TYPO | SALTS | CATIONS | METALS | METAL_ADJECTIVES | frozenset(SALT_SYNONYMS)
)


def plain(text: str) -> str:
    """The text in capitals, without accents or extra spaces."""
    text = re.sub(r"[º°]", " ", text).replace("µ", "U")
    decomposed = unicodedata.normalize("NFKD", text)
    letters = "".join(char for char in decomposed if not unicodedata.combining(char))
    letters = re.sub(r"[\u2010-\u2015\u2212]", "-", letters.upper())
    letters = re.sub(r"[\"“”\u2018\u2019\u00b4`|®™©†#]", " ", letters)
    return " ".join(letters.split())


def squash(text: str) -> str:
    """Only the letters and digits: what texts that read the same share."""
    return re.sub(r"[^A-Z0-9]", "", plain(text))


@dataclass(frozen=True)
class Split:
    """What a text of the CUM says about an active ingredient.

    `name` is the ingredient without its salt. `declared` and `reference`
    are the two sides of an equivalence, without amounts; `reference` is
    empty when the text gives none. Amounts are the ones written in the
    text, with the side each belongs to in `amount_of`.
    """

    name: str
    declared: str
    salt: str
    reference: str
    stated_amount: str = ""
    stated_unit: str = ""
    amount_of: str = ""
    flag: str = ""
    note: str = ""


class Reader:
    """Reads texts with the words the rest of the CUM uses.

    `vocabulary` counts how many registrations use each word.
    """

    def __init__(self, vocabulary: Mapping[str, int]) -> None:
        self.vocabulary = vocabulary
        # The common words by each of their spellings with one letter less, to
        # find the ones near a rare word without going through them all.
        self._near: dict[str, set[str]] = {}
        self._long: dict[str, list[str]] = {}
        for word, registrations in vocabulary.items():
            if registrations >= COMMON and len(word) >= 6:
                for shape in _shapes(word):
                    self._near.setdefault(shape, set()).add(word)
                if len(word) >= LONG - 2:
                    self._long.setdefault(word[0], []).append(word)

    def read(self, text: str) -> Split:
        whole, wrong = self._normal(text)
        split = self._read(whole)
        if wrong and not split.flag:
            note = "El CUM escribe " + ", ".join(wrong)
            return replace(split, flag="typo", note=note)
        return split

    def salt_beside(self, text: str, name: str) -> str:
        """The salt written next to `name` in a text, for when `read` finds none.

        "ESOMEPRAZOL MAGNESICO TRIHIDRATO 22.5% CON CUBIERTA" says it among words
        about the product. A mixture, or a text with two salts, gives none.
        """
        names = set(re.findall(r"[A-Z]+", plain(name)))
        if names & (METALS | SALTS | SUGARS) or plain(text).startswith("MEZCLA"):
            return ""
        stems = {word[:6] for word in names - ABOUT if len(word) >= 6} - {"VITAMI"}
        left = self._normal(text)[0]
        equivalent = EQUIVALENT.search(left)
        left = left[: equivalent.start()] if equivalent else left
        words = [
            SALT_SYNONYMS.get(word, word) for word in re.findall(r"[A-Z]+|\+", left)
        ]
        found: list[tuple[int, str]] = []
        for index, word in enumerate(words):
            acid = ACID_OF.get(word) == plain(name)
            if word not in SALTS | CATIONS and (
                acid or any(stem in word for stem in stems)
            ):
                found.append((index, _beside(words, index)))
        salts = {salt for _, salt in found}
        if len(salts) > 1:
            between = words[found[0][0] : found[-1][0]]
            if {"+", "Y", "MAS"} & set(between):
                # "ACIDO ASCORBICO 218 MG + ASCORBATO DE SODIO 317 MG"
                return ""
        salts.discard("")
        if not salts:
            alone = re.search(r"\bSAL (?:MONO ?-?)?(?:DE )?([A-Z]{5,})", left)
            word = SALT_SYNONYMS.get(alone[1], alone[1]) if alone else ""
            salts = {word} & CATIONS
        salt = salts.pop() if len(salts) == 1 else ""
        # "BUTILBROMURO DE HIOSCINA" is not a bromide of something else.
        return "" if any(word in squash(name) for word in salt.split()) else salt

    def _normal(self, text: str) -> tuple[str, list[str]]:
        """The text in the words of the CUM, and the misspelled words it had."""
        whole = DOTTED.sub(lambda match: match[0].replace(".", ""), plain(text))
        whole = re.sub(
            r"(?<=\d\.) (?=\d{3}\b|\d{1,2} ?(?:MG|MCG|G)(?:\b|EQ))", "", whole
        )
        whole = re.sub(r"(?<=\d)'(?=\d{3})", ".", whole)
        whole = re.sub(r"(?<=%) ?(?:CU|ZN|FE|MG|CA|MN)\b", "", whole)
        whole = GLUED_WATER.sub(" ", GLUED_WATER.sub(" ", whole))
        whole = self._unglue(whole).replace("DIHITRATO", "DIHIDRATO")
        whole = re.sub(r"\b([A-Z]{2,8})[ -]([A-Z]{4,})\b", _salt_in_two, whole)
        whole = re.sub(r"[A-Z]{5,}", self._in_spanish, whole)
        wrong: list[str] = []

        def right(match: re.Match[str]) -> str:
            word = match[0]
            found = self._correct(word)
            if (
                word[-1] in "SAO"
                and found[-1] in "SAO"
                and word.rstrip("S")[:-1] == found.rstrip("S")[:-1]
                and found not in SALTS | METAL_ADJECTIVES
            ):
                # Another gender or number is no misspelling, except in a salt.
                return word
            if found.rstrip("AEO") != word.rstrip("AEO") and word[1:] != found:
                wrong.append(word)
            return found

        whole = re.sub(r"[A-Z]{7,}", right, whole)
        if "CEFUROXIMA ACETIL" in whole:
            wrong.append("ACETIL")
            whole = whole.replace("CEFUROXIMA ACETIL", "CEFUROXIMA AXETIL")
        return whole, wrong

    def _in_spanish(self, match: re.Match[str]) -> str:
        """The Spanish spelling of an English word, when the CUM uses it far more."""
        word = match[0]
        if word in ENGLISH:
            return ENGLISH[word]
        floor = max(COMMON, 5 * self.vocabulary.get(word, 0))
        if word.startswith("STREPTO") and self.vocabulary.get("E" + word, 0) >= COMMON:
            return "E" + word
        for ending, spanish in ENGLISH_ENDINGS:
            if word.endswith(ending):
                found = word.removesuffix(ending) + spanish
                if found in SALTS or self.vocabulary.get(found, 0) >= floor:
                    return found
        return word

    def _correct(self, word: str) -> str:
        """The common word one letter away from a rare one, or the word itself."""
        if word in KNOWN:
            return word
        for salt in LONG_SALTS:
            if _one_letter(word, salt):
                return salt
        if self.vocabulary.get(word, 0) > RARE:
            return word
        near = {
            other
            for shape in _shapes(word)
            for other in self._near.get(shape, ())
            if _one_letter(word, other)
        }
        found = sorted(near, key=lambda other: (-self.vocabulary[other], other))
        if len(word) < SHORT and not {word, *found[:1]} & PLAIN_WORDS:
            return word
        if not found and len(word) >= LONG:
            found = self._two_letters(word)
        if not found or (
            len(found) > 1
            and self.vocabulary[found[0]] < 20 * self.vocabulary[found[1]]
        ):
            return word
        return found[0]

    def _two_letters(self, word: str) -> list[str]:
        """The only common word two letters away from a long one."""
        found = [
            other
            for other in self._long.get(word[0], ())
            if abs(len(other) - len(word)) <= 2 and _distance(word, other) == 2
        ]
        return found if len(found) == 1 else []

    def _read(self, whole: str) -> Split:
        whole = VITAMIN.sub(_vitamin, whole)
        whole = re.sub(
            r"\b\d\d? ?- ?(?=(?:FOSF|VALER|PROPION|ACET|BUTIR|BENZO)ATO)",
            " ",
            CARRIER.sub(" ", whole),
        )
        whole = re.sub(
            r"METRONIDAZOL (?:DE )?BENZOILO?\b|BENZOIL[ -]?METRONIDAZOL",
            "BENZOATO DE METRONIDAZOL",
            whole,
        )
        strain = STRAIN.search(whole)
        if strain and "PROTEINA" not in whole:
            return Split(
                f"VIRUS DE LA INFLUENZA {strain[1]}", _tidy(whole), "", "",
                note="Cepa de la vacuna",
            )  # fmt: skip
        protein = PLASMA_PROTEIN.search(whole)
        if protein:
            amounts = _amounts(whole, "")
            return Split(f"{protein[1]} HUMANA", _strip(whole), "", "", *amounts)
        iodine = RADIOIODINE.search(whole)
        if iodine:
            rest = re.sub(r"\bNA\b", " ", RADIOIODINE.sub(" ", whole))
            whole = rest if re.search(r"[A-Z]{5}", _strip(rest)) else whole
        left, right = self._sides(whole)
        amounts = _amounts(left, right)
        declared, inside = _clean(left)
        reference, _ = _clean(right)
        if set(reference.split()) <= NO_SUBSTANCE:
            reference = ""
        form = FORM.search(left)
        if form and declared and not inside and not re.search(r"\+| Y ", form[1]):
            inside = _strip(form[1])
        described = f"{declared} {inside}" if declared else whole
        if NOT_ACTIVE.search(described) and reference not in ELEMENTS:
            return Split("", declared or _tidy(whole), "", "", flag="not_active")
        found = self._name(declared, reference, inside)
        if iodine and found.name and " I-1" not in found.name:
            found = replace(found, name=f"{found.name} I-{iodine[1] or iodine[2]}")
        if found.name.startswith("MOLIBDATO DE SODIO") and MOLYBDENUM_99.search(whole):
            found = replace(found, name="MOLIBDATO DE SODIO MO-99")
        split = replace(found, stated_amount=amounts[0], stated_unit=amounts[1],
                        amount_of=amounts[2])  # fmt: skip
        return self._judge(split, whole)

    # The two sides ---------------------------------------------------------------

    def _unglue(self, text: str) -> str:
        text = re.sub(r"(?<=[A-Z]{2})(?=E?QUIVA)(?<!E)", " ", text)
        text = re.sub(r"\b(DEL?)(?=(?:" + LONG_METALS + r")\b|EQUIV)", r"\1 ", text)
        text = re.sub(r"\b(DE)(?=(?:" + LONG_METALS + r")EQUIV)", r"\1 ", text)
        # "EXTRACTOSECODEMELISA", "VIRUSDE POLIOMIELITIS", "CERTOLIZUMABPEGOL".
        text = re.sub(r"\bEXTRACTO ?SECO ?DE ?(HOJAS ?DE ?)?(?=[A-Z]{4})", _dry, text)
        text = re.sub(r"\bDETORONJIL\b", "DE TORONJIL", text)
        text = re.sub(r"\bVIRUSDE", "VIRUS DE", text)
        text = re.sub(r"(?<=[A-Z]{4}(?:MAB|ASA))(?=(?:PEGOL|ALFA|BETA)\b)", " ", text)
        text = re.sub(r"\bVITAMIN (?=[ABCDEK]\d*\b)", "VITAMINA ", text)
        text = re.sub(
            r"\bVITAMINA(?=[ABCDEK](?:\b|\d|COMO|ACETATO|PALM))", "VITAMINA ", text
        )
        text = re.sub(r"\b([A-Z]+IC)O? ACID\b", r"ACIDO \1O", text)
        text = re.sub(
            r"\bA(?=(?:SODIO|POTASIO|CALCIO|HIERRO|ZINC|MAGNESIO|YODO)\b)", "A ", text
        )
        text = re.sub(r"(?<=\bZINC)(?=\d)", " ", text)
        text = re.sub(r"\bCEPA(?=[AB] ?/)", "CEPA ", text)
        text = re.sub(r"\b(VITAMINA [AE])(?=COMO|ACETATO|PALM)", r"\1 ", text)
        text = re.sub(r"(?<=[A-Z]{5})(?=(?:U\.S\.P|B\.P|C\.D|D\.C|N\.F)\b)", " ", text)
        text = re.sub(
            r"(?<=[A-Z]{6})(?=\d{1,3}\b)|(?<=\bAL)(?=\d)|(?<=\bDEL)(?=\d)", " ", text
        )
        text = re.sub(r"(?<=\d)(?=(?:MG|MCG|UG|G|UI)?E[QC]\w{0,3}VAL)", " ", text)
        text = re.sub(r"(?<=[A-Z]{4})(?=\d+[.,]?\d* ?(?:MG|MCG|G|%|UI)\b)", " ", text)
        text = re.sub(r"(?<=[A-Z][A-Z)%])\.(?=[A-Z(])", ". ", text)
        text = re.sub(r"\b(VITAMINA D3)(?=\d{3})", r"\1 ", text)
        text = re.sub(
            r"(?<=[A-Z]{6})(?<!TEBENTAF)(?=(?:USP|BP)\b)|(?<=POLVO)(?=\d)", " ", text
        )
        text = re.sub(r"\b(ALFA|BETA)[ -]?(\d) ([AB])\b", r"\1 \2\3", text)
        text = re.sub(r"\b(USP|BP|EP|NF)(?=\d|BASE|MICRO)", r"\1 ", text)
        text = re.sub(r"(?<=\d)(MG|MCG|UG|G|UI)(?=DE [A-Z])", r"\1 ", text)
        return re.sub(r"[A-Z]{6,}", lambda match: self._parts(match[0]), text)

    def _parts(self, word: str) -> str:
        """The words glued in `word`, or `word` itself.

        Each part is a word that many more registrations use than the glued
        one, so a real word is not taken apart.
        """
        if word in NOT_A_TYPO:
            return word
        if word.endswith("USP") and word[:-3] in SALTS:
            return f"{word[:-3]} USP"
        for salt in SALTS:
            if word.startswith(salt + "DE") and len(word) > len(salt) + 7:
                return f"{salt} DE {self._parts(word[len(salt) + 2 :])}"
        floor = max(5, 5 * self.vocabulary.get(word, 0))
        best: dict[int, tuple[int, list[str]]] = {0: (0, [])}
        for end in range(1, len(word) + 1):
            for start in range(end):
                if start not in best:
                    continue
                part = word[start:end]
                if part in GLUE:
                    cost = 3
                elif (
                    len(part) < 4
                    or part in PREFIXES
                    or self.vocabulary.get(part, 0) < floor
                ):
                    continue
                else:
                    cost = 2 if len(part) < 6 else 1
                total = best[start][0] + cost
                if end not in best or total < best[end][0]:
                    best[end] = (total, [*best[start][1], part])
        parts = best.get(len(word), (0, [word]))[1]
        if parts == ["DE", parts[-1]]:
            return " ".join(parts)
        if len(parts) == 1 and self.vocabulary.get(word, 0) < 5:
            # A name no other text uses, with its salt: "DIFENOXILATOCLORHIDRATO".
            for ending in ENDINGS:
                if word.endswith(ending) and len(word) - len(ending) >= 6:
                    return f"{self._parts(word[: -len(ending)])} {ending}"
        if (
            parts[0] in ("G", "A")
            and len(parts) > 2
            and (parts[0] == "A" or parts[1] in GLUE)
            and not (parts[-1] == "BASE" or WATER.match(parts[-1]))
        ):
            # "GALACTOSA" is not "G A LACTOSA".
            return word
        if all(len(part) < 6 for part in parts):
            return word
        return " ".join(parts)

    @staticmethod
    def _sides(text: str) -> tuple[str, str]:
        text = HEAD.sub("", HEAD.sub("", text))
        match = EQUIVALENT.search(text)
        if match:
            left, right = text[: match.start()], text[match.end() :]
            again = EQUIVALENT.search(right)
            right = right[: again.start()] if again else right
            if not _tidy(left):
                return right, ""
            return left, right
        match = AS.search(text)
        if match:
            left, right = text[: match.start()], text[match.end() :]
            only = re.sub(r"VITAMINA \w+", "", _strip(right)).split()
            words = {SALT_SYNONYMS.get(word, word) for word in only}
            if _strip(left):
                if words and (words <= CLASSES | SMALL or "SOLVATO" in words):
                    # "DIOSMINA COMO FRACCION FLAVONOIDE"
                    return left, ""
                if words and words <= SALTS | CATIONS:
                    # "VENLAFAXINA COMO CLORHIDRATO"
                    return f"{_strip(left)} {' '.join(only)}", ""
                if words <= ELEMENTS:
                    # "FUMARATO FERROSO (COMO HIERRO)", "TIAMINA COMO VITAMINA B1"
                    return left, right
            # "LISINOPRIL (COMO LISINOPRIL DIHIDRATO)": what is in the product
            # comes second.
            return (right, left) if _tidy(left) else (right, "")
        return text, ""

    # The name --------------------------------------------------------------------

    def _name(self, declared: str, reference: str, inside: str) -> Split:
        name, salt = self._without_salt(declared)
        if "COLISTIMET" in name:
            # Not a salt of the colistin that many texts give as its equivalence.
            return Split("COLISTIMETATO DE SODIO", declared, "", reference)
        if name in ELEMENTS and re.search(r"(?:AT|IT|UR|XID)O\b", inside):
            # "CALCIO (CARBONATO DE CALCIO)": the compound is the ingredient.
            whole = inside if len(inside.split()) > 1 else f"{inside} DE {name}"
            name, salt = self._without_salt(whole)
            inside = ""
        if re.fullmatch(r"L|LEVO|LEVOGIR[OA]", inside) or re.search(
            r"LEVOGIR[OA]$", name
        ):
            # "BUPIVACAINA (L)", when the CUM also has "LEVOBUPIVACAINA".
            levo = "LEVO" + re.sub(r" ?LEVOGIR[OA]$", "", name)
            name = levo if self.vocabulary.get(levo) else name
        name = re.sub(r"^(VITAMINA ([A-Z])) \2-\d+", r"\1", name)
        precise = re.search(r"\bVITAMINA (D[23])\b", f"{inside} {reference}")
        if name == "VITAMINA D" and precise:
            name = f"VITAMINA {precise[1]}"
        vitamin = ONE_VITAMIN.match(name)
        if vitamin:
            salt = salt or self._salt_inside(name, name[vitamin.end() :])
            name = vitamin[1]
        if not salt and inside:
            salt = self._salt_inside(name, inside)
        if not reference:
            return Split(self._usual(name), declared, salt, "")
        reference = " ".join(
            next((own for own in name.split() if _one_letter(word, own)), word)
            if len(word) >= 7 and word not in KNOWN and self._known(word) < COMMON
            else word
            for word in reference.split()
        )
        base, other = self._without_salt(reference)
        words = base.split()
        if name in ELEMENTS and len(words) > 1 and _compound(words) == base:
            # "ZINC (EQUIVALENTE A 17 MG DE OXIDO DE ZINC)"
            return Split(base, declared, "", reference)
        if words and set(words) <= ELEMENTS | {"II", "III", "DE"}:
            return Split(self._usual(name), declared, salt, reference)
        if not declared or re.fullmatch(r"[A-Z]{1,4}[ -]*\d{2,}(?: [A-Z]{2})?", name):
            return Split(self._usual(base), reference, other or salt, "")
        if squash(self._usual(name)) == squash(self._usual(base)) or _related(
            name, base
        ):
            # An extract stays an extract: what it is measured by is not its name.
            if re.match(r"(?:EXTRACTO|TINTURA|ACEITE)\b", name) or not base:
                return Split(self._usual(name), declared, salt, reference)
            if (base in LETTERED and re.fullmatch(base + r" [A-Z]", name)) or (
                base in KINDS and name.startswith(base + " ")
            ):
                # "PENICILINA G EQUIVALENTE A PENICILINA"
                return Split(self._usual(name), declared, salt or other, reference)
            best = max(
                (name, base),
                key=lambda text: (self._known(text) >= 5, -len(text.split()),
                                  self._known(text), text == base),
            )  # fmt: skip
            return Split(self._usual(best), declared, salt or other, reference)
        return Split(self._usual(name), declared, salt, reference)

    def _known(self, name: str) -> int:
        """How well the CUM knows the least used word of a name."""
        words = [word for word in re.findall(r"[A-Z]+", name) if word not in SMALL]
        return min((self.vocabulary.get(word, 0) for word in words), default=0)

    @staticmethod
    def _usual(name: str) -> str:
        for family, usual in FAMILIES:
            if family.search(name):
                name = usual
        name = ANTIBODY_PIECES.sub("", BIOSIMILAR.sub("", CODE.sub("", name)))
        # An acid with its letter in another place, and the usual amino acids.
        name = re.sub(r"^(?:L[- ]?ACIDO|ACIDO L[- ])(?=[ A-Z])", "ACIDO ", name)
        bare = re.sub(r"^L ?- ?|^L ", "", name)
        if bare.split()[:1] and bare.split()[0] in AMINO_ACIDS:
            name = bare
        name = " ".join(name.split())
        twice = re.fullmatch(r"(.{5,}?) (?:DE )?\1", name)
        name = twice[1] if twice else name
        synonym = re.match(r"^(.{4,}?) (?:VITAMINA )?[BCD]\d*$", name)
        if synonym and synonym[1] in VITAMINS:
            name = synonym[1]
        return name

    @staticmethod
    def _salt_inside(name: str, inside: str) -> str:
        words = [SALT_SYNONYMS.get(word, word) for word in inside.split()]
        if 1 < len(words) <= 4 and words[-1] in CATIONS and _related(name, inside):
            return words[-1]
        if len(words) == 1 and words[0] in CATIONS:
            return words[0]
        if any(word in SALTS for word in words[:1] + words[-1:]):
            return " ".join(
                word for word in words if word in SALTS | CATIONS and word != name
            )
        return ""

    @staticmethod
    def _without_salt(text: str) -> tuple[str, str]:
        text = re.sub(r"\b[LD]L?-(?=[A-Z]+ATO\b)|^L[ -](?=[A-Z]+ATO DE )", "", text)
        words = [SALT_SYNONYMS.get(word, word) for word in text.split()]
        if not words:
            return "", ""
        if len(words) == 1 and words[0] in ACID_OF:
            return ACID_OF[words[0]], ""
        if len(words) > 2 and words[-1] == "ACIDO" and words[-2] in SALTS:
            # "CLEBOPRIDA MALEATO ACIDO"
            words.pop()
        if len(words) == 2 and words[0] in METALS and words[1] in ACID_OF:
            words.reverse()
        if len(words) == 2 and words[0] in METAL_ADJECTIVES and words[1] in SALTS:
            words.reverse()
        if set(words) & {"DIMETIL", "BENCILO", "LAURIL"} and set(words) & SALTS:
            # What looks like a salt here is half of the name.
            return " ".join(words), ""
        if (
            len(words) == 2
            and words[0] not in ACID_OF
            and re.search(r"(?:AT|IT|UR|XID)O$", words[0])
            and words[1] in METAL_OF
        ):
            return f"{words[0]} DE {METAL_OF[words[1]]}", ""
        if (
            len(words) > 2
            and words[-2] == "DE"
            and words[-1] in METALS | CATIONS
            and words[-1] != "PLATA"
        ):
            # "CONDROITINA SULFATO DE SODIO", "LEVOTIROXINA DE SODIO"
            if words[-3] in SALTS and len(words) > 3:
                words = [*words[:-2], words[-1]]
            elif len(words) == 3 and not re.search(
                r"(?:AT|IT|UR|XID)O$|^(?:ACIDO|SULFUR|LEVADURA)", words[0]
            ):
                words = [words[0], words[-1]]
        adjectives = [word for word in words[1:] if word not in SMALL]
        if words[0] in SALTS and adjectives and set(adjectives) <= METAL_ADJECTIVES:
            return " ".join(words), ""
        acid = ACID_OF.get(words[0])
        if acid and len(words) > 1:
            rest = [word for word in words[1:] if word not in SMALL]
            if rest and all(word in METALS | CATIONS | SALTS for word in rest):
                return acid, _cation(" ".join(rest))
        # An inorganic compound, in one order: "SODIO CLORURO" is "CLORURO DE SODIO".
        metals = [word for word in words if word in METALS]
        if metals and _compound(words):
            return _compound(words), ""
        salts: list[str] = []
        if words[0] in SALTS and len(words) > 1:
            end = 1
            while end < len(words) and words[end] in SALTS | CATIONS | {"SODIO"}:
                end += 1
            rest = words[end:]
            if rest and rest[0] in ("DE", "DEL"):
                rest = rest[1:]
            if rest:
                salts, words = words[:end], rest
        while len(words) > 1 and (
            words[-1] in SALTS | CATIONS
            or (
                words[-1] in ("SODIO", "POTASIO", "CALCIO", "MAGNESIO")
                and words[0] not in METALS | {"ACIDO"}
            )
        ):
            if len(words) > 2 and (
                words[-2] in ("DE", "Y") or (words[-2] == "CON" and words[-1] in METALS)
            ):
                break
            if all(len(word) < 3 for word in words[:-1]):  # "L- ARGININA"
                break
            salts.append(words.pop())
        return " ".join(words), _in_order(salts)

    # The verdict -------------------------------------------------------------------

    def _judge(self, split: Split, whole: str) -> Split:
        name = split.name
        problem = ""
        if not re.search(r"[A-Z]{3}", name):
            problem = "No queda ningún nombre al quitar cantidades y sales"
        elif sum(word not in SMALL for word in name.split()) > WORDS_OF_A_NAME:
            problem = "El texto describe el producto, no solo la sustancia"
        elif name in SALTS | METAL_ADJECTIVES | {"SALES", "ACIDO", "EXTRACTO", "VIAL"}:
            problem = "El texto solo nombra la sal"
        if problem:
            return replace(split, name="", flag="unclear", note=problem)
        several = name if name in GROUPS else self._several(whole)
        if several:
            return replace(split, name="", flag="groups",
                           note="Nombra varios principios: " + several)  # fmt: skip
        vitamin = VITAMINS.get(name)
        written = {"".join(found) for found in VITAMIN.findall(whole)}
        written &= set(VITAMINS.values())
        if vitamin and written and vitamin not in written:
            return replace(
                split, name="", flag="contradiction",
                note=f"{name} es la vitamina {vitamin}, y el texto dice "
                + ", ".join(sorted(written)),
            )  # fmt: skip
        return split

    def _several(self, whole: str) -> str:
        """The ingredients of a text that names more than one."""
        left = re.sub(r"\([^()]*(?:\)|$)", " ", self._sides(whole)[0])
        tail = TAIL.search(left)
        if tail and _tidy(left[: tail.start()]):
            left = left[: tail.start()]
        names: dict[str, str] = {}
        for index, part in enumerate(re.split(PIECES, left)):
            declared = _strip(part)
            name = self._usual(self._without_salt(declared)[0]) if declared else ""
            if (
                re.search(r"[A-Z]{4}", name)
                and name not in SALTS | METAL_ADJECTIVES
                and not set(name.split()) & ABOUT
                and (not index or self._known(name) >= 10)
            ):
                names.setdefault(squash(name), name)
        return "; ".join(names.values()) if len(names) > 1 else ""


def _shapes(word: str) -> set[str]:
    return {word, *(word[:place] + word[place + 1 :] for place in range(len(word)))}


def _distance(word: str, other: str) -> int:
    """How many letters are added, missing or changed between two words."""
    row = list(range(len(other) + 1))
    for i, letter in enumerate(word, 1):
        before, row[0] = row[0], i
        for j, wanted in enumerate(other, 1):
            before, row[j] = (
                row[j],
                min(row[j] + 1, row[j - 1] + 1, before + (letter != wanted)),
            )
    return row[-1]


def _one_letter(word: str, other: str) -> bool:
    """Whether one letter is added, missing, changed or swapped."""
    short, long = sorted((word, other), key=len)
    if short == long or len(long) - len(short) > 1:
        return False
    start = 0
    while start < len(short) and short[start] == long[start]:
        start += 1
    if len(short) < len(long):
        return short[start:] == long[start + 1 :]
    return short[start + 1 :] == long[start + 1 :] or (
        short[start : start + 2] == long[start : start + 2][::-1]
        and short[start + 2 :] == long[start + 2 :]
    )


def vocabulary(texts: Iterable[tuple[str, int]]) -> dict[str, int]:
    """How many registrations use each word of the texts."""
    counts: dict[str, int] = {}
    for text, registrations in texts:
        for word in set(re.findall(r"[A-Z]+", plain(text))):
            counts[word] = counts.get(word, 0) + registrations
    return counts


# Pieces ------------------------------------------------------------------------


def _dry(match: re.Match[str]) -> str:
    return "EXTRACTO SECO DE HOJAS DE " if match[1] else "EXTRACTO SECO DE "


def _salt_in_two(match: re.Match[str]) -> str:
    """ "ETIL SUCCINATO" as the one word it is."""
    joined = match[1] + match[2]
    known = joined in SALTS | CATIONS or joined in SALT_SYNONYMS
    return joined if known and match[1] not in SMALL else match[0]


def _vitamin(match: re.Match[str]) -> str:
    return "VITAMINA " + "".join(group for group in match.groups() if group)


def _cation(word: str) -> str:
    return {
        "SODIO": "SODICO", "POTASIO": "POTASICO", "CALCIO": "CALCICO",
        "MAGNESIO": "MAGNESICO",
    }.get(word, word)  # fmt: skip


def _in_order(salts: list[str]) -> str:
    """The words of a salt, each once, with the cation at the end."""
    order = dict.fromkeys(_cation(word) for word in salts)
    return " ".join(sorted(order, key=lambda word: (word in CATIONS, word)))


def _beside(words: list[str], index: int) -> str:
    """The salt that comes right after the word at `index`, or right before it."""
    salt: list[str] = []
    after = words[index + 1 :]
    while after:
        if after[0] in ("DE", "SAL"):
            after = after[1:]
        if not after or _cation(after[0]) not in SALTS | CATIONS:
            break
        salt.append(after[0])
        after = after[1:]
    if {"HIDROGENO", "HIDROGENADO"} & set(after[:2]):
        # "CLOPIDOGREL SULFATO DE HIDROGENO" is the bisulfate, not the sulfate.
        return ""
    if not salt and index > 1 and words[index - 1] == "DE":
        salt = [word for word in words[index - 2 : index - 1] if word in SALTS]
    return _in_order(salt)


def _compound(words: list[str]) -> str:
    """The name of an inorganic compound, or nothing if it is not one."""
    rest = [word for word in words if word not in METALS | SMALL | {"SECO", "ZN"}]
    metals = list(dict.fromkeys(word for word in words if word in METALS))
    if not rest:
        return " Y ".join(metals) if len(metals) > 1 else metals[0]
    if not re.search(r"(?:AT|IT|UR|IXID|XID)O$", rest[0]):
        return ""
    if any(word in ACID_OF for word in rest):
        return ""
    if len(rest) > 1 and not all(
        re.search(r"(?:BASIC|SODIC|CALCIC|POTASIC|MAGNESIC|^ACID)O$|^AMONIACAL$", word)
        for word in rest[1:]
    ):
        return ""
    return " ".join(rest) + " DE " + " Y ".join(metals)


def _related(one: str, other: str) -> bool:
    """Whether two names share a word that is not a salt."""
    skip = SALTS | CATIONS | METALS | SMALL | {"ACIDO", "VITAMINA", "ACETIL"}

    def stems(text: str) -> set[str]:
        words = re.findall(r"[A-Z]{5,}", text)
        return {word[:6] for word in words if word not in skip}

    return bool(stems(one) & stems(other))


def _amounts(left: str, right: str) -> tuple[str, str, str]:
    """The amounts with a unit of mass or activity, and the side of each."""
    found = []
    for side, text in (("declared", left), ("reference", right)):
        # "EQUIVALENTE A20.00 MG", "8.5%-235.29 MG", "1. 0266 MG"
        text = re.sub(r"(?<=\d\.) (?=\d{4} ?(?:MG|MCG|G)\b)", "", text)
        text = re.sub(r"(?<=[A-Z%]) ?-?(?=\d+\.\d+ ?(?:MG|MCG|G)\b)", " ", text)
        match = AMOUNT.search(text)
        if match and re.search(r"(?<![A-Z\d.])\d+(?: ?\.|\.\.|\.\d) ?$",
                               text[: match.start()]):  # fmt: skip
            # Only a piece of the number: "203. 97 MG", "98 .00 MG", "2.5 00 G".
            continue
        if match and "/" not in text[match.end() : match.end() + 2]:
            number = match[1]
            if number.count(",") == 1 and "." not in number:
                number = number.replace(",", ".")
            found.append((side, number, UNITS[match[2]]))
    if not found:
        return "", "", ""
    side = found[0][0] if len(found) == 1 else "both"
    return (
        "; ".join(number for _, number, _ in found),
        "; ".join(unit for _, _, unit in found),
        side,
    )


def _clean(text: str) -> tuple[str, str]:
    """The words of the substance, and those that were in parentheses."""
    text = HEAD.sub("", text)
    tail = TAIL.search(text)
    before = _strip(text[: tail.start()]) if tail else ""
    if tail and before and not set(before.split()) <= SALTS:
        text = text[: tail.start()]
    inside = " ".join(re.findall(r"\(([^()]*)", text))
    outside = re.sub(r"\([^()]*(?:\)|$)", " ", text)
    outside, inside = _strip(outside), _strip(inside)
    if not re.search(r"[A-Z]{3}", outside):
        return inside, ""
    return outside, inside


def _strip(text: str) -> str:
    text = RATIO.sub(" ", text)
    text = MEASURE.sub(" ", text)
    text = QUALITY.sub(" ", text)
    text = WATER.sub(" ", text)
    text = _numbers(text)
    text = re.sub(r"(?<![A-Z\d])(?:MG|MCG|UG|UI|IU|ML|KG)(?![A-Z\d])", " ", text)
    text = re.sub(r"[*()\[\]{}:;,%<>=_&°/\\¿?!~^']", " ", text)
    text = re.sub(r"(?<!\d)\.|\.(?!\d)", " ", text)
    return _tidy(text)


def _numbers(text: str) -> str:
    """Without the numbers that are not part of a name."""

    def keep(match: re.Match[str]) -> str:
        if re.match(r"-[A-Z]{3}", text[match.end() :]):
            return match[0]
        named = NAMED.search(text[: match.start()])
        return match[0] if named and "." not in match[0] else " "

    return re.sub(rf"(?<![A-Z\d\-]){NUMBER}(?![A-Z\d])", keep, text)


def _tidy(text: str) -> str:
    text = re.sub(r"\s+", " ", re.sub(r"(?<![A-Z\d])-|-(?![A-Z\d])", " ", text))
    text = text.strip(" .,:;-*()+")
    words = text.split()
    while words and words[0] in SMALL - {"E"}:
        words.pop(0)
    while words and words[-1] in (SMALL | {"COMO"}) - {"E", "A"}:
        if len(words) > 1 and words[-2] in ("SEROGRUPO", "TIPO", "GRUPO"):
            break
        words.pop()
    while len(words) > 1 and (
        (words[0] != "AGUA" and STATE.fullmatch(words[-1]))
        or (words[-1] == "Y" and words[-2] not in ("SEROGRUPO", "TIPO", "GRUPO"))
    ):
        words.pop()
    if (
        len(words) > 1
        and words[-1] == "A"
        and words[-2]
        not in ("VITAMINA", "HEPATITIS", "TIPO", "INFLUENZA", "SEROGRUPO", "GRUPO")
    ):
        words.pop()
    return " ".join(words)
