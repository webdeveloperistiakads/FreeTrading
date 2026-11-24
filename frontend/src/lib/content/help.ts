/** Help centre topics and articles. Typed content; the backend can replace it later. */
export interface HelpArticle {
  slug: string;
  topic: string;
  title: string;
  summary: string;
  body: string[];
}
export interface HelpTopic {
  slug: string;
  name: string;
  icon: "Package" | "Truck" | "ArrowUUpLeft" | "CreditCard" | "UserCircle" | "ShieldCheck" | "Ticket" | "Storefront";
  tone: "orange" | "green" | "blue" | "neutral";
  blurb: string;
}

export const topics: HelpTopic[] = [
  { slug: "orders", name: "Orders", icon: "Package", tone: "orange", blurb: "Place, change, cancel and track orders." },
  { slug: "delivery", name: "Delivery", icon: "Truck", tone: "blue", blurb: "Fees, times, couriers and attempts." },
  { slug: "returns-refunds", name: "Returns & refunds", icon: "ArrowUUpLeft", tone: "green", blurb: "Return windows, pickups and refunds." },
  { slug: "payments", name: "Payments", icon: "CreditCard", tone: "orange", blurb: "Cash on delivery and coming payments." },
  { slug: "account", name: "Account", icon: "UserCircle", tone: "neutral", blurb: "Sign in, addresses and your details." },
  { slug: "safety", name: "Safety & trust", icon: "ShieldCheck", tone: "green", blurb: "Verified sellers and staying safe." },
  { slug: "offers", name: "Offers & vouchers", icon: "Ticket", tone: "orange", blurb: "Vouchers, flash sales and free delivery." },
  { slug: "sellers", name: "Sellers", icon: "Storefront", tone: "blue", blurb: "Selling on Freya and Seller Center." },
];

const a = (topic: string, slug: string, title: string, summary: string, body: string[]): HelpArticle => ({ topic, slug, title, summary, body });

export const articles: HelpArticle[] = [
  a("orders", "track-my-order", "Track my order", "Follow a parcel with your phone number and order ID.", ["Open Track your order and enter the mobile number you used at checkout and your order ID (it looks like FT-261109-0042).", "You see every step: placed, confirmed, handed to the courier, out for delivery and delivered. No login is needed."]),
  a("orders", "cancel-an-order", "Cancel an order", "You can cancel for free until the courier collects it.", ["Open the order in your account and choose Cancel, or contact support with your order ID.", "Once the parcel is with the courier you can still refuse it at the door, or return it within the return window."]),
  a("orders", "change-address", "Change my delivery address", "Change it before the seller ships.", ["Contact support with your order ID as early as you can. If the seller has not handed the parcel to the courier, we update the address for free."]),
  a("orders", "order-limits", "Why was my order cancelled?", "The usual reasons, and what to do next.", ["Orders are cancelled when stock runs out, the phone cannot be reached or the price was listed wrongly. You are never charged for a cancelled order. You can order again at any time."]),
  a("delivery", "delivery-fee", "Delivery fee", "৳60 inside Dhaka and ৳120 outside, per parcel.", ["The fee is per parcel, not per item. If you buy from two sellers, you get two parcels and pay two fees. The fee is shown on every product before you order."]),
  a("delivery", "delivery-time", "How long will delivery take?", "1–2 days inside Dhaka, 3–5 outside.", ["Order before 4 PM inside Dhaka and many parcels arrive the same day. Outside Dhaka, allow 3 to 5 days. Public holidays can add a day."]),
  a("delivery", "missed-delivery", "I missed my delivery", "The rider tries up to three times.", ["The rider calls before arriving. If you miss the call, they try again the next day. After three failed attempts the parcel goes back to the seller."]),
  a("returns-refunds", "return-window", "Return window", "7 days for most products, 14 for fashion.", ["Most products can be returned within 7 days, fashion within 14. Groceries and medicine only if wrong, damaged or expired (3 days). Items must be unused and in their original packaging."]),
  a("returns-refunds", "start-a-return", "How to start a return", "Request it from your order, we collect from your door.", ["Open the order, choose Start a return, pick the item and the reason, add photos and choose a pickup time. We collect the parcel and check it."]),
  a("returns-refunds", "refund-time", "When will I get my refund?", "Same day to approve, 1–10 working days to arrive.", ["After the item passes our check, the refund starts at once. bKash and Nagad take 1–3 working days, bank 5–7, card 7–10. Freya credit is instant."]),
  a("payments", "cash-on-delivery", "How cash on delivery works", "Pay the rider after you hold the parcel.", ["You never pay in advance. Check the parcel, then pay the rider the amount on your order. Keep the exact amount ready if you can."]),
  a("payments", "digital-payments", "bKash, Nagad and cards", "Coming later.", ["Digital payments are planned for a later release. For now every order is Cash on Delivery, so you only pay when the parcel is in your hands."]),
  a("account", "create-account", "Create an account", "Optional, and it makes reorders faster.", ["You can order without an account. If you create one, you can save addresses, see all your orders and download invoices."]),
  a("account", "forgot-password", "Forgot my password", "Reset it with a one-time code.", ["Choose Forgot password on the sign-in page and enter your phone number. We send a one-time code by SMS."]),
  a("safety", "verified-sellers", "What is a verified seller?", "Every seller is checked before listing.", ["Sellers show an NID or trade licence, a bank account in their name and a pickup address. Look for the Verified badge on a seller's page."]),
  a("safety", "avoid-scams", "Stay safe from scams", "We never ask for OTPs or advance payments.", ["Freya never asks for an OTP, PIN or advance payment. If someone calling themselves Freya asks for one, hang up and contact us."]),
  a("offers", "use-a-voucher", "Use a voucher", "Enter the code at checkout.", ["Add items to your cart, open checkout and enter the code in the voucher box. The discount appears before you place the order."]),
  a("offers", "flash-sales", "How flash sales work", "Limited stock, limited time.", ["Flash sale prices end when the timer ends or the stock runs out. There is a limit per order so more people get a deal."]),
  a("sellers", "become-a-seller", "Become a seller", "Register, verify and list.", ["Register on the Sell with us page, upload your NID or trade licence and list your first product. Verification takes 1 to 2 working days."]),
  a("sellers", "seller-payouts", "When do sellers get paid?", "Every 7 days.", ["Payouts are made every 7 days to your verified account after returns have cleared. Pro sellers are paid every 3 days."]),
];

export const topQuestions = [
  { q: "When do I pay?", a: "Pay the rider in cash after the parcel is in your hands. No advance payment, ever." },
  { q: "How much is delivery?", a: "৳60 inside Dhaka and ৳120 outside Dhaka, per parcel. It is shown before you order." },
  { q: "How do I return something?", a: "Open the order and choose Start a return inside the return window. We collect it from your door." },
  { q: "Are sellers verified?", a: "Yes. Every seller is checked with NID or trade licence before they can list." },
  { q: "Which couriers do you use?", a: "Pathao, Steadfast and RedX, whichever is fastest for your area." },
];

export const popularSearches = ["Track my order", "Cancel an order", "Return window", "Delivery fee"];

export const topicOf = (slug: string) => topics.find((t) => t.slug === slug);
export const articlesOf = (topic: string) => articles.filter((x) => x.topic === topic);
export const articleOf = (topic: string, slug: string) => articles.find((x) => x.topic === topic && x.slug === slug);
