import api from './index'

export interface LoginResult {
  access_token: string
  token_type: string
}

export interface MeResult {
  username: string
}

export const authApi = {
  /** 密码须为 AES-256-GCM 密文 Base64；login_sid 来自 GET /public/login-crypto */
  login: (
    username: string,
    loginSid: string,
    passwordEncB64: string,
  ): Promise<LoginResult> =>
    api.post('/auth/login', {
      username,
      login_sid: loginSid,
      password_enc_b64: passwordEncB64,
    }),

  me: (): Promise<MeResult> => api.get('/auth/me'),

  changePassword: (current_password: string, new_password: string): Promise<{ ok: boolean }> =>
    api.post('/auth/change-password', { current_password, new_password }),

  /** 写入注销审计后返回；客户端须自行清除 token */
  logout: (): Promise<{ ok: boolean }> => api.post('/auth/logout'),
}
