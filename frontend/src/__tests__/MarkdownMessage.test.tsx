import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MarkdownMessage } from '../components/MarkdownMessage';

describe('MarkdownMessage', () => {
  it('renders headings, bold text, lists, and safe links without raw HTML injection', () => {
    const md = [
      '## Horaires du Spa',
      'Le **Spa Renaissance** est ouvert de `9h00` à `21h00`.',
      '- Piscine intérieure chauffée',
      '- Hammam traditionnel',
      '[Portail](https://example.com) and [Unsafe](javascript:alert(1))',
    ].join('\n');

    const { container } = render(<MarkdownMessage content={md} />);

    expect(screen.getByText('Horaires du Spa')).toBeInTheDocument();
    expect(screen.getByText('Spa Renaissance')).toBeInTheDocument();
    expect(screen.getByText('Piscine intérieure chauffée')).toBeInTheDocument();

    const safeLink = screen.getByRole('link', { name: 'Portail' });
    expect(safeLink).toHaveAttribute('href', 'https://example.com');
    // Unsafe javascript: URL must remain inert plain text, not an anchor tag
    expect(screen.queryByRole('link', { name: 'Unsafe' })).not.toBeInTheDocument();
    expect(container.querySelector('script')).toBeNull();
  });
});
