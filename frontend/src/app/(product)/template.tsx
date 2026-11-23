import { PageTemplate } from "@/components/ui/page-template";

export default function Template({ children }: { children: React.ReactNode }) {
  return <PageTemplate>{children}</PageTemplate>;
}
