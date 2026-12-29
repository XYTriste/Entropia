// 用后端路由的 OpenAPI 定义生成类型。普通前端构建只需读取已提交的产物。
import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import openapiTS, { astToString } from 'openapi-typescript';

const root = new URL('../../', import.meta.url);
const venv = fileURLToPath(new URL(process.platform === 'win32'
  ? '.venv/Scripts/python.exe' : '.venv/bin/python', root));
const python = process.env.PYTHON || (existsSync(venv) ? venv : 'python');
const spec = execFileSync(python, ['-B', '-m', 'scripts.emit_openapi'], {
  cwd: root, encoding: 'utf8', maxBuffer: 8 * 1024 * 1024,
});
const target = new URL('../src/api/contracts.generated.ts', import.meta.url);
const types = await openapiTS(JSON.parse(spec), {
  defaultNonNullable: false,
  // 旧版快照和校验对象是开放字典，调用方须检查字段类型后再展示。
  emptyObjectsUnknown: true,
});
const content = '// 此文件由 npm run api:generate 从 FastAPI 路由生成，请勿手改。\n' + astToString(types);
if (process.argv.includes('--check')) {
  if (!existsSync(target) || readFileSync(target, 'utf8').replaceAll('\r\n', '\n') !== content) {
    throw new Error('接口定义已变化，请在 app_react 目录运行 npm run api:generate 后重新检查。');
  }
} else {
  writeFileSync(target, content);
}
