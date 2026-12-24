import { Notice } from "@/components/chat/notice";
import { text } from "@/lib/text";
import type { Answer } from "@/lib/types";
import { SectionView } from "./section-view";

/** One answer: its sections in the order in which the API sends them. */
export function AnswerView({ answer }: { answer: Answer }) {
  const { language } = answer;
  return (
    <article className="flex flex-col gap-3 rounded-lg border bg-card p-3 text-card-foreground">
      {answer.expired && <Notice>{text("expired", language)}</Notice>}
      {answer.notice && <Notice>{answer.notice[language]}</Notice>}
      {answer.sections.map((section, n) => (
        <SectionView key={n} section={section} language={language} />
      ))}
    </article>
  );
}
