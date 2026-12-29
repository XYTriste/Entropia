// 离线回归。使用真实 Axios 实例的测试适配器，所有文件保留在内存中。
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { File } from 'node:buffer';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';
import { runInNewContext } from 'node:vm';
import { buildSync } from 'esbuild';
import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';

const { outputFiles } = buildSync({
  stdin: {
    contents: `
      export * from './api/importExport';
      export { listedCourses } from './api/results';
      export { createCourse, updateCourse } from './api/courses';
      export { getTimeSlots, getTemplates } from './api/timeSlots';
      export { getBasePage, pageKey } from './api/basePage';
      export { courseRequest } from './components/courseForm';
      export { default as CourseFields } from './components/CourseFields';
      export { getAuditLogs } from './api/auditLogs';
      export { default as api } from './api/client';
      export { default as Report } from './components/ImportReviewPanel';
      export { default as ExportModal } from './components/ExportModal';
    `,
    resolveDir: fileURLToPath(new URL('.', import.meta.url)),
  },
  tsconfig: fileURLToPath(new URL('../tsconfig.app.json', import.meta.url)),
  define: { 'import.meta.env.VITE_API_BASE_URL': '""' },
  platform: 'node', format: 'cjs', packages: 'external', jsx: 'automatic', bundle: true, write: false,
});

function setup(reply) {
  const requests = [];
  const downloads = [];
  const content = new Map();
  const module = { exports: {} };
  runInNewContext(outputFiles[0].text, {
    module, require: createRequire(import.meta.url), Blob, FormData,
    URL: {
      createObjectURL(blob) {
        const key = 'blob:local-' + content.size;
        content.set(key, blob);
        return key;
      },
      revokeObjectURL(key) { content.delete(key); },
    },
    setTimeout(callback) { callback(); },
    document: {
      body: { appendChild() {} },
      createElement() {
        return {
          remove() {},
          click() { downloads.push({ name: this.download, blob: content.get(this.href) }); },
        };
      },
    },
  });
  module.exports.api.defaults.adapter = async config => {
    requests.push(config);
    return { data: await reply(config), status: 200, headers: {}, config };
  };
  return { ...module.exports, requests, downloads };
}

const preview = {
  success: true, dry_run: true, committed: false, overall_summary: '预检完成',
  total_count: 1, success_count: 0, valid_count: 1, error_count: 0,
  errors: [], warnings: ['请核对同名教师'], issues: [],
  sheets: [{ sheet_name: '教师', success: true, total_count: 1, valid_count: 1, success_count: 0,
    error_count: 0, warnings: ['请核对同名教师'], errors: [] }],
};
const committed = { ...preview, dry_run: false, committed: true, success_count: 1, overall_summary: '已入库' };
const input = () => new File(['fixture'], '示例.xlsx');

for (const [entity, path] of [
  ['teachers', '/import-export/import-excel/teachers'],
  ['all-in-one', '/import-export/import-excel-all'],
]) {
  test(entity + ' 先预检同一份文件，切换类型、同名替换均不能沿用确认', async () => {
    const io = setup(config => ({ code: 0, data: config.params.dry_run ? preview : committed }));
    const file = input();
    const report = await io.previewImport({ entity, file });
    const review = { entity, file, report };
    assert.equal(report.success_count, 0);
    assert.equal(io.canConfirmImport(review, entity, file), true);
    assert.throws(() => io.commitImport(review, entity, input()), /尚未通过预检/);
    assert.throws(() => io.commitImport(review, 'students', file), /尚未通过预检/);
    assert.equal(io.requests.length, 1);
    const result = await io.commitImport(review, entity, file);
    assert.equal(result.committed, true);
    assert.equal(io.canConfirmImport({ entity, file, report: result }, entity, file), false);
    assert.deepEqual(io.requests.map(config => config.params.dry_run), [true, false]);
    for (const config of io.requests) {
      assert.equal(config.method, 'post');
      assert.equal(config.url, path);
      assert.equal(config.data.get('file').name, file.name);
    }
  });
}

