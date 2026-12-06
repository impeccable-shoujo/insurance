import { LockOutlined, MailOutlined, UserOutlined } from '@ant-design/icons';
import { Alert, Button, Form, Input, Modal, Segmented, Spin } from 'antd';
import { useState } from 'react';

import { ApiError, login, register } from './api';
import { normalizeSession } from './auth';
import type { AuthSession } from './types';

interface AuthModalProps {
  open: boolean;
  onCancel: () => void;
  onSuccess: (session: AuthSession) => void;
}

type AuthMode = 'login' | 'register';

interface LoginFormValues {
  account: string;
  password: string;
}

interface RegisterFormValues {
  username: string;
  email: string;
  password: string;
  display_name?: string;
}

export function AuthModal({ open, onCancel, onSuccess }: AuthModalProps) {
  const [mode, setMode] = useState<AuthMode>('login');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [loginForm] = Form.useForm<LoginFormValues>();
  const [registerForm] = Form.useForm<RegisterFormValues>();

  function resetState(nextMode: AuthMode) {
    setMode(nextMode);
    setError(null);
  }

  async function submitLogin(values: LoginFormValues) {
    setSubmitting(true);
    setError(null);
    try {
      const session = await login({ account: values.account.trim(), password: values.password });
      onSuccess(normalizeSession(session));
      loginForm.resetFields();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : '登录失败，请稍后重试');
    } finally {
      setSubmitting(false);
    }
  }

  async function submitRegister(values: RegisterFormValues) {
    setSubmitting(true);
    setError(null);
    try {
      const session = await register({
        username: values.username.trim(),
        email: values.email.trim(),
        password: values.password,
        display_name: values.display_name?.trim() || undefined,
      });
      onSuccess(normalizeSession(session));
      registerForm.resetFields();
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : '注册失败，请稍后重试');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Modal
      open={open}
      title={null}
      footer={null}
      width={440}
      onCancel={onCancel}
      destroyOnHidden
      centered
    >
      <div className="auth-modal__header">
        <h2>欢迎来到安心保</h2>
        <p>登录后可使用智能顾问服务</p>
      </div>
      <Segmented<AuthMode>
        block
        value={mode}
        options={[
          { label: '登录', value: 'login' },
          { label: '注册', value: 'register' },
        ]}
        onChange={resetState}
        style={{ marginBottom: 16 }}
      />
      {error ? <Alert type="error" showIcon message={error} style={{ marginBottom: 16 }} /> : null}
      {mode === 'login' ? (
        <Form<LoginFormValues>
          form={loginForm}
          layout="vertical"
          onFinish={(values) => void submitLogin(values)}
          requiredMark={false}
        >
          <Form.Item
            label="用户名或邮箱"
            name="account"
            rules={[{ required: true, message: '请输入用户名或邮箱' }]}
          >
            <Input prefix={<UserOutlined />} size="large" autoComplete="username" />
          </Form.Item>
          <Form.Item
            label="密码"
            name="password"
            rules={[{ required: true, message: '请输入密码' }]}
          >
            <Input.Password prefix={<LockOutlined />} size="large" autoComplete="current-password" />
          </Form.Item>
          <Button block type="primary" size="large" htmlType="submit" loading={submitting}>
            登录
          </Button>
          <p className="auth-modal__hint">演示账号：demo / 123456</p>
        </Form>
      ) : (
        <Form<RegisterFormValues>
          form={registerForm}
          layout="vertical"
          onFinish={(values) => void submitRegister(values)}
          requiredMark={false}
        >
          <Form.Item
            label="用户名"
            name="username"
            rules={[
              { required: true, message: '请输入用户名' },
              { pattern: /^[A-Za-z0-9_]{3,80}$/, message: '3-80 位字母、数字或下划线' },
            ]}
          >
            <Input prefix={<UserOutlined />} size="large" autoComplete="username" />
          </Form.Item>
          <Form.Item
            label="邮箱"
            name="email"
            rules={[
              { required: true, message: '请输入邮箱' },
              { type: 'email', message: '邮箱格式不正确' },
            ]}
          >
            <Input prefix={<MailOutlined />} size="large" autoComplete="email" />
          </Form.Item>
          <Form.Item
            label="昵称"
            name="display_name"
          >
            <Input size="large" placeholder="选填" />
          </Form.Item>
          <Form.Item
            label="密码"
            name="password"
            rules={[
              { required: true, message: '请输入密码' },
              { min: 6, message: '密码至少 6 位' },
            ]}
          >
            <Input.Password prefix={<LockOutlined />} size="large" autoComplete="new-password" />
          </Form.Item>
          <Button block type="primary" size="large" htmlType="submit" loading={submitting}>
            注册并登录
          </Button>
        </Form>
      )}
      {submitting ? <Spin spinning fullscreen /> : null}
    </Modal>
  );
}
