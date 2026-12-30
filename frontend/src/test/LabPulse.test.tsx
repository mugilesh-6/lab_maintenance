import { render, screen, fireEvent } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { BrowserRouter } from 'react-router-dom';
import { ComputerGrid, ComputerStatusLegend } from '@/components/ComputerGrid';
import { StatusBadge } from '@/components/ui';
import { AuthProvider } from '@/hooks/useAuth';
import { ThemeProvider } from '@/hooks/useTheme';
import { ToastProvider } from '@/hooks/useToast';
import { RegisterPage } from '@/pages/auth/AuthPages';
import type { Computer } from '@/types';

const sampleComputers: Computer[] = [
  {
    id: 1,
    computer_code: 'CS-A-PC01',
    name: 'Workstation 01',
    laboratory_id: 1,
    status: 'AVAILABLE',
    qr_token: 'tok-1',
    last_status_source: 'ADMIN_INITIAL',
    is_active: true,
    active_complaints: 0,
    total_complaints: 0,
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
  },
  {
    id: 2,
    computer_code: 'CS-A-PC04',
    name: 'Workstation 04',
    laboratory_id: 1,
    status: 'FAULTY',
    qr_token: 'tok-2',
    last_status_source: 'COMPLAINT_REPORT',
    is_active: true,
    active_complaints: 2,
    total_complaints: 3,
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
  },
];

describe('LabPulse Core UI', () => {
  it('renders color-coded computer status grid and legend', () => {
    const onSelect = vi.fn();
    render(
      <>
        <ComputerStatusLegend />
        <ComputerGrid computers={sampleComputers} onSelect={onSelect} />
      </>
    );
    expect(screen.getByText('CS-A-PC01')).toBeInTheDocument();
    expect(screen.getByText('CS-A-PC04')).toBeInTheDocument();
    expect(screen.getByText('2 active faults')).toBeInTheDocument();
    expect(screen.getByText('Maintenance')).toBeInTheDocument();

    fireEvent.click(screen.getByText('CS-A-PC04'));
    expect(onSelect).toHaveBeenCalledWith(sampleComputers[1]);
  });

  it('humanizes status badges accurately', () => {
    render(<StatusBadge status="UNDER_MAINTENANCE" />);
    expect(screen.getByText('Under Maintenance')).toBeInTheDocument();
  });

  it('blocks public admin registration option and validates password match', () => {
    render(
      <ThemeProvider>
        <ToastProvider>
          <AuthProvider>
            <BrowserRouter>
              <RegisterPage />
            </BrowserRouter>
          </AuthProvider>
        </ToastProvider>
      </ThemeProvider>
    );

    const roleSelect = screen.getByLabelText('Role');
    expect(roleSelect.textContent).not.toMatch(/Administrator/i);

    fireEvent.change(screen.getByLabelText('Full Name'), { target: { value: 'Test Student' } });
    fireEvent.change(screen.getByLabelText('Email Address'), { target: { value: 't@labpulse.edu' } });
    fireEvent.change(screen.getByLabelText('Phone Number'), { target: { value: '+15551234567' } });
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'Strong@123' } });
    fireEvent.change(screen.getByLabelText('Confirm Password'), { target: { value: 'Mismatch@123' } });
    fireEvent.click(screen.getByRole('button', { name: /Register Account/i }));

    expect(screen.getByText(/Password and confirm password must match/i)).toBeInTheDocument();
  });
});
