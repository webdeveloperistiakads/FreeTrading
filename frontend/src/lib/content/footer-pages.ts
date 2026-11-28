/**
 * ALL text of the 14 footer pages lives here (one typed object per page). Pages only read from this file.
 * Words in [SQUARE BRACKETS] are placeholders the owner fills in later. The backend replaces this file later.
 * Legal pages are a starting draft: a lawyer reviews them before launch.
 */
import { siteInfo as s } from "./site";

export type Group = "Customer care" | "Freya Trading" | "Sell with us";

export interface PageMeta {
  path: string;
  group: Group;
  /** Name shown next to the logo in the hero ("Company" for the Freya Trading column). */
  groupLabel: string;
  groupHref: string;
  kicker: string;
  kickerIcon: string;
  title: string;
  /** The words of the H1 shown in orange. */
  accent: string;
  /** The H1 itself, the lead and the page title in the breadcrumb. */
  h1: string;
  lead: string;
}

const care = { group: "Customer care", groupLabel: "Customer care", groupHref: "/help" } as const;
const company = { group: "Freya Trading", groupLabel: "Company", groupHref: "/about" } as const;
const sell = { group: "Sell with us", groupLabel: "Sell with us", groupHref: "/sell" } as const;

export interface Card { title: string; text: string; href?: string; meta?: string }
export interface Step { title: string; text: string }
export interface Faq { q: string; a: string }
export interface Cta { title: string; text: string; buttons: { label: string; href?: string; chat?: boolean; primary?: boolean }[] }

const fee = s.delivery;
const money = (n: number) => `৳${n}`;

/* =====================================================================  1. HELP CENTRE */
export const help = {
  meta: { ...care, path: "/help", kicker: "Help centre", kickerIcon: "Lifebuoy", title: "Help centre", h1: "How can we help you today?", accent: "help", lead: "Answers on orders, delivery, returns and payments. Most questions are solved in under 2 minutes." } satisfies PageMeta,
  search: { placeholder: 'Search help articles, for example "cancel order"', button: "Search", chips: ["Track my order", "Cancel an order", "Return window", "Delivery fee"] },
  actionsHeading: "Quick actions",
  actions: [
    { title: "Track an order", text: "See where your parcel is with your phone number and order ID.", href: "/track-order" },
    { title: "Start a return", text: "Return an item within its return window. Pickup is free.", href: "/returns" },
    { title: "Chat with us", text: "Talk to our support team. Average reply in 3 minutes." },
  ] as Card[],
  topicsHeading: "Browse by topic",
  topics: [
    { title: "Orders", text: "Placing, changing and cancelling orders.", meta: "12 articles", href: "/help/orders" },
    { title: "Delivery", text: "Fees, delivery times and couriers.", meta: "9 articles", href: "/help/delivery" },
    { title: "Returns & refunds", text: "Return windows, pickups and refund times.", meta: "11 articles", href: "/help/returns-refunds" },
    { title: "Payments", text: "Cash on delivery and upcoming payment options.", meta: "6 articles", href: "/help/payments" },
    { title: "Account", text: "Sign-up, login, addresses and settings.", meta: "8 articles", href: "/help/account" },
    { title: "Safety & trust", text: "Verified sellers, fake products and scams.", meta: "7 articles", href: "/help/safety" },
    { title: "Offers & vouchers", text: "Flash sales, vouchers and how to use them.", meta: "5 articles", href: "/help/offers" },
    { title: "Sellers", text: "Selling on Freya, payouts and seller support.", meta: "10 articles", href: "/help/sellers" },
  ] as Card[],
  faqHeading: "Top questions",
  faq: [
    { q: "How do I place an order?", a: 'Find the product, check the seller and the return window, tap "Add to cart", then "Place order". Enter your name, phone number and address. We call or send an SMS to confirm, and you pay the rider when the parcel arrives.' },
    { q: "Do I need to pay in advance?", a: "No. Every order on Freya Trading is cash on delivery. You only pay when the parcel is in your hands." },
    { q: "How much is delivery?", a: `Delivery costs ${money(fee.inside.fee)} inside Dhaka and ${money(fee.outside.fee)} outside Dhaka. The exact fee is shown at checkout before you place the order.` },
    { q: "How long does delivery take?", a: `Inside Dhaka: ${fee.inside.days}, and same day for orders placed before 4 PM where available. Outside Dhaka: ${fee.outside.days}.` },
    { q: "How do I track my order?", a: "Go to Track your order and enter the phone number you used and your order ID (for example FT-261109-0042). You do not need an account." },
    { q: "Can I cancel my order?", a: 'Yes, for free, until the seller hands it to the courier. Open your order and tap "Cancel order", or contact us with your order ID.' },
    { q: "How do I return an item?", a: "Open Returns & refunds, enter your order ID and choose the item. We pick it up for free. Most products have a 7-day return window, fashion has 14 days." },
    { q: "When will I get my refund?", a: "After the returned item passes our check: bKash or Nagad in 1 to 3 working days, bank transfer in 5 to 7 working days, Freya credit instantly." },
  ] as Faq[],
  cta: { title: "Still need help?", text: `Our team is here ${s.openingHoursShort}.`, buttons: [{ label: "Call {COMPANY_HOTLINE}", href: "tel:{COMPANY_HOTLINE}", primary: false }, { label: "Start a chat", chat: true, primary: true }] } as Cta,
};

