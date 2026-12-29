import { describe, forecast } from "../lib/weather";

const day = new Intl.DateTimeFormat("ja-JP", {
  month: "numeric", day: "numeric", weekday: "short", timeZone: "Asia/Tokyo",
});

export async function Weather({ lat, lng }: { lat: number; lng: number }) {
  const days = await forecast(lat, lng);
  if (!days?.length) return null; // optional extra: say nothing when unavailable

  return (
    <section>
      <div className="section-head">
        <h2>天気予報</h2>
        <a className="small muted" href="https://open-meteo.com/" target="_blank" rel="noreferrer">
          Weather data by Open-Meteo.com
        </a>
      </div>
      <ul className="weather">
        {days.map((d) => (
            <li key={d.date}>
              <div className="small muted">{day.format(new Date(`${d.date}T00:00:00+09:00`))}</div>
              <div className="weather-sky">{describe(d.code)}</div>
              <span>{Math.round(d.max)}° <span className="muted">/ {Math.round(d.min)}°</span></span>
              {d.rain != null && <div className="small muted">雨 {d.rain}%</div>}
            </li>
        ))}
      </ul>
    </section>
  );
}
