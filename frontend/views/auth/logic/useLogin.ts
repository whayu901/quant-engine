'use client';

import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { loginSchema, type LoginFormData, detectEnterpriseEmail } from '@/lib/validation/auth-schemas';
import { useAppDispatch, useAppSelector } from '@/store/hooks';
import { loginUser } from '@/store/slices/authSlice';

export type SocialProvider = 'google' | 'microsoft' | 'github';

/** All state + handlers for the login form (LoginView is presentational). */
export function useLogin() {
  const router = useRouter();
  const dispatch = useAppDispatch();
  const { isAuthenticated, isLoading, error } = useAppSelector((state) => state.auth);
  const [showPassword, setShowPassword] = useState(false);

  const form = useForm<LoginFormData>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: '', password: '', rememberMe: false },
  });

  const emailValue = form.watch('email');
  const showSSOMessage = !!emailValue && detectEnterpriseEmail(emailValue);

  useEffect(() => {
    if (isAuthenticated) router.push('/dashboard');
  }, [isAuthenticated, router]);

  const onSubmit = form.handleSubmit(async (data) => {
    try {
      await dispatch(loginUser(data)).unwrap();
      router.push('/dashboard');
    } catch (err) {
      // The error message is surfaced through the auth slice state.
      console.error('Login error:', err);
    }
  });

  const socialAuth = (provider: SocialProvider) => {
    // TODO: implement social auth
    console.log('Social auth with:', provider);
  };

  return {
    control: form.control,
    errors: form.formState.errors,
    busy: form.formState.isSubmitting || isLoading,
    error,
    showSSOMessage,
    showPassword,
    togglePassword: () => setShowPassword((v) => !v),
    onSubmit,
    socialAuth,
  };
}
