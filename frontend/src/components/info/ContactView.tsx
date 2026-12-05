"use client";

import { useState } from "react";
import { Controller } from "react-hook-form";
import { z } from "zod";
import { ChatCircleDots, ChatText, Clock, CreditCard, EnvelopeSimple, Hash, Headset, MapPin, Package, PaperPlaneTilt, Phone, Question, Receipt, Storefront, Truck, User, WhatsappLogo, type Icon } from "@phosphor-icons/react";
import { Link } from "@/lib/view-transitions";
import { ChoiceChips, FileDrop, FormActions, FormCard, FormGrid, FormSuccess, PhoneInput, SubmitButton, TextArea, TextInput, useFormKit, Button } from "@/components/forms";
import { OfficeMap } from "@/components/contact/OfficeMap";
import { contact as c } from "@/lib/content/footer-pages";
import { useSiteInfo } from "@/components/site-info";
import { fillCompany, telHref, whatsappHref } from "@/lib/company";
import { bdPhone, message, name, optionalOrderId } from "@/lib/validation";
import { openChat } from "./client";
import { openTicket, uploadTicketPhoto } from "@/lib/api/support";
import { useAuthStore } from "@/lib/auth/store";

const icons: Record<string, Icon> = { Package, Truck, Receipt, CreditCard, Storefront, Question, Phone, ChatText, EnvelopeSimple };

function Channels() {
  const card = "i-tile hov flex flex-col text-left";
  const [chat, hotline, wa, mail] = c.ways;
  const info = useSiteInfo();
  const say = (text: string) => fillCompany(text, info);
  const head = (icon: React.ReactNode, tone: string) => <span className={`i-ico ${tone}`}>{icon}</span>;
  return (
    <section className="grid gap-4">
      <h2 className="i-h2">{c.waysHeading}</h2>
      <div className="i-grid i-g4">
        <button type="button" className={card} onClick={openChat}>{head(<ChatCircleDots size="1.3125rem" aria-hidden="true" />, "")}<h3>{chat!.title}</h3><p>{chat!.text}</p></button>
        {info.hotline && <a className={card} href={telHref(info.hotline)}>{head(<Phone size="1.3125rem" aria-hidden="true" />, "blue")}<h3>{hotline!.title}</h3><p>{say(hotline!.text!)}</p></a>}
        {info.whatsapp && <a className={card} href={whatsappHref(info.whatsapp)} target="_blank" rel="noopener noreferrer">{head(<WhatsappLogo size="1.3125rem" aria-hidden="true" />, "green")}<h3>{wa!.title}</h3><p>{say(wa!.text!)}</p></a>}
        {info.support_email && <a className={card} href={`mailto:${info.support_email}`}>{head(<EnvelopeSimple size="1.3125rem" aria-hidden="true" />, "neutral")}<h3>{mail!.title}</h3><p>{say(mail!.text!)}</p></a>}
      </div>
    </section>
  );
}

const f = c.form;
const schema = z.object({
  name: name(f.errors.name),
  phone: bdPhone(f.errors.phone),
  topic: z.string().min(1, f.errors.topic),
  order: optionalOrderId(f.errors.order),
  reply: z.string(),
  email: z.union([z.literal(""), z.string().trim().email(f.errors.email)]),
  message: message(f.errors.message),
  // honeypot: hidden, people leave it empty
  website: z.string(),
}).refine((v) => v.reply !== "Email" || v.email !== "", { path: ["email"], message: f.errors.email });

