import { formatNumber } from "@/lib/format";
import type { TimelinePoint } from "@/lib/propertyTypes";

type Props = {
  points: TimelinePoint[];
  locale: "fa" | "en";
};

const WIDTH = 760;
const HEIGHT = 140;
const PAD_X = 40;
const PAD_Y = 36;

function formatDayLabel(iso: string, locale: "fa" | "en"): string {
  const d = new Date(`${iso}T00:00:00`);
  const formatter = new Intl.DateTimeFormat(
    locale === "fa" ? "fa-IR-u-ca-persian" : "en-US",
    { day: "numeric", month: "short" },
  );
  return formatter.format(d);
}

/** Pure SVG dot timeline — no chart library, no client JS (matches the lean-build decision). */
export function ReportsTimeline({ points, locale }: Props) {
  const step = points.length > 1 ? (WIDTH - PAD_X * 2) / (points.length - 1) : 0;

  return (
    <svg
      viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
      className="reports-timeline-svg"
      role="img"
      aria-hidden="true"
    >
      <line
        x1={PAD_X}
        y1={HEIGHT - PAD_Y}
        x2={WIDTH - PAD_X}
        y2={HEIGHT - PAD_Y}
        className="reports-timeline-axis"
      />
      {points.map((point, i) => {
        const x = PAD_X + step * i;
        const y = HEIGHT - PAD_Y;
        return (
          <g key={point.date}>
            <circle cx={x} cy={y} r={6} className="reports-timeline-dot" />
            <text x={x} y={y - 14} textAnchor="middle" className="reports-timeline-count">
              {formatNumber(point.count, locale, 0)}
            </text>
            <text x={x} y={y + 22} textAnchor="middle" className="reports-timeline-date">
              {formatDayLabel(point.date, locale)}
            </text>
          </g>
        );
      })}
    </svg>
  );
}