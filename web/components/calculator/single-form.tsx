import { text } from "@/lib/text";
import type { Bank, Language } from "@/lib/types";
import { SelectField } from "./fields";

export const NO_CARD = "none";
export const NOTHING = { bank: "", account: "", card: "" };
export type Single = typeof NOTHING;

type Props = { banks: Bank[] | null; single: Single; language: Language; onChange: (single: Single) => void };

/** Which bank, account and card. No card is chosen for the visitor: "No debit card" is a choice of its own. */
export function SingleAccount({ banks, single, language, onChange }: Props) {
  const accounts = banks?.find((bank) => bank.bank === single.bank)?.accounts ?? [];
  const account = accounts.find((one) => one.id === single.account);
  return (
    <div className="grid gap-x-6 gap-y-5 sm:grid-cols-2">
      <SelectField
        label={text("bank", language)}
        empty={text(banks ? "chooseBank" : "loadingList", language)}
        disabled={!banks}
        value={single.bank}
        choices={(banks ?? []).map((bank) => ({ value: bank.bank, name: bank.name }))}
        onChange={(bank) => onChange({ bank, account: "", card: "" })}
      />
      <SelectField
        label={text("account", language)}
        empty={text("chooseAccount", language)}
        disabled={!accounts.length}
        value={single.account}
        choices={accounts.map((one) => ({ value: one.id, name: one.name }))}
        hint={account?.partly ? text("partly", language) : undefined}
        onChange={(id) => onChange({ ...single, account: id, card: "" })}
      />
      <SelectField
        label={text("debitCard", language)}
        empty={text("chooseCard", language)}
        disabled={!account}
        value={single.card}
        choices={[{ value: NO_CARD, name: text("noCard", language) }, ...(account?.cards ?? []).map((card) => ({ value: card, name: card }))]}
        onChange={(card) => onChange({ ...single, card })}
      />
    </div>
  );
}
