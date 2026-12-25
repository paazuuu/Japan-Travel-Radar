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
        {days.map((d) => {
          const { icon, label } = describe(d.code);
          return (
            <li key={d.date} className="card">
              <span className="small muted">{day.format(new Date(`${d.date}T00:00:00+09:00`))}</span>
              <span className="weather-icon" role="img" aria-label={label}>{icon}</span>
              <span>{Math.round(d.max)}° <span className="muted">/ {Math.round(d.min)}°</span></span>
              {d.rain != null && <span className="small muted">☂ {d.rain}%</span>}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
