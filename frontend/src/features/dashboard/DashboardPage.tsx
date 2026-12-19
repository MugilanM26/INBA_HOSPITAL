import { useEffect, useState, type ReactNode } from "react";
import { CalendarDays, ReceiptText, UserRound } from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import { apiRequest, ApiError, apiErrorMessage } from "../../services/api";

interface PageCount {
  total: number;
}

interface MetricState {
  value: string;
  detail: string;
}

interface BillingTrend {
  days: {
    day: string;
    invoiced_total: string;
    collected_total: string;
  }[];
}

interface PatientTrend {
  weeks: {
    week_start: string;
    registrations: number;
  }[];
}

type ChartState<T> =
  | { status: "loading" }
  | { status: "ready"; data: T }
  | { status: "restricted" }
  | { status: "error"; message: string };

const indiaDate = new Intl.DateTimeFormat("en-IN", {
  weekday: "long",
  day: "numeric",
  month: "long",
  timeZone: "Asia/Kolkata",
});

const shortIndiaDate = new Intl.DateTimeFormat("en-IN", {
  day: "numeric",
  month: "short",
  timeZone: "Asia/Kolkata",
});

const rupees = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  maximumFractionDigits: 2,
});

const compactRupees = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  notation: "compact",
  maximumFractionDigits: 1,
});

const patientCount = new Intl.NumberFormat("en-IN");

function chartState<T>(result: PromiseSettledResult<T>): ChartState<T> {
  if (result.status === "fulfilled") {
    return { status: "ready", data: result.value };
  }
  if (result.reason instanceof ApiError && result.reason.status === 403) {
    return { status: "restricted" };
  }
  return { status: "error", message: apiErrorMessage(result.reason) };
}

function formatDateKey(value: string) {
  return shortIndiaDate.format(new Date(`${value}T12:00:00Z`));
}

interface TrendSeries {
  label: string;
  color: string;
}

interface TrendPoint {
  label: string;
  values: number[];
}

function TrendChart({
  ariaLabel,
  points,
  series,
  formatValue,
  formatAxis,
}: {
  ariaLabel: string;
  points: TrendPoint[];
  series: TrendSeries[];
  formatValue: (value: number) => string;
  formatAxis: (value: number) => string;
}) {
  const chart = { width: 720, height: 236, left: 70, right: 704, top: 20, bottom: 184 };
  const maxValue = Math.max(1, ...points.flatMap((point) => point.values));
  const xFor = (index: number) =>
    chart.left +
    (index * (chart.right - chart.left)) / Math.max(points.length - 1, 1);
  const yFor = (value: number) =>
    chart.bottom - (value / maxValue) * (chart.bottom - chart.top);

  return (
    <div className="trend-chart">
      <svg
        aria-label={ariaLabel}
        className="trend-chart__svg"
        preserveAspectRatio="none"
        role="img"
        viewBox={`0 0 ${chart.width} ${chart.height}`}
      >
        {[0, 0.25, 0.5, 0.75, 1].map((fraction) => {
          const value = maxValue * fraction;
          const y = yFor(value);
          return (
            <g key={fraction}>
              <line
                className="trend-chart__grid-line"
                x1={chart.left}
                x2={chart.right}
                y1={y}
                y2={y}
              />
              <text className="trend-chart__axis-label" x="0" y={y + 4}>
                {formatAxis(value)}
              </text>
            </g>
          );
        })}
        {series.map((item, seriesIndex) => {
          const coordinates = points.map((point, index) => ({
            x: xFor(index),
            y: yFor(point.values[seriesIndex] ?? 0),
          }));
          const pointList = coordinates.map(({ x, y }) => `${x},${y}`).join(" ");
          return (
            <g key={item.label}>
              <polyline
                fill="none"
                points={pointList}
                stroke={item.color}
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth="2.5"
                vectorEffect="non-scaling-stroke"
              />
              {coordinates.map(({ x, y }, index) => (
                <circle
                  cx={x}
                  cy={y}
                  fill="white"
                  key={points[index].label}
                  r="3.5"
                  stroke={item.color}
                  strokeWidth="2"
                >
                  <title>
                    {`${points[index].label} · ${item.label}: ${formatValue(points[index].values[seriesIndex] ?? 0)}`}
                  </title>
                </circle>
              ))}
            </g>
          );
        })}
        {points.map((point, index) => (
          <text
            className="trend-chart__day-label"
            key={point.label}
            textAnchor="middle"
            x={xFor(index)}
            y="216"
          >
            {point.label}
          </text>
        ))}
      </svg>
      <div className="trend-chart__legend">
        {series.map((item) => (
          <span key={item.label}>
            <i style={{ backgroundColor: item.color }} />
            {item.label}
          </span>
        ))}
      </div>
    </div>
  );
}

function TrendPanel<T>({
  title,
  description,
  state,
  children,
}: {
  title: string;
  description: string;
  state: ChartState<T>;
  children: (data: T) => ReactNode;
}) {
  return (
    <section className="surface-card dashboard-trend-card">
      <div className="dashboard-trend-card__heading">
        <div>
          <h2>{title}</h2>
          <p>{description}</p>
        </div>
      </div>
      {state.status === "loading" && (
        <div className="dashboard-trend-card__message" role="status">
          Loading chart data…
        </div>
      )}
      {state.status === "restricted" && (
        <div className="dashboard-trend-card__message" role="status">
          This account does not have permission to view this chart.
        </div>
      )}
      {state.status === "error" && (
        <div className="dashboard-trend-card__message form-alert" role="alert">
          {state.message}
        </div>
      )}
      {state.status === "ready" && children(state.data)}
    </section>
  );
}

