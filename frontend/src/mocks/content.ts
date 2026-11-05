import type { Banner, CategoryTile, Faq, PublicSettings, Zone } from '@/types/api';
import { DEFAULT_ZONE } from '@/lib/constants';

/** Bilingual fixture text. The router resolves it the way API Resources do: current locale's value. */
export interface Text {
  en: string;
  bn: string;
}

type Localized<T, K extends keyof T> = Omit<T, K> & Record<K, Text>;

const icon = (slug: string) => `/images/placeholders/category-${slug}.svg`;

export const CATEGORY_TILES: Localized<CategoryTile, 'name'>[] = [
  { slug: 'mobiles', name: { en: 'Mobiles', bn: 'মোবাইল' }, icon: icon('mobiles') },
  { slug: 'electronics', name: { en: 'Electronics', bn: 'ইলেকট্রনিক্স' }, icon: icon('electronics') },
  { slug: 'home-appliances', name: { en: 'Home & appliances', bn: 'হোম ও অ্যাপ্লায়েন্স' }, icon: icon('home-appliances') },
  { slug: 'kitchen', name: { en: 'Kitchen', bn: 'কিচেন' }, icon: icon('kitchen') },
  { slug: 'mens-fashion', name: { en: "Men's fashion", bn: 'ছেলেদের ফ্যাশন' }, icon: icon('mens-fashion') },
  { slug: 'womens-fashion', name: { en: "Women's fashion", bn: 'মেয়েদের ফ্যাশন' }, icon: icon('womens-fashion') },
  { slug: 'beauty', name: { en: 'Beauty', bn: 'বিউটি' }, icon: icon('beauty') },
  { slug: 'attar-fragrance', name: { en: 'Attar & fragrance', bn: 'আতর ও সুগন্ধি' }, icon: icon('attar-fragrance') },
  { slug: 'groceries', name: { en: 'Groceries', bn: 'গ্রোসারি' }, icon: icon('groceries') },
  { slug: 'health', name: { en: 'Health', bn: 'স্বাস্থ্য' }, icon: icon('health') },
  { slug: 'baby-kids', name: { en: 'Baby & kids', bn: 'শিশু ও বাচ্চা' }, icon: icon('baby-kids') },
  { slug: 'computers', name: { en: 'Computers', bn: 'কম্পিউটার' }, icon: icon('computers') },
  { slug: 'footwear', name: { en: 'Footwear', bn: 'জুতা' }, icon: icon('footwear') },
  { slug: 'sports', name: { en: 'Sports', bn: 'খেলাধুলা' }, icon: icon('sports') },
  { slug: 'books', name: { en: 'Books', bn: 'বই' }, icon: icon('books') },
  { slug: 'tools', name: { en: 'Tools', bn: 'টুলস' }, icon: icon('tools') },
];

interface MenuRow {
  slug: string;
  name: Text;
  children: { slug: string; name: Text }[];
}

