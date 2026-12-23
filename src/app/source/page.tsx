import fs from "node:fs";
import path from "node:path";
import Link from "next/link";

export const dynamic = "force-dynamic";

function walk(dir: string, base: string): string[] {
  if (!fs.existsSync(dir)) return [];
  return fs.readdirSync(dir, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name)).flatMap((e) =>
    e.isDirectory() ? walk(path.join(dir, e.name), base) : [path.relative(base, path.join(dir, e.name))]);
}

export default async function SourcePage({ searchParams }: { searchParams: Promise<{ f?: string }> }) {
  const root = path.join(process.cwd(), "coursework");
  const files = walk(root, root);
  const { f } = await searchParams;
  const sel = files.includes(f ?? "") ? f! : files.find((x) => x.endsWith("README.md")) ?? files[0];
  const content = sel ? fs.readFileSync(path.join(root, sel), "utf8") : "coursework/ не знайдено";
  return (
    <main className="mx-auto max-w-7xl p-4">
      <div className="mb-3 flex items-center justify-between">
        <h1 className="text-xl font-bold">Вихідний код курсової роботи</h1>
        <Link href="/" className="text-sm text-indigo-600 hover:underline">← До гри</Link>
      </div>
      <div className="grid gap-4 md:grid-cols-[260px_1fr]">
        <nav className="rounded-xl bg-white p-2 text-sm shadow-sm">
          {files.map((x) => (
            <Link key={x} href={`/source?f=${encodeURIComponent(x)}`}
              className={`block truncate rounded px-2 py-1 font-mono text-xs ${x === sel ? "bg-indigo-600 text-white" : "hover:bg-slate-100"}`}>{x}</Link>))}
        </nav>
        <div className="overflow-hidden rounded-xl bg-slate-900 shadow-sm">
          <div className="border-b border-slate-700 px-4 py-2 font-mono text-xs text-slate-300">{sel} · {content.split("\n").length} рядків</div>
          <pre className="max-h-[80vh] overflow-auto p-4 text-xs leading-5 text-slate-100"><code>{content}</code></pre>
        </div>
      </div>
    </main>
  );
}
