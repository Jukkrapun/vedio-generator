import { autopostTick } from "./lib/autopost";

const tick = () => autopostTick().catch(error => console.error("[autopost]", error));
setTimeout(tick, 15_000);
setInterval(tick, 60_000);
