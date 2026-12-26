"use client";

import { useEffect, useRef, useState } from "react";
import { askApi } from "./api";
import type { AccountChoice, Bank, Failure, Language, UseSent } from "./types";

/** The banks, accounts and cards to choose from */
export function useBanks() {
  const [banks, setBanks] = useState<Bank[] | null>(null);
  const [offline, setOffline] = useState<Failure | null>(null);

  async function load() {
    const got = await askApi<{ banks: Bank[] }>("/api/calculator/options");
    if ("error" in got) return setOffline(got);
    setOffline(null);
    setBanks(got.banks);
  }

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- the state is set after the answer of the server
    void load();
  }, []);

  return { banks, offline, load };
}

/** The result of one address of the API. All numbers come from there. Nothing is calculated in the browser. */
export function useResult<Sent extends object, Result extends object>(path: string, language: Language) {
  const [result, setResult] = useState<Result | Failure | null>(null);
  const [loading, setLoading] = useState(false);
  const last = useRef<{ sent: Sent; language: Language } | null>(null);
  const turn = useRef(0); // only the answer to the latest request counts

  async function ask(sent: Sent) {
    const mine = ++turn.current;
    last.current = { sent, language };
    setLoading(true);
    const got = await askApi<Result>(path, { ...sent, language });
    if (mine !== turn.current) return;
    setResult(got);
    setLoading(false);
  }

  /** The inputs have changed, so the total on the page is no longer theirs */
  function clear() {
    turn.current++;
    last.current = null;
    setResult(null);
    setLoading(false);
  }

  function send(sent: Sent) {
    clear();
    void ask(sent);
  }

  // The texts of the result come from the API, so another language means asking again
  useEffect(() => {
    if (last.current && last.current.language !== language) void ask(last.current.sent);
  });

  return { result, loading, send, clear };
}

/** The average balances from which a cost of these accounts changes. Empty: the page does not ask for the balance. */
export function useBalanceLimits(choices: AccountChoice[], use: Pick<UseSent, "sms" | "new_card" | "cheque_books">) {
  const [limits, setLimits] = useState<number[]>([]);
  const wanted = choices.length ? JSON.stringify({ choices, ...use, leaves: "25" }) : null;

  useEffect(() => {
    let current = true;
    void (async () => {
      const got = wanted ? await askApi<{ limits: number[] }>("/api/calculator/balance", JSON.parse(wanted)) : { limits: [] };
      if (current) setLimits("error" in got ? [] : got.limits);
    })();
    return () => {
      current = false;
    };
  }, [wanted]);

  return limits;
}
