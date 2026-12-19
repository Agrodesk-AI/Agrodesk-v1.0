"""Seed data: all major tractor brands and popular models sold in India.

Covers the top brands by market share (Mahindra, TAFE/Massey Ferguson, Sonalika,
John Deere, New Holland, Swaraj, Escorts/Kubota, VST, Preet, Captain, Powertrac,
Indo Farm, Force, ACE, Eicher, Digitrac, Same Deutz-Fahr, Kartar, Standard).

HP values are approximate nameplate HP. Specs carry engine_cc, cylinders, drive
(2WD/4WD) and category where known. Dealers overlay these with their own prices.

To add models: append to the brand's list. Keep sorted by HP within each brand.
"""

# (brand, model, hp, specs)
CATALOGUE: list[tuple[str, str, int, dict]] = [
    # ── Mahindra ──
    ("Mahindra", "Jivo 245 DI", 24, {"cylinders": 1, "drive": "2WD", "category": "mini"}),
    ("Mahindra", "Jivo 365 DI", 36, {"cylinders": 3, "drive": "2WD", "category": "utility"}),
    ("Mahindra", "265 DI", 30, {"cylinders": 3, "drive": "2WD", "category": "utility"}),
    ("Mahindra", "275 DI TU", 39, {"cylinders": 3, "drive": "2WD", "category": "utility"}),
    ("Mahindra", "475 DI", 42, {"cylinders": 3, "drive": "2WD", "category": "utility"}),
    ("Mahindra", "575 DI", 45, {"cylinders": 4, "drive": "2WD", "category": "utility"}),
    ("Mahindra", "575 DI XP Plus", 47, {"cylinders": 4, "drive": "2WD", "category": "utility"}),
    ("Mahindra", "585 DI", 50, {"cylinders": 4, "drive": "2WD", "category": "medium"}),
    ("Mahindra", "Arjun Novo 605 DI-i", 57, {"cylinders": 4, "drive": "2WD", "category": "medium"}),
    ("Mahindra", "Arjun 555 DI", 55, {"cylinders": 4, "drive": "2WD", "category": "medium"}),
    (
        "Mahindra",
        "Arjun NOVO 605 DI-MS",
        57,
        {"cylinders": 4, "drive": "4WD", "category": "medium"},
    ),
    ("Mahindra", "Yuvo 415 DI", 40, {"cylinders": 3, "drive": "2WD", "category": "utility"}),
    ("Mahindra", "Yuvo 575 DI", 47, {"cylinders": 4, "drive": "4WD", "category": "utility"}),
    ("Mahindra", "OJA 2121", 21, {"cylinders": 1, "drive": "2WD", "category": "mini"}),
    ("Mahindra", "OJA 3136", 36, {"cylinders": 3, "drive": "4WD", "category": "compact"}),
    # ── TAFE / Massey Ferguson ──
    ("Massey Ferguson", "241 DI", 42, {"cylinders": 3, "drive": "2WD", "category": "utility"}),
    ("Massey Ferguson", "1035 DI", 36, {"cylinders": 3, "drive": "2WD", "category": "utility"}),
    ("Massey Ferguson", "7250 DI", 46, {"cylinders": 3, "drive": "2WD", "category": "utility"}),
    ("Massey Ferguson", "9500", 60, {"cylinders": 4, "drive": "2WD", "category": "medium"}),
    ("Massey Ferguson", "244 DI", 42, {"cylinders": 3, "drive": "4WD", "category": "utility"}),
    ("Massey Ferguson", "8055", 55, {"cylinders": 4, "drive": "2WD", "category": "medium"}),
    # ── Sonalika ──
    ("Sonalika", "DI 35", 35, {"cylinders": 3, "drive": "2WD", "category": "utility"}),
    ("Sonalika", "DI 42 Sikander", 42, {"cylinders": 3, "drive": "2WD", "category": "utility"}),
    ("Sonalika", "DI 47 RX", 47, {"cylinders": 3, "drive": "2WD", "category": "utility"}),
    ("Sonalika", "DI 50 RX", 50, {"cylinders": 4, "drive": "2WD", "category": "medium"}),
    ("Sonalika", "DI 60 RX", 60, {"cylinders": 4, "drive": "2WD", "category": "medium"}),
    ("Sonalika", "Tiger DI 75", 75, {"cylinders": 4, "drive": "4WD", "category": "heavy"}),
    ("Sonalika", "Worldtrac 90", 90, {"cylinders": 4, "drive": "4WD", "category": "heavy"}),
    ("Sonalika", "MM 18", 18, {"cylinders": 1, "drive": "2WD", "category": "mini"}),
    # ── Swaraj ──
    ("Swaraj", "717", 17, {"cylinders": 1, "drive": "2WD", "category": "mini"}),
    ("Swaraj", "724 XM Orchard", 24, {"cylinders": 1, "drive": "2WD", "category": "compact"}),
    ("Swaraj", "735 FE", 35, {"cylinders": 2, "drive": "2WD", "category": "utility"}),
    ("Swaraj", "744 FE", 44, {"cylinders": 3, "drive": "2WD", "category": "utility"}),
    ("Swaraj", "744 XT", 48, {"cylinders": 3, "drive": "2WD", "category": "utility"}),
    ("Swaraj", "855 FE", 52, {"cylinders": 4, "drive": "2WD", "category": "medium"}),
    ("Swaraj", "963 FE", 65, {"cylinders": 4, "drive": "2WD", "category": "medium"}),
    ("Swaraj", "969 FE", 68, {"cylinders": 4, "drive": "4WD", "category": "medium"}),
    # ── John Deere ──
    ("John Deere", "3028 EN", 28, {"cylinders": 3, "drive": "2WD", "category": "compact"}),
    ("John Deere", "5105", 40, {"cylinders": 3, "drive": "2WD", "category": "utility"}),
    ("John Deere", "5205", 44, {"cylinders": 3, "drive": "2WD", "category": "utility"}),
    ("John Deere", "5310", 55, {"cylinders": 3, "drive": "2WD", "category": "medium"}),
    ("John Deere", "5405 GearPro", 63, {"cylinders": 4, "drive": "2WD", "category": "medium"}),
    ("John Deere", "5050 D", 50, {"cylinders": 3, "drive": "2WD", "category": "medium"}),
    ("John Deere", "5075 E", 75, {"cylinders": 4, "drive": "4WD", "category": "heavy"}),
    # ── New Holland ──
    ("New Holland", "3230 NX", 42, {"cylinders": 3, "drive": "2WD", "category": "utility"}),
    ("New Holland", "3600-2 TX", 50, {"cylinders": 3, "drive": "2WD", "category": "medium"}),
    ("New Holland", "3630 TX Plus", 55, {"cylinders": 4, "drive": "2WD", "category": "medium"}),
    ("New Holland", "5500 Turbo Super", 55, {"cylinders": 4, "drive": "4WD", "category": "medium"}),
    ("New Holland", "7500 Turbo Super", 75, {"cylinders": 4, "drive": "4WD", "category": "heavy"}),
    ("New Holland", "Excel 4710", 47, {"cylinders": 3, "drive": "2WD", "category": "utility"}),
    # ── Escorts Kubota / Powertrac / Farmtrac ──
    (
        "Escorts Kubota",
        "Farmtrac 45 Smart",
        45,
        {"cylinders": 3, "drive": "2WD", "category": "utility"},
    ),
    (
        "Escorts Kubota",
        "Farmtrac 60 Powermaxx",
        55,
        {"cylinders": 4, "drive": "2WD", "category": "medium"},
    ),
    (
        "Escorts Kubota",
        "Powertrac 434 DS",
        36,
        {"cylinders": 3, "drive": "2WD", "category": "utility"},
    ),
    (
        "Escorts Kubota",
        "Powertrac 439 Plus",
        39,
        {"cylinders": 3, "drive": "2WD", "category": "utility"},
    ),
    (
        "Escorts Kubota",
        "Powertrac Euro 50",
        50,
        {"cylinders": 3, "drive": "2WD", "category": "medium"},
    ),
    (
        "Escorts Kubota",
        "Powertrac Euro 60",
        60,
        {"cylinders": 4, "drive": "2WD", "category": "medium"},
    ),
    (
        "Escorts Kubota",
        "Farmtrac Atom 26",
        26,
        {"cylinders": 2, "drive": "4WD", "category": "compact"},
    ),
    ("Escorts Kubota", "Kubota MU5501", 55, {"cylinders": 4, "drive": "4WD", "category": "medium"}),
    # ── Eicher ──
    ("Eicher", "242", 24, {"cylinders": 1, "drive": "2WD", "category": "compact"}),
    ("Eicher", "333", 33, {"cylinders": 2, "drive": "2WD", "category": "utility"}),
    ("Eicher", "380", 38, {"cylinders": 3, "drive": "2WD", "category": "utility"}),
    ("Eicher", "480", 42, {"cylinders": 3, "drive": "2WD", "category": "utility"}),
    ("Eicher", "548", 48, {"cylinders": 3, "drive": "2WD", "category": "utility"}),
    ("Eicher", "557", 50, {"cylinders": 4, "drive": "2WD", "category": "medium"}),
    # ── VST Tillers / Mitsubishi ──
    ("VST", "Shakti MT 171 DI", 17, {"cylinders": 1, "drive": "2WD", "category": "mini"}),
    ("VST", "Shakti MT 224 1D", 22, {"cylinders": 1, "drive": "4WD", "category": "mini"}),
    ("VST", "Shakti VT 270", 27, {"cylinders": 2, "drive": "4WD", "category": "compact"}),
    # ── Preet ──
    ("Preet", "3549", 35, {"cylinders": 2, "drive": "2WD", "category": "utility"}),
    ("Preet", "4549", 45, {"cylinders": 3, "drive": "2WD", "category": "utility"}),
    ("Preet", "6049", 60, {"cylinders": 4, "drive": "2WD", "category": "medium"}),
    ("Preet", "7549", 75, {"cylinders": 4, "drive": "4WD", "category": "heavy"}),
    ("Preet", "9049", 90, {"cylinders": 4, "drive": "4WD", "category": "heavy"}),
    # ── Captain ──
    ("Captain", "200 DI", 20, {"cylinders": 1, "drive": "2WD", "category": "mini"}),
    ("Captain", "250 DI", 25, {"cylinders": 1, "drive": "2WD", "category": "compact"}),
    ("Captain", "280 DI", 28, {"cylinders": 2, "drive": "2WD", "category": "compact"}),
    # ── Indo Farm ──
    ("Indo Farm", "1026", 26, {"cylinders": 2, "drive": "2WD", "category": "compact"}),
    ("Indo Farm", "2035 DI", 35, {"cylinders": 3, "drive": "2WD", "category": "utility"}),
    ("Indo Farm", "3048 DI", 48, {"cylinders": 3, "drive": "2WD", "category": "utility"}),
    # ── Force Motors ──
    ("Force", "Balwan 500", 50, {"cylinders": 4, "drive": "2WD", "category": "medium"}),
    ("Force", "Orchard DX", 25, {"cylinders": 2, "drive": "4WD", "category": "compact"}),
    ("Force", "Sanman 6000", 60, {"cylinders": 4, "drive": "2WD", "category": "medium"}),
    # ── ACE ──
    ("ACE", "DI 450 NG", 45, {"cylinders": 3, "drive": "2WD", "category": "utility"}),
    ("ACE", "DI 550 NG", 55, {"cylinders": 4, "drive": "2WD", "category": "medium"}),
    # ── Same Deutz-Fahr ──
    ("Same Deutz-Fahr", "Agrolux 55", 55, {"cylinders": 4, "drive": "2WD", "category": "medium"}),
    ("Same Deutz-Fahr", "Agrolux 70", 70, {"cylinders": 4, "drive": "4WD", "category": "heavy"}),
    # ── Digitrac ──
    ("Digitrac", "PP 43i", 43, {"cylinders": 3, "drive": "2WD", "category": "utility"}),
    ("Digitrac", "PP 51i", 51, {"cylinders": 4, "drive": "2WD", "category": "medium"}),
    # ── Kartar ──
    ("Kartar", "4028", 28, {"cylinders": 2, "drive": "4WD", "category": "compact"}),
    ("Kartar", "5536", 55, {"cylinders": 4, "drive": "2WD", "category": "medium"}),
    # ── Standard ──
    ("Standard", "DI 335", 33, {"cylinders": 2, "drive": "2WD", "category": "utility"}),
    ("Standard", "DI 450", 45, {"cylinders": 3, "drive": "2WD", "category": "utility"}),
    # ── Kubota (direct, not via Escorts) ──
    ("Kubota", "A211N", 21, {"cylinders": 3, "drive": "4WD", "category": "compact"}),
    ("Kubota", "NeoStar B2741", 27, {"cylinders": 3, "drive": "4WD", "category": "compact"}),
]
