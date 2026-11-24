import { Link } from "@/lib/view-transitions";
import { CloudRain, Drop, Fire, Heartbeat, Smiley, Thermometer } from "@/components/ui/icons";
import "./pharmacy.css";

const needs = [
  { id: "fever", label: "Fever & pain", icon: Thermometer },
  { id: "cold", label: "Cold & flu", icon: CloudRain },
  { id: "gastric", label: "Gastric & acidity", icon: Fire },
  { id: "diabetes", label: "Diabetes care", icon: Drop },
  { id: "heart", label: "Heart & BP", icon: Heartbeat },
  { id: "skin", label: "Skin care", icon: Smiley },
] as const;

/** "Shop by health need": six cards linking to /medicine?condition=... */
export function HealthNeeds() {
  return (
    <section aria-labelledby="health-needs" className="space-y-4">
      <h2 id="health-needs" className="text-[1.625rem]">Shop by health need</h2>
      <div className="hn">
        {needs.map(({ id, label, icon: I }) => (
          <Link key={id} href={`/medicine?condition=${id}`}>
            <span className="ic"><I size="1.375rem" aria-hidden="true" /></span>
            <b>{label}</b>
            <small>86 items</small>
          </Link>
        ))}
      </div>
    </section>
  );
}
