import { z } from "zod";

/** Shared zod pieces for every form (see components/forms). Messages are the ones shown under the fields. */
export const name = (msg = "Please enter your name") => z.string().trim().min(2, msg).max(60, msg);
export const bdPhone = (msg = "Enter an 11 digit number starting with 01") => z.string().regex(/^01[3-9]\d{8}$/, msg);
export const email = (msg = "Enter a valid email address") => z.string().trim().email(msg);
export const phoneOrEmail = (msg = "Enter a valid phone number or email") =>
  z.string().trim().refine((v) => /^01[3-9]\d{8}$/.test(v.replace(/\D/g, "")) || /^\S+@\S+\.\S+$/.test(v), msg);
export const orderId = (msg = "Order IDs look like FT-261109-0042") => z.string().trim().regex(/^FT-([A-Z0-9]{6}|\d{6}-\d{4,8}(-[A-Z])?)$/i, msg);
export const optionalOrderId = (msg?: string) => orderId(msg).or(z.literal(""));
export const message = (msg = "Please write at least 20 characters") => z.string().trim().min(20, msg).max(1000, msg);
export const password = (msg = "Use at least 8 characters") => z.string().min(8, msg);
export const otp = (msg = "The code is not correct") => z.string().regex(/^\d{6}$/, msg);
