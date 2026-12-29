import { useState, useRef, useEffect, useMemo } from 'react';
import {
  Play,
  Settings,
  Cpu,
  Save,
  Clock,
  BookOpen,
  Users,
  Building2,
  BarChart3,
  ChevronDown,
  Search,
  AlertTriangle,
  Loader2,
  ChevronRight,
  X,
  MapPin,
  GraduationCap,
  User,
  Info,
} from 'lucide-react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import EngineNotes from '@/components/EngineNotes';
import { readDraftReview, validationLabel } from '@/api/validation';
import { requestError } from '@/api/client';
import { getCourses } from '@/api/courses';
import { runScheduler, getSchedulerConfig, saveSchedulerConfig, type SchedulerRunResponse } from '@/api/scheduler';
import { getExamOverviewMatrix, getScheduleVersions, type OverviewMatrixResponse } from '@/api/results';
import { generateTimeSlots, getTimeSlots } from '@/api/timeSlots';
import { useSchedulerStatus } from '@/hooks/useScheduler';
import type { Course } from '@/types';

export default function SchedulerView() {
  // 排考配置状态
  const [config, setConfig] = useState({
    strategy: 'all' as 'all' | 'public_only' | 'major_only',
    fixedProctorsPerRoom: 2,
    maxProctorDays: 3,
    noCrossDay: true,
    examStartDate: '',
    examWeeks: 1,
  });
  const [selectedCourses, setSelectedCourses] = useState<number[]>([]);
  const [isRunning, setIsRunning] = useState(false);
  const [logs, setLogs] = useState<string[]>([]);
  const [showResults, setShowResults] = useState(false);
  const [showDetailModal, setShowDetailModal] = useState(false);
  const [filterText, setFilterText] = useState('');
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [jobId, setJobId] = useState<string | null>(null);
  const [dateError, setDateError] = useState(false);
  const [dateShake, setDateShake] = useState(false);
  const [errorDialog, setErrorDialog] = useState<{ open: boolean; title: string; message: string }>({
    open: false,
    title: '',
    message: '',
  });
  const logEndRef = useRef<HTMLDivElement>(null);
  const queryClient = useQueryClient();

  // 高级配置状态
  const [advancedConfig, setAdvancedConfig] = useState<{
    patrol_teacher_count_per_slot_pair: number;
    enable_max_days_constraint: boolean;
    ab_major_preference: boolean;
    ab_major_tolerance: number;
  }>({
    patrol_teacher_count_per_slot_pair: 2,
    enable_max_days_constraint: true,
    ab_major_preference: false,
    ab_major_tolerance: 0.15,
  });

  // 获取课程列表
  const { data: coursesData, isLoading: coursesLoading } = useQuery({
    queryKey: ['courses', 'all'],
    queryFn: () => getCourses({ all: true, page_size: 1000 }),
  });

  // 获取排考配置
  const { data: serverConfig } = useQuery({
    queryKey: ['scheduler', 'config'],
    queryFn: getSchedulerConfig,
  });

  // 保存配置 mutation
  const saveConfigMutation = useMutation({
    mutationFn: saveSchedulerConfig,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['scheduler', 'config'] });
      toast.success('配置已保存');
    },
    onError: (error) => {
      toast.error(requestError(error, '保存失败'));
    },
  });

  const [schedulerResult, setSchedulerResult] = useState<SchedulerRunResponse['result']>(null);

  // 监听版本列表变化，当版本被删除时清除 schedulerResult
  const { data: versionsData } = useQuery({
    queryKey: ['scheduleVersions'],
    queryFn: getScheduleVersions,
  });

  // 预加载时段数据，用于自动推断日期
  const { data: timeSlotsData } = useQuery({
    queryKey: ['timeSlots'],
    queryFn: getTimeSlots,
  });

  useEffect(() => {
    // 当版本列表为空时，清除 schedulerResult 并刷新课程列表
    if (versionsData && versionsData.length === 0) {
      setSchedulerResult(null);
      setShowResults(false);
      // 刷新课程列表（排考状态可能变化）
      queryClient.invalidateQueries({ queryKey: ['courses'] });
    } else if (versionsData && schedulerResult) {
      // 检查当前 schedulerResult 的 version_id 是否还在版本列表中
      const versionExists = versionsData.some((v: any) => v.id === schedulerResult.version_id);
      if (!versionExists) {
        setSchedulerResult(null);
        setShowResults(false);
      }
    }
  }, [versionsData]);

  // 自动推断日期：当有生成时段且日期未设置时，自动填充最早日期
  useEffect(() => {
    if (timeSlotsData && timeSlotsData.length > 0 && !config.examStartDate) {
      const generated = timeSlotsData.filter((ts) => ts.examDate);
      if (generated.length > 0) {
        const dates = generated.map((ts) => ts.examDate).filter(Boolean) as string[];
        if (dates.length > 0) {
          const minDate = dates.sort()[0];
          const weeks = Math.max(1, Math.floor(generated.length / 20));
          setConfig((prev) => ({ ...prev, examStartDate: minDate, examWeeks: weeks }));
        }
      }
    }
  }, [timeSlotsData]);
  
  const updateJob = (status: SchedulerRunResponse) => {
    if (status.status === 'pending' || status.status === 'running') {
      setJobId(status.job_id);
      return;
    }
    setJobId(null);
    setIsRunning(false);
    const result = status.result;
    if (status.status === 'failed' || !result) {
      setShowResults(false);
      setSchedulerResult(null);
      setErrorDialog({ open: true, title: '排考失败', message: status.error || '未收到排考结果。' });
      return;
    }
    setShowResults(true);
    setSchedulerResult(result);
    const label = validationLabel(readDraftReview(result).status);
    setLogs(prev => [...prev, `[${new Date().toLocaleTimeString()}] 已保存草稿 ${result.version_no}，${label}。`]);
    queryClient.invalidateQueries({ queryKey: ['scheduleVersions'] });
  };

  useSchedulerStatus(jobId || undefined, updateJob);

  // 当获取到服务器配置时，更新表单
  useEffect(() => {
    if (serverConfig) {
      setConfig((prev) => ({
        ...prev,
        fixedProctorsPerRoom: serverConfig.fixed_teachers_per_room || 1,
        maxProctorDays: serverConfig.max_days || 3,
        noCrossDay: serverConfig.enable_day_continuity_constraint ?? true,
      }));
      setAdvancedConfig({
        patrol_teacher_count_per_slot_pair: serverConfig.patrol_teacher_count_per_slot_pair || 2,
        enable_max_days_constraint: serverConfig.enable_max_days_constraint ?? true,
        ab_major_preference: serverConfig.ab_major_preference ?? false,
        ab_major_tolerance: serverConfig.ab_major_tolerance ?? 0.15,
      });
    }
  }, [serverConfig]);

  // 转换后端数据为前端格式
  const courses: Course[] = (coursesData?.items || []).map((c) => ({
    ...c,
    // 后端 course_type (public/major) -> 前端 type (公共课/专业课)
    type: c.course_type === 'public' ? '公共课' : '专业课',
    // 后端 student_count -> 前端 studentCount
    studentCount: c.student_count || 0,
  }));

  // 已排考课程 ID 集合（基于 schedule_status）
  const scheduledCourseIds = new Set<number>(
    courses.filter((c) => c.schedule_status === 'scheduled').map((c) => c.id)
  );

  useEffect(() => {
    logEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [logs]);

  // 生成时段 mutation
  const generateSlotsMutation = useMutation({
    mutationFn: () => generateTimeSlots(config.examStartDate, config.examWeeks),
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ['timeSlots'] });
      toast.success(`已生成或复用 ${data.length} 个考试时段`);
    },
    onError: (error: any) => {
      toast.error(requestError(error, '生成时段失败'));
    },
  });

  // 开始排考
  const runSchedulerMutation = useMutation({
    mutationFn: runScheduler,
    onSuccess: updateJob,
    onError: (error: any) => {
      setIsRunning(false);
      setShowResults(false);
      setSchedulerResult(null);
      const msg = requestError(error, '排考请求未完成，请先在结果页核对是否生成草稿。');
      setErrorDialog({
        open: true,
        title: '排考失败',
        message: msg,
      });
    },
  });

  const validateDate = (): boolean => {
    if (!config.examStartDate) {
      setDateError(true);
      setDateShake(true);
      setTimeout(() => setDateShake(false), 500);
      toast.error('请先选择考试起始日期');
      return false;
    }
    const d = new Date(config.examStartDate);
    if (d.getUTCDay() !== 1) {
      setDateError(true);
      setDateShake(true);
      setTimeout(() => setDateShake(false), 500);
      toast.error('考试起始日期必须是周一');
      return false;
    }
    setDateError(false);
    return true;
  };

  const handleStart = async () => {
    if (selectedCourses.length === 0) {
      toast.warning('请先选择要排考的课程');
      return;
    }
    if (!validateDate()) {
      return;
    }

    if (advancedConfig.patrol_teacher_count_per_slot_pair !== serverConfig?.patrol_teacher_count_per_slot_pair
      || advancedConfig.ab_major_preference !== serverConfig?.ab_major_preference
      || advancedConfig.ab_major_tolerance !== serverConfig?.ab_major_tolerance) {
      toast.warning('请先保存已修改的巡考人数和 AB 卷配置。');
      return;
    }
    setIsRunning(true);
    setLogs([`[${new Date().toLocaleTimeString()}] 正在确认考试时段并生成草稿…`]);
    setShowResults(false);
    setSchedulerResult(null);
    // 相同参数复用原时段。即使已加载日历也要由服务端核对，避免按旧日期排考。
    try {
      await generateTimeSlots(config.examStartDate, config.examWeeks);
      queryClient.invalidateQueries({ queryKey: ['timeSlots'] });
    } catch (error) {
      setIsRunning(false);
      setErrorDialog({
        open: true,
        title: '无法确认考试时段',
        message: requestError(error, '请检查起始日期和考试周数。'),
      });
      return;
    }
    // 使用点击时的课程和参数，避免等待时段核对期间的界面改动改变本次范围。
    runSchedulerMutation.mutate({
      course_ids: selectedCourses,
      strategy: config.strategy === 'all' ? 'full' : config.strategy,
      fixed_teachers_per_room: config.fixedProctorsPerRoom as 1 | 2,
      enable_max_days_constraint: advancedConfig.enable_max_days_constraint,
      enable_day_continuity_constraint: config.noCrossDay,
      max_days: config.maxProctorDays,
      exam_start_date: config.examStartDate,
      exam_weeks: config.examWeeks,
    });
  };

  const handleSaveConfig = () => {
    saveConfigMutation.mutate({
      patrol_group_rules: serverConfig?.patrol_group_rules,
      classroom_priority_rules: serverConfig?.classroom_priority_rules,
      fixed_teachers_per_room: config.fixedProctorsPerRoom,
      patrol_teacher_count_per_slot_pair: advancedConfig.patrol_teacher_count_per_slot_pair,
      enable_max_days_constraint: advancedConfig.enable_max_days_constraint,
      enable_day_continuity_constraint: config.noCrossDay,
      max_days: config.maxProctorDays,
      exam_start_date: config.examStartDate || undefined,
      exam_weeks: config.examWeeks,
      ab_major_preference: advancedConfig.ab_major_preference,
      ab_major_tolerance: advancedConfig.ab_major_tolerance,
    });
  };

  const handleGenerateSlots = () => {
    if (!config.examStartDate) {
      toast.warning('请先选择考试起始日期');
      return;
    }
    generateSlotsMutation.mutate();
  };

  const filteredCourses = courses.filter((c) =>
    c.name.toLowerCase().includes(filterText.toLowerCase()) ||
    c.code?.toLowerCase().includes(filterText.toLowerCase())
  );

  const toggleCourse = (id: number) => {
    setSelectedCourses((prev) =>
      prev.includes(id) ? prev.filter((c) => c !== id) : [...prev, id]
    );
  };

  const toggleAll = () => {
    if (selectedCourses.length === filteredCourses.length) {
      setSelectedCourses([]);
    } else {
      setSelectedCourses(filteredCourses.map((c) => c.id));
    }
  };

  return (
    <div className="page-container px-4 md:px-6">
      <div className="max-w-[1400px] mx-auto">
        {/* Header */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between mb-4 md:mb-6 gap-3">
          <div className="flex items-center gap-3">
            <Cpu size={22} className="text-[#D4A373]" />
            <h1 className="font-display text-xl md:text-2xl font-semibold text-[#1F2328] dark:text-[#E6EDF3]">
              智能排考引擎
            </h1>
          </div>
          <span className="status-badge-info self-start sm:self-auto">
            <Settings size={12} />
            仅生成草稿 · 暂停发布
          </span>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-[1.2fr_1fr] gap-4 md:gap-6">
          {/* Left: Config Panel */}
          <div className="space-y-5">
            <div className="glass-card rounded-3xl p-6">
              <h2 className="font-display text-base font-medium text-[#1F2328] dark:text-[#E6EDF3] mb-5 flex items-center gap-2">
                <Settings size={16} className="text-[#D4A373]" />
                排考配置
              </h2>

              <div className="space-y-5">
                <div>
                  <label className="block text-sm text-[#8C959F] dark:text-[#8B949E] mb-2">排考策略</label>
                  <div className="relative">
                    <select
                      value={config.strategy}
                      onChange={(e) => setConfig({ ...config, strategy: e.target.value as typeof config.strategy })}
                      className="form-input-glass rounded-xl appearance-none w-full pr-10"
                    >
                      <option value="all">全部已选课程</option>
                      <option value="public_only">已选课程中的公共课</option>
                      <option value="major_only">已选课程中的专业课</option>
                    </select>
                    <ChevronDown size={14} className="absolute right-3 top-1/2 -translate-y-1/2 text-[#C8CDD3] dark:text-[#484F58] pointer-events-none" />
                  </div>
                </div>

                <div>
                  <label className="block text-sm text-[#8C959F] dark:text-[#8B949E] mb-2">考试起始日期</label>
                  <input
                    type="date"
                    value={config.examStartDate}
                    onChange={(e) => {
                      setConfig({ ...config, examStartDate: e.target.value });
                      setDateError(false);
                    }}
                    className={`form-input-glass rounded-xl w-full transition-all ${
                      dateError ? 'border-red-400 dark:border-red-500 ring-2 ring-red-200 dark:ring-red-900/50' : ''
                    } ${dateShake ? 'animate-shake' : ''}`}
                  />
                  {dateError && (
                    <p className="mt-1 text-xs text-red-500">起始日期必须是周一</p>
                  )}
                </div>

                <div className="flex gap-3">
                  <div className="flex-1">
                    <label className="block text-sm text-[#8C959F] dark:text-[#8B949E] mb-2">考试周数</label>
                    <div className="relative">
                      <select
                        value={config.examWeeks}
                        onChange={(e) => setConfig({ ...config, examWeeks: Number(e.target.value) })}
                        className="form-input-glass rounded-xl appearance-none w-full pr-10"
                      >
                        {[1, 2, 3, 4].map((n) => (
                          <option key={n} value={n}>{n} 周</option>
                        ))}
                      </select>
                      <ChevronDown size={14} className="absolute right-3 top-1/2 -translate-y-1/2 text-[#C8CDD3] pointer-events-none" />
                    </div>
                  </div>
                  <div className="flex-1 flex items-end">
                    <button
                      onClick={handleGenerateSlots}
                      disabled={isRunning || generateSlotsMutation.isPending || !config.examStartDate}
                      className="w-full flex items-center justify-center gap-2 px-4 py-2.5 bg-white/60 dark:bg-[#21262D]/80 hover:bg-[#D4A373]/10 text-[#8C959F] dark:text-[#8B949E] hover:text-[#D4A373] rounded-xl text-sm font-medium transition-all disabled:opacity-50"
                    >
                      {generateSlotsMutation.isPending ? (
                        <Loader2 size={14} className="animate-spin" />
                      ) : (
                        <Clock size={14} />
                      )}
                      生成或复用
                    </button>
                  </div>
                </div>
                <p className="text-xs text-[#8C959F] dark:text-[#8B949E]">
                  相同日期、周数和模板将复用原时段。已有日历时不能覆盖，生成草稿前会再次核对。
                </p>
                <div>
                  <label className="block text-sm text-[#8C959F] dark:text-[#8B949E] mb-2">每教室固定监考人数</label>
                  <div className="flex gap-3">
                    {[1, 2].map((n) => (
                      <button
                        key={n}
                        onClick={() => setConfig({ ...config, fixedProctorsPerRoom: n })}
                        className={`flex-1 py-2.5 rounded-xl text-sm font-medium transition-all ${
                          config.fixedProctorsPerRoom === n
                            ? 'bg-[#D4A373] text-white shadow-lg shadow-[#D4A373]/20'
                            : 'bg-white/60 dark:bg-[#21262D]/80 text-[#8C959F] dark:text-[#8B949E] hover:bg-[#D4A373]/10 hover:text-[#D4A373]'
                        }`}
                      >
                        {n} 人
                      </button>
                    ))}
                  </div>
                </div>

                <div>
                  <label className="block text-sm text-[#8C959F] dark:text-[#8B949E] mb-2">最大监考天数</label>
                  <div className="flex items-center gap-3">
                    <div className="relative flex-1">
                      <select
                        value={config.maxProctorDays}
                        onChange={(e) => setConfig({ ...config, maxProctorDays: Number(e.target.value) })}
                        className="form-input-glass rounded-xl appearance-none w-full pr-10"
                      >
                        {[1, 2, 3, 4, 5].map((n) => (
                          <option key={n} value={n}>{n} 天</option>
                        ))}
                      </select>
                      <ChevronDown size={14} className="absolute right-3 top-1/2 -translate-y-1/2 text-[#C8CDD3] pointer-events-none" />
                    </div>
                    <label className="flex items-center gap-2 cursor-pointer group shrink-0">
                      <div className="relative">
                        <input
                          type="checkbox"
                          checked={advancedConfig.enable_max_days_constraint}
                          onChange={(e) => setAdvancedConfig({
                            ...advancedConfig,
                            enable_max_days_constraint: e.target.checked,
                          })}
                          className="sr-only peer"
                        />
                        <div className="w-11 h-6 bg-[#E5E7EB] dark:bg-[#30363D] rounded-full peer transition-all peer-checked:bg-[#D4A373]" />
                        <div className="absolute left-1 top-1 w-4 h-4 bg-white rounded-full transition-transform peer-checked:translate-x-5" />
                      </div>
                      <span className="text-sm text-[#8C959F] dark:text-[#8B949E] group-hover:text-[#D4A373] transition-colors whitespace-nowrap">
                        启用约束
                      </span>
                    </label>
                  </div>
                  <p className="mt-1.5 flex items-start gap-1 text-xs text-[#8C959F] dark:text-[#8B949E]">
                    <Info size={12} className="shrink-0 mt-0.5" />
                  引擎可能放宽天数，跨周和巡考天数需另行核对。
                  </p>
                </div>

                <label className="flex items-center gap-3 cursor-pointer group">
                  <div className="relative">
                    <input
                      type="checkbox"
                      checked={config.noCrossDay}
                      onChange={(e) => setConfig({ ...config, noCrossDay: e.target.checked })}
                      className="sr-only peer"
                    />
                    <div className="w-11 h-6 bg-[#E5E7EB] dark:bg-[#30363D] rounded-full peer transition-all peer-checked:bg-[#D4A373]" />
                    <div className="absolute left-1 top-1 w-4 h-4 bg-white rounded-full transition-transform peer-checked:translate-x-5" />
                  </div>
                  <span className="text-sm text-[#1F2328] dark:text-[#E6EDF3] group-hover:text-[#D4A373] transition-colors">
                    尽量不跨天排监考
                  </span>
                </label>

                {/* 高级配置折叠 */}
                <div className="border-t border-[#F3F4F6] dark:border-[#30363D] pt-4">
                  <button
                    onClick={() => setShowAdvanced(!showAdvanced)}
                    className="flex items-center gap-2 text-sm text-[#8C959F] dark:text-[#8B949E] hover:text-[#D4A373] transition-colors"
                  >
                    <ChevronRight
                      size={14}
                      className={`transition-transform ${showAdvanced ? 'rotate-90' : ''}`}
                    />
                    高级配置
                  </button>

                  {showAdvanced && (
                    <div className="mt-4 space-y-4 pl-4 border-l-2 border-[#D4A373]/20">
                      <div>
                        <label className="block text-sm text-[#8C959F] dark:text-[#8B949E] mb-2">
                        每半天流动监考人数
                        </label>
                        <div className="relative">
                          <select
                            value={advancedConfig.patrol_teacher_count_per_slot_pair}
                            onChange={(e) => setAdvancedConfig({
                              ...advancedConfig,
                              patrol_teacher_count_per_slot_pair: Number(e.target.value),
                            })}
                            className="form-input-glass rounded-xl appearance-none w-full pr-10"
                          >
                            {[1, 2, 3, 4, 5].map((n) => (
                              <option key={n} value={n}>{n} 人</option>
                            ))}
                          </select>
                          <ChevronDown size={14} className="absolute right-3 top-1/2 -translate-y-1/2 text-[#C8CDD3] pointer-events-none" />
                        </div>
                      </div>

                      {/* AB卷同专业集中 */}
                      <div className="flex items-center justify-between">
                        <label className="text-sm text-[#8C959F] dark:text-[#8B949E]">
                          AB卷同专业集中
                          <span className="block text-xs text-[#C8CDD3]">相同专业尽量考同一种试卷</span>
                        </label>
                        <div className="relative">
                          <input
                            type="checkbox"
                            checked={advancedConfig.ab_major_preference}
                            onChange={(e) => setAdvancedConfig({
                              ...advancedConfig,
                              ab_major_preference: e.target.checked,
                            })}
                            className="sr-only peer"
                          />
                          <div className="w-11 h-6 bg-[#E5E7EB] dark:bg-[#30363D] rounded-full peer transition-all peer-checked:bg-[#D4A373]" />
                          <div className="absolute left-0.5 top-0.5 w-5 h-5 bg-white rounded-full shadow transition-transform peer-checked:translate-x-5" />
                        </div>
                      </div>

                      {advancedConfig.ab_major_preference && (
                        <div>
                          <label className="block text-sm text-[#8C959F] dark:text-[#8B949E] mb-2">
                            人数均衡容忍度
                            <span className="text-xs text-[#C8CDD3] ml-2">
                              当前: {(advancedConfig.ab_major_tolerance * 100).toFixed(0)}%
                            </span>
                          </label>
                          <input
                            type="range"
                            min={5}
                            max={50}
                            step={5}
                            value={Math.round(advancedConfig.ab_major_tolerance * 100)}
                            onChange={(e) => setAdvancedConfig({
                              ...advancedConfig,
                              ab_major_tolerance: Number(e.target.value) / 100,
                            })}
                            className="w-full accent-[#D4A373]"
                          />
                          <div className="flex justify-between text-xs text-[#C8CDD3] mt-1">
                            <span>5%</span>
                            <span>50%</span>
                          </div>
                        </div>
                      )}
                    </div>
                  )}
                </div>

                <div className="flex gap-3 pt-2">
                  <button
                    onClick={handleSaveConfig}
                    disabled={!serverConfig || isRunning || saveConfigMutation.isPending}
                    className="flex-1 flex items-center justify-center gap-2 px-4 py-2.5 bg-white/60 dark:bg-[#21262D]/80 hover:bg-[#D4A373]/10 text-[#8C959F] dark:text-[#8B949E] hover:text-[#D4A373] rounded-xl text-sm font-medium transition-all disabled:opacity-50"
                  >
                    {saveConfigMutation.isPending ? (
                      <Loader2 size={14} className="animate-spin" />
                    ) : (
                      <Save size={14} />
                    )}
                    保存配置
                  </button>
                  <button
                    onClick={handleStart}
                    disabled={!serverConfig || generateSlotsMutation.isPending || saveConfigMutation.isPending || isRunning || selectedCourses.length === 0 || runSchedulerMutation.isPending}
                    className="flex-[2] btn-amber flex items-center justify-center gap-2 disabled:opacity-50 disabled:cursor-not-allowed"
                  >
                    {runSchedulerMutation.isPending ? (
                      <Loader2 size={14} className="animate-spin" />
                    ) : (
                      <Play size={14} />
                    )}
                    {isRunning ? '排考进行中...' : '生成排考草稿'}
                  </button>
                </div>
              </div>
            </div>

            {/* Progress Panel */}
            {(isRunning || showResults) && (
              <div className="glass-card rounded-3xl p-6 transition-all duration-500">
                <h2 className="font-display text-base font-medium text-[#1F2328] dark:text-[#E6EDF3] mb-4 flex items-center gap-2">
                  <Clock size={16} className="text-[#D4A373]" />
                  排考进度
                </h2>


                {/* Log Area */}
                <div
                  className="mt-4 bg-[#1F2328] rounded-2xl p-4 overflow-y-auto font-mono text-xs"
                  style={{ maxHeight: 200 }}
                >
                  {logs.map((log, i) => (
                    <div
                      key={i}
                      className={`mb-1 ${
                        log.includes('冲突') || log.includes('Error')
                          ? 'text-[#C27A63]'
                          : log.includes('完成')
                          ? 'text-[#6B9B8A]'
                          : 'text-[#8C959F] dark:text-[#8B949E]'
                      }`}
                    >
                      <span className="text-[#C8CDD3] dark:text-[#484F58]/50">{log.slice(0, 10)}</span>
                      <span className="ml-2">{log.slice(11)}</span>
                    </div>
                  ))}
                  <div ref={logEndRef} />
                </div>

              </div>
            )}
          </div>

          {/* Right: Course Selection + Results */}
          <div className="space-y-5">
            {/* Course Selection */}
            {!showResults && (
              <div className="glass-card rounded-3xl overflow-hidden flex flex-col" style={{ maxHeight: 600 }}>
                <div className="px-6 py-4 border-b border-[#F3F4F6] dark:border-[#30363D]">
                  <div className="flex items-center justify-between mb-3">
                    <h2 className="font-display text-base font-medium text-[#1F2328] dark:text-[#E6EDF3] flex items-center gap-2">
                      <BookOpen size={16} className="text-[#D4A373]" />
                      选择排考课程
                    </h2>
                    <span className="text-xs text-[#8C959F] dark:text-[#8B949E]">
                      已选 {selectedCourses.length} / {courses.length}
                    </span>
                  </div>
                  <div className="flex gap-2">
                    <div className="relative flex-1">
                      <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-[#C8CDD3] dark:text-[#484F58]" />
                      <input
                        type="text"
                        value={filterText}
                        onChange={(e) => setFilterText(e.target.value)}
                        placeholder="搜索课程..."
                        className="form-input-glass pl-9 pr-4 py-2 rounded-xl text-sm w-full"
                      />
                    </div>
                    <button
                      onClick={toggleAll}
                      className="px-3 py-2 text-xs text-[#8C959F] dark:text-[#8B949E] hover:text-[#D4A373] bg-white/60 dark:bg-[#21262D]/80 hover:bg-[#D4A373]/5 rounded-xl transition-all"
                    >
                      {selectedCourses.length === filteredCourses.length ? '取消全选' : '全选'}
                    </button>
                  </div>
                </div>

                  <div className="flex-1 overflow-y-auto">
                    {coursesLoading ? (
                      <div className="flex items-center justify-center py-12">
                        <Loader2 className="w-6 h-6 animate-spin text-[#D4A373]" />
                        <span className="ml-2 text-sm text-[#8C959F]">加载中...</span>
                      </div>
                    ) : (
                      <table className="w-full">
                        <tbody className="divide-y divide-[#F3F4F6]">
                          {filteredCourses.map((course) => (
                            <tr
                              key={course.id}
                              onClick={() => toggleCourse(course.id)}
                              className={`data-table-row cursor-pointer ${
                                selectedCourses.includes(course.id) ? 'bg-[#D4A373]/5' : ''
                              }`}
                            >
                              <td className="px-6 py-2.5 w-10">
                                <input
                                  type="checkbox"
                                  checked={selectedCourses.includes(course.id)}
                                  onChange={() => {}}
                                  className="rounded border-[#C8CDD3] dark:border-[#484F58] text-[#D4A373] focus:ring-[#D4A373]/20"
                                />
                              </td>
                              <td className="px-2 py-2.5 text-sm text-[#1F2328] dark:text-[#E6EDF3]">{course.name}</td>
                              <td className="px-2 py-2.5">
                                <span
                                  className={`inline-flex px-2 py-0.5 rounded-full text-xs font-medium ${
                                    course.type === '公共课'
                                      ? 'bg-[#6395C3]/10 text-[#6395C3]'
                                      : 'bg-[#D4A373]/10 text-[#D4A373]'
                                  }`}
                                >
                                  {course.type}
                                </span>
                              </td>
                              <td className="px-4 py-2.5 text-xs text-[#8C959F] dark:text-[#8B949E]">{course.studentCount}人</td>
                              <td className="px-4 py-2.5">
                                <span className={`inline-flex px-2 py-0.5 rounded-full text-[10px] font-medium ${
                                  scheduledCourseIds.has(course.id)
                                    ? 'bg-[#6B9B8A]/10 text-[#6B9B8A]'
                                    : 'bg-[#C27A63]/10 text-[#C27A63]'
                                }`}>
                                  {scheduledCourseIds.has(course.id) ? '已排' : '未排'}
                                </span>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    )}
                  </div>
              </div>
            )}

            {/* Results Panel */}
            {showResults && schedulerResult && (
              <div className="glass-card rounded-3xl p-6 space-y-5" aria-live="polite">
                <h2 className="font-display text-base font-medium">排考草稿 {schedulerResult.version_no}</h2>
                <p className="text-sm">
                  {schedulerResult.success ? '引擎已完成计算' : '引擎报告排考异常，可能存在缺项'}。
                  已安排 {schedulerResult.exams_scheduled} 门课程，用时 {schedulerResult.solve_time}。
                </p>
                <EngineNotes review={readDraftReview(schedulerResult)} />

                {/* Result Actions */}
                <div className="flex gap-3">
                  <button
                    className="flex-1 btn-amber text-sm flex items-center justify-center gap-2"
                    onClick={() => setShowDetailModal(true)}
                  >
                    <BarChart3 size={14} />
                    查看详细结果
                  </button>
                  <button type="button" onClick={() => setShowResults(false)}
                    className="rounded-xl px-4 py-2 text-sm border border-current">
                    返回选课
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* 错误弹窗 */}
      {errorDialog.open && (
        <div className="fixed inset-0 z-50 flex items-center justify-center">
          <div className="absolute inset-0 bg-black/50 backdrop-blur-sm" onClick={() => setErrorDialog({ ...errorDialog, open: false })} />
          <div className="relative glass-card rounded-3xl p-6 w-[420px] max-w-[90vw]">
            <div className="flex items-center gap-2 mb-4">
              <div className="w-8 h-8 rounded-full bg-[#C27A63]/10 flex items-center justify-center">
                <AlertTriangle size={16} className="text-[#C27A63]" />
              </div>
              <h3 className="font-display text-lg font-medium text-[#1F2328] dark:text-[#E6EDF3]">
                {errorDialog.title}
              </h3>
            </div>
            <p className="text-sm text-[#8C959F] dark:text-[#8B949E] mb-6 leading-relaxed">
              {errorDialog.message}
            </p>
            <button
              onClick={() => setErrorDialog({ ...errorDialog, open: false })}
              className="w-full px-4 py-2.5 bg-[#D4A373] hover:bg-[#c49463] text-white rounded-xl text-sm font-medium transition-all"
            >
              知道了
            </button>
          </div>
        </div>
      )}

      {/* 详细结果对话框 */}
      <ScheduleDetailModal
        open={showDetailModal}
        onClose={() => setShowDetailModal(false)}
        result={schedulerResult}
      />
    </div>
  );
}

// 详细结果对话框组件
function ScheduleDetailModal({ open, onClose, result }: {
  open: boolean;
  onClose: () => void;
  result: SchedulerRunResponse['result'];
}) {
  const versionId = result?.version_id;
  const [expandedSlots, setExpandedSlots] = useState<Set<string>>(new Set());

  const { data: matrixData, isLoading } = useQuery<OverviewMatrixResponse>({
    queryKey: ['scheduleDetailMatrix', versionId],
    queryFn: () => getExamOverviewMatrix(versionId),
    enabled: open && Boolean(versionId),
  });

  // 按日期和时段组织数据
  const slotsData = useMemo(() => {
    if (!matrixData?.matrix) return [];

    const slots: Array<{
      key: string;
      dayName: string;
      slotCode: string;
      timeRange: string;
      dateLabel?: string;
      exams: Array<{
        courseName: string;
        courseType: string;
        examLabel: string;
        classroomName: string;
        capacity: number;
        totalStudents: number;
        classNames: string[];
        teacherNames: string[];
      }>;
    }> = [];

    const slotOrder = ['T1', 'T2', 'T3', 'T4'];
    // 矩阵键现在是 ISO 日期字符串，按字典序排序即日期序
    const dateKeys = Object.keys(matrixData.matrix).sort();

    dateKeys.forEach((dateKey) => {
      const dayData = matrixData.matrix[dateKey];
      if (!dayData) return;
      slotOrder.forEach((slot) => {
        const exams = dayData[slot] || [];
        if (exams.length > 0) {
          // 将所有考试按教室分组
          const classroomMap = new Map<string, any>();

          exams.forEach((exam: any) => {
            exam.classrooms?.forEach((cr: any) => {
              const key = cr.classroom_name;
              if (!classroomMap.has(key)) {
                // 筛选该教室的固定监考老师：role=fixed 且 classroom_name 匹配
                const fixedTeachers = (exam.teachers || [])
                  .filter((t: any) => t.role === 'fixed' && t.classroom_name === cr.classroom_name)
                  .map((t: any) => t.teacher_name);

                classroomMap.set(key, {
                  ...exam,
                  courseName: exam.course_name,
                  classroomName: cr.classroom_name,
                  capacity: cr.capacity,
                  totalStudents: cr.total_students,
                  classNames: cr.classes?.map((c: any) => c.class_name) || [],
                  teacherNames: fixedTeachers,
                });
              }
            });
          });

          const slotKey = `${dateKey}-${slot}`;
          const slotExams = Array.from(classroomMap.values()).sort((a, b) =>
            a.classroomName.localeCompare(b.classroomName, 'zh-CN')
          );

          // 从考试记录中提取 day_name 和 date_label
          const dayName = (exams as any)[0]?.day_name || '';
          const dateLabel = (exams as any)[0]?.date_label;

          slots.push({
            key: slotKey,
            dayName: `${dateLabel || dateKey} ${dayName}`.trim(),
            slotCode: slot,
            timeRange: slot,
            dateLabel,
            exams: slotExams,
          });
        }
      });
    });

    return slots;
  }, [matrixData]);

  const toggleSlot = (key: string) => {
    setExpandedSlots((prev) => {
      const next = new Set(prev);
      if (next.has(key)) {
        next.delete(key);
      } else {
        next.add(key);
      }
      return next;
    });
  };

  if (!open || !result) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      {/* Backdrop */}
      <div className="absolute inset-0 bg-black/50 backdrop-blur-sm" onClick={onClose} />

      {/* Modal */}
      <div className="relative w-full max-w-4xl max-h-[85vh] mx-4 glass-card rounded-3xl overflow-hidden flex flex-col">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-[#F3F4F6] dark:border-[#30363D]">
          <h2 className="font-display text-lg font-medium text-[#1F2328] dark:text-[#E6EDF3]">
            排考草稿 {result.version_no} 明细
          </h2>
          <button
            onClick={onClose}
            className="p-2 rounded-lg hover:bg-[#F3F4F6] dark:hover:bg-[#30363D] transition-colors"
          >
            <X size={20} className="text-[#8C959F]" />
          </button>
        </div>

        {/* Content */}
        <div className="flex-1 overflow-y-auto p-6">
          <div className="mb-5"><EngineNotes review={readDraftReview(result)} /></div>
          {isLoading ? (
            <div className="flex items-center justify-center py-12 text-[#8C959F]">
              <Loader2 size={24} className="animate-spin mr-2" />
              加载中...
            </div>
          ) : slotsData.length === 0 ? (
            <div className="text-center py-12 text-[#8C959F]">暂无排考数据</div>
          ) : (
            <div className="space-y-3">
              {slotsData.map((slot) => {
                const isExpanded = expandedSlots.has(slot.key);
                return (
                  <div
                    key={slot.key}
                    className="glass-card rounded-2xl overflow-hidden"
                  >
                    {/* Slot Header */}
                    <button
                      onClick={() => toggleSlot(slot.key)}
                      className="w-full px-4 py-3 flex items-center justify-between hover:bg-[#F9FAFB] dark:hover:bg-[#21262D]/50 transition-colors"
                    >
                      <div className="flex items-center gap-3">
                        <span className="px-3 py-1 bg-[#D4A373]/10 text-[#D4A373] rounded-lg text-sm font-medium">
                          {slot.dateLabel ? `${slot.dateLabel} ` : ''}{slot.dayName} {slot.slotCode}
                        </span>
                        <span className="text-sm text-[#8C959F] dark:text-[#8B949E]">
                          {slot.exams.length} 场考试
                        </span>
                      </div>
                      <ChevronRight
                        size={16}
                        className={`text-[#8C959F] transition-transform ${isExpanded ? 'rotate-90' : ''}`}
                      />
                    </button>

                    {/* Slot Content */}
                    {isExpanded && (
                      <div className="border-t border-[#F3F4F6] dark:border-[#30363D]">
                        <table className="w-full text-sm">
                          <thead>
                            <tr className="bg-[#F9FAFB] dark:bg-[#21262D]/50">
                              <th className="px-4 py-2 text-left text-xs font-medium text-[#8C959F] dark:text-[#8B949E]">
                                <div className="flex items-center gap-1">
                                  <MapPin size={12} /> 教室
                                </div>
                              </th>
                              <th className="px-4 py-2 text-left text-xs font-medium text-[#8C959F] dark:text-[#8B949E]">
                                <div className="flex items-center gap-1">
                                  <BookOpen size={12} /> 课程
                                </div>
                              </th>
                              <th className="px-4 py-2 text-left text-xs font-medium text-[#8C959F] dark:text-[#8B949E]">
                                <div className="flex items-center gap-1">
                                  <GraduationCap size={12} /> 班级
                                </div>
                              </th>
                              <th className="px-4 py-2 text-left text-xs font-medium text-[#8C959F] dark:text-[#8B949E]">
                                <div className="flex items-center gap-1">
                                  <Users size={12} /> 人数/容量
                                </div>
                              </th>
                              <th className="px-4 py-2 text-left text-xs font-medium text-[#8C959F] dark:text-[#8B949E]">
                                <div className="flex items-center gap-1">
                                  <User size={12} /> 监考
                                </div>
                              </th>
                            </tr>
                          </thead>
                          <tbody>
                            {slot.exams.map((exam, idx) => (
                              <tr
                                key={idx}
                                className="border-t border-[#F3F4F6] dark:border-[#30363D] hover:bg-[#F9FAFB] dark:hover:bg-[#21262D]/30"
                              >
                                <td className="px-4 py-2.5">
                                  <span className="font-medium text-[#1F2328] dark:text-[#E6EDF3]">
                                    {exam.classroomName}
                                  </span>
                                </td>
                                <td className="px-4 py-2.5">
                                  <div className="flex items-center gap-2">
                                    <span className="text-[#1F2328] dark:text-[#E6EDF3]">
                                      {exam.courseName}
                                    </span>
                                    {exam.examLabel && (
                                      <span className="px-1.5 py-0.5 bg-[#6395C3]/10 text-[#6395C3] rounded text-[10px]">
                                        {exam.examLabel}
                                      </span>
                                    )}
                                  </div>
                                </td>
                                <td className="px-4 py-2.5">
                                  <div className="flex flex-wrap gap-1">
                                    {exam.classNames.slice(0, 3).map((name, i) => (
                                      <span
                                        key={i}
                                        className="px-2 py-0.5 bg-[#6B9B8A]/10 text-[#6B9B8A] rounded text-xs"
                                      >
                                        {name}
                                      </span>
                                    ))}
                                    {exam.classNames.length > 3 && (
                                      <span className="px-2 py-0.5 text-[#8C959F] text-xs">
                                        +{exam.classNames.length - 3}
                                      </span>
                                    )}
                                  </div>
                                </td>
                                <td className="px-4 py-2.5 text-[#1F2328] dark:text-[#E6EDF3]">
                                  <div className="flex items-center gap-1">
                                    <span>{exam.totalStudents}</span>
                                    <span className="text-[#8C959F]">/</span>
                                    <span className="text-[#8C959F]">{exam.capacity}</span>
                                  </div>
                                </td>
                                <td className="px-4 py-2.5">
                                  {exam.teacherNames && exam.teacherNames.length > 0 ? (
                                    <div className="flex flex-wrap gap-1">
                                      {exam.teacherNames.slice(0, 2).map((name, i) => (
                                        <span
                                          key={i}
                                          className="px-2 py-0.5 bg-[#9C81AF]/10 text-[#9C81AF] rounded text-xs"
                                        >
                                          {name}
                                        </span>
                                      ))}
                                      {exam.teacherNames.length > 2 && (
                                        <span className="px-2 py-0.5 text-[#8C959F] text-xs">
                                          +{exam.teacherNames.length - 2}
                                        </span>
                                      )}
                                    </div>
                                  ) : (
                                    <span className="text-[#8C959F]">-</span>
                                  )}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
