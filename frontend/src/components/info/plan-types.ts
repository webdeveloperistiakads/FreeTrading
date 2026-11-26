/** One plan as the public plans page draws it. */
export interface PlanContent {
  id: string;
  name: string;
  monthly: number;
  /** Only the built-in text has a yearly price; the API bills monthly. */
  yearly?: number;
  commission: number;
  tagline: string;
  badge?: string;
  included: string[];
  excluded: string[];
  button: string;
  productLimit?: number | null;
}
