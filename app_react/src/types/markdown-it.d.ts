// 本项目使用的 markdown-it 14 接口。渲染配置禁止嵌入原始 HTML。
declare module 'markdown-it' {
  export default class MarkdownIt {
    constructor(options?: { html?: boolean; breaks?: boolean; linkify?: boolean });
    disable(rules: string | string[], ignoreInvalid?: boolean): this;
    render(source: string): string;
  }
}
