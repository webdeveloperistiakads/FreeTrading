"use client";

import { useState } from "react";
import { Controller } from "react-hook-form";
import { z } from "zod";
import { ChatCircleDots, ChatText, Clock, CreditCard, EnvelopeSimple, Hash, Headset, MapPin, Package, PaperPlaneTilt, Phone, Question, Receipt, Storefront, Truck, User, WhatsappLogo, type Icon } from "@phosphor-icons/react";
import { Link } from "@/lib/view-transitions";
import { ChoiceChips, FileDrop, FormActions, FormCard, FormGrid, FormSuccess, PhoneInput, SubmitButton, TextArea, TextInput, useFormKit, Button } from "@/components/forms";
import { OfficeMap } from "@/components/contact/OfficeMap";
import { contact as c } from "@/lib/content/footer-pages";
import { digitsOf, isReal, siteInfo } from "@/lib/content/site";
import { bdPhone, message, name, optionalOrderId } from "@/lib/validation";
import { openChat } from "./client";

const icons: Record<string, Icon> = { Package, Truck, Receipt, CreditCard, Storefront, Question, Phone, ChatText, EnvelopeSimple };

function Channels() {
  const card = "i-tile hov flex flex-col text-left";
  const [chat, hotline, wa, mail] = c.ways;
  const tel = isReal(siteInfo.hotline) ? `tel:${siteInfo.hotline}` : "#";
  const waHref = isReal(siteInfo.whatsapp) ? `https://wa.me/${digitsOf(siteInfo.whatsapp)}` : "#";
  const mailHref = isReal(siteInfo.supportEmail) ? `mailto:${siteInfo.supportEmail}` : "#";
  const head = (icon: React.ReactNode, tone: string) => <span className={`i-ico ${tone}`}>{icon}</span>;
  return (
    <section className="grid gap-4">
      <h2 className="i-h2">{c.waysHeading}</h2>
      <div className="i-grid i-g4">
        <button type="button" className={card} onClick={openChat}>{head(<ChatCircleDots size="1.3125rem" aria-hidden="true" />, "")}<h3>{chat!.title}</h3><p>{chat!.text}</p></button>
        <a className={card} href={tel}>{head(<Phone size="1.3125rem" aria-hidden="true" />, "blue")}<h3>{hotline!.title}</h3><p>{hotline!.text}</p></a>
        <a className={card} href={waHref} target="_blank" rel="noopener noreferrer">{head(<WhatsappLogo size="1.3125rem" aria-hidden="true" />, "green")}<h3>{wa!.title}</h3><p>{wa!.text}</p></a>
        <a className={card} href={mailHref}>{head(<EnvelopeSimple size="1.3125rem" aria-hidden="true" />, "neutral")}<h3>{mail!.title}</h3><p>{mail!.text}</p></a>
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
  message: message(f.errors.message),
});

function ContactForm() {
  const { form, status, done, submit, ok, err, reset } = useFormKit(schema, { defaultValues: { name: "", phone: "", topic: "", order: "", reply: "Call", message: "" } });
  const [photo, setPhoto] = useState<File | null>(null);
  const first = form.getValues("name").trim().split(" ")[0] ?? "";

  return (
    <FormCard icon={Headset} title={f.heading} subtitle={f.subtitle} badge={f.badge}>
      {done ? (
        <FormSuccess title={f.successTitle} message={f.success(first)} ticket={f.ticket(`${siteInfo.ticketPrefix}1042`)}>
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
            <div className="ff-full">
              <Controller control={form.control} name="message" render={({ field }) => (
                <TextArea label={f.message} required icon={ChatText} placeholder={f.messagePh} value={field.value} onChange={field.onChange} onBlur={field.onBlur} ref={field.ref} error={err("message")} />
              )} />
            </div>
            <div className="ff-full">
              <FileDrop label={f.attach} optional file={photo} onChange={setPhoto} title={f.attachTitle} sub={f.attachSub} browse={f.attachBrowse} />
            </div>
          </FormGrid>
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
  const [name, address, hours, note] = o.lines;
  const row = (Ico: Icon, label: string, value: string) => (
    <li className="flex items-start gap-3">
      <span className="i-ico !size-10 !rounded-[0.7rem]"><Ico size="1.15rem" aria-hidden="true" /></span>
      <span><b className="block text-[0.72rem] font-bold uppercase tracking-wider text-muted">{label}</b><span className="text-[0.9rem] font-semibold leading-snug">{value}</span></span>
    </li>
  );
  return (
    <section className="i-card grid content-start gap-4 !p-5 sm:!p-6">
      <h2 className="i-h2">{o.heading}</h2>
      <b className="-mb-2 text-[1.05rem]">{name}</b>
      <ul className="grid gap-3.5">
        {row(MapPin, o.labels.address, address!)}
        {row(Clock, o.labels.hours, hours!.replace("Opening hours: ", ""))}
        {row(Phone, o.labels.phone, siteInfo.hotline)}
        {row(EnvelopeSimple, o.labels.email, siteInfo.supportEmail)}
      </ul>
      <p className="text-[0.82rem] text-muted">{note}</p>
      <OfficeMap />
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
