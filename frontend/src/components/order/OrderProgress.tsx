import "./order-success.css";

function placedLabel(iso: string): string {
  const d = new Date(iso);
  const time = new Intl.DateTimeFormat("en-US", { timeZone: "Asia/Dhaka", hour: "numeric", minute: "2-digit" }).format(d);
  const day = (x: Date) => new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Dhaka" }).format(x);
  return day(d) === day(new Date()) ? `Today, ${time}` : `${new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Dhaka", day: "numeric", month: "short" }).format(d)}, ${time}`;
}

/** Order progress: placed (done, with time), confirming (animated), packed by the seller, on the way. */
export function OrderProgress({ placedAt, seller, courier }: { placedAt: string; seller: string; courier: string }) {
  const steps = [
    { state: "done", title: "Order placed", sub: placedLabel(placedAt) },
    { state: "now", title: "Confirming", sub: "SMS or call" },
    { state: "", title: "Packed by seller", sub: seller },
    { state: "", title: "On the way", sub: courier ? `${courier} courier` : "By courier" },
  ];
  return (
    <div className="os-tl os-fade" style={{ animationDelay: "1.8s" }}>
      <b>Order progress</b>
      <ol className="os-steps">
        {steps.map((s) => (
          <li key={s.title} className={s.state ? `os-${s.state}` : undefined} aria-current={s.state === "now" ? "step" : undefined}>
            <div className="os-bar" />
            <b>{s.title}</b>
            <small>{s.sub}</small>
          </li>
        ))}
      </ol>
    </div>
  );
}
