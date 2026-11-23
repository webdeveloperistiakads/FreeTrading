import type { Metadata } from "next";
import { Suspense } from "react";
import { MedicinePage } from "@/components/pharmacy/MedicineBrowser";
import { Breadcrumb } from "@/components/ui/overlays";

export const metadata: Metadata = {
  title: "Medicine",
  description: "Genuine medicine from licensed pharmacies. Upload a prescription and a pharmacist checks every order before it ships.",
};

export default function MedicineRoute() {
  return (
    <div className="container-page space-y-6 py-6">
      <Breadcrumb items={[{ label: "Home", href: "/" }, { label: "Medicine" }]} />
      <Suspense>
        <MedicinePage />
      </Suspense>
    </div>
  );
}
