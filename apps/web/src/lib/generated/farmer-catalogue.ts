// Generated from FastAPI OpenAPI by scripts/generate_farmer_catalogue_types.py.

export const FARMER_CATALOGUE_PATH = "/v1/farmer/catalogue";

export type SharedTractorOut = {
  brand: string;
  model: string;
  hp: number | null;
  drive: "2WD" | "4WD" | null;
};
