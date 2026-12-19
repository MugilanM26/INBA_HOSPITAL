import { formatInvoiceDate } from "./money";
import { decimalToPaise, type InvoiceDetails, type PaymentReceipt } from "./types";

const page = {
  width: 210,
  left: 16,
  right: 194,
  bottom: 279,
};

function inr(amountPaise: number): string {
  const rupees = Math.floor(amountPaise / 100);
  const paise = amountPaise % 100;
  const whole = new Intl.NumberFormat("en-IN", {
    maximumFractionDigits: 0,
  }).format(rupees);
  return `INR ${whole}.${paise.toString().padStart(2, "0")}`;
}

async function getLogoDataUrl(): Promise<string> {
  const response = await fetch("/assets/inba-hospital-logo.jpeg");
  if (!response.ok) {
    throw new Error("The hospital logo could not be loaded.");
  }
  const image = await response.blob();
  return await new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === "string") {
        resolve(reader.result);
      } else {
        reject(new Error("The hospital logo could not be prepared."));
      }
    };
    reader.onerror = () => reject(new Error("The hospital logo could not be read."));
    reader.readAsDataURL(image);
  });
}

async function createDocument(title: string, hospitalName: string, address: string | null) {
  const { jsPDF } = await import("jspdf");
  const document = new jsPDF({ orientation: "portrait", unit: "mm", format: "a4" });
  const logo = await getLogoDataUrl();
  document.setProperties({ title, author: hospitalName });
  document.addImage(logo, "JPEG", page.left, 13, 30, 24);
  document.setTextColor(21, 43, 73);
  document.setFont("helvetica", "bold");
  document.setFontSize(16);
  document.text(hospitalName.toUpperCase(), 51, 22);
  if (address) {
    document.setFont("helvetica", "normal");
    document.setFontSize(8);
    document.setTextColor(104, 120, 139);
    document.text(document.splitTextToSize(address, 100), 51, 28);
  }
  document.setDrawColor(229, 235, 241);
  document.line(page.left, 47, page.right, 47);
  return document;
}

export async function downloadInvoicePdf(
  invoice: InvoiceDetails,
): Promise<void> {
  const document = await createDocument(
    `Invoice ${invoice.invoiceNumber}`,
    invoice.hospitalName,
    invoice.hospitalAddress,
  );
  document.setFont("helvetica", "bold");
  document.setFontSize(10);
  document.setTextColor(44, 67, 94);
  document.text("INVOICE", page.right, 20, { align: "right" });
  document.setFont("helvetica", "normal");
  document.setFontSize(9);
  document.text(invoice.invoiceNumber, page.right, 26, { align: "right" });
  document.setFontSize(8);
  document.text(formatInvoiceDate(invoice.invoiceDate), page.right, 32, {
    align: "right",
  });

  document.setFont("helvetica", "bold");
  document.setFontSize(7);
  document.setTextColor(129, 144, 162);
  document.text("BILLED TO", page.left, 58);
  document.setFontSize(11);
  document.setTextColor(36, 57, 82);
  document.text(invoice.patient.name, page.left, 65);
  document.setFont("helvetica", "normal");
  document.setFontSize(9);
  document.setTextColor(94, 110, 131);
  document.text(`Registration: ${invoice.patient.registrationNumber}`, page.left, 71);
  document.text(invoice.patient.mobileNumber, page.left, 77);
  document.setFontSize(8);
  document.text(
    `Payment status: ${invoice.paymentStatus.replaceAll("_", " ")}`,
    120,
    65,
  );

  let cursorY = 92;
  const drawTableHeading = () => {
    document.setFillColor(237, 243, 247);
    document.roundedRect(page.left, cursorY - 5, page.width - 32, 10, 1, 1, "F");
    document.setFont("helvetica", "bold");
    document.setFontSize(7);
    document.setTextColor(84, 101, 122);
    document.text("DESCRIPTION", 19, cursorY + 1);
    document.text("CATEGORY", 92, cursorY + 1);
    document.text("QTY", 143, cursorY + 1, { align: "right" });
    document.text("UNIT PRICE", 166, cursorY + 1, { align: "right" });
    document.text("AMOUNT", 191, cursorY + 1, { align: "right" });
    cursorY += 11;
  };
  drawTableHeading();
  for (const item of invoice.items) {
    const descriptionLines = document.splitTextToSize(item.description, 69);
    const rowHeight = Math.max(9, descriptionLines.length * 4.5 + 3);
    if (cursorY + rowHeight > page.bottom - 56) {
      document.addPage();
      cursorY = 20;
      drawTableHeading();
    }
    document.setFont("helvetica", "normal");
    document.setFontSize(8);
    document.setTextColor(51, 69, 92);
    document.text(descriptionLines, 19, cursorY);
    document.setTextColor(109, 124, 142);
    document.text(item.category, 92, cursorY);
    document.setTextColor(51, 69, 92);
    document.text(String(item.quantityValue ?? 0), 143, cursorY, { align: "right" });
    document.text(inr(item.unitPricePaise ?? 0), 166, cursorY, { align: "right" });
    document.setFont("helvetica", "bold");
    document.text(inr(item.lineTotalPaise ?? 0), 191, cursorY, { align: "right" });
    cursorY += rowHeight;
    document.setDrawColor(237, 241, 245);
    document.line(page.left, cursorY - 2, page.right, cursorY - 2);
  }

  if (cursorY > page.bottom - 54) {
    document.addPage();
    cursorY = 20;
  }
  cursorY += 4;
  const drawTotal = (label: string, amount: string, bold = false) => {
    document.setFont("helvetica", bold ? "bold" : "normal");
    document.setFontSize(bold ? 10 : 9);
    document.setTextColor(52, 70, 93);
    document.text(label, 129, cursorY);
    document.text(amount, page.right, cursorY, { align: "right" });
    cursorY += bold ? 9 : 7;
  };
  drawTotal("Subtotal", inr(invoice.subtotalPaise));
  drawTotal("Discount", `- ${inr(invoice.discountPaise)}`);
  if (invoice.taxPaise > 0) {
    drawTotal("Tax", inr(invoice.taxPaise));
  }
  drawTotal("GRAND TOTAL", inr(invoice.grandTotalPaise), true);
  drawTotal("Amount paid", inr(invoice.amountPaidPaise));
  drawTotal("Outstanding balance", inr(invoice.balanceDuePaise), true);
  cursorY = Math.min(cursorY + 17, page.bottom - 10);
  document.setDrawColor(145, 157, 170);
  document.line(24, cursorY, 82, cursorY);
  document.setFont("helvetica", "normal");
  document.setFontSize(7);
  document.setTextColor(113, 127, 141);
  document.text("Authorized hospital signature", 24, cursorY + 5);
  document.setFontSize(7);
  document.setFont("helvetica", "normal");
  document.text("Tax is not applied unless configured by the hospital.", page.width / 2, page.bottom, {
    align: "center",
  });
  document.save(`${invoice.invoiceNumber.replaceAll("/", "-")}.pdf`);
}

