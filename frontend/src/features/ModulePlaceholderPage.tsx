import { ArrowUpRight, Sparkles } from "lucide-react";
import type { NavigationItem } from "../app/navigation";

interface ModulePlaceholderPageProps {
  item: NavigationItem;
}

export default function ModulePlaceholderPage({
  item,
}: ModulePlaceholderPageProps) {
  const Icon = item.icon;

  return (
    <section className="module-page">
      <div className="page-heading">
        <div>
          <div className="eyebrow">HOSPITAL WORKSPACE</div>
          <h1>{item.label}</h1>
          <p>{item.description}</p>
        </div>
        <span className="module-page__badge">
          <Sparkles size={14} /> Coming in a future milestone
        </span>
      </div>

      <div className="module-intro-card">
        <div className="module-intro-card__icon">
          <Icon aria-hidden="true" size={25} strokeWidth={1.7} />
        </div>
        <div className="module-intro-card__copy">
          <span className="eyebrow">MODULE FOUNDATION</span>
          <h2>{item.label} workspace</h2>
          <p>
            This page is a navigation-ready placeholder. Module features and
            hospital data connections will be added in a later milestone.
          </p>
        </div>
        <ArrowUpRight
          aria-hidden="true"
          className="module-intro-card__arrow"
          size={20}
        />
      </div>

      <div className="placeholder-grid">
        <article className="placeholder-card">
          <span className="placeholder-card__number">01</span>
          <h3>A clear place to start</h3>
          <p>
            This module will have its own focused tools and information when it
            is implemented.
          </p>
        </article>
        <article className="placeholder-card">
          <span className="placeholder-card__number">02</span>
          <h3>Designed for your team</h3>
          <p>
            The workspace will be shaped around the people and processes that
            use it.
          </p>
        </article>
        <article className="placeholder-card">
          <span className="placeholder-card__number">03</span>
          <h3>Built with care</h3>
          <p>
            Secure, reliable workflows will be developed in future project
            milestones.
          </p>
        </article>
      </div>
      <p className="placeholder-disclaimer">
        This is a static preview page. It does not display or save patient,
        clinical, or billing records.
      </p>
    </section>
  );
}
