import { useCallback, useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import {
  Download,
  FileText,
  LockKeyhole,
  Printer,
  Search,
  ShieldCheck,
} from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import { apiErrorMessage, apiRequest } from "../../services/api";
import BillingItemsEditor from "./BillingItemsEditor";
import { downloadInvoicePdf, downloadPaymentReceiptPdf } from "./billingPdf";
import InvoicePreview from "./InvoicePreview";
import {
  calculateInvoiceTotals,
  formatInvoiceDate,
  formatRupees,
  parseRupeesToPaise,
} from "./money";
import type {
  CalculatedInvoiceItem,
  HospitalBillingSettings,
  InvoiceCategory,
  InvoiceDetails,
  InvoiceItem,
  PaymentMethod,
  PaymentReceipt,
} from "./types";
import { decimalToPaise, invoiceCategories } from "./types";
import "./billing.css";

type MoneyValue = string | number;

interface ApiPatient {
  id: string;
  registration_number: string;
  name: string;
  date_of_birth: string | null;
  age_at_registration: number | null;
  gender: string;
  mobile_number: string;
  address: string;
}

interface PatientSearchResult {
  items: ApiPatient[];
  total: number;
}

interface ApiInvoiceItem {
  id: string;
  description: string;
  category: InvoiceCategory;
  quantity: number;
  unit_price: MoneyValue;
  line_total: MoneyValue;
}

interface ApiPayment {
  id: string;
  receipt_number: string;
  amount: MoneyValue;
  method: PaymentMethod;
  reference_number: string | null;
  collected_by: string;
  collector_username: string | null;
  collected_at: string;
}

interface ApiInvoice {
  id: string;
  invoice_number: string | null;
  invoice_date: string;
  status: "DRAFT" | "FINALIZED" | "CANCELLED";
  payment_status: string;
  patient: Pick<ApiPatient, "id" | "registration_number" | "name" | "mobile_number">;
  items: ApiInvoiceItem[];
  subtotal: MoneyValue;
  discount: MoneyValue;
  tax_amount: MoneyValue;
  total: MoneyValue;
  paid_amount: MoneyValue;
  outstanding_balance: MoneyValue;
  payments: ApiPayment[];
  created_at: string;
  finalized_at: string | null;
}

interface InvoicePageResult {
  items: ApiInvoice[];
  total: number;
  limit: number;
  offset: number;
}

interface PaymentCollectionResult {
  invoice: ApiInvoice;
  receipt: PaymentReceipt;
}

const PAGE_SIZE = 25;

function toInvoiceDetails(
  invoice: ApiInvoice,
  settings: HospitalBillingSettings,
): InvoiceDetails {
  const items: CalculatedInvoiceItem[] = invoice.items.map((item) => {
    const unitPricePaise = decimalToPaise(item.unit_price);
    const lineTotalPaise = decimalToPaise(item.line_total);
    return {
      id: item.id,
      description: item.description,
      category: item.category,
      quantity: String(item.quantity),
      unitPrice: String(item.unit_price),
      quantityValue: item.quantity,
      unitPricePaise,
      lineTotalPaise,
    };
  });
  return {
    hospitalName: settings.name,
    hospitalAddress: settings.address,
    invoiceNumber: invoice.invoice_number ?? "DRAFT",
    invoiceDate: invoice.invoice_date,
    status: invoice.status,
    paymentStatus: invoice.payment_status,
    patient: {
      name: invoice.patient.name,
      registrationNumber: invoice.patient.registration_number,
      mobileNumber: invoice.patient.mobile_number,
    },
    items,
    subtotalPaise: decimalToPaise(invoice.subtotal),
    discountPaise: decimalToPaise(invoice.discount),
    taxPaise: decimalToPaise(invoice.tax_amount),
    grandTotalPaise: decimalToPaise(invoice.total),
    amountPaidPaise: decimalToPaise(invoice.paid_amount),
    balanceDuePaise: decimalToPaise(invoice.outstanding_balance),
  };
}

function formatMoney(value: MoneyValue): string {
  return formatRupees(decimalToPaise(value));
}

function createEmptyItem(id: string): InvoiceItem {
  return {
    id,
    description: "",
    category: "Other Services",
    quantity: "1",
    unitPrice: "",
  };
}

function formatDateTime(value: string): string {
  return new Intl.DateTimeFormat("en-IN", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: "Asia/Kolkata",
  }).format(new Date(value));
}