/* =====================================================================  2. HOW TO BUY */
export const howToBuy = {
  meta: { ...care, path: "/how-to-buy", kicker: "Guide · 3 min read", kickerIcon: "BookOpen", title: "How to buy", h1: "Buying on Freya is 5 simple steps.", accent: "5 simple steps.", lead: "No account needed, no advance payment. Order in a minute and pay only when the parcel is in your hands." } satisfies PageMeta,
  buttons: [{ label: "Start shopping", href: "/", primary: true }, { label: "Ask a question", href: "/contact" }],
  stepsHeading: "From search to doorstep",
  steps: [
    { title: "Find it", text: "Search or browse categories. Use filters for price, brand, rating and delivery area." },
    { title: "Check the seller", text: 'Look for the "Verified seller" badge, the seller rating and the return window on every product.' },
    { title: "Add to cart", text: 'Choose size, colour and quantity, then tap "Add to cart". You can shop from many sellers in one order.' },
    { title: "Place the order", text: 'Enter your name, phone number and full address, choose Inside or Outside Dhaka, and tap "Place order".' },
    { title: "Receive & pay", text: "We confirm by phone or SMS. Check the parcel in front of the rider, then pay in cash." },
  ] as Step[],
  knowHeading: "Good to know",
  know: [
    { title: "Keep your phone on", text: "We call or SMS to confirm every order. Orders we cannot confirm within 24 hours are cancelled." },
    { title: "Check before paying", text: "Open the parcel in front of the rider. If something is wrong, refuse it and pay nothing." },
    { title: "Order before 4 PM", text: "Inside Dhaka, orders placed before 4 PM can arrive the same day where the seller and courier allow." },
  ] as Card[],
  faqHeading: "Buying questions",
  faq: [
    { q: "Do I need an account to buy?", a: "No. You can order as a guest with your phone number. An account helps you save addresses and see all your orders in one place." },
    { q: "Can I order from different sellers at once?", a: "Yes. Your cart can hold items from many sellers. Each seller ships separately, so you may receive more than one parcel." },
    { q: "Can I change my address after ordering?", a: "Yes, until the order is handed to the courier. Contact us with your order ID and the new address." },
  ] as Faq[],
};

/* =====================================================================  3. TRACK YOUR ORDER */
export const trackOrder = {
  meta: { ...care, path: "/track-order", kicker: "No login needed", kickerIcon: "MapPin", title: "Track your order", h1: "Track your order", accent: "order", lead: "Enter the phone number you ordered with and your order ID. You will see every step, from the seller to your door." } satisfies PageMeta,
  form: {
    phoneLabel: "Phone number (01XXXXXXXXX)",
    idLabel: "Order ID (for example FT-261109-0042)",
    button: "Track order",
    helper: "Your order ID is in the confirmation SMS and on your invoice.",
    notFound: "We couldn't find that order. Check the phone number and order ID, or contact us.",
  },
  stepsHeading: "What each status means",
  steps: [
    { title: "Order placed", text: "We received your order and sent it to the seller." },
    { title: "Confirmed by seller", text: "We confirmed by phone and the seller is packing your item." },
    { title: "Handed to courier", text: "Your parcel is with Pathao, Steadfast or RedX. You get the courier tracking number." },
    { title: "Out for delivery", text: "A rider is on the way today. Keep your phone on." },
    { title: "Delivered", text: "You received the parcel and paid. The return window starts today." },
  ] as Step[],
  notFoundBlock: {
    heading: "Order not found?",
    paragraphs: [
      'Check that the phone number is the one you used when ordering, and that the order ID starts with "FT-". New orders can take up to 10 minutes to appear.',
      "Still not found? Contact us with your phone number and we will find it for you.",
    ],
  },
};

