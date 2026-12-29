import { useState, type ReactNode } from 'react';
import { PAGE_SIZE, type BaseItems, type ClassChoice } from '@/api/basePage';
import { useBasePage } from '@/hooks/useBasePage';

interface Option {
  id: number;
  name: string;
  grade?: number;
}

function label(item: Option) {
  return [item.name, item.grade && item.grade + ' 年级', '#' + item.id].filter(Boolean).join(' · ');
}

function Options<T extends 'majors' | 'classes'>({ type, title, children }: {
  type: T;
  title: string;
  children: (options: BaseItems<T>) => ReactNode;
}) {
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const { data, isLoading, error, refetch } = useBasePage(type, page, search);
  const total = data?.total ?? 0;
  const pages = Math.ceil(total / PAGE_SIZE);

  return <div className="space-y-2 text-sm">
    <input className="form-input-glass rounded-xl w-full" type="search" aria-label={'筛选' + title}
      placeholder={type === 'classes' ? '按班级或专业筛选' : '按专业名称筛选'}
      value={search} onKeyDown={event => { if (event.key === 'Enter') event.preventDefault(); }}
      onChange={event => { setSearch(event.target.value); setPage(1); }} />
    {error ? <p role="alert">读取失败。 <button type="button" className="underline" onClick={() => refetch()}>重试</button></p>
      : isLoading ? <p role="status">读取中…</p>
      : !total && <p>{search ? '未找到匹配项。' : '暂无可用选项。'}</p>}
    {children(data?.items ?? [])}
    {(page > 1 || pages > 1) && <div className="flex items-center gap-3 text-xs">
      <button type="button" className="underline disabled:opacity-40" disabled={page === 1}
        onClick={() => setPage(page - 1)}>上一页</button>
      <span>{isLoading ? '读取中…' : `第 ${page} 页 · 共 ${total} 项`}</span>
      <button type="button" className="underline disabled:opacity-40" disabled={page >= pages}
        onClick={() => setPage(page + 1)}>下一页</button>
    </div>}
  </div>;
}

// 正在编辑的关联可能不在搜索结果或第一页中，始终保留已选值。
export function RelationPicker({ type, initial }: { type: 'classes' | 'majors'; initial?: Option }) {
  const [selected, setSelected] = useState(initial);
  const title = type === 'classes' ? '所属班级' : '所属专业';
  return <fieldset className="min-w-0 text-sm">
    <legend className="mb-1">{title}</legend>
    <Options type={type} title={title}>{items =>
      <select className="form-input-glass rounded-xl w-full" id="edit-relation" name="relation" required
        aria-label={title} value={selected?.id ?? ''}
        onChange={event => setSelected(items.find(item => item.id === Number(event.target.value)))}>
        <option value="">请选择</option>
        {selected && !items.some(item => item.id === selected.id) &&
          <option value={selected.id}>{label(selected)}</option>}
        {items.map(item => <option key={item.id} value={item.id}>{label(item)}</option>)}
      </select>}
    </Options>
  </fieldset>;
}

export function CourseClassPicker({ selected, onChange }: {
  selected: ClassChoice[];
  onChange: (classes: ClassChoice[]) => void;
}) {
  const remove = (id: number) => onChange(selected.filter(c => c.id !== id));
  return <>
    <div className="flex flex-wrap gap-1 mb-2 max-h-24 overflow-auto">
      {selected.map(c => <span key={c.id}>
        <input type="hidden" name="class_ids" value={c.id} />
        <button className="rounded-lg bg-amber-500/10 px-2 py-1 text-xs" type="button"
          aria-label={'移除' + label(c)} onClick={() => remove(c.id)}>{label(c)} ×</button>
      </span>)}
    </div>
    <Options type="classes" title="关联班级">{items =>
      !!items.length && <div className="max-h-40 overflow-y-auto rounded-xl border border-slate-400/30 p-2">
        {items.map(c => <label key={c.id} className="flex gap-2 items-center p-1 cursor-pointer">
          <input type="checkbox" checked={selected.some(item => item.id === c.id)}
            onChange={event => event.target.checked ? onChange([...selected, c]) : remove(c.id)} />
          {[label(c), c.major_name, (c.student_count ?? 0) + ' 人'].filter(Boolean).join(' · ')}
        </label>)}
      </div>}
    </Options>
  </>;
}
