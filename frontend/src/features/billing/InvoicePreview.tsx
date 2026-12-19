import { formatInvoiceDate, formatRupees } from "./money";
import type { InvoiceDetails } from "./types";

interface InvoicePreviewProps {
  invoice: InvoiceDetails;
}

export default function InvoicePreview({ invoice }: InvoicePreviewProps) {
  return (
    <article aria-label="Invoice preview" className="invoice-paper">
      <header className="invoice-paper__header">
        <img
          alt="INBA Hospital logo"
          className="invoice-paper__logo"
          src="/assets/inba-hospital-logo.jpeg"
        />
        <div className="invoice-paper__hospital">
          <strong>{invoice.hospitalName.toUpperCase()}</strong>
          {invoice.hospitalAddress && <span>{invoice.hospitalAddress}</span>}
        </div>
        <div className="invoice-paper__type">
          <span>INVOICE</span>
          <strong>{invoice.invoiceNumber}</strong>
        </div>
      </header>

      <div className="invoice-paper__patient">
        <div className="invoice-paper__patient-main">
          <span className="invoice-paper__label">BILLED TO</span>
          <strong>{invoice.patient.name}</strong>
          <span>Registration: {invoice.patient.registrationNumber}</span>
          <span>{invoice.patient.mobileNumber}</span>
        </div>
        <div className="invoice-paper__patient-meta">
          <div>
            <span className="invoice-paper__label">PAYMENT STATUS</span>
            <strong>{invoice.paymentStatus.replaceAll("_", " ")}</strong>
          </div>
          <div>
            <span className="invoice-paper__label">INVOICE DATE</span>
            <strong>{formatInvoiceDate(invoice.invoiceDate)}</strong>
          </div>
        </div>
      </div>

      <table className="invoice-table">
        <thead>
          <tr>
            <th>DESCRIPTION</th>
            <th>CATEGORY</th>
            <th className="invoice-table__number">QTY</th>
            <th className="invoice-table__number">UNIT PRICE</th>
            <th className="invoice-table__number">AMOUNT</th>
          </tr>
        </thead>
        <tbody>
          {invoice.items.map((item) => (
            <tr key={item.id}>
              <td>{item.description}</td>
              <td>{item.category}</td>
              <td className="invoice-table__number">{item.quantityValue}</td>
              <td className="invoice-table__number">
                {formatRupees(item.unitPricePaise ?? 0)}
              </td>
              <td className="invoice-table__number">
                {formatRupees(item.lineTotalPaise ?? 0)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      <div className="invoice-paper__bottom">
        <div className="invoice-paper__thanks">
          <span>Thank you.</span>
          <small>Keep this invoice for your records.</small>
        </div>
        <div className="invoice-paper__totals">
          <div>
            <span>Subtotal</span>
            <strong>{formatRupees(invoice.subtotalPaise)}</strong>
          </div>
          <div>
            <span>Discount</span>
            <strong>− {formatRupees(invoice.discountPaise)}</strong>
          </div>
          {invoice.taxPaise > 0 && (
            <div>
              <span>Tax</span>
              <strong>{formatRupees(invoice.taxPaise)}</strong>
            </div>
          )}
          <div className="invoice-paper__grand-total">
            <span>Grand total</span>
            <strong>{formatRupees(invoice.grandTotalPaise)}</strong>
          </div>
          <div>
            <span>Amount paid</span>
            <strong>{formatRupees(invoice.amountPaidPaise)}</strong>
          </div>
          <div className="invoice-paper__balance">
            <span>Outstanding balance</span>
            <strong>{formatRupees(invoice.balanceDuePaise)}</strong>
          </div>
        </div>
      </div>

      <footer className="invoice-paper__footer">
        <span>Keep this invoice for your records.</span>
        <span>{invoice.hospitalName.toUpperCase()}</span>
      </footer>
    </article>
  );
}
