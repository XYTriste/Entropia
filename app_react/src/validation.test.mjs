// 在 app_react 下执行 node --test src/validation.test.mjs，无需 API 或数据库。
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { webcrypto } from 'node:crypto';
import { createRequire } from 'node:module';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { runInNewContext } from 'node:vm';
import { buildSync } from 'esbuild';
import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';

// 在内存中编译实际 React 组件，不写入项目的构建目录。
const bundle = buildSync({
  stdin: {
    resolveDir: fileURLToPath(new URL('.', import.meta.url)),
    contents: `
      export { QueryClient, QueryClientProvider } from '@tanstack/react-query';
      export { readDraftReview } from './api/validation';
      export { changeRequest, courseScope, versionAction } from './api/versionPolicy';
      export { adjustment, mayEdit, readManagedExams, changeSummary } from './api/officialChanges';
      export { default as EngineNotes } from './components/EngineNotes';
      export { default as SessionGate } from './components/SessionGate';
      export { default as VersionActions } from './components/VersionActions';
      export { default as PeriodPicker } from './components/PeriodPicker';
    `,
  },
  bundle: true,
  tsconfig: fileURLToPath(new URL('../tsconfig.app.json', import.meta.url)),
  define: { 'import.meta.env.VITE_API_BASE_URL': '""' },
  packages: 'external',
  platform: 'node',
  format: 'cjs',
  jsx: 'automatic',
  write: false,
});
const mod = { exports: {} };
runInNewContext(bundle.outputFiles[0].text, { module: mod, require: createRequire(import.meta.url) });
const { EngineNotes, readDraftReview, changeRequest, courseScope, versionAction } = mod.exports;
const { adjustment, mayEdit, readManagedExams } = mod.exports;
const { QueryClient, QueryClientProvider, SessionGate, VersionActions, PeriodPicker } = mod.exports;

function legacyApp(options = {}) {
  const elements = {};
  const document = {
    addEventListener() {}, // 跳过页面初始化和登录。
    querySelector() { return null; },
    getElementById(id) {
      return elements[id] ??= {
        style: {},
        appendChild(node) { this.lastChild = node; },
        add(option) { (this.options ??= []).push(option); },
      };
    },
    createElement() {
      return {
        get innerHTML() {
          return this.textContent.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;');
        },
      };
    },
  };
  const js = readFileSync(new URL('../../app/static/js/app.js', import.meta.url), 'utf8');
  const app = runInNewContext(js + '\nApp', {
    document, crypto: webcrypto, AbortSignal, ...options,
    Option: class { constructor(text, value) { Object.assign(this, { text, value }); } },
  });
  app.api.getList = async () => [];
  app.utils.showToast = () => {};
  return { app, elements };
}

const passed = { validation_status: 'passed', validation: { valid: true, issues: [] }, publishable: false };
const failed = {
  validation_status: 'failed', publishable: false,
  validation: { valid: false, issues: [
    { code: 'OVERLAP', message: '同班两场重叠', severity: 'error' },
    { code: 'COVERAGE', message: '考场 <A> 缺少固定监考', severity: 'error' },
  ] },
};

const displays = {
  React: source => renderToStaticMarkup(createElement(EngineNotes, { review: readDraftReview(source) })),
  旧版: source => {
    const { app, elements } = legacyApp();
    app.handlers.onSchedulerComplete({ result: source });
    return elements.schedulerResultBody.innerHTML;
  },
};

