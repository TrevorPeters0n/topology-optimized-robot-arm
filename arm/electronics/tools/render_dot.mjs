// usage: node render_dot.mjs in.gv out.svg
import fs from "fs"; import { instance } from "@viz-js/viz";
const viz = await instance(); fs.writeFileSync(process.argv[3], viz.renderString(fs.readFileSync(process.argv[2], "utf8"), { format: "svg", engine: "dot" }));