/* =====================================================================  4. RETURNS & REFUNDS */
export const returns = {
  meta: { ...care, path: "/returns", kicker: "Easy returns", kickerIcon: "ArrowUUpLeft", title: "Returns & refunds", h1: "Changed your mind? Return it.", accent: "Return it.", lead: "Free pickup from your door, a quick quality check, and your money back. Every product page shows its return window before you buy." } satisfies PageMeta,
  buttons: [{ label: "Start a return", primary: true }, { label: "Check my eligibility" }],
  windowsHeading: "Return windows",
  windows: [
    { title: "7 days", text: "Most products, from the day you receive them." },
    { title: "14 days", text: "Fashion: clothing, shoes and bags." },
    { title: "3 days", text: "Groceries and medicine. Only if wrong, damaged or expired." },
    { title: "Not returnable", text: "Personal care that has been opened, innerwear, digital codes and custom-made items." },
  ] as Card[],
  stepsHeading: "How a return works",
  steps: [
    { title: "Request", text: "Enter your order ID, choose the item and the reason, and add photos if it is damaged." },
    { title: "Pickup", text: "A courier picks it up from your address within 2 to 3 days. Pickup is free." },
    { title: "Check", text: "We check that the item is unused, complete and in its original packaging. This takes 1 to 2 working days." },
    { title: "Refund", text: "We send your money by bKash, Nagad, bank transfer or Freya credit, whichever you choose." },
  ] as Step[],
  accept: { title: "We accept", items: ["Wrong item, size or colour", "Damaged or broken on arrival", "Expired or fake product", "Missing parts or accessories", "Changed your mind, if unused and within the window"] },
  reject: { title: "We can't accept", items: ["Used, washed or altered items", "Items without their original box, tags or seal", "Returns after the return window", "Opened personal care, innerwear and digital codes", "Items damaged by misuse"] },
  faqHeading: "Return questions",
  faq: [
    { q: "Do I pay for the return pickup?", a: "No. Pickup is free when the item is wrong, damaged or fake. For change-of-mind returns, pickup is also free once per order." },
    { q: "Do I get the delivery fee back?", a: "Yes, if the item was wrong, damaged or fake. For change-of-mind returns, the delivery fee is not refunded." },
    { q: "Can I exchange instead of returning?", a: 'Yes, for size or colour, if the seller has stock. Choose "Exchange" when you start the return.' },
  ] as Faq[],
};

/* =====================================================================  5. CONTACT US */
export const contact = {
  meta: { ...care, path: "/contact", kicker: "We're here 9 AM – 10 PM", kickerIcon: "Headset", title: "Contact us", h1: "Talk to a real person.", accent: "real person.", lead: "Choose the way that suits you. Have your order ID ready and we can help even faster." } satisfies PageMeta,
  waysHeading: "Ways to reach us",
  ways: [
    { title: "Live chat", text: "Fastest. Average reply in 3 minutes." },
    { title: "Hotline", text: "{COMPANY_HOTLINE}. Call during opening hours." },
    { title: "WhatsApp", text: "{COMPANY_WHATSAPP}. Message us any time; we reply in opening hours." },
    { title: "Email", text: "{COMPANY_SUPPORT_EMAIL}. We reply within 24 hours." },
  ] as Card[],
  form: {
    heading: "Send us a message",
    subtitle: "Fill this in and the right team will get back to you.",
    badge: "Replies in ~2 hours",
    name: "Full name",
    namePh: "e.g. Nusrat Jahan",
    phone: "Phone number",
    phoneHint: "We only call about this message",
    topic: "Topic",
    topics: [
      { value: "Order problem", icon: "Package" },
      { value: "Delivery", icon: "Truck" },
      { value: "Return or refund", icon: "Receipt" },
      { value: "Payment", icon: "CreditCard" },
      { value: "Seller question", icon: "Storefront" },
      { value: "Other", icon: "Question" },
    ],
    order: "Order ID",
    orderPh: "FT-261109-0042",
    orderHint: "Find it in My orders or your SMS",
    reply: "Preferred reply",
    replies: [{ value: "Call", icon: "Phone" }, { value: "SMS", icon: "ChatText" }, { value: "Email", icon: "EnvelopeSimple" }],
    message: "Message",
    messagePh: "Tell us what happened. Add the product name and date if you can.",
    attach: "Attach a photo",
    attachTitle: "Drop a photo here or browse",
    attachSub: "JPG or PNG · up to 5 MB",
    attachBrowse: "Browse",
    attachLogin: "Log in to add a photo.",
    email: "Email address",
    emailPh: "you@example.com",
    privacy: "Your details are private. We never share your number.",
    button: "Send message",
    sending: "Sending…",
    sent: "Sent",
    successTitle: "Message sent",
    success: (first: string) => `Thanks, ${first}. We reply within 24 hours.`,
    ticket: (id: string) => `Your ticket #${id}`,
    again: "Send another message",
    toHelp: "Go to Help centre",
    errors: { email: "Enter an email address for the reply", name: "Please enter your name", phone: "Enter an 11 digit number starting with 01", topic: "Please choose a topic", message: "Please write at least 20 characters", order: "Order IDs look like FT-261109-0042" },
  },
  office: {
    heading: "Our office",
    labels: { address: "Address", hours: "Opening hours", phone: "Hotline", email: "Email" },
    lines: ["{COMPANY_NAME}", "{COMPANY_ADDRESS}", `Opening hours: ${s.openingHours}`, "Please contact us before visiting. We do not keep products at the office."],
  },
};

