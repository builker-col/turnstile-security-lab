"use server";

import { headers } from "next/headers";
import { redirect } from "next/navigation";

export type VerifyTurnstileState = { error: string } | null;

const MAX_NAME_LEN = 120;

export async function verifyTurnstile(
  _prevState: VerifyTurnstileState,
  formData: FormData,
): Promise<VerifyTurnstileState> {
  const secret = process.env.TURNSTILE_SECRET_KEY;
  if (!secret) {
    return {
      error:
        "Falta TURNSTILE_SECRET_KEY en el servidor. Añádela en .env.local.",
    };
  }

  const name = String(formData.get("name") ?? "").trim();
  const token = String(formData.get("cf-turnstile-response") ?? "").trim();

  if (!name) {
    return { error: "Escribe tu nombre." };
  }
  if (name.length > MAX_NAME_LEN) {
    return { error: `El nombre no puede superar ${MAX_NAME_LEN} caracteres.` };
  }
  if (!token) {
    return {
      error: "Completa la verificación de Turnstile antes de enviar.",
    };
  }

  const h = await headers();
  const forwarded = h.get("x-forwarded-for");
  const realIp = h.get("x-real-ip");
  const remoteip = forwarded?.split(",")[0]?.trim() || realIp || undefined;

  const body = new URLSearchParams();
  body.set("secret", secret);
  body.set("response", token);
  if (remoteip) {
    body.set("remoteip", remoteip);
  }

  const verifyRes = await fetch(
    "https://challenges.cloudflare.com/turnstile/v0/siteverify",
    {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body,
    },
  );

  let payload: { success?: boolean; "error-codes"?: string[] };
  try {
    payload = (await verifyRes.json()) as {
      success?: boolean;
      "error-codes"?: string[];
    };
  } catch {
    return { error: "Respuesta inválida del servicio de verificación." };
  }

  if (!payload.success) {
    const codes =
      payload["error-codes"]?.join(", ") ?? "sin código de error";
    return {
      error: `No se pudo verificar que no eres un bot (${codes}). Inténtalo de nuevo.`,
    };
  }

  redirect(`/exito?name=${encodeURIComponent(name)}`);
}
