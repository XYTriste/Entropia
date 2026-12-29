import { useState, useMemo, useEffect } from 'react';
import {
  Users,
  Building2,
  BookOpen,
  GraduationCap,
  UserCircle,
  Award,
  Clock,
  Search,
  Plus,
  RefreshCw,
  ChevronLeft,
  ChevronRight,
  ChevronDown,
  Pencil,
  Trash2,
  Eye,
  X,
} from 'lucide-react';
import type { BaseDataType } from '@/types';
import {
  useTeachers,
  useCreateTeacher,
  useUpdateTeacher,
  useDeleteTeacher,
} from '@/hooks/useTeachers';
import {
  useClassrooms,
  useCreateClassroom,
  useUpdateClassroom,
  useDeleteClassroom,
} from '@/hooks/useClassrooms';
import {
  useCourses,
  useCreateCourse,
  useUpdateCourse,
  useDeleteCourse,
} from '@/hooks/useCourses';
import {
  useClasses,
  useCreateClass,
  useUpdateClass,
  useDeleteClass,
} from '@/hooks/useClasses';
import {
  useStudents,
  useCreateStudent,
  useUpdateStudent,
  useDeleteStudent,
} from '@/hooks/useStudents';
import { useMajors, useCreateMajor, useUpdateMajor, useDeleteMajor } from '@/hooks/useMajors';
import { useTimeSlots, usePeriodSelection } from '@/hooks/useTimeSlots';
import PeriodPicker from '@/components/PeriodPicker';
import CourseFields from '@/components/CourseFields';
import { courseRequest } from '@/components/courseForm';

import { getTeacherExams } from '@/api/teachers';
import { getClassSchedule } from '@/api/results';
import { fillTimeSlotTemplates } from '@/api/importExport';
import apiClient, { requestError } from '@/api/client';
import { useAccess } from '@/components/SessionGate';
import { useMutation, useQuery } from '@tanstack/react-query';
import { toast } from 'sonner';


// ── 教师详情表格（适配后端 API 返回的字段）─────────────────────
interface TeacherExamRow {
  date: string;
  time_slot: string;
  course_name: string;
  course_type?: string;
  exam_paper?: string;
  classroom_name?: string;
  classes_str?: string;
  student_count?: number;
}

