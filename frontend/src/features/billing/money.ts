import type {
  CalculatedInvoiceItem,
  InvoiceItem,
  InvoiceTotals,
} from "./types";

const rupeeFormatter = new Intl.NumberFormat("en-IN", {
  maximumFractionDigits: 0,
});

export function parseRupeesToPaise(value: string): number | null {
  const match = /^(-?)(\d+)(?:\.(\d{0,2}))?$/.exec(value.trim());
  if (!match) {
    return null;
  }

  const rupees = Number(match[2]);
  const paise = Number((match[3] ?? "").padEnd(2, "0"));
  const amount = rupees * 100 + paise;

  if (!Number.isSafeInteger(amount)) {
    return null;
  }

  return match[1] === "-" ? -amount : amount;
}

export function formatRupees(amountPaise: number): string {
  const absolutePaise = Math.abs(amountPaise);
  const sign = amountPaise < 0 ? "-" : "";
  const rupees = Math.floor(absolutePaise / 100);
  const paise = (absolutePaise % 100).toString().padStart(2, "0");
  return `${sign}₹${rupeeFormatter.format(rupees)}.${paise}`;
}

export function calculateInvoiceTotals(
  items: InvoiceItem[],
  discountInput: string,
  amountPaidInput: string,
): InvoiceTotals {
  const calculatedItems: CalculatedInvoiceItem[] = items.map((item) => {
    const quantity = Number(item.quantity);
    const quantityValue =
      Number.isSafeInteger(quantity) && quantity > 0 ? quantity : null;
    const unitPricePaise = parseRupeesToPaise(item.unitPrice);
    const validUnitPrice =
      unitPricePaise !== null && unitPricePaise >= 0 ? unitPricePaise : null;
    const lineTotalPaise =
      quantityValue !== null &&
      validUnitPrice !== null &&
      Number.isSafeInteger(quantityValue * validUnitPrice)
        ? quantityValue * validUnitPrice
        : null;

    return {
      ...item,
      quantityValue,
      unitPricePaise: validUnitPrice,
      lineTotalPaise,
    };
  });

  let subtotalPaise = 0;
  let hasSubtotalOverflow = false;
  for (const item of calculatedItems) {
    const lineTotalPaise = item.lineTotalPaise ?? 0;
    if (subtotalPaise > Number.MAX_SAFE_INTEGER - lineTotalPaise) {
      hasSubtotalOverflow = true;
      subtotalPaise = Number.MAX_SAFE_INTEGER;
      break;
    }
    subtotalPaise += lineTotalPaise;
  }
  const discountPaise =
    discountInput.trim() === "" ? 0 : parseRupeesToPaise(discountInput);
  const amountPaidPaise =
    amountPaidInput.trim() === "" ? 0 : parseRupeesToPaise(amountPaidInput);
  const safeDiscount =
    discountPaise !== null && discountPaise >= 0 ? discountPaise : 0;
  const grandTotalPaise = hasSubtotalOverflow
    ? Number.MAX_SAFE_INTEGER
    : Math.max(0, subtotalPaise - safeDiscount);
  const balanceDuePaise =
    amountPaidPaise === null
      ? null
      : grandTotalPaise - amountPaidPaise;

  return {
    items: calculatedItems,
    subtotalPaise,
    hasSubtotalOverflow,
    discountPaise,
    grandTotalPaise,
    amountPaidPaise,
    balanceDuePaise,
  };
}

export function getInvoiceDateValue(date = new Date()): string {
  const parts = new Intl.DateTimeFormat("en-CA", {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    timeZone: "Asia/Kolkata",
  }).formatToParts(date);
  const values = Object.fromEntries(
    parts.map(({ type, value }) => [type, value]),
  );
  return `${values.year}-${values.month}-${values.day}`;
}

export function formatInvoiceDate(value: string): string {
  const [year, month, day] = value.split("-").map(Number);
  if (!year || !month || !day) {
    return value;
  }

  return new Intl.DateTimeFormat("en-IN", {
    day: "numeric",
    month: "long",
    year: "numeric",
    timeZone: "Asia/Kolkata",
  }).format(new Date(Date.UTC(year, month - 1, day, 6)));
}