test('全部关联已存在时只展示跳过警告，不再提交空批次', () => {
  const io = setup();
  const file = input();
  const entity = 'course-classes';
  const report = { ...preview, valid_count: 0, warnings: ['关联重复，已跳过'],
    sheets: [{ ...preview.sheets[0], sheet_name: '课程班级关联', valid_count: 0, warnings: [] }] };
  assert.equal(io.canConfirmImport({ entity, file, report }, entity, file), false);
  assert.throws(() => io.commitImport({ entity, file, report }, entity, file), /尚未通过预检/);
  assert.equal(io.requests.length, 0);
});

test('错误报告保留工作表、行号、列名、单元格与说明，警告去重且转义', () => {
  const io = setup();
  const text = '第 2 行 <b>重复</b>';
  const report = {
    ...preview, success: false, error_count: 1, errors: [text],
    issues: [{ sheet_name: '教师列表', entity: 'teachers', row: 2, column: '监考场次', cell: 'C2', message: text }],
  };
  const output = renderToStaticMarkup(createElement(io.Report, { report }));
  assert.match(output, /预检未通过，尚未写入/);
  assert.match(output, /教师列表.*>2<.*监考场次.*C2.*&lt;b&gt;重复&lt;\/b&gt;/);
  assert.equal(output.split('请核对同名教师').length - 1, 1);
  assert.doesNotMatch(output, /<b>|已确认导入/);
  const file = input();
  for (const fail of [report, { ...report, success: true }, { ...preview, sheets: [{ success: false }] }]) {
    assert.equal(io.canConfirmImport({ entity: 'teachers', file, report: fail }, 'teachers', file), false);
  }
});

test('写入重验失败与 HTTP 200 不完整报告不得被误判为已提交', async () => {
  const io = setup(() => ({ code: 0, data: { ...preview, dry_run: false, success: false, error_count: 1 } }));
  const file = input();
  await assert.rejects(io.previewImport({ entity: 'teachers', file }), /不完整/);
  const report = await io.commitImport({ entity: 'teachers', file, report: preview }, 'teachers', file);
  const html = renderToStaticMarkup(createElement(io.Report, { report }));
  assert.match(html, /导入未完成/);
  assert.doesNotMatch(html, /已确认导入/);
});

for (const format of ['excel', 'teacher-stats', 'json', 'sql']) {
  test(format + ' 同时支持现行考表和指定版本，草稿下载有标记', async () => {
    const io = setup(config => format === 'json'
      ? { code: 0, data: { version_id: config.params?.version_id ?? 8, exams: [{ id: 9 }] } }
      : new Blob(['data']));
    await io.exportSchedule(format, null);
    await io.exportSchedule(format, 15, 'draft');
    assert.deepEqual(io.requests.map(config => config.url), Array(2).fill('/import-export/export/' + format));
    assert.equal(io.requests[0].params, undefined);
    assert.equal(io.requests[1].params.version_id, 15);
    assert.match(io.downloads[0].name, /现行/);
    assert.match(io.downloads[1].name, /草稿_15_/);
    if (format === 'json') {
      assert.deepEqual(JSON.parse(await io.downloads[1].blob.text()), { version_id: 15, exams: [{ id: 9 }] });
    }
  });
}

test('版本缺失、快照损坏或版本号不匹配，禁止回退到现行表或下载错误文件', async () => {
  const io = setup(config => {
    if (config.url.endsWith('/json')) return { code: 0, data: { version_id: 7, exams: [] } };
    throw { isAxiosError: true, config, response: { status: 409, data: new Blob(['{"detail":"快照无法复核"}']) } };
  });
  await assert.rejects(io.exportSchedule('excel', -1), /无效版本/);
  await assert.rejects(io.exportSchedule('excel', 9), /快照无法复核/);
  await assert.rejects(io.exportSchedule('json', 9), /未收到完整/);
  assert.equal(io.downloads.length, 0);
  assert.equal(io.requests.length, 2);
  assert.ok(io.requests.every(config => config.params.version_id === 9));
});

