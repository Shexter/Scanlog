import { createApp } from "vue";
import { createPinia } from "pinia";
import App from "./App.vue";
import { createAppRouter } from "./router";
import "./styles/tokens.css";

// LEARN: Pinia must be installed BEFORE the router so router.beforeEach() can
// call useAuthStore() during the initial navigation check.
const app = createApp(App);
const pinia = createPinia();
app.use(pinia);
app.use(createAppRouter());
app.mount("#app");
