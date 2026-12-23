import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");

test("架构说明文档包含 Mermaid 架构图", () => {
  const docPath = path.join(repoRoot, "docs", "architecture.md");
  assert.equal(fs.existsSync(docPath), true, "缺少 docs/architecture.md");
  const content = fs.readFileSync(docPath, "utf8");
  assert.match(content, /```mermaid/, "缺少 Mermaid 代码块");
  assert.match(content, /flowchart\s+(TB|TD|LR|RL|BT)/, "缺少 Mermaid 流程图声明");
  assert.match(content, /Client[\s\S]*App[\s\S]*Data/, "缺少客户端、应用层与数据层");
});

test("README 提供架构说明文档入口", () => {
  const readme = fs.readFileSync(path.join(repoRoot, "README.md"), "utf8");
  assert.match(readme, /\[[^\]]*架构[^\]]*\]\(docs\/architecture\.md\)/);
});
