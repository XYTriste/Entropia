// 原生 JS 页直接运行在隔离环境中。模拟分页接口，不访问业务服务。
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { runInNewContext } from 'node:vm';

const source = readFileSync(new URL('../../app/static/js/app.js', import.meta.url), 'utf8');
const page = (items, total = items.length) => ({ data: { items, total } });

function setup(reply, role = 'admin') {
  const calls = [], errors = [], dialogs = [], rows = [];
  const nodes = {};
  const el = id => nodes[id] ??= {
    style: {}, value: '', classList: { add() {}, remove() {} },
    add(option) { if (!this.value) this.value = option.value; },
    querySelector: el,
  };
  const app = runInNewContext(source + '\nApp', {
    AbortController, URLSearchParams, history: {},
    Option: class { constructor(text, value) { Object.assign(this, { text, value }); } },
    document: {
      addEventListener() {}, getElementById: el,
      querySelectorAll: selector => selector.includes('.row-checkbox') ? rows : [],
    },
  });
  app.identity = { role };
  app.currentPage = 'baseData';
  app.utils.escapeHtml = s => typeof s === 'string'
    ? s.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;') : s;
  app.utils.showToast = (message, type) => { if (type !== 'success') errors.push(message); };
  app.utils.showModal = (title, html, ok) => dialogs.push({ title, html, ok });
  app.api.request = async (url, options = {}) => {
    const { pathname, searchParams } = new URL(url, 'http://localhost');
    const call = { path: pathname, query: Object.fromEntries(searchParams), ...options };
    calls.push(call);
    return reply(call);
  };
  const tab = async type => {
    app.currentBaseDataType = type;
    await app.pages.baseData();
  };
  const form = values => {
    for (const [key, value] of Object.entries(values)) el('form_' + key).value = String(value);
  };
  return { app, tab, el, errors, calls, dialogs, rows, form };
}

for (const type of ['teachers', 'classrooms', 'students', 'classes', 'courses', 'majors', 'timeSlots']) {
  test('旧版 ' + type + ' 仅请求指定页及筛选条件，总数使用接口统计', async () => {
    const isSlot = type === 'timeSlots';
    const { app, tab, calls, el, errors } = setup(({ path }) => path.endsWith('/periods')
      ? page([{ id: 7, start_date: '2027-06-07', weeks: 2 }])
      : page([{ id: 110, name: '展示第 110 条', slot_code: 'T1' }], 856));
    Object.assign(app.pagination[type], { page: 6, pageSize: 20, search: '测&试 +' });
    await tab(type);
    assert.deepEqual(errors, []);
    assert.equal(calls.length, isSlot ? 2 : 1);
    const query = { skip: '100', limit: '20', search: '测&试 +' };
    if (type === 'classes') query.include_major = 'true';
    if (isSlot) query.period_id = '7';
    assert.deepEqual(calls.at(-1).query, query);
    assert.equal(calls.at(-1).path, isSlot ? '/api/time-slots/' : '/api/' + type + '/');
    assert.match(el('baseDataPaginationInfo').textContent, /101-120.*856/);
    assert.equal(el('baseDataSearch').value, '测&试 +');
    assert.match(el('tbody').innerHTML, isSlot ? /T1/ : /展示第 110 条/);
    assert.equal(el('tbody').innerHTML.includes('row-checkbox'), !isSlot);
    if (isSlot) el('slotPeriodSelect').value = '8';
    await app.handlers.goToBaseDataPage(2);
    assert.equal(calls.length, isSlot ? 3 : 2);
    assert.equal(calls.at(-1).query.skip, '20');
    if (isSlot) assert.equal(calls.at(-1).query.period_id, '8');
  });
}

test('旧版翻页、筛选及离页时，过期结果和错误不再覆盖最新结果', async () => {
  const waiting = [];
  const { app, tab, calls, errors, el } = setup(() => new Promise((resolve, reject) => waiting.push({ resolve, reject })));
  const initial = tab('students');
  const next = app.handlers.goToBaseDataPage(2);
  el('baseDataSearch').value = '  新生  ';
  const filtered = app.handlers.searchBaseData();
  waiting[2].resolve(page([{ id: 5, name: '新生' }]));
  await filtered;
  waiting[1].reject(new Error('过期错误'));
  waiting[0].resolve(page([{ id: 9, name: '旧生' }], 101));
  await Promise.all([initial, next]);
  assert.equal(calls[0].signal.aborted, true);
  assert.equal(calls[1].signal.aborted, true);
  assert.deepEqual(calls[2].query, { search: '新生', skip: '0', limit: '20' });
  assert.match(el('tbody').innerHTML, /新生/);
  assert.doesNotMatch(el('tbody').innerHTML, /旧生/);
  const pending = app.handlers.goToBaseDataPage(1);
  app.nav.to('other');
  waiting[3].reject(new Error('离页后出错'));
  await pending;
  assert.deepEqual(errors, []);
});