for (const [name, render] of Object.entries(displays)) {
  test(name + ' 校验报告只说明生成时所选范围，不单独授权发布', () => {
    const html = render({ ...passed, violations: ['巡考提醒'] });
    assert.match(html, /独立校验通过/);
    assert.match(html, /生成当时选定的课程/);
    assert.match(html, /局部草稿不能发布/);
    assert.match(html, /再次校验/);
    assert.match(html, /巡考提醒/);
    assert.doesNotMatch(html, /<button|无冲突|自动修复/);
  });

  test(name + ' 引擎自报成功也展示全部独立错误，文本转义', () => {
    const html = render({ ...failed, success: true, violations: ['<b>普通提示</b>'] });
    assert.match(html, /独立校验未通过/);
    assert.match(html, /同班两场重叠/);
    assert.match(html, /考场 &lt;A&gt; 缺少固定监考/);
    assert.match(html, /OVERLAP/);
    assert.match(html, /COVERAGE/);
    assert.match(html, /引擎提示/);
    assert.match(html, /&lt;b&gt;普通提示/);
    assert.doesNotMatch(html, /独立校验通过|<A>|<b>普通提示/);
  });

  test(name + ' 逐项保留错误对象和实测值，只去掉兼容字段里的副本', () => {
    const issues = [6, 7].map(room => ({
      code: 'HC-16', severity: 'error', message: '固定监考人数不足',
      objects: { course_id: 19, class_id: 3, classroom_id: room, teacher_id: 15, time_slot_id: 45 },
      actual: 0, required: 2,
    }));
    const html = render({
      validation_status: 'failed',
      validation: { valid: false, issues },
      snapshot: { violations: ['固定监考人数不足', ' 固定监考人数不足 ', '还需检查教室'] },
    });
    assert.equal(html.split('固定监考人数不足').length - 1, 2);
    for (const text of ['课程 #19', '班级 #3', '考场 #6', '考场 #7', '教师 #15', '时段 #45', '还需检查教室']) {
      assert.ok(html.includes(text), text);
    }
    assert.match(html, /实际值 <strong>0<\/strong>/);
    assert.match(html, /要求 <strong>2<\/strong>/);
    assert.match(html, /引擎提示（1 条）/);
  });

  test(name + ' 限制可见对象，转义数组和要求中的文本并显示空值', () => {
    const issue = {
      code: 'HC-14', severity: 'error', message: '同一学生重复安排',
      objects: {
        student_id: 987654, student_ids: [123456], student_name: '学生姓名示例', student_no: 'S-8123',
        entity: '学生', id: 456789, exam_ids: [11, 14], day: '2026-06-01', slot_code: 'T1',
      },
      actual: ['<i>A</i>', null, 0], required: '<b>一场</b>',
    };
    const html = render({
      validation_status: 'failed', validation: { valid: false, issues: [issue] },
      violations: [issue.message],
    });
    assert.match(html, /考试 #11、#14 · 2026-06-01 · T1/);
    assert.match(html, /&lt;i&gt;A&lt;\/i&gt;、无、0/);
    assert.match(html, /&lt;b&gt;一场&lt;\/b&gt;/);
    assert.doesNotMatch(html, /987654|123456|学生姓名示例|S-8123|456789|<i>|<b>|引擎提示（/);
  });

  test(name + ' 旧快照、缺失报告或状态矛盾均不得显示通过', () => {
    for (const data of [
      { success: true, violations: [] },
      { ...passed, validation: null, snapshot: { validation: passed.validation } },
      { ...passed, validation_status: 'unverified' },
      { ...passed, validation: failed.validation },
    ]) {
      const html = render(data);
      assert.match(html, /未校验/);
      assert.doesNotMatch(html, /独立校验通过/);
    }
  });
}

test('旧版按实际所选范围提交，直接显示任务返回的校验结果', async () => {
  const { app, elements } = legacyApp();
  const page = readFileSync(new URL('../../app/static/index.html', import.meta.url), 'utf8');
  const selector = page.match(/id="schedulerStrategy">([\s\S]*?)<\/select>/)[1];
  const strategies = [...selector.matchAll(/option value="([^"]+)"/g)].map(match => match[1]);
  assert.deepEqual(strategies, ['full', 'public_only', 'major_only']);
  elements.schedulerStrategy = { value: strategies[2] };
  elements.schedulerPeriodSelect = { value: '3' };
  app.scheduler.periods = [{ id: 3, start_date: '2026-06-01', weeks: 2 }];
  app.scheduler.courses = [{ id: 13 }];
  app.scheduler.selectedCourses.add('13');
  let request;
  app.api.post = async (url, body) => {
    request = { url, body };
    return { data: { job_id: 'example', status: 'completed_with_violations', progress: 100, result: failed } };
  };
  await app.handlers.startScheduler();
  assert.equal(request.url, '/scheduler/run');
  assert.equal(request.body.strategy, 'major_only');
  assert.equal(request.body.period_id, 3);
  assert.equal(request.body.exam_weeks, 2);
  assert.equal(request.body.exam_start_date, '2026-06-01');
  assert.deepEqual([...request.body.course_ids], [13]);
  assert.match(elements.schedulerResultBody.innerHTML, /同班两场重叠/);
  elements.schedulerStrategy.value = 'full';
  await app.handlers.startScheduler();
  assert.equal(request.body.course_ids, null);
  app.scheduler.courses.push({ id: 14 });
  await app.handlers.startScheduler();
  assert.deepEqual([...request.body.course_ids], [13]);
});

test('旧版排考刷新后恢复最近任务并显示真实进度，取消后的晚到请求不得覆盖终态', async () => {
  const timers = new Map();
  const { app, elements } = legacyApp({
    setTimeout(callback, delay) { timers.set(callback, delay); return callback; },
    clearTimeout(callback) { timers.delete(callback); },
  });
  app.currentPage = 'scheduler';
  const base = { job_id: 'job-task', status: 'running', period_id: 19, stage: '排考中', progress: 12 };
  const reads = [];
  let finish;
  app.api.get = async path => {
    reads.push(path);
    if (reads.length === 1) return { data: base };
    if (reads.length === 2) throw new Error('无网络');
    if (reads.length === 3) return { data: { ...base, progress: 49, stage: '分配固定监考' } };
    return new Promise(resolve => { finish = resolve; });
  };
  const tick = async delay => {
    const [callback] = timers.keys();
    assert.equal(timers.size, 1);
    assert.equal(timers.get(callback), delay);
    return callback();
  };
  await app.scheduler.read();
  assert.equal(reads[0], '/scheduler/latest');
  assert.match(elements.schedulerTaskTitle.textContent, /批次 #19/);
  assert.equal(elements.progressPercent.textContent, '12%');
  assert.equal(elements.btnStartScheduler.disabled, true);
  await tick(1500);
  assert.match(elements.schedulerTaskWarning.textContent, /中断/);
  assert.equal(elements.btnStartScheduler.disabled, true);
  await tick(5000);
  assert.equal(elements.progressPercent.textContent, '49%');
  assert.match(elements.progressLabel.textContent, /分配固定监考/);
  assert.equal(elements.btnStopScheduler.hidden, false);
  const pending = tick(1500);
  app.api.post = async path => {
    assert.equal(path, '/scheduler/cancel/job-task');
    return { data: { ...base, status: 'cancelled', stage: '已取消' } };
  };
  await app.handlers.stopScheduler();
  finish({ data: base });
  await pending;
  assert.equal(timers.size, 0);
  assert.ok(reads.slice(1).every(path => path === '/scheduler/status/job-task'));
  assert.match(elements.progressLabel.textContent, /任务已取消/);
  assert.equal(elements.btnStopScheduler.hidden, true);
  assert.equal(elements.btnStartScheduler.disabled, false);
});

test('旧版排考重复点击只提交一次，丢失响应重用原编号，超时后可重新提交', async () => {
  const { app, elements } = legacyApp();
  elements.schedulerStrategy = { value: 'full' };
  elements.schedulerPeriodSelect = { value: '3' };
  app.scheduler.periods = [{ id: 3, start_date: '2026-06-01', weeks: 2 }];
  app.scheduler.courses = [{ id: 55 }];
  app.scheduler.selectedCourses.add('55');
  const requests = [];
  app.api.get = async () => ({ data: null });
  app.api.post = async (url, body) => {
    requests.push(body);
    if (requests.length === 1) throw new Error('响应丢失');
    return { data: { job_id: 'job', status: 'timed_out', progress: 24, stage: '任务超时' } };
  };
  await Promise.all([app.handlers.startScheduler(), app.handlers.startScheduler()]);
  assert.equal(requests.length, 1);
  assert.equal(elements.btnRetryScheduler.hidden, false);
  assert.equal(elements.btnStartScheduler.disabled, true);
  elements.schedulerStrategy.value = 'major_only';
  await app.scheduler.retry();
  assert.match(elements.progressLabel.textContent, /排考超时/);
  assert.equal(elements.btnStartScheduler.disabled, false);
  assert.equal(requests[1].strategy, 'full');
  assert.ok(requests[0].request_key);
  assert.equal(requests[0].request_key, requests[1].request_key);
  await app.handlers.startScheduler();
  assert.notEqual(requests[1].request_key, requests[2].request_key);
});

test('旧版切换报告时忽略较晚返回的上一个版本', async () => {
  const { app, elements } = legacyApp();
  const select = elements.resultVersionSelect = { value: '5' };
  let finish;
  app.api.get = url => url === '/scheduler/versions/5'
    ? new Promise(resolve => { finish = resolve; })
    : Promise.resolve({ data: { ...failed, snapshot: { violations: ['版本六提示'] } } });
  const first = app.handlers.switchVersion();
  select.value = '6';
  await app.handlers.switchVersion();
  finish({ data: passed });
  await first;
  assert.match(elements.resultValidationReport.innerHTML, /版本六提示/);
  assert.match(elements.resultValidationReport.innerHTML, /独立校验未通过/);
});

test('React 全量选择使用空范围，局部与限类选择保留所选编号', () => {
  const courses = [{ id: 2 }, { id: 8 }];
  assert.equal(courseScope(courses, [8, 2], true), null);
  assert.deepEqual(courseScope(courses, [2], true), [2]);
  assert.deepEqual(courseScope(courses, [8, 2], false), [8, 2]);
});

test('React 变更需使用明确的旧修订号及有效理由，0 也是有效修订号', () => {
  assert.equal(changeRequest(0, '  首次发布  ').expected_revision, 0);
  assert.equal(changeRequest(11, '  首次发布  ').reason, '首次发布');
  for (const rev of [undefined, NaN, 0.1, -3, '2']) assert.equal(changeRequest(rev, '操作'), null);
  for (const reason of ['   ', '', '理'.repeat(256)]) assert.equal(changeRequest(1, reason), null);
  assert.equal(changeRequest(1, '理'.repeat(255)).reason.length, 255);
});

const ready = {
  ...passed, id: 12, period_id: 3, kind: 'full', active: false, revision: 10,
  status: 'draft', publishable: true, rollbackable: false,
};
const archive = { ...ready, status: 'archived', publishable: false, rollbackable: true };

test('两端仅在管理员、托管、非当前、校验通过和允许操作同时满足时启用切换', () => {
  const { app } = legacyApp();
  app.cache.versionIndex = { revision: 10 };
  for (const role of ['admin', 'operator', 'viewer', 'exporter']) {
    app.identity = { role };
    const admin = role === 'admin';
    for (const [v, expected] of [
      [ready, 'apply'], [archive, 'rollback'], [{ ...ready, kind: 'derived' }, 'apply'],
      [{ ...ready, period_id: null }, null], [{ ...ready, active: true }, null],
      [{ ...ready, validation_status: 'failed' }, null], [{ ...ready, validation_status: 'unverified' }, null],
      [{ ...archive, revision: undefined }, null], [{ ...ready, kind: 'partial' }, null],
      [{ ...ready, block_reason: '被阻止' }, null], [{ ...archive, publishable: true }, null],
    ]) {
      assert.equal(versionAction(v, admin), admin ? expected : null);
      assert.equal(app.versions.action(v), admin ? expected : null);
    }
  }
});

test('旧版按选择的批次加载日期和模板，仅管理员可另建不重叠批次', async () => {
  const { app, elements } = legacyApp();
  const periods = [{ id: 3, start_date: '2026-06-01', weeks: 2 }];
  app.identity = { role: 'operator' };
  app.api.getList = async url => {
    if (url === '/time-slots/periods') return periods;
    assert.match(url, /^\/time-slots\/\?period_id=[34]$/);
    return [{ exam_date: null }, { exam_date: '2026-06-02' }];
  };
  await app.handlers.loadPeriods();
  assert.equal(elements.schedulerPeriodSelect.value, '3');
  assert.match(elements.periodSummary.textContent, /1 个考试时段，1 个模板/);
  assert.equal(elements.schedulerPeriodSelect.options.some(o => o.value === '0'), false);
  elements.periodStart = { value: '2026-06-15' };
  elements.periodWeeks = { value: '1' };
  let sent = false;
  app.api.post = async (url, body) => {
    sent = true;
    assert.equal(url, '/time-slots/generate');
    assert.deepEqual({ ...body }, { start_date: '2026-06-15', weeks: 1, new_period: true });
    periods.push({ id: 4, ...body });
    return { data: { period_id: 4 } };
  };
  await app.handlers.generatePeriod();
  assert.equal(sent, false);
  app.identity.role = 'admin';
  await app.handlers.generatePeriod();
  assert.equal(sent, true);
  assert.equal(elements.schedulerPeriodSelect.value, '4');
});

for (const [action, version] of [['apply', ready], ['rollback', archive]]) {
  test('旧版 ' + action + ' 绑定所见修订号、理由和二次确认，成功或冲突均刷新且不重试', async () => {
    const { app, elements } = legacyApp();
    app.identity = { role: 'admin' };
    app.cache.versionIndex = { revision: 10, active_version_id: 9 };
    elements.resultVersionSelect = { value: '12' };
    app.api.get = async () => ({ data: { ...version, operator: '<b>管理员</b>', reason: '<script>' } });
    let confirm;
    app.utils.showModal = (_title, html, callback) => {
      assert.match(html, /批次 #3 的版本 #12/);
      assert.match(html, /依据修订 10/);
      confirm = callback;
    };
    let calls = 0;
    app.api.post = async (path, body) => {
      calls++;
      assert.equal(path, '/scheduler/' + action + '/12');
      assert.deepEqual({ ...body }, { expected_revision: 10, reason: '核对完成' });
      if (action === 'rollback') throw Object.assign(new Error('冲突'), { status: 409 });
      return { data: { version_id: 12, revision: 11 } };
    };
    let refreshed = 0;
    app.pages.results = app.pages.dashboard = async () => { refreshed++; };
    await app.handlers.switchVersion();
    const report = elements.resultValidationReport;
    assert.match(report.innerHTML, /&lt;b&gt;管理员&lt;\/b&gt;/);
    assert.doesNotMatch(report.innerHTML, /<script>|<b>管理员/);
    report.lastChild.onclick();
    elements.officialReason = { value: ' ' };
    elements.officialConfirm = { checked: true };
    assert.equal(await confirm(), false);
    elements.officialReason.value = '  核对完成  ';
    elements.officialConfirm.checked = false;
    assert.equal(await confirm(), false);
    assert.equal(calls, 0);
    elements.officialConfirm.checked = true;
    await confirm();
    assert.equal(calls, 1);
    assert.equal(refreshed, 2);
    assert.equal(app.cache.versionIndex, null);
    assert.equal(app.versions.action(version), null);
  });
}

const managed = {
  ...ready, active: true, publishable: false, status: 'published', adjustable: true, undoable: true,
  snapshot: { format: 4, exams: [
    { exam_id: 92, time_slot_id: 37, is_locked: false, course_name: '数学', classrooms: [{ classroom_id: 8 }],
      teachers: [{ teacher_id: 43, role: 'patrol' }], student_name: '不应进入视图' },
    { exam_id: 94, time_slot_id: 39, is_locked: false, classrooms: [], teachers: [{ teacher_id: 46, role: 'fixed' }] },
    { exam_id: 95, time_slot_id: 40, is_locked: true, classrooms: [], teachers: [] },
  ] },
};

test('React 实际组件按角色、当前修订和托管状态展示操作，旧快照仅供查看', () => {
  const client = new QueryClient({ defaultOptions: { queries: { enabled: false, retry: false } } });
  const render = (component, props) => renderToStaticMarkup(createElement(QueryClientProvider, { client },
    createElement(SessionGate, null, createElement(component, props))));
  const panel = (version, revision = 10) => render(VersionActions, {
    version, currentRevision: revision, officialId: version.active ? 12 : 6, exams: managed.snapshot.exams,
  });
  for (const role of ['viewer', 'operator', 'exporter', 'admin']) {
    client.setQueryData(['session'], { name: '测试员', role });
    const admin = role === 'admin';
    assert.equal(panel(ready).includes('发布此版本'), admin);
    assert.equal(panel(archive).includes('回滚此版本'), admin);
    assert.equal(panel(managed).includes('撤销最近调整'), admin);
    assert.equal(panel(managed).includes('转交监考'), admin);
    assert.doesNotMatch(panel(ready, 11), /发布此版本/);
    assert.doesNotMatch(panel({ ...managed, adjustable: false, undoable: false }), /锁定或解锁场次|撤销最近调整/);
    assert.doesNotMatch(panel({ ...archive, period_id: null }), /回滚此版本/);
    const picker = periods => render(PeriodPicker, { selection: { periods, creating: true } });
    assert.equal(picker([]).includes('生成首个批次'), admin || role === 'operator');
    assert.equal(picker([{ id: 1 }]).includes('另建考试批次'), admin);
  }
  client.clear();
});

test('两端仅允许操作受管的当前版本，检查服务端可调整、可撤销标志及所见修订号', () => {
  const { app } = legacyApp();
  app.cache.versionIndex = { revision: managed.revision, active_version_id: managed.id };
  for (const role of ['admin', 'exporter', 'operator', 'viewer']) {
    app.identity = { role };
    for (const [patch, allowed] of [
      [{}, true], [{ period_id: null }, false], [{ revision: 11 }, false], [{ active: false }, false],
      [{ validation_status: 'unverified' }, false], [{ adjustable: false, undoable: false }, false],
      [{ id: 7 }, false], [{ status: 'archived' }, false],
    ]) {
      const version = { ...managed, ...patch };
      const expected = allowed && role === 'admin';
      assert.equal(mayEdit(version, role === 'admin', 10, managed.id), expected);
      assert.equal(Boolean(app.versions.canAdjust(version)), expected);
      assert.equal(Boolean(app.versions.canAdjust(version, true)), expected);
    }
  }
});

test('React 调整从托管快照选取场次，保留巡考角色和完整的调整参数', () => {
  const rows = readManagedExams(managed.snapshot.exams);
  assert.equal(rows[0].student_name, undefined);
  const change = (choice, version = managed) => adjustment(version, rows, { examId: 92, ...choice }, '  经办人复核  ');
  for (const [choice, path, args] of [
    [{ action: 'lock' }, '/adjustments/set-lock', { exam_id: 92, is_locked: true }],
    [{ action: 'lock', examId: 95 }, '/adjustments/set-lock', { exam_id: 95, is_locked: false }],
    [{ action: 'move', targetId: 50 }, '/adjustments/move-exam-time', { exam_id: 92, new_time_slot_id: 50 }],
    [{ action: 'room', sourceId: 8, targetId: 9 }, '/adjustments/change-classroom',
      { exam_id: 92, old_classroom_id: 8, new_classroom_id: 9 }],
    [{ action: 'patrol' }, '/adjustments/redo-patrol', { time_slot_id: 37 }],
    [{ action: 'swap', sourceId: 43, otherExamId: 94, targetId: 46 }, '/transfer/swap',
      { exam_a_id: 92, teacher_a_id: 43, exam_b_id: 94, teacher_b_id: 46 }],
    [{ action: 'transfer', sourceId: 43, targetId: 52 }, '/transfer/transfer',
      { exam_id: 92, from_teacher_id: 43, to_teacher_id: 52, role: 'patrol' }],
    [{ action: 'batch', sourceId: 43, targetId: 52 }, '/transfer/batch',
      { from_teacher_id: 43, to_teacher_id: 52 }],
    [{ action: 'undo' }, '/adjustments/undo-last', { operation_id: 12 }],
  ]) {
    const result = change(choice);
    assert.equal(result.path, path);
    assert.deepEqual({ ...result.body }, { expected_revision: 10, reason: '经办人复核', ...args });
  }
  assert.equal(change({ action: 'undo' }, { ...managed, undoable: false }), null);
  assert.equal(change({ action: 'lock' }, { ...managed, adjustable: false }), null);
  assert.equal(change({ action: 'move', examId: 95, targetId: 56 }), null);
  assert.equal(change({ action: 'transfer', sourceId: 41, targetId: 52 }), null);
});

test('两端按场次核对父版本差异，只显示排考资源编号', () => {
  const before = { time_slot_id: 4, rooms: [9], is_locked: false, teachers: [[18, 'fixed', 9]] };
  const after = { ...before, time_slot_id: 6, teachers: [[20, 'patrol', null]], student_name: '不应显示' };
  const changes = [{ exam_id: 42, before, after }, { exam_id: '<script>', before, after }];
  const { app } = legacyApp();
  const html = app.versions.metadata({ ...managed, snapshot: { format: 4, changes } });
  for (const report of [html, mod.exports.changeSummary(changes).join(' ')]) {
    assert.match(report, /考试 #42/);
    assert.match(report, /时段 #4/);
    assert.match(report, /#6/);
    assert.match(report, /#20 巡考/);
    assert.doesNotMatch(report, /不应显示|<script>/);
  }
});

test('旧版撤销只提交当前调整编号，锁定使用场次编号，确认窗口转义明细', async () => {
  for (const undo of [true, false]) {
    const { app, elements } = legacyApp();
    app.identity = { role: 'admin' };
    app.cache.versionIndex = { revision: 10, active_version_id: managed.id };
    elements.resultVersionSelect = { value: String(managed.id) };
    elements.officialReason = { value: '  恢复  ' };
    elements.officialConfirm = { checked: true };
    const path = undo ? '/adjustments/undo-last' : '/adjustments/set-lock';
    const body = undo ? { operation_id: 12 } : { exam_id: 92, is_locked: true };
    let confirm;
    app.utils.showModal = (_title, html, callback) => {
      assert.match(html, /&lt;b&gt;示例&lt;\/b&gt;/);
      confirm = callback;
    };
    app.versions.confirm(managed, { path, body, summary: '<b>示例</b>', title: '核对' });
    let request;
    app.api.post = async (url, args) => {
      request = { url, args };
      return { data: { revision: 11, version_id: 21 } };
    };
    app.versions.refresh = async () => {};
    await confirm();
    assert.equal(request.url, path);
    assert.deepEqual({ ...request.args }, { expected_revision: 10, reason: '恢复', ...body });
  }
});