function TeacherDetailContent({ teacherId, onClose }: { teacherId: number; onClose: () => void }) {
  const { data, isLoading: loading } = useQuery({
    queryKey: ['teacherExams', teacherId],
    queryFn: () => getTeacherExams(teacherId),
  });

  if (loading) {
    return (
      <div>
        <div className="flex items-center justify-between mb-5">
          <h3 className="font-display text-lg font-medium text-[#1F2328] dark:text-[#E6EDF3]">加载中...</h3>
          <button onClick={onClose} className="w-8 h-8 rounded-lg flex items-center justify-center hover:bg-[#F9FAFB] dark:bg-[#21262D]"><X size={16} className="text-[#8C959F]" /></button>
        </div>
        <div className="space-y-3 animate-pulse">
          {[1,2,3,4].map(i => <div key={i} className="h-16 bg-[#F3F4F6] dark:bg-[#30363D] rounded-xl" />)}
        </div>
      </div>
    );
  }

  if (!data) {
    return (
      <div>
        <div className="flex items-center justify-between mb-5">
          <h3 className="font-display text-lg font-medium text-[#1F2328] dark:text-[#E6EDF3]">加载失败</h3>
          <button onClick={onClose} className="w-8 h-8 rounded-lg flex items-center justify-center hover:bg-[#F9FAFB] dark:bg-[#21262D]"><X size={16} className="text-[#8C959F]" /></button>
        </div>
        <div className="text-sm text-[#8C959F]">无法获取监考信息</div>
      </div>
    );
  }

  const name = data.teacher_name;
  const patrols = new Map<string, TeacherExamRow>();
  for (const exam of data.patrol_exams) {
    const date = exam.exam_date || exam.date;
    const time_slot = ['T1', 'T2'].includes(exam.slot_code) ? '上午' : '下午';
    patrols.set(date + time_slot, { date, time_slot, course_name: '流动监考', classroom_name: '-' });
  }
  const total = data.fixed_count + patrols.size;

  // 将 fixed_exams 转换为表格行
  const fixedRows: TeacherExamRow[] = data.fixed_exams.map(exam => {
    // 将班级数组转换为字符串
    const classesStr = exam.assigned_classes && exam.assigned_classes.length > 0
      ? exam.assigned_classes.map(c => `${c.class_name}(${c.student_count}人)`).join('、')
      : '-';
    
    return {
      date: exam.exam_date || exam.date,
      time_slot: exam.time_slot,
      course_name: exam.course_name,
      course_type: exam.course_type,
      exam_paper: exam.exam_paper,
      classroom_name: exam.assigned_classroom || '-',
      classes_str: classesStr,
      student_count: exam.assigned_student_count || 0,
    };
  });

  const patrolRows = [...patrols.values()];

  return (
    <>
      <div className="flex items-center justify-between mb-5">
        <h3 className="font-display text-lg font-medium text-[#1F2328] dark:text-[#E6EDF3]">{name} 监考详情</h3>
        <button onClick={onClose} className="w-8 h-8 rounded-lg flex items-center justify-center hover:bg-[#F9FAFB] dark:bg-[#21262D]"><X size={16} className="text-[#8C959F] dark:text-[#8B949E]" /></button>
      </div>

      {/* 统计卡片 - 4列布局 */}
      <div className="grid grid-cols-4 gap-3 mb-5">
        <div className="glass-card rounded-xl p-3 text-center">
          <div className="text-xs text-[#8C959F] dark:text-[#8B949E]">姓名</div>
          <div className="font-display text-lg font-semibold text-[#1F2328] dark:text-[#E6EDF3] truncate">{name}</div>
        </div>
        <div className="glass-card rounded-xl p-3 text-center">
          <div className="text-xs text-[#8C959F] dark:text-[#8B949E]">固定监考</div>
          <div className="font-display text-lg font-semibold text-[#D4A373]">{data.fixed_count} 场</div>
        </div>
        <div className="glass-card rounded-xl p-3 text-center">
          <div className="text-xs text-[#8C959F] dark:text-[#8B949E]">流动监考</div>
          <div className="font-display text-lg font-semibold text-[#6395C3]">{patrols.size} 场</div>
        </div>
        <div className="glass-card rounded-xl p-3 text-center">
          <div className="text-xs text-[#8C959F] dark:text-[#8B949E]">总监考</div>
          <div className="font-display text-lg font-semibold text-[#1F2328] dark:text-[#E6EDF3]">{total} 场</div>
        </div>
      </div>

      {/* 固定监考表格 */}
      <div className="glass-card rounded-2xl p-4 mb-4">
        <h4 className="text-sm font-medium text-[#1F2328] dark:text-[#E6EDF3] mb-3">固定监考安排</h4>
        {fixedRows.length === 0 ? (
          <p className="text-sm text-[#C8CDD3] dark:text-[#484F58] py-4 text-center">暂无固定监考安排。</p>
        ) : (
          <table className="w-full text-xs">
            <thead>
              <tr className="bg-[#F9FAFB] dark:bg-[#21262D]/80">
                <th className="px-2 py-2 text-left font-medium text-[#8C959F] dark:text-[#8B949E]">日期</th>
                <th className="px-2 py-2 text-left font-medium text-[#8C959F] dark:text-[#8B949E]">时段</th>
                <th className="px-2 py-2 text-left font-medium text-[#8C959F] dark:text-[#8B949E]">课程</th>
                <th className="px-2 py-2 text-left font-medium text-[#8C959F] dark:text-[#8B949E]">类型</th>
                <th className="px-2 py-2 text-left font-medium text-[#8C959F] dark:text-[#8B949E]">监考教室</th>
                <th className="px-2 py-2 text-left font-medium text-[#8C959F] dark:text-[#8B949E]">涉考班级</th>
                <th className="px-2 py-2 text-left font-medium text-[#8C959F] dark:text-[#8B949E]">人数</th>
                <th className="px-2 py-2 text-left font-medium text-[#8C959F] dark:text-[#8B949E]">AB卷</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#F3F4F6]">
              {fixedRows.map((row, i) => (
                <tr key={i} className="data-table-row">
                  <td className="px-2 py-2 text-[#1F2328] dark:text-[#E6EDF3]">{row.date}</td>
                  <td className="px-2 py-2 text-[#8C959F] dark:text-[#8B949E]">{row.time_slot}</td>
                  <td className="px-2 py-2 text-[#1F2328] dark:text-[#E6EDF3] font-medium">{row.course_name}</td>
                  <td className="px-2 py-2">
                    <span className={`inline-flex px-1.5 py-0.5 rounded-full text-[10px] ${
                      row.course_type === '公共课' ? 'bg-[#6395C3]/10 text-[#6395C3]' : 'bg-[#D4A373]/10 text-[#D4A373]'
                    }`}>
                      {row.course_type}
                    </span>
                  </td>
                  <td className="px-2 py-2 text-[#1F2328] dark:text-[#E6EDF3]">{row.classroom_name}</td>
                  <td className="px-2 py-2 text-[#1F2328] dark:text-[#E6EDF3]">{row.classes_str}</td>
                  <td className="px-2 py-2 text-[#8C959F] dark:text-[#8B949E]">{row.student_count} 人</td>
                  <td className="px-2 py-2 text-[#8C959F] dark:text-[#8B949E]">{row.exam_paper || '-'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {/* 流动监考表格 */}
      <div className="glass-card rounded-2xl p-4">
        <h4 className="text-sm font-medium text-[#1F2328] dark:text-[#E6EDF3] mb-3">流动监考安排</h4>
        {patrolRows.length === 0 ? (
          <p className="text-sm text-[#C8CDD3] dark:text-[#484F58] py-4 text-center">暂无流动监考安排。</p>
        ) : (
          <table className="w-full text-xs">
            <thead>
              <tr className="bg-[#F9FAFB] dark:bg-[#21262D]/80">
                <th className="px-2 py-2 text-left font-medium text-[#8C959F] dark:text-[#8B949E]">日期</th>
                <th className="px-2 py-2 text-left font-medium text-[#8C959F] dark:text-[#8B949E]">时段</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#F3F4F6]">
              {patrolRows.map((row, i) => (
                <tr key={i} className="data-table-row">
                  <td className="px-2 py-2 text-[#1F2328] dark:text-[#E6EDF3]">{row.date}</td>
                  <td className="px-2 py-2 text-[#8C959F] dark:text-[#8B949E]">{row.time_slot}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </>
  );
}

// ── 常量 ────────────────────────────────────────────────────────
const navItems: { key: BaseDataType; label: string; icon: typeof Users }[] = [
  { key: 'teachers', label: '教师', icon: Users },
  { key: 'classrooms', label: '教室', icon: Building2 },
  { key: 'courses', label: '课程', icon: BookOpen },
  { key: 'classes', label: '班级', icon: GraduationCap },
  { key: 'students', label: '学生', icon: UserCircle },
  { key: 'majors', label: '专业', icon: Award },
  { key: 'time-slots', label: '时段', icon: Clock },
];

const ITEMS_PER_PAGE = 10;

// ── 数据类型映射（hook key → snake_case 参数名）────────────────
const searchKeyMap: Record<BaseDataType, string> = {
  teachers: 'teachers',
  classrooms: 'classrooms',
  courses: 'courses',
  classes: 'classes',
  students: 'students',
  majors: 'majors',
  'time-slots': 'time-slots',
};

// ── 全局状态：各 Tab 搜索词 & 页码（初始化为空，后端分页）────────
interface TabState {
  search: string;
  page: number;
  selected: number[];
}

const initTabState = (): TabState => ({ search: '', page: 1, selected: [] });

export default function BaseDataView() {
  const { isAdmin, canWrite } = useAccess();
  const [activeTab, setActiveTab] = useState<BaseDataType>('teachers');
  const [tabStates, setTabStates] = useState<Record<BaseDataType, TabState>>({
    teachers: initTabState(),
    classrooms: initTabState(),
    courses: initTabState(),
    classes: initTabState(),
    students: initTabState(),
    majors: initTabState(),
    'time-slots': initTabState(),
  });
  const [showEditDialog, setShowEditDialog] = useState(false);
  const [showDetailDialog, setShowDetailDialog] = useState(false);
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);
  const [editItem, setEditItem] = useState<Record<string, unknown> | null>(null);

  const current = tabStates[activeTab];
  // 搜索只筛选当前列表，编辑时关联的专业和班级仍需完整选项。
  const searchParams = (tab: BaseDataType) =>
    activeTab === tab && current.search ? { search: current.search, all: true } : { all: true };

  // ── 根据 activeTab 切换对应 hook ─────────────────────────────
  // teachers（获取全量数据，前端分页切片显示）
  const teachersQuery = useTeachers(searchParams('teachers'));
  const createTeacher = useCreateTeacher();
  const updateTeacher = useUpdateTeacher();
  const deleteTeacher = useDeleteTeacher();

  // classrooms（获取全量数据，前端分页切片显示）
  const classroomsQuery = useClassrooms(searchParams('classrooms'));
  const createClassroom = useCreateClassroom();
  const updateClassroom = useUpdateClassroom();
  const deleteClassroom = useDeleteClassroom();

  // courses（获取全量数据，前端分页切片显示）
  const coursesQuery = useCourses(searchParams('courses'));
  const createCourse = useCreateCourse();
  const updateCourse = useUpdateCourse();
  const deleteCourse = useDeleteCourse();

  // classes（获取全量数据，前端分页切片显示）
  const classesQuery = useClasses(searchParams('classes'));
  const createClass = useCreateClass();
  const updateClass = useUpdateClass();
  const deleteClass = useDeleteClass();

  // students（获取全量数据，前端分页切片显示）
  const studentsQuery = useStudents(searchParams('students'));
  const createStudent = useCreateStudent();
  const updateStudent = useUpdateStudent();
  const deleteStudent = useDeleteStudent();

  // majors（获取全量数据，前端分页切片显示）
  const majorsQuery = useMajors(searchParams('majors'));
  const createMajor = useCreateMajor();
  const updateMajor = useUpdateMajor();
  const deleteMajor = useDeleteMajor();

  // time-slots（不分页，无搜索）
  const calendar = usePeriodSelection();
  // 各批次都附带相同周模板。编辑课程仅读取模板，不替用户切换考试批次。
  const slotPeriod = calendar.period ?? (activeTab === 'courses' && showEditDialog ? calendar.periods[0] : undefined);
  const timeSlotsQuery = useTimeSlots(slotPeriod?.id, !calendar.isLoading && !calendar.error && (!calendar.periods.length || !!slotPeriod));
  const fillTemplates = useMutation({
    mutationFn: fillTimeSlotTemplates,
    onSuccess: message => {
      toast.success(message);
      timeSlotsQuery.refetch();
    },
    onError: error => toast.error(requestError(error, '无法补齐时段模板。')),
  });

  // ── 统一获取当前 Tab 的 query 结果 ───────────────────────────
  const currentQuery = (() => {
    switch (activeTab) {
      case 'teachers': return teachersQuery;
      case 'classrooms': return classroomsQuery;
      case 'courses': return coursesQuery;
      case 'classes': return classesQuery;
      case 'students': return studentsQuery;
      case 'majors': return majorsQuery;
      case 'time-slots': return timeSlotsQuery;
    }
  })();

  // ── 统一获取 CRUD mutation ───────────────────────────────────
  const currentMutations = (() => {
    switch (activeTab) {
      case 'teachers': return { create: createTeacher, update: updateTeacher, delete: deleteTeacher };
      case 'classrooms': return { create: createClassroom, update: updateClassroom, delete: deleteClassroom };
      case 'courses': return { create: createCourse, update: updateCourse, delete: deleteCourse };
      case 'classes': return { create: createClass, update: updateClass, delete: deleteClass };
      case 'students': return { create: createStudent, update: updateStudent, delete: deleteStudent };
      case 'majors': return { create: createMajor, update: updateMajor, delete: deleteMajor };
      case 'time-slots': return null;
    }
  })();

  const currentData: Record<string, unknown>[] = (currentQuery.data ?? []).map(item => ({ ...item }));
  const saving = currentMutations?.create.isPending || currentMutations?.update.isPending;
  const editingCourse = activeTab === 'courses' && editItem
    ? coursesQuery.data?.find(course => course.id === editItem.id) : undefined;

  // 前端分页切片（基于全量数据 currentData）
  const startIndex = (current.page - 1) * ITEMS_PER_PAGE;
  const endIndex = startIndex + ITEMS_PER_PAGE;
  const paginatedData = currentData.slice(startIndex, endIndex);

  const totalCount = currentData.length;

  const totalPages = Math.ceil(totalCount / ITEMS_PER_PAGE);
  const isLoading = currentQuery.isLoading;
  const isFetching = currentQuery.isFetching;
  const error = currentQuery.error;

  // ── 工具方法 ────────────────────────────────────────────────
  const setTabState = (patch: Partial<TabState>) => {
    setTabStates(prev => ({
      ...prev,
      [activeTab]: { ...prev[activeTab], ...patch },
    }));
  };

  const handleTabChange = (key: BaseDataType) => {
    setActiveTab(key);
  };

  const handleSelectAll = (checked: boolean) => {
    setTabState({ selected: checked ? paginatedData.map((item) => item.id as number) : [] });
  };

  const handleSelectRow = (id: number) => {
    setTabState({
      selected: current.selected.includes(id)
        ? current.selected.filter(r => r !== id)
        : [...current.selected, id],
    });
  };

  const handleDelete = () => {
    if (!isAdmin || !editItem?.id || !currentMutations) return;
    currentMutations.delete.mutate(editItem.id as number, {
      onSuccess: () => {
        setShowDeleteConfirm(false);
        setEditItem(null);
      },
    });
  };

  const saveChanges = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!canWrite || !currentMutations || saving) return;
    const id = Number(editItem?.id);
    const fields = new FormData(event.currentTarget);
    const field = (name: string) => String(fields.get(name) ?? '').trim();
    const name = field('name');
    if (!name) return toast.warning('请填写名称或姓名。');
    const callbacks = {
      onSuccess: () => {
        toast.success(id ? '修改已保存' : '新增成功');
        setShowEditDialog(false);
        setEditItem(null);
      },
      onError: (error: Error) => toast.error(requestError(error, '保存失败，请核对输入字段。'), { id: 'access-denied' }),
    };
    switch (activeTab) {
      case 'teachers': {
        const teacher_type = field('teacher_type') === 'part_time' ? 'part_time' as const : 'full_time' as const;
        const payload = { name, teacher_type, max_slots: Number(field('max_slots')) };
        if (id) updateTeacher.mutate({ id, payload }, callbacks);
        else createTeacher.mutate(payload, callbacks);
        break;
      }
      case 'classrooms': {
        const room_type = field('room_type') === 'lecture' ? 'lecture' as const : 'regular' as const;
        const payload = { name, capacity: Number(field('capacity')), building: field('building'),
          floor: Number(field('floor') || 1), room_type };
        if (id) updateClassroom.mutate({ id, payload }, callbacks);
        else createClassroom.mutate(payload, callbacks);
        break;
      }
      case 'courses': {
        if (editItem && !editingCourse) return toast.warning('该课程已变化，请刷新后重试。');
        try {
          const request = courseRequest(fields, classesQuery.data ?? [], timeSlotsQuery.data ?? [], editingCourse);
          if (request.mode === 'update') updateCourse.mutate({ id: request.id, payload: request.payload }, callbacks);
          else createCourse.mutate(request.payload, callbacks);
        } catch (error) {
          toast.warning(error instanceof Error ? error.message : '请核对课程信息。');
        }
        break;
      }
      case 'majors': {
        if (id) updateMajor.mutate({ id, payload: { name } }, callbacks);
        else createMajor.mutate({ name }, callbacks);
        break;
      }
      case 'classes': {
        const payload = { name, major_id: Number(field('relation')),
          grade: Number(field('grade')), student_count: Number(field('student_count')) };
        if (!payload.major_id) return toast.warning('请选择所属专业。');
        if (id) updateClass.mutate({ id, payload }, callbacks);
        else createClass.mutate(payload, callbacks);
        break;
      }
      case 'students': {
        const payload = { name, student_no: field('student_no'), class_id: Number(field('relation')) };
        if (!payload.class_id) return toast.warning('请选择所属班级。');
        if (!payload.student_no) return toast.warning('请填写学号。');
        if (id) updateStudent.mutate({ id, payload }, callbacks);
        else createStudent.mutate(payload, callbacks);
        break;
      }
    }
  };

  const handleRefresh = () => {
    if (activeTab === 'time-slots') {
      calendar.refetch();
      if (calendar.periods.length && !calendar.period) return;
    }
    currentQuery.refetch();
  };

  // ── 统计面板（实时从 API 数据计算）──────────────────────────
  const getStats = () => {
    switch (activeTab) {
      case 'teachers': {
        const list = teachersQuery.data ?? [];
        return [
          { label: '总记录数', value: totalCount },
          { label: '专任教师', value: list.filter((t) => t.teacher_type === 'full_time').length },
          { label: '兼任教师', value: list.filter((t) => t.teacher_type === 'part_time').length },
          { label: '已选记录', value: current.selected.length },
        ];
      }
      case 'classrooms': {
        const list = classroomsQuery.data ?? [];
        const totalCap = list.reduce((s, c) => s + (c.capacity ?? 0), 0);
        return [
          { label: '总记录数', value: totalCount },
          { label: '总容量', value: totalCap },
          { label: '平均容量', value: list.length ? Math.round(totalCap / list.length) : 0 },
          { label: '已选记录', value: current.selected.length },
        ];
      }
      case 'courses': {
        const list = coursesQuery.data ?? [];
        return [
          { label: '总记录数', value: totalCount },
          { label: '公共课', value: list.filter((c) => c.course_type === 'public').length },
          { label: '专业课', value: list.filter((c) => c.course_type === 'major').length },
          { label: '需AB卷', value: list.filter((c) => c.needs_ab).length },
          { label: '已选记录', value: current.selected.length },
        ];
      }
      default:
        return [
          { label: '总记录数', value: totalCount },
          { label: '已选记录', value: current.selected.length },
        ];
    }
  };

  // ── 侧边栏 Badge 数量（从各 query 实时获取）────────────────
  const badgeCounts: Record<string, number> = {
    teachers: teachersQuery.data?.length ?? 0,
    classrooms: classroomsQuery.data?.length ?? 0,
    courses: coursesQuery.data?.length ?? 0,
    classes: classesQuery.data?.length ?? 0,
    students: studentsQuery.data?.length ?? 0,
    majors: majorsQuery.data?.length ?? 0,
    'time-slots': timeSlotsQuery.data?.length ?? 0,
  };

  // ── 列配置（复用原有逻辑，统一从数据提取字段渲染）─────────────
  const getColumns = () => {
    const base = [
      { key: 'id', label: 'ID', width: '60px' },
      { key: 'actions', label: '操作', width: '120px' },
    ];
    switch (activeTab) {
      case 'teachers':
        return [
          { key: 'id', label: 'ID', width: '60px' },
          { key: 'name', label: '姓名' },
          { key: 'teacher_type', label: '类型' },
          { key: 'max_slots', label: '最大监考数', width: '100px' },
          { key: 'current_slots', label: '当前监考', width: '100px' },
          { key: 'is_active', label: '状态', width: '80px' },
          { key: 'actions', label: '操作', width: '120px' },
        ];
      case 'classrooms':
        return [
          { key: 'id', label: 'ID', width: '60px' },
          { key: 'name', label: '教室名称' },
          { key: 'building', label: '教学楼' },
          { key: 'room_type', label: '类型' },
          { key: 'capacity', label: '容量', width: '80px' },
          { key: 'floor', label: '楼层', width: '80px' },
          { key: 'is_active', label: '状态', width: '80px' },
          { key: 'actions', label: '操作', width: '120px' },
        ];
      case 'courses':
        return [
          { key: 'id', label: 'ID', width: '60px' },
          { key: 'name', label: '课程名称' },
          { key: 'course_type', label: '类型', width: '100px' },
          { key: 'linked_class_count', label: '关联班级', width: '100px' },
          { key: 'student_count', label: '学生数', width: '80px' },
          { key: 'needs_ab', label: 'AB卷', width: '80px' },
          { key: 'schedule_status', label: '排考状态', width: '100px' },
          { key: 'is_active', label: '状态', width: '80px' },
          { key: 'actions', label: '操作', width: '120px' },
        ];
      case 'classes':
        return [
          { key: 'id', label: 'ID', width: '60px' },
          { key: 'name', label: '班级名称' },
          { key: 'major_name', label: '专业' },
          { key: 'grade', label: '年级' },
          { key: 'student_count', label: '学生数', width: '80px' },
          { key: 'actions', label: '操作', width: '120px' },
        ];
      case 'students':
        return [
          { key: 'id', label: 'ID', width: '60px' },
          { key: 'student_no', label: '学号' },
          { key: 'name', label: '姓名' },
          { key: 'class_name', label: '班级' },
          { key: 'grade', label: '年级' },
          { key: 'actions', label: '操作', width: '120px' },
        ];
      case 'majors':
        return [
          { key: 'id', label: 'ID', width: '60px' },
          { key: 'name', label: '专业名称' },
          { key: 'created_at', label: '创建时间', width: '180px' },
          { key: 'actions', label: '操作', width: '120px' },
        ];
      case 'time-slots':
        return [
          { key: 'id', label: 'ID', width: '60px' },
          { key: 'examDate', label: '考试日期', width: '100px' },
          { key: 'dayOfWeek', label: '星期', width: '80px' },
          { key: 'code', label: '时段', width: '80px' },
          { key: 'startTime', label: '开始时间', width: '100px' },
          { key: 'endTime', label: '结束时间', width: '100px' },
          { key: 'actions', label: '操作', width: '96px' },
        ];
    }
  };

  const currentColumns = getColumns();

  const renderCell = (item: Record<string, unknown>, key: string) => {
    if (key === 'actions') {
      return (
        <div className="flex items-center gap-1">
          {canWrite && activeTab !== 'time-slots' && <button
            onClick={() => { setEditItem(item); setShowEditDialog(true); }}
            className="w-8 h-8 rounded-lg flex items-center justify-center hover:bg-[#D4A373]/10 transition-colors group/btn"
            title="编辑"
          >
            <Pencil size={14} className="text-[#8C959F] dark:text-[#8B949E] group-hover/btn:text-[#D4A373] transition-colors" />
          </button>}
          <button
            onClick={() => { setEditItem(item); setShowDetailDialog(true); }}
            className="w-8 h-8 rounded-lg flex items-center justify-center hover:bg-[#6395C3]/10 transition-colors group/btn"
            title="查看"
          >
            <Eye size={14} className="text-[#8C959F] dark:text-[#8B949E] group-hover/btn:text-[#6395C3] transition-colors" />
          </button>
          {isAdmin && activeTab !== 'time-slots' && <button
            onClick={() => { setEditItem(item); setShowDeleteConfirm(true); }}
            className="w-8 h-8 rounded-lg flex items-center justify-center hover:bg-[#C27A63]/10 transition-colors group/btn"
            title="删除"
          >
            <Trash2 size={14} className="text-[#8C959F] dark:text-[#8B949E] group-hover/btn:text-[#C27A63] transition-colors" />
          </button>}
        </div>
      );
    }
    if (key === 'type') {
      const val = item[key];
      return (
        <span
          className={`inline-flex px-2.5 py-0.5 rounded-full text-xs font-medium ${
            val === '专任' || val === '专业课'
              ? 'bg-[#D4A373]/10 text-[#D4A373]'
              : val === '公共课'
              ? 'bg-[#6395C3]/10 text-[#6395C3]'
              : 'bg-[#6B9B8A]/10 text-[#6B9B8A]'
          }`}
        >
          {String(val ?? '-')}
        </span>
      );
    }
    if (key === 'teacher_type') {
      const val = item[key];
      const label = val === 'full_time' ? '专任' : val === 'part_time' ? '兼任' : String(val ?? '-');
      const colorClass = val === 'full_time'
        ? 'bg-[#D4A373]/10 text-[#D4A373]'
        : 'bg-[#6B9B8A]/10 text-[#6B9B8A]';
      return (
        <span className={`inline-flex px-2.5 py-0.5 rounded-full text-xs font-medium ${colorClass}`}>
          {label}
        </span>
      );
    }
    if (key === 'room_type') {
      const val = item[key];
      const label = val === 'regular' ? '普通' : val === 'lecture' ? '阶梯' : val === 'multimedia' ? '多媒体' : String(val ?? '-');
      const colorClass = val === 'lecture'
        ? 'bg-[#6B9B8A]/10 text-[#6B9B8A]'
        : 'bg-[#6395C3]/10 text-[#6395C3]';
      return (
        <span className={`inline-flex px-2.5 py-0.5 rounded-full text-xs font-medium ${colorClass}`}>
          {label}
        </span>
      );
    }
    if (key === 'course_type') {
      const val = item[key];
      const label = val === 'public' ? '公共课' : val === 'major' ? '专业课' : String(val ?? '-');
      const colorClass = val === 'public'
        ? 'bg-[#6395C3]/10 text-[#6395C3]'
        : 'bg-[#D4A373]/10 text-[#D4A373]';
      return (
        <span className={`inline-flex px-2.5 py-0.5 rounded-full text-xs font-medium ${colorClass}`}>
          {label}
        </span>
      );
    }
    if (key === 'needs_ab') {
      return <span className="text-[#8C959F] dark:text-[#8B949E]">{item[key] ? '是' : '否'}</span>;
    }
    if (key === 'schedule_status') {
      const val = item[key] as string;
      const label = val === 'unscheduled' ? '未排' : val === 'scheduled' ? '已排' : val === 'partial' ? '部分' : String(val ?? '-');
      const colorClass = val === 'scheduled'
        ? 'bg-green-100 text-green-700'
        : val === 'partial'
        ? 'bg-yellow-100 text-yellow-700'
        : 'bg-gray-100 text-gray-500';
      return (
        <span className={`inline-flex px-2.5 py-0.5 rounded-full text-xs font-medium ${colorClass}`}>
          {label}
        </span>
      );
    }
    if (key === 'is_active') {
      const val = item[key];
      const isActive = Boolean(val);
      return (
        <span className={`inline-flex px-2.5 py-0.5 rounded-full text-xs font-medium ${isActive ? 'bg-green-100 text-green-700' : 'bg-gray-100 text-gray-500'}`}>
          {isActive ? '启用' : '禁用'}
        </span>
      );
    }
    if (key === 'dayOfWeek') {
      const dayMap: Record<number, string> = {
        0: '全周', 1: '周一', 2: '周二', 3: '周三', 4: '周四', 5: '周五', 6: '周六', 7: '周日',
      };
      return dayMap[item[key] as number] ?? String(item[key] ?? '-');
    }
    if (key === 'created_at') {
      const val = item[key];
      if (!val) return '-';
      const date = new Date(val as string);
      return isNaN(date.getTime()) ? String(val) : date.toLocaleString('zh-CN', { year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' });
    }
    if (key === 'examDate') {
      const val = item[key];
      if (!val) return <span className="text-[#8C959F] dark:text-[#8B949E]">模板</span>;
      return String(val);
    }
    return String(item[key] ?? '-');
  };

  // ── 渲染 ────────────────────────────────────────────────────
  return (
    <div className="page-container px-4 md:px-6">
      <div className="max-w-[1600px] mx-auto flex flex-col md:flex-row gap-4 md:gap-5" style={{ minHeight: 'calc(100vh - 140px)' }}>
        {/* Left Sidebar */}
        <nav className="hidden md:block w-[200px] flex-shrink-0">
          <div className="glass-card rounded-3xl p-4 sticky top-24">
            <div className="px-3 py-2 mb-2">
              <h2 className="font-display text-base font-medium text-[#1F2328] dark:text-[#E6EDF3]">基础数据</h2>
              <p className="text-xs text-[#8C959F] dark:text-[#8B949E] mt-1">管理核心基础信息</p>
            </div>
            <div className="space-y-1">
              {navItems.map((item) => {
                const Icon = item.icon;
                const isActive = activeTab === item.key;
                return (
                  <button
                    key={item.key}
                    onClick={() => handleTabChange(item.key)}
                    className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm transition-all duration-200 group ${
                      isActive
                        ? 'bg-[#D4A373]/10 text-[#D4A373]'
                        : 'text-[#8C959F] dark:text-[#8B949E] hover:bg-white/50 dark:bg-[#21262D]/70 hover:text-[#1F2328] dark:text-[#E6EDF3]'
                    }`}
                  >
                    {isActive && (
                      <span className="absolute left-0 w-1 h-5 rounded-r-full bg-[#D4A373]" />
                    )}
                    <Icon size={16} className={isActive ? 'text-[#D4A373]' : 'group-hover:text-[#D4A373] transition-colors'} />
                    <span>{item.label}</span>
                    {/* 从各 hook 实时获取 badge 数量 */}
                    <span className="ml-auto text-xs text-[#C8CDD3] dark:text-[#484F58]">
                      {badgeCounts[item.key] ?? '-'}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>
        </nav>

        {/* Main Content */}
        <div className="flex-1 min-w-0">
          <div className="glass-card rounded-3xl overflow-hidden">
            {/* Header */}
            <div className="px-6 py-4 border-b border-[#F3F4F6] dark:border-[#30363D] flex items-center justify-between">
              <div className="flex items-center gap-4">
                <h2 className="font-display text-lg font-medium text-[#1F2328] dark:text-[#E6EDF3]">
                  {navItems.find((n) => n.key === activeTab)?.label}管理
                </h2>
                <span className="text-xs text-[#8C959F] dark:text-[#8B949E] bg-[#F9FAFB] dark:bg-[#21262D] px-2.5 py-1 rounded-full">
                  {isFetching ? '加载中...' : `共 ${totalCount} 条记录`}
                </span>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                {!canWrite ? <span className="text-sm">只读</span> : activeTab === 'time-slots' ? (
                  isAdmin && (
                    <button type="button" className="text-sm text-[#D4A373]"
                      disabled={fillTemplates.isPending}
                      title="保留已有时段，只补齐缺失的标准模板"
                      onClick={() => fillTemplates.mutate()}>
                      补齐时段模板
                    </button>
                  )
                ) : (
                  <button
                    onClick={() => {
                      setEditItem(null);
                      setShowEditDialog(true);
                    }}
                    className="btn-amber flex items-center gap-2 text-sm"
                  >
                    <Plus size={14} />
                    新增
                  </button>
                )}
                <button
                  onClick={handleRefresh}
                  className={`flex items-center gap-2 px-4 py-2 text-sm text-[#8C959F] dark:text-[#8B949E] hover:text-[#D4A373] bg-white/60 dark:bg-[#21262D]/80 hover:bg-[#D4A373]/5 rounded-xl transition-all ${isFetching ? 'animate-spin' : ''}`}
                >
                  <RefreshCw size={14} />
                  刷新
                </button>
              </div>
            </div>

            {activeTab === 'time-slots' && (
              <div className="px-4 py-3">
                <PeriodPicker selection={calendar} disabled={fillTemplates.isPending} />
              </div>
            )}

            {/* Toolbar */}
            <div className="px-6 py-3 border-b border-[#F3F4F6] dark:border-[#30363D] flex items-center justify-between">
              <div className="relative flex-1 max-w-xs">
                <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-[#C8CDD3] dark:text-[#484F58]" />
                <input
                  type="text"
                  value={current.search}
                  onChange={(e) => { setTabState({ search: e.target.value, page: 1 }); }}
                  placeholder="搜索..."
                  className="form-input-glass pl-9 pr-4 py-2 rounded-xl text-sm w-full"
                />
              </div>
              <span className="text-xs text-[#8C959F] dark:text-[#8B949E]">
                已选择 {current.selected.length} 项
              </span>
            </div>

            {/* Error Banner */}
            {error && (
              <div className="mx-6 mt-4 px-4 py-3 bg-[#C27A63]/10 border border-[#C27A63]/20 rounded-xl text-sm text-[#C27A63]">
                加载失败：{(error as Error).message}
              </div>
            )}

            {/* Table */}
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr className="bg-[#F9FAFB] dark:bg-[#21262D]/80">
                    <th className="px-6 py-3 text-left">
                      <input
                        type="checkbox"
                        onChange={(e) => handleSelectAll(e.target.checked)}
                        checked={currentData.length > 0 && current.selected.length === currentData.length}
                        className="rounded border-[#C8CDD3] dark:border-[#484F58] text-[#D4A373] focus:ring-[#D4A373]/20"
                      />
                    </th>
                    {currentColumns.map((col) => (
                      <th
                        key={col.key}
                        className="px-4 py-3 text-left text-xs font-medium text-[#8C959F] dark:text-[#8B949E] uppercase tracking-wider"
                        style={col.width ? { width: col.width } : {}}
                      >
                        {col.label}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#F3F4F6]">
                  {isLoading ? (
                    // Loading Skeleton
                    Array.from({ length: 5 }).map((_, i) => (
                      <tr key={i} className="data-table-row">
                        <td className="px-6 py-3.5">
                          <div className="h-4 w-4 bg-[#F3F4F6] dark:bg-[#30363D] rounded animate-pulse" />
                        </td>
                        {currentColumns.map((col) => (
                          <td key={col.key} className="px-4 py-3.5">
                            <div className="h-4 bg-[#F3F4F6] dark:bg-[#30363D] rounded animate-pulse" style={{ width: col.key === 'actions' ? '80px' : '120px' }} />
                          </td>
                        ))}
                      </tr>
                    ))
                  ) : currentData.length === 0 ? (
                    <tr>
                      <td colSpan={currentColumns.length + 1} className="px-6 py-12 text-center text-[#C8CDD3] dark:text-[#484F58]">
                        暂无数据
                      </td>
                    </tr>
                  ) : (
                    paginatedData.map((item) => (
                      <tr
                        key={item.id as number}
                        className="data-table-row group/row"
                      >
                        <td className="px-6 py-3.5">
                          <input
                            type="checkbox"
                            checked={current.selected.includes(item.id as number)}
                            onChange={() => handleSelectRow(item.id as number)}
                            className="rounded border-[#C8CDD3] dark:border-[#484F58] text-[#D4A373] focus:ring-[#D4A373]/20"
                          />
                        </td>
                        {currentColumns.map((col) => (
                          <td
                            key={col.key}
                            className="px-4 py-3.5 text-sm text-[#1F2328] dark:text-[#E6EDF3]"
                          >
                            {renderCell(item, col.key)}
                          </td>
                        ))}
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>

            {/* Pagination（始终显示，方便用户确认当前页码） */}
            {totalPages >= 1 && (
              <div className="px-6 py-4 border-t border-[#F3F4F6] dark:border-[#30363D] flex items-center justify-between">
                <span className="text-xs text-[#8C959F] dark:text-[#8B949E]">
                  显示 {(current.page - 1) * ITEMS_PER_PAGE + 1} -{' '}
                  {Math.min(current.page * ITEMS_PER_PAGE, totalCount)} / {totalCount}
                </span>
                <div className="flex items-center gap-1">
                  <button
                    onClick={() => setTabState({ page: Math.max(1, current.page - 1) })}
                    disabled={current.page === 1}
                    className="w-8 h-8 rounded-lg flex items-center justify-center text-[#8C959F] dark:text-[#8B949E] hover:bg-[#F9FAFB] dark:bg-[#21262D] disabled:opacity-30 transition-colors"
                  >
                    <ChevronLeft size={16} />
                  </button>
                  {Array.from({ length: Math.min(totalPages, 7) }, (_, i) => {
                    // 只有 1 页时直接显示 [1]
                    if (totalPages === 1) {
                      return (
                        <button
                          key={1}
                          className="w-8 h-8 rounded-lg flex items-center justify-center text-sm bg-[#D4A373] text-white"
                        >
                          1
                        </button>
                      );
                    }
                    const page = totalPages <= 7
                      ? i + 1
                      : current.page <= 4
                      ? i + 1
                      : current.page >= totalPages - 3
                      ? totalPages - 6 + i
                      : current.page - 3 + i;
                    return (
                      <button
                        key={page}
                        onClick={() => setTabState({ page })}
                        className={`w-8 h-8 rounded-lg flex items-center justify-center text-sm transition-all ${
                          page === current.page
                            ? 'bg-[#D4A373] text-white'
                            : 'text-[#8C959F] dark:text-[#8B949E] hover:bg-[#F9FAFB] dark:bg-[#21262D]'
                        }`}
                      >
                        {page}
                      </button>
                    );
                  })}
                  <button
                    onClick={() => setTabState({ page: Math.min(totalPages, current.page + 1) })}
                    disabled={current.page === totalPages}
                    className="w-8 h-8 rounded-lg flex items-center justify-center text-[#8C959F] dark:text-[#8B949E] hover:bg-[#F9FAFB] dark:bg-[#21262D] disabled:opacity-30 transition-colors"
                  >
                    <ChevronRight size={16} />
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Right Stats Panel */}
        <aside className="hidden md:block w-[200px] flex-shrink-0">
          <div className="glass-card rounded-3xl p-5 sticky top-24">
            <h3 className="font-display text-sm font-medium text-[#1F2328] dark:text-[#E6EDF3] mb-4">
              统计信息
            </h3>
            <div className="space-y-4">
              {getStats().map((stat, index) => (
                <div key={index} className="group/stat">
                  <div className="text-xs text-[#8C959F] dark:text-[#8B949E] mb-1">{stat.label}</div>
                  <div className="font-display text-2xl font-semibold text-[#1F2328] dark:text-[#E6EDF3]">
                    {isLoading ? '-' : stat.value}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </aside>
      </div>

      {/* Edit Dialog */}
      {canWrite && currentMutations && showEditDialog && (
        <div className="fixed inset-0 z-50 flex items-center justify-center">
          <div
            className="absolute inset-0 bg-black/20 backdrop-blur-sm"
            onClick={() => { if (!saving) { setShowEditDialog(false); setEditItem(null); } }}
          />
          <form role="dialog" aria-modal="true" onSubmit={saveChanges}
            aria-label={(editItem ? '编辑' : '新增') + navItems.find(n => n.key === activeTab)?.label}
            className="relative glass-card rounded-3xl p-6 w-[480px] max-w-[90vw] max-h-[92dvh] overflow-y-auto animate-in fade-in zoom-in-95 duration-200">
            <h3 className="font-display text-lg font-medium text-[#1F2328] dark:text-[#E6EDF3] mb-4">
              {editItem ? '编辑' : '新增'}{' '}
              {navItems.find((n) => n.key === activeTab)?.label}
            </h3>
            <fieldset className="space-y-4" disabled={saving}>
              {/* 教师：姓名、类型、最大监考数 */}
              {activeTab === 'teachers' && (
                <>
                  <div>
                    <label htmlFor="edit-name" className="block text-sm text-[#8C959F] dark:text-[#8B949E] mb-1.5">姓名</label>
                    <input
                      type="text"
                      id="edit-name" name="name" required maxLength={50}
                      className="form-input-glass rounded-xl w-full"
                      defaultValue={editItem ? String(editItem.name ?? '') : ''}
                    />
                  </div>
                  <div>
                    <label htmlFor="edit-teacher-type" className="block text-sm text-[#8C959F] dark:text-[#8B949E] mb-1.5">类型</label>
                    <select
                      id="edit-teacher-type" name="teacher_type"
                      className="form-input-glass rounded-xl w-full bg-transparent"
                      defaultValue={editItem ? String(editItem.teacher_type) : 'full_time'}
                    >
                      <option value="full_time">专任</option>
                      <option value="part_time">兼任</option>
                    </select>
                  </div>
                  <div>
                    <label htmlFor="edit-max-slots" className="block text-sm text-[#8C959F] dark:text-[#8B949E] mb-1.5">最大监考数</label>
                    <input
                      type="number"
                      id="edit-max-slots" name="max_slots" min={0} required
                      className="form-input-glass rounded-xl w-full"
                      defaultValue={editItem ? String(editItem.max_slots ?? 0) : '0'}
                    />
                  </div>
                </>
              )}
              {/* 教室：名称、容量、教学楼、楼层、类型 */}
              {activeTab === 'classrooms' && (
                <>
                  <div>
                    <label htmlFor="edit-room-name" className="block text-sm text-[#8C959F] dark:text-[#8B949E] mb-1.5">名称</label>
                    <input
                      type="text"
                      id="edit-room-name" name="name" required maxLength={50}
                      className="form-input-glass rounded-xl w-full"
                      defaultValue={editItem ? String(editItem.name ?? '') : ''}
                    />
                  </div>
                  <div>
                    <label htmlFor="edit-room-capacity" className="block text-sm text-[#8C959F] dark:text-[#8B949E] mb-1.5">容量</label>
                    <input
                      type="number"
                      id="edit-room-capacity" name="capacity" required min={1}
                      className="form-input-glass rounded-xl w-full"
                      defaultValue={editItem ? String(editItem.capacity ?? '') : ''}
                    />
                  </div>
                  <div>
                    <label htmlFor="edit-room-building" className="block text-sm text-[#8C959F] dark:text-[#8B949E] mb-1.5">教学楼</label>
                    <input
                      type="text"
                      id="edit-room-building" name="building" maxLength={50}
                      className="form-input-glass rounded-xl w-full"
                      defaultValue={editItem ? String(editItem.building ?? '') : ''}
                    />
                  </div>
                  <div>
                    <label htmlFor="edit-room-floor" className="block text-sm text-[#8C959F] dark:text-[#8B949E] mb-1.5">楼层</label>
                    <input
                      type="number"
                      id="edit-room-floor" name="floor" min={1} max={20}
                      className="form-input-glass rounded-xl w-full"
                      defaultValue={editItem ? String(editItem.floor ?? '') : ''}
                    />
                  </div>
                  <div>
                    <label htmlFor="edit-room-type" className="block text-sm text-[#8C959F] dark:text-[#8B949E] mb-1.5">类型</label>
                    <select
                      id="edit-room-type" name="room_type"
                      className="form-input-glass rounded-xl w-full bg-transparent"
                      defaultValue={editItem ? String(editItem.room_type) : 'regular'}
                    >
                      <option value="regular">普通</option>
                      <option value="lecture">阶梯</option>
                    </select>
                  </div>
                </>
              )}
              {activeTab === 'courses' && (
                editItem && !editingCourse ? <p role="alert">该课程已变化，请刷新后重试。</p> :
                <CourseFields course={editingCourse} classes={classesQuery.data ?? []}
                  slots={timeSlotsQuery.data ?? []} classesStatus={classesQuery.status}
                  slotsStatus={calendar.error ? 'error' : timeSlotsQuery.status} />
              )}
              {/* 专业：名称 */}
              {activeTab === 'majors' && (
                <>
                  <div>
                    <label htmlFor="edit-major-name" className="block text-sm text-[#8C959F] dark:text-[#8B949E] mb-1.5">专业名称</label>
                    <input
                      type="text"
                      id="edit-major-name" name="name" required maxLength={100}
                      className="form-input-glass rounded-xl w-full"
                      defaultValue={editItem ? String(editItem.name ?? '') : ''}
                    />
                  </div>
                </>
              )}
              {(activeTab === 'classes' || activeTab === 'students') && (
                <label className="block text-sm">{activeTab === 'classes' ? '所属专业' : '所属班级'}
                  <select className="form-input-glass rounded-xl w-full mt-1" id="edit-relation" name="relation" required
                    defaultValue={String((activeTab === 'classes' ? editItem?.major_id : editItem?.class_id) ?? '')}>
                    <option value="">请选择</option>
                    {(activeTab === 'classes' ? majorsQuery.data : classesQuery.data)?.map(item =>
                      <option key={item.id} value={item.id}>{item.name}{'grade' in item ? ' · ' + item.grade + ' 年级' : ''} · #{item.id}</option>)}
                  </select>
                </label>
              )}
              {(activeTab === 'classes' || activeTab === 'students') && currentColumns
                .filter(c => (activeTab === 'classes' ? ['name', 'grade', 'student_count'] : ['student_no', 'name']).includes(c.key))
                .map((col) => (
                  <div key={col.key}>
                    <label htmlFor={`edit-${col.key}`} className="block text-sm text-[#8C959F] dark:text-[#8B949E] mb-1.5">{col.label}</label>
                    <input
                      name={col.key} required={col.key !== 'student_count'}
                      type={col.key === 'grade' || col.key === 'student_count' ? 'number' : 'text'}
                      min={col.key === 'grade' ? 1 : 0} max={col.key === 'grade' ? 4 : undefined}
                      maxLength={col.key === 'student_no' ? 30 : 50}
                      id={`edit-${col.key}`}
                      className="form-input-glass rounded-xl w-full"
                      placeholder={`请输入${col.label}`}
                      defaultValue={editItem ? String(editItem[col.key] ?? '') : ''}
                    />
                  </div>
                ))}
            </fieldset>
            <div className="flex justify-end gap-3 mt-6">
              <button type="button" disabled={saving}
                onClick={() => { setShowEditDialog(false); setEditItem(null); }}
                className="px-4 py-2 text-sm text-[#8C959F] dark:text-[#8B949E] hover:text-[#1F2328] dark:text-[#E6EDF3] transition-colors"
              >
                取消
              </button>
              <button type="submit"
                disabled={saving || (activeTab === 'courses' && !!editItem && !editingCourse)}
                className="btn-amber text-sm disabled:opacity-50"
              >
                {saving ? '保存中...' : '确定'}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* 基础数据详情 */}
      {showDetailDialog && editItem && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div
            className="absolute inset-0 bg-black/20 backdrop-blur-sm"
            onClick={() => { setShowDetailDialog(false); setEditItem(null); }}
          />
          <div className="relative glass-card rounded-3xl p-6 w-[1000px] max-w-full max-h-[85vh] overflow-y-auto animate-in fade-in zoom-in-95 duration-200">
            {activeTab === 'teachers' && (
              <TeacherDetailContent teacherId={editItem.id as number} onClose={() => { setShowDetailDialog(false); setEditItem(null); }} />
            )}
            {activeTab === 'classrooms' && <ClassroomDetailDialog classroom={editItem} onClose={() => { setShowDetailDialog(false); setEditItem(null); }} />}
            {activeTab === 'courses' && <CourseDetailDialog course={editItem} onClose={() => { setShowDetailDialog(false); setEditItem(null); }} />}
            {activeTab === 'classes' && <ClassDetailDialog cls={editItem} onClose={() => { setShowDetailDialog(false); setEditItem(null); }} />}
            {activeTab === 'majors' && <MajorDetailDialog major={editItem} onClose={() => { setShowDetailDialog(false); setEditItem(null); }} />}
            {(activeTab === 'students' || activeTab === 'time-slots') && (
              <>
                  <h3 className="font-display text-lg font-medium text-[#1F2328] dark:text-[#E6EDF3] mb-4">
                    {String(editItem.name || editItem.student_no || editItem.code || '')} 详情
                  </h3>
                  <div className="space-y-2 text-sm text-[#8C959F] dark:text-[#8B949E]">
                    {Object.entries(editItem).filter(([k]) => k !== 'actions').map(([k, v]) => (
                      <div key={k} className="flex justify-between py-1 border-b border-[#F3F4F6] dark:border-[#30363D]">
                        <span>{k}</span>
                        <span className="text-[#1F2328] dark:text-[#E6EDF3]">{String(v ?? '-')}</span>
                      </div>
                    ))}
                  </div>
                  <div className="flex justify-end mt-4">
                    <button onClick={() => { setShowDetailDialog(false); setEditItem(null); }} className="px-4 py-2 text-sm text-[#8C959F] dark:text-[#8B949E]">关闭</button>
                  </div>
              </>
            )}
          </div>
        </div>
      )}
      {/* Delete Confirm Dialog */}
      {isAdmin && currentMutations && showDeleteConfirm && editItem && (
        <div className="fixed inset-0 z-50 flex items-center justify-center">
          <div
            className="absolute inset-0 bg-black/20 backdrop-blur-sm"
            onClick={() => { setShowDeleteConfirm(false); setEditItem(null); }}
          />
          <div className="relative glass-card rounded-3xl p-6 w-[400px] max-w-[90vw] animate-in fade-in zoom-in-95 duration-200 text-center">
            <div className="w-12 h-12 rounded-full bg-[#C27A63]/10 flex items-center justify-center mx-auto mb-4">
              <Trash2 size={20} className="text-[#C27A63]" />
            </div>
            <h3 className="font-display text-lg font-medium text-[#1F2328] dark:text-[#E6EDF3] mb-2">确认删除？</h3>
            <p className="text-sm text-[#8C959F] dark:text-[#8B949E] mb-6">
              您即将删除 <span className="text-[#C27A63] font-medium">{String(editItem.name || editItem.student_no || editItem.code || '')}</span>，此操作不可撤销。
            </p>
            <div className="flex justify-center gap-3">
              <button
                onClick={() => { setShowDeleteConfirm(false); setEditItem(null); }}
                className="px-5 py-2.5 text-sm text-[#8C959F] dark:text-[#8B949E] hover:text-[#1F2328] dark:text-[#E6EDF3] bg-white/60 dark:bg-[#21262D]/80 hover:bg-[#F9FAFB] dark:bg-[#21262D] rounded-xl transition-colors"
              >
                取消
              </button>
              <button
                onClick={handleDelete}
                disabled={currentMutations.delete.isPending}
                className="px-5 py-2.5 text-sm text-white rounded-xl transition-colors disabled:opacity-50"
                style={{ background: 'linear-gradient(135deg, #C27A63 0%, #B56A53 100%)' }}
              >
                {currentMutations.delete.isPending ? '删除中...' : '确认删除'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}


/* ===================== Detail Dialog Components ===================== */


function ClassroomDetailDialog({ classroom, onClose }: { classroom: Record<string, unknown>; onClose: () => void }) {
  const classroomId = Number(classroom.id || 0);
  const name = String(classroom.name || '');
  const capacity = Number(classroom.capacity || 0);

  // 接入后端 API
  const [data, setData] = useState<{
    classroom_name: string;
    capacity: number;
    exam_count: number;
    exams: Array<{
      course_name: string;
      course_type: string;
      exam_paper: string;
      date: string;
      time_slot: string;
      total_students: number;
      classes_str: string;
      fixed_teachers_str: string;
    }>;
  } | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!classroomId) {
      setLoading(false);
      return;
    }
    apiClient.get<{ code: number; data: NonNullable<typeof data> }>(`/classrooms/${classroomId}/exams`)
      .then(res => setData(res.data.data))
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [classroomId]);

  if (loading) {
    return (
      <div>
        <div className="flex items-center justify-between mb-5">
          <h3 className="font-display text-lg font-medium text-[#1F2328] dark:text-[#E6EDF3]">加载中...</h3>
          <button onClick={onClose} className="w-8 h-8 rounded-lg flex items-center justify-center hover:bg-[#F9FAFB] dark:bg-[#21262D]"><X size={16} className="text-[#8C959F]" /></button>
        </div>
        <div className="space-y-3 animate-pulse">
          {[1,2,3,4].map(i => <div key={i} className="h-16 bg-[#F3F4F6] dark:bg-[#30363D] rounded-xl" />)}
        </div>
      </div>
    );
  }

  if (!data) {
    return (
      <div>
        <div className="flex items-center justify-between mb-5">
          <h3 className="font-display text-lg font-medium text-[#1F2328] dark:text-[#E6EDF3]">加载失败</h3>
          <button onClick={onClose} className="w-8 h-8 rounded-lg flex items-center justify-center hover:bg-[#F9FAFB] dark:bg-[#21262D]"><X size={16} className="text-[#8C959F]" /></button>
        </div>
        <div className="text-sm text-[#8C959F]">无法获取考试安排</div>
      </div>
    );
  }

  const exams = data.exams || [];

  return (
    <>
      <div className="flex items-center justify-between mb-5">
        <h3 className="font-display text-lg font-medium text-[#1F2328] dark:text-[#E6EDF3]">{data.classroom_name}</h3>
        <button onClick={onClose} className="w-8 h-8 rounded-lg flex items-center justify-center hover:bg-[#F9FAFB] dark:bg-[#21262D]"><X size={16} className="text-[#8C959F] dark:text-[#8B949E]" /></button>
      </div>
      <div className="glass-card rounded-xl p-4 mb-5 flex items-center gap-4">
        <div className="w-10 h-10 rounded-xl bg-[#D4A373]/10 flex items-center justify-center"><Building2 size={18} className="text-[#D4A373]" /></div>
        <div>
          <div className="text-sm font-medium text-[#1F2328] dark:text-[#E6EDF3]">{data.classroom_name}</div>
          <div className="text-xs text-[#8C959F] dark:text-[#8B949E]">容量: {data.capacity} 人</div>
        </div>
      </div>
      <div className="glass-card rounded-2xl p-4">
        <h4 className="text-sm font-medium text-[#1F2328] dark:text-[#E6EDF3] mb-3">考试安排 ({data.exam_count} 场)</h4>
        {exams.length === 0 ? (
          <p className="text-sm text-[#C8CDD3] dark:text-[#484F58] py-4 text-center">暂无考试安排。</p>
        ) : (
          <table className="w-full text-xs">
            <thead>
              <tr className="bg-[#F9FAFB] dark:bg-[#21262D]/80">
                <th className="px-2 py-2 text-left font-medium text-[#8C959F] dark:text-[#8B949E]">考试科目</th>
                <th className="px-2 py-2 text-left font-medium text-[#8C959F] dark:text-[#8B949E]">涉考班级</th>
                <th className="px-2 py-2 text-left font-medium text-[#8C959F] dark:text-[#8B949E]">考试人数</th>
                <th className="px-2 py-2 text-left font-medium text-[#8C959F] dark:text-[#8B949E]">时间</th>
                <th className="px-2 py-2 text-left font-medium text-[#8C959F] dark:text-[#8B949E]">监考教师</th>
                <th className="px-2 py-2 text-left font-medium text-[#8C959F] dark:text-[#8B949E]">AB卷</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#F3F4F6]">
              {exams.map((e, i) => (
                <tr key={i} className="data-table-row">
                  <td className="px-2 py-2 text-[#1F2328] dark:text-[#E6EDF3] font-medium">{e.course_name}</td>
                  <td className="px-2 py-2 text-[#8C959F] dark:text-[#8B949E] max-w-[120px] truncate">{e.classes_str}</td>
                  <td className="px-2 py-2 text-[#1F2328] dark:text-[#E6EDF3]">{e.total_students}</td>
                  <td className="px-2 py-2 text-[#8C959F] dark:text-[#8B949E] whitespace-nowrap">{e.date} {e.time_slot}</td>
                  <td className="px-2 py-2 text-[#8C959F] dark:text-[#8B949E]">{e.fixed_teachers_str}</td>
                  <td className="px-2 py-2 text-[#8C959F] dark:text-[#8B949E]">{e.exam_paper}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </>
  );
}

function CourseDetailDialog({ course, onClose }: { course: Record<string, unknown>; onClose: () => void }) {
  const courseId = Number(course.id || 0);
  const [data, setData] = useState<{
    course_name: string;
    needs_ab: boolean;
    student_count: number;
    linked_class_count: number;
    linked_classes: Array<{
      class_id: number;
      class_name: string;
      grade: string;
      major_name: string;
      exams: Array<{
        date: string;
        time_slot: string;
        classroom_names: string;
        teachers_str: string;
        exam_paper: string;
      }>;
    }>;
    exam_count: number;
    exams: Array<{
      exam_id: number;
      date: string;
      time_slot: string;
      classroom_names: string;
      classes_str: string;
      total_students: number;
      teachers_str: string;
      exam_paper: string;
    }>;
  } | null>(null);
  const [loading, setLoading] = useState(true);
  const [classesOpen, setClassesOpen] = useState(false);

  // 将 linked_classes 按 exams 展开成行，用于「关联班级」面板
  const classExamRows = useMemo(() => {
    const rows: Array<{
      class_id: number;
      class_name: string;
      exam: {
        date: string;
        time_slot: string;
        classroom_names: string;
        teachers_str: string;
        exam_paper: string;
      } | null;
      is_first: boolean;
      row_span: number;
    }> = [];
    const rowCount: Record<number, number> = {};

    (data?.linked_classes || []).forEach(c => {
      const exams = c.exams || [];
      rowCount[c.class_id] = exams.length || 1;
      if (exams.length === 0) {
        rows.push({
          class_id: c.class_id,
          class_name: c.class_name,
          exam: null,
          is_first: true,
          row_span: 1,
        });
      } else {
        exams.forEach((exam, idx: number) => {
          rows.push({
            class_id: c.class_id,
            class_name: c.class_name,
            exam,
            is_first: idx === 0,
            row_span: exams.length,
          });
        });
      }
    });
    return rows;
  }, [data?.linked_classes]);

  useEffect(() => {
    if (!courseId) { setLoading(false); return; }
    apiClient.get<{ code: number; data: NonNullable<typeof data> }>(`/courses/${courseId}/exams`)
      .then(res => setData(res.data.data))
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [courseId]);

  if (loading) {
    return (
      <div>
        <div className="flex items-center justify-between mb-5">
          <h3 className="font-display text-lg font-medium text-[#1F2328] dark:text-[#E6EDF3]">加载中...</h3>
          <button onClick={onClose} className="w-8 h-8 rounded-lg flex items-center justify-center hover:bg-[#F9FAFB] dark:bg-[#21262D]"><X size={16} className="text-[#8C959F]" /></button>
        </div>
        <div className="space-y-3 animate-pulse">
          {[1,2,3,4].map(i => <div key={i} className="h-16 bg-[#F3F4F6] dark:bg-[#30363D] rounded-xl" />)}
        </div>
      </div>
    );
  }

  if (!data) {
    return (
      <div>
        <div className="flex items-center justify-between mb-5">
          <h3 className="font-display text-lg font-medium text-[#1F2328] dark:text-[#E6EDF3]">加载失败</h3>
          <button onClick={onClose} className="w-8 h-8 rounded-lg flex items-center justify-center hover:bg-[#F9FAFB] dark:bg-[#21262D]"><X size={16} className="text-[#8C959F]" /></button>
        </div>
        <div className="text-sm text-[#8C959F]">无法获取考试安排</div>
      </div>
    );
  }

  const exams = data.exams || [];

  return (
    <>
      <div className="flex items-center justify-between mb-5">
        <h3 className="font-display text-lg font-medium text-[#1F2328] dark:text-[#E6EDF3]">{data.course_name}</h3>
        <button onClick={onClose} className="w-8 h-8 rounded-lg flex items-center justify-center hover:bg-[#F9FAFB] dark:bg-[#21262D]"><X size={16} className="text-[#8C959F] dark:text-[#8B949E]" /></button>
      </div>
      <div className="glass-card rounded-xl p-4 mb-5 flex items-center gap-4">
        <div className="w-10 h-10 rounded-xl bg-[#D4A373]/10 flex items-center justify-center"><BookOpen size={18} className="text-[#D4A373]" /></div>
        <div>
          <div className="text-sm font-medium text-[#1F2328] dark:text-[#E6EDF3]">{data.course_name}</div>
          <div className="text-xs text-[#8C959F] dark:text-[#8B949E]">
            学生数: {data.student_count} 人 | 关联班级: {data.linked_class_count} 个 | AB卷: {data.needs_ab ? '是' : '否'}
          </div>
        </div>
      </div>
      {/* 关联班级 - 可折叠 */}
      <div className="glass-card rounded-2xl p-4 mb-4">
        <button
          onClick={() => setClassesOpen(!classesOpen)}
          className="flex items-center justify-between w-full text-sm font-medium text-[#1F2328] dark:text-[#E6EDF3]"
        >
          <span>关联班级 ({data.linked_class_count} 个)</span>
          {classesOpen ? (
            <ChevronDown size={14} className="text-[#8C959F]" />
          ) : (
            <ChevronRight size={14} className="text-[#8C959F]" />
          )}
        </button>
        {classesOpen && (
          <div className="mt-3 max-h-48 overflow-y-auto rounded-lg border border-[#E6EDF3] dark:border-[#30363D]">
            <table className="w-full text-xs">
              <thead>
                <tr className="bg-[#F9FAFB] dark:bg-[#21262D]/80">
                  <th className="px-2 py-2 text-left font-medium text-[#8C959F] dark:text-[#8B949E]">班级</th>
                  <th className="px-2 py-2 text-left font-medium text-[#8C959F] dark:text-[#8B949E]">考试时间</th>
                  <th className="px-2 py-2 text-left font-medium text-[#8C959F] dark:text-[#8B949E]">考试教室</th>
                  <th className="px-2 py-2 text-left font-medium text-[#8C959F] dark:text-[#8B949E]">监考老师</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#F3F4F6]">
                {classExamRows.length === 0 ? (
                  <tr>
                    <td colSpan={4} className="px-2 py-6 text-center text-[#C8CDD3] dark:text-[#484F58]">暂无班级数据</td>
                  </tr>
                ) : (
                  classExamRows.map((row, idx) => (
                    <tr key={idx} className="data-table-row">
                      {row.is_first && (
                        <td
                          className="px-2 py-2 text-[#1F2328] dark:text-[#E6EDF3] align-top"
                          rowSpan={row.row_span}
                        >
                          {row.class_name}
                        </td>
                      )}
                      <td className="px-2 py-2 text-[#8C959F] dark:text-[#8B949E]">
                        {row.exam ? `${row.exam.date} ${row.exam.time_slot}` : '-'}
                      </td>
                      <td className="px-2 py-2 text-[#8C959F] dark:text-[#8B949E]">
                        {row.exam ? row.exam.classroom_names : '-'}
                      </td>
                      <td className="px-2 py-2 text-[#8C959F] dark:text-[#8B949E]">
                        {row.exam ? row.exam.teachers_str : '-'}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>
      <div className="glass-card rounded-2xl p-4">
        <h4 className="text-sm font-medium text-[#1F2328] dark:text-[#E6EDF3] mb-3">考试安排 ({data.exam_count} 场)</h4>
        {exams.length === 0 ? (
          <p className="text-sm text-[#C8CDD3] dark:text-[#484F58] py-4 text-center">暂无考试安排。</p>
        ) : (
          <table className="w-full text-xs">
            <thead>
              <tr className="bg-[#F9FAFB] dark:bg-[#21262D]/80">
                <th className="px-2 py-2 text-left font-medium text-[#8C959F] dark:text-[#8B949E]">时间</th>
                <th className="px-2 py-2 text-left font-medium text-[#8C959F] dark:text-[#8B949E]">教室</th>
                <th className="px-2 py-2 text-left font-medium text-[#8C959F] dark:text-[#8B949E]">涉考班级</th>
                <th className="px-2 py-2 text-left font-medium text-[#8C959F] dark:text-[#8B949E]">人数</th>
                <th className="px-2 py-2 text-left font-medium text-[#8C959F] dark:text-[#8B949E]">监考教师</th>
                <th className="px-2 py-2 text-left font-medium text-[#8C959F] dark:text-[#8B949E]">AB卷</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#F3F4F6]">
              {exams.map((e, i) => (
                <tr key={i} className="data-table-row">
                  <td className="px-2 py-2 text-[#8C959F] dark:text-[#8B949E] whitespace-nowrap">{e.date} {e.time_slot}</td>
                  <td className="px-2 py-2 text-[#1F2328] dark:text-[#E6EDF3]">{e.classroom_names}</td>
                  <td className="px-2 py-2 text-[#8C959F] dark:text-[#8B949E] max-w-[120px] truncate">{e.classes_str}</td>
                  <td className="px-2 py-2 text-[#1F2328] dark:text-[#E6EDF3]">{e.total_students}</td>
                  <td className="px-2 py-2 text-[#8C959F] dark:text-[#8B949E]">{e.teachers_str}</td>
                  <td className="px-2 py-2 text-[#8C959F] dark:text-[#8B949E]">{e.exam_paper}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </>
  );
}

function ClassDetailDialog({ cls, onClose }: { cls: Record<string, unknown>; onClose: () => void }) {
  const name = String(cls.name || '');
  const studentCount = Number(cls.student_count || 0);
  const { data, isLoading, error } = useQuery({
    queryKey: ['classSchedule', cls.id],
    queryFn: () => getClassSchedule(Number(cls.id)),
  });
  const classExams = data?.exams ?? [];
  return (
    <>
      <div className="flex items-center justify-between mb-5">
        <h3 className="font-display text-lg font-medium text-[#1F2328] dark:text-[#E6EDF3]">{name}</h3>
        <button onClick={onClose} className="w-8 h-8 rounded-lg flex items-center justify-center hover:bg-[#F9FAFB] dark:bg-[#21262D]"><X size={16} className="text-[#8C959F] dark:text-[#8B949E]" /></button>
      </div>
      <div className="glass-card rounded-xl p-4 mb-5 flex items-center gap-4">
        <div className="w-10 h-10 rounded-xl bg-[#D4A373]/10 flex items-center justify-center"><GraduationCap size={18} className="text-[#D4A373]" /></div>
        <div>
          <div className="text-sm font-medium text-[#1F2328] dark:text-[#E6EDF3]">{name}</div>
          <div className="text-xs text-[#8C959F] dark:text-[#8B949E]">班级人数: {studentCount} 人</div>
        </div>
      </div>
      <div className="glass-card rounded-2xl p-4">
        <h4 className="text-sm font-medium text-[#1F2328] dark:text-[#E6EDF3] mb-3">考试安排 ({classExams.length} 场)</h4>
        {isLoading ? <p>正在读取考试安排…</p> : error ? <p>无法读取该班级的考试安排。</p> : classExams.length === 0 ? (
          <p className="text-sm text-[#C8CDD3] dark:text-[#484F58] py-4 text-center">暂无考试安排。</p>
        ) : (
          <table className="w-full text-xs">
            <thead>
              <tr className="bg-[#F9FAFB] dark:bg-[#21262D]/80">
                <th className="px-2 py-2 text-left font-medium text-[#8C959F] dark:text-[#8B949E]">考试时间</th>
                <th className="px-2 py-2 text-left font-medium text-[#8C959F] dark:text-[#8B949E]">教室</th>
                <th className="px-2 py-2 text-left font-medium text-[#8C959F] dark:text-[#8B949E]">课程</th>
                <th className="px-2 py-2 text-left font-medium text-[#8C959F] dark:text-[#8B949E]">监考教师</th>
                <th className="px-2 py-2 text-left font-medium text-[#8C959F] dark:text-[#8B949E]">卷别</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#F3F4F6]">
              {classExams.map((e, i) => (
                <tr key={i} className="data-table-row">
                  <td className="px-2 py-2 text-[#8C959F] dark:text-[#8B949E] whitespace-nowrap">{e.exam_date || e.day_name} {e.time_range}</td>
                  <td className="px-2 py-2 text-[#1F2328] dark:text-[#E6EDF3]">{e.classroom_name}</td>
                  <td className="px-2 py-2 text-[#1F2328] dark:text-[#E6EDF3]">{e.course_name}</td>
                  <td className="px-2 py-2 text-[#8C959F] dark:text-[#8B949E]">{e.teacher_names.join(', ')}</td>
                  <td className="px-2 py-2 text-[#1F2328] dark:text-[#E6EDF3]">{e.exam_label || '-'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </>
  );
}

function MajorDetailDialog({ major, onClose }: { major: Record<string, unknown>; onClose: () => void }) {
  const majorId = major.id as number;
  const name = String(major.name || '');

  // 调用后端 API 获取该专业下的班级列表（含考试数量）
  const [classesData, setClassesData] = useState<Array<{
    class_id: number;
    class_name: string;
    grade: number;
    student_count: number;
    exam_count: number;
  }> | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    import('@/api/exams').then(({ getMajorClassesExamCounts }) => {
      getMajorClassesExamCounts(majorId)
        .then(res => setClassesData(res.classes))
        .catch(console.error)
        .finally(() => setIsLoading(false));
    });
  }, [majorId]);

  // 计算总人数和总班级数
  const totalStudents = classesData?.reduce((s, c) => s + (c.student_count ?? 0), 0) ?? 0;
  const totalClasses = classesData?.length ?? 0;
  const totalExams = classesData?.reduce((s, c) => s + (c.exam_count ?? 0), 0) ?? 0;

  return (
    <>
      <div className="flex items-center justify-between mb-5">
        <h3 className="font-display text-lg font-medium text-[#1F2328] dark:text-[#E6EDF3]">{name}</h3>
        <button onClick={onClose} className="w-8 h-8 rounded-lg flex items-center justify-center hover:bg-[#F9FAFB] dark:bg-[#21262D]"><X size={16} className="text-[#8C959F] dark:text-[#8B949E]" /></button>
      </div>
      <div className="glass-card rounded-xl p-4 mb-5 flex items-center gap-4">
        <div className="w-10 h-10 rounded-xl bg-[#D4A373]/10 flex items-center justify-center"><Award size={18} className="text-[#D4A373]" /></div>
        <div>
          <div className="text-sm font-medium text-[#1F2328] dark:text-[#E6EDF3]">{name}</div>
          <div className="text-xs text-[#8C959F] dark:text-[#8B949E]">
            班级: {totalClasses} 个 | 总人数: {totalStudents} 人 | 考试: {totalExams} 场
          </div>
        </div>
      </div>
      <div className="glass-card rounded-2xl p-4">
        <h4 className="text-sm font-medium text-[#1F2328] dark:text-[#E6EDF3] mb-3">班级列表 ({totalClasses} 个)</h4>
        {isLoading ? (
          <div className="space-y-2 animate-pulse">
            {[1,2,3].map(i => <div key={i} className="h-12 bg-[#F3F4F6] dark:bg-[#30363D] rounded-lg" />)}
          </div>
        ) : totalClasses === 0 || !classesData ? (
          <p className="text-sm text-[#C8CDD3] dark:text-[#484F58] py-4 text-center">暂无班级数据。</p>
        ) : (
          <table className="w-full text-xs">
            <thead>
              <tr className="bg-[#F9FAFB] dark:bg-[#21262D]/80">
                <th className="px-2 py-2 text-left font-medium text-[#8C959F] dark:text-[#8B949E]">年级</th>
                <th className="px-2 py-2 text-left font-medium text-[#8C959F] dark:text-[#8B949E]">班级</th>
                <th className="px-2 py-2 text-left font-medium text-[#8C959F] dark:text-[#8B949E]">班级人数</th>
                <th className="px-2 py-2 text-left font-medium text-[#8C959F] dark:text-[#8B949E]">考试数量</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#F3F4F6]">
              {classesData.map((cls, i) => {
                const gradeLabel = cls.grade === 1 ? '大一' : cls.grade === 2 ? '大二' : cls.grade === 3 ? '大三' : cls.grade === 4 ? '大四' : `${cls.grade}级`;
                return (
                  <tr key={i} className="data-table-row">
                    <td className="px-2 py-2 text-[#8C959F] dark:text-[#8B949E]">{gradeLabel}</td>
                    <td className="px-2 py-2 text-[#1F2328] dark:text-[#E6EDF3] font-medium">{cls.class_name}</td>
                    <td className="px-2 py-2 text-[#1F2328] dark:text-[#E6EDF3]">{cls.student_count} 人</td>
                    <td className="px-2 py-2 text-[#1F2328] dark:text-[#E6EDF3]">{cls.exam_count} 场</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>
    </>
  );
}