export default function BillingPage() {
  const { user } = useAuth();
  const [settings, setSettings] = useState<HospitalBillingSettings | null>(null);
  const [patients, setPatients] = useState<ApiPatient[]>([]);
  const [patientSearch, setPatientSearch] = useState("");
  const [selectedPatient, setSelectedPatient] = useState<ApiPatient | null>(null);
  const [items, setItems] = useState<InvoiceItem[]>([createEmptyItem("item-1")]);
  const [discountInput, setDiscountInput] = useState("0.00");
  const [draft, setDraft] = useState<ApiInvoice | null>(null);
  const [invoiceRows, setInvoiceRows] = useState<ApiInvoice[]>([]);
  const [invoiceTotal, setInvoiceTotal] = useState(0);
  const [invoiceQuery, setInvoiceQuery] = useState("");
  const [paymentFilter, setPaymentFilter] = useState("");
  const [offset, setOffset] = useState(0);
  const [selectedInvoice, setSelectedInvoice] = useState<ApiInvoice | null>(null);
  const [paymentAmount, setPaymentAmount] = useState("");
  const [paymentMethod, setPaymentMethod] = useState<PaymentMethod>("Cash");
  const [paymentReference, setPaymentReference] = useState("");
  const [refundPaymentId, setRefundPaymentId] = useState("");
  const [refundAmount, setRefundAmount] = useState("");
  const [refundReason, setRefundReason] = useState("");
  const [refundConfirmed, setRefundConfirmed] = useState(false);
  const [creditAmount, setCreditAmount] = useState("");
  const [creditReason, setCreditReason] = useState("");
  const [cancelReason, setCancelReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [loadingInvoices, setLoadingInvoices] = useState(true);
  const [searchingPatients, setSearchingPatients] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [touchedFields, setTouchedFields] = useState<Set<string>>(() => new Set());
  const [billingServiceState, setBillingServiceState] = useState<
    "checking" | "available" | "unavailable"
  >("checking");
  const itemCounter = useRef(2);
  const idempotency = useRef<{ fingerprint: string; key: string } | null>(null);

  const totals = useMemo(
    () => calculateInvoiceTotals(items, discountInput, ""),
    [discountInput, items],
  );
  const fieldErrors: Record<string, string> = {};
  if (items.length === 0) {
    fieldErrors.items = "Add at least one invoice item.";
  }
  for (const item of totals.items) {
    if (!item.description.trim()) {
      fieldErrors[`${item.id}-description`] = "Enter an item description.";
    }
    if (item.quantityValue === null) {
      fieldErrors[`${item.id}-quantity`] =
        "Quantity must be a whole number above zero.";
    }
    if (item.unitPricePaise === null) {
      fieldErrors[`${item.id}-unitPrice`] =
        "Enter a valid non-negative amount.";
    }
  }
  const discountPaise =
    discountInput.trim() === "" ? 0 : parseRupeesToPaise(discountInput);
  if (discountPaise === null || discountPaise < 0) {
    fieldErrors.discount = "Enter a valid non-negative discount.";
  } else if (discountPaise > totals.subtotalPaise) {
    fieldErrors.discount = "Discount cannot exceed the subtotal.";
  }
  if (totals.hasSubtotalOverflow) {
    fieldErrors.subtotal = "Invoice subtotal exceeds the supported amount.";
  }
  const validItems = totals.items.every(
    (item) =>
      item.description.trim() &&
      item.quantityValue !== null &&
      item.unitPricePaise !== null,
  );
  const formIsValid =
    selectedPatient !== null &&
    items.length > 0 &&
    validItems &&
    discountPaise !== null &&
    discountPaise >= 0 &&
    discountPaise <= totals.subtotalPaise &&
    !totals.hasSubtotalOverflow;
  const visibleFieldErrors = Object.fromEntries(
    Object.entries(fieldErrors).filter(
      ([field]) =>
        field === "items" ||
        field === "subtotal" ||
        touchedFields.has(field),
    ),
  );

  const loadInvoices = useCallback(async () => {
    setLoadingInvoices(true);
    try {
      const params = new URLSearchParams({
        limit: String(PAGE_SIZE),
        offset: String(offset),
      });
      if (invoiceQuery.trim()) {
        params.set("query", invoiceQuery.trim());
      }
      if (paymentFilter) {
        params.set("payment_status", paymentFilter);
      }
      const result = await apiRequest<InvoicePageResult>(
        `/billing/invoices?${params.toString()}`,
      );
      setInvoiceRows(result.items);
      setInvoiceTotal(result.total);
      setBillingServiceState("available");
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
      setInvoiceRows([]);
      setInvoiceTotal(0);
      setBillingServiceState("unavailable");
    } finally {
      setLoadingInvoices(false);
    }
  }, [invoiceQuery, offset, paymentFilter]);

  useEffect(() => {
    let active = true;
    void apiRequest<HospitalBillingSettings>("/billing/settings")
      .then((result) => {
        if (active) {
          setSettings(result);
        }
      })
      .catch((requestError: unknown) => {
        if (active) {
          setError(apiErrorMessage(requestError));
        }
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    void loadInvoices();
  }, [loadInvoices]);

  async function searchPatients(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSearchingPatients(true);
    setError("");
    try {
      const params = new URLSearchParams({ limit: "10" });
      if (patientSearch.trim()) {
        params.set("query", patientSearch.trim());
      }
      const result = await apiRequest<PatientSearchResult>(
        `/patients?${params.toString()}`,
      );
      setPatients(result.items);
      setNotice(
        result.items.length === 0
          ? "No matching registered patients were found."
          : "",
      );
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setSearchingPatients(false);
    }
  }

  function buildDraftPayload() {
    if (!selectedPatient || !formIsValid || discountPaise === null) {
      return null;
    }
    return {
      patient_id: selectedPatient.id,
      discount: (discountPaise / 100).toFixed(2),
      items: totals.items.map((item) => ({
        description: item.description.trim(),
        category: item.category,
        quantity: item.quantityValue,
        unit_price: item.unitPrice.trim(),
      })),
    };
  }

  async function saveDraft() {
    const payload = buildDraftPayload();
    if (!payload) {
      setError("Complete the required patient and invoice fields first.");
      return;
    }
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const saved = await apiRequest<ApiInvoice>(
        draft ? `/billing/invoices/${draft.id}` : "/billing/invoices",
        { method: draft ? "PATCH" : "POST", body: payload },
      );
      setDraft(saved);
      setSelectedInvoice(saved);
      setNotice("Draft saved. Review it, then finalize to create an invoice number.");
      await loadInvoices();
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setBusy(false);
    }
  }

  async function finalizeDraft() {
    if (!draft) {
      setError("Save the invoice draft before finalizing.");
      return;
    }
    if (!window.confirm("Finalize this invoice? Finalized amounts and items cannot be edited.")) {
      return;
    }
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const payload = buildDraftPayload();
      if (!payload) {
        setError("Complete the required patient and invoice fields first.");
        return;
      }
      await apiRequest<ApiInvoice>(`/billing/invoices/${draft.id}`, {
        method: "PATCH",
        body: payload,
      });
      const finalized = await apiRequest<ApiInvoice>(
        `/billing/invoices/${draft.id}/finalize`,
        { method: "POST" },
      );
      setDraft(null);
      setSelectedInvoice(finalized);
      setItems([createEmptyItem(`item-${itemCounter.current++}`)]);
      setDiscountInput("0.00");
      setSelectedPatient(null);
      setPatientSearch("");
      setNotice(`Invoice ${finalized.invoice_number} finalized.`);
      await loadInvoices();
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setBusy(false);
    }
  }

  async function openInvoice(invoiceId: string) {
    setError("");
    try {
      const invoice = await apiRequest<ApiInvoice>(
        `/billing/invoices/${invoiceId}`,
      );
      setSelectedInvoice(invoice);
      setRefundPaymentId("");
      if (invoice.status === "DRAFT") {
        setDraft(invoice);
        const patient: ApiPatient = {
          ...invoice.patient,
          date_of_birth: null,
          age_at_registration: null,
          gender: "Not recorded",
          address: "",
        };
        setSelectedPatient(patient);
        setPatientSearch(
          `${invoice.patient.registration_number} · ${invoice.patient.name}`,
        );
        setItems(
          invoice.items.map((item) => ({
            id: item.id,
            description: item.description,
            category: item.category,
            quantity: String(item.quantity),
            unitPrice: String(item.unit_price),
          })),
        );
        setDiscountInput(String(invoice.discount));
      } else {
        setDraft(null);
      }
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    }
  }

  function paymentIdempotencyKey(request: object): string {
    const fingerprint = JSON.stringify(request);
    if (!idempotency.current || idempotency.current.fingerprint !== fingerprint) {
      idempotency.current = { fingerprint, key: crypto.randomUUID() };
    }
    return idempotency.current.key;
  }

  async function collectPayment(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedInvoice || !paymentAmount.trim()) {
      return;
    }
    const amount = parseRupeesToPaise(paymentAmount);
    const outstanding = decimalToPaise(selectedInvoice.outstanding_balance);
    if (amount === null || amount <= 0) {
      setError("Enter a payment amount with up to two decimal places.");
      return;
    }
    if (amount > outstanding) {
      setError("Payment cannot exceed the outstanding balance.");
      return;
    }
    const request = {
      amount: paymentAmount.trim(),
      method: paymentMethod,
      reference_number: paymentReference.trim() || null,
    };
    const idempotencyKey = paymentIdempotencyKey(request);
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await apiRequest<PaymentCollectionResult>(
        `/billing/invoices/${selectedInvoice.id}/payments`,
        {
          method: "POST",
          body: { ...request, idempotency_key: idempotencyKey },
        },
      );
      setSelectedInvoice(result.invoice);
      setPaymentAmount("");
      setPaymentReference("");
      idempotency.current = null;
      setNotice(`Payment recorded. Receipt ${result.receipt.payment.receipt_number}.`);
      await loadInvoices();
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setBusy(false);
    }
  }

  async function refreshSelectedInvoice(invoiceId = selectedInvoice?.id) {
    if (!invoiceId) {
      return;
    }
    const invoice = await apiRequest<ApiInvoice>(`/billing/invoices/${invoiceId}`);
    setSelectedInvoice(invoice);
    await loadInvoices();
  }

  async function issueCreditNote(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedInvoice) {
      return;
    }
    const idempotencyKey = paymentIdempotencyKey({
      amount: creditAmount.trim(),
      reason: creditReason.trim(),
      type: "credit",
    });
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await apiRequest<ApiInvoice>(
        `/billing/invoices/${selectedInvoice.id}/credit-notes`,
        {
          method: "POST",
          body: {
            amount: creditAmount.trim(),
            reason: creditReason.trim(),
            idempotency_key: idempotencyKey,
          },
        },
      );
      idempotency.current = null;
      setCreditAmount("");
      setCreditReason("");
      setNotice("Credit note recorded.");
      await refreshSelectedInvoice();
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setBusy(false);
    }
  }

  async function recordRefund(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedInvoice || !refundPaymentId || !refundConfirmed) {
      return;
    }
    const idempotencyKey = paymentIdempotencyKey({
      amount: refundAmount.trim(),
      reason: refundReason.trim(),
      paymentId: refundPaymentId,
      type: "refund",
    });
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await apiRequest<PaymentReceipt>(
        `/billing/payments/${refundPaymentId}/refunds`,
        {
          method: "POST",
          body: {
            amount: refundAmount.trim(),
            reason: refundReason.trim(),
            idempotency_key: idempotencyKey,
            external_refund_confirmed: true,
          },
        },
      );
      idempotency.current = null;
      setRefundPaymentId("");
      setRefundAmount("");
      setRefundReason("");
      setRefundConfirmed(false);
      setNotice("Externally processed refund recorded.");
      await refreshSelectedInvoice();
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setBusy(false);
    }
  }

  async function cancelInvoice(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedInvoice || !cancelReason.trim()) {
      return;
    }
    if (!window.confirm("Cancel this invoice? This action is recorded and cannot be undone.")) {
      return;
    }
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await apiRequest<ApiInvoice>(
        `/billing/invoices/${selectedInvoice.id}/cancel`,
        { method: "POST", body: { reason: cancelReason.trim() } },
      );
      setCancelReason("");
      setNotice("Invoice cancellation recorded.");
      await refreshSelectedInvoice();
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setBusy(false);
    }
  }

  function updateItem(
    itemId: string,
    field: "description" | "category" | "quantity" | "unitPrice",
    value: string,
  ) {
    setTouchedFields((current) => new Set(current).add(`${itemId}-${field}`));
    setItems((current) =>
      current.map((item) => {
        if (item.id !== itemId) {
          return item;
        }
        if (field === "category") {
          const category = invoiceCategories.find(
            (candidate) => candidate === value,
          );
          return category ? { ...item, category } : item;
        }
        return { ...item, [field]: value };
      }),
    );
  }

  async function downloadSelectedInvoice() {
    if (!selectedInvoice || !settings || !selectedInvoice.invoice_number) {
      return;
    }
    try {
      await downloadInvoicePdf(toInvoiceDetails(selectedInvoice, settings));
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    }
  }

  async function downloadReceipt(receiptNumber: string) {
    if (!settings) {
      return;
    }
    setError("");
    try {
      const receipt = await apiRequest<PaymentReceipt>(
        `/billing/receipts/${receiptNumber}`,
      );
      await downloadPaymentReceiptPdf(receipt, settings.name, settings.address);
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    }
  }

  const canApproveFinancialActions = user?.role === "ADMIN";
  const calculatedSubtotal = totals.subtotalPaise;

  function startNewInvoice() {
    setDraft(null);
    setSelectedInvoice(null);
    setSelectedPatient(null);
    setPatientSearch("");
    setPatients([]);
    setItems([createEmptyItem(`item-${itemCounter.current++}`)]);
    setDiscountInput("0.00");
    setTouchedFields(new Set());
    setError("");
    setNotice("");
  }

  return (
    <section className="billing-page">
      <div className="page-heading billing-page__heading">
        <div>
          <div className="eyebrow">RECEPTION · BILLING WORKSPACE</div>
          <h1>Invoices &amp; payments</h1>
          <p>Prepare invoices, record payments already received and review history.</p>
        </div>
        <button
          className="primary-button"
          disabled={Boolean(draft)}
          onClick={startNewInvoice}
          type="button"
        >
          New invoice
        </button>
        <div
          aria-live="polite"
          className={`billing-page__service-state billing-page__service-state--${billingServiceState}`}
        >
          <span />
          {billingServiceState === "checking"
            ? "CHECKING BILLING SERVICE"
            : billingServiceState === "available"
              ? "CONNECTED TO HOSPITAL RECORDS"
              : "BILLING SERVICE UNAVAILABLE"}
        </div>
      </div>

      <div className="billing-safety-note">
        <ShieldCheck aria-hidden="true" size={16} />
        <span>
          <strong>Financial records are saved.</strong> The API calculates totals.
          Cash, UPI and Card record payments already received; no payment gateway
          is connected. Tax remains disabled.
        </span>
      </div>

      {error && <div className="form-alert" role="alert">{error}</div>}
      {notice && <div className="form-success" role="status">{notice}</div>}

      <div className="billing-layout">
        <div className="billing-form-column">
          <section aria-labelledby="billing-patient-title" className="billing-card">
            <div className="billing-card__heading">
              <div>
                <div className="billing-section-kicker">PATIENT &amp; INVOICE</div>
                <h2 id="billing-patient-title">Invoice information</h2>
                <p>Select an actual registered patient.</p>
              </div>
              <span className="billing-card__step">01</span>
            </div>
            <form
              className="billing-patient-fields real-patient-search"
              onSubmit={(event) => void searchPatients(event)}
            >
              <label className="billing-field billing-field--wide">
                <span>Search registered patients <b>*</b></span>
                <span className="billing-input-wrap">
                  <Search aria-hidden="true" size={15} />
                  <input
                    onChange={(event) => setPatientSearch(event.target.value)}
                    placeholder="Registration no., name or mobile"
                    value={patientSearch}
                  />
                </span>
              </label>
              <button
                className="billing-secondary-button"
                disabled={searchingPatients}
                type="submit"
              >
                {searchingPatients ? "Searching..." : "Find patient"}
              </button>
            </form>

            {patients.length > 0 && !selectedPatient && (
              <div className="patient-suggestions">
                {patients.map((patient) => (
                  <button
                    className="patient-suggestion"
                    key={patient.id}
                    onClick={() => {
                      setSelectedPatient(patient);
                      setPatientSearch(
                        `${patient.registration_number} · ${patient.name}`,
                      );
                      setPatients([]);
                    }}
                    type="button"
                  >
                    <strong>{patient.name}</strong>
                    <span>
                      {patient.registration_number} · {patient.mobile_number}
                    </span>
                  </button>
                ))}
              </div>
            )}

            {selectedPatient ? (
              <div className="billing-patient-card">
                <div className="billing-patient-card__avatar">
                  {selectedPatient.name.slice(0, 2).toUpperCase()}
                </div>
                <div className="billing-patient-card__name">
                  <strong>{selectedPatient.name}</strong>
                  <span>{selectedPatient.registration_number}</span>
                </div>
                <div className="billing-patient-card__detail">
                  <span>{selectedPatient.gender.toUpperCase()}</span>
                  <strong>
                    {selectedPatient.age_at_registration === null
                      ? selectedPatient.date_of_birth ?? "Age not recorded"
                      : `Age ${selectedPatient.age_at_registration}`}
                  </strong>
                </div>
                <div className="billing-patient-card__detail">
                  <span>MOBILE</span>
                  <strong>{selectedPatient.mobile_number}</strong>
                </div>
                <button
                  className="text-button"
                  onClick={() => {
                    setSelectedPatient(null);
                    setPatientSearch("");
                  }}
                  type="button"
                >
                  Change
                </button>
              </div>
            ) : (
              <div className="billing-patient-empty">
                Search and select a registered patient before creating a draft.
              </div>
            )}
          </section>

          <BillingItemsEditor
            errors={visibleFieldErrors}
            items={totals.items}
            onAdd={() =>
              setItems((current) => [
                ...current,
                createEmptyItem(`item-${itemCounter.current++}`),
              ])
            }
            onChange={updateItem}
            onRemove={(id) =>
              setItems((current) => current.filter((item) => item.id !== id))
            }
          />

          <section className="billing-card">
            <div className="billing-card__heading">
              <div>
                <div className="billing-section-kicker">TOTALS</div>
                <h2>Discount &amp; payment</h2>
                <p>Tax is disabled. The backend recomputes every total.</p>
              </div>
              <span className="billing-card__step">02</span>
            </div>
            <label className="billing-field billing-discount-field">
              <span>Discount</span>
              <span className="billing-input-wrap">
                <span className="billing-input-prefix">₹</span>
                <input
                  aria-invalid={Boolean(fieldErrors.discount)}
                  inputMode="decimal"
                  onChange={(event) => setDiscountInput(event.target.value)}
                  value={discountInput}
                />
              </span>
              {visibleFieldErrors.discount && (
                <span className="billing-field__error">
                  {visibleFieldErrors.discount}
                </span>
              )}
            </label>
            {fieldErrors.subtotal && (
              <div className="billing-form-error" role="alert">
                {fieldErrors.subtotal}
              </div>
            )}
            <div className="invoice-edit-actions">
              <button
                className="secondary-button"
                disabled={busy || !formIsValid || billingServiceState !== "available"}
                onClick={() => void saveDraft()}
                type="button"
              >
                <FileText size={15} />
                {busy ? "Saving..." : draft ? "Update draft" : "Save draft"}
              </button>
              {draft && (
                <button
                  className="primary-button"
                  disabled={busy || !formIsValid}
                  onClick={() => void finalizeDraft()}
                  type="button"
                >
                  {busy ? "Finalizing..." : "Finalize invoice"}
                </button>
              )}
              {draft && (
                <button
                  className="text-button"
                  onClick={() => {
                    setDraft(null);
                    setSelectedInvoice(null);
                  }}
                  type="button"
                >
                  New invoice
                </button>
              )}
            </div>
          </section>
        </div>

        <aside aria-label="Invoice totals" className="billing-summary-column">
          <section className="billing-summary-card">
            <div className="billing-summary-card__heading">
              <div>
                <div className="billing-section-kicker">SERVER-CHECKED PREVIEW</div>
                <h2>Bill overview</h2>
              </div>
              <span className="billing-summary-card__icon"><FileText size={17} /></span>
            </div>
            <div className="billing-summary-card__patient">
              <span>Patient</span>
              <strong>{selectedPatient?.name ?? "Not selected"}</strong>
            </div>
            <div className="billing-summary-card__line">
              <span>Items <small>({items.length})</small></span>
              <strong>{formatRupees(calculatedSubtotal)}</strong>
            </div>
            <div className="billing-summary-card__line">
              <span>Discount</span>
              <strong>− {formatRupees(discountPaise ?? 0)}</strong>
            </div>
            <div className="billing-summary-card__grand">
              <span>Estimated total</span>
              <strong>{formatRupees(totals.grandTotalPaise)}</strong>
            </div>
            <div className="billing-summary-card__hint">
              <LockKeyhole size={14} /> Final totals are calculated by the API.
            </div>
          </section>
          <div className="billing-privacy-note">
            <LockKeyhole size={15} />
            <span>Patient details are loaded from registered records.</span>
          </div>
        </aside>
      </div>

      <section className="billing-preview-section">
        <div className="billing-preview-heading">
          <div>
            <div className="billing-section-kicker">PERSISTED BILLING RECORDS</div>
            <h2>Invoice history</h2>
            <p>Search invoices and review payment status. Drafts are not printable.</p>
          </div>
        </div>
        <div className="records-toolbar billing-history-toolbar">
          <form
            className="search-input"
            onSubmit={(event) => {
              event.preventDefault();
              setOffset(0);
              void loadInvoices();
            }}
          >
            <Search size={16} />
            <input
              onChange={(event) => setInvoiceQuery(event.target.value)}
              placeholder="Invoice no. or patient"
              value={invoiceQuery}
            />
          </form>
          <select
            aria-label="Filter by payment status"
            className="billing-status-select"
            onChange={(event) => {
              setOffset(0);
              setPaymentFilter(event.target.value);
            }}
            value={paymentFilter}
          >
            <option value="">All payment statuses</option>
            <option value="UNPAID">Unpaid</option>
            <option value="PARTIALLY_PAID">Partially paid</option>
            <option value="PAID">Paid</option>
          </select>
          <button
            className="secondary-button"
            onClick={() => void loadInvoices()}
            type="button"
          >
            Search
          </button>
          <span className="records-count">
            {invoiceTotal} invoice{invoiceTotal === 1 ? "" : "s"}
          </span>
        </div>
        <div aria-live="polite" className="billing-history">
          {loadingInvoices ? (
            <div className="billing-preview-placeholder" role="status">
              Loading invoices...
            </div>
          ) : (
            <>
              {invoiceRows.map((invoice) => (
                <button
                  className="billing-history__row"
                  key={invoice.id}
                  onClick={() => void openInvoice(invoice.id)}
                  type="button"
                >
                  <strong>{invoice.invoice_number ?? "Draft invoice"}</strong>
                  <span>
                    {invoice.patient.name} · {invoice.patient.registration_number}
                  </span>
                  <span>{formatInvoiceDate(invoice.invoice_date)}</span>
                  <span>{formatMoney(invoice.total)}</span>
                  <span
                    className={`status-pill status-pill--${invoice.payment_status.toLowerCase()}`}
                  >
                    {invoice.payment_status.replaceAll("_", " ")}
                  </span>
                </button>
              ))}
              {invoiceRows.length === 0 && (
                <div className="billing-preview-placeholder">
                  No saved invoices match this filter.
                </div>
              )}
            </>
          )}
        </div>
        <div className="pagination">
          <span>
            Showing {invoiceTotal === 0 ? 0 : offset + 1}–
            {Math.min(offset + PAGE_SIZE, invoiceTotal)} of {invoiceTotal}
          </span>
          <div>
            <button
              aria-label="Previous invoice page"
              className="icon-button"
              disabled={offset === 0}
              onClick={() => setOffset((value) => Math.max(0, value - PAGE_SIZE))}
              type="button"
            >
              ‹
            </button>
            <button
              aria-label="Next invoice page"
              className="icon-button"
              disabled={offset + PAGE_SIZE >= invoiceTotal}
              onClick={() => setOffset((value) => value + PAGE_SIZE)}
              type="button"
            >
              ›
            </button>
          </div>
        </div>

        {selectedInvoice && (
          <section className="billing-detail-panel">
            <div className="billing-detail-panel__summary">
              <h2>{selectedInvoice.invoice_number ?? "Draft invoice"}</h2>
              <span>
                {selectedInvoice.patient.name} · {selectedInvoice.patient.registration_number}
              </span>
              <span>Status: <strong>{selectedInvoice.status}</strong></span>
              <span>
                Payment: <strong>{selectedInvoice.payment_status.replaceAll("_", " ")}</strong>
              </span>
              {selectedInvoice.invoice_number && settings && (
                <button
                  className="secondary-button"
                  onClick={() => void downloadSelectedInvoice()}
                  type="button"
                >
                  <Download size={15} /> Invoice PDF
                </button>
              )}
              <button
                className="secondary-button"
                onClick={() => window.print()}
                type="button"
              >
                <Printer size={15} /> Print
              </button>
              <button
                className="text-button"
                onClick={() => {
                  setSelectedInvoice(null);
                  setDraft(null);
                }}
                type="button"
              >
                Close
              </button>
            </div>
            {settings && selectedInvoice.invoice_number && (
              <div className="billing-print-preview">
                <InvoicePreview
                  invoice={toInvoiceDetails(selectedInvoice, settings)}
                />
              </div>
            )}
            <div className="table-scroll">
              <table className="data-table">
                <thead>
                  <tr><th>Item</th><th>Category</th><th>Qty</th><th>Unit price</th><th>Amount</th></tr>
                </thead>
                <tbody>
                  {selectedInvoice.items.map((item) => (
                    <tr key={item.id}>
                      <td>{item.description}</td>
                      <td>{item.category}</td>
                      <td>{item.quantity}</td>
                      <td>{formatMoney(item.unit_price)}</td>
                      <td>{formatMoney(item.line_total)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="billing-detail-panel__summary">
              <span>Subtotal <strong>{formatMoney(selectedInvoice.subtotal)}</strong></span>
              <span>Discount <strong>{formatMoney(selectedInvoice.discount)}</strong></span>
              <span>Total <strong>{formatMoney(selectedInvoice.total)}</strong></span>
              <span>Paid <strong>{formatMoney(selectedInvoice.paid_amount)}</strong></span>
              <span>Balance <strong>{formatMoney(selectedInvoice.outstanding_balance)}</strong></span>
            </div>

            {selectedInvoice.status === "FINALIZED" &&
              decimalToPaise(selectedInvoice.outstanding_balance) > 0 && (
                <form className="payment-entry" onSubmit={(event) => void collectPayment(event)}>
                  <h3>Record payment already received</h3>
                  <div className="form-grid form-grid--compact">
                    <label className="form-field">
                      <span>Amount (₹)</span>
                      <input
                        inputMode="decimal"
                        onChange={(event) => setPaymentAmount(event.target.value)}
                        required
                        value={paymentAmount}
                      />
                    </label>
                    <label className="form-field">
                      <span>Method</span>
                      <select
                        onChange={(event) => {
                          const method = (["Cash", "UPI", "Card"] as const).find(
                            (value) => value === event.target.value,
                          );
                          if (method) {
                            setPaymentMethod(method);
                          }
                        }}
                        value={paymentMethod}
                      >
                        <option>Cash</option><option>UPI</option><option>Card</option>
                      </select>
                    </label>
                    <label className="form-field form-field--wide">
                      <span>Reference number <small>Optional</small></span>
                      <input
                        maxLength={120}
                        onChange={(event) => setPaymentReference(event.target.value)}
                        value={paymentReference}
                      />
                    </label>
                  </div>
                  <div className="form-actions">
                    <span className="subtle-text">No card or UPI transaction is processed here.</span>
                    <button className="primary-button" disabled={busy} type="submit">
                      {busy ? "Recording..." : "Record payment"}
                    </button>
                  </div>
                </form>
              )}

            {selectedInvoice.payments.length > 0 && (
              <div className="payment-history">
                <h3>Payments received</h3>
                {selectedInvoice.payments.map((payment) => (
                  <div className="payment-history__row" key={payment.id}>
                    <span>
                      <strong>{payment.receipt_number}</strong>
                      <small>
                        {payment.method} · {formatDateTime(payment.collected_at)} ·{" "}
                        {payment.collector_username ?? "Authorized staff"}
                      </small>
                      {payment.reference_number && (
                        <small>Reference: {payment.reference_number}</small>
                      )}
                    </span>
                    <strong>{formatMoney(payment.amount)}</strong>
                    <button
                      className="secondary-button"
                      onClick={() => void downloadReceipt(payment.receipt_number)}
                      type="button"
                    >
                      <Download size={14} /> Receipt
                    </button>
                    {canApproveFinancialActions && (
                      <button
                        className="text-button"
                        onClick={() => {
                          setRefundPaymentId(payment.id);
                          setRefundAmount(String(payment.amount));
                          setRefundReason("");
                          setRefundConfirmed(false);
                        }}
                        type="button"
                      >
                        Record refund
                      </button>
                    )}
                  </div>
                ))}
              </div>
            )}

            {canApproveFinancialActions &&
              refundPaymentId &&
              selectedInvoice.payments.some((payment) => payment.id === refundPaymentId) && (
                <form className="payment-entry" onSubmit={(event) => void recordRefund(event)}>
                  <h3>Record an externally processed refund</h3>
                  <p>
                    Process the refund using the hospital&apos;s approved external
                    procedure first. This form only records that completed action.
                  </p>
                  <div className="form-grid form-grid--compact">
                    <label className="form-field">
                      <span>Refund amount (₹)</span>
                      <input
                        inputMode="decimal"
                        onChange={(event) => setRefundAmount(event.target.value)}
                        required
                        value={refundAmount}
                      />
                    </label>
                    <label className="form-field form-field--wide">
                      <span>Reason</span>
                      <input
                        maxLength={500}
                        minLength={3}
                        onChange={(event) => setRefundReason(event.target.value)}
                        required
                        value={refundReason}
                      />
                    </label>
                  </div>
                  <label className="inline-options">
                    <input
                      checked={refundConfirmed}
                      onChange={(event) => setRefundConfirmed(event.target.checked)}
                      type="checkbox"
                    />
                    External refund has already been processed.
                  </label>
                  <div className="form-actions">
                    <button
                      className="primary-button"
                      disabled={busy || !refundConfirmed}
                      type="submit"
                    >
                      Record refund
                    </button>
                    <button
                      className="secondary-button"
                      onClick={() => setRefundPaymentId("")}
                      type="button"
                    >
                      Cancel
                    </button>
                  </div>
                </form>
              )}

            {canApproveFinancialActions && selectedInvoice.status === "FINALIZED" && (
              <>
                {decimalToPaise(selectedInvoice.outstanding_balance) > 0 && (
                  <form className="payment-entry" onSubmit={(event) => void issueCreditNote(event)}>
                    <h3>Issue credit note</h3>
                    <p>Credit notes cannot exceed the unpaid balance.</p>
                    <div className="form-grid form-grid--compact">
                      <label className="form-field">
                        <span>Credit amount (₹)</span>
                        <input
                          inputMode="decimal"
                          onChange={(event) => setCreditAmount(event.target.value)}
                          required
                          value={creditAmount}
                        />
                      </label>
                      <label className="form-field form-field--wide">
                        <span>Reason</span>
                        <input
                          maxLength={500}
                          minLength={3}
                          onChange={(event) => setCreditReason(event.target.value)}
                          required
                          value={creditReason}
                        />
                      </label>
                    </div>
                    <button className="secondary-button" disabled={busy} type="submit">
                      Issue credit note
                    </button>
                  </form>
                )}
                {selectedInvoice.payments.length === 0 && (
                  <form className="payment-entry" onSubmit={(event) => void cancelInvoice(event)}>
                    <h3>Cancel invoice</h3>
                    <label className="form-field">
                      <span>Reason</span>
                      <input
                        maxLength={500}
                        minLength={3}
                        onChange={(event) => setCancelReason(event.target.value)}
                        required
                        value={cancelReason}
                      />
                    </label>
                    <button className="secondary-button" disabled={busy} type="submit">
                      Cancel invoice
                    </button>
                  </form>
                )}
              </>
            )}
          </section>
        )}
      </section>
    </section>
  );
}
