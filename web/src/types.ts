export type Sign = {
  id: string;
  city: string;
  slice: string;
  object_value: string;
  sign_type: string;
  label?: string;
  color: string;
  lon: number;
  lat: number;
  crop: string;
  crop_w: number;
  crop_h: number;
  creator: string;
  license: string;
  source: string;
  source_url: string;
  attribution: string;
  modified?: boolean;
};

export type SignsPayload = {
  meta: {
    city: string;
    slice?: string;
    bbox: { west: number; south: number; east: number; north: number };
    count: number;
    fixture: boolean;
    claim?: string;
    attribution_note?: string;
    license?: string;
  };
  signs: Sign[];
};

export type ViewMode = "geo" | "spectrum";
