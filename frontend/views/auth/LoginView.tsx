'use client';

import {
  Box,
  TextField,
  Button,
  Checkbox,
  FormControlLabel,
  Link,
  Alert,
  IconButton,
  InputAdornment,
  CircularProgress,
} from '@mui/material';
import { Controller } from 'react-hook-form';
import { Eye, EyeOff, AlertCircle } from 'lucide-react';
import AuthLayout from '@/components/auth/AuthLayout';
import SocialAuthButtons from '@/components/auth/SocialAuthButtons';
import { useLogin } from './logic/useLogin';

export function LoginView() {
  const vm = useLogin();

  return (
    <AuthLayout
      title="Welcome Back"
      subtitle="Sign in to continue to your Qual Engine dashboard"
    >
      <Box component="form" onSubmit={vm.onSubmit} noValidate>
        {/* Social Auth Buttons */}
        <SocialAuthButtons
          mode="login"
          onGoogleAuth={() => vm.socialAuth('google')}
          onMicrosoftAuth={() => vm.socialAuth('microsoft')}
          onGithubAuth={() => vm.socialAuth('github')}
        />

        {/* SSO Message */}
        {vm.showSSOMessage && (
          <Alert
            severity="info"
            icon={<AlertCircle size={20} />}
            sx={{ mb: 3, borderRadius: '12px' }}
          >
            Your organization may use Single Sign-On. Contact your admin if you need help signing in.
          </Alert>
        )}

        {/* Error Message */}
        {vm.error && (
          <Alert severity="error" sx={{ mb: 3, borderRadius: '12px' }}>
            {vm.error}
          </Alert>
        )}

        {/* Email Field */}
        <Controller
          name="email"
          control={vm.control}
          render={({ field }) => (
            <TextField
              {...field}
              fullWidth
              label="Email Address"
              type="email"
              autoComplete="email"
              error={!!vm.errors.email}
              helperText={vm.errors.email?.message}
              sx={{
                mb: 2,
                '& .MuiOutlinedInput-root': {
                  height: 48,
                },
              }}
            />
          )}
        />

        {/* Password Field */}
        <Controller
          name="password"
          control={vm.control}
          render={({ field }) => (
            <TextField
              {...field}
              fullWidth
              label="Password"
              type={vm.showPassword ? 'text' : 'password'}
              autoComplete="current-password"
              error={!!vm.errors.password}
              helperText={vm.errors.password?.message}
              sx={{
                mb: 2,
                '& .MuiOutlinedInput-root': {
                  height: 48,
                },
              }}
              InputProps={{
                endAdornment: (
                  <InputAdornment position="end">
                    <IconButton
                      onClick={vm.togglePassword}
                      edge="end"
                      size="small"
                    >
                      {vm.showPassword ? <EyeOff size={20} /> : <Eye size={20} />}
                    </IconButton>
                  </InputAdornment>
                ),
              }}
            />
          )}
        />

        {/* Remember Me & Forgot Password */}
        <Box
          sx={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            mb: 3,
          }}
        >
          <Controller
            name="rememberMe"
            control={vm.control}
            render={({ field }) => (
              <FormControlLabel
                control={
                  <Checkbox
                    {...field}
                    checked={field.value}
                    size="small"
                  />
                }
                label="Remember me"
              />
            )}
          />
          <Link
            href="/forgot-password"
            underline="hover"
            sx={{
              fontSize: '0.875rem',
              fontWeight: 600,
              color: 'primary.main',
            }}
          >
            Forgot password?
          </Link>
        </Box>

        {/* Submit Button */}
        <Button
          type="submit"
          fullWidth
          variant="contained"
          disabled={vm.busy}
          sx={{
            height: 48,
            background: 'linear-gradient(135deg, #0066FF 0%, #8B5CF6 100%)',
            borderRadius: '12px',
            fontSize: '1rem',
            fontWeight: 600,
            textTransform: 'none',
            mb: 3,
            '&:hover': {
              background: 'linear-gradient(135deg, #0052CC 0%, #7C3AED 100%)',
            },
            '&.Mui-disabled': {
              background: 'linear-gradient(135deg, #A0C4FF 0%, #D4C5F9 100%)',
              color: 'white',
            },
          }}
        >
          {vm.busy ? (
            <CircularProgress size={24} sx={{ color: 'white' }} />
          ) : (
            'Sign In'
          )}
        </Button>

        {/* Sign Up Link */}
        <Box sx={{ textAlign: 'center' }}>
          <Link
            href="/register"
            underline="none"
            sx={{
              fontSize: '0.9375rem',
              color: 'text.secondary',
              '& span': {
                color: 'primary.main',
                fontWeight: 600,
                ml: 0.5,
              },
            }}
          >
            Don&apos;t have an account?
            <Box component="span">Sign up</Box>
          </Link>
        </Box>
      </Box>
    </AuthLayout>
  );
}