export const MENU: MenuRow[] = [
  {
    slug: 'electronics',
    name: { en: 'Electronics', bn: 'ইলেকট্রনিক্স' },
    children: [
      { slug: 'earbuds-headphones', name: { en: 'Earbuds and headphones', bn: 'ইয়ারবাড ও হেডফোন' } },
      { slug: 'smart-watches', name: { en: 'Smart watches', bn: 'স্মার্ট ওয়াচ' } },
      { slug: 'televisions', name: { en: 'Televisions', bn: 'টেলিভিশন' } },
      { slug: 'speakers', name: { en: 'Speakers', bn: 'স্পিকার' } },
      { slug: 'ips-backup', name: { en: 'IPS and backup', bn: 'আইপিএস ও ব্যাকআপ' } },
      { slug: 'computers', name: { en: 'Computers', bn: 'কম্পিউটার' } },
    ],
  },
  {
    slug: 'mobiles',
    name: { en: 'Mobiles', bn: 'মোবাইল' },
    children: [
      { slug: 'smartphones', name: { en: 'Smartphones', bn: 'স্মার্টফোন' } },
      { slug: 'feature-phones', name: { en: 'Feature phones', bn: 'ফিচার ফোন' } },
      { slug: 'power-banks', name: { en: 'Power banks', bn: 'পাওয়ার ব্যাংক' } },
      { slug: 'chargers-cables', name: { en: 'Chargers and cables', bn: 'চার্জার ও কেবল' } },
      { slug: 'phone-accessories', name: { en: 'Phone accessories', bn: 'ফোন এক্সেসরিজ' } },
    ],
  },
  {
    slug: 'home-appliances',
    name: { en: 'Home & appliances', bn: 'হোম ও অ্যাপ্লায়েন্স' },
    children: [
      { slug: 'fans', name: { en: 'Fans and rechargeable fans', bn: 'ফ্যান ও রিচার্জেবল ফ্যান' } },
      { slug: 'irons', name: { en: 'Irons', bn: 'আয়রন' } },
      { slug: 'heaters', name: { en: 'Room heaters', bn: 'রুম হিটার' } },
      { slug: 'lights', name: { en: 'Lights', bn: 'লাইট' } },
      { slug: 'water-filters', name: { en: 'Water filters', bn: 'ওয়াটার ফিল্টার' } },
    ],
  },
  {
    slug: 'kitchen',
    name: { en: 'Kitchen', bn: 'কিচেন' },
    children: [
      { slug: 'kettles', name: { en: 'Electric kettles', bn: 'ইলেকট্রিক কেটলি' } },
      { slug: 'air-fryers', name: { en: 'Air fryers', bn: 'এয়ার ফ্রায়ার' } },
      { slug: 'rice-cookers', name: { en: 'Rice cookers', bn: 'রাইস কুকার' } },
      { slug: 'blenders', name: { en: 'Blenders', bn: 'ব্লেন্ডার' } },
      { slug: 'induction-cookers', name: { en: 'Induction cookers', bn: 'ইন্ডাকশন কুকার' } },
      { slug: 'microwave-ovens', name: { en: 'Microwave ovens', bn: 'মাইক্রোওয়েভ ওভেন' } },
    ],
  },
  {
    slug: 'fashion',
    name: { en: 'Fashion', bn: 'ফ্যাশন' },
    children: [
      { slug: 'panjabi', name: { en: 'Panjabi', bn: 'পাঞ্জাবি' } },
      { slug: 'three-piece', name: { en: 'Three-piece', bn: 'থ্রি-পিস' } },
      { slug: 'sarees', name: { en: 'Sarees', bn: 'শাড়ি' } },
      { slug: 'footwear', name: { en: 'Footwear', bn: 'জুতা' } },
      { slug: 'bags-wallets', name: { en: 'Bags and wallets', bn: 'ব্যাগ ও ওয়ালেট' } },
    ],
  },
  {
    slug: 'beauty',
    name: { en: 'Beauty', bn: 'বিউটি' },
    children: [
      { slug: 'attar-fragrance', name: { en: 'Attar and fragrance', bn: 'আতর ও সুগন্ধি' } },
      { slug: 'skin-care', name: { en: 'Skin care', bn: 'স্কিন কেয়ার' } },
      { slug: 'hair-care', name: { en: 'Hair care', bn: 'হেয়ার কেয়ার' } },
      { slug: 'makeup', name: { en: 'Makeup', bn: 'মেকআপ' } },
    ],
  },
  {
    slug: 'groceries',
    name: { en: 'Groceries', bn: 'গ্রোসারি' },
    children: [
      { slug: 'rice', name: { en: 'Rice', bn: 'চাল' } },
      { slug: 'oil', name: { en: 'Cooking oil', bn: 'রান্নার তেল' } },
      { slug: 'tea-coffee', name: { en: 'Tea and coffee', bn: 'চা ও কফি' } },
      { slug: 'honey-nuts', name: { en: 'Honey and nuts', bn: 'মধু ও বাদাম' } },
    ],
  },
];

export const ZONES: Localized<Zone, 'name' | 'eta_text'>[] = [
  { code: DEFAULT_ZONE, name: { en: 'Inside Dhaka', bn: 'ঢাকার ভেতরে' }, fee_amount: 6000, eta_text: { en: '1–2 days', bn: '১–২ দিন' } },
  { code: 'dhaka_suburb', name: { en: 'Dhaka suburbs', bn: 'ঢাকার আশপাশে' }, fee_amount: 10000, eta_text: { en: '2–3 days', bn: '২–৩ দিন' } },
  { code: 'outside_dhaka', name: { en: 'Outside Dhaka', bn: 'ঢাকার বাইরে' }, fee_amount: 12000, eta_text: { en: '3–5 days', bn: '৩–৫ দিন' } },
];

// Placeholder contact details only (rules.md §0.7: no real numbers in code).
export const SETTINGS: PublicSettings = {
  site_name: 'Freya Trading',
  hotline: '09600-000000',
  support_email: 'support@example.com',
  social_links: { facebook: null, youtube: null },
  features: { wishlist: true, points: true },
};

