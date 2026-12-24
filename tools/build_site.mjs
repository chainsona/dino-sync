#!/usr/bin/env node
// Copy the shipped app next to the web emulator and list its files for the
// browser installer. The generated folder is ignored by git.
import { copyFileSync, cpSync, mkdirSync, readdirSync, rmSync, statSync, writeFileSync } from "node:fs";
import { join, relative, sep } from "node:path";

const source = join(process.cwd(), "app");
const target = join(process.cwd(), "site", "live", "app");

rmSync(target, { recursive: true, force: true });
mkdirSync(target, { recursive: true });
cpSync(source, target, { recursive: true });

const files = [];
function walk(dir) {
  for (const name of readdirSync(dir).sort()) {
    if (name === ".DS_Store") continue;
    const full = join(dir, name);
    if (statSync(full).isDirectory()) walk(full);
    else files.push(relative(target, full).split(sep).join("/"));
  }
}
walk(target);
writeFileSync(join(target, "files.json"), `${JSON.stringify(files, null, 2)}\n`);
mkdirSync(join(process.cwd(), "site", "assets"), { recursive: true });
copyFileSync(join(process.cwd(), "docs", "emulator", "two-badges.png"),
             join(process.cwd(), "site", "assets", "two-badges.png"));
console.log(`built site/live/app with ${files.length} app files`);
