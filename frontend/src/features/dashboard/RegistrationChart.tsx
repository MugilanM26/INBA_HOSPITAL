import { registrationTrend } from "./demoData";

const chart = {
  width: 720,
  height: 224,
  left: 36,
  right: 694,
  top: 20,
  bottom: 177,
};

function getPoint(index: number, count: number) {
  const x =
    chart.left +
    (index * (chart.right - chart.left)) / (registrationTrend.length - 1);
  const y =
    chart.bottom -
    ((count - 10) / 45) * (chart.bottom - chart.top);
  return { x, y };
}

export default function RegistrationChart() {
  const points = registrationTrend.map((point, index) =>
    getPoint(index, point.count),
  );
  const pointList = points.map(({ x, y }) => `${x},${y}`).join(" ");
  const areaPath = `M ${points[0].x},${chart.bottom} ${points
    .map(({ x, y }) => `L ${x},${y}`)
    .join(" ")} L ${points[points.length - 1].x},${chart.bottom} Z`;

  return (
    <div className="chart-wrap">
      <svg
        aria-label="Fictional patient registrations over the past seven days"
        className="registration-chart"
        preserveAspectRatio="none"
        role="img"
        viewBox={`0 0 ${chart.width} ${chart.height}`}
      >
        <defs>
          <linearGradient id="chart-area" x1="0" x2="0" y1="0" y2="1">
            <stop offset="0%" stopColor="#2b8a83" stopOpacity=".17" />
            <stop offset="100%" stopColor="#2b8a83" stopOpacity=".015" />
          </linearGradient>
        </defs>
        {[10, 25, 40, 55].map((tick) => {
          const y =
            chart.bottom -
            ((tick - 10) / 45) * (chart.bottom - chart.top);
          return (
            <g key={tick}>
              <line
                className="chart-grid-line"
                x1={chart.left}
                x2={chart.right}
                y1={y}
                y2={y}
              />
              <text className="chart-axis-label" x="0" y={y + 4}>
                {tick}
              </text>
            </g>
          );
        })}
        <path d={areaPath} fill="url(#chart-area)" />
        <polyline
          className="chart-line"
          points={pointList}
          vectorEffect="non-scaling-stroke"
        />
        {points.map(({ x, y }, index) => (
          <circle
            className="chart-point"
            cx={x}
            cy={y}
            key={registrationTrend[index].day}
            r="4"
          />
        ))}
        {registrationTrend.map(({ day }, index) => (
          <text
            className="chart-day-label"
            key={day}
            textAnchor="middle"
            x={points[index].x}
            y="207"
          >
            {day}
          </text>
        ))}
      </svg>
    </div>
  );
}
