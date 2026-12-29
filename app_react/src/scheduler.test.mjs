// 在内存中驱动实际 API 与 TanStack Query，验证任务恢复、取消和晚到响应。
import assert from 'node:assert/strict';
import { webcrypto } from 'node:crypto';
import { createRequire } from 'node:module';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { runInNewContext } from 'node:vm';
import { buildSync } from 'esbuild';
import { QueryClient, isCancelledError } from '@tanstack/react-query';
import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';

const source = buildSync({
  stdin: {
    resolveDir: fileURLToPath(new URL('.', import.meta.url)),
    contents: `
      export * from './api/scheduler';
      export * from './hooks/useScheduler';
      export { default as Progress } from './components/SchedulerProgress';
      export { default as client } from './api/client';
    `,
  },
  tsconfig: fileURLToPath(new URL('../tsconfig.app.json', import.meta.url)),
  define: { 'import.meta.env.VITE_API_BASE_URL': '""' },
  platform: 'node', format: 'cjs', packages: 'external', jsx: 'automatic', bundle: true, write: false,
}).outputFiles[0].text;

function setup(respond) {
  const module = { exports: {} };
  runInNewContext(source, { module, require: createRequire(import.meta.url), crypto: webcrypto });
  const api = module.exports;
  const requests = [];
  api.client.defaults.adapter = async config => {
    requests.push(config);
    const data = await respond(config);
    return { data: { code: 0, data }, status: config.url.endsWith('/run') ? 202 : 200, headers: {}, config };
  };
  const client = new QueryClient();
  const options = { ...api.jobQuery(client), staleTime: 0, gcTime: Infinity };
  return {
    ...api, requests, client, read: () => client.fetchQuery(options),
    current: () => client.getQueryData(options.queryKey),
    interval: () => options.refetchInterval({ state: client.getQueryState(options.queryKey) }),
  };
}

const pending = {
  job_id: 'job-5', request_key: 'request', created_at: '2026-05-01T08:00:00+08:00',
  status: 'pending', period_id: 13, progress: 0, stage: '等待后台排考', result: null,
};
const running = { ...pending, status: 'running', progress: 44, stage: '固定监考分配' };

test('React 提交丢失响应后可原样重试，另一次主动提交产生新的请求标识', async () => {
  const api = setup(config => {
    if (api.requests.length === 1) throw new Error('离线');
    return { ...pending, request_key: JSON.parse(config.data).request_key };
  });
  const settings = { period_id: 13, course_ids: [2, 5] };
  const submit = api.scheduleRequest(settings);
  await assert.rejects(api.runScheduler(submit), /离线/);
  const job = await api.runScheduler(submit);
  assert.equal(job.request_key, submit.request_key);
  assert.match(job.request_key, /^[\w.-]{1,80}$/);
  assert.equal(api.requests[0].data, api.requests[1].data);
  assert.equal(api.requests[0].url, '/scheduler/run');
  assert.notEqual(api.scheduleRequest(settings).request_key, job.request_key);
  assert.ok(!('request_key' in settings));
});

test('React 刷新后按账号恢复进度，同一任务状态内更新百分比，连接中断保留已知状态', async () => {
  const responses = [running, { ...running, progress: 63, stage: '校验安排' }, null, { ...running, status: 'timed_out' }];
  const api = setup(() => {
    const job = responses.shift();
    if (!job) throw new Error('连接中断');
    return job;
  });
  assert.equal((await api.read()).progress, 44);
  assert.equal(api.requests[0].url, '/scheduler/latest');
  assert.equal((await api.read()).progress, 63);
  assert.equal(api.requests[1].url, '/scheduler/status/job-5');
  assert.equal(api.interval(), 1500);
  await assert.rejects(api.read(), /连接中断/);
  assert.equal(api.current().progress, 63);
  assert.equal(api.interval(), 5000);
  assert.equal((await api.read()).status, 'timed_out');
  assert.equal(api.interval(), false);
});

test('React 取消以后不接受较晚的进度查询结果', async () => {
  let finish;
  const api = setup(config => {
    if (config.url.endsWith('/latest')) return running;
    if (config.url.endsWith('/cancel/job-5')) return { ...running, status: 'cancelled', stage: '已取消' };
    return new Promise(resolve => { finish = resolve; });
  });
  const job = await api.read();
  const late = api.read().catch(error => assert.ok(isCancelledError(error)));
  assert.equal(api.requests[1].url, '/scheduler/status/job-5');
  const cancelled = await api.cancelScheduler(job.job_id);
  assert.equal(api.requests.at(-1).method, 'post');
  await api.acceptJob(api.client, cancelled);
  assert.equal(api.requests[1].signal.aborted, true);
  finish({ ...job, progress: 85 });
  await late;
  assert.equal(api.current().status, 'cancelled');
  assert.equal(api.interval(), false);
});

test('React 只接受目标任务，取消请求返回已完成时直接使用真实状态', async () => {
  const completed = { ...running, status: 'completed', result: { version_id: 33, version_no: 'A1' } };
  const api = setup(() => completed);
  await assert.rejects(api.getSchedulerStatus('other'), /不完整/);
  assert.equal((await api.cancelScheduler('job-5')).status, 'completed');
  for (const status of ['completed', 'completed_with_violations', 'failed', 'cancelled', 'timed_out']) {
    assert.equal(api.activeJob({ status }), false);
  }
  assert.equal(await setup(() => null).getLatestJob(), null);
});

test('React 提示任务真实批次和后台阶段，终态禁用取消并显示超时说明', () => {
  const { Progress } = setup();
  const render = job => renderToStaticMarkup(createElement(MemoryRouter, null,
    createElement(Progress, { job, periodId: 19, cancelling: false })));
  const html = render(running);
  assert.match(html, /44%/);
  assert.match(html, /固定监考分配/);
  assert.match(html, /批次 #13/);
  assert.match(html, /与下方表单分开显示/);
  assert.match(html, /取消排考/);
  const terminal = render({ ...running, status: 'timed_out', stage: '结束', error: '未生成草稿' });
  assert.match(terminal, /排考超时/);
  assert.match(terminal, /未生成草稿/);
  assert.doesNotMatch(terminal, /取消排考/);
});
