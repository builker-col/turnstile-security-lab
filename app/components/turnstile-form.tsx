"use client";

import {
  verifyTurnstile,
  type VerifyTurnstileState,
} from "@/actions/verify-turnstile";
import { Turnstile, type TurnstileInstance } from "@marsidev/react-turnstile";
import { useActionState, useCallback, useRef, useState } from "react";
import { useFormStatus } from "react-dom";

function SubmitButton({ tokenReady }: { tokenReady: boolean }) {
  const { pending } = useFormStatus();

  return (
    <button
      type="submit"
      disabled={pending || !tokenReady}
      className="w-full rounded-lg bg-zinc-900 px-4 py-3 text-sm font-medium text-white transition enabled:hover:bg-zinc-800 enabled:active:scale-[0.99] disabled:cursor-not-allowed disabled:opacity-50 dark:bg-zinc-100 dark:text-zinc-900 dark:enabled:hover:bg-zinc-200"
    >
      {pending ? "Enviando…" : "Enviar"}
    </button>
  );
}

export function TurnstileForm() {
  const [state, formAction] = useActionState<
    VerifyTurnstileState,
    FormData
  >(verifyTurnstile, null);
  const [token, setToken] = useState("");
  const turnstileRef = useRef<TurnstileInstance>(null);
  const siteKey = process.env.NEXT_PUBLIC_TURNSTILE_SITE_KEY ?? "";

  const onSuccess = useCallback((value: string) => {
    setToken(value);
  }, []);

  const clearWidget = useCallback(() => {
    setToken("");
    turnstileRef.current?.reset();
  }, []);

  const onExpire = useCallback(() => {
    clearWidget();
  }, [clearWidget]);

  const onError = useCallback(() => {
    clearWidget();
  }, [clearWidget]);

  if (!siteKey) {
    return (
      <p
        className="text-sm text-red-600 dark:text-red-400"
        role="alert"
      >
        Configura NEXT_PUBLIC_TURNSTILE_SITE_KEY en .env.local (Dashboard
        Cloudflare Turnstile).
      </p>
    );
  }

  return (
    <form action={formAction} className="flex flex-col gap-6">
      <div className="flex flex-col gap-2">
        <label
          htmlFor="name"
          className="text-sm font-medium text-zinc-700 dark:text-zinc-300"
        >
          Nombre
        </label>
        <input
          id="name"
          name="name"
          type="text"
          autoComplete="name"
          required
          maxLength={120}
          className="rounded-lg border border-zinc-200 bg-white px-3 py-2.5 text-zinc-900 shadow-sm outline-none transition placeholder:text-zinc-400 focus:border-zinc-400 focus:ring-2 focus:ring-zinc-400/30 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100 dark:placeholder:text-zinc-500 dark:focus:border-zinc-500 dark:focus:ring-zinc-500/30"
          placeholder="Tu nombre"
        />
      </div>

      <input type="hidden" name="cf-turnstile-response" value={token} />

      <div className="flex flex-col items-center gap-2">
        <Turnstile
          ref={turnstileRef}
          siteKey={siteKey}
          onSuccess={onSuccess}
          onExpire={onExpire}
          onError={onError}
          options={{
            language: "es",
            theme: "auto",
            size: "normal",
          }}
        />
        {!token ? (
          <p className="text-center text-xs text-zinc-500 dark:text-zinc-400">
            Completa la verificación para habilitar Enviar.
          </p>
        ) : null}
      </div>

      {state?.error ? (
        <p className="text-sm text-red-600 dark:text-red-400" role="alert">
          {state.error}
        </p>
      ) : null}

      <SubmitButton tokenReady={Boolean(token)} />
    </form>
  );
}
