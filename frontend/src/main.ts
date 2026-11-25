import { createApp } from "vue";
import { createPinia } from "pinia";
import App from "./App.vue";

// LEARN: createApp(App).use(createPinia()).mount("#app") is Vue's equivalent
// of React's createRoot(el).render(<StoreProvider><App /></StoreProvider>).
const app = createApp(App);
app.use(createPinia());
app.mount("#app");
