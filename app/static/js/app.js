/**
 * 考试排考系统 - 前端主逻辑
 * 技术栈: ES6+, Tailwind CSS, Font Awesome, Fetch API
 * 所有代码原生实现，无前端框架依赖
 */

const API_BASE = '/api';

// ==========================================
// 全局应用对象
// ==========================================
const App = {
  // 当前页面状态
  currentPage: 'dashboard',
  currentBaseDataType: 'teachers',
  currentResultView: 'overview',

  // 缓存数据
  cache: {
    teachers: null,
    classrooms: null,
    courses: null,
    classes: null,
    students: null,
    timeSlots: null,
    examOverview: null,
    versions: null,
    auditLogs: null,
  },

  // 分页状态
  pagination: {
    teachers: { page: 1, pageSize: 20, total: 0, search: '' },
    classrooms: { page: 1, pageSize: 20, total: 0, search: '' },
    courses: { page: 1, pageSize: 20, total: 0, search: '' },
    classes: { page: 1, pageSize: 20, total: 0, search: '' },
    students: { page: 1, pageSize: 20, total: 0, search: '' },
    majors: { page: 1, pageSize: 20, total: 0, search: '' },
    timeSlots: { page: 1, pageSize: 20, total: 0, search: '' },
    adjustments: { page: 1, pageSize: 20, total: 0, search: '' },
    auditLogs: { page: 1, pageSize: 20, total: 0 },
  },

  fieldDefs: {
    teachers: [
      { key: 'name', label: '姓名', required: true },
      { key: 'teacher_type', label: '类型', type: 'select', options: [{v:'full_time',t:'专任'},{v:'part_time',t:'兼职'}], required: true },
      { key: 'max_slots', label: '最大监考场次', type: 'number', required: true },
      { key: 'is_active', label: '是否启用', type: 'select', options: [{v:'true',t:'是'},{v:'false',t:'否'}] },
    ],
    classrooms: [
      { key: 'name', label: '教室名称', required: true },
      { key: 'capacity', label: '容量', type: 'number', required: true },
      { key: 'room_type', label: '类型', type: 'select', options: [{v:'regular',t:'普通教室'},{v:'lecture',t:'阶梯教室'}], required: true },
      { key: 'building', label: '楼栋' },
      { key: 'floor', label: '楼层', type: 'number' },
      { key: 'is_active', label: '是否启用', type: 'select', options: [{v:'true',t:'是'},{v:'false',t:'否'}] },
    ],
    courses: [
      { key: 'name', label: '课程名称', required: true },
      { key: 'course_type', label: '课程类型', type: 'select', options: [{v:'public',t:'公共课'},{v:'major',t:'专业课'}], required: true },
      { key: 'needs_ab', label: '是否需要AB卷', type: 'select', options: [{v:'true',t:'是'},{v:'false',t:'否'}], required: true },
      { key: 'dept_assigned_date', label: '公共课已分配日期(1-5)', type: 'number' },
      { key: 'dept_assigned_time_slot_id', label: '公共课已分配时段ID', type: 'number' },
      { key: 'is_active', label: '是否启用', type: 'select', options: [{v:'true',t:'是'},{v:'false',t:'否'}] },
    ],
    classes: [
      { key: 'name', label: '班级名称', required: true },
      { key: 'major_id', label: '专业ID', type: 'number', required: true },
      { key: 'grade', label: '年级(1-4)', type: 'number', required: true },
      { key: 'student_count', label: '学生人数', type: 'number' },
    ],
    students: [
      { key: 'student_no', label: '学号', required: true },
      { key: 'name', label: '姓名', required: true },
      { key: 'class_name', label: '班级名称', required: true },
      { key: 'grade', label: '年级(1-4)', type: 'number', required: true },
    ],
    majors: [
      { key: 'name', label: '专业名称', required: true },
    ],
    timeSlots: [
      { key: 'day_of_week', label: '星期', type: 'select', options: [{v:1,t:'一'},{v:2,t:'二'},{v:3,t:'三'},{v:4,t:'四'},{v:5,t:'五'}], required: true },
      { key: 'slot_code', label: '时段编码(T1-T4)', required: true },
      { key: 'start_time', label: '开始时间', required: true },
      { key: 'end_time', label: '结束时间', required: true },
      { key: 'is_continuous', label: '是否连续', type: 'select', options: [{v:'true',t:'是'},{v:'false',t:'否'}] },
    ],
  },

  identity: null,

  // 只有服务端返回终态才认为任务结束。每次提交或取消都会使更早的查询失效。
  scheduler: {
    courses: [],
    selectedCourses: new Set(),
    periods: [],
    job: null,
    pendingRequest: null,
    changing: '',
    reading: false,
    warning: '',
    generation: 0,
    timer: null,

    get active() { return ['pending', 'running'].includes(this.job?.status); },
    get blocked() { return !!(this.changing || this.active || this.reading || this.pendingRequest || this.warning); },

    render() {
      const el = id => document.getElementById(id);
      const job = this.job;
      const labels = {
        pending: '等待排考', running: '正在排考', cancelled: '任务已取消',
        failed: '排考失败', timed_out: '排考超时', completed: '排考完成',
        completed_with_violations: '排考完成，存在待核对问题',
      };
      const retry = this.pendingRequest && !this.changing;
      const label = job ? labels[job.status] : '';
      el('schedulerSettings').disabled = this.active || !!this.changing;
      el('btnStartScheduler').disabled = this.blocked;
      el('btnStartScheduler').textContent = this.active ? '排考任务进行中' : '开始自动排考';
      el('schedulerProgressPanel').style.display = job || this.blocked ? 'block' : 'none';
      const period = job?.period_id ?? this.pendingRequest?.period_id;
      el('schedulerTaskTitle').textContent = '最近排考任务' + (period ? ' · 批次 #' + period : '');
      el('schedulerTaskDetails').textContent = job
        ? '任务编号 ' + job.job_id + ' · 提交时间 ' + App.utils.formatDateTime(job.created_at) : '';
      el('progressLabel').textContent = job ? [label, job.stage !== label && job.stage].filter(Boolean).join(' · ')
        : this.changing === 'submit' ? '正在提交…' : this.reading ? '正在核对最近任务…' : '待核对任务状态';
      el('progressPercent').textContent = job ? job.progress + '%' : '';
      el('schedulerProgress').hidden = !job;
      el('schedulerProgress').value = job?.progress ?? 0;
      el('schedulerTaskWarning').textContent = [
        this.active && '任务按提交时的参数运行。刷新后可继续查看进度和取消排考。',
        job?.error, this.warning, retry && '未确认提交结果。重试将沿用批次 #' + this.pendingRequest.period_id + ' 的原请求和提交编号。',
      ].filter(Boolean).join(' ');
      el('btnStopScheduler').hidden = !this.active;
      el('btnStopScheduler').disabled = !!this.changing;
      el('btnStopScheduler').textContent = this.changing === 'cancel' ? '正在请求取消…' : '取消排考';
      el('btnQueryScheduler').hidden = !(this.warning || retry);
      el('btnQueryScheduler').disabled = this.reading || !!this.changing;
      el('btnRetryScheduler').hidden = !retry || this.active;
      el('btnRetryScheduler').disabled = this.reading;
    },

    accept(job, expectedId) {
      if (!job?.job_id || (expectedId && job.job_id !== expectedId) ||
          !['pending', 'running', 'failed', 'cancelled', 'timed_out', 'completed', 'completed_with_violations'].includes(job.status) ||
          !Number.isFinite(job.progress) || job.progress < 0 || job.progress > 100 ||
          (job.status.startsWith('completed') && !job.result)) {
        throw new Error('任务状态不完整，请重新核对。');
      }
      const notify = this.active || this.changing === 'submit';
      this.job = job;
      if (this.changing === 'submit' || this.pendingRequest?.request_key === job.request_key) this.pendingRequest = null;
      if (job.result) App.handlers.onSchedulerComplete(job, notify);
      else document.getElementById('schedulerResultPanel').style.display = 'none';
    },

    schedulePoll() {
      this.render();
      if (App.currentPage !== 'scheduler' || this.changing || this.reading) return;
      if (this.active || this.warning) this.timer = setTimeout(() => this.read(), this.warning ? 5000 : 1500);
    },

    async read() {
      if (this.reading || this.changing) return;
      if (this.timer) clearTimeout(this.timer);
      const epoch = this.generation;
      const id = this.active && this.job.job_id;
      this.reading = true;
      this.render();
      try {
        const url = id ? '/scheduler/status/' + encodeURIComponent(id) : '/scheduler/latest';
        const { data } = await App.api.get(url, { quiet: true, signal: AbortSignal.timeout(30000) });
        if (epoch !== this.generation) return;
        if (data === null && !id) {
          this.job = null;
          document.getElementById('schedulerResultPanel').style.display = 'none';
        } else this.accept(data, id);
        this.warning = '';
      } catch (error) {
        if (epoch !== this.generation) return;
        if (error.status === 404 && id) this.job = null;
        this.warning = '任务状态更新中断，请核对状态，避免重复提交。';
      } finally {
        if (epoch === this.generation) {
          this.reading = false;
          this.schedulePoll();
        }
      }
    },

    retry() {
      if (this.pendingRequest && !this.reading && !this.active) return this.change(this.pendingRequest);
    },

    async change(request) {
      if (this.changing || (request ? this.active : !this.active)) return;
      if (this.timer) clearTimeout(this.timer);
      this.generation++;
      this.reading = false;
      this.changing = request ? 'submit' : 'cancel';
      this.warning = '';
      if (request) {
        this.job = null;
        this.pendingRequest = request;
        document.getElementById('schedulerResultPanel').style.display = 'none';
      }
      this.render();
      const id = this.job?.job_id;
      try {
        const url = request ? '/scheduler/run' : '/scheduler/cancel/' + encodeURIComponent(id);
        const { data } = await App.api.post(url, request, { quiet: true, signal: AbortSignal.timeout(30000) });
        this.accept(data, id);
      } catch (error) {
        if (request && error.status < 500 && error.status !== 408) this.pendingRequest = null;
        this.warning = request ? '提交未确认。' : '取消未确认。';
        App.utils.showToast(this.warning + error.message, 'warning');
      } finally {
        this.changing = '';
        if (this.warning) await this.read();
        else this.schedulePoll();
      }
    },
  },

  selectedIds: [],
  // 基础资料当前页不写入排考、报表等页面使用的完整列表缓存。
  basePage: {
    rows: [],
    request: null,
    detail: null,
    periods: null,
    path(type) { return type === 'timeSlots' ? '/time-slots/' : '/' + type + '/'; },

    async list(type, query, signal) {
      const { data } = await App.api.get(this.path(type) + '?' + new URLSearchParams(query), { signal, quiet: true });
      if (!Array.isArray(data?.items) || !Number.isSafeInteger(data.total) || data.total < 0) {
        throw new Error('未能读取完整的分页信息，请重试。');
      }
      return data;
    },

    cancel() {
      this.request?.abort();
      this.detail?.abort();
      this.rows = [];
    },

    beginDetail() {
      this.detail?.abort();
      this.detail = new AbortController();
      return this.detail.signal;
    },
  },

  versions: {
    kind(kind) {
      if (kind?.startsWith('adjust:')) return '调整';
      switch (kind) {
        case 'full': return '全量排考';
        case 'partial': return '局部排考';
        case 'derived': return '派生版本';
        case 'undo': return '撤销调整';
        default: return '历史版本';
      }
    },
    metadata(version) {
      const escape = value => App.utils.escapeHtml(String(value));
      const period = version.period_id ? '批次 #' + escape(version.period_id) : '未托管历史 · 只读';
      const parent = version.parent_version_id ? '#' + escape(version.parent_version_id) : '无';
      const changes = version.snapshot?.format === 4 && version.snapshot.changes;
      const id = n => Number.isSafeInteger(n) ? '#' + n : '未知';
      const details = row => {
        if (!Array.isArray(row?.rooms) || !Array.isArray(row.teachers)) return '缺少明细';
        const teachers = row.teachers.filter(Array.isArray).map(([t, role, room]) =>
          id(t) + (role === 'patrol' ? ' 巡考' : ' 固定岗 ' + (room ? id(room) : ''))).join('、');
        return `时段 ${id(row.time_slot_id)} · ${row.is_locked ? '已锁定' : '未锁定'} · 考场 ${row.rooms.map(id).join('、')} · 监考 ${teachers}`;
      };
      const diff = Array.isArray(changes) && changes.length
        ? '<details><summary>相对父版本的调整（' + changes.length + ' 场）</summary>' +
          changes.map(row => '<p class="mt-2">考试 ' + id(row?.exam_id) + '<br>' + details(row?.before) + '<br>→ ' + details(row?.after) + '</p>').join('') + '</details>'
        : '';
      return `<div class="my-2 break-words">
        <p>${period} · ${App.versions.kind(version.kind)} · 版本 #${escape(version.id ?? version.version_id ?? '--')}${version.active ? ' · 当前生效' : ''}</p>
        <p>操作人 ${escape(version.operator || '未记录')} · 来源版本 ${parent} · 基准修订 ${escape(version.base_revision ?? '无')} · 当前修订 ${escape(version.revision ?? '未知')}</p>
        ${version.reason ? '<p>操作理由　' + escape(version.reason) + '</p>' : ''}
        ${diff}
        ${version.block_reason ? '<p class="text-warning">' + escape(version.block_reason) + '</p>' : ''}
      </div>`;
    },
    action(version) {
      if (App.identity?.role !== 'admin' || !version.period_id || version.active !== false ||
          version.block_reason || version.kind === 'partial' ||
          !Number.isSafeInteger(version.id) || !Number.isSafeInteger(version.revision) || version.revision < 0 ||
          App.cache.versionIndex?.revision !== version.revision || App.validation.read(version).status !== 'passed') return null;
      if (version.publishable === true && !version.rollbackable) return 'apply';
      if (version.rollbackable === true && !version.publishable) return 'rollback';
      return null;
    },
    async refresh() {
      App.cache.timeSlots = null;
      App.cache.examOverview = null;
      App.cache.versionIndex = null;
      App.scheduler.periods = [];
      await Promise.all([App.pages.results(), App.pages.dashboard()]);
    },
    canAdjust(version, undo = false) {
      return App.identity?.role === 'admin' && version.active === true && version.status === 'published' &&
        version.period_id && version.snapshot?.format === 4 && Number.isSafeInteger(version.revision) &&
        App.cache.versionIndex?.active_version_id === version.id && App.cache.versionIndex.revision === version.revision &&
        App.validation.read(version).status === 'passed' && (undo ? version.undoable === true : version.adjustable === true);
    },
    renderAdjustments(panel, version) {
      const append = (tag, text, className) => {
        const el = document.createElement(tag);
        el.className = className;
        el.textContent = text;
        panel.appendChild(el);
        return el;
      };
      if (App.versions.canAdjust(version, true)) {
        append('button', '撤销最近调整…', 'btn btn-secondary btn-sm mt-3').onclick = () =>
          App.versions.confirm(version, { path: '/adjustments/undo-last', body: { operation_id: version.id },
            title: '撤销最近调整', summary: '恢复为版本 #' + version.parent_version_id + ' 的安排，生成新版本。' });
      }
      if (!App.versions.canAdjust(version)) return;
      const exams = version.snapshot.exams;
      if (!Array.isArray(exams) || !exams.length) return;
      append('p', '调整正式考表，先选择场次', 'font-medium mt-3');
      const select = append('select', '', 'form-select mt-2');
      select.setAttribute('aria-label', '考试场次');
      select.add(new Option('请选择场次', ''));
      for (const e of exams) {
        select.add(new Option(`#${e.exam_id} · ${e.course_name} ${e.exam_label || ''} · ${e.exam_date} ${e.slot_code}${e.is_locked ? ' · 已锁定' : ''}`, String(e.exam_id)));
      }
      const fields = append('div', '', 'flex flex-wrap gap-2 mt-2');
      select.onchange = () => {
        fields.innerHTML = '';
        const exam = exams.find(e => e.exam_id === Number(select.value));
        if (!exam) return;
        const summary = select.selectedOptions[0].text;
        const exam_id = exam.exam_id;
        const addAction = (title, path, body, note = '') => {
          const button = document.createElement('button');
          button.className = 'btn btn-secondary btn-sm';
          button.textContent = title + '…';
          fields.appendChild(button);
          button.onclick = () => App.versions.confirm(version, { path, body, title, summary: summary + '。' + note });
        };
        addAction(exam.is_locked ? '解锁场次' : '锁定场次', '/adjustments/set-lock', { exam_id, is_locked: !exam.is_locked });
        if (exam.is_locked) return;
        addAction('重排巡考', '/adjustments/redo-patrol', { time_slot_id: exam.time_slot_id }, '影响本半天全部巡考。');
        const swap = (title, path, url, sources, targets, body) => {
          const button = document.createElement('button');
          button.className = 'btn btn-secondary btn-sm';
          button.textContent = title + '…';
          fields.appendChild(button);
          button.onclick = async () => {
            fields.querySelector('.target-picker')?.remove();
            const picker = document.createElement('div');
            picker.className = 'target-picker w-full space-y-2';
            fields.appendChild(picker);
            const choose = (label, options) => {
              const input = document.createElement('select');
              input.className = 'form-select';
              input.setAttribute('aria-label', label);
              input.add(new Option(label, ''));
              options.forEach(o => input.add(new Option('#' + o.id + ' · ' + o.name, String(o.id))));
              picker.appendChild(input);
              return input;
            };
            const from = sources && choose('请选择原对象', sources);
            const rows = await App.api.getList(url).catch(() => null);
            if (!rows || !picker.isConnected) return;
            const to = choose('请选择新对象', targets(rows));
            const next = document.createElement('button');
            next.className = 'btn btn-primary btn-sm';
            next.textContent = '核对' + title;
            picker.appendChild(next);
            next.onclick = () => {
              if ((from && !from.value) || !to.value || from?.value === to.value) {
                App.utils.showToast('请选择不同的有效对象。', 'warning');
                return;
              }
              const source = sources?.find(o => o.id === Number(from?.value));
              const change = (from ? from.selectedOptions[0].text : '') + ' → ' + to.selectedOptions[0].text;
              App.versions.confirm(version, { path, body: body(source, Number(to.value)), title,
                summary: summary + '。' + change + (source?.role === 'patrol' ? '。本半天全部巡考一并转交。' : '') });
            };
          };
        };
        swap('更改时段', '/adjustments/move-exam-time', '/time-slots/?period_id=' + version.period_id, null,
          rows => rows.filter(r => r.exam_date && r.id !== exam.time_slot_id).map(r => ({ id: r.id, name: r.exam_date + ' ' + r.slot_code })),
          (_, new_time_slot_id) => ({ exam_id, new_time_slot_id }));
        swap('更换考场', '/adjustments/change-classroom', '/classrooms/?all=true&is_active=true',
          exam.classrooms.map(r => ({ id: r.classroom_id, name: r.classroom_name })), rows => rows,
          (from, new_classroom_id) => ({ exam_id, old_classroom_id: from.id, new_classroom_id }));
        swap('转交监考', '/transfer/transfer', '/teachers/?all=true&is_active=true',
          exam.teachers.map(t => ({ id: t.teacher_id, role: t.role, name: t.teacher_name + (t.role === 'patrol' ? '（巡考）' : '（固定）') })),
          rows => rows.filter(t => t.max_slots !== 0),
          (from, to_teacher_id) => ({ exam_id, from_teacher_id: from.id, to_teacher_id, role: from.role }));
      };
    },
    confirm(version, change = null) {
      const allowed = () => change
        ? App.versions.canAdjust(version, change.path === '/adjustments/undo-last')
        : App.versions.action(version);
      const action = allowed();
      if (!action || App.versions.saving) return;
      const title = change?.title || (action === 'apply' ? '发布' : '回滚');
      const current = App.cache.versionIndex.active_version_id;
      const expected_revision = version.revision;
      const note = change ? '批次 #' + Number(version.period_id) + '。' + App.utils.escapeHtml(change.summary)
        : '目标为批次 #' + Number(version.period_id) + ' 的版本 #' + Number(version.id);
      App.utils.showModal(title + ' · 正式考表', `
        <p>当前版本 ${current ? '#' + Number(current) : '无'}，${note}。依据修订 ${expected_revision}，提交后服务端将再次校验。</p>
        <label class="form-label mt-3" for="officialReason">${title}理由（1–255 字）</label>
        <textarea id="officialReason" rows="3" maxlength="255" class="form-input" required></textarea>
        <label class="block mt-3"><input type="checkbox" id="officialConfirm"> 已核对批次和版本，确认变更正式考表</label>
      `, async () => {
        const reason = document.getElementById('officialReason').value.trim();
        if (!reason || Array.from(reason).length > 255 || !document.getElementById('officialConfirm').checked) {
          App.utils.showToast('请填写理由，并勾选确认。', 'warning');
          return false;
        }
        if (App.versions.saving) return false;
        if (action !== allowed() || String(version.id) !== document.getElementById('resultVersionSelect').value) {
          App.utils.showToast('版本已变化，请重新核对。', 'warning');
          return;
        }
        App.versions.saving = true;
        document.getElementById('modalConfirmBtn').disabled = true;
        try {
          const path = change?.path ?? '/scheduler/' + action + '/' + version.id;
          const { data } = await App.api.post(path, { ...change?.body, expected_revision, reason });
          App.utils.showToast(`正式考表已切换至版本 #${data.version_id}，修订 ${data.revision}。`, 'success');
        } catch (error) {
          if (error.status === 409) App.utils.showToast('操作未生效，请核对冲突提示和刷新后的版本。', 'warning');
        } finally {
          App.versions.saving = false;
          await App.versions.refresh();
        }
      }, '确认' + title);
    },
  },

  validation: {
    label(status) {
      if (status === 'passed') return '独立校验通过';
      if (status === 'failed') return '独立校验未通过';
      return '未校验';
    },
    // 只展示排考资源编号和日期节次。禁止直接展开任意对象字段。
    objectSummary(objects) {
      if (!objects || typeof objects !== 'object') return '';
      const parts = [];
      const labels = { course: '课程', class: '班级', classroom: '考场', teacher: '教师', exam: '考试', time_slot: '时段' };
      const addIds = (label, value) => {
        const values = Array.isArray(value) ? value : [value];
        const ids = values.filter(id => Number.isSafeInteger(id) || (typeof id === 'string' && /^\d+$/.test(id)));
        if (ids.length) parts.push(label + ' #' + ids.join('、#'));
      };
      for (const [key, label] of Object.entries(labels)) {
        addIds(label, objects[key + '_id'] ?? objects[key + '_ids']);
      }
      const entity = objects.entity;
      if (typeof entity === 'string' && [...Object.values(labels), '教室'].includes(entity)) {
        if (objects.id == null) parts.push(entity);
        else addIds(entity, objects.id);
      }
      const days = Array.isArray(objects.days) ? objects.days : [objects.day];
      const dates = days.filter(day => typeof day === 'string' && /^(?:\d{4}-\d{2}-\d{2}|周[1-7一二三四五六日])$/.test(day));
      if (dates.length) parts.push(dates.join('、'));
      if (typeof objects.slot_code === 'string' && /^T\d+$/.test(objects.slot_code)) parts.push(objects.slot_code);
      return parts.join(' · ');
    },
    displayValue(value) {
      const scalar = item => {
        if (item === null) return '无';
        if (typeof item === 'boolean') return item ? '是' : '否';
        if (typeof item === 'number' || typeof item === 'string') return String(item) || '空字符串';
        return '未提供';
      };
      return Array.isArray(value) ? value.map(scalar).join('、') || '空列表' : scalar(value);
    },
    // 版本列表仅给出状态。任务及版本详情还需同时具备对应的报告才能显示通过。
    read(source) {
      const report = source.validation === undefined ? source.snapshot?.validation : source.validation;
      const issues = Array.isArray(report?.issues) ? report.issues : null;
      let status = 'unverified';
      if (source.validation_status === 'failed') status = 'failed';
      else if (source.validation_status === 'passed' && report?.valid === true && issues?.length === 0) status = 'passed';
      const notes = source.violations ?? source.snapshot?.violations;
      const errors = status === 'failed' && issues ? issues.map(issue => ({
        code: typeof issue?.code === 'string' ? issue.code : '',
        message: typeof issue?.message === 'string' && issue.message.trim() ? issue.message.trim() : '此项错误缺少说明。',
        objects: App.validation.objectSummary(issue?.objects),
        actual: App.validation.displayValue(issue?.actual),
        required: App.validation.displayValue(issue?.required),
      })) : [];
      const messages = new Set(errors.map(issue => issue.message));
      const extraNotes = Array.isArray(notes)
        ? notes.filter(note => typeof note === 'string' && note.trim() && !messages.has(note.trim()))
        : null;
      return { status, issues: errors, notes: extraNotes };
    },
    render({ status, issues, notes }) {
      const escape = App.utils.escapeHtml;
      const color = status === 'passed' ? 'text-success' : status === 'failed' ? 'text-danger' : 'text-warning';
      let html = `<p class="font-semibold ${color} my-2">${App.validation.label(status)}</p>`;
      html += status === 'unverified'
        ? '<p>缺少可用的独立校验报告，冲突情况未知。</p>'
        : '<p>校验仅覆盖生成当时选定的课程，可能只含部分考试。局部草稿不能发布。发布或回滚前，服务端会再次校验。</p>';
      if (status === 'failed') {
        html += issues.length
          ? `<details open class="my-2"><summary>校验错误（${issues.length} 项）</summary>
            <ol class="list-decimal ml-6 mt-1 max-h-64 overflow-auto space-y-2 break-words">${issues.map(issue => `
              <li>${escape(issue.message)} <code class="text-xs">${escape(issue.code)}</code>
                ${issue.objects ? '<p class="mt-1 text-xs text-gray-600">' + escape(issue.objects) + '</p>' : ''}
                <p class="mt-1 flex flex-wrap gap-x-5 text-xs">
                  <span>实际值 <strong>${escape(issue.actual)}</strong></span>
                  <span>要求 <strong>${escape(issue.required)}</strong></span>
                </p>
              </li>`).join('')}</ol></details>`
          : '<p>未能读取错误明细，请核对草稿。</p>';
      }
      if (!notes) return html + '<p>无法读取该版本的引擎提示。</p>';
      if (!notes.length) return html + '<p>没有其他引擎提示。</p>';
      return html + `<details open class="my-2"><summary>引擎提示（${notes.length} 条）</summary>
        <ul class="list-disc ml-6 mt-1 max-h-56 overflow-auto">${notes.map(note => '<li>' + escape(note) + '</li>').join('')}</ul></details>`;
    },
  },

  // ==========================================
  // API 请求封装
  // ==========================================
  api: {
    async request(url, options = {}) {
      const defaultOptions = {
        headers: {
          'Content-Type': 'application/json',
          ...options.headers,
        },
      };
      if (options.body && typeof options.body === 'object' && !(options.body instanceof FormData) && !(options.body instanceof URLSearchParams)) {
        defaultOptions.body = JSON.stringify(options.body);
      } else {
        defaultOptions.body = options.body;
        if (options.body instanceof FormData) {
          delete defaultOptions.headers['Content-Type'];
        }
      }
      try {
        const response = await fetch(url, { ...defaultOptions, ...options, body: defaultOptions.body });
      if (!response.ok) {
        let errorData;
        try { errorData = await response.json(); } catch { errorData = null; }
        let message = `HTTP ${response.status}: ${response.statusText}`;
        if (errorData) {
          if (errorData.detail) {
            if (Array.isArray(errorData.detail)) {
              // FastAPI Pydantic 验证错误：[{loc, msg, type}, ...]
              message = errorData.detail.map(d => {
                const loc = (d.loc || []).join('.');
                return `${loc}: ${d.msg || d.message || JSON.stringify(d)}`;
              }).join('; ');
            } else if (typeof errorData.detail === 'string') {
              message = errorData.detail;
            } else if (typeof errorData.detail === 'object') {
              message = JSON.stringify(errorData.detail);
            } else {
              message = String(errorData.detail);
            }
          } else if (errorData.message) {
            message = errorData.message;
          }
        }
        throw Object.assign(new Error(message), { status: response.status });
      }
        if (response.status === 204) return null;
        const contentType = response.headers.get('content-type');
        if (contentType && contentType.includes('application/json')) {
          return await response.json();
        }
        return await response.text();
      } catch (error) {
        if (!options.quiet) {
          console.error('API Error:', error);
          App.utils.showToast(error.message || '网络请求失败', 'error');
        }
        throw error;
      }
    },

    async get(url, options) { return this.request(`${API_BASE}${url}`, options); },
    async getList(url) {
      const res = await this.request(`${API_BASE}${url}`);
      if (res && res.data && Array.isArray(res.data.items)) return res.data.items;
      if (res && Array.isArray(res.data)) return res.data;
      return [];
    },
    async post(url, data, options) { return this.request(`${API_BASE}${url}`, { ...options, method: 'POST', body: data }); },
    async put(url, data) { return this.request(`${API_BASE}${url}`, { method: 'PUT', body: data }); },
    async delete(url) { return this.request(`${API_BASE}${url}`, { method: 'DELETE' }); },
    async patch(url, data) { return this.request(`${API_BASE}${url}`, { method: 'PATCH', body: data }); },
  },

  // ==========================================
  // 工具函数
  // ==========================================
  utils: {
    formatDate(dateStr) {
      if (!dateStr) return '--';
      const d = new Date(dateStr);
      if (isNaN(d.getTime())) return dateStr;
      return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
    },
    formatDateTime(dateStr) {
      if (!dateStr) return '--';
      const d = new Date(dateStr);
      if (isNaN(d.getTime())) return dateStr;
      return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')} ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
    },
    formatTime(timeStr) {
      if (!timeStr) return '--';
      return timeStr.substring(0, 5);
    },
    // 流动监考分组名称映射
    mapPatrolGroupName(name) {
      const map = {
        "5-2及理东二": "流动监考5-2和理东二",
        "5-3": "流动监考5-3"
      };
      return map[name] || name;
    },
    escapeHtml(str) {
      if (typeof str !== 'string') return str;
      const div = document.createElement('div');
      div.textContent = str;
      return div.innerHTML;
    },
    debounce(fn, delay = 300) {
      let timer;
      return (...args) => {
        clearTimeout(timer);
        timer = setTimeout(() => fn.apply(this, args), delay);
      };
    },
    // Toast 通知
    showToast(message, type = 'info', duration = 3000) {
      const container = document.getElementById('toastContainer');
      const toast = document.createElement('div');
      toast.className = `toast ${type}`;
      const icons = { success: 'check-circle', error: 'exclamation-circle', warning: 'exclamation-triangle', info: 'info-circle' };
      toast.innerHTML = `<i class="fas fa-${icons[type] || 'info-circle'}"></i><span>${this.escapeHtml(message)}</span>`;
      container.appendChild(toast);
      setTimeout(() => { if (toast.parentNode) toast.parentNode.removeChild(toast); }, duration + 300);
    },
    // Modal 弹窗
    showModal(title, contentHtml, onConfirm = null, confirmText = '确认', cancelText = '取消', confirmClass = 'btn-primary') {
      const container = document.getElementById('modalContainer');
      container.innerHTML = `
        <div class="modal-overlay" id="activeModalOverlay" onclick="if(event.target===this)App.utils.hideModal()">
          <div class="modal-content">
            <div class="card-header">
              <h3 class="font-semibold text-gray-800">${this.escapeHtml(title)}</h3>
              <button class="text-gray-400 hover:text-gray-600" onclick="App.utils.hideModal()">
                <i class="fas fa-times"></i>
              </button>
            </div>
            <div class="card-body">${contentHtml}</div>
            <div class="card-body border-t border-gray-200 flex justify-end gap-2" style="padding: 12px 20px;">
              <button class="btn btn-secondary btn-sm" onclick="App.utils.hideModal()">${cancelText}</button>
              ${onConfirm ? `<button class="btn ${confirmClass} btn-sm" id="modalConfirmBtn">${confirmText}</button>` : ''}
            </div>
          </div>
        </div>`;
      if (onConfirm) {
        document.getElementById('modalConfirmBtn').addEventListener('click', async () => {
          const btn = document.getElementById('modalConfirmBtn');
          if (btn && btn.disabled) return;
          const result = await onConfirm();
          if (result !== false) App.utils.hideModal();
        });
      }
    },
    hideModal() {
      document.getElementById('modalContainer').innerHTML = '';
    },
    // 按周模板匹配同一半天的下一节。课程列表和时段列表都只包含当前页，不用它们推断占用。
    pairedSlot(slot, slots) {
      const next = { T1: 'T2', T3: 'T4' }[slot?.slot_code];
      if (!next || !slot.is_continuous) return;
      return slots.find(s => s.day_of_week === slot.day_of_week && s.slot_code === next);
    },
    async courseSlots(excludeId, signal) {
      const [templates, assigned] = await Promise.all([
        App.basePage.list('timeSlots', { templates_only: true, limit: 20 }, signal),
        App.api.get('/courses/assigned-slots', { signal, quiet: true }),
      ]);
      const slots = templates.items;
      const occupied = new Map();
      for (const course of assigned.data.items) {
        if (course.id === excludeId) continue;
        const id = course.dept_assigned_time_slot_id;
        occupied.set(id, course.name);
        if (course.needs_ab) {
          const next = App.utils.pairedSlot(slots.find(s => s.id === id), slots);
          if (next) occupied.set(next.id, course.name);
        }
      }
      return { slots, occupied };
    },
    renderCourseSlotSelect(currentId, { slots, occupied }) {
      let html = '<select class="form-select" id="form_dept_assigned_time_slot_id"><option value="">请选择周模板</option>';
      if (currentId && !slots.some(s => s.id === currentId)) {
        html += `<option selected value="${currentId}">保留原时段 #${currentId}</option>`;
      }
      for (const slot of slots) {
        const label = `${slot.day_name} ${slot.slot_code} (${slot.start_time}-${slot.end_time})`;
        const busy = occupied.has(slot.id);
        const suffix = busy ? ` [已被${occupied.get(slot.id)}占用]` : '';
        html += `<option value="${slot.id}" ${busy ? 'disabled' : ''} ${slot.id === currentId ? 'selected' : ''}>${App.utils.escapeHtml(label + suffix)}</option>`;
      }
      return html + '</select>';
    },
    // 下载文件
    downloadBlob(blob, filename) {
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    },
    // 通用表格渲染
    renderTable(tableId, columns, rows, emptyText = '暂无数据') {
      const table = document.getElementById(tableId);
      const thead = table.querySelector('thead');
      const tbody = table.querySelector('tbody');
      // Build header
      thead.innerHTML = '<tr>' + columns.map(c => {
        const headerHtml = c.header && String(c.header).includes('<') ? c.header : this.escapeHtml(c.header);
        return `<th style="${c.width ? `width:${c.width};` : ''}${c.minWidth ? `min-width:${c.minWidth};` : ''}">${headerHtml}</th>`;
      }).join('') + '</tr>';
      // Build body
      if (!rows || rows.length === 0) {
        tbody.innerHTML = `<tr><td colspan="${columns.length}" class="text-center text-gray-400 py-8">${this.escapeHtml(emptyText)}</td></tr>`;
        return;
      }
      tbody.innerHTML = rows.map((row, idx) => '<tr>' + columns.map(c => `<td>${typeof c.render === 'function' ? c.render(row, idx) : this.escapeHtml(row[c.key] || '--')}</td>`).join('') + '</tr>').join('');
    },
    // 分页组件
    renderPagination(containerId, paginationInfoId, page, pageSize, total, onPageChange) {
      const totalPages = Math.max(1, Math.ceil(total / pageSize));
      const container = document.getElementById(containerId);
      const infoEl = document.getElementById(paginationInfoId);
      if (infoEl) {
        const start = total === 0 ? 0 : (page - 1) * pageSize + 1;
        const end = Math.min(page * pageSize, total);
        infoEl.textContent = `显示 ${start}-${end} 条，共 ${total} 条`;
      }
      if (!container) return;
      let html = '';
      html += `<button ${page <= 1 ? 'disabled' : ''} onclick="${onPageChange}(${page - 1})"><i class="fas fa-chevron-left"></i></button>`;
      const maxVisible = 7;
      let startPage = Math.max(1, page - Math.floor(maxVisible / 2));
      let endPage = Math.min(totalPages, startPage + maxVisible - 1);
      if (endPage - startPage < maxVisible - 1) startPage = Math.max(1, endPage - maxVisible + 1);
      if (startPage > 1) html += `<button onclick="${onPageChange}(1)">1</button>${startPage > 2 ? '<span class="px-1 text-gray-400">...</span>' : ''}`;
      for (let i = startPage; i <= endPage; i++) html += `<button class="${i === page ? 'active' : ''}" onclick="${onPageChange}(${i})">${i}</button>`;
      if (endPage < totalPages) html += `${endPage < totalPages - 1 ? '<span class="px-1 text-gray-400">...</span>' : ''}<button onclick="${onPageChange}(${totalPages})">${totalPages}</button>`;
      html += `<button ${page >= totalPages ? 'disabled' : ''} onclick="${onPageChange}(${page + 1})"><i class="fas fa-chevron-right"></i></button>`;
      container.innerHTML = html;
    },
    // 课程类型标签
    courseTypeBadge(type) {
      const map = { public: '公共课', major: '专业课', elective: '选修课' };
      const cls = { public: 'badge-info', major: 'badge-success', elective: 'badge-gray' };
      return `<span class="badge ${cls[type] || 'badge-gray'}">${map[type] || type}</span>`;
    },
    // 操作类型标签
    operationTypeBadge(type) {
      const map = { CREATE: '创建', UPDATE: '修改', DELETE: '删除', SCHEDULE: '排考', ADJUST: '微调', TRANSFER: '调剂', IMPORT: '导入', EXPORT: '导出' };
      const cls = { CREATE: 'badge-success', UPDATE: 'badge-info', DELETE: 'badge-danger', SCHEDULE: 'badge-warning', ADJUST: 'badge-info', TRANSFER: 'badge-warning', IMPORT: 'badge-success', EXPORT: 'badge-info' };
      return `<span class="badge ${cls[type] || 'badge-gray'}">${map[type] || type}</span>`;
    },
  },

  // ==========================================
  // 导航管理
  // ==========================================
  nav: {
    to(pageName) {
      if (['adjustments', 'transfer'].includes(pageName)) {
        App.utils.showToast('请在排考结果页查看当前版本及可用操作。', 'warning');
        return;
      }
      // 仅保留当前标签页的入口，刷新后按登录账号从服务端恢复任务。
      if (pageName === 'scheduler' || history.state?.scheduler) {
        history.replaceState({ ...history.state, scheduler: pageName === 'scheduler' }, '');
      }
      if (App.currentPage === 'baseData') App.basePage.cancel();
      App.currentPage = pageName;
      // Update nav tabs
      document.querySelectorAll('#mainNav .nav-tab').forEach(t => t.classList.toggle('active', t.dataset.page === pageName));
      // Show/hide page sections
      document.querySelectorAll('.page-section').forEach(s => s.classList.remove('active'));
      const target = document.getElementById(`page-${pageName}`);
      if (target) target.classList.add('active');
      // Render page content
      if (App.pages[pageName]) App.pages[pageName]();
    },
  },

  // ==========================================
  // 页面渲染函数
  // ==========================================
  pages: {
    // ---- 仪表盘 ----
    async dashboard() {
      try {
        // 首页只显示总数。列表接口默认截取前 100 条，不能以本页长度代替总数。
        const count = type => App.basePage.list(type, { limit: 1 }).then(page => page.total).catch(() => '--');
        const [teachers, classrooms, courses, students, versions, examsRes] = await Promise.all([
          count('teachers'), count('classrooms'), count('courses'), count('students'),
          App.api.getList('/scheduler/versions').catch(() => []),
          App.api.request(`${API_BASE}/exams/?limit=1`).catch(() => null),
        ]);
        App.cache.versions = versions;
        const hasPublishedVersion = versions.some(v => v.status === 'published');
        document.getElementById('statTeachers').textContent = teachers;
        document.getElementById('statClassrooms').textContent = classrooms;
        document.getElementById('statCourses').textContent = courses;
        document.getElementById('statStudents').textContent = students;
        document.getElementById('statScheduled').textContent = examsRes?.data?.total ?? '--';
        document.getElementById('statPending').textContent = hasPublishedVersion ? 0 : courses;
        const latestVersion = versions && versions.length > 0 ? versions[0].version_no || versions[0].id : '--';
        document.getElementById('statVersion').textContent = latestVersion;
        document.getElementById('currentVersion').textContent = latestVersion;

        // Load recent activity
        await App.pages.loadRecentActivity();
      } catch (e) {
        console.error('Dashboard error:', e);
        App.utils.showToast('加载仪表盘数据失败', 'error');
      }
    },

    async loadRecentActivity() {
      try {
        const logs = App.identity.role === 'admin' ? await App.api.getList('/audit-logs/') : [];
        const container = document.getElementById('recentActivity');
        if (logs && logs.length > 0) {
          const recent = logs.slice(0, 10);
          const typeIcons = { CREATE: 'plus-circle', UPDATE: 'edit', DELETE: 'trash', SCHEDULE: 'magic', ADJUST: 'sliders-h', TRANSFER: 'exchange-alt', IMPORT: 'file-import', EXPORT: 'file-export' };
          container.innerHTML = `<div class="space-y-2">${recent.map(log => `
            <div class="flex items-center gap-3 p-3 rounded-lg hover:bg-gray-50 transition-all">
              <div class="w-8 h-8 rounded-full bg-blue-100 flex items-center justify-center text-blue-600 flex-shrink-0">
                <i class="fas fa-${typeIcons[log.operation_type] || 'circle'} text-xs"></i>
              </div>
              <div class="flex-1 min-w-0">
                <div class="text-sm text-gray-800 truncate">${App.utils.escapeHtml(log.operation_type_display || log.operation_type)} - ${App.utils.escapeHtml(log.entity_name || log.entity_type || '')}</div>
                <div class="text-xs text-gray-500">${App.utils.escapeHtml(log.operator_name || '系统')} · ${App.utils.formatDateTime(log.created_at)}</div>
              </div>
              <span class="badge ${log.operation_type === 'DELETE' ? 'badge-danger' : log.operation_type === 'CREATE' ? 'badge-success' : 'badge-info'} flex-shrink-0">${App.utils.escapeHtml(log.reason || '')}</span>
            </div>
          `).join('')}</div>`;
          return;
        }
        // Fallback: use scheduler versions as activity log
        const versions = App.cache.versions || await App.api.getList('/scheduler/versions').catch(() => []);
        if (versions && versions.length > 0) {
          const recent = versions.slice(0, 10);
          const statusMap = { published: '已发布', draft: '草稿', archived: '已归档' };
          const statusBadge = { published: 'badge-success', draft: 'badge-warning', archived: 'badge-gray' };
          container.innerHTML = `<div class="space-y-2">${recent.map(v => `
            <div class="flex items-center gap-3 p-3 rounded-lg hover:bg-gray-50 transition-all">
              <div class="w-8 h-8 rounded-full bg-purple-100 flex items-center justify-center text-purple-600 flex-shrink-0">
                <i class="fas fa-code-branch text-xs"></i>
              </div>
              <div class="flex-1 min-w-0">
                <div class="text-sm text-gray-800 truncate">排考版本 ${App.utils.escapeHtml(v.version_no || 'V' + v.id)} - ${App.utils.escapeHtml(v.description || '')}</div>
                <div class="text-xs text-gray-500">${App.validation.label(v.validation_status)} · ${App.utils.formatDateTime(v.created_at)}</div>
              </div>
              <span class="badge ${statusBadge[v.status] || 'badge-info'} flex-shrink-0">${statusMap[v.status] || v.status}</span>
            </div>
          `).join('')}</div>`;
          return;
        }
        container.innerHTML = '<div class="empty-state"><i class="fas fa-inbox"></i><p>暂无操作记录</p></div>';
      } catch {
        document.getElementById('recentActivity').innerHTML = '<div class="empty-state"><i class="fas fa-inbox"></i><p>暂无操作记录</p></div>';
      }
    },

    // ---- 基础数据 ----
    async baseData() {
      App.basePage.periods = null;
      App.selectedIds = [];
      await App.pages.renderBaseDataTable();
    },

    async renderBaseDataTable() {
      const type = App.currentBaseDataType;
      const pg = App.pagination[type];
      if (!pg) return;
      const base = App.basePage;
      base.cancel();
      base.request = new AbortController();
      const { signal } = base.request;
      const slots = type === 'timeSlots';
      const canDelete = !slots && App.identity?.role === 'admin';
      const canWrite = canDelete || (!slots && App.identity?.role === 'operator');
      document.getElementById('slotPeriodControl').hidden = !slots;
      document.getElementById('btnAddBaseRecord').style.display = canWrite ? '' : 'none';
      const batch = document.getElementById('btnBatchDelete');
      batch.style.display = canDelete ? '' : 'none';
      document.getElementById('batchDeleteCount').textContent = App.selectedIds.length;
      batch.disabled = true;
      const searchBox = document.getElementById('baseDataSearch');
      searchBox.value = pg.search;
      searchBox.placeholder = ({
        teachers: '搜索姓名', classrooms: '搜索教室名称', courses: '搜索课程名称',
        classes: '搜索班级或专业名称', students: '搜索学号或姓名',
        majors: '搜索专业名称', timeSlots: '搜索日期、星期、节次或时间',
      })[type];
      document.getElementById('baseDataPageSize').value = String(pg.pageSize);
      const info = document.getElementById('baseDataPaginationInfo');
      info.textContent = '';
      document.getElementById('baseDataPagination').innerHTML = '';
      App.utils.renderTable('baseDataTable', [{ header: '' }], [], '正在加载…');

      const params = { skip: (pg.page - 1) * pg.pageSize, limit: pg.pageSize };
      if (pg.search) {
        params.search = pg.search;
        if (type === 'classes') params.include_major = true;
      }
      try {
        if (slots) {
          const select = document.getElementById('slotPeriodSelect');
          if (!base.periods) {
            const { data } = await App.api.get('/time-slots/periods', { signal, quiet: true });
            if (signal.aborted) return;
            const periods = data.items;
            const previous = Number(select.value) || App.scheduler.periodId;
            const period = periods.find(p => p.id === previous) || periods.find(p => p.active_version_id) || periods[0];
            select.innerHTML = '';
            if (period) {
              periods.forEach(p => select.add(new Option(`#${p.id} · ${p.start_date} 起 ${p.weeks} 周`, String(p.id))));
              select.value = String(period.id);
            } else select.add(new Option('暂无托管批次', ''));
            base.periods = periods;
          }
          if (select.value) params.period_id = select.value;
        }
        const data = await base.list(type, params, signal);
        if (signal.aborted) return;
        const lastPage = Math.max(1, Math.ceil(data.total / pg.pageSize));
        if (pg.page > lastPage) {
          // 删除末页最后一条后，回到仍有数据的相邻页。
          pg.page = lastPage;
          return App.pages.renderBaseDataTable();
        }
        let columns;
        switch (type) {
          case 'teachers':
            columns = [
              { header: 'ID', key: 'id', width: '60px' },
              { header: '姓名', key: 'name' },
              { header: '类型', key: 'teacher_type', render: (r) => `<span class="badge ${r.teacher_type === 'full_time' ? 'badge-info' : 'badge-warning'}">${r.teacher_type === 'full_time' ? '专任' : '兼职'}</span>` },
              { header: '最大场次', key: 'max_slots', render: r => r.max_slots ?? '--', width: '80px' },
              { header: '当前场次', key: 'current_slots', render: r => r.current_slots ?? '--', width: '80px' },
              { header: '关联监考', key: 'current_slots', width: '100px', render: (r) => `<button class="btn btn-info btn-xs" onclick="App.handlers.viewTeacherExams(${r.id})"><i class="fas fa-user-clock"></i> ${r.current_slots || 0}场</button>` },
              { header: '启用', key: 'is_active', render: (r) => `<span class="badge ${r.is_active !== false ? 'badge-success' : 'badge-danger'}">${r.is_active !== false ? '是' : '否'}</span>` },
            ];
            break;
          case 'classrooms':
            columns = [
              { header: 'ID', key: 'id', width: '60px' },
              { header: '名称', key: 'name' },
              { header: '容量', key: 'capacity', width: '80px' },
              { header: '类型', key: 'room_type', render: (r) => `<span class="badge badge-info">${App.utils.escapeHtml(r.room_type === 'regular' ? '普通' : '阶梯')}</span>` },
              { header: '楼栋', key: 'building' },
              { header: '楼层', key: 'floor', width: '60px' },
              { header: '启用', key: 'is_active', render: (r) => `<span class="badge ${r.is_active !== false ? 'badge-success' : 'badge-danger'}">${r.is_active !== false ? '是' : '否'}</span>` },
            ];
            break;
          case 'courses':
            const dayNames = ['', '周一', '周二', '周三', '周四', '周五'];
            const tsMap = new Map();
            if (data.items.some(item => item.dept_assigned_time_slot_id)) {
              const templates = await App.basePage.list('timeSlots', { templates_only: true, limit: 20 }, signal);
              if (signal.aborted) return;
              templates.items.forEach(slot => tsMap.set(slot.id, slot));
            }
            columns = [
              { header: 'ID', key: 'id', width: '60px' },
              { header: '课程名称', key: 'name' },
              { header: '类型', key: 'course_type', render: (r) => `<span class="badge ${r.course_type === 'public' ? 'badge-info' : 'badge-warning'}">${r.course_type === 'public' ? '公共课' : '专业课'}</span>` },
              { header: 'AB卷', key: 'needs_ab', render: (r) => `<span class="badge ${r.needs_ab ? 'badge-warning' : 'badge-gray'}">${r.needs_ab ? '是' : '否'}</span>` },
              { header: '分配日期', key: 'dept_assigned_date', width: '80px', render: (r) => r.dept_assigned_date ? (dayNames[r.dept_assigned_date] || r.dept_assigned_date) : '--' },
              { header: '分配时段', key: 'dept_assigned_time_slot_id', width: '160px', render: (r) => {
                const ts = tsMap.get(r.dept_assigned_time_slot_id);
                if (ts) {
                  const dayName = dayNames[ts.day_of_week] || '';
                  return App.utils.escapeHtml(`${dayName} ${ts.slot_code} ${ts.start_time}-${ts.end_time}`);
                }
                return r.dept_assigned_time_slot_id || '--';
              }},
              { header: '关联班级', key: 'linked_class_count', width: '100px', render: (r) => {
                const count = r.linked_class_count || (r.linked_classes ? r.linked_classes.length : 0);
                return `<button class="btn btn-info btn-xs" onclick="App.handlers.viewCourseClasses(${r.id})"><i class="fas fa-users"></i> ${count || 0}个班</button>`;
              }},
              { header: '启用', key: 'is_active', render: (r) => `<span class="badge ${r.is_active !== false ? 'badge-success' : 'badge-danger'}">${r.is_active !== false ? '是' : '否'}</span>` },
            ];
            break;
          case 'classes':
            columns = [
              { header: 'ID', key: 'id', width: '60px' },
              { header: '班级名称', key: 'name' },
              { header: '专业', key: 'major_name' },
              { header: '年级', key: 'grade', width: '80px', render: (r) => r.grade ? `${r.grade}级` : '--' },
              { header: '人数', key: 'student_count', render: r => r.student_count ?? '--', width: '60px' },
            ];
            break;
          case 'students':
            columns = [
              { header: 'ID', key: 'id', width: '60px' },
              { header: '学号', key: 'student_no' },
              { header: '姓名', key: 'name' },
              { header: '班级', key: 'class_name', render: (r) => App.utils.escapeHtml(r.class_name || '--') },
              { header: '年级', key: 'grade', width: '60px', render: (r) => r.grade ? `${r.grade}级` : '--' },
            ];
            break;
          case 'majors':
            columns = [
              { header: 'ID', key: 'id', width: '60px' },
              { header: '专业名称', key: 'name' },
            ];
            break;
          case 'timeSlots': {
            columns = [
              { header: 'ID', key: 'id', width: '60px' },
              { header: '星期', key: 'day_of_week', render: (r) => ['一', '二', '三', '四', '五'][r.day_of_week - 1] || r.day_of_week, width: '60px' },
              { header: '时段', key: 'slot_code', width: '80px' },
              { header: '开始时间', key: 'start_time' },
              { header: '结束时间', key: 'end_time' },
              { header: '连续', key: 'is_continuous', render: (r) => `<span class="badge ${r.is_continuous !== false ? 'badge-success' : 'badge-danger'}">${r.is_continuous !== false ? '是' : '否'}</span>` },
              { header: '考试日期', key: 'exam_date', render: r => App.utils.escapeHtml(r.exam_date || '模板') },
            ];
            break;
          }
        }

        if (canWrite) columns.push({
          header: '操作', width: '90px', render: r => `<div class="flex gap-1">
            <button class="btn btn-primary btn-xs" aria-label="编辑" onclick="App.handlers.editItem('${type}', ${r.id})"><i class="fas fa-edit"></i></button>
            ${canDelete ? `<button class="btn btn-danger btn-xs" aria-label="删除" onclick="App.handlers.deleteItem('${type}', ${r.id})"><i class="fas fa-trash"></i></button>` : ''}
          </div>`,
        });
        if (canDelete) columns.unshift({
          header: '<input type="checkbox" aria-label="全选本页" class="form-checkbox" id="selectAllCheckbox" onclick="App.handlers.toggleSelectAllRows(this.checked)">',
          render: r => `<input type="checkbox" class="form-checkbox row-checkbox" value="${r.id}" ${App.selectedIds.includes(r.id) ? 'checked' : ''} onchange="App.handlers.handleRowSelect(this)">`,
          width: '40px',
        });
        pg.total = data.total;
        base.rows = data.items;
        App.utils.renderTable('baseDataTable', columns, data.items);
        App.utils.renderPagination('baseDataPagination', 'baseDataPaginationInfo', pg.page, pg.pageSize, pg.total, 'App.handlers.goToBaseDataPage');
        App.handlers.updateBatchDeleteUI();
      } catch (error) {
        if (signal.aborted) return;
        App.utils.renderTable('baseDataTable', [{ header: '' }], [], '加载失败，请重新搜索或切换标签重试');
        App.utils.showToast(error.message || '加载基础资料失败', 'error');
      }
    },

    // ---- 自动排考 ----
    async scheduler() {
      await Promise.all([App.handlers.loadPeriods(), App.scheduler.read()]);
      const period = App.scheduler.job?.period_id;
      if (App.scheduler.active && App.scheduler.periods.some(p => p.id === period) && period !== App.scheduler.periodId) {
        document.getElementById('schedulerPeriodSelect').value = String(period);
        await App.handlers.choosePeriod();
      }
      try {
        const allCourses = await App.api.getList('/courses/?all=true');
        App.cache.courses = allCourses;
        const courses = allCourses.filter(c => c.is_active !== false);
        const previous = App.scheduler.courses;
        const selected = App.scheduler.selectedCourses;
        const allSelected = previous.every(c => selected.has(String(c.id)));
        App.scheduler.courses = courses;
        App.scheduler.selectedCourses = new Set(courses.map(c => String(c.id)).filter(id => allSelected || selected.has(id)));
        document.getElementById('courseSelectAll').checked = allSelected;
        App.handlers.filterCourseList();
      } catch {
        App.scheduler.courses = [];
        App.scheduler.selectedCourses.clear();
        document.getElementById('schedulerCourseList').innerHTML = '<tr><td colspan="6" class="text-center text-gray-400 py-8">加载课程列表失败</td></tr>';
      }
      // Load schedule config
      try {
        const configRes = await App.api.get('/scheduler/config');
        const cfg = configRes.data || {};
        const fixedCount = cfg.fixed_teachers_per_room || 2;
        const radio = document.querySelector(`input[name="fixedTeachersPerRoom"][value="${fixedCount}"]`);
        if (radio) radio.checked = true;
        const maxDaysEl = document.getElementById('enableMaxDaysConstraint');
        const continuityEl = document.getElementById('enableDayContinuityConstraint');
        const maxDaysLimitEl = document.getElementById('maxDaysLimit');
        if (maxDaysEl) maxDaysEl.checked = cfg.enable_max_days_constraint !== false;
        if (continuityEl) continuityEl.checked = cfg.enable_day_continuity_constraint !== false;
        if (maxDaysLimitEl) maxDaysLimitEl.value = cfg.max_days || 3;
      } catch { /* ignore */ }
    },

    // ---- 排考结果 ----
    async results() {
      const select = document.getElementById('resultVersionSelect');
      const panel = document.getElementById('resultValidationReport');
      select.innerHTML = '<option value="">请选择排考版本</option>';
      panel.textContent = '正在读取版本列表…';
      const official = document.getElementById('officialVersion');
      official.textContent = '正在核对当前版本…';
      App.cache.versionIndex = null;
      try {
        const { data } = await App.api.get('/scheduler/versions');
        const versions = data.items;
        App.cache.versionIndex = data;
        App.cache.versions = versions;
        const current = versions.find(v => v.id === data.active_version_id);
        official.textContent = current
          ? `正式考表 · 批次 #${current.period_id} · 版本 #${current.id} · 修订 ${data.revision}`
          : '暂无已发布的托管版本，既有考表只读';
        for (const version of versions) {
          const state = version.active ? '生效中' : version.status === 'draft' ? '草稿' : '历史版本';
          const label = App.validation.label(version.validation_status);
          const period = version.period_id ? '批次 #' + version.period_id : '未托管';
          select.add(new Option(`${period} · ${version.version_no || 'V' + version.id} · ${App.versions.kind(version.kind)} · ${state} · ${label}`, String(version.id)));
        }
        panel.textContent = versions.length ? '选择版本可查看校验报告及可用操作。' : '暂无排考版本。';
      } catch {
        panel.textContent = '无法读取版本列表，请稍后重试。';
        official.textContent = '无法读取正式版本，请刷新重试。';
      }
      // Load current view
      await App.handlers.switchResultView(App.currentResultView);
    },

    // ---- 手动微调 ----
    async adjustments() {
      await App.pages.loadAdjustmentsTable();
    },

    async loadAdjustmentsTable() {
      try {
        const response = await App.api.get('/exams/?limit=1000');
        App.cache.examOverview = response;
        let items = response.data?.items || [];

        // 每个 exam_classroom 展开为一行，支持精确微调
        let rows = [];
        for (const e of items) {
          const dayName = e.time_slot?.day_name || '';
          const dayOrderMap = { '周一': 1, '周二': 2, '周三': 3, '周四': 4, '周五': 5, '周六': 6, '周日': 7 };
          const dayOfWeek = e.time_slot?.day_of_week ?? dayOrderMap[dayName] ?? 99;
          const slotCode = e.time_slot?.slot_code || '';
          const slotOrder = { T1: 1, T2: 2, T3: 3, T4: 4, T5: 5 };
          const slotIdx = slotOrder[slotCode] ?? 99;
          for (const ec of (e.classrooms || [])) {
            const fixedTeachers = (e.teachers || []).filter(t => t.role === 'fixed' && t.classroom_id === ec.classroom_id);
            const patrolTeachers = (e.teachers || []).filter(t => t.role === 'patrol');
            rows.push({
              exam_id: e.id,
              course_id: e.course_id,
              course_name: e.course_name || '',
              course_type: e.course_type || '',
              day_name: dayName,
              day_of_week: dayOfWeek,
              slot_code: slotCode,
              slot_order: slotIdx,
              time_slot_id: e.time_slot?.id ?? null,
              classroom_id: ec.classroom_id,
              classroom_name: ec.classroom_name || '',
              capacity: ec.capacity || 0,
              total_students: ec.total_students || 0,
              classes: ec.classes || [],
              fixed_teachers: fixedTeachers,
              patrol_teachers: patrolTeachers,
              exam_label: e.exam_label || '',
            });
          }
        }

        // 按时间排序（先按星期，再按时段）
        rows.sort((a, b) => {
          if (a.day_of_week !== b.day_of_week) return a.day_of_week - b.day_of_week;
          return (a.slot_order || 99) - (b.slot_order || 99);
        });

        const pg = App.pagination.adjustments;

        // Filter
        const searchInput = document.getElementById('adjustmentSearch');
        const typeFilter = document.getElementById('adjustmentFilterType');
        const search = searchInput ? searchInput.value.toLowerCase() : '';
        const fType = typeFilter ? typeFilter.value : '';

        let filtered = rows;
        if (search) {
          filtered = filtered.filter(r =>
            r.course_name.toLowerCase().includes(search) ||
            r.classroom_name.toLowerCase().includes(search) ||
            (r.fixed_teachers || []).some(t => (t.teacher_name || '').toLowerCase().includes(search))
          );
        }
        if (fType) {
          filtered = filtered.filter(r => r.course_type === fType);
        }

        pg.total = filtered.length;
        const start = (pg.page - 1) * pg.pageSize;
        const pageData = filtered.slice(start, start + pg.pageSize);

        const columns = [
          { header: '', render: (r) => `<input type="checkbox" class="form-checkbox" value="${r.exam_id}-${r.classroom_id}">`, width: '40px' },
          { header: '日期', key: 'day_name' },
          { header: '时段', key: 'slot_code' },
          { header: '课程', key: 'course_name' },
          { header: '类型', key: 'course_type', render: (r) => App.utils.courseTypeBadge(r.course_type) },
          { header: '教室', key: 'classroom_name', render: (r) => App.utils.escapeHtml(r.classroom_name) },
          { header: '人数', key: 'total_students', render: (r) => `${r.total_students}/${r.capacity}` },
          { header: '班级', render: (r) => (r.classes || []).map(c => App.utils.escapeHtml(c.class_name)).join(', ') || '--' },
          { header: '固定监考', render: (r) => (r.fixed_teachers || []).map(t => App.utils.escapeHtml(t.teacher_name)).join(', ') || '--' },
          { header: '流动监考', render: (r) => (r.patrol_teachers || []).map(t => App.utils.escapeHtml(t.teacher_name)).join(', ') || '--' },
          { header: '操作', render: (r) => `
            <div class="flex gap-1 flex-wrap">
              <button class="btn btn-warning btn-xs" onclick="App.handlers.openExamAdjustModal(${r.exam_id}, ${r.classroom_id}, '${App.utils.escapeHtml(r.classroom_name)}')"><i class="fas fa-exchange-alt"></i> 调整安排</button>
              <button class="btn btn-primary btn-xs" onclick="App.handlers.openChangeTeacherModal(${r.exam_id}, ${r.classroom_id}, '${App.utils.escapeHtml(r.classroom_name)}')"><i class="fas fa-user"></i> 换教师</button>
            </div>
          `, minWidth: '200px' },
        ];
        App.utils.renderTable('adjustmentTable', columns, pageData);
        App.utils.renderPagination('adjustmentPagination', 'adjustmentPaginationInfo', pg.page, pg.pageSize, pg.total, 'App.handlers.goToAdjustmentPage');
      } catch (err) {
        console.error('加载排考数据失败:', err);
        document.getElementById('adjustmentTableBody').innerHTML = '<tr><td colspan="11" class="text-center text-gray-400 py-8">加载排考数据失败，请先执行自动排考</td></tr>';
      }
    },

    // ---- 教师调剂 ----
    async transfer() {
      await App.pages.loadTeacherSelects();
    },

    async loadTeacherSelects() {
      try {
        const teachers = await App.api.getList('/teachers/');
        App.cache.teachers = teachers;
        const options = teachers.map(t => `<option value="${t.id}">${App.utils.escapeHtml(t.name)} (${t.current_slots || 0}场/${t.max_slots || 0}场)</option>`).join('');
        document.getElementById('teacherASelect').innerHTML = '<option value="">--请选择--</option>' + options;
        document.getElementById('teacherBSelect').innerHTML = '<option value="">--请选择--</option>' + options;
      } catch {
        App.utils.showToast('加载教师列表失败', 'error');
      }
    },

    // ---- 导入导出 ----
    async importExport() {
      if (!['admin', 'exporter'].includes(App.identity?.role)) return;
      const picker = document.getElementById('exportVersion');
      const note = document.getElementById('exportScope');
      const previous = picker.value;
      picker.disabled = true;
      note.textContent = '正在读取版本…';
      const request = Symbol();
      App.exportRequest = request;
      try {
        const { data } = await App.api.get('/scheduler/versions');
        if (request !== App.exportRequest) return;
        picker.replaceChildren(new Option('现行考表（下载时的正式安排）', ''));
        for (const version of data.items) {
          const state = version.active ? '生效中' : version.status === 'draft' ? '草稿' : '归档';
          const batch = version.period_id ? '批次 #' + version.period_id : '旧版本';
          const option = new Option([batch, '#' + version.id, version.version_no, state,
            App.validation.label(version.validation_status)].join(' · '), String(version.id));
          option.dataset.state = state;
          picker.add(option);
        }
        picker.value = previous;
        picker.onchange = () => {
          note.textContent = picker.selectedIndex < 0 ? '之前选择的版本已不存在，请重新选择。'
            : picker.value ? '只导出选定版本。草稿及历史安排请勿当作现行考表分发。'
            : '导出当前正式安排，版本切换后将以新安排为准。';
        };
        picker.onchange();
      } catch {
        if (request !== App.exportRequest) return;
        note.textContent = '版本列表加载失败，请重新进入本页后再导出。';
        return;
      }
      picker.disabled = false;
    },

    // ---- 审计日志 ----
    async auditLogs() {
      await App.pages.loadAuditLogsTable();
    },

    async loadAuditLogsTable() {
      try {
        const pg = App.pagination.auditLogs;
        const params = new URLSearchParams();
        params.set('page', pg.page);
        params.set('page_size', pg.pageSize);
        const opType = document.getElementById('auditOperationType');
        if (opType && opType.value) params.set('operation_type', opType.value);
        const dateFrom = document.getElementById('auditDateFrom');
        if (dateFrom && dateFrom.value) params.set('date_from', dateFrom.value);
        const dateTo = document.getElementById('auditDateTo');
        if (dateTo && dateTo.value) params.set('date_to', dateTo.value);
        const search = document.getElementById('auditSearch');
        if (search && search.value) params.set('search', search.value);

        const data = await App.api.get(`/audit-logs/?${params.toString()}`);
        const payload = data.data || {};
        const logs = payload.items || [];
        const total = payload.total || logs.length;

        const columns = [
          { header: 'ID', key: 'id', width: '80px' },
          { header: '时间', key: 'created_at', render: (r) => App.utils.formatDateTime(r.created_at) },
          { header: '操作人', key: 'operator_name' },
          { header: '操作类型', key: 'operation_type', render: (r) => App.utils.operationTypeBadge(r.operation_type) },
          { header: '实体', key: 'entity_name', render: (r) => `<div class="text-xs">${App.utils.escapeHtml(r.entity_type || '')}: ${App.utils.escapeHtml(r.entity_name || '')}</div>` },
          { header: '变更前', key: 'before_value', render: (r) => `<div class="text-xs text-gray-600 max-w-xs truncate">${App.utils.escapeHtml(JSON.stringify(r.before_value || {}).substring(0, 100))}</div>` },
          { header: '变更后', key: 'after_value', render: (r) => `<div class="text-xs text-gray-600 max-w-xs truncate">${App.utils.escapeHtml(JSON.stringify(r.after_value || {}).substring(0, 100))}</div>` },
          { header: '原因', key: 'reason', render: (r) => `<div class="text-xs">${App.utils.escapeHtml(r.reason || '--')}</div>` },
        ];
        App.utils.renderTable('auditLogTable', columns, logs);
        App.utils.renderPagination('auditPagination', 'auditPaginationInfo', pg.page, pg.pageSize, total, 'App.handlers.goToAuditPage');
      } catch {
        document.getElementById('auditLogTableBody').innerHTML = '<tr><td colspan="8" class="text-center text-gray-400 py-8">加载审计日志失败</td></tr>';
      }
    },
  },

  // ==========================================
  // 辅助渲染函数
  // ==========================================
  renderSchedulerCourseList(courses) {
    const tbody = document.getElementById('schedulerCourseList');
    if (!courses || courses.length === 0) {
      tbody.innerHTML = '<tr><td colspan="6" class="text-center text-gray-400 py-8">暂无课程数据</td></tr>';
      return;
    }
    const statusMap = {
      scheduled: { text: '已排', cls: 'badge-success' },
      partial: { text: '部分未排', cls: 'badge-warning' },
      unscheduled: { text: '未排', cls: 'badge-gray' },
    };
    tbody.innerHTML = courses.map(c => {
      const st = statusMap[c.schedule_status] || statusMap.unscheduled;
      return `
      <tr>
        <td><input type="checkbox" class="form-checkbox course-checkbox" value="${c.id}" ${App.scheduler.selectedCourses.has(String(c.id)) ? 'checked' : ''}></td>
        <td>${App.utils.escapeHtml(c.name || c.course_name || '')}</td>
        <td>${App.utils.courseTypeBadge(c.course_type)}</td>
        <td><div class="text-sm">${c.student_count !== undefined ? c.student_count + '人' : '--'}</div>${c.needs_ab ? `<div class="text-xs text-gray-500">A: ${c.a_student_count || 0} / B: ${c.b_student_count || 0}</div>` : ''}</td>
        <td>${App.utils.escapeHtml(c.exam_form || '笔试')}</td>
        <td><button class="badge ${st.cls} cursor-pointer" style="border:none;" onclick="App.handlers.viewCourseScheduleStatus(${c.id}, '${App.utils.escapeHtml(c.name || c.course_name || '').replace(/'/g, '\\\'')}', '${c.schedule_status || 'unscheduled'}')">${st.text}</button></td>
      </tr>
    `;
    }).join('');
    // Bind checkbox events
    tbody.querySelectorAll('.course-checkbox').forEach(cb => {
      cb.addEventListener('change', (e) => {
        if (e.target.checked) App.scheduler.selectedCourses.add(e.target.value);
        else App.scheduler.selectedCourses.delete(e.target.value);
      });
    });
  },

  // ==========================================
  // 事件处理函数
  // ==========================================
  handlers: {
    // --- Navigation ---
    goToBaseDataPage(page) {
      App.pagination[App.currentBaseDataType].page = page;
      return App.pages.renderBaseDataTable();
    },
    goToAdjustmentPage(page) { App.pagination.adjustments.page = page; App.pages.loadAdjustmentsTable(); },
    goToAuditPage(page) { App.pagination.auditLogs.page = page; App.pages.loadAuditLogsTable(); },

    // --- Base Data ---
    searchBaseData() {
      const pg = App.pagination[App.currentBaseDataType];
      pg.search = document.getElementById('baseDataSearch').value.trim();
      App.selectedIds = [];
      return App.handlers.goToBaseDataPage(1);
    },
    changePageSize() {
      const pg = App.pagination[App.currentBaseDataType];
      pg.pageSize = Number(document.getElementById('baseDataPageSize').value);
      App.selectedIds = [];
      return App.handlers.goToBaseDataPage(1);
    },
    openAddModal() {
      return App.handlers.openBaseForm(App.currentBaseDataType);
    },
    editItem(type, id) {
      const row = App.basePage.rows.find(item => item.id === id);
      if (type !== App.currentBaseDataType || !row) {
        App.utils.showToast('当前页没有这条记录，请刷新后再试。', 'warning');
        return;
      }
      return App.handlers.openBaseForm(type, row);
    },
    async openBaseForm(type, row) {
      const fields = App.fieldDefs[type];
      if (!fields || type === 'timeSlots' || !['admin', 'operator'].includes(App.identity?.role)) return;
      const signal = App.basePage.beginDetail();
      let courseSlots;
      if (type === 'courses') {
        try {
          courseSlots = await App.utils.courseSlots(row?.id, signal);
        } catch (error) {
          if (!signal.aborted) App.utils.showToast(error.message || '无法核对公共课时段。', 'error');
          return;
        }
        if (signal.aborted) return;
      }
      const html = fields.map(f => {
        const value = row?.[f.key] ?? '';
        let control;
        if (f.key === 'dept_assigned_time_slot_id') {
          control = App.utils.renderCourseSlotSelect(value, courseSlots);
        } else if (f.type === 'select') {
          const options = f.options.map(o =>
            `<option value="${o.v}" ${String(o.v) === String(value) ? 'selected' : ''}>${App.utils.escapeHtml(o.t)}</option>`
          );
          control = `<select class="form-select" id="form_${f.key}">${options.join('')}</select>`;
        } else {
          const safe = App.utils.escapeHtml(String(value)).replaceAll('"', '&quot;');
          control = `<input type="${f.type || 'text'}" class="form-input" id="form_${f.key}" value="${safe}" ${f.required ? 'required' : ''}>`;
        }
        return `<div class="form-group"><label class="form-label" for="form_${f.key}">${f.label}${f.required ? ' *' : ''}</label>${control}</div>`;
      }).join('');
      const title = { teachers: '教师', classrooms: '教室', classes: '班级', students: '学生', courses: '课程', majors: '专业' }[type];
      App.utils.showModal((row ? '编辑' : '新增') + title, html,
        () => App.handlers.submitBaseForm(type, row, courseSlots, signal), '保存');
    },
    async submitBaseForm(type, row, courseSlots, signal) {
      if (signal.aborted) return false;
      const button = document.getElementById('modalConfirmBtn');
      button.disabled = true;
      try {
        const data = {};
        for (const f of App.fieldDefs[type]) {
          const raw = document.getElementById('form_' + f.key).value.trim();
          if (f.required && raw === '') throw new Error(f.label + '不能为空');
          if (raw === '' && f.type === 'number') continue;
          data[f.key] = f.type === 'number' ? Number(raw) : raw;
        }
        if (type === 'students') {
          // 学生接口使用班级编号，原班名、年级未变化时可直接复用。
          if (row?.class_name === data.class_name && row.grade === data.grade) {
            data.class_id = row.class_id;
          } else {
            const args = { exact_name: data.class_name, grade: data.grade, limit: 1 };
            const matches = await App.basePage.list('classes', args, signal);
            if (signal.aborted || document.getElementById('modalConfirmBtn') !== button) return false;
            const match = matches.items[0];
            if (matches.total !== 1 || match?.name !== data.class_name || match.grade !== data.grade) {
              throw new Error('请核对班级名称和年级。');
            }
            data.class_id = match.id;
          }
          delete data.class_name;
          delete data.grade;
        }
        if (type === 'courses') {
          if (data.course_type === 'major') {
            if (row?.dept_assigned_time_slot_id) throw new Error('暂不支持直接将已指定时段的公共课改为专业课。');
            delete data.dept_assigned_date;
            delete data.dept_assigned_time_slot_id;
          } else {
            const { slots, occupied } = courseSlots;
            const id = data.dept_assigned_time_slot_id;
            const slot = slots.find(s => s.id === id);
            const unchanged = row && id && id === row.dept_assigned_time_slot_id &&
              data.dept_assigned_date === row.dept_assigned_date && data.needs_ab === String(row.needs_ab);
            if (!unchanged || slot) {
              if (!slot || slot.day_of_week !== data.dept_assigned_date) throw new Error('请核对指定星期和周模板时段。');
              const next = data.needs_ab === 'true' && App.utils.pairedSlot(slot, slots);
              if (data.needs_ab === 'true' && !next) throw new Error('AB 卷需要连续的两个时段。');
              if (occupied.has(id) || (next && occupied.has(next.id))) throw new Error('所选时段已被其他公共课占用。');
            }
          }
        }
        const path = App.basePage.path(type);
        if (row) await App.api.put(path + row.id, data);
        else await App.api.post(path, data);
        App.utils.showToast(row ? '更新成功' : '添加成功', 'success');
        if (!signal.aborted) App.pages.renderBaseDataTable();
        return document.getElementById('modalConfirmBtn') === button;
      } catch (error) {
        if (!signal.aborted) App.utils.showToast(error.message || '保存失败', 'error');
        return false;
      } finally {
        button.disabled = false;
      }
    },
    deleteItem(type, id) {
      const signal = App.basePage.beginDetail();
      App.utils.showModal('确认删除', '确定要删除这条记录吗？此操作不可撤销。', async () => {
        if (signal.aborted || type !== App.currentBaseDataType) return;
        try {
          await App.api.delete(App.basePage.path(type) + id);
          if (signal.aborted) return;
          App.selectedIds = App.selectedIds.filter(selected => selected !== id);
          App.utils.showToast('删除成功', 'success');
          App.pages.renderBaseDataTable();
        } catch (error) {
          App.utils.showToast(error.message || '删除失败', 'error');
        }
      }, '删除', '取消', 'btn-danger');
    },
    async viewCourseClasses(courseId) {
      const signal = App.basePage.beginDetail();
      const courseName = App.basePage.rows.find(row => row.id === courseId)?.name || ('课程 #' + courseId);
      try {
        const res = await App.api.get(`/courses/${courseId}/classes`, { signal, quiet: true });
        if (signal.aborted) return;
        const classes = (res.data && res.data.classes) ? res.data.classes : [];
        // 按专业排序（major_id 升序），同专业按班级名称升序
        classes.sort((a, b) => {
          const ma = a.major_id || 0;
          const mb = b.major_id || 0;
          if (ma !== mb) return ma - mb;
          return (a.class_name || '').localeCompare(b.class_name || '', 'zh-CN');
        });
        let html = '';
        if (classes.length === 0) {
          html = '<div class="empty-state"><i class="fas fa-users"></i><p>该课程暂无关联班级</p></div>';
        } else {
          // 按专业分组显示
          let currentMajor = null;
          html = '<div class="space-y-3">';
          classes.forEach(c => {
            const majorName = c.major_name || '未分配专业';
            if (majorName !== currentMajor) {
              if (currentMajor !== null) html += '</div></div></div>';
              currentMajor = majorName;
              html += `<div class="card"><div class="card-header" style="padding:10px 16px;background:#F9FAFB;"><h4 class="text-sm font-semibold text-gray-700"><i class="fas fa-graduation-cap text-primary mr-2"></i>${App.utils.escapeHtml(majorName)}</h4></div><div class="card-body" style="padding:12px 16px;"><div class="grid grid-cols-3 gap-2">`;
            }
            html += `<div class="flex items-center gap-2 p-2 bg-gray-50 rounded text-sm text-gray-700"><i class="fas fa-user-graduate text-gray-400"></i><span>${App.utils.escapeHtml(c.class_name || '--')}</span><span class="text-xs text-gray-400">(${c.grade}级)</span></div>`;
          });
          if (currentMajor !== null) html += '</div></div></div>';
          html += '</div>';
        }
        App.utils.showModal(`${courseName} - 关联班级（共${classes.length}个班）`, html, null);
      } catch (e) {
        if (!signal.aborted) App.utils.showToast('加载班级列表失败', 'error');
      }
    },
    viewCourseScheduleStatus(courseId, courseName, scheduleStatus) {
      const allCourses = App.scheduler.courses || App.cache.courses || [];
      const course = allCourses.find(c => String(c.id) === String(courseId));
      if (!course) {
        App.utils.showToast('课程数据未加载，请刷新页面', 'warning');
        return;
      }
      const scheduled = course.scheduled_classes || [];
      const unscheduled = course.unscheduled_classes || [];
      const statusText = { scheduled: '已排', partial: '部分未排', unscheduled: '未排' }[scheduleStatus] || '未排';

      let html = '<div class="space-y-4">';
      html += `<div class="text-sm text-gray-500">排考状态：<span class="badge ${scheduleStatus === 'scheduled' ? 'badge-success' : scheduleStatus === 'partial' ? 'badge-warning' : 'badge-gray'}">${statusText}</span></div>`;

      if (scheduled.length > 0) {
        html += '<div><div class="text-sm font-semibold text-gray-700 mb-2"><i class="fas fa-check-circle text-success mr-1"></i>已排班级（' + scheduled.length + '个）</div><div class="grid grid-cols-3 gap-2">';
        scheduled.forEach(c => {
          html += `<div class="flex items-center gap-2 p-2 bg-green-50 rounded text-sm text-gray-700"><i class="fas fa-user-graduate text-green-500"></i><span>${App.utils.escapeHtml(c.class_name || '--')}</span><span class="text-xs text-gray-400">(${c.grade}级)</span></div>`;
        });
        html += '</div></div>';
      }

      if (unscheduled.length > 0) {
        html += '<div><div class="text-sm font-semibold text-gray-700 mb-2"><i class="fas fa-times-circle text-danger mr-1"></i>未排班级（' + unscheduled.length + '个）</div><div class="grid grid-cols-3 gap-2">';
        unscheduled.forEach(c => {
          html += `<div class="flex items-center gap-2 p-2 bg-gray-50 rounded text-sm text-gray-700"><i class="fas fa-user-graduate text-gray-400"></i><span>${App.utils.escapeHtml(c.class_name || '--')}</span><span class="text-xs text-gray-400">(${c.grade}级)</span></div>`;
        });
        html += '</div></div>';
      }

      if (scheduled.length === 0 && unscheduled.length === 0) {
        html += '<div class="empty-state py-4"><p>该课程暂无关联班级</p></div>';
      }

      html += '</div>';
      App.utils.showModal(`${App.utils.escapeHtml(courseName)} - 排考状态详情`, html, null);
    },
    showExamDetailModal(e) {
      try {
        const labelText = e.exam_label ? ` <span class="badge badge-gray">${e.exam_label}</span>` : '';

        // 按教室名索引固定监考教师（兼容旧数据：classroom_name 可能为空）
        const fixedTeacherByRoom = {};
        const allFixedTeachers = [];
        if (e.teachers) {
          for (const t of e.teachers) {
            if (t.role === 'fixed') {
              allFixedTeachers.push(t.teacher_name);
              if (t.classroom_name) {
                fixedTeacherByRoom[t.classroom_name] = t.teacher_name;
              }
            }
          }
        }

        // 教室详情表格
        let classroomsHtml = '';
        if (e.classrooms && e.classrooms.length > 0) {
          classroomsHtml = '<table class="data-table text-xs" style="margin-bottom: 12px;"><thead><tr><th>教室</th><th>考试人次</th><th>涉考班级</th><th>监考老师</th></tr></thead><tbody>';
          for (const cr of e.classrooms) {
            const classesText = (cr.classes || []).map(c => `${App.utils.escapeHtml(c.class_name)}(${c.student_count}人)`).join('、') || '--';
            let teacherName = fixedTeacherByRoom[cr.classroom_name];
            if (!teacherName && allFixedTeachers.length === 1) {
              teacherName = allFixedTeachers[0];
            }
            const teacherCellHtml = teacherName
              ? App.utils.escapeHtml(teacherName)
              : '<span class="text-red-500">未分配</span>';
            classroomsHtml += `<tr>
              <td>${App.utils.escapeHtml(cr.classroom_name)}</td>
              <td>${cr.total_students}人</td>
              <td>${classesText}</td>
              <td>${teacherCellHtml}</td>
            </tr>`;
          }
          classroomsHtml += '</tbody></table>';
        } else {
          classroomsHtml = '<p class="text-sm text-gray-400 mb-3">暂无教室安排</p>';
        }

        // 流动监考
        let teachersHtml = '';
        if (e.teachers && e.teachers.length > 0) {
          const patrol = e.teachers.filter(t => t.role === 'patrol');
          if (patrol.length > 0) {
            teachersHtml += '<div class="mb-2"><span class="text-xs font-semibold text-gray-600">流动监考：</span>';
            teachersHtml += patrol.map(t => {
              const displayGroup = t.patrol_group_name ? App.utils.mapPatrolGroupName(t.patrol_group_name) : '';
              const group = displayGroup ? ` (${App.utils.escapeHtml(displayGroup)})` : '';
              return `<span class="text-xs px-2 py-1 rounded bg-orange-50 text-orange-700 mr-1">${App.utils.escapeHtml(t.teacher_name)}${group}</span>`;
            }).join('');
            teachersHtml += '</div>';
          }
        } else {
          teachersHtml = '<p class="text-sm text-gray-400 mb-3">暂无教师安排</p>';
        }

        const totalText = e.total_students ? `<span class="text-xs text-gray-500 ml-2">共 ${e.total_students} 人次</span>` : '';

        const html = `
          <div class="mb-3 flex items-center gap-2">
            <span class="text-sm font-semibold text-gray-700">${App.utils.escapeHtml(e.course_name)}${labelText}</span>
            ${totalText}
          </div>
          <div class="mb-2 text-xs font-semibold text-gray-600">教室安排</div>
          ${classroomsHtml}
          <div class="mb-2 text-xs font-semibold text-gray-600">监考教师</div>
          ${teachersHtml}
        `;

        App.utils.showModal(`${App.utils.escapeHtml(e.course_name)} - 考试详情`, html, null, '确定');
      } catch (err) {
        App.utils.showToast('解析考试数据失败', 'error');
      }
    },
    async viewTeacherExams(teacherId) {
      const signal = App.basePage.beginDetail();
      const teacherName = App.basePage.rows.find(row => row.id === teacherId)?.name;
      try {
        const data = await App.api.get(`/teachers/${teacherId}/exams`, { signal, quiet: true });
        if (signal.aborted) return;
        const d = data.data || {};
        const fixedExams = d.fixed_exams || [];
        const patrolExams = d.patrol_exams || [];

        let html = `<div class="mb-4 p-3 bg-gray-50 rounded-lg text-sm">
          <div class="font-semibold text-gray-800 mb-2">${App.utils.escapeHtml(d.teacher_name || teacherName || '')}</div>
          <div class="grid grid-cols-3 gap-2">
            <div><span class="text-gray-500">固定监考:</span> <span class="badge badge-info">${d.fixed_count || 0}场</span></div>
            <div><span class="text-gray-500">流动监考:</span> <span class="badge badge-warning">${d.patrol_count || 0}场</span></div>
            <div><span class="text-gray-500">场次:</span> ${d.current_slots || 0} / ${d.max_slots || 0}</div>
          </div>
        </div>`;

        if (fixedExams.length > 0) {
          html += '<div class="mb-3 rounded-lg border border-blue-200 overflow-hidden"><div class="px-3 py-2 bg-blue-50 border-b border-blue-200"><h5 class="text-sm font-semibold text-blue-800"><i class="fas fa-user-tie mr-1"></i>固定监考</h5></div><div class="p-2">';
          html += '<table class="data-table"><thead><tr><th>日期</th><th>时段</th><th>课程</th><th>类型</th><th>AB卷</th><th>分配教室</th><th>总人数</th></tr></thead><tbody>';
          for (const e of fixedExams) {
            const total = e.assigned_student_count || 0;
            html += `<tr>
              <td>${App.utils.escapeHtml(e.day_name || '--')}</td>
              <td>${App.utils.escapeHtml(e.slot_code || '--')} ${App.utils.escapeHtml(e.time_range || '')}</td>
              <td style="max-width: 160px; word-break: break-all; white-space: normal;">${App.utils.escapeHtml(e.course_name || '')}</td>
              <td>${App.utils.courseTypeBadge(e.course_type)}</td>
              <td>${e.exam_label ? `<span class="badge badge-gray">${e.exam_label}</span>` : '--'}</td>
              <td>${App.utils.escapeHtml(e.assigned_classroom || '--')}</td>
              <td>${total || '--'}</td>
            </tr>`;
          }
          html += '</tbody></table></div></div>';
        }

        if (patrolExams.length > 0) {
          html += '<div class="mb-3 rounded-lg border border-amber-200 overflow-hidden"><div class="px-3 py-2 bg-amber-50 border-b border-amber-200"><h5 class="text-sm font-semibold text-amber-800"><i class="fas fa-walking mr-1"></i>流动监考</h5></div><div class="p-2">';
          html += '<table class="data-table"><thead><tr><th>日期</th><th>时段</th><th>课程</th><th>类型</th><th>AB卷</th></tr></thead><tbody>';
          for (const e of patrolExams) {
            html += `<tr>
              <td>${App.utils.escapeHtml(e.day_name || '--')}</td>
              <td>${App.utils.escapeHtml(e.slot_code || '--')} ${App.utils.escapeHtml(e.time_range || '')}</td>
              <td style="max-width: 160px; word-break: break-all; white-space: normal;">${App.utils.escapeHtml(e.course_name || '')}</td>
              <td>${App.utils.courseTypeBadge(e.course_type)}</td>
              <td>${e.exam_label ? `<span class="badge badge-gray">${e.exam_label}</span>` : '--'}</td>
            </tr>`;
          }
          html += '</tbody></table></div></div>';
        }

        if (fixedExams.length === 0 && patrolExams.length === 0) {
          html += '<div class="empty-state py-6"><i class="fas fa-inbox"></i><p>该教师暂无监考安排</p></div>';
        }

        App.utils.showModal(`${d.teacher_name || teacherName || ''} - 监考安排`, html, null);
      } catch (e) {
        if (!signal.aborted) App.utils.showToast('加载监考安排失败', 'error');
      }
    },
    toggleSelectAllRows(checked) {
      const checkboxes = document.querySelectorAll('#baseDataTable tbody .row-checkbox');
      checkboxes.forEach(cb => {
        cb.checked = checked;
        const id = parseInt(cb.value);
        if (checked) {
          if (!App.selectedIds.includes(id)) App.selectedIds.push(id);
        } else {
          App.selectedIds = App.selectedIds.filter(sid => sid !== id);
        }
      });
      App.handlers.updateBatchDeleteUI();
    },
    handleRowSelect(checkbox) {
      const id = parseInt(checkbox.value);
      if (checkbox.checked) {
        if (!App.selectedIds.includes(id)) App.selectedIds.push(id);
      } else {
        App.selectedIds = App.selectedIds.filter(sid => sid !== id);
        const selectAll = document.getElementById('selectAllCheckbox');
        if (selectAll) selectAll.checked = false;
      }
      App.handlers.updateBatchDeleteUI();
    },
    updateBatchDeleteUI() {
      const btn = document.getElementById('btnBatchDelete');
      const countSpan = document.getElementById('batchDeleteCount');
      if (btn) btn.disabled = App.selectedIds.length === 0;
      if (countSpan) countSpan.textContent = App.selectedIds.length;
      const selectAll = document.getElementById('selectAllCheckbox');
      if (selectAll) {
        const rows = App.basePage.rows;
        const selected = rows.filter(row => App.selectedIds.includes(row.id)).length;
        selectAll.checked = selected > 0 && selected === rows.length;
        selectAll.indeterminate = selected > 0 && selected < rows.length;
      }
    },
    batchDelete() {
      const type = App.currentBaseDataType;
      if (type === 'timeSlots' || !App.selectedIds.length || App.identity?.role !== 'admin') return;
      const ids = [...App.selectedIds];
      const signal = App.basePage.beginDetail();
      const count = App.basePage.rows.filter(row => ids.includes(row.id)).length;
      const message = `确定删除已选的 ${ids.length} 条数据吗？其中本页 ${count} 条，其他页 ${ids.length - count} 条。此操作不可撤销。`;
      App.utils.showModal('确认删除', message, async () => {
        if (signal.aborted || type !== App.currentBaseDataType) return;
        try {
          const res = await App.api.post('/import-export/batch-delete/' + type, { ids });
          if (signal.aborted) return;
          if (res.code === 0) {
            App.utils.showToast(`成功删除 ${res.data.deleted_count} 条数据`, 'success');
            App.selectedIds = [];
            App.pages.renderBaseDataTable();
          } else {
            App.utils.showToast(res.message || '删除失败', 'error');
          }
        } catch (error) {
          if (!signal.aborted) App.utils.showToast(error.message || '删除失败', 'error');
        }
      }, '删除', '取消', 'btn-danger');
    },
    goToImportPage() {
      App.nav.to('importExport');
    },

    // --- Scheduler ---
    async loadPeriods(selectedId) {
      const select = document.getElementById('schedulerPeriodSelect');
      const previous = selectedId ?? Number(select.value);
      select.disabled = true;
      select.innerHTML = '';
      App.scheduler.periods = [];
      document.getElementById('schedulerPeriodSetup').hidden = true;
      const summary = document.getElementById('periodSummary');
      try {
        const periods = await App.api.getList('/time-slots/periods');
        App.scheduler.periods = periods;
        const canCreate = App.identity?.role === 'admin' || (!periods.length && App.identity?.role === 'operator');
        select.add(new Option('请选择考试批次', ''));
        for (const p of periods) {
          select.add(new Option(`#${p.id} · ${p.start_date} 起 ${p.weeks} 周` +
            (p.active_version_id ? ' · 已发布 #' + p.active_version_id : ''), String(p.id)));
        }
        if (canCreate) select.add(new Option(periods.length ? '另建考试批次' : '生成首个批次', '0'));
        select.value = periods.some(p => p.id === previous) ? String(previous)
          : periods.length === 1 ? String(periods[0].id) : !periods.length && canCreate ? '0' : '';
        select.disabled = false;
        await App.handlers.choosePeriod();
      } catch {
        summary.textContent = '无法读取批次，请重新进入自动排考页面。';
      }
    },
    async choosePeriod() {
      const select = document.getElementById('schedulerPeriodSelect');
      const period = App.scheduler.periods.find(p => p.id === Number(select.value));
      App.scheduler.periodId = period?.id;
      const summary = document.getElementById('periodSummary');
      document.getElementById('schedulerPeriodSetup').hidden = select.value !== '0';
      summary.textContent = '';
      if (!period) return;
      summary.textContent = '正在读取考试日历…';
      try {
        const slots = await App.api.getList('/time-slots/?period_id=' + period.id);
        if (Number(select.value) !== period.id) return;
        const dated = slots.filter(slot => slot.exam_date);
        const dates = [...new Set(dated.map(slot => slot.exam_date))].sort();
        summary.textContent = `共 ${dated.length} 个考试时段，${slots.length - dated.length} 个模板。` + dates.join('、');
      } catch {
        if (Number(select.value) === period.id) summary.textContent = '考试日历读取失败，请重新选择。';
      }
    },
    async generatePeriod() {
      const start_date = document.getElementById('periodStart').value;
      const weeks = Number(document.getElementById('periodWeeks').value);
      const new_period = App.scheduler.periods.length > 0;
      const button = document.getElementById('btnGeneratePeriod');
      if (button.disabled || (App.identity?.role !== 'admin' && (new_period || App.identity?.role !== 'operator'))) return;
      if (new Date(start_date).getUTCDay() !== 1 || ![1, 2, 3, 4].includes(weeks)) {
        App.utils.showToast('请选择起始周一和考试周数。', 'warning');
        return;
      }
      button.disabled = true;
      try {
        const { data } = await App.api.post('/time-slots/generate', { start_date, weeks, new_period });
        App.cache.timeSlots = null;
        await App.handlers.loadPeriods(data.period_id);
        App.utils.showToast('已选择批次 #' + data.period_id, 'success');
      } catch (error) {
        if (error.status === 409) await App.handlers.loadPeriods();
      } finally {
        button.disabled = false;
      }
    },
    selectAllCourses(select) {
      const checkboxes = document.querySelectorAll('#schedulerCourseList .course-checkbox');
      checkboxes.forEach(cb => {
        cb.checked = select;
        if (select) App.scheduler.selectedCourses.add(cb.value);
        else App.scheduler.selectedCourses.delete(cb.value);
      });
      document.getElementById('courseSelectAll').checked = select;
    },
    toggleSelectAll() {
      const all = document.getElementById('courseSelectAll').checked;
      App.handlers.selectAllCourses(all);
    },
    filterCourseList() {
      const input = document.getElementById('courseFilterInput');
      const filter = input.value.toLowerCase();
      const filtered = App.scheduler.courses.filter(c => (c.name || c.course_name || '').toLowerCase().includes(filter));
      App.renderSchedulerCourseList(filtered);
    },
    async saveScheduleConfig() {
      const fixedTeachers = document.querySelector('input[name="fixedTeachersPerRoom"]:checked')?.value || '2';
      const enableMaxDays = document.getElementById('enableMaxDaysConstraint')?.checked ?? true;
      const enableContinuity = document.getElementById('enableDayContinuityConstraint')?.checked ?? true;
      const maxDaysLimit = document.getElementById('maxDaysLimit')?.value || '3';
      try {
        const { data } = await App.api.get('/scheduler/config');
        const period = App.scheduler.periods.find(p => p.id === App.scheduler.periodId);
        await App.api.put('/scheduler/config', {
          ...data,
          exam_start_date: period?.start_date ?? data.exam_start_date,
          exam_weeks: period?.weeks ?? data.exam_weeks,
          fixed_teachers_per_room: parseInt(fixedTeachers),
          enable_max_days_constraint: enableMaxDays,
          enable_day_continuity_constraint: enableContinuity,
          max_days: parseInt(maxDaysLimit),
        });
        App.utils.showToast('排考配置已保存', 'success');
      } catch (e) {
        App.utils.showToast(e.message || '保存配置失败', 'error');
      }
    },
    async startScheduler() {
      if (App.scheduler.blocked) return;
      const strategy = document.getElementById('schedulerStrategy').value;
      const courseIds = Array.from(App.scheduler.selectedCourses, Number);
      if (courseIds.length === 0) { App.utils.showToast('请至少选择一门课程', 'warning'); return; }
      const periodId = Number(document.getElementById('schedulerPeriodSelect').value);
      const period = App.scheduler.periods.find(p => p.id === periodId);
      if (!period) { App.utils.showToast('请选择考试批次。', 'warning'); return; }
      const all = strategy === 'full' && App.scheduler.courses.length &&
        App.scheduler.courses.every(c => App.scheduler.selectedCourses.has(String(c.id)));

      return App.scheduler.change({
        request_key: crypto.randomUUID?.() ?? Array.from(crypto.getRandomValues(new Uint8Array(16)),
          n => n.toString(16).padStart(2, '0')).join(''),
        course_ids: all ? null : courseIds, strategy,
        period_id: period.id, exam_start_date: period.start_date, exam_weeks: period.weeks,
        fixed_teachers_per_room: Number(document.querySelector('input[name="fixedTeachersPerRoom"]:checked')?.value || '2'),
        enable_max_days_constraint: document.getElementById('enableMaxDaysConstraint')?.checked ?? true,
        enable_day_continuity_constraint: document.getElementById('enableDayContinuityConstraint')?.checked ?? true,
        max_days: Number(document.getElementById('maxDaysLimit')?.value || '3'),
      });
    },
    stopScheduler() {
      return App.scheduler.change();
    },
    onSchedulerComplete(status, notify = false) {
      const result = status.result;
      const review = App.validation.read(result);
      const title = result.status === 'published' ? '已发布版本' : result.status === 'archived' ? '归档版本' : '已保存草稿';
      document.getElementById('schedulerResultPanel').style.display = 'block';
      document.getElementById('schedulerResultBody').innerHTML = `
        <div class="text-sm text-gray-600">${title} ${App.utils.escapeHtml(String(result.version_no || '--'))} · 已排 ${Number(result.exams_scheduled) || 0} 场考试 · 耗时 ${App.utils.escapeHtml(String(result.solve_time || '--'))}</div>
        ${result.success === false ? '<p class="text-danger">引擎报告排考异常，部分安排可能缺失。</p>' : ''}
        ${App.versions.metadata(result)}
        ${App.validation.render(review)}
      `;
      if (notify) App.utils.showToast(title + ' · ' + App.validation.label(review.status) + '，请在排考结果中查看版本。', review.status === 'passed' ? 'info' : 'warning');
    },
    // --- Results Views ---
    async switchResultView(view) {
      App.currentResultView = view;
      document.querySelectorAll('#resultsSubTabs .sub-tab').forEach(t => t.classList.toggle('active', t.dataset.view === view));
      document.querySelectorAll('.results-view').forEach(v => v.style.display = 'none');
      document.getElementById(`results-${view}`).style.display = 'block';

      switch (view) {
        case 'overview': await App.handlers.loadOverviewMatrix(); break;
        case 'teacher': await App.handlers.loadTeacherGantt(); break;
        case 'teacher-load': await App.handlers.loadTeacherLoad(); break;
        case 'classroom': await App.handlers.loadClassroomMatrix(); break;
        case 'patrol': await App.handlers.loadPatrolMatrix(); break;
        case 'class': await App.handlers.loadClassView(); break;
        case 'course': await App.handlers.loadCourseView(); break;
      }
    },
    async loadOverviewMatrix() {
      try {
        const data = await App.api.get('/exams/overview/matrix');
        const matrix = data.data?.matrix || {};
        const days = ['周一', '周二', '周三', '周四', '周五'];
        const slots = ['T1', 'T2', 'T3', 'T4'];
        const slotTimeMap = { T1: '08:30-10:10', T2: '10:20-12:00', T3: '14:00-15:40', T4: '15:50-17:30' };

        // 临时存储考试数据，避免在 HTML 属性中内联 JSON
        const examDataStore = [];
        let examIdx = 0;

        let html = '<div class="matrix-grid" style="grid-template-columns: 120px repeat(5, 1fr);">';
        html += '<div class="matrix-header">时段 \\ 日期</div>';
        for (const d of days) html += `<div class="matrix-header">${d}</div>`;

        for (const slot of slots) {
          html += `<div class="matrix-header" style="font-size: 11px; line-height: 1.3; display: flex; align-items: center; justify-content: center; flex-direction: column;"><span>${slotTimeMap[slot]}</span><span>(${slot})</span></div>`;
          for (const day of days) {
            const dayData = matrix[day] || {};
            const slotExams = dayData[slot] || [];
            if (slotExams.length === 0) {
              html += '<div class="matrix-cell text-gray-300 text-center" style="display: flex; align-items: center; justify-content: center;"><i class="fas fa-minus-circle"></i></div>';
            } else {
              html += '<div class="matrix-cell" style="display: flex; flex-direction: column; gap: 4px; padding: 6px;">' + slotExams.map(e => {
                const colorClass = e.exam_label ? 'bg-purple-50 text-purple-700 border-purple-200' : e.course_type === 'public' ? 'bg-blue-50 text-blue-700 border-blue-200' : 'bg-green-50 text-green-700 border-blue-200';
                const idx = examIdx++;
                examDataStore[idx] = e;
                return `<div class="rounded border text-xs ${colorClass} cursor-pointer hover:opacity-80 app-exam-block" data-exam-idx="${idx}" style="flex: 1; display: flex; align-items: center; justify-content: center; min-height: 0; overflow: hidden;">
                  <div class="font-semibold truncate" style="width: 100%; text-align: center; padding: 0 4px;">${App.utils.escapeHtml(e.course_name || '')}${e.exam_label ? ` <span class="badge badge-gray">${e.exam_label}</span>` : ''}</div>
                </div>`;
              }).join('') + '</div>';
            }
          }
        }
        html += '</div>';
        document.getElementById('overviewMatrixContainer').innerHTML = html;

        // 绑定点击事件
        document.querySelectorAll('.app-exam-block').forEach(el => {
          el.addEventListener('click', () => {
            const idx = parseInt(el.dataset.examIdx, 10);
            const examData = examDataStore[idx];
            if (examData) App.handlers.showExamDetailModal(examData);
          });
        });
      } catch {
        document.getElementById('overviewMatrixContainer').innerHTML = '<div class="empty-state"><i class="fas fa-table"></i><p>暂无排考数据</p></div>';
      }
    },
    async loadTeacherGantt() {
      try {
        const select = document.getElementById('teacherGanttSelect');
        // 首次加载或刷新时填充下拉框
        if (!select.dataset.loaded) {
          const teacherList = await App.api.getList('/teachers/');
          const currentVal = select.value;
          select.innerHTML = '<option value="">--请选择教师--</option>' +
            teacherList.map(t => `<option value="${t.id}">${App.utils.escapeHtml(t.name)}</option>`).join('');
          select.value = currentVal;
          select.dataset.loaded = 'true';
        }

        const selectedTeacherId = select.value;
        if (!selectedTeacherId) {
          document.getElementById('teacherGanttContainer').innerHTML = '<div class="empty-state"><i class="fas fa-user-clock"></i><p>请选择教师查看监考安排</p></div>';
          return;
        }

        const data = await App.api.get('/exams/teachers/gantt');
        const allTeachers = data.data?.teachers || [];
        const selectedTeacher = allTeachers.find(t => String(t.teacher_id) === String(selectedTeacherId));

        if (!selectedTeacher) {
          document.getElementById('teacherGanttContainer').innerHTML = '<div class="empty-state"><i class="fas fa-user-clock"></i><p>该教师暂无监考安排</p></div>';
          return;
        }

        const days = ['周一', '周二', '周三', '周四', '周五'];
        const slotDefs = [
          { code: 'T1', time: '08:30-10:10' },
          { code: 'T2', time: '10:20-12:00' },
          { code: 'T3', time: '14:00-15:40' },
          { code: 'T4', time: '15:50-17:30' },
        ];

        // 统计单日场次
        const dayCount = {};
        (selectedTeacher.events || []).forEach(e => { dayCount[e.day_name || e.day_of_week] = (dayCount[e.day_name || e.day_of_week] || 0) + 1; });
        const hasOverload = Object.values(dayCount).some(c => c > 2);
        const totalEvents = (selectedTeacher.events || []).length;
        const fixedCount = (selectedTeacher.events || []).filter(e => e.role === 'fixed').length;
        const patrolCount = (selectedTeacher.events || []).filter(e => e.role === 'patrol' || e.role === 'roaming').length;

        // 单元格样式：允许内容撑开，完整显示4行信息
        const cellStyle = 'min-height: 90px; padding: 8px 6px; display: flex; align-items: center; justify-content: center; text-align: center;';

        let html = '<div style="min-width: 700px;">';
        // 教师信息行
        html += `<div class="p-3 bg-gray-50 border-b border-gray-200 flex items-center gap-4 text-sm mb-2 rounded-t-lg">
          <div class="font-semibold text-gray-800 text-base">${App.utils.escapeHtml(selectedTeacher.teacher_name || '')}</div>
          <div><span class="text-gray-500">总场次:</span> <span class="badge badge-info">${totalEvents}</span></div>
          <div><span class="text-gray-500">固定:</span> <span class="badge badge-primary">${fixedCount}</span></div>
          <div><span class="text-gray-500">流动:</span> <span class="badge badge-warning">${patrolCount}</span></div>
          ${hasOverload ? '<div class="badge badge-danger"><i class="fas fa-exclamation-triangle"></i> 单日超2场</div>' : ''}
        </div>`;

        // 表格头部：横排周一到周五
        html += '<div style="display: flex; border-bottom: 2px solid #E5E7EB; background: #F9FAFB; font-weight: 600; font-size: 13px; color: #374151;">';
        html += '<div style="width: 120px; padding: 10px 12px; border-right: 1px solid #E5E7EB; display: flex; align-items: center;">时段</div>';
        for (const day of days) {
          html += `<div style="flex: 1; padding: 10px; text-align: center; border-right: 1px solid #E5E7EB;">${day}</div>`;
        }
        html += '</div>';

        // 每行：一个时段（纵排）
        for (const slot of slotDefs) {
          html += '<div style="display: flex; border-bottom: 1px solid #F3F4F6;">';
          // 左侧时段标签
          html += `<div style="width: 120px; padding: 10px 12px; border-right: 1px solid #E5E7EB; display: flex; flex-direction: column; justify-content: center; background: #FAFBFC;">
            <div style="font-weight: 600; font-size: 13px; color: #374151;">${slot.code}</div>
            <div style="font-size: 11px; color: #9CA3AF;">${slot.time}</div>
          </div>`;
          // 每天对应的单元格
          for (const day of days) {
            const event = (selectedTeacher.events || []).find(e => e.day_name === day && e.slot_code === slot.code);
            let bg = '#FFFFFF';
            let color = '';
            if (event) {
              bg = event.role === 'patrol' || event.role === 'roaming' ? '#FFF7ED' : '#EFF6FF';
              color = event.role === 'patrol' || event.role === 'roaming' ? '#9A3412' : '#1E40AF';
            }
            html += `<div style="flex: 1; border-right: 1px solid #F3F4F6; ${cellStyle} background: ${bg};">`;
            if (event) {
              const roomText = event.role === 'patrol' || event.role === 'roaming'
                ? (event.classrooms || []).slice(0, 3).join('、') + ((event.classrooms || []).length > 3 ? '…' : '')
                : (event.assigned_classroom || (event.classrooms || [])[0] || '--');
              const classText = (event.class_names || []).join('、') || '--';
              html += `<div style="width: 100%; color: ${color}; font-size: 11px; line-height: 1.4;">
                <div style="font-weight: 600; font-size: 12px; margin-bottom: 2px;">${App.utils.escapeHtml(event.course_name || '')}</div>
                ${event.exam_label ? `<div style="margin-bottom: 2px;"><span class="badge badge-gray" style="font-size: 10px; padding: 1px 4px;">${event.exam_label}</span></div>` : ''}
                <div style="font-size: 10px; opacity: 0.85; margin-bottom: 1px;"><i class="fas fa-door-open" style="margin-right:2px;"></i>${App.utils.escapeHtml(roomText)}</div>
                <div style="font-size: 10px; opacity: 0.85;"><i class="fas fa-users" style="margin-right:2px;"></i>${App.utils.escapeHtml(classText)}</div>
              </div>`;
            }
            html += '</div>';
          }
          html += '</div>';
        }
        html += '</div>';
        document.getElementById('teacherGanttContainer').innerHTML = html;
      } catch {
        document.getElementById('teacherGanttContainer').innerHTML = '<div class="empty-state"><i class="fas fa-user-clock"></i><p>加载教师监考数据失败</p></div>';
      }
    },
    async loadTeacherLoad() {
      try {
        const container = document.getElementById('teacherLoadContainer');
        const summaryEl = document.getElementById('teacherLoadSummary');

        // 并行获取：已安排教师数据 + 全部教师列表（含上限）
        const [ganttRes, teacherListRes] = await Promise.all([
          App.api.get('/exams/teachers/gantt'),
          App.api.getList('/teachers/?limit=1000&is_active=true'),
        ]);

        const ganttTeachers = ganttRes.data?.teachers || [];
        const allTeachers = teacherListRes || [];

        // 以全部教师为基准构建统计
        const statsMap = {};
        for (const t of allTeachers) {
          statsMap[t.id] = {
            id: t.id,
            name: t.name,
            max_slots: t.max_slots || 0,
            total: 0,
            fixed: 0,
            patrol: 0,
          };
        }

        // 填入实际监考数据
        for (const gt of ganttTeachers) {
          const id = gt.teacher_id;
          if (!statsMap[id]) {
            statsMap[id] = { id, name: gt.teacher_name, max_slots: 999, total: 0, fixed: 0, patrol: 0 };
          }
          const events = gt.events || [];
          statsMap[id].total = events.length;
          statsMap[id].fixed = events.filter(e => e.role === 'fixed').length;
          statsMap[id].patrol = events.filter(e => e.role === 'patrol' || e.role === 'roaming').length;
        }

        // 按总场次降序
        const stats = Object.values(statsMap).sort((a, b) => b.total - a.total);

        // 摘要统计
        const totalTeachers = stats.length;
        const totalEvents = stats.reduce((s, t) => s + t.total, 0);
        const avgLoad = totalTeachers > 0 ? (totalEvents / totalTeachers).toFixed(1) : '0.0';
        const overloadCount = stats.filter(t => t.max_slots > 0 && t.total > t.max_slots).length;
        const zeroCount = stats.filter(t => t.total === 0).length;
        const maxLoad = stats.length > 0 ? stats[0].total : 0;

        // 渲染统计卡片
        summaryEl.innerHTML = `
          <div class="flex-1 bg-white border border-gray-200 rounded-lg p-3 text-center shadow-sm">
            <div class="text-2xl font-bold text-gray-800">${totalTeachers}</div>
            <div class="text-xs text-gray-500 mt-1">教师总数</div>
          </div>
          <div class="flex-1 bg-white border border-gray-200 rounded-lg p-3 text-center shadow-sm">
            <div class="text-2xl font-bold text-blue-600">${avgLoad}</div>
            <div class="text-xs text-gray-500 mt-1">平均场次</div>
          </div>
          <div class="flex-1 bg-white border border-gray-200 rounded-lg p-3 text-center shadow-sm">
            <div class="text-2xl font-bold text-orange-600">${maxLoad}</div>
            <div class="text-xs text-gray-500 mt-1">最高场次</div>
          </div>
          <div class="flex-1 bg-white border ${overloadCount > 0 ? 'border-red-300 bg-red-50' : 'border-gray-200'} rounded-lg p-3 text-center shadow-sm">
            <div class="text-2xl font-bold ${overloadCount > 0 ? 'text-red-600' : 'text-gray-800'}">${overloadCount}</div>
            <div class="text-xs text-gray-500 mt-1">超负荷人数</div>
          </div>
          <div class="flex-1 bg-white border border-gray-200 rounded-lg p-3 text-center shadow-sm">
            <div class="text-2xl font-bold text-gray-400">${zeroCount}</div>
            <div class="text-xs text-gray-500 mt-1">零安排人数</div>
          </div>
        `;

        if (stats.length === 0) {
          container.innerHTML = '<div class="empty-state"><i class="fas fa-chart-bar"></i><p>暂无排考数据</p></div>';
          return;
        }

        // 柱状图
        const maxBarHeight = 280;
        const maxVal = Math.max(maxLoad, ...stats.map(t => t.max_slots).filter(m => m > 0), 1);

        let html = '<div style="display: flex; align-items: flex-end; gap: 10px; min-width: max-content; padding: 10px 10px 50px 30px; height: 380px; position: relative;">';

        // 背景网格线
        for (let i = 0; i <= 5; i++) {
          const y = (i / 5) * maxBarHeight;
          const val = Math.round((1 - i / 5) * maxVal);
          html += `<div style="position: absolute; left: 30px; right: 10px; bottom: ${50 + y}px; border-top: 1px ${i === 0 ? 'solid #E5E7EB' : 'dashed #F3F4F6'}; z-index: 0; pointer-events: none;">
            <span style="position: absolute; left: -26px; top: -8px; font-size: 10px; color: #9CA3AF; width: 22px; text-align: right;">${val}</span>
          </div>`;
        }

        for (const t of stats) {
          const isOverload = t.max_slots > 0 && t.total > t.max_slots;
          const fixedH = Math.max((t.fixed / maxVal) * maxBarHeight, t.fixed > 0 ? 2 : 0);
          const patrolH = Math.max((t.patrol / maxVal) * maxBarHeight, t.patrol > 0 ? 2 : 0);
          const barH = Math.max((t.total / maxVal) * maxBarHeight, 2);
          const maxLineH = t.max_slots > 0 ? (t.max_slots / maxVal) * maxBarHeight : 0;

          html += `<div style="display: flex; flex-direction: column; align-items: center; width: 52px; position: relative; z-index: 1; flex-shrink: 0;">
            <div style="font-size: 11px; font-weight: 600; color: ${isOverload ? '#DC2626' : '#374151'}; margin-bottom: 4px;">${t.total}</div>
            <div style="width: 40px; background: ${isOverload ? '#FEE2E2' : '#F3F4F6'}; border-radius: 4px 4px 0 0; position: relative; overflow: visible; height: ${barH}px; display: flex; flex-direction: column; justify-content: flex-end; border: 1px solid ${isOverload ? '#FECACA' : 'transparent'};">
              ${t.fixed > 0 ? `<div style="width: 100%; background: #3B82F6; height: ${fixedH}px; border-radius: 4px 4px 0 0; min-height: 2px;" title="固定监考 ${t.fixed}场"></div>` : ''}
              ${t.patrol > 0 ? `<div style="width: 100%; background: #F97316; height: ${patrolH}px; min-height: 2px;" title="流动监考 ${t.patrol}场"></div>` : ''}
              ${maxLineH > 0 ? `<div style="position: absolute; left: -3px; right: -3px; bottom: ${maxLineH}px; border-top: 2px dashed #EF4444; z-index: 2;" title="上限 ${t.max_slots}场"></div>` : ''}
            </div>
            <div style="margin-top: 6px; font-size: 10px; color: #6B7280; text-align: center; width: 52px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;" title="${App.utils.escapeHtml(t.name)}（上限${t.max_slots}）">${App.utils.escapeHtml(t.name)}</div>
            ${isOverload ? '<div style="font-size: 9px; color: #DC2626; margin-top: 1px;"><i class="fas fa-exclamation-triangle"></i></div>' : '<div style="height: 14px;"></div>'}
          </div>`;
        }

        html += '</div>';
        container.innerHTML = html;
      } catch (err) {
        console.error(err);
        document.getElementById('teacherLoadContainer').innerHTML = '<div class="empty-state"><i class="fas fa-chart-bar"></i><p>加载教师负荷数据失败</p></div>';
      }
    },

    async loadClassroomMatrix() {
      try {
        const data = await App.api.get('/exams/classrooms/matrix');
        const matrix = data.data?.matrix || {};
        const days = ['周一', '周二', '周三', '周四', '周五'];
        const slots = ['T1', 'T2', 'T3', 'T4'];
        const slotKeys = [];
        for (const d of days) for (const s of slots) slotKeys.push(`${d}-${s}`);

        let html = '<div style="min-width: 800px;">';
        html += '<div class="gantt-row" style="background: #F9FAFB; font-weight: 600; font-size: 12px; color: #6B7280;">';
        html += '<div class="gantt-label" style="width: 120px;">教室</div>';
        for (const sk of slotKeys) html += `<div class="gantt-slot" style="text-align: center; padding: 8px; font-size: 11px;">${App.utils.escapeHtml(sk)}</div>`;
        html += '</div>';
        for (const [roomName, roomData] of Object.entries(matrix)) {
          html += '<div class="gantt-row">';
          html += `<div class="gantt-label" style="width: 120px; font-size: 11px;">${App.utils.escapeHtml(roomName)}</div>`;
          for (const sk of slotKeys) {
            const exams = roomData[sk] || [];
            if (exams.length > 0) {
              const e = exams[0];
              const total = e.total_students || 0;
              html += `<div class="gantt-slot" style="background: #86EFAC; font-size: 10px; display: flex; align-items: center; justify-content: center; text-align: center; line-height: 1.2;">${App.utils.escapeHtml(e.course_name || '')}<br><small>${total}人 ${e.exam_label ? e.exam_label : ''}</small></div>`;
            } else {
              html += '<div class="gantt-slot"></div>';
            }
          }
          html += '</div>';
        }
        html += '</div>';
        document.getElementById('classroomMatrixContainer').innerHTML = html;
      } catch {
        document.getElementById('classroomMatrixContainer').innerHTML = '<div class="empty-state"><i class="fas fa-door-open"></i><p>暂无排考数据</p></div>';
      }
    },
    async loadPatrolMatrix() {
      try {
        const data = await App.api.get('/exams/patrol/matrix');
        const matrix = data.data?.matrix || {};
        const groupColors = data.data?.group_colors || {};
        const days = ['周一', '周二', '周三', '周四', '周五'];
        const slotPairs = [
          { name: '上午', code: 'T1', time: '08:30-12:00' },
          { name: '下午', code: 'T3', time: '14:00-17:30' },
        ];

        // 生成图例
        let legendHtml = '<span class="text-sm text-gray-600 font-medium">区域分组：</span>';
        if (Object.keys(groupColors).length === 0) {
          legendHtml += '<span class="text-sm text-gray-400">未配置分组</span>';
        } else {
          for (const [name, color] of Object.entries(groupColors)) {
            const displayName = App.utils.mapPatrolGroupName(name);
            legendHtml += `<span class="text-sm px-2 py-1 rounded mr-2" style="background:${color}; color:#374151;">${App.utils.escapeHtml(displayName)}</span>`;
          }
        }
        document.getElementById('patrolLegend').innerHTML = legendHtml;

        // 矩阵布局：横轴=日期，纵轴=时段对（上午/下午）
        let html = '<div class="matrix-grid" style="grid-template-columns: 120px repeat(5, 1fr);">';
        html += '<div class="matrix-header">时段 \\ 日期</div>';
        for (const d of days) html += `<div class="matrix-header">${d}</div>`;

        for (const sp of slotPairs) {
          html += `<div class="matrix-header" style="font-size: 11px; line-height: 1.3; display: flex; align-items: center; justify-content: center; flex-direction: column;"><span>${sp.time}</span><span>(${sp.name})</span></div>`;
          for (const day of days) {
            const patrolList = (matrix[day] || {})[sp.code] || [];
            if (patrolList.length === 0) {
              html += '<div class="matrix-cell text-gray-300 text-center" style="display: flex; align-items: center; justify-content: center;"><i class="fas fa-minus-circle"></i></div>';
            } else {
              html += '<div class="matrix-cell" style="display: flex; flex-direction: column; gap: 4px; padding: 6px;">';
              for (const p of patrolList) {
                const displayGroupName = App.utils.mapPatrolGroupName(p.patrol_group_name);
                const bg = p.patrol_group_name ? (groupColors[p.patrol_group_name] || '#F3F4F6') : '#F3F4F6';
                const groupLabel = p.patrol_group_name ? `<span class="text-xs text-gray-500 ml-1">(${App.utils.escapeHtml(displayGroupName)})</span>` : '';
                html += `<div class="rounded border text-xs" style="background:${bg}; border-color:#E5E7EB; flex:1; display:flex; align-items:center; justify-content:center; min-height:0; overflow:hidden;">
                  <div class="font-semibold truncate" style="width:100%; text-align:center; padding:0 4px; color:#374151;">${App.utils.escapeHtml(p.teacher_name)}${groupLabel}</div>
                </div>`;
              }
              html += '</div>';
            }
          }
        }
        html += '</div>';
        document.getElementById('patrolMatrixContainer').innerHTML = html;
      } catch {
        document.getElementById('patrolMatrixContainer').innerHTML = '<div class="empty-state"><i class="fas fa-walking"></i><p>暂无排考数据</p></div>';
      }
    },
    async loadClassView() {
      try {
        const classes = await App.api.getList('/classes/');
        const select = document.getElementById('classScheduleSelect');
        select.innerHTML = '<option value="">--请选择班级--</option>' + classes.map(c => `<option value="${c.id}">${App.utils.escapeHtml(c.name)}</option>`).join('');
      } catch {
        document.getElementById('classScheduleSelect').innerHTML = '<option value="">加载失败</option>';
      }
    },
    async loadClassSchedule() {
      const classId = document.getElementById('classScheduleSelect').value;
      if (!classId) return;
      try {
        const data = await App.api.get(`/exams/classes/${classId}/schedule`);
        const exams = data.data?.exams || [];
        const days = ['周一', '周二', '周三', '周四', '周五'];
        const slots = ['T1', 'T2', 'T3', 'T4'];
        const slotTimeMap = { T1: '08:30-10:10', T2: '10:20-12:00', T3: '14:00-15:40', T4: '15:50-17:30' };

        // 构建矩阵数据映射: day_name -> slot_code -> exam
        const matrix = {};
        for (const day of days) matrix[day] = { T1: null, T2: null, T3: null, T4: null };
        for (const e of exams) {
          if (e.day_name && e.slot_code && matrix[e.day_name]) {
            matrix[e.day_name][e.slot_code] = e;
          }
        }

        let html = '<div class="matrix-grid" style="grid-template-columns: 120px repeat(5, 1fr);">';
        html += '<div class="matrix-header">时段 \\ 日期</div>';
        for (const d of days) html += `<div class="matrix-header">${d}</div>`;

        for (const slot of slots) {
          html += `<div class="matrix-header" style="font-size: 11px; line-height: 1.3; display: flex; align-items: center; justify-content: center; flex-direction: column;"><span>${slotTimeMap[slot]}</span><span>(${slot})</span></div>`;
          for (const day of days) {
            const exam = matrix[day][slot];
            if (!exam) {
              html += '<div class="matrix-cell text-gray-300 text-center" style="display: flex; align-items: center; justify-content: center;"><i class="fas fa-minus-circle"></i></div>';
            } else {
              const colorClass = exam.exam_label ? 'bg-purple-50 text-purple-700 border-purple-200' : exam.course_type === 'public' ? 'bg-blue-50 text-blue-700 border-blue-200' : 'bg-green-50 text-green-700 border-green-200';
              const classroomLabel = exam.classroom_name ? `教室: ${App.utils.escapeHtml(exam.classroom_name)}` : '';
              const teacherLabel = exam.teacher_names && exam.teacher_names.length ? `教师: ${exam.teacher_names.map(App.utils.escapeHtml).join('、')}` : '';
              html += `<div class="matrix-cell" style="display: flex; flex-direction: column; gap: 4px; padding: 6px;">
                <div class="rounded border text-xs ${colorClass}" style="flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; min-height: 0; overflow: hidden; gap: 2px; padding: 4px 0;">
                  <div class="font-semibold truncate" style="width: 100%; text-align: center; padding: 0 4px;">${App.utils.escapeHtml(exam.course_name || '')}${exam.exam_label ? ` <span class="badge badge-gray">${exam.exam_label}</span>` : ''}</div>
                  ${classroomLabel ? `<div class="truncate" style="width: 100%; text-align: center; padding: 0 4px; font-size: 10px; color: #6b7280;">${classroomLabel}</div>` : ''}
                  ${teacherLabel ? `<div class="truncate" style="width: 100%; text-align: center; padding: 0 4px; font-size: 10px; color: #6b7280;">${teacherLabel}</div>` : ''}
                </div>
              </div>`;
            }
          }
        }
        html += '</div>';
        document.getElementById('classScheduleContainer').innerHTML = html;
      } catch (e) {
        console.error(e);
        document.getElementById('classScheduleContainer').innerHTML = '<div class="empty-state"><i class="fas fa-users"></i><p>加载班级排考数据失败</p></div>';
      }
    },
    async loadCourseView() {
      try {
        const courses = await App.api.getList('/courses/');
        const select = document.getElementById('courseDetailSelect');
        select.innerHTML = '<option value="">--请选择课程--</option>' + courses.map(c => `<option value="${c.id}">${App.utils.escapeHtml(c.name || c.course_name || '')}</option>`).join('');
      } catch {
        document.getElementById('courseDetailSelect').innerHTML = '<option value="">加载失败</option>';
      }
    },
    async loadCourseDetail() {
      const courseId = document.getElementById('courseDetailSelect').value;
      if (!courseId) return;
      try {
        const data = await App.api.get(`/exams/courses/${courseId}/detail`);
        const detail = data.data || {};
        const exams = detail.exams || [];
        const abAnalysis = detail.ab_analysis;

        let html = '<div class="card mb-4">';
        html += '<div class="card-header"><h4 class="font-semibold">课程信息</h4></div>';
        html += `<div class="card-body"><div class="grid grid-cols-4 gap-4 text-sm">
          <div><span class="text-gray-500">课程名称:</span> <strong>${App.utils.escapeHtml(detail.course_name || '')}</strong></div>
          <div><span class="text-gray-500">课程类型:</span> ${App.utils.courseTypeBadge(detail.course_type)}</div>
          <div><span class="text-gray-500">AB卷:</span> <span class="badge ${detail.needs_ab ? 'badge-warning' : 'badge-gray'}">${detail.needs_ab ? '是' : '否'}</span></div>
          <div><span class="text-gray-500">考试场次:</span> ${exams.length}</div>
        </div></div></div>`;

        if (abAnalysis) {
          const isBalanced = abAnalysis.balance === '均衡';
          html += `<div class="card ${isBalanced ? '' : 'border-warning'} mb-4">`;
          html += `<div class="card-header"><h4 class="font-semibold">AB卷分卷情况 ${isBalanced ? '<span class="badge badge-success"><i class="fas fa-check"></i> 均衡</span>' : '<span class="badge badge-warning"><i class="fas fa-exclamation-triangle"></i> 不均衡</span>'}</h4></div>`;
          html += '<div class="card-body">';
          html += `<div class="grid grid-cols-3 gap-4 text-sm mb-2 p-3 bg-gray-50 rounded">
            <div><span class="text-gray-500">A卷:</span> ${abAnalysis.a_student_count || 0}人 (${App.utils.escapeHtml(abAnalysis.a_time_slot || '')})</div>
            <div><span class="text-gray-500">B卷:</span> ${abAnalysis.b_student_count || 0}人 (${App.utils.escapeHtml(abAnalysis.b_time_slot || '')})</div>
            <div><span class="text-gray-500">均衡度:</span> ${App.utils.escapeHtml(abAnalysis.balance || '')}</div>
          </div>`;
          html += '</div></div>';
        }

        if (exams.length > 0) {
          html += '<div class="card mb-4">';
          html += '<div class="card-header"><h4 class="font-semibold">考试安排</h4></div>';
          html += '<div class="card-body p-0"><table class="data-table"><thead><tr><th>场次</th><th>时段</th><th>教室</th><th>班级分配</th><th>监考教师</th></tr></thead><tbody>';
          for (let ei = 0; ei < exams.length; ei++) {
            const exam = exams[ei];
            const ts = exam.time_slot || {};
            const timeLabel = `${App.utils.escapeHtml(ts.day_name || '')} ${App.utils.escapeHtml(ts.time_range || '')}(${App.utils.escapeHtml(ts.slot_code || '')})`;
            const classrooms = exam.classrooms || [];
            const fixedTeachers = exam.fixed_teachers || [];

            let roomHtml = '', classHtml = '', teacherHtml = '';
            classrooms.forEach((c, idx) => {
              const isLast = idx === classrooms.length - 1;
              const mb = isLast ? '' : 'margin-bottom:5px;';
              const bg = idx % 2 === 0 ? '#f9fafb' : '#ffffff';
              const boxStyle = `border:1px solid #e5e7eb;border-radius:4px;padding:6px 8px;font-size:13px;${mb}background:${bg};`;
              const hoverAttrs = `data-room-idx="${idx}" data-bg="${bg}" onmouseenter="App.handlers.highlightRoom(${ei}, ${idx}, true)" onmouseleave="App.handlers.highlightRoom(${ei}, ${idx}, false)"`;

              roomHtml += `<div style="${boxStyle}" ${hoverAttrs}>${App.utils.escapeHtml(c.classroom_name || '')} <span style="color:#6b7280;">(${c.total_students || 0}人)</span></div>`;

              const clsList = (c.classes || []).map(a => `${App.utils.escapeHtml(a.class_name || '')} <span style="color:#6b7280;">(${a.student_count || 0}人)</span>`).join('<br>');
              classHtml += `<div style="${boxStyle}" ${hoverAttrs}>${clsList || '--'}</div>`;

              const roomTeachers = fixedTeachers.filter(t => t.classroom_id === c.classroom_id);
              const tList = roomTeachers.map(t => App.utils.escapeHtml(t.teacher_name || '')).join('<br>');
              teacherHtml += `<div style="${boxStyle}" ${hoverAttrs}>${tList || '--'}</div>`;
            });

            html += `<tr data-exam-idx="${ei}">
              <td>${App.utils.escapeHtml(exam.exam_label || '--')}</td>
              <td>${timeLabel}</td>
              <td>${roomHtml || '--'}</td>
              <td>${classHtml || '--'}</td>
              <td>${teacherHtml || '--'}</td>
            </tr>`;
          }
          html += '</tbody></table></div></div>';
        }

        document.getElementById('courseDetailContainer').innerHTML = html;
      } catch {
        document.getElementById('courseDetailContainer').innerHTML = '<div class="card mb-4"><div class="card-body empty-state"><i class="fas fa-book"></i><p>加载课程详情失败</p></div></div>';
      }
    },
    async switchVersion() {
      const select = document.getElementById('resultVersionSelect');
      const panel = document.getElementById('resultValidationReport');
      const versionId = select.value;
      if (!versionId) {
        panel.textContent = '选择版本可查看校验报告及可用操作。';
        return;
      }
      panel.textContent = '正在读取生成时的校验报告…';
      try {
        const { data } = await App.api.get('/scheduler/versions/' + encodeURIComponent(versionId));
        if (select.value !== versionId) return;
        panel.innerHTML = App.versions.metadata(data) + App.validation.render(App.validation.read(data));
        if (String(data.id) !== versionId) return;
        if (data.revision !== App.cache.versionIndex?.revision) {
          const reload = document.createElement('button');
          reload.className = 'btn btn-secondary btn-sm mt-3';
          reload.textContent = '版本已变化，请刷新并重新核对';
          reload.onclick = App.versions.refresh;
          panel.appendChild(reload);
          return;
        }
        const action = App.versions.action(data);
        if (action) {
          const button = document.createElement('button');
          button.className = 'btn btn-primary btn-sm mt-3';
          button.textContent = action === 'apply' ? '发布此版本…' : '回滚此版本…';
          button.onclick = () => App.versions.confirm(data);
          panel.appendChild(button);
        }
        App.versions.renderAdjustments(panel, data);
      } catch {
        if (select.value === versionId) panel.textContent = '无法读取该版本的校验报告，请重新选择版本。';
      }
    },

    // --- Adjustments ---
    filterAdjustments() { App.pagination.adjustments.page = 1; App.pages.loadAdjustmentsTable(); },

    // ---- 合并的考试安排调整 Modal ----
    openExamAdjustModal(examId, classroomId, classroomName) {
      const cache = App.cache.examOverview;
      const items = cache?.data?.items || [];
      const exam = items.find(e => String(e.id) === String(examId));
      const currentTimeSlotId = exam?.time_slot?.id ?? null;
      const currentTimeSlotLabel = exam?.time_slot ? `${exam.time_slot.day_name || ''} ${exam.time_slot.slot_code || ''}` : '';

      // 构建占用映射：slotId -> Set<classroomId>，classroomId -> Set<slotId>
      // 注意：排除当前考试自身
      const slotOccupiedRooms = {}; // 该时段已被占用的教室集合
      const roomOccupiedSlots = {}; // 该教室已被占用的时段集合
      for (const e of items) {
        const tsId = e.time_slot?.id;
        if (!tsId) continue;
        for (const ec of (e.classrooms || [])) {
          const crId = ec.classroom_id;
          // 排除当前考试
          if (String(e.id) === String(examId)) continue;
          if (!slotOccupiedRooms[tsId]) slotOccupiedRooms[tsId] = new Set();
          slotOccupiedRooms[tsId].add(crId);
          if (!roomOccupiedSlots[crId]) roomOccupiedSlots[crId] = new Set();
          roomOccupiedSlots[crId].add(tsId);
        }
      }

      // 判断当前时段是否占用当前教室（调时段时该时段不可选）
      const currentSlotHasClassroom = currentTimeSlotId != null && classroomId != null
        && slotOccupiedRooms[currentTimeSlotId]?.has(String(classroomId));

      // 预加载全部时段和教室
      let allSlots = [];
      let allRooms = [];

      const renderSlotOptions = (selectedSlotId) => {
        const dayLabels = ['一','二','三','四','五','六','日'];
        return allSlots.map(s => {
          const isCurrent = currentTimeSlotId != null && s.id === currentTimeSlotId;
          const occByClassroom = classroomId != null && roomOccupiedSlots[classroomId]?.has(s.id);
          const isUnavailable = isCurrent || !!occByClassroom;
          const label = `周${dayLabels[s.day_of_week-1]||'?'} ${s.slot_code} (${App.utils.formatTime(s.start_time)}-${App.utils.formatTime(s.end_time)})`;
          const disabled = isUnavailable ? ' disabled' : '';
          const style = isUnavailable ? ' style="color:#dc2626;background:#fee2e2;"' : '';
          const hint = isCurrent ? ' [当前时段]' : (occByClassroom ? ` [${App.utils.escapeHtml(classroomName||'')}已被占用]` : '');
          const selected = !isUnavailable && selectedSlotId != null && s.id === selectedSlotId ? ' selected' : '';
          return `<option value="${s.id}"${disabled}${style}${selected}>${label}${hint}</option>`;
        }).join('');
      };

      // 基于动态选中的教室渲染时段选项（用于用户中途切换教室后刷新时段可用性）
      const renderSlotOptionsWithRoom = (selectedRoomId) => {
        const dayLabels = ['一','二','三','四','五','六','日'];
        return allSlots.map(s => {
          const isCurrent = currentTimeSlotId != null && s.id === currentTimeSlotId;
          const occByRoom = selectedRoomId != null && roomOccupiedSlots[selectedRoomId]?.has(s.id);
          const isUnavailable = isCurrent || !!occByRoom;
          const label = `周${dayLabels[s.day_of_week-1]||'?'} ${s.slot_code} (${App.utils.formatTime(s.start_time)}-${App.utils.formatTime(s.end_time)})`;
          const disabled = isUnavailable ? ' disabled' : '';
          const style = isUnavailable ? ' style="color:#dc2626;background:#fee2e2;"' : '';
          const hint = isCurrent ? ' [当前时段]' : (occByRoom ? ` [该教室已被占用]` : '');
          return `<option value="${s.id}"${disabled}${style}>${label}${hint}</option>`;
        }).join('');
      };

      const renderRoomOptions = (selectedSlotId) => {
        return allRooms.map(r => {
          const isUnavailable = selectedSlotId != null && slotOccupiedRooms[selectedSlotId]?.has(r.id);
          const label = `${App.utils.escapeHtml(r.name || r.room_number || '')} (${r.building || ''} 容量:${r.capacity || 0})`;
          const disabled = isUnavailable ? ' disabled' : '';
          const style = isUnavailable ? ' style="color:#dc2626;background:#fee2e2;"' : '';
          const hint = isUnavailable ? ' [已被占用-不可选]' : '';
          return `<option value="${r.id}"${disabled}${style} data-capacity="${r.capacity || 0}">${label}${hint}</option>`;
        }).join('');
      };

      const validateAndUpdateConfirmBtn = () => {
        const selSlot = document.getElementById('adjustSlotSelect');
        const selRoom = document.getElementById('adjustRoomSelect');
        if (!selSlot || !selRoom) return;
        const slotId = parseInt(selSlot.value);
        const roomId = parseInt(selRoom.value);
        const btn = document.getElementById('modalConfirmBtn');
        if (!btn) return;
        const slotUnavailable = selSlot.selectedOptions[0]?.disabled;
        const roomUnavailable = selRoom.selectedOptions[0]?.disabled;
        const valid = !isNaN(slotId) && !isNaN(roomId) && !slotUnavailable && !roomUnavailable;
        btn.disabled = !valid;
        btn.style.opacity = valid ? '' : '0.5';
      };

      App.utils.showModal('调整考试安排', `
        <div class="mb-3 p-2 bg-blue-50 rounded text-sm">
          <div class="text-gray-600 mb-1"><i class="fas fa-info-circle text-blue-400 mr-1"></i>当前安排</div>
          <div class="font-semibold">${App.utils.escapeHtml(exam?.course_name || '')}</div>
          <div class="text-gray-500">时段: ${App.utils.escapeHtml(currentTimeSlotLabel)} &nbsp;|&nbsp; 教室: ${App.utils.escapeHtml(classroomName || '')}</div>
        </div>
        <div class="form-group">
          <label class="form-label">
            <i class="fas fa-clock text-warning mr-1"></i>选择时段
            <span class="text-xs text-gray-400 font-normal ml-1">(红色为不可用时段)</span>
          </label>
          <select class="form-select" id="adjustSlotSelect"><option value="">--请选择时段--</option></select>
        </div>
        <div class="form-group">
          <label class="form-label">
            <i class="fas fa-door-open text-info mr-1"></i>选择教室
            <span class="text-xs text-gray-400 font-normal ml-1">(红色为已被占用)</span>
          </label>
          <select class="form-select" id="adjustRoomSelect"><option value="">--请选择教室--</option></select>
        </div>
        <div id="adjustCapacityInfo" class="text-sm text-gray-500 mb-2"></div>
        <div class="form-group">
          <label class="form-label">调整原因（必填）</label>
          <input class="form-input" id="adjustReason" placeholder="请输入调整原因" />
        </div>
      `, () => App.handlers.submitExamAdjust(examId, classroomId, 'confirm'), '确认调整');

      // 异步加载时段和教室数据，然后渲染
      Promise.all([
        App.api.getList('/time-slots/'),
        App.api.getList('/classrooms/'),
      ]).then(([slots, rooms]) => {
        allSlots = slots || [];
        allRooms = rooms || [];
        const selSlot = document.getElementById('adjustSlotSelect');
        const selRoom = document.getElementById('adjustRoomSelect');
        if (selSlot) {
          selSlot.innerHTML = '<option value="">--请选择时段--</option>' + renderSlotOptions(currentTimeSlotId);
        }
        if (selRoom) {
          selRoom.innerHTML = '<option value="">--请选择教室--</option>' + renderRoomOptions(currentTimeSlotId);
        }
      }).catch(() => {});

      // 时段变化 → 刷新教室可用性
      setTimeout(() => {
        const selSlot = document.getElementById('adjustSlotSelect');
        const selRoom = document.getElementById('adjustRoomSelect');
        const capInfo = document.getElementById('adjustCapacityInfo');
        if (selSlot) {
          selSlot.addEventListener('change', () => {
            const slotId = parseInt(selSlot.value);
            // 时段变化 → 刷新教室可用性
            if (selRoom) selRoom.innerHTML = '<option value="">--请选择教室--</option>' + renderRoomOptions(slotId || currentTimeSlotId);
            validateAndUpdateConfirmBtn();
          });
        }
        if (selRoom) {
          selRoom.addEventListener('change', () => {
            const opt = selRoom.selectedOptions[0];
            if (capInfo) capInfo.textContent = opt && !opt.disabled ? `教室容量: ${opt.dataset.capacity || '--'} 人` : '';
            // 教室变化 → 刷新时段可用性（基于当前选中的教室）
            const selRoomId = selRoom.value ? parseInt(selRoom.value) : null;
            if (selSlot) selSlot.innerHTML = '<option value="">--请选择时段--</option>' + renderSlotOptionsWithRoom(selRoomId);
            // 教室变化后，教室下拉需要基于当前时段或默认时段重新计算
            if (selRoom) {
              const currentSlotId = selSlot && selSlot.value ? parseInt(selSlot.value) : currentTimeSlotId;
              selRoom.innerHTML = '<option value="">--请选择教室--</option>' + renderRoomOptions(currentSlotId);
            }
            validateAndUpdateConfirmBtn();
          });
        }
        // 初始验证
        validateAndUpdateConfirmBtn();
      }, 100);
    },
    async submitExamAdjust(examId, oldClassroomId, action) {
      const slotId = document.getElementById('adjustSlotSelect').value;
      const newClassroomId = document.getElementById('adjustRoomSelect').value;
      const reason = document.getElementById('adjustReason').value.trim();
      if (!slotId) { App.utils.showToast('请选择时段', 'warning'); return; }
      if (!newClassroomId) { App.utils.showToast('请选择教室', 'warning'); return; }
      if (!reason) { App.utils.showToast('请输入调整原因', 'warning'); return; }

      const slotOpt = document.getElementById('adjustSlotSelect').selectedOptions[0];
      const roomOpt = document.getElementById('adjustRoomSelect').selectedOptions[0];
      if (slotOpt?.disabled || roomOpt?.disabled) {
        App.utils.showToast('请勿选择已被占用的时段或教室', 'error');
        return;
      }

      try {
        // 1. 调时段（如果时段变了）
        const cache = App.cache.examOverview;
        const items = cache?.data?.items || [];
        const exam = items.find(e => String(e.id) === String(examId));
        const currentTsId = exam?.time_slot?.id ?? null;
        const newTsId = parseInt(slotId);
        if (currentTsId !== newTsId) {
          await App.api.post('/adjustments/move-exam-time', {
            exam_id: parseInt(examId),
            new_time_slot_id: newTsId,
            reason: `[调安排] ${reason}`,
          });
        }
        // 2. 换教室（如果教室变了）
        if (String(newClassroomId) !== String(oldClassroomId)) {
          await App.api.post('/adjustments/change-classroom', {
            exam_id: parseInt(examId),
            old_classroom_id: parseInt(oldClassroomId),
            new_classroom_id: parseInt(newClassroomId),
            reason: `[调安排] ${reason}`,
          });
        }
        App.utils.showToast('考试安排调整成功', 'success');
        App.pages.loadAdjustmentsTable();
      } catch (e) { App.utils.showToast(e.message || '调整失败', 'error'); }
    },
    openChangeTeacherModal(examId, classroomId, classroomName) {
      // 动态获取当前分配，渲染到 Modal
      const renderModal = (fixedTeachers, patrolTeachers) => {
        const allTeachers = [
          ...fixedTeachers.map(t => ({ ...t, display_role: 'fixed', display_room: classroomName })),
          ...patrolTeachers.map(t => ({ ...t, display_role: '流动监考', display_room: '全场' })),
        ];
        const teacherOptions = allTeachers.length > 0
          ? allTeachers.map(t => `<option value="${t.teacher_id}:${t.role}">${App.utils.escapeHtml(t.teacher_name)} (${t.display_role}${t.display_room !== '全场' ? '·'+t.display_room : ''})</option>`).join('')
          : '<option value="">暂无分配教师</option>';
        App.utils.showModal('更换监考教师', `
          <div class="form-group">
            <label class="form-label">当前教师（选择要替换的）</label>
            <select class="form-select" id="oldTeacherSelect">${teacherOptions}</select>
          </div>
          <div class="form-group">
            <label class="form-label">选择新教师</label>
            <select class="form-select" id="changeTeacherSelect"><option value="">--请选择教师--</option></select>
          </div>
          <div class="form-group mt-2">
            <label class="form-label">调整原因（必填）</label>
            <input class="form-input" id="changeTeacherReason" placeholder="请输入调整原因" />
          </div>
        `, () => App.handlers.submitChangeTeacher(examId, fixedTeachers, patrolTeachers), '确认更换');
        App.handlers.loadTeacherOptions('changeTeacherSelect');
      };

      // 从缓存中找这场考试的教师分配
      const cache = App.cache.examOverview;
      const items = cache?.data?.items || [];
      const exam = items.find(e => String(e.id) === String(examId));
      const fixedTeachers = exam ? (exam.teachers || []).filter(t => t.role === 'fixed' && String(t.classroom_id) === String(classroomId)) : [];
      const patrolTeachers = exam ? (exam.teachers || []).filter(t => t.role === 'patrol') : [];
      renderModal(fixedTeachers, patrolTeachers);
    },
    async loadTeacherOptions(selectId) {
      try {
        const teachers = await App.api.getList('/teachers/');
        const select = document.getElementById(selectId);
        if (!select) return;
        select.innerHTML = '<option value="">--请选择教师--</option>' + teachers.map(t => `<option value="${t.id}">${App.utils.escapeHtml(t.name)} (当前${t.current_slots || 0}场/最多${t.max_slots || 0}场)</option>`).join('');
      } catch { /* ignore */ }
    },
    async submitChangeTeacher(examId, fixedTeachers, patrolTeachers) {
      const oldSelect = document.getElementById('oldTeacherSelect').value;
      const newTeacherId = document.getElementById('changeTeacherSelect').value;
      const reason = document.getElementById('changeTeacherReason').value.trim();
      if (!oldSelect) { App.utils.showToast('请选择要替换的教师', 'warning'); return; }
      if (!newTeacherId) { App.utils.showToast('请选择新教师', 'warning'); return; }
      if (!reason) { App.utils.showToast('请输入调整原因', 'warning'); return; }
      const parts = oldSelect.split(':');
      const oldTeacherId = parseInt(parts[0]);
      const role = parts[1] || 'fixed';
      if (isNaN(oldTeacherId)) { App.utils.showToast('原教师ID无效，请重新选择', 'error'); return; }
      try {
        await App.api.post('/adjustments/change-teacher', {
          exam_id: examId,
          old_teacher_id: oldTeacherId,
          new_teacher_id: parseInt(newTeacherId),
          role: role,
          reason: reason,
        });
        App.utils.showToast('教师更换成功', 'success');
        App.pages.loadAdjustmentsTable();
      } catch (e) { App.utils.showToast(e.message || '更换失败', 'error'); }
    },

    // --- Teacher Transfer ---
    async loadTeacherAAssignments() {
      const teacherId = document.getElementById('teacherASelect').value;
      if (!teacherId) { document.getElementById('teacherAList').innerHTML = '<div class="empty-state py-4"><p>请选择教师A</p></div>'; return; }
      await App.handlers.loadTeacherAssignments(teacherId, 'teacherAList', 'teacherACount', 'transferSlotA');
    },
    async loadTeacherBAssignments() {
      const teacherId = document.getElementById('teacherBSelect').value;
      if (!teacherId) { document.getElementById('teacherBList').innerHTML = '<div class="empty-state py-4"><p>请选择教师B</p></div>'; return; }
      await App.handlers.loadTeacherAssignments(teacherId, 'teacherBList', 'teacherBCount', 'transferSlotB');
    },
    async loadTeacherAssignments(teacherId, listId, countId, selectId) {
      try {
        const data = await App.api.get(`/teachers/${teacherId}/exams`);
        const payload = data.data || {};
        const fixedExams = payload.fixed_exams || [];
        const patrolExams = payload.patrol_exams || [];
        // 标记类型以便列表展示
        fixedExams.forEach(e => e.role = 'fixed');
        patrolExams.forEach(e => e.role = 'patrol');
        const allExams = [...fixedExams, ...patrolExams];
        allExams.sort((a, b) => ((a.day_of_week || 0) - (b.day_of_week || 0)) || ((a.slot_code || '').localeCompare(b.slot_code || '')));

        document.getElementById(countId).textContent = allExams.length + '场';

        const listEl = document.getElementById(listId);
        if (allExams.length === 0) { listEl.innerHTML = '<div class="empty-state py-4"><p>暂无监考场次</p></div>'; }
        else {
          listEl.innerHTML = allExams.map(a => {
            const roomText = a.assigned_classroom || (a.classrooms || []).map(c => c.classroom_name).join(', ') || '--';
            const roleBadge = a.role === 'fixed'
              ? '<span class="badge badge-info text-xs">固定</span>'
              : '<span class="badge badge-warning text-xs">流动</span>';
            return `
            <div class="p-3 border-b border-gray-100 hover:bg-gray-50 text-sm">
              <div class="font-medium text-gray-800">${App.utils.escapeHtml(a.course_name || '')} ${roleBadge}</div>
              <div class="text-xs text-gray-500 mt-1"><i class="fas fa-calendar"></i> ${App.utils.escapeHtml(a.day_name || '')} ${App.utils.escapeHtml(a.slot_code || '')} (${App.utils.escapeHtml(a.time_range || '')})</div>
              <div class="text-xs text-gray-500"><i class="fas fa-door-open"></i> ${App.utils.escapeHtml(roomText)}</div>
            </div>
          `;
          }).join('');
        }
        // Populate select
        const select = document.getElementById(selectId);
        if (select) {
          select.innerHTML = allExams.length === 0 ? '<option value="">无场次</option>' :
            allExams.map(a => `<option value="${a.exam_id}">${App.utils.escapeHtml(a.course_name || '')} - ${App.utils.escapeHtml(a.day_name || '')}${App.utils.escapeHtml(a.slot_code || '')}</option>`).join('');
        }
      } catch { /* ignore */ }
    },
    onTransferTypeChange() {
      const type = document.getElementById('transferType').value;
      const bGroup = document.getElementById('transferSlotBGroup');
      bGroup.style.display = (type === 'swap' || type === 'transfer') ? 'block' : 'none';
    },
    async executeTransfer() {
      const type = document.getElementById('transferType').value;
      const teacherAId = Number(document.getElementById('teacherASelect').value);
      const teacherBId = Number(document.getElementById('teacherBSelect').value);
      const slotA = Number(document.getElementById('transferSlotA').value);
      const slotB = Number(document.getElementById('transferSlotB').value);
      const reasonRaw = document.getElementById('transferReason').value;
      const reason = reasonRaw && reasonRaw.trim() ? reasonRaw.trim() : '教师调剂';

      if (!type) { App.utils.showToast('请选择调剂类型', 'warning'); return; }
      if (!teacherAId) { App.utils.showToast('请选择教师A', 'warning'); return; }

      try {
        if (type === 'swap') {
          if (!teacherBId || !slotA || !slotB) { App.utils.showToast('请完善交换信息', 'warning'); return; }
          await App.api.post('/adjustments/teacher-swap', { teacher_a_id: teacherAId, teacher_b_id: teacherBId, exam_a_id: slotA, exam_b_id: slotB, reason });
        } else if (type === 'transfer') {
          if (!teacherBId || !slotA) { App.utils.showToast('请完善转移信息', 'warning'); return; }
          await App.api.post('/adjustments/teacher-transfer', { exam_id: slotA, from_teacher_id: teacherAId, to_teacher_id: teacherBId, role: 'fixed', reason });
        } else if (type === 'batch-transfer') {
          if (!teacherBId) { App.utils.showToast('请选择教师B', 'warning'); return; }
          await App.api.post('/adjustments/teacher-batch-transfer', { from_teacher_id: teacherAId, to_teacher_id: teacherBId, reason });
        }
        App.utils.showToast('调剂操作成功', 'success');
        App.handlers.loadTeacherAAssignments();
        App.handlers.loadTeacherBAssignments();
      } catch (e) { App.utils.showToast(e.message || '调剂失败', 'error'); }
    },
    highlightRoom(examIdx, roomIdx, enter) {
      const row = document.querySelector(`tr[data-exam-idx="${examIdx}"]`);
      if (!row) return;
      const blocks = row.querySelectorAll(`[data-room-idx="${roomIdx}"]`);
      blocks.forEach(b => {
        if (enter) {
          b.style.backgroundColor = '#dbeafe';
          b.style.borderColor = '#3b82f6';
          b.style.boxShadow = '0 0 0 2px rgba(59,130,246,0.15)';
        } else {
          b.style.backgroundColor = b.dataset.bg;
          b.style.borderColor = '#e5e7eb';
          b.style.boxShadow = 'none';
        }
      });
    },
    async undoLastTransfer() {
      try {
        await App.api.post('/adjustments/undo-last');
        App.utils.showToast('撤销成功', 'success');
      } catch (e) { App.utils.showToast(e.message || '撤销失败', 'error'); }
    },

    // --- Import / Export ---
    downloadTemplate(entity) {
      if (entity === 'all-in-one') {
        const url = `${API_BASE}/import-export/templates/all-in-one`;
        const a = document.createElement('a');
        a.href = url;
        a.download = 'all_in_one_template.xlsx';
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        return;
      }
      const url = `${API_BASE}/import-export/templates/${entity}`;
      const a = document.createElement('a');
      a.href = url;
      a.download = `${entity}_template.xlsx`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
    },
    async clearAllData() {
      App.utils.showModal('⚠️ 确认清除基础资料', `
        <div class="space-y-2 text-sm">
          <p class="text-red-600 font-semibold">此操作将删除专业、教师、教室、班级、课程、学生及课程班级关联，无法撤销。</p>
          <p>保留数据：<span class="font-medium">考试时段、审计日志</span></p>
          <p class="text-gray-500">仅限没有考试、巡考或版本记录且无待核实监考场次的数据库。操作前请先备份。</p>
        </div>
      `, async () => {
        try {
          const res = await App.api.post('/import-export/clear-data', { confirm: true, preserve_audit_logs: true });
          App.utils.showToast('数据清除完成', 'success');
          const cleared = res.data?.cleared || {};
          const preserved = res.data?.preserved || [];
          let html = '<div class="space-y-2 text-sm">';
          html += '<div><span class="font-semibold">已清除：</span></div>';
          html += '<div class="grid grid-cols-2 gap-1 text-xs">';
          for (const [k, v] of Object.entries(cleared)) {
            html += `<div class="px-2 py-1 rounded ${v.includes('失败') ? 'bg-red-50 text-red-600' : 'bg-green-50 text-green-700'}">${k}: ${v}</div>`;
          }
          html += '</div>';
          html += `<div class="mt-2"><span class="font-semibold">已保留：</span> ${preserved.join('、')}</div>`;
          html += '</div>';
          App.utils.showModal('清除结果', html, null, '确定');
        } catch (e) {
          App.utils.showToast(e.message || '清除失败', 'error');
        }
      }, '确认清除', '取消');
    },
    async initTimeSlots() {
      App.utils.showModal('补齐标准时段', '只补齐缺失的周一至周五模板，保留原有时段和自定义时间。已有考试日期或排考版本时将拒绝操作。', async () => {
        try {
          const res = await App.api.post('/import-export/init-time-slots');
          App.utils.showToast(res.message, 'success');
          const data = res.data || {};
          const slots = data.slots || [];
          let info = '现有标准时段\n';
          for (const s of slots) {
            info += `ID=${s.id}: 周${['一','二','三','四','五'][s.day_of_week-1]} ${s.slot_code} (${s.start_time}-${s.end_time})\n`;
          }
          App.utils.showModal('时段初始化完成', `<pre class="text-xs bg-gray-50 p-3 rounded overflow-auto" style="max-height: 300px;">${App.utils.escapeHtml(info)}</pre>`, null, '确定');
        } catch (e) {
          App.utils.showToast(e.message || '补齐失败', 'error');
        }
      }, '确定补齐', '取消');
    },
    resetReview() {
      App.review = null;
      document.getElementById('btnCommitImport').style.display = 'none';
      document.getElementById('importResultPanel').style.display = 'none';
    },
    handleFileUpload(event) {
      App.handlers.resetReview();
      const file = event.target.files[0];
      document.getElementById('uploadPreview').style.display = file ? 'block' : 'none';
      if (!file) return;
      document.getElementById('uploadFileName').textContent = file.name;
      document.getElementById('uploadFileSize').textContent = (file.size / 1024).toFixed(1) + ' KB';
    },
    clearUpload() {
      if (App.importing) return;
      App.handlers.resetReview();
      document.getElementById('importFileInput').value = '';
      document.getElementById('uploadPreview').style.display = 'none';
    },
    async confirmImport(commit = false) {
      const input = document.getElementById('importFileInput');
      const select = document.getElementById('importTypeSelect');
      const file = input.files[0];
      const entity = select.value;
      if (!file || App.importing) return;
      if (commit && (App.review?.file !== file || App.review?.entity !== entity)) {
        App.utils.showToast('文件或类型已更改，请先预检。', 'warning');
        return;
      }
      App.handlers.resetReview();
      App.importing = true;
      const preview = document.getElementById('btnConfirmImport');
      preview.disabled = select.disabled = input.disabled = true;
      preview.textContent = commit ? '正在重新校验并写入…' : '正在预检…';
      const form = new FormData();
      form.append('file', file);
      const path = entity === 'all-in-one' ? 'import-excel-all' : 'import-excel/' + entity;
      try {
        const { data } = await App.api.post('/import-export/' + path + '?dry_run=' + !commit, form);
        if (file !== input.files[0] || entity !== select.value) return;
        if (data?.dry_run !== !commit || !Array.isArray(data.issues) || !Array.isArray(data.sheets)) {
          App.utils.showToast('导入报告不完整，请核对基础资料后再操作。', 'error');
          return;
        }
        if (data.success && !data.error_count && !data.issues.length) {
          if (!commit && data.committed === false && data.valid_count > 0) {
            App.review = { file, entity };
            const confirm = document.getElementById('btnCommitImport');
            confirm.textContent = '确认整批导入 ' + data.valid_count + ' 条';
            confirm.style.display = 'inline-flex';
          } else if (commit && data.committed === true) {
            for (const key of Object.keys(App.cache)) App.cache[key] = null;
            input.value = '';
            document.getElementById('uploadPreview').style.display = 'none';
          }
        }
        App.handlers.showImportResult(data);
      } catch {
        if (commit) App.utils.showToast('请核对基础资料后再预检，避免重复提交。', 'warning');
      } finally {
        App.importing = false;
        preview.disabled = select.disabled = input.disabled = false;
        preview.textContent = '预检文件';
      }
    },
    showImportResult(data) {
      document.getElementById('importResultPanel').style.display = 'block';
      const ok = data.success && (data.dry_run || data.committed);
      for (const name of ['Success', 'Error']) {
        const alert = document.getElementById('import' + name + 'Alert');
        alert.style.display = (name === 'Success') === ok ? 'block' : 'none';
        alert.querySelector('span').textContent = data.overall_summary;
      }
      document.getElementById('importSheetSummary').replaceChildren(...data.sheets.map(sheet => {
        const detail = document.createElement('p');
        detail.textContent = [sheet.sheet_name, '共 ' + sheet.total_count + ' 条',
          '通过 ' + sheet.valid_count + ' 条', '写入 ' + sheet.success_count + ' 条'].join(' · ');
        return detail;
      }));
      const rows = (id, values) => {
        const table = document.getElementById(id);
        table.style.display = values.length ? 'block' : 'none';
        table.querySelector('tbody').replaceChildren(...values.map(fields => {
          const row = document.createElement('tr');
          for (const field of fields) row.insertCell().textContent = field ?? '—';
          return row;
        }));
      };
      rows('importErrorTable', data.issues.length
        ? data.issues.map(i => [i.sheet_name, i.row, [i.column, i.cell].filter(Boolean).join(' · '), i.message])
        : data.errors.map(e => [null, null, null, e]));
      rows('importWarningTable', data.warnings.map(w => [w]));
    },
    exportExcel() {
      return App.handlers.downloadReport('excel', '', '现行');
    },
    exportSelected(format) {
      const picker = document.getElementById('exportVersion');
      const selected = picker.selectedOptions[0];
      if (picker.disabled || !selected) {
        App.utils.showToast('请先核对导出范围。', 'warning');
        return;
      }
      return App.handlers.downloadReport(format, picker.value, selected.dataset.state || '现行');
    },
    async downloadReport(format, versionId, state) {
      const suffix = versionId ? '?version_id=' + encodeURIComponent(versionId) : '';
      const extension = { excel: 'xlsx', 'teacher-stats': 'xlsx', sql: 'sql', json: 'json' }[format];
      const name = format === 'teacher-stats' ? '教师场次统计' : '排考结果';
      try {
        const response = await fetch(API_BASE + '/import-export/export/' + format + suffix);
        if (!response.ok) {
          const info = await response.json().catch(() => null);
          throw new Error(typeof info?.detail === 'string' ? info.detail : '无法导出该版本。');
        }
        let blob;
        if (format === 'json') {
          const { data } = await response.json();
          if (!Array.isArray(data?.exams) || (versionId && String(data.version_id) !== versionId)) {
            throw new Error('报表和所选版本不符。');
          }
          blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
        } else {
          if (!response.headers.get('content-disposition')) throw new Error('未收到有效的报表文件。');
          blob = await response.blob();
        }
        const label = state + (versionId ? '_v' + versionId : '');
        App.utils.downloadBlob(blob, name + '_' + label + '_' + App.utils.formatDate(new Date()) + '.' + extension);
      } catch (error) {
        App.utils.showToast(error.message || '导出失败', 'error');
      }
    },

    // --- Audit Logs ---
    async loadAuditLogs() { await App.pages.loadAuditLogsTable(); },
    resetAuditFilters() {
      document.getElementById('auditOperationType').value = '';
      document.getElementById('auditDateFrom').value = '';
      document.getElementById('auditDateTo').value = '';
      document.getElementById('auditSearch').value = '';
      App.pagination.auditLogs.page = 1;
      App.pages.loadAuditLogsTable();
    },
  },

  // ==========================================
  // 初始化
  // ==========================================
  init() {
    // Navigation click handlers
    document.querySelectorAll('#mainNav .nav-tab').forEach(tab => {
      tab.addEventListener('click', () => App.nav.to(tab.dataset.page));
    });
    // Base data sub-tabs
    document.getElementById('baseDataSearch').addEventListener('keydown', event => {
      if (event.key === 'Enter' && !event.isComposing) App.handlers.searchBaseData();
    });
    document.querySelectorAll('#baseDataSubTabs .sub-tab').forEach(tab => {
      tab.addEventListener('click', () => {
        App.currentBaseDataType = tab.dataset.type;
        App.selectedIds = [];
        App.handlers.updateBatchDeleteUI();
        document.querySelectorAll('#baseDataSubTabs .sub-tab').forEach(t => t.classList.remove('active'));
        tab.classList.add('active');
        App.pagination[App.currentBaseDataType].page = 1;
        App.pages.renderBaseDataTable();
      });
    });
    // Results sub-tabs
    document.querySelectorAll('#resultsSubTabs .sub-tab').forEach(tab => {
      tab.addEventListener('click', () => App.handlers.switchResultView(tab.dataset.view));
    });
    // Upload zone drag & drop
    const uploadZone = document.getElementById('uploadZone');
    if (uploadZone) {
      uploadZone.addEventListener('dragover', (e) => { e.preventDefault(); uploadZone.classList.add('dragover'); });
      uploadZone.addEventListener('dragleave', () => uploadZone.classList.remove('dragover'));
      uploadZone.addEventListener('drop', (e) => {
        e.preventDefault();
        uploadZone.classList.remove('dragover');
        const files = e.dataTransfer.files;
        if (files.length > 0 && !App.importing) {
          const input = document.getElementById('importFileInput');
          const dt = new DataTransfer();
          dt.items.add(files[0]);
          input.files = dt.files;
          App.handlers.handleFileUpload({ target: input });
        }
      });
    }
    // Initial page render
    const restoreScheduler = history.state?.scheduler && ['admin', 'operator'].includes(App.identity?.role);
    App.nav.to(restoreScheduler ? 'scheduler' : 'dashboard');
    App.utils.showToast('考试排考系统已加载', 'success');
  },

  // ============================================================
  // AI 聊天助手模块
  // ============================================================
  chat: {
    sessionId: `session_${Date.now()}`,
    isLoading: false,
    isExpanded: false,
    messages: [],

    /** 切换内嵌聊天面板展开/收起 */
    toggleEmbedded() {
      const body = document.getElementById('chatPanelBody');
      const icon = document.getElementById('chatPanelToggleIcon');
      const hint = document.getElementById('chatPanelToggleHint');
      if (!body) return;

      if (this.isExpanded) {
        // 收起
        body.classList.remove('expanded');
        if (icon) icon.classList.remove('rotate-180');
        if (hint) hint.textContent = '点击展开';
      } else {
        // 展开
        body.classList.add('expanded');
        if (icon) icon.classList.add('rotate-180');
        if (hint) hint.textContent = '点击收起';
        // 聚焦输入框
        setTimeout(() => {
          document.getElementById('chatInput')?.focus();
        }, 50);
      }
      this.isExpanded = !this.isExpanded;
    },

    /** 发送消息 */
    async sendMessage() {
      const input = document.getElementById('chatInput');
      if (!input) return;

      const content = input.value.trim();
      if (!content || this.isLoading) return;

      // 清空输入框
      input.value = '';

      // 隐藏欢迎语
      const welcome = document.getElementById('chatWelcome');
      if (welcome) welcome.style.display = 'none';

      // 添加用户消息到历史和 UI
      this.messages.push({ role: 'user', content });
      this.appendMessage('user', content);

      // 显示加载状态
      this.isLoading = true;
      const loadingDiv = this.showLoading();

      let response;
      try {
        // 发起 SSE 请求
        response = await fetch('/api/chat/stream', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            sessionId: this.sessionId,
            messages: this.messages,
          }),
        });

        if (!response.ok) {
          throw new Error(`HTTP ${response.status}`);
        }

        // 惰性创建助手文本气泡（仅当有 text 事件时才创建）
        let assistantMsg = null;
        let msgDiv = null;

        // 读取 SSE 流
        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;

          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split('\n');
          buffer = lines.pop() || '';

          for (const line of lines) {
            if (!line.startsWith('data:')) continue;
            const dataStr = line.slice(5).trim();
            if (!dataStr || dataStr === '[DONE]') continue;

            try {
              const data = JSON.parse(dataStr);

              if (data.type === 'text') {
                // 惰性创建助手消息气泡（左对齐，仅文本对话用）
                if (!msgDiv) {
                  assistantMsg = { role: 'assistant', content: '' };
                  this.messages.push(assistantMsg);
                  msgDiv = this.appendMessage('assistant', '');
                }
                assistantMsg.content += data.content;
                this.appendText(msgDiv, data.content);
              } else if (data.type === 'tool_result') {
                // 工具结果：全宽居中卡片，不套气泡
                this.appendToolResult(data.tool, data.data);
              } else if (data.type === 'error') {
                // 显示错误信息
                this.isLoading = false;
                this.hideLoading(loadingDiv);
                this.appendMessage('error', data.content || '服务出错，请稍后重试。');
              } else if (data.type === 'done') {
                this.isLoading = false;
                this.hideLoading(loadingDiv);
                // SSE 流结束，将累积的 Markdown 渲染为 HTML
                if (msgDiv && assistantMsg) {
                  const contentDiv = msgDiv.querySelector('.assistant-content');
                  if (contentDiv) {
                    this.renderMarkdown(contentDiv, assistantMsg.content);
                  }
                }
              }
            } catch (e) {
              // 忽略解析错误
            }
          }
        }
      } catch (err) {
        console.error('Chat error:', err);
        this.hideLoading(loadingDiv);
        this.isLoading = false;
        this.appendMessage('error', '连接失败，请稍后重试。');
      }
    },

    /** 添加消息到 UI */
    appendMessage(role, content) {
      const container = document.getElementById('chatMessages');
      if (!container) return null;

      const div = document.createElement('div');
      div.className = `flex ${role === 'user' ? 'justify-end' : 'justify-start'}`;

      if (role === 'user') {
        div.innerHTML = `
          <div class="max-w-[95%] px-3 py-2 rounded-2xl rounded-br-md" style="background: #3B82F6; color: white;">
            ${this.escapeHtml(content)}
          </div>
        `;
      } else if (role === 'assistant') {
        div.innerHTML = `
          <div class="max-w-[95%] px-3 py-2 rounded-2xl rounded-bl-md bg-white border" style="border-color: #E5E7EB;">
            <div class="flex items-start gap-2">
              <i class="fas fa-robot text-blue-500 mt-0.5"></i>
              <div class="assistant-content">${content || '<span class="text-gray-400">...</span>'}</div>
            </div>
          </div>
        `;
      } else if (role === 'error') {
        div.innerHTML = `
          <div class="max-w-[95%] px-3 py-2 rounded-2xl bg-red-50 text-red-600 border border-red-200">
            <i class="fas fa-exclamation-circle mr-1"></i>${this.escapeHtml(content)}
          </div>
        `;
      }

      container.appendChild(div);
      container.scrollTop = container.scrollHeight;
      return div;
    },

    /** 流式追加文字到消息元素 */
    appendText(msgDiv, text) {
      if (!msgDiv) return;
      const contentDiv = msgDiv.querySelector('.assistant-content');
      if (contentDiv) {
        contentDiv.textContent += text;
        // 滚动到底部
        const container = document.getElementById('chatMessages');
        if (container) container.scrollTop = container.scrollHeight;
      }
    },

    /**
     * 将 Markdown 文本渲染为安全的 HTML 并高亮代码块
     * 用于 SSE 流结束后替换纯文本为渲染后的内容
     */
    renderMarkdown(element, mdText) {
      if (!element) return;
      // CDN 加载失败时的降级处理
      if (typeof marked === 'undefined' || typeof DOMPurify === 'undefined') {
        element.textContent = mdText || '';
        return;
      }
      try {
        const rawHtml = marked.parse(mdText || '');
        const cleanHtml = DOMPurify.sanitize(rawHtml);
        element.innerHTML = cleanHtml;
        // 对代码块应用 highlight.js
        if (window.hljs) {
          element.querySelectorAll('pre code').forEach(block => {
            window.hljs.highlightElement(block);
          });
        }
      } catch (e) {
        console.error('[Chat] Markdown render error:', e);
        element.textContent = mdText || '';
      }
    },

    /** 渲染工具结果为全宽居中卡片（无气泡） */
    appendToolResult(toolName, data) {
      console.log('appendToolResult called:', toolName, data); // 调试日志
      const container = document.getElementById('chatMessages');
      if (!container) return;

      // 全宽居中卡片容器
      const wrapper = document.createElement('div');
      wrapper.className = 'flex justify-center my-3';

      const card = document.createElement('div');
      card.className = 'w-full max-w-[65%] bg-white rounded-2xl border border-blue-100 shadow-sm overflow-hidden';

      // 卡片头部
      const header = document.createElement('div');
      header.className = 'px-4 py-2 bg-gradient-to-r from-blue-50 to-indigo-50 border-b border-blue-100 flex items-center gap-2';
      header.innerHTML = '<i class="fas fa-robot text-blue-500"></i><span class="text-sm font-medium text-gray-700">查询结果</span>';
      card.appendChild(header);

      // 卡片内容
      const body = document.createElement('div');
      body.className = 'p-4';

      try {
        if (toolName === 'query_classrooms') {
          body.innerHTML = this._renderClassroomTable(data);
        } else if (toolName === 'query_teacher_assignments') {
          body.innerHTML = this._renderTeacherAssignments(data);
        } else if (toolName === 'query_class_exams') {
          body.innerHTML = this._renderClassExams(data);
        } else {
          body.textContent = JSON.stringify(data, null, 2);
        }
      } catch (e) {
        console.error('渲染工具结果出错:', toolName, e);
        body.textContent = JSON.stringify(data, null, 2);
      }

      card.appendChild(body);
      wrapper.appendChild(card);
      container.appendChild(wrapper);
      container.scrollTop = container.scrollHeight;

      // 保存到对话历史
      this.messages.push({ role: 'assistant', content: `[${toolName} 查询结果]` });
    },

    /** 渲染教室查询结果表格（返回 HTML 字符串） */
    _renderClassroomTable(data) {
      const query = data.query || {};
      const dayLabel = query.day_name || '全部';
      const slotLabel = query.slot_code || '全部';

      let html = `<div class="mb-4">
        <div class="flex items-center gap-3 mb-3">
          <span class="text-sm font-medium text-gray-600">${dayLabel} ${slotLabel}</span>
        </div>
        <div class="flex flex-wrap gap-2">
          <span class="inline-flex items-center px-3 py-1 rounded-full text-sm font-medium bg-gray-100 text-gray-700">
            <i class="fas fa-building mr-1"></i> 总 ${data.total_classrooms} 间
          </span>
          <span class="inline-flex items-center px-3 py-1 rounded-full text-sm font-medium bg-red-50 text-red-700">
            <i class="fas fa-lock mr-1"></i> 已占用 ${data.occupied_count} 间
          </span>
          <span class="inline-flex items-center px-3 py-1 rounded-full text-sm font-medium bg-green-50 text-green-700">
            <i class="fas fa-check-circle mr-1"></i> 空闲 ${data.free_count} 间
          </span>
        </div>
      </div>`;

      // 已占用教室表格
      if (data.occupied && data.occupied.length > 0) {
        html += `<div class="mb-5">`;
        html += `<div class="text-sm font-semibold text-red-700 mb-2 flex items-center gap-1"><i class="fas fa-lock"></i> 已占用教室</div>`;
        html += `<div class="overflow-x-auto rounded-lg border border-red-200">`;
        html += `<table class="w-full text-sm" style="min-width: 900px;">`;
        html += `<thead><tr class="bg-red-50 text-red-700">`;
        html += `<th class="px-4 py-2 text-left font-semibold">教室</th>`;
        html += `<th class="px-4 py-2 text-center font-semibold" style="width: 90px;">类型</th>`;
        html += `<th class="px-4 py-2 text-left font-semibold">考试科目</th>`;
        html += `<th class="px-4 py-2 text-left font-semibold" style="width: 170px;">考试时间</th>`;
        html += `<th class="px-4 py-2 text-left font-semibold">涉考班级</th>`;
        html += `<th class="px-4 py-2 text-center font-semibold" style="width: 80px;">人数</th>`;
        html += `<th class="px-4 py-2 text-left font-semibold">固定监考</th>`;
        html += `<th class="px-4 py-2 text-left font-semibold">流动监考</th>`;
        html += `</tr></thead><tbody>`;
        for (const c of data.occupied) {
          const courseText = c.exams.map(e => this.escapeHtml(e.course) + (e.exam_label ? ` <span class="font-medium ${e.exam_label === 'A' ? 'text-blue-600' : 'text-orange-600'}">(${e.exam_label})</span>` : '')).join('<br>');
          const timeText = c.exams.map(e => this.escapeHtml(e.time_str || '')).join('<br>');
          const classesText = c.exams.map(e => Array.isArray(e.classes) ? e.classes.map(cls => this.escapeHtml(cls)).join(', ') : '').join('<br>');
          const studentsText = c.exams.map(e => e.students + '人').join('<br>');
          const fixedTeacherText = c.exams.map(e => Array.isArray(e.fixed_teachers) ? e.fixed_teachers.map(t => this.escapeHtml(t)).join(', ') : '').join('<br>');
          const patrolTeacherText = c.exams.map(e => Array.isArray(e.patrol_teachers) ? e.patrol_teachers.map(t => this.escapeHtml(t)).join(', ') : '').join('<br>');
          html += `<tr class="border-t border-red-100 hover:bg-red-50/50">`;
          html += `<td class="px-4 py-2.5 font-medium text-gray-800">${this.escapeHtml(c.name)}</td>`;
          html += `<td class="px-4 py-2.5 text-center"><span class="inline-block px-2 py-0.5 rounded text-xs font-medium ${c.type === 'Lecture' ? 'bg-purple-100 text-purple-700' : 'bg-blue-100 text-blue-700'}">${c.type}</span></td>`;
          html += `<td class="px-4 py-2.5 text-gray-700 text-sm">${courseText}</td>`;
          html += `<td class="px-4 py-2.5 text-sm text-gray-600">${timeText}</td>`;
          html += `<td class="px-4 py-2.5 text-sm text-gray-600">${classesText}</td>`;
          html += `<td class="px-4 py-2.5 text-center text-gray-500 text-sm">${studentsText}</td>`;
          html += `<td class="px-4 py-2.5 text-sm text-gray-800">${fixedTeacherText}</td>`;
          html += `<td class="px-4 py-2.5 text-sm text-gray-800">${patrolTeacherText}</td>`;
          html += `</tr>`;
        }
        html += `</tbody></table></div></div>`;
      }

      // 空闲教室表格
      if (data.free && data.free.length > 0) {
        html += `<div class="mb-3">`;
        html += `<div class="text-sm font-semibold text-green-700 mb-2 flex items-center gap-1"><i class="fas fa-check-circle"></i> 空闲教室</div>`;
        html += `<div class="overflow-x-auto rounded-lg border border-green-200">`;
        html += `<table class="w-full text-sm" style="min-width: 400px;">`;
        html += `<thead><tr class="bg-green-50 text-green-700">`;
        html += `<th class="px-4 py-2 text-left font-semibold">教室</th>`;
        html += `<th class="px-4 py-2 text-center font-semibold" style="width: 90px;">类型</th>`;
        html += `</tr></thead><tbody>`;
        for (const c of data.free) {
          html += `<tr class="border-t border-green-100 hover:bg-green-50/50">`;
          html += `<td class="px-4 py-2.5 font-medium text-gray-800">${this.escapeHtml(c.name)}</td>`;
          html += `<td class="px-4 py-2.5 text-center"><span class="inline-block px-2 py-0.5 rounded text-xs font-medium ${c.type === 'Lecture' ? 'bg-purple-100 text-purple-700' : 'bg-blue-100 text-blue-700'}">${c.type}</span></td>`;
          html += `</tr>`;
        }
        html += `</tbody></table></div></div>`;
      }

      if ((!data.occupied || data.occupied.length === 0) && (!data.free || data.free.length === 0)) {
        html += '<div class="text-sm text-gray-400 py-6 text-center"><i class="fas fa-inbox text-2xl mb-2"></i><p>暂无教室数据</p></div>';
      }

      return html;
    },

    /** 渲染教师监考安排（返回 HTML 字符串） */
    _renderTeacherAssignments(data) {
      if (!data.found) {
        return `<div class="text-sm text-gray-400 py-6 text-center"><i class="fas fa-user-slash text-2xl mb-2"></i><p>${data.message || '未找到教师'}</p></div>`;
      }

      const query = data.query || {};
      const dayLabel = query.day_name || '全部';

      // 支持多教师查询结果（data.teachers）或单教师（向后兼容 data.teacher）
      const teachers = data.teachers || [{
        teacher: data.teacher,
        assignments: data.assignments,
        patrol_slots: data.patrol_slots,
        total_assignments: data.total_assignments,
      }];

      let html = `<div class="mb-4">`;

      // 如果有多个教师，显示汇总信息
      if (teachers.length > 1) {
        const totalTeachers = teachers.length;
        const teachersWithAssignments = teachers.filter(t => (t.assignments && t.assignments.length > 0) || (t.patrol_slots && t.patrol_slots.length > 0)).length;
        html += `<div class="flex items-center gap-3 mb-3">`;
        html += `<span class="text-sm font-medium text-gray-600">共找到 ${totalTeachers} 位教师，${teachersWithAssignments} 位有监考安排（${dayLabel}）</span>`;
        html += `</div>`;
      }

      // 为每位教师渲染卡片
      for (let i = 0; i < teachers.length; i++) {
        const tData = teachers[i];
        const teacher = tData.teacher;
        const assignments = tData.assignments || [];
        const patrolSlots = tData.patrol_slots || [];
        const hasAssignments = assignments.length > 0 || patrolSlots.length > 0;

        // 多教师情况下添加分隔
        if (i > 0) {
          html += `<hr class="my-4 border-gray-200">`;
        }

        // 教师信息卡片
        html += `<div class="mb-3 p-3 bg-blue-50 rounded-lg border border-blue-100">`;
        html += `<div class="flex flex-wrap gap-4 text-sm">`;
        html += `<span class="inline-flex items-center gap-1 text-gray-600"><i class="fas fa-user"></i> ${this.escapeHtml(teacher.name)}</span>`;
        html += `<span class="inline-flex items-center gap-1 text-gray-600"><i class="fas fa-tag"></i> ${teacher.teacher_type === 'full_time' ? '专任' : '兼职'}</span>`;
        html += `<span class="inline-flex items-center gap-1 text-gray-600"><i class="fas fa-clipboard-check"></i> 已排 ${teacher.current_slots}/${teacher.max_slots} 场</span>`;
        html += `</div>`;
        html += `</div>`;

        // 考试监考安排表格
        if (assignments.length > 0) {
          html += `<div class="mb-4">`;
          html += `<div class="text-sm font-semibold text-blue-700 mb-2 flex items-center gap-1"><i class="fas fa-chalkboard-teacher"></i> 考试监考安排</div>`;
          html += `<div class="overflow-x-auto rounded-lg border border-blue-200">`;
          html += `<table class="w-full text-sm">`;
          html += `<thead><tr class="bg-blue-50 text-blue-700">`;
          html += `<th class="px-4 py-2 text-left font-semibold">考试课程</th>`;
          html += `<th class="px-4 py-2 text-left font-semibold">时间</th>`;
          html += `<th class="px-4 py-2 text-center font-semibold">角色</th>`;
          html += `<th class="px-4 py-2 text-left font-semibold">教室</th>`;
          html += `<th class="px-4 py-2 text-left font-semibold">涉考班级</th>`;
          html += `<th class="px-4 py-2 text-center font-semibold">人数</th>`;
          html += `<th class="px-4 py-2 text-left font-semibold">流动分组</th>`;
          html += `</tr></thead><tbody>`;

          for (const a of assignments) {
            html += `<tr class="border-t border-blue-100 hover:bg-blue-50/50">`;
            html += `<td class="px-4 py-2.5 font-medium text-gray-800">${this.escapeHtml(a.course_name)}${a.exam_label ? ` <span class="font-medium ${a.exam_label === 'A' ? 'text-blue-600' : 'text-orange-600'}">(${a.exam_label})</span>` : ''}</td>`;
            html += `<td class="px-4 py-2.5 text-gray-600">${this.escapeHtml(a.day_name || '')} ${this.escapeHtml(a.time_str || '')}</td>`;
            html += `<td class="px-4 py-2.5 text-center"><span class="inline-block px-2 py-0.5 rounded text-xs font-medium ${a.role === '固定监考' ? 'bg-green-100 text-green-700' : 'bg-orange-100 text-orange-700'}">${a.role}</span></td>`;
            html += `<td class="px-4 py-2.5 text-gray-600">${a.classroom ? this.escapeHtml(a.classroom) : '<span class="text-gray-400">-</span>'}</td>`;
            html += `<td class="px-4 py-2.5 text-gray-600">${a.class_names && a.class_names.length > 0 ? a.class_names.map(n => this.escapeHtml(n)).join('、') : '<span class="text-gray-400">-</span>'}</td>`;
            html += `<td class="px-4 py-2.5 text-center text-gray-600">${a.total_students ? a.total_students : '<span class="text-gray-400">-</span>'}</td>`;
            html += `<td class="px-4 py-2.5 text-gray-600">${a.patrol_group ? this.escapeHtml(a.patrol_group) : '<span class="text-gray-400">-</span>'}</td>`;
            html += `</tr>`;
          }

          html += `</tbody></table></div></div>`;
        }

        // 流动监考时段
        if (patrolSlots.length > 0) {
          html += `<div class="mb-3">`;
          html += `<div class="text-sm font-semibold text-orange-700 mb-2 flex items-center gap-1"><i class="fas fa-walking"></i> 流动监考时段</div>`;
          html += `<div class="flex flex-wrap gap-2">`;
          for (const p of patrolSlots) {
            html += `<span class="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-sm font-medium bg-orange-50 text-orange-700 border border-orange-200">`;
            html += `<i class="fas fa-clock"></i> ${this.escapeHtml(p.day_name || '')} ${this.escapeHtml(p.time_str || '')}`;
            html += `</span>`;
          }
          html += `</div></div>`;
        }

        // 如果该教师没有任何安排
        if (!hasAssignments) {
          html += '<div class="text-sm text-gray-400 py-4 text-center"><i class="fas fa-inbox text-xl mb-2"></i><p>暂无监考安排</p></div>';
        }
      }

      html += `</div>`;
      return html;
    },

    /** 渲染班级考试安排（返回 HTML 字符串） */
    _renderClassExams(data) {
      if (!data.found) {
        return `<div class="text-sm text-gray-400 py-6 text-center"><i class="fas fa-user-slash text-2xl mb-2"></i><p>${data.message || '未找到班级'}</p></div>`;
      }

      const query = data.query || {};
      const dayLabel = query.day_name || '全部';

      let html = `<div class="mb-4">`;

      // 匹配到多个班级时显示汇总
      if (data.matched_count > 1) {
        html += `<div class="flex items-center gap-3 mb-3">`;
        html += `<span class="text-sm font-medium text-gray-600">共找到 ${data.matched_count} 个班级，总计 ${data.total_exams || 0} 场考试（${dayLabel}）</span>`;
        html += `</div>`;
      }

      const classes = data.classes || [];
      for (let i = 0; i < classes.length; i++) {
        const cls = classes[i];
        const exams = cls.exams || [];

        if (i > 0) {
          html += `<hr class="my-4 border-gray-200">`;
        }

        // 班级信息卡片
        html += `<div class="mb-3 p-3 bg-blue-50 rounded-lg border border-blue-100">`;
        html += `<div class="flex flex-wrap gap-4 text-sm">`;
        html += `<span class="inline-flex items-center gap-1 text-gray-600"><i class="fas fa-users"></i> ${this.escapeHtml(cls.name)}</span>`;
        html += `<span class="inline-flex items-center gap-1 text-gray-600"><i class="fas fa-graduation-cap"></i> ${cls.grade}级</span>`;
        html += `<span class="inline-flex items-center gap-1 text-gray-600"><i class="fas fa-book"></i> ${this.escapeHtml(cls.major || '')}</span>`;
        html += `<span class="inline-flex items-center gap-1 text-gray-600"><i class="fas fa-user-friends"></i> ${cls.student_count}人</span>`;
        html += `</div>`;
        html += `</div>`;

        // 考试安排表格
        if (exams.length > 0) {
          html += `<div class="mb-4">`;
          html += `<div class="text-sm font-semibold text-blue-700 mb-2 flex items-center gap-1"><i class="fas fa-clipboard-list"></i> 考试安排（共 ${exams.length} 场）</div>`;
          html += `<div class="overflow-x-auto rounded-lg border border-blue-200">`;
          html += `<table class="w-full text-sm">`;
          html += `<thead><tr class="bg-blue-50 text-blue-700">`;
          html += `<th class="px-4 py-2 text-left font-semibold">考试课程</th>`;
          html += `<th class="px-4 py-2 text-left font-semibold" style="width: 170px;">时间</th>`;
          html += `<th class="px-4 py-2 text-left font-semibold">教室</th>`;
          html += `<th class="px-4 py-2 text-center font-semibold" style="width: 80px;">人数</th>`;
          html += `<th class="px-4 py-2 text-left font-semibold">固定监考</th>`;
          html += `<th class="px-4 py-2 text-left font-semibold">流动监考</th>`;
          html += `</tr></thead><tbody>`;

          for (const exam of exams) {
            const labelBadge = exam.exam_label
              ? ` <span class="font-medium ${exam.exam_label === 'A' ? 'text-blue-600' : 'text-orange-600'}">(${exam.exam_label})</span>`
              : '';
            const classroomsText = exam.classrooms && exam.classrooms.length > 0
              ? exam.classrooms.map(c => {
                  const name = this.escapeHtml(c.name || c);
                  const students = c.students || 0;
                  return name + '@' + students + '人';
                }).join('、')
              : '<span class="text-gray-400">-</span>';
            const fixedTeachersText = exam.fixed_teachers && exam.fixed_teachers.length > 0
              ? exam.fixed_teachers.map(t => this.escapeHtml(t)).join('、')
              : '<span class="text-gray-400">-</span>';
            const patrolTeachersText = exam.patrol_teachers && exam.patrol_teachers.length > 0
              ? exam.patrol_teachers.map(t => this.escapeHtml(t)).join('、')
              : '<span class="text-gray-400">-</span>';

            html += `<tr class="border-t border-blue-100 hover:bg-blue-50/50">`;
            html += `<td class="px-4 py-2.5 font-medium text-gray-800">${this.escapeHtml(exam.course_name)}${labelBadge}</td>`;
            html += `<td class="px-4 py-2.5 text-sm text-gray-600">${this.escapeHtml(exam.day_name || '')} ${this.escapeHtml(exam.time_str || '')}</td>`;
            html += `<td class="px-4 py-2.5 text-sm text-gray-600">${classroomsText}</td>`;
            html += `<td class="px-4 py-2.5 text-center text-sm text-gray-500">${exam.student_count ? exam.student_count + '人' : '<span class="text-gray-400">-</span>'}</td>`;
            html += `<td class="px-4 py-2.5 text-sm text-gray-800">${fixedTeachersText}</td>`;
            html += `<td class="px-4 py-2.5 text-sm text-gray-800">${patrolTeachersText}</td>`;
            html += `</tr>`;
          }

          html += `</tbody></table></div></div>`;
        } else {
          html += '<div class="text-sm text-gray-400 py-4 text-center"><i class="fas fa-inbox text-xl mb-2"></i><p>暂无已排考的考试安排</p></div>';
        }
      }

      html += `</div>`;
      return html;
    },

    /** 显示加载动画（骨架屏） */
    showLoading() {
      const container = document.getElementById('chatMessages');
      if (!container) return null;

      const div = document.createElement('div');
      div.className = 'flex justify-start';
      div.id = 'chatLoading';
      div.innerHTML = `
        <div class="px-4 py-3 rounded-2xl rounded-bl-md bg-white border border-blue-100 shadow-sm">
          <div class="flex items-start gap-2">
            <i class="fas fa-robot text-blue-500 mt-0.5"></i>
            <div class="skeleton-shimmer">
              <span></span>
              <span></span>
              <span></span>
            </div>
          </div>
        </div>
      `;
      container.appendChild(div);
      container.scrollTop = container.scrollHeight;
      return div;
    },

    /** 隐藏加载动画 */
    hideLoading(loadingDiv) {
      if (loadingDiv && loadingDiv.parentNode) {
        loadingDiv.parentNode.removeChild(loadingDiv);
      }
      const loading = document.getElementById('chatLoading');
      if (loading) loading.remove();
    },

    /** HTML 转义 */
    escapeHtml(str) {
      if (typeof str !== 'string') return str;
      const div = document.createElement('div');
      div.textContent = str;
      return div.innerHTML;
    },

    /** 获取对话历史（发送给后端） */
    getHistory() {
      return this.messages.map(m => ({
        role: m.role,
        content: m.content,
      }));
    },
  },
};

