export interface User {
  id: string;
  name: string;
  phone: string; // digits, 01XXXXXXXXX ("" for an account made with Google that has no phone yet)
  email?: string;
  createdAt: string;
  marketingSms: boolean;
  /** From the server, for example "customer" or "seller_owner". It only decides what to ask for; the API checks access. */
  roles?: string[];
}

export type AuthErrorCode =
  | "phone_taken"
  | "email_taken"
  | "wrong_password"
  | "no_password"
  | "no_account"
  | "wrong_code"
  | "code_expired"
  | "too_many"
  | "blocked"
  | "network"
  | "invalid";

export class AuthError extends Error {
  constructor(public code: AuthErrorCode, message: string) {
    super(message);
  }
}

export const authMessages: Record<AuthErrorCode, string> = {
  phone_taken: "This number already has an account.",
  email_taken: "This email is already used by another account.",
  wrong_password: "Wrong password. Try again or log in with a code.",
  no_password: "This account has no password yet. Log in with a code instead.",
  no_account: "No account found for this number.",
  wrong_code: "The code is not correct",
  code_expired: "This code has expired. Ask for a new one.",
  too_many: "Too many tries. Please wait 10 minutes.",
  blocked: "This account is blocked. Please contact support.",
  network: "We could not reach Freya. Check your connection and try again.",
  invalid: "Something is not right. Please check and try again.",
};

/** What the shopper was doing when we asked them to log in. Finished automatically afterwards. */
export interface PendingAction {
  /** "order": a form on this page places an order; after login the shopper stays where they are. */
  type: "add_to_cart" | "buy_now" | "checkout" | "open_cart" | "wishlist" | "order" | "prescription";
  productId?: string;
  variantId?: string;
  qty?: number;
  returnTo: string;
  /** Snapshot for the pop-up row and the toast. */
  preview?: { title: string; image?: string; price?: number };
}
