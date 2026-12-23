import Link from "next/link";
import Game from "@/components/Game";

export default function Home() {
  return (
    <main className="mx-auto max-w-7xl p-4">
      <header className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-2xl font-bold">🏎️ Гонки на папері (Racetrack)</h1>
          <p className="text-sm text-slate-600">Дискретна векторна фізика інерції · Supercover-Брезенгем · A* у просторі (x, y, vx, vy)</p>
        </div>
        <Link href="/source" className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-500">📄 Код курсової (C++ / Python)</Link>
      </header>
      <Game />
    </main>
  );
}
