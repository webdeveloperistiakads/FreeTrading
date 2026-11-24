export interface User {
  id: string;
  name: string;
  phone: string; // digits, 01XXXXXXXXX
  email?: string;
  createdAt: string;
  marketingSms: boolean;
}

export type AuthErrorCode = "phone_taken" | "wrong_password" | "no_account" | "wrong_code" | "code_expired" | "too_many" | "invalid";

export class AuthError extends Error {
  constructor(public code: AuthErrorCode, message: string) {
    super(message);
  }
}

export const authMessages: Record<AuthErrorCode, string> = {
  phone_taken: "This number already has an account.",
  wrong_password: "Wrong password. Try again or log in with a code.",
  no_account: "No account found for this number.",
  wrong_code: "The code is not correct",
  code_expired: "This code has expired. Ask for a new one.",
  too_many: "Too many tries. Please wait 10 minutes.",
  invalid: "Something is not right. Please check and try again.",
};

/** What the shopper was doing when we asked them to log in. Finished automatically afterwards. */
export interface PendingAction {
  type: "add_to_cart" | "buy_now" | "checkout" | "open_cart" | "wishlist";
  productId?: string;
  variantId?: string;
  qty?: number;
  returnTo: string;
  /** Snapshot for the pop-up row and the toast. */
  preview?: { title: string; image?: string; price?: number };
}