export async function downloadPaymentReceiptPdf(
  receipt: PaymentReceipt,
  hospitalName: string,
  hospitalAddress: string | null,
): Promise<void> {
  const document = await createDocument(
    `Receipt ${receipt.payment.receipt_number}`,
    hospitalName,
    hospitalAddress,
  );
  document.setFont("helvetica", "bold");
  document.setFontSize(11);
  document.setTextColor(44, 67, 94);
  document.text("PAYMENT RECEIPT", page.right, 20, { align: "right" });
  document.setFont("helvetica", "normal");
  document.setFontSize(9);
  document.text(receipt.payment.receipt_number, page.right, 27, {
    align: "right",
  });
  document.text(formatInvoiceDate(receipt.payment.collected_at.slice(0, 10)), page.right, 33, {
    align: "right",
  });
  document.setFontSize(10);
  document.setTextColor(36, 57, 82);
  document.text(`Invoice: ${receipt.invoice_number}`, page.left, 62);
  document.text(`Patient: ${receipt.patient.name}`, page.left, 72);
  document.setFont("helvetica", "normal");
  document.setFontSize(9);
  document.setTextColor(94, 110, 131);
  document.text(`Registration: ${receipt.patient.registration_number}`, page.left, 79);
  document.text(receipt.patient.mobile_number, page.left, 86);
  document.text(`Payment method: ${receipt.payment.method}`, page.left, 98);
  document.text(
    `Collected by: ${receipt.payment.collector_username ?? receipt.payment.collected_by}`,
    page.left,
    105,
  );
  if (receipt.payment.reference_number) {
    document.text(`Reference: ${receipt.payment.reference_number}`, page.left, 112);
  }
  const amount = decimalToPaise(receipt.payment.amount);
  const remaining = decimalToPaise(receipt.remaining_balance);
  document.setFillColor(237, 247, 245);
  document.roundedRect(page.left, 127, page.width - 32, 27, 2, 2, "F");
  document.setFont("helvetica", "bold");
  document.setFontSize(8);
  document.setTextColor(71, 100, 117);
  document.text("PAYMENT RECEIVED", 22, 137);
  document.setFontSize(16);
  document.setTextColor(35, 115, 104);
  document.text(inr(amount), 22, 147);
  document.setFont("helvetica", "normal");
  document.setFontSize(9);
  document.setTextColor(52, 70, 93);
  document.text(`Remaining balance: ${inr(remaining)}`, page.left, 169);
  document.setFontSize(8);
  document.setTextColor(113, 127, 141);
  document.text(
    "This receipt records a payment received by the hospital; no payment gateway was used.",
    page.width / 2,
    190,
    { align: "center" },
  );
  document.save(`${receipt.payment.receipt_number}.pdf`);
}
