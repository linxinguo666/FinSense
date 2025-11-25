import axios from "axios";

export interface LoginForm {
  email: string;
  password: string;
}

export interface RegisterForm {
  username: string;
  email: string;
  password: string;
}

export const login = (loginInfo: LoginForm) => {
  return axios
    .post("/api/account/login", loginInfo, {
      headers: { "Content-Type": "application/json" },
    })
    .then((res) => {
      return res;
    });
};

export const register = (registerInfo: RegisterForm) => {
  return axios
    .post("/api/account/register", registerInfo, {
      headers: { "Content-Type": "application/json" },
    })
    .then((res) => {
      return res;
    });
};
