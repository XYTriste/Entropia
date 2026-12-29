export default function EngineNotes({ notes }: { notes: string[] | null }) {
  return (
    <section className="space-y-2 text-sm break-words">
      <p className="font-medium text-amber-700 dark:text-amber-300">
        未校验 · 暂停应用和回滚
      </p>
      <p>引擎提示仅供排查，仍需独立核对班级、考场和监考安排。</p>
      {notes === null ? <p>无法读取该版本的引擎提示。</p> : notes.length ? (
        <details open>
          <summary className="cursor-pointer">引擎提示（{notes.length} 条）</summary>
          <ul className="list-disc pl-5 mt-2 space-y-1 max-h-56 overflow-auto">
            {notes.map((note, index) => <li key={index}>{note}</li>)}
          </ul>
        </details>
      ) : <p>引擎没有返回提示。</p>}
    </section>
  );
}
