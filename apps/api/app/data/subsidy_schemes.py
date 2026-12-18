"""Subsidy scheme seed data for KM-03.

To add a new state: copy the Maharashtra block, change scope/state_id,
and fill in schemes from the state agriculture department's official site.
Criteria keys used by the rules engine:
  max_land_ha  — farmer's landholding must be ≤ this
  min_land_ha  — farmer's landholding must be ≥ this
  states       — list of state codes where the scheme applies (central only)
  categories   — list of crop/farm categories
  scope        — 'central' or state code like 'MH'
"""

CENTRAL_SCHEMES: list[dict] = [
    {
        "name": "PM-KISAN (Pradhan Mantri Kisan Samman Nidhi)",
        "name_local": "प्रधानमंत्री किसान सम्मान निधि",
        "scope": "central",
        "category": "income_support",
        "summary": "Direct income support of Rs 6,000 per year in three instalments to small and marginal farmer families with cultivable landholding.",
        "criteria": {"max_land_ha": 2.0},
        "benefit_text": "Rs 6,000/year (Rs 2,000 x 3 instalments) transferred directly to bank account.",
        "source_url": "https://pmkisan.gov.in",
        "source_name": "PM-KISAN portal, Ministry of Agriculture",
        "valid_from": "2019-02-01",
        "is_active": True,
    },
    {
        "name": "PMFBY (Pradhan Mantri Fasal Bima Yojana)",
        "name_local": "प्रधानमंत्री फसल बीमा योजना",
        "scope": "central",
        "category": "crop_insurance",
        "summary": "Subsidised crop insurance covering yield losses from natural calamities, pests and diseases. Farmer pays 2% premium for Kharif, 1.5% for Rabi, 5% for horticulture.",
        "criteria": {},
        "benefit_text": "Insurance covers full sum insured; farmer pays only 1.5-5% premium, rest subsidised by central and state governments.",
        "source_url": "https://pmfby.gov.in",
        "source_name": "PMFBY portal, Ministry of Agriculture",
        "valid_from": "2016-04-01",
        "is_active": True,
    },
    {
        "name": "KCC (Kisan Credit Card)",
        "name_local": "किसान क्रेडिट कार्ड",
        "scope": "central",
        "category": "credit",
        "summary": "Short-term credit for crop production and allied activities at subsidised interest rate of 7% (effectively 4% with prompt repayment subvention).",
        "criteria": {},
        "benefit_text": "Crop loan up to Rs 3 lakh at 4% effective interest (7% with 3% subvention for timely repayment).",
        "source_url": "https://www.nabard.org",
        "source_name": "NABARD / RBI",
        "valid_from": "1998-01-01",
        "is_active": True,
    },
    {
        "name": "Sub-Mission on Agricultural Mechanization (SMAM)",
        "name_local": "कृषि यांत्रिकीकरण उप-मिशन",
        "scope": "central",
        "category": "mechanization",
        "summary": "Subsidy on purchase of tractors and farm equipment to promote mechanization. Subsidy ranges from 25-50% of cost depending on category and state.",
        "criteria": {},
        "benefit_text": "25-50% subsidy on cost of tractors and farm implements; higher for SC/ST/small/marginal farmers.",
        "source_url": "https://agrimachinery.nic.in",
        "source_name": "Ministry of Agriculture, Dept. of Agriculture & Farmers Welfare",
        "valid_from": "2014-04-01",
        "is_active": True,
    },
    {
        "name": "PKVY (Paramparagat Krishi Vikas Yojana)",
        "name_local": "परम्परागत कृषि विकास योजना",
        "scope": "central",
        "category": "organic_farming",
        "summary": "Promotes organic farming through cluster approach. Financial assistance of Rs 50,000 per hectare for 3 years.",
        "criteria": {"min_land_ha": 0.4},
        "benefit_text": "Rs 50,000/ha over 3 years for organic inputs, certification and marketing.",
        "source_url": "https://pgsindia-ncof.gov.in",
        "source_name": "Ministry of Agriculture",
        "valid_from": "2015-04-01",
        "is_active": True,
    },
]

# Template for state schemes — copy this block for each new state
MH_SCHEMES: list[dict] = [
    {
        "name": "Mahatma Jyotirao Phule Shetkari Karjmukti Yojana",
        "name_local": "महात्मा ज्योतिराव फुले शेतकरी कर्जमुक्ती योजना",
        "scope": "MH",
        "category": "loan_waiver",
        "summary": "Crop loan waiver up to Rs 2 lakh for small and marginal farmers in Maharashtra who had outstanding loans as of 30 Sep 2019.",
        "criteria": {"max_land_ha": 5.0, "states": ["MH"]},
        "benefit_text": "Waiver of crop loans up to Rs 2 lakh outstanding as of 30 Sep 2019.",
        "source_url": "https://mjpsky.maharashtra.gov.in",
        "source_name": "Govt. of Maharashtra, Agriculture Dept.",
        "valid_from": "2019-12-21",
        "is_active": True,
    },
    {
        "name": "Namo Shetkari Mahasanman Nidhi",
        "name_local": "नमो शेतकरी महासन्मान निधि",
        "scope": "MH",
        "category": "income_support",
        "summary": "Maharashtra top-up of Rs 6,000/year to PM-KISAN beneficiaries, bringing total direct support to Rs 12,000/year.",
        "criteria": {"max_land_ha": 2.0, "states": ["MH"]},
        "benefit_text": "Rs 6,000/year (Rs 2,000 x 3) in addition to PM-KISAN, total Rs 12,000/year.",
        "source_url": "https://nsmny.mahait.org",
        "source_name": "Govt. of Maharashtra",
        "valid_from": "2023-06-01",
        "is_active": True,
    },
    {
        "name": "Birsa Munda Krishi Kranti Yojana (MH Tractor Subsidy)",
        "name_local": "बिरसा मुंडा कृषी क्रांती योजना",
        "scope": "MH",
        "category": "mechanization",
        "summary": "Tractor purchase subsidy for SC/ST farmers in Maharashtra — up to Rs 1 lakh or 50% of cost (whichever lower) for tractors up to 20 HP.",
        "criteria": {"max_land_ha": 5.0, "states": ["MH"]},
        "benefit_text": "Up to Rs 1,00,000 or 50% of tractor cost for SC/ST farmers.",
        "source_url": "https://mahadbt.maharashtra.gov.in",
        "source_name": "MahaDBT, Tribal Development Dept.",
        "valid_from": "2020-04-01",
        "is_active": True,
    },
    {
        "name": "Dr. Babasaheb Ambedkar Krishi Swavalamban Yojana",
        "name_local": "डॉ. बाबासाहेब आंबेडकर कृषी स्वावलंबन योजना",
        "scope": "MH",
        "category": "irrigation",
        "summary": "Assistance for creating irrigation facilities (wells, farm ponds, drip/sprinkler) for SC farmers with landholding up to 6 ha.",
        "criteria": {"max_land_ha": 6.0, "states": ["MH"]},
        "benefit_text": "Up to Rs 2.5 lakh for new wells, Rs 1 lakh for farm ponds, subsidy on drip/sprinkler.",
        "source_url": "https://mahadbt.maharashtra.gov.in",
        "source_name": "Social Justice Dept., Govt. of Maharashtra",
        "valid_from": "2017-04-01",
        "is_active": True,
    },
]

ALL_SCHEMES = CENTRAL_SCHEMES + MH_SCHEMES