const banner = (name: string, locale: string, size: 'desktop' | 'mobile') =>
  `/images/placeholders/banner-${name}-${locale}-${size}.svg`;

function heroBanner(id: number, name: string, link: string, alt: Text): (locale: 'en' | 'bn') => Banner {
  return (locale) => ({
    id,
    image_path: banner(name, locale, 'desktop'),
    image_mobile_path: banner(name, locale, 'mobile'),
    link,
    alt: alt[locale],
  });
}

function promoBanner(id: number, name: string, link: string, alt: Text): (locale: 'en' | 'bn') => Banner {
  return (locale) => {
    const image = `/images/placeholders/banner-${name}-${locale}.svg`;
    return { id, image_path: image, image_mobile_path: image, link, alt: alt[locale] };
  };
}

export const HERO_BANNERS = [
  heroBanner(1, 'winter-kitchen', '/category/kitchen', {
    en: 'Winter kitchen: electric kettles, rice cookers and air fryers from verified sellers',
    bn: 'শীতের রান্নাঘর: ভেরিফাইড বিক্রেতাদের ইলেকট্রিক কেটলি, রাইস কুকার ও এয়ার ফ্রায়ার',
  }),
  heroBanner(2, 'load-shedding', '/category/home-appliances', {
    en: 'Ready for load-shedding: rechargeable fans, lights and power banks',
    bn: 'লোডশেডিংয়ের প্রস্তুতি: রিচার্জেবল ফ্যান, লাইট ও পাওয়ার ব্যাংক',
  }),
  heroBanner(3, 'winter-wear', '/category/fashion', {
    en: 'Panjabi, three-piece and shawls from Rajshahi and Tangail',
    bn: 'রাজশাহী ও টাঙ্গাইলের পাঞ্জাবি, থ্রি-পিস ও শাল',
  }),
];

export const PROMO_BANNERS = [
  promoBanner(11, 'promo-districts', '/page/shipping', {
    en: 'Delivery to all 64 districts. See delivery charges and times',
    bn: '৬৪ জেলায় ডেলিভারি। ডেলিভারি চার্জ ও সময় দেখুন',
  }),
  promoBanner(12, 'promo-official', '/stores', {
    en: 'Official brand stores. Buy directly from the brand',
    bn: 'অফিশিয়াল ব্র্যান্ড স্টোর। সরাসরি ব্র্যান্ড থেকে কিনুন',
  }),
  promoBanner(13, 'promo-returns', '/page/refund', {
    en: 'Changed your mind? 7-day returns on most items',
    bn: 'মত বদলেছেন? বেশিরভাগ পণ্যে ৭ দিনের রিটার্ন',
  }),
];

