import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { FeedbackButtons } from './FeedbackButtons';

afterEach(cleanup);

describe('FeedbackButtons', () => {
  it('未评价时点击点赞提交 up', () => {
    const onRate = vi.fn();
    render(<FeedbackButtons value={null} onRate={onRate} />);

    fireEvent.click(screen.getByLabelText('点赞'));

    expect(onRate).toHaveBeenCalledWith('up');
  });

  it('已点赞时再次点击提交 null（撤销）', () => {
    const onRate = vi.fn();
    render(<FeedbackButtons value="up" onRate={onRate} />);

    fireEvent.click(screen.getByLabelText('点赞'));

    expect(onRate).toHaveBeenCalledWith(null);
  });

  it('已点踩时点击点踩提交 null（撤销）', () => {
    const onRate = vi.fn();
    render(<FeedbackButtons value="down" onRate={onRate} />);

    fireEvent.click(screen.getByLabelText('点踩'));

    expect(onRate).toHaveBeenCalledWith(null);
  });

  it('点踩弹出原因输入，确认后带原因提交 down', async () => {
    const onRate = vi.fn();
    render(<FeedbackButtons value={null} onRate={onRate} />);

    fireEvent.click(screen.getByLabelText('点踩'));
    const input = await screen.findByPlaceholderText('例如：引用的条款不对');
    fireEvent.change(input, { target: { value: '引用不准' } });
    fireEvent.click(screen.getByRole('button', { name: '提 交' }));

    await waitFor(() => {
      expect(onRate).toHaveBeenCalledWith('down', '引用不准');
    });
  });

  it('点踩不带原因也能直接确认提交', async () => {
    const onRate = vi.fn();
    render(<FeedbackButtons value={null} onRate={onRate} />);

    fireEvent.click(screen.getByLabelText('点踩'));
    fireEvent.click(await screen.findByRole('button', { name: '提 交' }));

    await waitFor(() => {
      expect(onRate).toHaveBeenCalledWith('down', undefined);
    });
  });

  it('disabled 时不响应点击', () => {
    const onRate = vi.fn();
    render(<FeedbackButtons value={null} disabled onRate={onRate} />);

    fireEvent.click(screen.getByLabelText('点赞'));

    expect(onRate).not.toHaveBeenCalled();
  });
});
