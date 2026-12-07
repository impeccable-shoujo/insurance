import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { MarkdownMessage } from './MarkdownMessage';
import type { SourceReference } from './MarkdownMessage';

const refs: SourceReference[] = [
  { sourceId: 'ref-001', number: 1 },
  { sourceId: 'ref-002', number: 2 },
];

function renderMessage(content: string, props: Partial<Parameters<typeof MarkdownMessage>[0]> = {}) {
  return render(<MarkdownMessage content={content} {...props} />);
}

describe('MarkdownMessage 块级渲染', () => {
  it('把标题降级为 h3~h6，保持卡片样式契约', () => {
    const { container } = renderMessage('# 一级标题\n\n## 二级标题\n\n#### 四级标题');

    expect(container.querySelector('h3')?.textContent).toBe('一级标题');
    expect(container.querySelector('h4')?.textContent).toBe('二级标题');
    expect(container.querySelector('h6')?.textContent).toBe('四级标题');
    expect(container.querySelector('h1')).toBeNull();
  });

  it('渲染段落、无序列表与有序列表', () => {
    const { container } = renderMessage('保障责任如下：\n\n- 住院医疗\n- 特殊门诊\n\n1. 先报案\n2. 再提交材料');

    expect(container.querySelectorAll('p')).toHaveLength(1);
    expect(container.querySelectorAll('ul li')).toHaveLength(2);
    expect(container.querySelectorAll('ol li')).toHaveLength(2);
  });

  it('渲染引用块与代码块', () => {
    const { container } = renderMessage('> 等待期为 90 天\n\n```\nconst a = 1;\n```');

    expect(container.querySelector('blockquote')?.textContent).toContain('等待期');
    expect(container.querySelector('pre code')?.textContent).toContain('const a = 1;');
  });

  it('渲染表格并包在可横向滚动的容器里', () => {
    const { container } = renderMessage('| 项目 | 金额 |\n| --- | --- |\n| 免赔额 | 1 万元 |');

    expect(container.querySelector('.markdown-table-wrap')).not.toBeNull();
    expect(container.querySelectorAll('table th')).toHaveLength(2);
    expect(container.querySelector('table td')?.textContent).toBe('免赔额');
  });

  it('渲染加粗与行内代码', () => {
    const { container } = renderMessage('**重点**与`inline`');

    expect(container.querySelector('strong')?.textContent).toBe('重点');
    expect(container.querySelector('code')?.textContent).toBe('inline');
  });
});

describe('MarkdownMessage 引用角标', () => {
  it('把已知的 ref-id 渲染成可点击角标', () => {
    const onSourceClick = vi.fn();
    renderMessage('这款产品等待期为 180 天。[ref-001]', {
      sourceRefs: refs,
      onSourceClick,
    });

    const button = screen.getByRole('button', { name: '[1]' });
    button.click();

    expect(onSourceClick).toHaveBeenCalledWith('ref-001');
  });

  it('方括号包裹与裸 ref-id 都能识别', () => {
    renderMessage('甲[ref-001]，乙 ref-002。', { sourceRefs: refs });

    expect(screen.getByRole('button', { name: '[1]' })).toBeDefined();
    expect(screen.getByRole('button', { name: '[2]' })).toBeDefined();
  });

  it('未登记的 ref-id 保持纯文本，不生成角标', () => {
    const { container } = renderMessage('这里引用 [ref-999]', { sourceRefs: refs });

    expect(container.querySelectorAll('.source-citation')).toHaveLength(0);
    expect(container.textContent).toContain('[ref-999]');
  });

  it('没有 sourceRefs 时不解析任何角标', () => {
    const { container } = renderMessage('等待期 [ref-001]');

    expect(container.querySelectorAll('.source-citation')).toHaveLength(0);
    expect(container.textContent).toContain('[ref-001]');
  });
});

describe('MarkdownMessage 链接安全', () => {
  it('http(s) 链接渲染成新窗口打开的 a', () => {
    renderMessage('详见[官网](https://example.com/terms)');

    const link = screen.getByRole('link', { name: '官网' });
    expect(link.getAttribute('href')).toBe('https://example.com/terms');
    expect(link.getAttribute('target')).toBe('_blank');
    expect(link.getAttribute('rel')).toBe('noreferrer');
  });

  it('站内相对链接也允许', () => {
    renderMessage('见[条款](/clauses/1)');

    expect(screen.getByRole('link', { name: '条款' }).getAttribute('href')).toBe('/clauses/1');
  });

  it('javascript: 协议不生成链接', () => {
    const { container } = renderMessage('[点我](javascript:alert(1))');

    expect(container.querySelector('a')).toBeNull();
  });

  it('发丝协议 data: 不生成链接', () => {
    const { container } = renderMessage('[图](data:text/html;base64,PHNjcmlwdD4=)');

    expect(container.querySelector('a')).toBeNull();
  });
});

describe('MarkdownMessage 高亮', () => {
  it('shouldHighlightBlock 命中的段落加 is-highlighted', () => {
    const { container } = renderMessage('等待期为 180 天。\n\n其他条款。', {
      shouldHighlightBlock: (text) => text.includes('等待期'),
    });

    const highlighted = container.querySelectorAll('p.is-highlighted');
    expect(highlighted).toHaveLength(1);
    expect(highlighted[0].textContent).toContain('等待期');
  });
});