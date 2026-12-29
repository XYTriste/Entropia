// 在 app_react 下执行 node --test src/validation.test.mjs，无需 API 或数据库。
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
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
      export { readDraftReview } from './api/validation';
      export { default as EngineNotes } from './components/EngineNotes';
    `,
  },
  bundle: true,
  packages: 'external',
  platform: 'node',
  format: 'cjs',
  jsx: 'automatic',
  write: false,
});
const mod = { exports: {} };
runInNewContext(bundle.outputFiles[0].text, { module: mod, require: createRequire(import.meta.url) });
const { EngineNotes, readDraftReview } = mod.exports;

function legacyApp() {
  const elements = {};
  const document = {
    addEventListener() {}, // 跳过页面初始化和登录。
    querySelector() { return null; },
    getElementById(id) { return elements[id] ??= { style: {} }; },
    createElement() {
      return {
        get innerHTML() {
          return this.textContent.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;');
        },
      };
    },
  };
  const js = readFileSync(new URL('../../app/static/js/app.js', import.meta.url), 'utf8');
  const app = runInNewContext(js + '\nApp', { document });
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
  test(name + ' 通过仅限生成时选定范围，仍禁用发布', () => {
    const html = render({ ...passed, violations: ['巡考提醒'] });
    assert.match(html, /独立校验通过/);
    assert.match(html, /生成当时选定的课程/);
    assert.match(html, /不能发布/);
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
  app.scheduler.selectedCourses.add('13');
  let request;
  app.api.post = async (url, body) => {
    request = { url, body };
    return { data: { status: 'completed_with_violations', result: failed } };
  };
  await app.handlers.startScheduler();
  assert.equal(request.url, '/scheduler/run');
  assert.equal(request.body.strategy, 'major_only');
  assert.deepEqual([...request.body.course_ids], [13]);
  assert.match(elements.schedulerResultBody.innerHTML, /同班两场重叠/);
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
