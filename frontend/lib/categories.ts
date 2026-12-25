// Values as stored in the database, with their labels.
export const CATEGORIES: Record<string, string> = {
  sightseeing: "観光",
  nature: "自然",
  onsen: "温泉",
  culture: "文化",
  event: "イベント",
  gourmet: "グルメ",
};

export const TRAVEL_TYPES: Record<string, string> = {
  family: "家族",
  couple: "デート",
  solo: "一人旅",
  day_trip: "日帰り",
};

export const BUDGETS: Record<string, string> = {
  "0": "無料から",
  "1000": "1,000円以内",
  "3000": "3,000円以内",
  "5000": "5,000円以内",
};

export const categoryLabel = (value?: string | null) => (value ? CATEGORIES[value] ?? value : "—");
