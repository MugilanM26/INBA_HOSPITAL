export const invoiceCategories = [
  "Consultation",
  "Doctor Fee",
  "Laboratory",
  "Pharmacy",
  "Other Services",
] as const;

export type InvoiceCategory = (typeof invoiceCategories)[number];
export type PaymentMethod = "Cash" | "UPI" | "Card";

export interface InvoiceItem {
  id: string;
  description: string;
  category: InvoiceCategory;
  quantity: string;
  unitPrice: string;
}

export interface CalculatedInvoiceItem extends InvoiceItem {
  quantityValue: number | null;
  unitPricePaise: number | null;
  lineTotalPaise: number | null;
}

export interface InvoiceTotals {
  items: CalculatedInvoiceItem[];
  subtotalPaise: number;
  hasSubtotalOverflow: boolean;
  discountPaise: number | null;
  grandTotalPaise: number;
  amountPaidPaise: number | null;
  balanceDuePaise: number | null;
}

export interface PaymentReceipt {
  payment: {
    id: string;
    receipt_number: string;
    amount: string | number;
    method: PaymentMethod;
    reference_number: string | null;
    collected_by: string;
    collector_username: string | null;
    collected_at: string;
  };
  invoice_number: string;
  patient: {
    id: string;
    registration_number: string;
    name: string;
    mobile_number: string;
  };
  remaining_balance: string | number;
}

export interface InvoiceDetails {
  hospitalName: string;
  hospitalAddress: string | null;
  invoiceNumber: string;
  invoiceDate: string;
  status: string;
  paymentStatus: string;
  patient: {
    name: string;
    registrationNumber: string;
    mobileNumber: string;
  };
  items: CalculatedInvoiceItem[];
  subtotalPaise: number;
  discountPaise: number;
  taxPaise: number;
  grandTotalPaise: number;
  amountPaidPaise: number;
  balanceDuePaise: number;
}

export interface HospitalBillingSettings {
  name: string;
  address: string | null;
  tax_enabled: false;
}

export function decimalToPaise(value: string | number): number {
  const parsed = Number(String(value));
  if (!Number.isFinite(parsed) || parsed < 0 || !Number.isSafeInteger(parsed * 100)) {
    throw new Error("The server returned an invalid invoice amount.");
  }
  return Math.round(parsed * 100);
}
