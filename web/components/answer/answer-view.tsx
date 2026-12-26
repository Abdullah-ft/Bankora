import { Notice } from "@/components/chat/notice";
import { text } from "@/lib/text";
import type { Answer } from "@/lib/types";
import { SectionView } from "./section-view";

/** One answer, as a receipt: its sections in the order in which the API sends them. */
export function AnswerView({ answer }: { answer: Answer }) {
  const { language } = answer;
  return (
    <div className="paper-shadow min-w-0">
      <article
        lang={language === "ur" ? "ur-Latn" : "en"}
        className="paper print @container flex flex-col gap-6 px-4 py-8 sm:px-7"
      >
        {answer.expired && <Notice>{text("expired", language)}</Notice>}
        {answer.notice && <Notice>{answer.notice[language]}</Notice>}
        {answer.sections.map((section, n) => (
          <SectionView key={n} section={section} language={language} />
        ))}
      </article>
    </div>
  );
}