/* =====================================================================  6. ABOUT US */
export const about = {
  meta: { ...company, path: "/about", kicker: "Our story", kickerIcon: "Handshake", title: "About us", h1: "Shopping in Bangladesh, built on trust.", accent: "built on trust.", lead: "Freya Trading is an online marketplace where every seller is verified, every order is cash on delivery, and anyone can track a parcel with just a phone number." } satisfies PageMeta,
  stats: [
    { value: 64, suffix: "", label: "districts we deliver to" },
    { value: 2400, suffix: "+", label: "verified sellers" },
    { value: 98, suffix: "%", label: "orders delivered on time" },
    { value: 4.8, suffix: "★", decimals: 1, label: "average customer rating" },
  ],
  whyHeading: "Why we started",
  why: [
    "Too many people in Bangladesh have paid in advance for something that never came, or came fake. We built Freya Trading so that buying online feels as safe as buying from the shop down the road.",
    "So we check every seller before they can list a product, we let you pay only when the parcel is in your hands, and we show the return window on every product before you buy.",
  ],
  standHeading: "What we stand for",
  stand: [
    { title: "Trust first", text: "Every seller is checked with an NID or trade licence. Fake products mean the shop is closed." },
    { title: "Clear prices", text: "The price, delivery fee and return window are shown before you order. No surprises at the door." },
    { title: "Every district", text: "From Dhaka to Teknaf, we deliver with Pathao, Steadfast and RedX to all 64 districts." },
  ] as Card[],
  journeyHeading: "Our journey",
  journey: [
    { year: "2024", text: "The idea: a marketplace where buyers never pay in advance." },
    { year: "2025", text: "The first 100 verified sellers join, starting in Dhaka." },
    { year: "2026", text: "Delivery to all 64 districts, and more than 2,400 sellers." },
    { year: "Next", text: "Freya Pharmacy: genuine medicine from licensed pharmacies." },
  ],
  cta: { title: "Want to sell with us?", text: "Open your shop for free and reach buyers in every district.", buttons: [{ label: "Sell on Freya Trading", href: "/sell", primary: true }] } as Cta,
};

/* =====================================================================  LEGAL PAGES */
export type Block =
  | { p: string }
  | { list: string[] }
  | { note: { title: string; text: string } }
  | { table: { head: [string, string]; rows: [string, string][] } }
  | { zones: { name: string; fee: string; time: string; note: string }[] }
  | { tiles: { label: string; icon: string }[]; footnote: string }
  | { strikes: { tone: "amber" | "orange" | "red"; title: string; text: string }[] };

export interface Section { id: string; title: string; blocks: Block[] }
export interface LegalDoc {
  meta: PageMeta;
  readMinutes: number;
  summary?: Card[];
  sections: Section[];
}

export const legalClosing = "This policy may be updated. The latest version is always on this page.";
export const legalChips = { updated: `Last updated ${s.policiesLastUpdated}`, version: `Version ${s.version}`, pdf: "Download PDF", effective: `Effective ${s.policiesLastUpdated} · Version ${s.version}`, toc: "On this page" };

