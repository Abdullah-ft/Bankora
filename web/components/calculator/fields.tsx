import { useId, type ReactNode } from "react";
import { cn } from "@/lib/utils";

/** One question of a form: a dotted line below it, as on a receipt */
export const PART = "border-b-2 border-dotted py-5";

const BOX =
  "h-11 w-full min-w-0 rounded-lg border border-input bg-card px-3 text-base transition-colors focus-line hover:border-ring focus-visible:border-ring disabled:cursor-not-allowed disabled:opacity-50";

type FieldProps = { label: string; hint?: string; className?: string };

function Field({ label, hint, className, children }: FieldProps & { children: (id: string, hintId?: string) => ReactNode }) {
  const id = useId();
  const hintId = hint ? `${id}-hint` : undefined;
  return (
    <div className={cn("flex min-w-0 flex-col gap-1.5", className)}>
      <label htmlFor={id} className="text-sm font-medium">{label}</label>
      {children(id, hintId)}
      {hint && <p id={hintId} className="text-sm text-muted-foreground">{hint}</p>}
    </div>
  );
}

export type Choice = { value: string; name: string; disabled?: boolean };
type SelectProps = FieldProps & { value: string; choices: Choice[]; empty: string; disabled?: boolean; onChange: (value: string) => void };

/** The list of the browser itself: on a phone it opens as the phone's own list. "empty" is shown until something is chosen. */
export function SelectField({ value, choices, empty, disabled, onChange, ...field }: SelectProps) {
  return (
    <Field {...field}>
      {(id, hintId) => (
        <select id={id} aria-describedby={hintId} className={BOX} value={value} disabled={disabled} onChange={(event) => onChange(event.target.value)}>
          <option value="" disabled>{empty}</option>
          {choices.map((choice) => (
            <option key={choice.value} value={choice.value} disabled={choice.disabled}>{choice.name}</option>
          ))}
        </select>
      )}
    </Field>
  );
}

/** A number as text, so that "60,000" can be typed. The API reads it and says what is wrong with it. */
export function NumberField({ value, onChange, decimal = false, ...field }: FieldProps & { value: string; decimal?: boolean; onChange: (value: string) => void }) {
  return (
    <Field {...field}>
      {(id, hintId) => (
        <input
          id={id}
          aria-describedby={hintId}
          className={cn(BOX, "figure placeholder:text-muted-foreground")}
          inputMode={decimal ? "decimal" : "numeric"}
          autoComplete="off"
          maxLength={20}
          placeholder="0"
          value={value}
          onChange={(event) => onChange(event.target.value)}
        />
      )}
    </Field>
  );
}

/** A question with a few answers, all in view */
export function ChoiceField({ label, value, choices, onChange, children }: { label: string; value: string; choices: Choice[]; onChange: (value: string) => void; children?: ReactNode }) {
  const name = useId();
  return (
    <fieldset className="min-w-0">
      <legend className="mb-2 text-sm font-medium">{label}</legend>
      <div className="flex flex-wrap gap-2">
        {choices.map((choice) => (
          <label
            key={choice.value}
            className="relative flex min-h-11 min-w-12 cursor-pointer items-center justify-center rounded-lg border border-input bg-card px-4 text-base tabular-nums transition-colors hover:border-ring hover:bg-accent has-checked:border-primary has-checked:bg-secondary has-checked:font-medium has-checked:text-secondary-foreground has-focus-visible:ring-3 has-focus-visible:ring-ring/60"
          >
            <input type="radio" className="sr-only" name={name} value={choice.value} checked={value === choice.value} onChange={() => onChange(choice.value)} />
            {choice.name}
          </label>
        ))}
      </div>
      {children}
    </fieldset>
  );
}

export function CheckField({ label, checked, onChange }: { label: string; checked: boolean; onChange: (checked: boolean) => void }) {
  return (
    <label className="flex min-h-11 items-center gap-3 font-medium">
      <input type="checkbox" className="size-5 shrink-0 accent-primary" checked={checked} onChange={(event) => onChange(event.target.checked)} />
      {label}
    </label>
  );
}
