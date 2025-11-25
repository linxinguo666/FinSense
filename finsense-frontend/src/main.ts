import axios from "axios";
import { createApp } from "vue";
import App from "./App.vue";
import { router } from "./router";
import "./style.css";

axios.defaults.baseURL = "http://localhost:8000/";
// axios.defaults.baseURL = "http://47.101.155.93/prod-api/";
axios.defaults.timeout = 1000000;

createApp(App).use(router).mount("#app");
