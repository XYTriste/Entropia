import { useState } from 'react';
import type { Class, Course, TimeSlot } from '@/types';
import { templateOptions, weekdays } from './courseForm';

interface Props {
  course?: Course;
  classes: Class[];
  slots: TimeSlot[];
  classesStatus: 'pending' | 'success' | 'error';
  slotsStatus: 'pending' | 'success' | 'error';
}

const field = 'block w-full mt-1 rounded-xl px-3 py-2 bg-white/80 dark:bg-[#21262D] border border-slate-400/30';
const caption = 'block text-sm font-medium text-[#525D6B] dark:text-[#C9D1D9]';

export default function CourseFields({ course, classes, slots, classesStatus, slotsStatus }: Props) {
  const [type, setType] = useState(course?.course_type ?? 'major');
  const [ab, setAb] = useState(course?.needs_ab ?? false);
  const [day, setDay] = useState(course?.dept_assigned_date ?? 0);
  const [slotId, setSlotId] = useState(String(course?.dept_assigned_time_slot_id ?? ''));
  const [search, setSearch] = useState('');
  const [selected, setSelected] = useState<number[]>([]);
  const templates = templateOptions(slots, day, ab);
  const previous = course?.course_type === 'public' && course.dept_assigned_date === day &&
    !!day && course.needs_ab === ab && !!course.dept_assigned_time_slot_id &&
    !templates.some(t => t.id === course.dept_assigned_time_slot_id);
  const value = previous && slotId === String(course.dept_assigned_time_slot_id)
    ? 'unchanged' : slotId;
  const query = search.trim().toLowerCase();

  return <>
    <label className={caption}>课程名称
      <input id="edit-course-name" name="name" className={field} defaultValue={course?.name} required maxLength={100} />
    </label>
    <div className="grid grid-cols-2 gap-3">
      <label className={caption}>课程类型
        <select id="edit-course-type" className={field} name="course_type" value={type}
          onChange={event => setType(event.target.value === 'public' ? 'public' : 'major')}>
          <option value="major" disabled={course?.course_type === 'public'}>专业课</option>
          <option value="public">公共课</option>
        </select>
      </label>
      <label className={caption}>AB卷
        <select id="edit-course-ab" name="needs_ab" className={field} value={ab ? 'yes' : 'no'}
          onChange={event => { setAb(event.target.value === 'yes'); setSlotId(''); }}>
          <option value="no">否</option>
          <option value="yes">是</option>
        </select>
      </label>
    </div>
    {type === 'public' && <>
      <div className="grid grid-cols-[1fr_2fr] gap-3">
        <label className={caption}>公共课指定星期
          <select name="day" className={field} value={day || ''} required
            onChange={event => { setDay(Number(event.target.value)); setSlotId(''); }}>
            <option value="">请选择</option>
            {weekdays.map((label, i) => <option key={label} value={i + 1}>{label}</option>)}
          </select>
        </label>
        <label className={caption}>公共课指定时段
          <select name="slot" required className={field} value={value}
            onChange={event => setSlotId(event.target.value)}>
            <option value="">{day ? '请选择周模板' : '请先选择星期'}</option>
            {previous && <option value="unchanged">保留原时段 #{course.dept_assigned_time_slot_id}</option>}
            {templates.map(t => <option key={t.id} value={t.id}>{t.code} · {t.startTime}–{t.endTime} · #{t.id}</option>)}
          </select>
        </label>
      </div>
      <div className="text-xs leading-5 text-slate-500 dark:text-slate-300">
        {slotsStatus === 'error' ? '时段读取失败，请关闭后重试。'
          : slotsStatus === 'pending' ? '正在读取时段模板…'
          : day && !templates.length ? '这一天没有可用的周模板，请联系管理员核对时段。'
          : '指定周模板后按考试批次首个匹配日期排考。'}
        {ab && 'AB 卷仅可从同日连续时段的 T1 或 T3 开始。'}
        {course?.course_type === 'public' && '现有接口无法清空指定时段，因此不能改为专业课。'}
      </div>
    </>}
    <fieldset className="min-w-0 text-sm">
      <legend className="font-medium mb-1">关联班级{!course && '（已选 ' + selected.length + ' 个）'}</legend>
      {course ? <div className="text-sm">
        <p className="max-h-28 overflow-y-auto">{course.linked_classes?.map(c =>
          (c.class_name || '#' + c.class_id) + '（' + c.grade + ' 年级）').join('、') || '暂无关联班级'}</p>
        <p className="mt-2 text-xs text-slate-500 dark:text-slate-300">当前接口不能一次替换班级关联，此处只读，保存将保留原关联。</p>
      </div> : classesStatus !== 'success' ?
        <p role="status">{classesStatus === 'error' ? '班级读取失败，请关闭后重试。' : '正在读取班级…'}</p> :
        !classes.length ? <p>请先在班级页新增班级。</p> : <>
          {classes.length > 5 && <input className={field} aria-label="筛选关联班级" placeholder="按班级或专业筛选"
            value={search} onChange={event => setSearch(event.target.value)} />}
          <div className="max-h-40 overflow-y-auto rounded-xl border border-slate-400/30 mt-2 p-2">
            {classes.map(c => {
              const label = [c.name, c.major_name, c.grade + ' 年级', c.student_count + ' 人'].filter(Boolean).join(' · ');
              return <label key={c.id} className={label.toLowerCase().includes(query) ? 'flex gap-2 items-center p-1 cursor-pointer' : 'hidden'}>
                <input type="checkbox" name="class_ids" value={c.id} checked={selected.includes(c.id)}
                  onChange={event => setSelected(event.target.checked ? [...selected, c.id] : selected.filter(id => id !== c.id))} />
                {label}
              </label>;
            })}
          </div>
          <p className="text-xs mt-2 text-slate-500 dark:text-slate-300">
            {ab ? 'AB 卷需至少两个班级。' : '至少选一个班级。'}保存后此处只能查看关联。
          </p>
        </>}
    </fieldset>
  </>;
}
