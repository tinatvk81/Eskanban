type CityKey = "mashhad" | "tehran" | "tabriz" | "isfahan" | "shiraz";

const CITY_COORDS: Record<CityKey, { x: number; y: number }> = {
  tabriz: { x: 70, y: 70 },
  tehran: { x: 120, y: 150 },
  isfahan: { x: 150, y: 210 },
  shiraz: { x: 150, y: 290 },
  mashhad: { x: 280, y: 130 },
};

type Props = {
  activeCity: CityKey;
  cityLabels: Record<CityKey, string>;
};

export function CitiesCoverageMap({ activeCity, cityLabels }: Props) {
  return (
    <svg
      className="cities-coverage__map"
      viewBox="0 0 360 360"
      xmlns="http://www.w3.org/2000/svg"
      role="img"
      aria-label={cityLabels[activeCity]}
    >
      <path
        d="M70,70 L120,150 L150,210 L150,290 M120,150 L280,130"
        stroke="var(--border)"
        strokeDasharray="4 4"
        fill="none"
      />

      {(Object.keys(CITY_COORDS) as CityKey[]).map((key) => {
        const { x, y } = CITY_COORDS[key];
        const active = key === activeCity;
        return (
          <g key={key}>
            <circle
              cx={x}
              cy={y}
              r={active ? 7 : 5}
              className={`cities-coverage__city${active ? " cities-coverage__city--active" : ""}`}
            />
            <text x={x} y={y - 12} textAnchor="middle" className="cities-coverage__city-label">
              {cityLabels[key]}
            </text>
          </g>
        );
      })}
    </svg>
  );
}