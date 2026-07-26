export default function ThemeList({ topThemes }) {
  if (!topThemes || topThemes.length === 0) {
    return <div className="empty-state">No recurring themes for this period yet.</div>;
  }

  const max = Math.max(...topThemes.map(([, count]) => count));

  return (
    <ul className="theme-list">
      {topThemes.map(([theme, count]) => (
        <li key={theme} className="theme-list__item">
          <span className="theme-list__label">{theme}</span>
          <span className="theme-list__bar-track">
            <span className="theme-list__bar" style={{ width: `${(count / max) * 100}%` }} />
          </span>
          <span className="theme-list__count">{count}</span>
        </li>
      ))}
    </ul>
  );
}
