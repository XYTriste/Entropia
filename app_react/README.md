# 考试排考系统前端

Compose 由 Nginx 在根路径提供本应用，保留 `/static/index.html` 作为旧版入口。前端变更需要重新构建 nginx 镜像。本机开发请先按[操作手册](../docs/操作手册.md)配置 Python 环境并在 8000 端口启动 API。

在本目录使用 Node.js 24。

```bash
npm ci --ignore-scripts
npm run dev
```

打开 [Vite 开发页面](http://localhost:3000/)。开发服务器将 `/api` 代理到本机 API。账号权限由[后端](../docs/access-control.md)控制。

## 更新接口与验收

- 修改后端接口后，运行 `npm run api:generate` 从 FastAPI 路由生成 [TypeScript 定义](src/api/contracts.generated.ts)。生成脚本优先使用环境变量 `PYTHON`，再查项目根目录的 `.venv`，最后使用 PATH 中的 Python。
- [接口类型工具](src/api/contract.ts)按路径和方法提取响应及查询参数。排考、版本、结果与[导入导出](../docs/data-io.md)等流程使用生成类型。不要手工修改生成文件。
- 提交前运行以下检查。构建默认输出至 `dist`。独立的[浏览器回归](../docs/操作手册.md)还需要 Chromium 和测试用构建。

```bash
npm run api:check
npm run typecheck
node --test src/*.test.mjs
npm run build
```