// ==========
// UI 通用折叠控制
// ==========
App.ui = {
  toggleSection(id) {
    const section = document.getElementById(id);
    const body = document.getElementById(id + '-body');
    const icon = section.querySelector('.toggle-icon');
    if (!body) return;
    const isCollapsed = body.style.display === 'none';
    body.style.display = isCollapsed ? 'block' : 'none';
    if (icon) icon.style.transform = isCollapsed ? '' : 'rotate(-90deg)';
  },

  // 初始化：默认折叠下方三个栏目，让聊天框占满空间
  initDashboardCollapse() {
    const ids = ['section-stats', 'section-quick', 'section-activity'];
    ids.forEach(id => {
      const body = document.getElementById(id + '-body');
      const icon = document.getElementById(id)?.querySelector('.toggle-icon');
      if (body) body.style.display = 'none';
      if (icon) icon.style.transform = 'rotate(-90deg)';
    });
  },
};

// Debug: 确保 chat 模块已加载
console.log('[Debug] App.chat loaded:', typeof App.chat !== 'undefined' ? 'YES' : 'NO');
if (typeof App.chat === 'undefined') {
  console.error('[Error] App.chat is undefined! Available App properties:', Object.keys(App));
}

// Launch
document.addEventListener('DOMContentLoaded', async () => {
  const notice = document.getElementById('accessNotice');
  try {
    // 浏览器在同源 /api 下管理 Basic 凭据。先完成单次认证再并发加载业务数据。
    App.identity = await App.api.get('/session');
  } catch (err) {
    notice.textContent = err.message || '无法验证身份';
    const retry = document.createElement('button');
    retry.textContent = '重新登录';
    retry.className = 'btn btn-primary ml-3';
    retry.onclick = () => window.location.reload();
    notice.appendChild(retry);
    return;
  }
  const roles = {viewer: '查看', operator: '操作', exporter: '导出', admin: '管理员'};
  const {name, role} = App.identity;
  document.body.dataset.role = role;
  notice.textContent = name + ' · ' + roles[role] + '　仅管理员可在排考结果中发布或回滚托管版本。';
  App.init();
  App.ui.initDashboardCollapse();
});
