/**
 * Static page content. Placeholder copy: edit freely. Bracketed values come from src/config/site.ts.
 * Add a page by adding an entry here and its slug to the list in src/app/(store)/[page]/page.tsx.
 */
export interface StaticPageContent {
  title: string;
  intro: string;
  sections: { heading: string; body: string[] }[];
  faq?: { q: string; a: string }[];
}

export const pages: Record<string, StaticPageContent> = {
  help: {
    title: "Help centre",
    intro: "Answers about ordering, paying the rider, delivery and returns.",
    sections: [
      { heading: "Popular topics", body: ["How to buy: pick a product, check the delivery fee and return window, then place your order.", "How cash on delivery works: no advance payment, you pay the rider when the parcel is in your hands.", "Returns and refunds: each product shows a 7-day or 3-day return window. Refunds are paid within 10 days of an approved return."] },
    ],
    faq: [
      { q: "When do I pay?", a: "Pay the delivery rider in cash after the product is in your hands. No advance payment. Ever." },
      { q: "How much is delivery?", a: "৳60 inside Dhaka and ৳120 outside Dhaka, per parcel. The fee is shown on every product before you order." },
      { q: "How do I track my order?", a: "Use Track order with your phone number and order ID. You do not need to sign in." },
      { q: "Which couriers do you use?", a: "Pathao, Steadfast and RedX." },
      { q: "Are sellers verified?", a: "Yes. Every seller is checked with NID or trade licence before they can list." },
      { q: "How do I return something?", a: "Open the order and request a return within the product's return window. Items must be unused and sealed." },
    ],
  },
  "how-to-buy": {
    title: "How to buy",
    intro: "Ordering takes about two minutes and needs no account.",
    sections: [
      { heading: "Step by step", body: ["1. Find a product with search or categories.", "2. Check the delivery fee, return window and seller on the product page.", "3. Add it to your cart and open checkout.", "4. Enter your name, mobile number and address. Choose cash on delivery.", "5. We confirm by SMS code or phone call, then your parcel ships."] },
    ],
  },
  "how-cod-works": {
    title: "How cash on delivery works",
    intro: "No advance payment. Ever.",
    sections: [
      { heading: "Pay the rider", body: ["You place the order without paying anything online.", "When the courier arrives, check your parcel and pay the rider in cash.", "bKash, Nagad and card payments are shown as Coming later."] },
      { heading: "Multiple sellers", body: ["Orders from different sellers ship as separate parcels. Each parcel has its own delivery fee and is paid to its own rider."] },
    ],
  },
  returns: {
    title: "Returns & refunds",
    intro: "Every product shows its return window before you order.",
    sections: [
      { heading: "Return window", body: ["Most products have a 7-day return. Some, such as skincare, have a 3-day return.", "Items must be unused and sealed unless they arrived damaged or wrong."] },
      { heading: "Refunds", body: ["Refunds are paid within 10 days of an approved return."] },
    ],
  },
  about: {
    title: "About us",
    intro: "Freya Trading is a trust-first marketplace for Bangladesh.",
    sections: [{ heading: "What we do", body: ["Verified sellers, cash on delivery, and the fee and return window on every product.", "We check every seller with NID or trade licence before they can list."] }],
  },
  contact: {
    title: "Contact us",
    intro: "We are here to help with orders, returns and seller questions.",
    sections: [{ heading: "Get in touch", body: ["Hotline: {COMPANY_HOTLINE}", "Email: {COMPANY_SUPPORT_EMAIL}", "Complaint portal (CCMS): details will be added here.", "Registered e-commerce business, DBID: {COMPANY_DBID}"] }],
  },
  terms: {
    title: "Terms & conditions",
    intro: "Placeholder text. Final terms will be added before launch.",
    sections: [{ heading: "Using Freya Trading", body: ["By ordering you agree to pay the courier in cash on delivery and to provide accurate contact details.", "Full legal text will be added here."] }],
  },
  privacy: {
    title: "Privacy policy",
    intro: "Placeholder text. The final policy will be added before launch.",
    sections: [{ heading: "Your data", body: ["We use your name, phone number and address to deliver your order and confirm it with you.", "Full policy text will be added here."] }],
  },
  "refund-policy": {
    title: "Refund policy",
    intro: "Refunds are paid within 10 days of an approved return.",
    sections: [{ heading: "How refunds work", body: ["Request a return within the product's return window. After approval, we refund you within 10 days.", "Full policy text will be added here."] }],
  },
  "shipping-policy": {
    title: "Shipping policy",
    intro: "Delivery fees and times are shown on every product.",
    sections: [{ heading: "Fees and times", body: ["Delivery is ৳60 inside Dhaka and ৳120 outside Dhaka, per parcel.", "Usually 1–3 days inside Dhaka and 3–5 days outside Dhaka.", "Couriers: Pathao, Steadfast and RedX."] }],
  },
  "seller-policy": {
    title: "Seller policy",
    intro: "Placeholder text. Seller registration opens in a later phase.",
    sections: [{ heading: "Selling on Freya Trading", body: ["Sellers are verified with NID or trade licence and bank or bKash payout details.", "Orders ship with Pathao, Steadfast or RedX. Sellers are paid after delivery, minus the commission.", "Full policy text will be added here."] }],
  },
};
