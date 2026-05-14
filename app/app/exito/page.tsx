import Link from "next/link";
import { redirect } from "next/navigation";

type PageProps = {
  searchParams: Promise<{ name?: string | string[] }>;
};

function decodeNameParam(raw: string): string {
  try {
    return decodeURIComponent(raw).trim();
  } catch {
    return "";
  }
}

export default async function ExitoPage({ searchParams }: PageProps) {
  const sp = await searchParams;
  const raw = sp.name;
  const nameParam = Array.isArray(raw) ? raw[0] : raw;

  if (typeof nameParam !== "string" || !nameParam.trim()) {
    redirect("/");
  }

  const name = decodeNameParam(nameParam);
  if (!name) {
    redirect("/");
  }

  return (
    <div className="flex min-h-full flex-1 flex-col items-center justify-center px-4 py-16">
      <div className="w-full max-w-md rounded-2xl border border-zinc-200/90 bg-white/90 p-8 shadow-sm backdrop-blur-sm dark:border-zinc-800 dark:bg-zinc-950/90">
        <p className="text-lg font-medium leading-relaxed text-zinc-900 dark:text-zinc-50">
          Hola {name}, no eres un bot.
        </p>
        <p className="mt-2 text-sm text-zinc-600 dark:text-zinc-400">
          La respuesta de Turnstile se validó en el servidor.
        </p>
        <Link
          href="/"
          className="mt-8 inline-flex text-sm font-medium text-zinc-700 underline decoration-zinc-300 underline-offset-4 transition hover:text-zinc-900 dark:text-zinc-300 dark:decoration-zinc-600 dark:hover:text-zinc-100"
        >
          Volver al formulario
        </Link>
      </div>
    </div>
  );
}
