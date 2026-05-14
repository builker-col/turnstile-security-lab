import { TurnstileForm } from "@/components/turnstile-form";

export default function Home() {
  return (
    <div className="flex min-h-full flex-1 flex-col items-center justify-center px-4 py-16">
      <div className="w-full max-w-md rounded-2xl border border-zinc-200/90 bg-white/90 p-8 shadow-sm backdrop-blur-sm dark:border-zinc-800 dark:bg-zinc-950/90">
        <h1 className="mb-1 text-xl font-semibold tracking-tight text-zinc-900 dark:text-zinc-50">
          Verificación Turnstile
        </h1>
        <p className="mb-8 text-sm leading-relaxed text-zinc-600 dark:text-zinc-400">
          Laboratorio de seguridad: introduce tu nombre, completa el desafío y
          envía el formulario.
        </p>
        <TurnstileForm />
      </div>
    </div>
  );
}
