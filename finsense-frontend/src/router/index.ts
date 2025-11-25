import { createRouter, createWebHashHistory } from "vue-router";

const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    {
      path: "/",
      redirect: "/homepage",
    },
    {
      path: "/homepage",
      component: () => import("../views/Homepage.vue"),
      meta: {
        title: "FinSense - 首页",
      },
    },
    {
      path: "/404",
      name: "404",
      component: () => import("../views/NotFound.vue"),
      meta: { title: "404" },
    },
    {
      path: "/:catchAll(.*)",
      redirect: "/404",
    },
  ],
});

router.beforeEach((to, _, next) => {
  // 如果路由有设置 meta.title，则更新文档标题
  if (to.meta.title) {
    document.title = to.meta.title as string;
  }
  next();
});

export { router };
