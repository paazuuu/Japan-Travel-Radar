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

// Themes are the spots' own tags; only some need another word.
export const THEMES: Record<string, string> = {
  写真映え: "SNS映え",
  夜景: "夜景・ライトアップ",
};

export const FOODS: Record<string, string> = {
  fish: "海鮮・魚",
  meat: "肉",
  local: "郷土料理・名物",
  vegetarian: "ベジタリアン",
  vegan: "ヴィーガン",
  buffet: "食べ放題",
};

export const TRANSPORTS: Record<string, string> = {
  transit: "車なしで行ける",
  station: "駅から歩ける",
};

export const PERIODS: Record<string, string> = {
  week: "過去1週間の平均",
  month: "過去1か月の平均",
};

export const BUDGETS: Record<string, string> = {
  "0": "無料から",
  "1000": "1,000円以内",
  "3000": "3,000円以内",
  "5000": "5,000円以内",
};

export const categoryLabel = (value?: string | null) => (value ? CATEGORIES[value] ?? value : "—");
