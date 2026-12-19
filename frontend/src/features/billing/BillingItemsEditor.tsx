import { Plus, Trash2 } from "lucide-react";
import { formatRupees } from "./money";
import { invoiceCategories, type CalculatedInvoiceItem } from "./types";

interface BillingItemsEditorProps {
  items: CalculatedInvoiceItem[];
  errors: Record<string, string>;
  onAdd: () => void;
  onChange: (
    itemId: string,
    field: "description" | "category" | "quantity" | "unitPrice",
    value: string,
  ) => void;
  onRemove: (itemId: string) => void;
}

export default function BillingItemsEditor({
  items,
  errors,
  onAdd,
  onChange,
  onRemove,
}: BillingItemsEditorProps) {
  return (
    <section aria-labelledby="billing-items-title" className="billing-card">
      <div className="billing-card__heading">
        <div>
          <div className="billing-section-kicker">INVOICE DETAILS</div>
          <h2 id="billing-items-title">Services &amp; items</h2>
          <p>Add consultation, tests, and services to this invoice.</p>
        </div>
        <button className="billing-add-button" onClick={onAdd} type="button">
          <Plus aria-hidden="true" size={15} />
          Add item
        </button>
      </div>

      <div aria-label="Invoice items" className="billing-items" role="group">
        <div aria-hidden="true" className="billing-items__labels">
          <span>Description</span>
          <span>Category</span>
          <span>Qty</span>
          <span>Unit price</span>
          <span>Line total</span>
          <span />
        </div>
        {items.map((item, index) => (
          <div className="billing-item-row" key={item.id}>
            <label className="billing-field billing-item-row__description">
              <span className="billing-mobile-label">Description</span>
              <input
                aria-label={`Item ${index + 1} description`}
                aria-invalid={Boolean(errors[`${item.id}-description`])}
                maxLength={100}
                onChange={(event) =>
                  onChange(item.id, "description", event.target.value)
                }
                placeholder="e.g. Consultation"
                value={item.description}
              />
              {errors[`${item.id}-description`] && (
                <span className="billing-field__error">
                  {errors[`${item.id}-description`]}
                </span>
              )}
            </label>

            <label className="billing-field billing-item-row__category">
              <span className="billing-mobile-label">Category</span>
              <select
                aria-label={`Item ${index + 1} category`}
                onChange={(event) =>
                  onChange(item.id, "category", event.target.value)
                }
                value={item.category}
              >
                {invoiceCategories.map((category) => (
                  <option key={category} value={category}>
                    {category}
                  </option>
                ))}
              </select>
            </label>

            <label className="billing-field billing-item-row__quantity">
              <span className="billing-mobile-label">Quantity</span>
              <input
                aria-label={`Item ${index + 1} quantity`}
                aria-invalid={Boolean(errors[`${item.id}-quantity`])}
                inputMode="numeric"
                onChange={(event) =>
                  onChange(item.id, "quantity", event.target.value)
                }
                type="number"
                value={item.quantity}
              />
              {errors[`${item.id}-quantity`] && (
                <span className="billing-field__error">
                  {errors[`${item.id}-quantity`]}
                </span>
              )}
            </label>

            <label className="billing-field billing-item-row__price">
              <span className="billing-mobile-label">Unit price (₹)</span>
              <span className="billing-input-prefix">₹</span>
              <input
                aria-label={`Item ${index + 1} unit price`}
                aria-invalid={Boolean(errors[`${item.id}-unitPrice`])}
                className="billing-field__with-prefix"
                inputMode="decimal"
                maxLength={15}
                onChange={(event) =>
                  onChange(item.id, "unitPrice", event.target.value)
                }
                placeholder="0.00"
                value={item.unitPrice}
              />
              {errors[`${item.id}-unitPrice`] && (
                <span className="billing-field__error">
                  {errors[`${item.id}-unitPrice`]}
                </span>
              )}
            </label>

            <div
              aria-label={`Item ${index + 1} line total`}
              className="billing-item-row__total"
            >
              <span className="billing-mobile-label">Line total</span>
              <strong>
                {item.lineTotalPaise === null
                  ? "—"
                  : formatRupees(item.lineTotalPaise)}
              </strong>
            </div>

            <button
              aria-label={`Remove item ${index + 1}`}
              className="billing-remove-button"
              onClick={() => onRemove(item.id)}
              type="button"
            >
              <Trash2 aria-hidden="true" size={16} />
            </button>
          </div>
        ))}
        {errors.items && (
          <div className="billing-form-error" role="alert">
            {errors.items}
          </div>
        )}
      </div>
      <div className="billing-items__footnote">
        All amounts are entered in rupees and calculated in paise.
      </div>
    </section>
  );
}
