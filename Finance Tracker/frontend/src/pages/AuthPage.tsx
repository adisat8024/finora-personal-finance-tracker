import React, { useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { Lock, Mail, User as UserIcon } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { Button, Card, useToast } from '../components/ui/Primitives';

const loginSchema = z.object({
  email: z.string().email('Enter a valid email'),
  password: z.string().min(8, 'Password must be at least 8 characters'),
});

const registerSchema = loginSchema.extend({
  full_name: z.string().min(2, 'Name is required'),
  pin: z.string().optional(),
});

export function AuthPage() {
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const { login, register } = useAuth();
  const { showToast } = useToast();

  const {
    register: formReg,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<z.infer<typeof registerSchema>>({
    resolver: zodResolver(mode === 'login' ? loginSchema : registerSchema),
  });

  const onSubmit = async (data: z.infer<typeof registerSchema>) => {
    try {
      if (mode === 'login') {
        await login(data.email, data.password);
        showToast('Welcome back to WealthPulse');
      } else {
        await register(data.email, data.full_name, data.password, data.pin);
        showToast('Account created successfully');
      }
    } catch (err: unknown) {
      showToast(err instanceof Error ? err.message : 'Authentication failed', 'error');
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center p-4 bg-gradient-to-br from-slate-100 via-blue-50/40 to-slate-100 dark:from-slate-950 dark:via-navy-900/30 dark:to-slate-950">
      <Card className="w-full max-w-md p-6 sm:p-8">
        <div className="flex items-center gap-3 mb-6">
          <div className="w-10 h-10 rounded-2xl bg-gradient-to-br from-navy-700 to-blue-600 flex items-center justify-center text-white font-bold text-lg shadow-sm">
            ₹
          </div>
          <div>
            <h1 className="text-xl font-bold text-slate-900 dark:text-white">WealthPulse</h1>
            <p className="text-xs text-slate-500 dark:text-slate-400">Personal Finance & Investment System</p>
          </div>
        </div>

        <div className="flex rounded-xl bg-slate-100 dark:bg-slate-800 p-1 mb-6">
          {(['login', 'register'] as const).map((m) => (
            <button
              key={m}
              type="button"
              onClick={() => setMode(m)}
              className={`flex-1 py-2 rounded-lg text-sm font-medium transition-colors ${
                mode === m ? 'bg-white dark:bg-slate-900 shadow-sm text-navy-700 dark:text-blue-400' : 'text-slate-500'
              }`}
            >
              {m === 'login' ? 'Sign In' : 'Create Account'}
            </button>
          ))}
        </div>

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          {mode === 'register' && (
            <div>
              <label className="block text-xs font-medium mb-1">Full Name</label>
              <div className="relative">
                <UserIcon className="w-4 h-4 absolute left-3 top-3 text-slate-400" />
                <input
                  {...formReg('full_name')}
                  placeholder="Aditya Sharma"
                  className="w-full pl-9 pr-3 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
                />
              </div>
              {errors.full_name && <p className="text-xs text-rose-500 mt-1">{errors.full_name.message}</p>}
            </div>
          )}

          <div>
            <label className="block text-xs font-medium mb-1">Email</label>
            <div className="relative">
              <Mail className="w-4 h-4 absolute left-3 top-3 text-slate-400" />
              <input
                {...formReg('email')}
                type="email"
                placeholder="you@example.com"
                className="w-full pl-9 pr-3 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
              />
            </div>
            {errors.email && <p className="text-xs text-rose-500 mt-1">{errors.email.message}</p>}
          </div>

          <div>
            <label className="block text-xs font-medium mb-1">Password</label>
            <div className="relative">
              <Lock className="w-4 h-4 absolute left-3 top-3 text-slate-400" />
              <input
                {...formReg('password')}
                type="password"
                placeholder="••••••••"
                className="w-full pl-9 pr-3 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
              />
            </div>
            {errors.password && <p className="text-xs text-rose-500 mt-1">{errors.password.message}</p>}
          </div>

          {mode === 'register' && (
            <div>
              <label className="block text-xs font-medium mb-1">App Lock PIN (4–6 digits, optional)</label>
              <input
                {...formReg('pin')}
                type="password"
                maxLength={6}
                placeholder="1234"
                className="w-full px-3 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
              />
            </div>
          )}

          <Button type="submit" className="w-full" disabled={isSubmitting}>
            {isSubmitting ? 'Please wait...' : mode === 'login' ? 'Sign In' : 'Create Account'}
          </Button>
        </form>
      </Card>
    </div>
  );
}
