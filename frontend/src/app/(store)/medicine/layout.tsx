import { CapsuleLoader } from "@/components/loading/CapsuleLoader";

/** Everything under /medicine. The capsule loader is server-rendered here so a direct visit shows it on the first frame. */
export default function MedicineLayout({ children }: { children: React.ReactNode }) {
  return (
    <>
      <CapsuleLoader />
      {children}
    </>
  );
}
