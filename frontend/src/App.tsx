import React, { lazy, Suspense } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AuthProvider, useAuth } from './context/AuthContext';
import { ThemeProvider } from './context/ThemeContext';
import { ToastProvider } from './components/ui/Primitives';
import { AppLayout } from './components/layout/AppLayout';
import { AuthPage } from './pages/AuthPage';
const DashboardPage = lazy(() => import('./pages/DashboardPage').then((m) => ({ default: m.DashboardPage })));
const ExpensesPage = lazy(() => import('./pages/ExpensesPage').then((m) => ({ default: m.ExpensesPage })));
const IncomePage = lazy(() => import('./pages/IncomeAndMonthlyPage').then((m) => ({ default: m.IncomePage })));
const MonthlySummaryPage = lazy(() => import('./pages/IncomeAndMonthlyPage').then((m) => ({ default: m.MonthlySummaryPage })));
const BankAccountsPage = lazy(() => import('./pages/BankAccountsPage').then((m) => ({ default: m.BankAccountsPage })));
const CreditCardsPage = lazy(() => import('./pages/CreditCardsPage').then((m) => ({ default: m.CreditCardsPage })));
const LiabilitiesPage = lazy(() => import('./pages/LiabilitiesPage').then((m) => ({ default: m.LiabilitiesPage })));
const InvestmentsOverviewPage = lazy(() => import('./pages/InvestmentsOverviewPage').then((m) => ({ default: m.InvestmentsOverviewPage })));
const StocksPage = lazy(() => import('./pages/StocksPage').then((m) => ({ default: m.StocksPage })));
const MutualFundsPage = lazy(() => import('./pages/MutualFundsPage').then((m) => ({ default: m.MutualFundsPage })));
const NpsBondsFdPage = lazy(() => import('./pages/NpsBondsFdPage').then((m) => ({ default: m.NpsBondsFdPage })));
const CalculatorsPage = lazy(() => import('./pages/CalculatorsPage').then((m) => ({ default: m.CalculatorsPage })));
const BudgetsPage = lazy(() => import('./pages/PlanningPages').then((m) => ({ default: m.BudgetsPage })));
const GoalsAndEmergencyPage = lazy(() => import('./pages/PlanningPages').then((m) => ({ default: m.GoalsAndEmergencyPage })));
const RecurringAndCalendarPage = lazy(() => import('./pages/PlanningPages').then((m) => ({ default: m.RecurringAndCalendarPage })));
const AnalyticsPage = lazy(() => import('./pages/TaxAndAnalyticsPage').then((m) => ({ default: m.AnalyticsPage })));
const ImportExportPage = lazy(() => import('./pages/TaxAndAnalyticsPage').then((m) => ({ default: m.ImportExportPage })));
const TaxManagementPage = lazy(() => import('./pages/TaxAndAnalyticsPage').then((m) => ({ default: m.TaxManagementPage })));
const MoreHubPage = lazy(() => import('./pages/SettingsAndMorePage').then((m) => ({ default: m.MoreHubPage })));
const SettingsPage = lazy(() => import('./pages/SettingsAndMorePage').then((m) => ({ default: m.SettingsPage })));

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      retry: 1,
    },
  },
});

function ProtectedRoutes() {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center text-sm text-slate-500">
        Loading WealthPulse...
      </div>
    );
  }
  if (!user) return <AuthPage />;

  return (
    <Suspense fallback={<div className="min-h-[40vh] flex items-center justify-center text-sm text-slate-500">Loading module...</div>}>
    <Routes>
      <Route element={<AppLayout />}>
        <Route path="/" element={<DashboardPage />} />
        <Route path="/expenses" element={<ExpensesPage />} />
        <Route path="/income" element={<IncomePage />} />
        <Route path="/monthly-summary" element={<MonthlySummaryPage />} />
        <Route path="/bank-accounts" element={<BankAccountsPage />} />
        <Route path="/credit-cards" element={<CreditCardsPage />} />
        <Route path="/liabilities" element={<LiabilitiesPage />} />
        <Route path="/investments" element={<InvestmentsOverviewPage />} />
        <Route path="/stocks" element={<StocksPage />} />
        <Route path="/mutual-funds" element={<MutualFundsPage />} />
        <Route path="/nps-bonds" element={<NpsBondsFdPage />} />
        <Route path="/calculators" element={<CalculatorsPage />} />
        <Route path="/budgets" element={<BudgetsPage />} />
        <Route path="/goals" element={<GoalsAndEmergencyPage />} />
        <Route path="/recurring" element={<RecurringAndCalendarPage />} />
        <Route path="/tax" element={<TaxManagementPage />} />
        <Route path="/analytics" element={<AnalyticsPage />} />
        <Route path="/import-export" element={<ImportExportPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="/more" element={<MoreHubPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
    </Suspense>
  );
}

export default function App() {
  return (
    <ThemeProvider>
      <QueryClientProvider client={queryClient}>
        <ToastProvider>
          <AuthProvider>
            <BrowserRouter>
              <ProtectedRoutes />
            </BrowserRouter>
          </AuthProvider>
        </ToastProvider>
      </QueryClientProvider>
    </ThemeProvider>
  );
}