test('旧版勾选跨页保留并显示范围，筛选重置，过期确认不能操作其他类型', async () => {
  const { app, tab, el, rows, dialogs, calls } = setup(({ query }) =>
    page([{ id: +query.skip + 1 }, { id: +query.skip + 2 }], 45));
  await tab('majors');
  rows.push({ value: '1' }, { value: '2' });
  app.handlers.toggleSelectAllRows(true);
  assert.equal(el('selectAllCheckbox').checked, true);
  await app.handlers.goToBaseDataPage(2);
  assert.equal(el('selectAllCheckbox').checked, false);
  app.handlers.handleRowSelect({ checked: true, value: '21' });
  assert.equal(el('selectAllCheckbox').indeterminate, true);
  app.handlers.batchDelete();
  assert.match(dialogs[0].html, /本页 1 条，其他页 2 条/);
  el('baseDataPageSize').value = '10';
  await app.handlers.changePageSize();
  assert.equal(app.selectedIds.length, 0);
  assert.equal(calls.at(-1).query.limit, '10');
  await tab('teachers');
  await dialogs[0].ok();
  assert.equal(calls.some(c => c.method === 'POST'), false);
});

test('旧版删除末页最后一条时请求新末页，读者不能勾选和编辑', async () => {
  const { app, tab, el, calls } = setup(({ query }) =>
    page(query.skip === '40' ? [] : [{ id: 26, name: '末页' }], 40), 'viewer');
  app.pagination.teachers.page = 3;
  await tab('teachers');
  assert.deepEqual(calls.map(c => c.query.skip), ['40', '20']);
  assert.match(el('tbody').innerHTML, /末页/);
  assert.doesNotMatch(el('tbody').innerHTML, /row-checkbox|deleteItem|editItem/);
});

test('旧版编辑学生只取当前页，新增按班名和年级查唯一编号，再提交关联', async () => {
  const student = { id: 222, name: '甲"乙', class_name: 'C1', class_id: 501, grade: 3, student_no: '000222' };
  const { app, tab, dialogs, form, calls, errors } = setup(({ path }) =>
    path === '/api/classes/' ? page([{ id: 991, name: 'C2', grade: 3 }]) : page([student]));
  app.cache.students = [{ ...student, name: '缓存' }];
  await tab('students');
  await app.handlers.editItem('students', student.id);
  assert.match(dialogs[0].html, /甲&quot;乙/);
  form(student);
  await dialogs[0].ok();
  assert.equal(calls[1].method, 'PUT');
  assert.equal(calls[1].body.class_id, 501);
  assert.equal('class_name' in calls[1].body, false);
  await app.handlers.openAddModal();
  form({ ...student, class_name: 'C2', student_no: '000223' });
  await dialogs[1].ok();
  assert.deepEqual(calls.find(c => c.path === '/api/classes/').query,
    { exact_name: 'C2', grade: '3', limit: '1' });
  assert.equal(calls.find(c => c.method === 'POST').body.class_id, 991);
  assert.deepEqual(errors, []);
});

test('旧版课程表单按需核对跨页占用和 AB 连排，排除本课程并保留关联', async () => {
  const slot = { day_name: '周一', day_of_week: 1, start_time: '08:30', end_time: '10:10' };
  const slots = [1, 2, 3].map(n => ({ ...slot, id: n, slot_code: 'T' + n, is_continuous: n === 1 }));
  const course = { id: 33, name: '英语', course_type: 'public', dept_assigned_time_slot_id: 3,
    dept_assigned_date: 1, needs_ab: false, is_active: true, linked_classes: [{ class_id: 6 }] };
  const other = { ...course, id: 91, name: '<外页>', dept_assigned_time_slot_id: 1, needs_ab: true };
  const { app, tab, dialogs, form, calls, errors } = setup(({ path }) => {
    if (path.includes('time-slots')) return page(slots);
    if (path.endsWith('assigned-slots')) return page([course, other]);
    return page([course], 101);
  });
  await tab('courses');
  assert.equal(calls.length, 2);
  assert.deepEqual(calls[1].query, { templates_only: 'true', limit: '20' });
  await app.handlers.editItem('courses', 33);
  assert.match(dialogs[0].html, /value="2" disabled[^>]*>[^<]*&lt;外页&gt;/);
  assert.match(dialogs[0].html, /value="3"\s+selected/);
  form({ ...course, dept_assigned_time_slot_id: 2 });
  assert.equal(await dialogs[0].ok(), false);
  assert.match(errors[0], /占用/);
  assert.equal(calls.some(c => c.method === 'PUT'), false);
  form(course);
  await dialogs[0].ok();
  assert.equal(calls.find(c => c.method === 'PUT').body.dept_assigned_time_slot_id, 3);
  assert.equal('class_ids' in calls.find(c => c.method === 'PUT').body, false);
});

test('旧版仪表盘使用服务端总数，不再将默认首屏当作全校学生', async () => {
  const { app, el, calls } = setup(() => page([{ id: 1 }], 1852));
  app.pages.loadRecentActivity = async () => {};
  await app.pages.dashboard();
  assert.equal(el('statStudents').textContent, 1852);
  assert.equal(calls.find(c => c.path === '/api/students/').query.limit, '1');
  assert.equal(app.cache.students, null);
});
