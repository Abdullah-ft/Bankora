import { text } from "@/lib/text";
import type { AccountType, Bank, Language } from "@/lib/types";
import { ChoiceField, SelectField } from "./fields";

const NONE = "none"; // no third account
export const NO_PICKS = [{ account: "", card: "" }, { account: "", card: "" }, { account: NONE, card: "" }];
export type Pick = (typeof NO_PICKS)[number];
export const chosen = (picks: Pick[]) => picks.filter((pick) => pick.account && pick.account !== NONE);

type Props = { banks: Bank[] | null; type: AccountType; picks: Pick[]; language: Language; onChange: (type: AccountType, picks: Pick[]) => void };

/** Two or three accounts of one type. Each begins with its lowest-priced plastic card, which the API names. */
export function CompareAccounts({ banks, type, picks, language, onChange }: Props) {
  const accounts = (banks ?? []).flatMap((bank) => bank.accounts).filter((account) => account.compare && account.type === type);
  const set = (n: number, pick: Pick) => onChange(type, picks.map((old, i) => (i === n ? pick : old)));
  return (
    <div className="flex flex-col gap-6">
      <ChoiceField
        label={text("accountType", language)}
        value={type}
        choices={(["current", "saving", "asaan"] as const).map((one) => ({ value: one, name: text(one, language) }))}
        onChange={(next) => onChange(next as AccountType, NO_PICKS)}
      />
      {picks.map((pick, n) => {
        const account = accounts.find((one) => one.id === pick.account);
        const choices = accounts.map((one) => ({
          value: one.id,
          name: `${one.name} (${text(one.islamic ? "islamicSmall" : "conventionalSmall", language)})`,
          disabled: picks.some((other, i) => i !== n && other.account === one.id),
        }));
        return (
          <div key={n} className="grid gap-x-6 gap-y-3 sm:grid-cols-2">
            <SelectField
              label={`${text("account", language)} ${n + 1}${n === 2 ? ` (${text("optional", language)})` : ""}`}
              empty={text(banks ? "chooseAccount" : "loadingList", language)}
              disabled={!banks}
              value={pick.account}
              choices={n === 2 ? [{ value: NONE, name: text("noThird", language) }, ...choices] : choices}
              hint={account && text(account.islamic ? "islamic" : "conventional", language)}
              onChange={(id) => set(n, { account: id, card: accounts.find((one) => one.id === id)?.card ?? "" })}
            />
            {account && (
              <SelectField
                label={`${text("cardFor", language)} ${n + 1}`}
                empty={text("chooseCard", language)}
                value={pick.card}
                choices={account.cards.map((card) => ({ value: card, name: card }))}
                hint={pick.card === account.card ? text("lowestCard", language) : undefined}
                onChange={(card) => set(n, { ...pick, card })}
              />
            )}
          </div>
        );
      })}
    </div>
  );
}