/* ----- 7. TERMS */
export const terms: LegalDoc = {
  meta: { ...company, path: "/terms", kicker: "Legal", kickerIcon: "Scales", title: "Terms & conditions", h1: "Terms & conditions", accent: "conditions", lead: "These terms explain how buying on Freya Trading works. Please read them before you place an order." },
  readMinutes: 6,
  sections: [
    { id: "who-we-are", title: "Who we are", blocks: [
      { p: `Freya Trading ("we", "us") runs the website ${s.domain} and its apps.` },
      { p: "We are a registered e-commerce business in Bangladesh (DBID: {COMPANY_DBID})." },
      { p: `We are a marketplace: independent verified sellers list and sell their products, and we help with orders, delivery and support.` },
      { p: "By using the website or placing an order, you agree to these terms." },
    ] },
    { id: "your-account", title: "Your account", blocks: [
      { p: "You can order as a guest or create an account. You must be 18 or older, or use the site with a parent or guardian." },
      { p: "Keep your password and one-time codes private. You are responsible for orders placed from your account. Tell us at once if you think someone else is using it." },
    ] },
    { id: "orders-and-prices", title: "Orders and prices", blocks: [
      { p: "All prices are in Bangladeshi Taka (৳) and include VAT where it applies. The delivery fee is shown separately at checkout." },
      { p: "An order is a request to buy. It is confirmed only when we call or message you and the seller accepts it. We may cancel an order if the product is out of stock, the price is clearly wrong, or we cannot reach you within 24 hours." },
      { note: { title: "Price mistakes:", text: "If a price is clearly wrong (for example ৳10 for a phone), we will cancel the order and tell you. You will never be charged a different price without your agreement." } },
    ] },
    { id: "payment", title: "Payment", blocks: [
      { p: "Today we accept cash on delivery only. You pay the rider in cash when you receive the parcel. bKash, Nagad and card payments will be added later and these terms will be updated." },
      { p: "Please check the parcel before paying. If it is wrong or damaged, you may refuse it and pay nothing." },
    ] },
    { id: "cancellations", title: "Cancellations", blocks: [
      { p: "You can cancel for free until the seller hands the parcel to the courier. After that, you can refuse the parcel at the door or return it under our Refund policy." },
      { p: "We may limit or block accounts that refuse many parcels without a reason." },
    ] },
    { id: "returns-and-refunds", title: "Returns and refunds", blocks: [
      { p: "Returns and refunds follow our Returns & refunds page and Refund policy, which are part of these terms." },
    ] },
    { id: "products-and-sellers", title: "Products and sellers", blocks: [
      { p: "Sellers are responsible for their product descriptions, quality and warranty. We check sellers and remove fake or unsafe products, but we do not make the products ourselves." },
      { p: "Prohibited items are listed in our Seller policy." },
    ] },
    { id: "limitation-of-liability", title: "Limitation of liability", blocks: [
      { p: "We do our best to keep the website accurate and working, but we cannot promise it will never be interrupted. As far as the law allows, we are not responsible for indirect losses." },
      { p: "Nothing in these terms limits your rights under the Consumer Rights Protection Act, 2009, or the Digital Commerce Operation Guidelines, 2021." },
    ] },
    { id: "changes", title: "Changes to these terms", blocks: [
      { p: "We may update these terms. The date at the top shows the latest version. If a change is important, we will tell you on the website or by SMS." },
      { p: "Questions? Email us at {COMPANY_SUPPORT_EMAIL}." },
      { p: "You can also call {COMPANY_HOTLINE}." },
    ] },
  ],
};

/* ----- 8. PRIVACY */
export const privacy: LegalDoc = {
  meta: { ...company, path: "/privacy", kicker: "Your privacy", kickerIcon: "Lock", title: "Privacy policy", h1: "Privacy policy", accent: "policy", lead: "We collect only what we need to deliver your order, we never sell your data, and you can ask us to delete it at any time." },
  readMinutes: 5,
  summary: [
    { title: "What we collect", text: "Your name, phone, address and orders. Nothing more than we need." },
    { title: "How we protect it", text: "Encrypted connections, limited staff access, and couriers see only what they must." },
    { title: "Your choices", text: "See, correct or delete your data, and turn off marketing messages." },
  ],
  sections: [
    { id: "information-we-collect", title: "Information we collect", blocks: [
      { p: "When you order: your name, phone number, delivery address and order details." },
      { p: "When you create an account: your email address (optional) and password." },
      { p: "When you upload a prescription: the image or PDF, used only by our pharmacists." },
      { p: "Automatically: device type, browser, pages visited and approximate location from your IP address, to keep the site secure and working." },
    ] },
    { id: "how-we-use-it", title: "How we use it", blocks: [
      { list: ["To process, confirm and deliver your orders", "To contact you about your order by phone, SMS or email", "To handle returns, refunds and support requests", "To prevent fraud and keep accounts safe", "To send offers, only if you agree, and you can stop them at any time"] },
    ] },
    { id: "who-we-share-it-with", title: "Who we share it with", blocks: [
      { p: "Sellers get your name, phone number and address to send your order. Couriers (Pathao, Steadfast, RedX) get what they need to deliver it. Payment providers get what they need to send refunds." },
      { p: "We share data with the authorities only when the law requires it. We never sell your personal data." },
    ] },
    { id: "cookies", title: "Cookies", blocks: [
      { p: "We use cookies to keep you signed in, remember your cart and your theme (Light, Dark or Auto), and understand which pages are useful." },
      { p: "You can block cookies in your browser, but the cart and sign-in may stop working." },
    ] },
    { id: "how-long-we-keep-it", title: "How long we keep it", blocks: [
      { p: "We keep order records for 5 years for tax and legal reasons. Prescription files are deleted 2 years after the prescription expires. Other data is deleted when you delete your account." },
    ] },
    { id: "your-rights", title: "Your rights", blocks: [
      { list: ["See the data we hold about you", "Correct anything that is wrong", "Ask us to delete your account and data", "Stop marketing messages by replying STOP or changing your settings"] },
    ] },
    { id: "contact", title: "Contact", blocks: [
      { p: "Questions about privacy? Email {COMPANY_PRIVACY_EMAIL}. We reply within 7 days." },
      { p: "You can also write to {COMPANY_NAME}, {COMPANY_ADDRESS}." },
    ] },
  ],
};