test('结果页面导出弹窗默认保留当前所选草稿并提示用途', () => {
  const io = setup();
  const html = renderToStaticMarkup(createElement(io.ExportModal, {
    open: true, versionId: 19, versionStatus: 'draft', versionNo: 'DraftDemo',
  }));
  assert.match(html, /请勿作为正式考表分发/);
  assert.match(html, /版本 #19/);
  assert.match(html, /教师统计/);
});

test('历史课程汇总按编号区分同名课程，仅使用该版本内的场次', () => {
  const { listedCourses } = setup();
  const item = { course_id: 9, course_name: '数学', course_type: 'public', total_students: 8 };
  const rows = listedCourses({ matrix: {
    '2026-01-05': { T1: [item, { ...item, course_id: 10 }] },
    '2026-01-12': { T2: [item] },
  } });
  assert.equal(rows.length, 2);
  assert.equal(rows[0].student_count, 16);
  assert.equal(rows[0].exam_count, 2);
});

test('审计记录按服务端筛选和分页读取，不生成模拟记录', async () => {
  const io = setup(() => ({ code: 0, data: { total: 0, items: [] } }));
  const params = { action: 'publish', operator: '测试员', skip: 15, limit: 15 };
  const data = await io.getAuditLogs(params);
  assert.equal(io.requests[0].url, '/audit-logs/');
  assert.deepEqual({ ...io.requests[0].params }, params);
  assert.deepEqual(data.items, []);
});

test('七种资料分页只请求目标页，搜索及批次纳入缓存键，保留整组统计', async () => {
  const result = { total: 1000, items: [{ id: 41 }], stats: { full_time: 620 } };
  const io = setup(() => ({ code: 0, data: result }));
  const signal = new AbortController().signal;
  for (const tab of ['teachers', 'classrooms', 'students', 'majors', 'classes', 'courses', 'time-slots']) {
    const [prefix, kind, params] = io.pageKey(tab, 5, '  搜索词  ', 13);
    assert.equal(prefix, tab === 'time-slots' ? 'timeSlots' : tab);
    assert.equal(kind, 'page');
    const page = await io.getBasePage(tab, params, signal);
    assert.deepEqual(page, result);
    const request = io.requests.at(-1);
    assert.equal(request.url, '/' + tab + '/');
    assert.equal(request.signal, signal);
    assert.deepEqual({ ...request.params }, {
      skip: 40, limit: 10, search: '搜索词',
      ...(tab === 'time-slots' && {period_id: 13}),
      ...(tab === 'classes' && {include_major: true}),
    });
  }
  assert.equal(io.requests.length, 7);
  assert.deepEqual({ ...io.pageKey('classes', 1, '  ')[2] }, {skip: 0, limit: 10});
  assert.notDeepEqual(io.pageKey('time-slots', 1, '', 13), io.pageKey('time-slots', 1, '', 14));
});

test('课程编辑仅请求周模板，已取消的分页请求不会发往服务端', async () => {
  const io = setup(() => ({code: 0, data: {items: []}}));
  const controller = new AbortController();
  await io.getTemplates(controller.signal);
  assert.equal(io.requests[0].url, '/time-slots/');
  assert.deepEqual({ ...io.requests[0].params }, {templates_only: true});
  controller.abort();
  await assert.rejects(io.getBasePage('teachers', io.pageKey('teachers', 1, '')[2],
    controller.signal), {code: 'ERR_CANCELED'});
  assert.equal(io.requests.length, 1);
});

const classes = [
  { id: 14, grade: 2, name: '一班', student_count: 30 },
  { id: 17, grade: 3, name: '二班', student_count: 25 },
];
function courseForm(type = 'major', ids = [14]) {
  const fields = new FormData();
  fields.set('name', ' 数学 ');
  fields.set('course_type', type);
  fields.set('needs_ab', 'no');
  for (const id of ids) fields.append('class_ids', String(id));
  return fields;
}

test('专业课新增一次提交班级编号及原年级，不提交未选班、隐藏时段或空名称', async () => {
  const io = setup(() => ({ code: 0, data: { id: 5 } }));
  const fields = courseForm('major', [17]);
  fields.set('day', '4');
  fields.set('slot', '100');
  const request = io.courseRequest(fields, classes, []);
  assert.equal(request.mode, 'create');
  await io.createCourse(request.payload);
  assert.deepEqual(io.requests.map(r => [r.method, r.url]), [['post', '/courses/']]);
  assert.deepEqual(JSON.parse(io.requests[0].data), {
    name: '数学', course_type: 'major', needs_ab: false, class_ids: [{ class_id: 17, grade: 3 }],
  });
  fields.set('name', '   ');
  assert.throws(() => io.courseRequest(fields, classes, []), /课程名称/);
  assert.throws(() => io.courseRequest(courseForm('major', []), classes, []), /关联班级/);
  assert.throws(() => io.courseRequest(courseForm('major', [29]), classes, []), /已变化/);
  const single = courseForm();
  single.set('needs_ab', 'yes');
  assert.throws(() => io.courseRequest(single, classes, []), /两个班级/);
});

test('公共课使用真实周模板，校验星期、AB相邻时段、日期和批次', async () => {
  const slot = { id: 80, day_of_week: 3, slot_code: 'T1', is_continuous: true,
    start_time: '08:40', end_time: '10:10', period_id: null, exam_date: null };
  const items = [slot,
    { ...slot, id: 95, slot_code: 'T2', is_continuous: false, start_time: '10:20', end_time: '12:00' },
    { ...slot, id: 81, exam_date: '2026-09-09' },
    { ...slot, id: 82, period_id: 6 },
    { ...slot, id: 83, day_of_week: 4 },
  ];
  const io = setup(config => config.method === 'get' ? { code: 0, data: { items } } : { code: 0, data: {} });
  const slots = await io.getTimeSlots(6);
  assert.equal(io.requests[0].params.period_id, 6);
  const fields = courseForm('public', [14, 17]);
  fields.set('day', '3');
  fields.set('needs_ab', 'yes');
  for (const id of ['95', '81', '82', '83', '17']) {
    fields.set('slot', id);
    assert.throws(() => io.courseRequest(fields, classes, slots), /周模板/);
  }
  fields.set('slot', '80');
  assert.throws(() => io.courseRequest(fields, classes, [slots[0]]), /周模板/);
  assert.throws(() => io.courseRequest(fields, classes, [{ ...slots[0], isContinuous: false }, slots[1]]), /周模板/);
  const request = io.courseRequest(fields, classes, slots);
  await io.createCourse(request.payload);
  assert.deepEqual(JSON.parse(io.requests[1].data), {
    name: '数学', course_type: 'public', needs_ab: true, dept_assigned_date: 3, dept_assigned_time_slot_id: 80,
    class_ids: [{ class_id: 14, grade: 2 }, { class_id: 17, grade: 3 }],
  });
});

test('编辑公共课展示只读关联，可保留已有指定时段，保存不改关联或发解绑请求', async () => {
  const io = setup(() => ({ code: 0, data: {} }));
  const course = { id: 9, name: '数学A', course_type: 'public', needs_ab: false, dept_assigned_date: 2,
    dept_assigned_time_slot_id: 111, linked_classes: [{ class_id: 17, class_name: '二班', grade: 3 }] };
  const html = renderToStaticMarkup(createElement(io.CourseFields, {
    course, classes, slots: [], classesStatus: 'success', slotsStatus: 'success',
  }));
  assert.match(html, /保留原时段 #111/);
  assert.match(html, /二班.*只读/);
  assert.doesNotMatch(html, /name="class_ids"/);
  const fields = courseForm('public');
  fields.set('day', '2');
  fields.set('slot', 'unchanged');
  const request = io.courseRequest(fields, classes, [], course);
  assert.equal(request.mode, 'update');
  await io.updateCourse(request.id, request.payload);
  assert.deepEqual(io.requests.map(r => [r.method, r.url]), [['put', '/courses/9']]);
  assert.deepEqual(JSON.parse(io.requests[0].data), { name: '数学', course_type: 'public', needs_ab: false });
  assert.throws(() => io.courseRequest(courseForm(), classes, [], course), /无法清除/);
});
