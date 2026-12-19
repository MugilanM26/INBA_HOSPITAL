import type { LucideIcon } from "lucide-react";

interface MetricCardProps {
  label: string;
  value: string;
  detail: string;
  trend?: string;
  icon: LucideIcon;
  tone: "blue" | "teal" | "violet" | "amber";
}

export default function MetricCard({
  label,
  value,
  detail,
  trend,
  icon: Icon,
  tone,
}: MetricCardProps) {
  return (
    <article className="metric-card">
      <div className={`metric-card__icon metric-card__icon--${tone}`}>
        <Icon aria-hidden="true" size={19} strokeWidth={1.9} />
      </div>
      <div className="metric-card__label">{label}</div>
      <div className="metric-card__value">{value}</div>
      <div className="metric-card__footer">
        {trend && <span className="metric-card__trend">{trend}</span>}
        <span>{detail}</span>
      </div>
    </article>
  );
}
