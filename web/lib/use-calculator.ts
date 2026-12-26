"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { askApi } from "./api";
import type { AbroadRates, AccountChoice, Bank, DollarRate, Failure, Language, UseSent } from "./types";

/** What a calculator needs before the visitor has filled in anything */
function useStart<Start extends object>(path: string) {
  const [start, setStart] = useState<Start | null>(null);
  const [offline, setOffline] = useState<Failure | null>(null);

  const load = useCallback(async () => {
    const got = await askApi<Start>(path);
    if ("error" in got) return setOffline(got);
    setOffline(null);
    setStart(got);
  }, [path]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- the state is set after the answer of the server
    void load();
  }, [load]);

  return { start, offline, load };
}

/** The banks, accounts and cards to choose from */
export function useBanks() {
  const { start, ...rest } = useStart<{ banks: Bank[] }>("/api/calculator/options");
  return { banks: start?.banks ?? null, ...rest };
}

/** The fee of each bank for a card payment abroad, and the provinces */
export function useAbroadRates() {
  const { start, ...rest } = useStart<AbroadRates>("/api/calculator/abroad");
  return { rates: start, ...rest };
}

const RATE_SECONDS = 8;

/** The proposal for the exchange rate, asked for when it is needed. "failed": there is none, and none is made up. */
export function useDollarRate(needed: boolean) {
  const [got, setGot] = useState<DollarRate | "failed" | null>(null);
  useEffect(() => {
    if (!needed || got) return;
    let current = true;
    void askApi<DollarRate>("/api/calculator/abroad/rate", undefined, RATE_SECONDS).then((answer) => {
      if (current) setGot("error" in answer || !answer.rate ? "failed" : answer);
    });
    return () => {
      current = false;
    };
  }, [needed, got]);
  return got;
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

const CHECK_SECONDS = 20;

/** Asks from which average balances a cost of these accounts changes. No limits: the page does not ask for the balance.
    Until "ready" nothing may be calculated: the page does not know yet if it must ask, and must not count the lowest balance by itself. */
export function useBalanceLimits(choices: AccountChoice[], use: Pick<UseSent, "sms" | "new_card" | "cheque_books">) {
  const [answer, setAnswer] = useState<{ to: string | null; limits: number[]; failure: Failure | null }>({ to: null, limits: [], failure: null });
  const [tries, setTries] = useState(0);
  const wanted = choices.length ? JSON.stringify({ choices, ...use, leaves: "25" }) : null;

  useEffect(() => {
    if (!wanted) return;
    let current = true;
    void (async () => {
      const got = await askApi<{ limits: number[] }>("/api/calculator/balance", JSON.parse(wanted), CHECK_SECONDS);
      if (current) setAnswer("error" in got ? { to: wanted, limits: [], failure: got } : { to: wanted, limits: got.limits, failure: null });
    })();
    return () => {
      current = false;
    };
  }, [wanted, tries]);

  const answered = answer.to === wanted;
  return {
    limits: wanted ? answer.limits : [], // while a new check runs, the question of the last one stays in its place
    ready: !wanted || (answered && !answer.failure),
    checking: wanted !== null && !answered,
    failure: wanted && answered ? answer.failure : null,
    tryAgain: () => {
      setAnswer({ to: null, limits: [], failure: null });
      setTries((n) => n + 1);
    },
  };
}