/* ----- 9. REFUND POLICY */
export const refund: LegalDoc = {
  meta: { ...company, path: "/refund-policy", kicker: "Money back", kickerIcon: "Wallet", title: "Refund policy", h1: "Refund policy", accent: "policy", lead: "When a return is approved, you get your money back quickly, in the way you choose." },
  readMinutes: 4,
  sections: [
    { id: "when-you-get-a-refund", title: "When you get a refund", blocks: [
      { list: ["You returned an item within its return window and it passed our check", "You refused a wrong or damaged parcel at the door after paying", "Your order was cancelled after you paid", "An item was missing from your parcel"] },
    ] },
    { id: "how-fast", title: "How fast", blocks: [
      { table: { head: ["Refund method", "Time after approval"], rows: [["bKash or Nagad", "1 to 3 working days"], ["Bank transfer", "5 to 7 working days"], ["Card (when available)", "7 to 10 working days"], ["Freya credit", "Instantly"]] } },
      { p: "Approval happens after the returned item is checked, usually 1 to 2 working days after pickup." },
    ] },
    { id: "cash-on-delivery-orders", title: "Cash on delivery orders", blocks: [
      { p: "Because you paid in cash, we send the refund to your bKash or Nagad number, to your bank account, or as Freya credit. You choose when you start the return." },
      { p: "We never ask for your PIN or OTP to send a refund." },
    ] },
    { id: "delivery-fee", title: "Delivery fee", blocks: [
      { p: "If the item was wrong, damaged, fake or missing parts, we refund the full price and the delivery fee." },
      { p: "For change-of-mind returns, we refund the product price only." },
    ] },
    { id: "if-something-goes-wrong", title: "If something goes wrong", blocks: [
      { p: "If your refund has not arrived on time, contact us with your order ID. We will check it within 24 hours and, if needed, send it again." },
      { p: "Under the Digital Commerce Operation Guidelines, 2021, all refunds are completed within 10 working days of approval." },
    ] },
  ],
};

/* ----- 10. SHIPPING POLICY */
export const shipping: LegalDoc = {
  meta: { ...company, path: "/shipping-policy", kicker: "Delivery", kickerIcon: "Truck", title: "Shipping policy", h1: "Shipping policy", accent: "policy", lead: "Where we deliver, how much it costs and how long it takes." },
  readMinutes: 4,
  sections: [
    { id: "delivery-areas-and-fees", title: "Delivery areas and fees", blocks: [
      { zones: [
        { name: fee.inside.name, fee: money(fee.inside.fee), time: fee.inside.days, note: "Same day for orders before 4 PM where available." },
        { name: fee.outside.name, fee: money(fee.outside.fee), time: fee.outside.days, note: "All 64 districts." },
      ] },
      { p: "The fee is per seller, because each seller ships separately. It is shown at checkout before you order. Some products have free delivery, shown on the product page." },
    ] },
    { id: "couriers", title: "Couriers", blocks: [
      { p: "We deliver with Pathao, Steadfast and RedX. The courier is chosen by area and speed. You get the courier name and tracking number when the parcel is handed over." },
    ] },
    { id: "delivery-attempts", title: "Delivery attempts", blocks: [
      { p: "The rider calls before arriving. If you are not available, they try again the next day. After 2 failed attempts, the parcel goes back to the seller and the order is cancelled." },
    ] },
    { id: "packaging", title: "Packaging", blocks: [
      { p: "Sellers must pack items safely. Fragile items are marked and padded. Medicine is packed in sealed bags and kept away from heat." },
    ] },
    { id: "damaged-or-missing-parcels", title: "Damaged or missing parcels", blocks: [
      { p: "Check the parcel in front of the rider. If it is damaged, refuse it and pay nothing. If you find a problem after opening it, report it within 48 hours with photos and we will replace it or refund you." },
    ] },
    { id: "delays", title: "Delays", blocks: [
      { p: "Weather, holidays such as Eid and strikes can cause delays. We will tell you by SMS if your parcel is late." },
    ] },
  ],
};

