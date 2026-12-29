// 由 tests/test_browser.py 启动，只连接该用例的临时 HTTP 服务。
import { chromium } from 'playwright-core';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import assert from 'node:assert/strict';

const [origin, frontend, [username, password], dir] = JSON.parse(readFileSync(0, 'utf8'));
assert.match(origin, /^http:\/\/127\.0\.0\.1:\d+$/);
const legacy = frontend === 'static';
const browser = await chromium.launch({
  executablePath: process.env.SCHEDULER_TEST_CHROMIUM || undefined,
  headless: true,
});
try {
  const context = await browser.newContext({
    baseURL: origin, httpCredentials: { username, password, origin },
    viewport: { width: 1440, height: 980 }, acceptDownloads: true,
  });
  await context.route('**/*', route => new URL(route.request().url()).origin === origin
    ? route.continue() : route.abort());
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('response', r => {
    const url = new URL(r.url());
    if (url.origin === origin && r.status() >= 400 && r.status() !== 401) {
      errors.push(r.status() + ' ' + url.pathname);
    }
  });
  page.setDefaultTimeout(12000);
  const button = name => page.getByRole('button', {name});
  const openPage = async (route, tab) => {
    if (legacy) await page.locator('#mainNav [data-page="' + tab + '"]').click();
    else await page.goto('/' + route);
  };
  async function post(path, control) {
    const response = page.waitForResponse(r => new URL(r.url()).pathname === '/api/' + path
      && r.request().method() === 'POST');
    const [res] = await Promise.all([response, control.click()]);
    assert.equal(res.status(), 200, path);
    return (await res.json()).data;
  }

  if (legacy) await page.goto('/static/index.html');
  await openPage('import-export', 'importExport');
  const entity = legacy ? page.locator('#importTypeSelect') : page.getByLabel('导入类型');
  const upload = legacy ? page.locator('#importFileInput') : page.getByLabel('Excel 导入文件');
  await entity.selectOption('all-in-one');
  const preview = () => post('import-export/import-excel-all', button(/预检文件/));
  await upload.setInputFiles(join(dir, 'bad.xlsx'));
  assert.equal((await preview()).committed, false);
  await page.getByText(/class_name.*C2/).first().waitFor();
  await upload.setInputFiles(join(dir, 'good.xlsx'));
  assert.equal((await preview()).valid_count, 12);
  await page.getByText(/预检通过/).first().waitFor();
  if (!legacy) await page.getByRole('checkbox', {name: /核对工作表/}).check();
  const written = await post('import-export/import-excel-all', button(/确认(整批)?导入/));
  assert.equal(written.success_count, 12);
  await page.getByText(/已导入 12 行/).first().waitFor();

  if (!legacy) {
    await page.goto('/base-data');
    await page.getByText('课程', {exact:true}).first().click();
    await button('新增').click();
    const dialog = page.getByRole('dialog', {name:'新增课程'});
    await dialog.getByLabel('课程名称').fill('验收专业课');
    await dialog.getByRole('checkbox', {name:/计算机科学与技术大一1班/}).check();
    const course = await post('courses/', dialog.getByRole('button', {name:'确定'}));
    assert.equal(course.course_type, 'major');
    await page.locator('tbody').getByText('验收专业课').first().waitFor();
  }
  await openPage('scheduler', 'scheduler');
  await page.getByLabel('起始周一').fill('2026-06-01');
  await page.getByLabel('考试周数').selectOption('2');
  const period = await post('time-slots/generate', button(/生成(首个)?批次/));
  assert.equal(period.total, 40);
  await page.getByText('高等数学A', {exact: true}).first().waitFor();
  if (legacy) {
    await page.locator('#periodSummary').filter({hasText:/40 个考试时段/}).waitFor();
    await page.locator('#schedulerCourseList .course-checkbox').first().check();
  }
  const run = legacy ? page.locator('#btnStartScheduler') : button('生成排考草稿');
  const job = await post('scheduler/run', run);
  assert.equal(job.status, 'completed');
  assert.equal(job.result.publishable, true);
  assert.equal(job.result.exams_scheduled, legacy ? 1 : 2);
  const vid = job.result.version_id;

  await openPage('results', 'results');
  const selector = legacy ? page.locator('#resultVersionSelect')
    : page.locator('select').filter({has:page.locator('option[value="' + vid + '"]')}).first();
  await selector.selectOption(String(vid));
  await button(/发布此版本/).click();
  await page.getByLabel(/发布理由/).fill('浏览器集成验收');
  await page.getByRole('checkbox', {name:/已核对批次和版本/}).check();
  const switched = await post('scheduler/apply/' + vid, legacy ? page.locator('#modalConfirmBtn') : button('确认发布'));
  assert.equal(switched.revision, 1);
  await page.getByText(/正式考表已切换至版本/).first().waitFor();

  await openPage('import-export', 'importExport');
  const picker = legacy ? page.locator('#exportVersion') : page.getByLabel('导出范围');
  await picker.selectOption(String(vid));
  const [file] = await Promise.all([page.waitForEvent('download'), button(/JSON (导出|明细)/).click()]);
  const report = JSON.parse(readFileSync(await file.path(), 'utf8'));
  assert.equal(report.version_id, vid);
  assert.equal(report.version_status, 'published');
  assert.equal(report.exams[0].time_slot.exam_date, '2026-06-01');
  assert.equal(report.teacher_workload.reduce((n,t) => n + t.fixed_count, 0), legacy ? 2 : 4);
  assert.equal(report.teacher_workload.reduce((n,t) => n + t.patrol_count, 0), 2);
  if (!legacy) {
    await page.goto('/base-data');
    await page.getByText('验收教师0').first().waitFor();
    for (const [tab, sample] of [
      ['教室', 'A101'], ['课程', '高等数学A'], ['班级', '计算机科学与技术大一1班'],
      ['学生', 'STU000001'], ['专业', '计算机科学与技术'], ['时段', 'T1'],
    ]) {
      await page.getByText(tab, {exact:true}).first().click();
      await page.locator('tbody').getByText(sample).first().waitFor();
    }
    await page.goto('/dashboard');
    await page.getByText(/已排考 2\/2 场/).first().waitFor();
    await page.goto('/audit-logs');
    await page.getByText('浏览器集成验收').first().waitFor();

    await page.goto('/results');
    await selector.selectOption(String(vid));
    for (const tab of ['总览矩阵','监考教师','教师负荷','教师天数','教室使用','流动监考','班级安排','课程详情']) {
      await page.getByRole('button', {name:tab, exact:true}).click();
      await page.waitForLoadState('networkidle');
    }
    async function adjust(kind, endpoint) {
      await page.getByLabel('调整正式考表').selectOption(kind);
      if (kind === 'lock') await page.getByLabel('考试场次').selectOption({index:1});
      await page.getByLabel(/操作理由/).fill('浏览器调整验收');
      await page.getByRole('checkbox', {name:/已核对影响范围/}).check();
      return post('adjustments/' + endpoint, page.locator('form button[type=submit]').filter({hasText:'确认'}));
    }
    const locked = await adjust('lock', 'set-lock');
    assert.equal(locked.revision, 2);
    await page.goto('/results');
    await page.locator('select').filter({has:page.locator('option[value="' + locked.version_id + '"]')})
      .first().selectOption(String(locked.version_id));
    assert.equal((await adjust('undo','undo-last')).revision, 3);
    await page.goto('/results');
    await selector.selectOption(String(vid));
    await button(/回滚此版本/).click();
    await page.getByLabel(/回滚理由/).fill('核对回滚');
    await page.getByRole('checkbox', {name:/已核对批次和版本/}).check();
    const restored = await post('scheduler/rollback/' + vid, button('确认回滚'));
    assert.equal(restored.revision, 4);
    assert.equal(restored.version_id, vid);
  }
  assert.deepEqual(errors, []);
} finally {
  await browser.close();
}