export default function DashboardPage() {
  const { user } = useAuth();
  const [patients, setPatients] = useState<MetricState>({
    value: "—",
    detail: "Loading registered records",
  });
  const [invoices, setInvoices] = useState<MetricState>({
    value: "—",
    detail: "Loading saved invoices",
  });
  const [billingTrend, setBillingTrend] = useState<ChartState<BillingTrend>>({
    status: "loading",
  });
  const [patientTrend, setPatientTrend] = useState<ChartState<PatientTrend>>({
    status: "loading",
  });
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    void Promise.allSettled([
      apiRequest<PageCount>("/patients?limit=1"),
      apiRequest<PageCount>("/billing/invoices?limit=1"),
      apiRequest<BillingTrend>("/dashboard/billing-trend"),
      apiRequest<PatientTrend>("/dashboard/patient-trend"),
    ]).then(([patientResult, invoiceResult, billingResult, trendResult]) => {
      if (!active) {
        return;
      }

      if (patientResult.status === "fulfilled") {
        setPatients({
          value: String(patientResult.value.total),
          detail: "registered patient records",
        });
      } else {
        setPatients({
          value:
            patientResult.reason instanceof ApiError &&
            patientResult.reason.status === 403
              ? "Restricted"
              : "Unavailable",
          detail: "patient count not available to this account",
        });
      }

      if (invoiceResult.status === "fulfilled") {
        setInvoices({
          value: String(invoiceResult.value.total),
          detail: "saved invoice records",
        });
      } else {
        setInvoices({
          value:
            invoiceResult.reason instanceof ApiError &&
            invoiceResult.reason.status === 403
              ? "Restricted"
              : "Unavailable",
          detail: "billing count not available to this account",
        });
      }

      setBillingTrend(chartState(billingResult));
      setPatientTrend(chartState(trendResult));

      const requestError = [patientResult, invoiceResult].find(
        (result) =>
          result.status === "rejected" &&
          !(result.reason instanceof ApiError),
      );
      if (requestError?.status === "rejected") {
        setError(apiErrorMessage(requestError.reason));
      }
    });
    return () => {
      active = false;
    };
  }, []);

  const billingPoints =
    billingTrend.status === "ready"
      ? billingTrend.data.days.map((point) => ({
          label: formatDateKey(point.day),
          values: [Number(point.invoiced_total), Number(point.collected_total)],
        }))
      : [];
  const patientPoints =
    patientTrend.status === "ready"
      ? patientTrend.data.weeks.map((point) => ({
          label: formatDateKey(point.week_start),
          values: [point.registrations],
        }))
      : [];

  return (
    <section className="dashboard-page">
      <div className="page-heading dashboard-heading">
        <div>
          <div className="eyebrow">HOSPITAL WORKSPACE</div>
          <h1>Welcome, {user?.username}</h1>
          <p>Only persisted records and actions available to your account are shown.</p>
        </div>
        <div className="dashboard-heading__date">
          <CalendarDays aria-hidden="true" size={17} />
          <span>{indiaDate.format(new Date())}</span>
        </div>
      </div>

      {error && <div className="form-alert" role="alert">{error}</div>}
      <div className="metric-grid">
        <article className="metric-card">
          <span className="metric-card__icon"><UserRound size={19} /></span>
          <span className="metric-card__label">Patients</span>
          <strong className="metric-card__value">{patients.value}</strong>
          <span className="metric-card__detail">{patients.detail}</span>
        </article>
        <article className="metric-card">
          <span className="metric-card__icon metric-card__icon--billing">
            <ReceiptText size={19} />
          </span>
          <span className="metric-card__label">Invoices</span>
          <strong className="metric-card__value">{invoices.value}</strong>
          <span className="metric-card__detail">{invoices.detail}</span>
        </article>
      </div>

      <div className="dashboard-trend-grid">
        <TrendPanel
          description="Daily totals for the last 7 days"
          state={billingTrend}
          title="Billing activity"
        >
          {() => (
            <TrendChart
              ariaLabel="Invoice totals and collected payments by day for the last seven days"
              formatAxis={(value) => compactRupees.format(value)}
              formatValue={(value) => rupees.format(value)}
              points={billingPoints}
              series={[
                { label: "Invoiced", color: "#328d84" },
                { label: "Collected", color: "#6d83c4" },
              ]}
            />
          )}
        </TrendPanel>
        <TrendPanel
          description="New patient registrations by week · last 8 weeks"
          state={patientTrend}
          title="Patient registrations"
        >
          {() => (
            <TrendChart
              ariaLabel="Patient registrations by week for the last eight weeks"
              formatAxis={(value) => patientCount.format(Math.round(value))}
              formatValue={(value) => patientCount.format(value)}
              points={patientPoints}
              series={[{ label: "Patients", color: "#328d84" }]}
            />
          )}
        </TrendPanel>
      </div>

      <section className="surface-card dashboard-note">
        <div>
          <h2>Operational records</h2>
          <p>
            Patient registration and billing are connected to the hospital API.
            Counts unavailable under your permissions are not estimated or
            replaced with sample values.
          </p>
        </div>
      </section>
    </section>
  );
}