/* =====================================================================  11. SELL ON FREYA TRADING */
export const sellPage = {
  meta: { ...sell, path: "/sell", kicker: "Seller program", kickerIcon: "Storefront", title: "Sell on Freya Trading", h1: "Your shop, delivered to all 64 districts.", accent: "all 64 districts.", lead: "Open your shop for free, list products in minutes, and we book the courier for you. You get paid every 7 days." } satisfies PageMeta,
  buttons: [{ label: "Register as a seller", href: "/seller/login", primary: true }, { label: "See plans", href: "/seller/plans" }],
  ticks: ["Free to start", "Paid every 7 days", "No warehouse needed"],
  whyHeading: "Why sell with Freya",
  why: [
    { title: "One-click courier", text: "Book Pathao, Steadfast or RedX from your Seller Center. We handle the pickup." },
    { title: "Weekly payouts", text: "Your earnings arrive in your bank or bKash every 7 days." },
    { title: "Verified buyers", text: "Every order is confirmed by phone, so fewer fake orders and returns." },
    { title: "Clear numbers", text: "See orders, earnings and fees in one simple dashboard." },
  ] as Card[],
  stepsHeading: "Start selling in 4 steps",
  steps: [
    { title: "Register", text: "Sign up with your phone number and shop name." },
    { title: "Verify", text: "Upload your NID or trade licence. We check it within 48 hours." },
    { title: "List products", text: "Add photos, price, stock and the return window." },
    { title: "Get orders", text: "Pack the order, book the courier, and get paid every 7 days." },
  ] as Step[],
  calc: {
    heading: "How much can you earn?",
    text: "Move the sliders to see your monthly earnings after commission.",
    aov: { label: "Average order value", min: 200, max: 10000, step: 100, value: 1200 },
    orders: { label: "Orders per month", min: 10, max: 2000, step: 10, value: 300 },
    result: "You receive per month",
    sales: "Sales",
    commission: "Commission",
    planFee: "Plan fee",
    button: "Start selling",
  },
  faqHeading: "Seller questions",
  faq: [
    { q: "What do I need to register?", a: "A phone number, your NID or trade licence, and a bank or bKash account for payouts." },
    { q: "Is it free?", a: "Yes. The Starter plan is free; you pay only an 8% commission on what you sell." },
    { q: "Who delivers the orders?", a: "You pack the order and we book the courier. The rider picks it up from your shop." },
  ] as Faq[],
};

/* =====================================================================  12. SELLER CENTER LOGIN */
export const sellerLogin = {
  meta: { ...sell, path: "/seller/login", kicker: "Freya Seller Center", kickerIcon: "Key", title: "Seller Center login", h1: "Welcome back", accent: "back", lead: "Sign in to manage your orders, products and payouts." } satisfies PageMeta,
  lockup: "Freya Seller Center",
  tabs: { password: "Password", otp: "One-time code", label: "Sign-in method" },
  password: { id: "Phone number or email", idPh: "01712 345 678 or you@shop.com", pw: "Password", show: "Show", hide: "Hide", forgot: "Forgot?", keep: "Keep me signed in", shared: "Not on a shared device", button: "Sign in", signing: "Signing in…", done: "Signed in" },
  otp: { phone: "Phone number", send: "Send code", sending: "Sending…", sent: "Sent", code: "6-digit code", sentTo: (p: string) => `Sent by SMS to ${p}`, change: "Change number", resend: (n: number) => `Resend code in ${n}s`, resendNow: "Resend code", verify: "Verify and sign in", verifying: "Verifying…" },
  newTo: "New to Freya?",
  register: "Register as a seller",
  security: "We will never ask for your password by phone or SMS.",
  errors: { id: "Enter a valid phone number or email", pw: "Wrong password. Try again or use a one-time code.", code: "The code is not correct", phone: "Enter an 11 digit number starting with 01" },
  panel: {
    kicker: "Seller tip",
    big: "Ship within 24 hours and earn the Fast Seller badge.",
    cards: [["New order #FT-24A7K9", "৳ 1,250"], ["Payout sent", "৳ 18,400"], ["Picked up by courier", "Pathao"]] as [string, string][],
    kpis: [["Orders today", "24"], ["Rating", "4.9★"], ["Payout", "৳48,200"]] as [string, string][],
    quote: "Freya books the courier for me. I just pack and print the label.",
    author: "Nusrat, Home Living, Dhaka",
  },
};

