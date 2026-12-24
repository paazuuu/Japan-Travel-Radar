// Daily forecast from Open-Meteo (https://github.com/open-meteo/open-meteo).
// No API key. The hosted API is free for NON-COMMERCIAL use only, and its data
// is CC BY 4.0, so a link must be shown next to it. For commercial use, point
// WEATHER_API_URL at a self-hosted instance, or set it to "off".

const API_URL = process.env.WEATHER_API_URL || "https://api.open-meteo.com/v1/forecast";

export interface DayForecast {
  date: string;
  code: number;
  max: number;
  min: number;
  rain: number | null;
}

export async function forecast(lat: number, lng: number): Promise<DayForecast[] | null> {
  if (API_URL === "off") return null;
  // Two decimals is about 1 km: finer than the forecast grid, and it lets
  // neighbouring spots share one cached response.
  const query = new URLSearchParams({
    latitude: lat.toFixed(2),
    longitude: lng.toFixed(2),
    daily: "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
    timezone: "Asia/Tokyo",
    forecast_days: "5",
  });
  try {
    const res = await fetch(`${API_URL}?${query}`, {
      next: { revalidate: 3600 },
      signal: AbortSignal.timeout(3000),
    });
    if (!res.ok) return null;
    const { daily } = await res.json();
    return daily.time.map((date: string, i: number) => ({
      date,
      code: daily.weather_code[i],
      max: daily.temperature_2m_max[i],
      min: daily.temperature_2m_min[i],
      rain: daily.precipitation_probability_max?.[i] ?? null,
    }));
  } catch {
    return null;
  }
}

// WMO weather interpretation codes, grouped; first range that covers the code.
const CODES: [max: number, icon: string, label: string][] = [
  [0, "☀️", "快晴"],
  [2, "🌤", "晴れ"],
  [3, "☁️", "くもり"],
  [48, "🌫", "霧"],
  [57, "🌦", "霧雨"],
  [67, "🌧", "雨"],
  [77, "❄️", "雪"],
  [82, "🌧", "にわか雨"],
  [86, "🌨", "にわか雪"],
  [99, "⛈", "雷雨"],
];

export function describe(code: number): { icon: string; label: string } {
  const [, icon, label] = CODES.find(([max]) => code <= max) ?? [0, "❔", "不明"];
  return { icon, label };
}
