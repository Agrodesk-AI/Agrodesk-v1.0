"""Convert the all-India LGD Excel file into separate CSVs per level.

Usage:
    python -m scripts.excel_to_lgd_csvs <input.xlsx> <output_dir>

Produces:
    output_dir/states.csv      (35 rows)
    output_dir/districts.csv   (~781 rows)
    output_dir/tehsils.csv     (~7081 rows)
    output_dir/villages.csv    (~677k rows)

The CSVs match the column headers expected by location_import.py:
  states:    State Code, State Name (In English)
  districts: District Code, District Name (In English), State Code
  tehsils:   Sub-District Code, Sub-District Name (In English), District Code
  villages:  Village Code, Village Name (In English), Sub-District Code
"""

import csv
import os
import sys

import openpyxl


def main(xlsx_path: str, out_dir: str) -> None:
    os.makedirs(out_dir, exist_ok=True)

    wb = openpyxl.load_workbook(xlsx_path, read_only=True)
    ws = wb.active

    states: dict[int, str] = {}
    districts: dict[int, tuple[str, int]] = {}
    tehsils: dict[int, tuple[str, int]] = {}
    villages: dict[int, tuple[str, int]] = {}

    for i, row in enumerate(ws.iter_rows(values_only=True)):
        if i == 0:
            continue
        s_code, s_name, d_code, d_name, t_code, t_name, v_code, v_name = row

        if s_code and s_code not in states:
            states[int(s_code)] = str(s_name or "").strip()
        if d_code and d_code not in districts:
            districts[int(d_code)] = (str(d_name or "").strip(), int(s_code))
        if t_code and t_code not in tehsils:
            tehsils[int(t_code)] = (str(t_name or "").strip(), int(d_code))
        if v_code and v_code not in villages:
            villages[int(v_code)] = (str(v_name or "").strip(), int(t_code))

        if i % 100000 == 0:
            print(f"  ... processed {i} rows")

    wb.close()
    print(
        f"Parsed: {len(states)} states, {len(districts)} districts, "
        f"{len(tehsils)} tehsils, {len(villages)} villages"
    )

    # Write states
    with open(
        os.path.join(out_dir, "states.csv"), "w", newline="", encoding="utf-8"
    ) as f:
        w = csv.writer(f)
        w.writerow(["State Code", "State Name (In English)"])
        for code in sorted(states):
            w.writerow([code, states[code]])
    print(f"  states.csv: {len(states)} rows")

    # Write districts
    with open(
        os.path.join(out_dir, "districts.csv"), "w", newline="", encoding="utf-8"
    ) as f:
        w = csv.writer(f)
        w.writerow(["District Code", "District Name (In English)", "State Code"])
        for code in sorted(districts):
            name, parent = districts[code]
            w.writerow([code, name, parent])
    print(f"  districts.csv: {len(districts)} rows")

    # Write tehsils
    with open(
        os.path.join(out_dir, "tehsils.csv"), "w", newline="", encoding="utf-8"
    ) as f:
        w = csv.writer(f)
        w.writerow(
            ["Sub-District Code", "Sub-District Name (In English)", "District Code"]
        )
        for code in sorted(tehsils):
            name, parent = tehsils[code]
            w.writerow([code, name, parent])
    print(f"  tehsils.csv: {len(tehsils)} rows")

    # Write villages
    with open(
        os.path.join(out_dir, "villages.csv"), "w", newline="", encoding="utf-8"
    ) as f:
        w = csv.writer(f)
        w.writerow(["Village Code", "Village Name (In English)", "Sub-District Code"])
        for code in sorted(villages):
            name, parent = villages[code]
            w.writerow([code, name, parent])
    print(f"  villages.csv: {len(villages)} rows")

    print(f"\nDone. CSVs written to {out_dir}/")
    print("Load into DB with: python -m scripts.load_lgd <output_dir>")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python -m scripts.excel_to_lgd_csvs <input.xlsx> <output_dir>")
        sys.exit(1)
    main(sys.argv[1], sys.argv[2])