/* =====================================================================  13. SUBSCRIPTION PLANS */
export interface PlanContent {
  id: "starter" | "growth" | "pro";
  name: string;
  monthly: number;
  yearly: number;
  commission: number;
  tagline: string;
  badge?: string;
  included: string[];
  excluded: string[];
  button: string;
}
export const plansPage = {
  meta: { ...sell, path: "/seller/plans", kicker: "Seller plans", kickerIcon: "Receipt", title: "Subscription plans", h1: "Simple plans. Lower commission as you grow.", accent: "Lower commission", lead: "Start free. Upgrade when you sell more and keep more of every sale. Change or cancel any time." } satisfies PageMeta,
  toggle: { monthly: "Monthly", yearly: "Yearly · Save 20%" },
  perMonth: "/month",
  free: "Free",
  plans: [
    { id: "starter", name: "Starter", monthly: 0, yearly: 0, commission: 8, tagline: "For new shops getting started.", included: ["Up to 50 products", "Weekly payouts", "Standard support", "Seller Center app"], excluded: ["Featured listings", "Ads credit"], button: "Start free" },
    { id: "growth", name: "Growth", monthly: 1199, yearly: 959, commission: 5, tagline: "For shops with regular orders.", badge: "MOST POPULAR", included: ["Up to 500 products", "Weekly payouts", "Priority support", "2 featured listings a month", "Sales reports"], excluded: ["Ads credit"], button: "Choose Growth" },
    { id: "pro", name: "Pro", monthly: 3999, yearly: 3199, commission: 3, tagline: "For brands and big sellers.", included: ["Unlimited products", "Payouts every 3 days", "A personal account manager", "10 featured listings a month", "৳2,000 ads credit a month"], excluded: [], button: "Choose Pro" },
  ] as PlanContent[],
  compareHeading: "Compare plans",
  compareHead: ["", "Starter", "Growth", "Pro"],
  compare: [
    ["Monthly price", "Free", "৳1,199", "৳3,999"],
    ["Commission", "8%", "5%", "3%"],
    ["Products", "50", "500", "Unlimited"],
    ["Payouts", "Every 7 days", "Every 7 days", "Every 3 days"],
    ["Featured listings", "—", "2 a month", "10 a month"],
    ["Ads credit", "—", "—", "৳2,000 a month"],
    ["Support", "Standard", "Priority", "Account manager"],
  ] as string[][],
  faqHeading: "Plan questions",
  faq: [
    { q: "Can I change plans later?", a: "Yes. Upgrade any time; the new commission starts from your next order. Downgrades start at the next billing month." },
    { q: "How do I pay for a plan?", a: "The plan fee is taken from your payouts, so you never pay up front." },
    { q: 'What does "Yearly" save?', a: "Paying yearly saves 20%, for example Growth is ৳959 a month instead of ৳1,199." },
  ] as Faq[],
};

/* =====================================================================  14. SELLER POLICY */
export const sellerPolicy: LegalDoc = {
  meta: { ...sell, path: "/seller/policy", kicker: "Sellers", kickerIcon: "ClipboardText", title: "Seller policy", h1: "Seller policy", accent: "policy", lead: "The rules every Freya seller follows, so buyers can shop with trust." },
  readMinutes: 6,
  summary: [
    { title: "KYC first", text: "Every seller is verified with an NID or trade licence before listing." },
    { title: "Ship in 48 h", text: "Hand every confirmed order to the courier within 48 hours." },
    { title: "Keep 4.0★+", text: "Keep your rating at 4.0 or higher to stay in good standing." },
  ],
  sections: [
    { id: "who-can-sell", title: "Who can sell", blocks: [
      { p: "Individuals and businesses in Bangladesh who are 18 or older and pass our KYC check. You need a valid NID or trade licence, a phone number in your name, and a bank or bKash account for payouts." },
    ] },
    { id: "prohibited-items", title: "Prohibited items", blocks: [
      { tiles: [
        { label: "Weapons", icon: "Knife" }, { label: "Prescription drugs*", icon: "Pill" }, { label: "Explosives", icon: "FireSimple" },
        { label: "Fake brands", icon: "SealWarning" }, { label: "Adult content", icon: "EyeSlash" }, { label: "Currency & gift cards", icon: "Gift" },
      ], footnote: "* Prescription medicine can only be sold by licensed pharmacies through Freya Pharmacy." },
    ] },
    { id: "listing-rules", title: "Listing rules", blocks: [
      { list: ["Use your own real photos and honest descriptions", "Show the correct price, stock and return window", 'No misleading discounts: the "before" price must be real', "No contact details or outside links in listings"] },
    ] },
    { id: "shipping-and-service", title: "Shipping and service", blocks: [
      { list: ["Hand confirmed orders to the courier within 48 hours", "Pack items safely; mark fragile items", "Answer buyer messages within 24 hours", "Accept returns that follow our Returns policy"] },
    ] },
    { id: "strikes-and-penalties", title: "Strikes and penalties", blocks: [
      { strikes: [
        { tone: "amber", title: "Warning", text: "First problem, for example a late shipment. We tell you how to fix it." },
        { tone: "orange", title: "Hold", text: "Repeated problems. Payouts are held and listings hidden for 7 days." },
        { tone: "red", title: "Closed", text: "Fake products, fraud or many strikes. The shop is closed for good." },
      ] },
    ] },
    { id: "payouts", title: "Payouts", blocks: [
      { p: "Earnings from delivered orders are paid every 7 days (every 3 days on Pro), after commission, plan fees and any refunds. You can see every payout in your Seller Center." },
    ] },
  ],
};

/** Page title and description for the <head>: "[Page title] · Freya Trading", description = the lead. */
export const headFor = (m: PageMeta) => ({ title: m.title, description: m.lead });
