// 使用浏览器流程刚导入的合成工作簿和原有 20 个时段模板，只读检查。
import assert from 'node:assert/strict';

export async function checkBasePages(page) {
  const calls = [];
  const track = req => {
    const { pathname, searchParams } = new URL(req.url());
    if (/^\/api\/(teachers|classrooms|classes|students|majors|courses|time-slots)\//.test(pathname)) {
      calls.push({ pathname, ...Object.fromEntries(searchParams) });
    }
  };
  const tab = name => page.getByText(name, { exact: true }).first().click();
  const rows = page.locator('tbody tr');
  const next = page.getByRole('button', { name: '下一页', exact: true });
  page.on('request', track);
  try {
    await page.goto('/base-data');
    await page.getByText('验收教师0').first().waitFor();
    assert.deepEqual(calls, [{ pathname: '/api/teachers/', skip: '0', limit: '10' }]);

    await tab('时段');
    await next.click();
    await page.getByText(/显示 11 - 20 \/ 20/).waitFor();
    assert.equal(await rows.count(), 10);
    assert.equal(calls.at(-1).skip, '10');
    await page.getByLabel('选择本页').check();
    await page.getByRole('button', { name: '上一页', exact: true }).click();
    await page.getByText(/显示 1 - 10 \/ 20/).waitFor();
    assert.equal(await page.getByLabel('选择本页').isChecked(), false);
    await page.getByLabel('搜索基础数据').fill('周二');
    await page.getByText(/显示 1 - 4 \/ 4/).waitFor();
    assert.equal(calls.at(-1).search, '周二');
    assert.equal(calls.at(-1).skip, '0');
    assert.equal(await rows.count(), 4);
    await page.getByText('已选择 0 项', { exact: true }).waitFor();

    await tab('学生');
    await rows.filter({ hasText: 'STU000001' }).getByTitle('编辑').click();
    const dialog = page.getByRole('dialog', { name: '编辑学生' });
    const selected = dialog.locator('select[name="relation"]');
    const id = await selected.inputValue();
    assert.ok(id);
    await dialog.getByLabel('筛选所属班级').fill('无此班级');
    await dialog.getByText('未找到匹配项。').waitFor();
    assert.equal(await selected.inputValue(), id);
    await dialog.getByRole('button', { name: '取消' }).click();
    assert.ok(calls.every(req => !req.all && (req.pathname.endsWith('/periods') || req.limit === '10')));
  } finally {
    page.off('request', track);
  }
}
