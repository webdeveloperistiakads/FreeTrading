"use client";

import { useEffect, useState } from "react";
import { Controller } from "react-hook-form";
import { z } from "zod";
import { PaperPlaneTilt, Question as QuestionIcon } from "@phosphor-icons/react";
import { FormActions, SubmitButton, TextArea, useFormKit } from "@/components/forms";
import { apiEnabled } from "@/lib/api/client";
import { isApiId } from "@/lib/api/catalog";
import { askQuestion, fetchQuestions, type ProductQuestion } from "@/lib/api/engagement";
import { requireAuth } from "@/lib/auth/gate";

const schema = z.object({ question: z.string().trim().min(5, "Write your question (at least 5 letters)").max(500, "Keep it under 500 characters") });

export function QuestionList({ productId, initial }: { productId: string; initial: ProductQuestion[] }) {
  const [questions, setQuestions] = useState(initial);
  const [problem, setProblem] = useState("");
  const live = apiEnabled && isApiId(productId);

  useEffect(() => {
    if (!live) return;
    let on = true;
    void fetchQuestions(productId).then((p) => on && setQuestions(p.items), () => undefined);
    return () => { on = false; };
  }, [live, productId]);

  const { form, status, submit, err, reset } = useFormKit(schema, {
    defaultValues: { question: "" },
    delay: 0,
    onSubmit: async (v) => {
      setProblem("");
      if (!requireAuth({ type: "order" })) throw new Error("login");
      try {
        const made = await askQuestion(productId, v.question);
        setQuestions((q) => [made, ...q]);
        reset();
      } catch (e) {
        setProblem((e as Error).message);
        throw e;
      }
    },
  });

  return (
    <section id="questions" aria-label="Questions and answers" className="space-y-4">
      {questions.length === 0 && <p className="text-sm text-muted">No questions yet. Ask the shop below.</p>}
      {questions.map((q) => (
        <div key={q.id} className="rounded-card border border-line bg-surface p-4">
          <p className="text-[0.9375rem] font-semibold">Q: {q.body}</p>
          <p className="mt-1 text-sm text-muted">{q.answer ? `A: ${q.answer}` : "Waiting for the shop to answer."}</p>
          <p className="mt-1 text-xs text-muted">Asked by {q.author}</p>
        </div>
      ))}
      {live && (
        <form onSubmit={submit} noValidate className="grid gap-3">
          <Controller control={form.control} name="question" render={({ field }) => (
            <TextArea label="Ask a question" required icon={QuestionIcon} maxLength={500} placeholder="For example: what is in the box?" value={field.value} onChange={field.onChange} onBlur={field.onBlur} ref={field.ref} error={err("question")} />
          )} />
          {problem && <p role="alert" className="text-sm font-semibold text-error">{problem}</p>}
          <FormActions note="The shop answers here. Your short name is shown.">
            <SubmitButton status={status} labels={{ idle: "Send question", loading: "Sending", success: "Sent" }} icon={<PaperPlaneTilt size="1.15rem" weight="bold" />} />
          </FormActions>
        </form>
      )}
    </section>
  );
}