export const FAQS: Localized<Faq, 'question' | 'answer'>[] = [
  {
    id: 1,
    question: { en: 'How does Cash on Delivery work?', bn: 'ক্যাশ অন ডেলিভারি কীভাবে কাজ করে?' },
    answer: {
      en: 'Place your order and pay nothing in advance. When the courier brings your parcel, you can open the box in front of them, check the item, and then pay the amount shown on your order.',
      bn: 'অর্ডার করতে আগে কোনো টাকা দিতে হয় না। কুরিয়ার পার্সেল নিয়ে এলে আপনি তার সামনেই বক্স খুলে পণ্য দেখে নিতে পারবেন, তারপর অর্ডারে দেখানো টাকা পরিশোধ করবেন।',
    },
  },
  {
    id: 2,
    question: { en: 'How long does delivery take, and what does it cost?', bn: 'ডেলিভারিতে কত সময় লাগে, আর চার্জ কত?' },
    answer: {
      en: 'Inside Dhaka usually takes 1–2 days, Dhaka suburbs 2–3 days, and the rest of the country 3–5 days. The delivery charge depends on your zone and is charged per parcel. You will see it on each product and again at checkout.',
      bn: 'ঢাকার ভেতরে সাধারণত ১–২ দিন, ঢাকার আশপাশে ২–৩ দিন এবং দেশের বাকি অংশে ৩–৫ দিন লাগে। ডেলিভারি চার্জ আপনার এলাকার ওপর নির্ভর করে এবং প্রতি পার্সেলে আলাদা হিসাব হয়। প্রতিটি পণ্যে এবং চেকআউটের সময় তা দেখতে পাবেন।',
    },
  },
  {
    id: 3,
    question: { en: 'Why might one order arrive as two parcels?', bn: 'একটি অর্ডার কেন দুটি পার্সেলে আসতে পারে?' },
    answer: {
      en: 'Each store ships its own items. If you buy from two stores in one cart, you get two parcels, and each parcel has its own delivery charge and tracking.',
      bn: 'প্রতিটি স্টোর নিজের পণ্য আলাদাভাবে পাঠায়। এক কার্টে দুটি স্টোর থেকে কিনলে দুটি পার্সেল আসবে, আর প্রতিটি পার্সেলের ডেলিভারি চার্জ ও ট্র্যাকিং আলাদা হবে।',
    },
  },
  {
    id: 4,
    question: { en: 'Can I return an item?', bn: 'আমি কি পণ্য রিটার্ন করতে পারব?' },
    answer: {
      en: 'Most items can be returned within 7 days of delivery. Opened hygiene items, perishable food, digital goods and made-to-order items cannot be returned. Refunds for Cash on Delivery orders go to your Freya Points, or to your bank or bKash on request.',
      bn: 'বেশিরভাগ পণ্য ডেলিভারির ৭ দিনের মধ্যে রিটার্ন করা যায়। খোলা স্বাস্থ্যসামগ্রী, পচনশীল খাবার, ডিজিটাল পণ্য এবং অর্ডার দিয়ে বানানো পণ্য রিটার্ন করা যায় না। ক্যাশ অন ডেলিভারি অর্ডারের রিফান্ড ফ্রেয়া পয়েন্টস হিসেবে আসে, অথবা অনুরোধ করলে ব্যাংক বা বিকাশে পাঠানো হয়।',
    },
  },
  {
    id: 5,
    question: { en: 'How do I track my order?', bn: 'আমার অর্ডার কীভাবে ট্র্যাক করব?' },
    answer: {
      en: 'Open Track order and enter your order number and phone number. You do not need an account. We also send an SMS with a tracking link when your parcel ships.',
      bn: '“অর্ডার ট্র্যাক করুন” পেজে আপনার অর্ডার নম্বর ও ফোন নম্বর দিন। এর জন্য অ্যাকাউন্ট লাগবে না। পার্সেল পাঠানোর সময় ট্র্যাকিং লিংকসহ একটি এসএমএসও পাঠানো হয়।',
    },
  },
  {
    id: 6,
    question: { en: 'Is it safe to buy on Freya?', bn: 'ফ্রেয়াতে কেনাকাটা করা কি নিরাপদ?' },
    answer: {
      en: 'You never pay before the parcel reaches you. Every seller is checked and approved by our team before their store goes live, and each store shows an Official or Verified badge. Counterfeit goods are not allowed.',
      bn: 'পার্সেল হাতে পাওয়ার আগে আপনাকে কোনো টাকা দিতে হয় না। প্রতিটি বিক্রেতাকে আমাদের টিম যাচাই করে অনুমোদন দেওয়ার পরেই স্টোর চালু হয়, আর প্রতিটি স্টোরে অফিশিয়াল বা ভেরিফাইড ব্যাজ থাকে। নকল পণ্য বিক্রি করা নিষিদ্ধ।',
    },
  },
  {
    id: 7,
    question: { en: 'How do I sell on Freya?', bn: 'ফ্রেয়াতে কীভাবে বিক্রি করব?' },
    answer: {
      en: 'Apply through Sell on Freya with your business details and documents. After our team approves your store, you can list products, receive orders and get paid weekly for delivered orders.',
      bn: '“ফ্রেয়াতে বিক্রি করুন” থেকে ব্যবসার তথ্য ও কাগজপত্র দিয়ে আবেদন করুন। আমাদের টিম স্টোর অনুমোদন করলে আপনি পণ্য যোগ করতে, অর্ডার নিতে এবং ডেলিভারি হওয়া অর্ডারের টাকা প্রতি সপ্তাহে পেতে পারবেন।',
    },
  },
];

export const BRANDS = [
  { slug: 'walton', name: 'Walton' },
  { slug: 'vision', name: 'Vision' },
  { slug: 'miyako', name: 'Miyako' },
  { slug: 'singer', name: 'Singer' },
  { slug: 'minister', name: 'Minister' },
  { slug: 'symphony', name: 'Symphony' },
  { slug: 'xiaomi', name: 'Xiaomi' },
  { slug: 'realme', name: 'Realme' },
  { slug: 'bajaj', name: 'Bajaj' },
  { slug: 'philips', name: 'Philips' },
];

