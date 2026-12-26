import { ChevronDown } from "lucide-react";
import { text } from "@/lib/text";
import type { Language } from "@/lib/types";
import { balanceChoices, reached, type Usage } from "@/lib/usage";
import { CheckField, ChoiceField, NumberField, PART } from "./fields";

type Props = { usage: Usage; limits: number[]; counted: string | null; hasCard: boolean; language: Language; onChange: (more: Partial<Usage>) => void };

/** How the account is used. The first questions are open, the others are under "More options" with their defaults. */
export function UsageQuestions({ usage, limits, counted, hasCard, language, onChange }: Props) {
  return (
    <div className="flex flex-col">
      {hasCard && (
        <div className={PART}>
          <ChoiceField
            label={text("atmQuestion", language)}
            value={usage.atm}
            choices={[{ value: "0", name: text("never", language) }, ...["2", "5", "10"].map((n) => ({ value: n, name: n })), { value: "other", name: text("other", language) }]}
            onChange={(atm) => onChange({ atm })}
          >
            {usage.atm === "other" && (
              <NumberField className="mt-3 max-w-48" label={text("timesAMonth", language)} value={usage.atm_other} onChange={(atm_other) => onChange({ atm_other })} />
            )}
          </ChoiceField>
        </div>
      )}

      <div className={PART}>
        <ChoiceField
          label={text("sendsQuestion", language)}
          value={usage.sends}
          choices={[{ value: "no", name: text("no", language) }, { value: "yes", name: text("yes", language) }]}
          onChange={(sends) => onChange({ sends })}
        >
          {usage.sends === "yes" && (
            <div className="mt-3 grid gap-4 sm:grid-cols-2">
              <NumberField label={text("transfer_amount", language)} value={usage.transfer_amount} onChange={(transfer_amount) => onChange({ transfer_amount })} />
              <NumberField label={text("transfers", language)} value={usage.transfers} onChange={(transfers) => onChange({ transfers })} />
            </div>
          )}
        </ChoiceField>
      </div>

      {limits.length > 0 && (
        <div className={PART}>
          <ChoiceField
            label={text("balance", language)}
            value={String(reached(usage, limits))}
            choices={balanceChoices(limits, language)}
            onChange={(balance) => onChange({ balance: Number(balance) })}
          />
        </div>
      )}

      <details className="group py-4">
        <summary className="focus-line flex min-h-11 cursor-pointer list-none items-center gap-2 font-medium transition-colors hover:text-primary [&::-webkit-details-marker]:hidden">
          {text("moreOptions", language)}
          <ChevronDown aria-hidden className="size-5 text-muted-foreground transition-transform group-open:rotate-180" />
        </summary>
        <div className="grid gap-x-6 gap-y-4 pt-3 pb-2 sm:grid-cols-2">
          <CheckField label={text("sms", language)} checked={usage.sms} onChange={(sms) => onChange({ sms })} />
          {hasCard && <CheckField label={text("newCard", language)} checked={usage.new_card} onChange={(new_card) => onChange({ new_card })} />}
          <NumberField className="sm:col-start-1" label={text("cheque_books", language)} value={usage.cheque_books} onChange={(cheque_books) => onChange({ cheque_books })} />
          <NumberField label={text("leaves", language)} value={usage.leaves} onChange={(leaves) => onChange({ leaves })} />
          <NumberField label={text("raast_transfers", language)} value={usage.raast_transfers} onChange={(raast_transfers) => onChange({ raast_transfers })} />
        </div>
      </details>

      {counted && <p className="pb-5 text-sm text-muted-foreground">{counted}</p>}
    </div>
  );
}