function ContactForm() {
  const [photo, setPhoto] = useState<File | null>(null);
  const [ticket, setTicket] = useState("");
  const [problem, setProblem] = useState("");
  const loggedIn = useAuthStore((s) => Boolean(s.user));
  const { form, status, done, submit, ok, err, reset } = useFormKit(schema, {
    defaultValues: { name: "", phone: "", topic: "", order: "", reply: "Call", email: "", message: "", website: "" },
    delay: 0,
    onSubmit: async (v) => {
      setProblem("");
      try {
        const keys = photo && loggedIn ? [await uploadTicketPhoto(photo)] : [];
        const made = await openTicket({
          name: v.name,
          phone: v.phone,
          email: v.email || null,
          topic: v.topic,
          order_number: v.order || null,
          message: v.message,
          reply_by: v.reply === "Email" ? "email" : v.reply === "SMS" ? "sms" : "call",
          attachment_keys: keys,
          website: v.website,
        });
        setTicket(made.number);
      } catch (e) {
        setProblem((e as Error).message);
        throw e;
      }
    },
  });
  const reply = form.watch("reply");
  const first = form.getValues("name").trim().split(" ")[0] ?? "";

  return (
    <FormCard icon={Headset} title={f.heading} subtitle={f.subtitle} badge={f.badge}>
      {done ? (
        <FormSuccess title={f.successTitle} message={f.success(first)} ticket={f.ticket(ticket)}>
          <Button onClick={() => { reset(); setPhoto(null); }}>{f.again}</Button>
          <Link href="/help" className="ff-btn ff-btn-primary">{f.toHelp}</Link>
        </FormSuccess>
      ) : (
        <form onSubmit={submit} noValidate>
          <FormGrid>
            <TextInput label={f.name} required icon={User} placeholder={f.namePh} autoComplete="name" error={err("name")} valid={ok("name")} {...form.register("name")} />
            <Controller control={form.control} name="phone" render={({ field }) => (
              <PhoneInput label={f.phone} required hint={f.phoneHint} value={field.value} onChange={field.onChange} onBlur={field.onBlur} ref={field.ref} error={err("phone")} valid={ok("phone")} />
            )} />
            <div className="ff-full">
              <Controller control={form.control} name="topic" render={({ field }) => (
                <ChoiceChips label={f.topic} required value={field.value} onChange={(v) => { field.onChange(v); field.onBlur(); }} error={err("topic")} options={f.topics.map((t) => ({ value: t.value, label: t.value, icon: icons[t.icon] }))} />
              )} />
            </div>
            <TextInput label={f.order} optional icon={Hash} placeholder={f.orderPh} hint={f.orderHint} error={err("order")} valid={ok("order")} {...form.register("order")} />
            <Controller control={form.control} name="reply" render={({ field }) => (
              <ChoiceChips label={f.reply} value={field.value} onChange={(v) => field.onChange(v)} options={f.replies.map((t) => ({ value: t.value, label: t.value, icon: icons[t.icon] }))} />
            )} />
            {reply === "Email" && (
              <TextInput label={f.email} required icon={EnvelopeSimple} type="email" autoComplete="email" placeholder={f.emailPh} error={err("email")} valid={ok("email")} {...form.register("email")} />
            )}
            <div aria-hidden="true" className="absolute -left-[9999px] size-px overflow-hidden">
              <label>Website<input type="text" tabIndex={-1} autoComplete="off" {...form.register("website")} /></label>
            </div>
            <div className="ff-full">
              <Controller control={form.control} name="message" render={({ field }) => (
                <TextArea label={f.message} required icon={ChatText} placeholder={f.messagePh} value={field.value} onChange={field.onChange} onBlur={field.onBlur} ref={field.ref} error={err("message")} />
              )} />
            </div>
            <div className="ff-full">
              {loggedIn ? (
                <FileDrop label={f.attach} optional file={photo} onChange={setPhoto} title={f.attachTitle} sub={f.attachSub} browse={f.attachBrowse} accept={["image/jpeg", "image/png"]} />
              ) : (
                <p className="text-[0.85rem] text-muted">{f.attachLogin}</p>
              )}
            </div>
          </FormGrid>
          {problem && <p role="alert" className="text-sm font-semibold text-error">{problem}</p>}
          <FormActions note={f.privacy}>
            <SubmitButton status={status} labels={{ idle: f.button, loading: f.sending, success: f.sent }} icon={<PaperPlaneTilt size="1.15rem" weight="bold" />} />
          </FormActions>
        </form>
      )}
    </FormCard>
  );
}

function Office() {
  const o = c.office;
  const [, , hours, note] = o.lines;
  const info = useSiteInfo();
  const row = (Ico: Icon, label: string, value: string) => (
    <li className="flex items-start gap-3">
      <span className="i-ico !size-10 !rounded-[0.7rem]"><Ico size="1.15rem" aria-hidden="true" /></span>
      <span><b className="block text-[0.72rem] font-bold uppercase tracking-wider text-muted">{label}</b><span className="text-[0.9rem] font-semibold leading-snug">{value}</span></span>
    </li>
  );
  return (
    <section className="i-card grid content-start gap-4 !p-5 sm:!p-6">
      <h2 className="i-h2">{o.heading}</h2>
      <b className="-mb-2 text-[1.05rem]">{info.name}</b>
      <ul className="grid gap-3.5">
        {info.address && row(MapPin, o.labels.address, info.address)}
        {row(Clock, o.labels.hours, hours!.replace("Opening hours: ", ""))}
        {info.hotline && row(Phone, o.labels.phone, info.hotline)}
        {info.support_email && row(EnvelopeSimple, o.labels.email, info.support_email)}
      </ul>
      <p className="text-[0.82rem] text-muted">{note}</p>
      {info.address && <OfficeMap />}
    </section>
  );
}

export function ContactView() {
  return (
    <>
      <Channels />
      <div className="grid items-start gap-6 min-[1100px]:grid-cols-[1.65fr_1fr]">
        <ContactForm />
        <Office />
      </div>
    </>
  );
}
