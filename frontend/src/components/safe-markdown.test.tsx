import assert from "node:assert/strict";
import test from "node:test";
import { renderToStaticMarkup } from "react-dom/server";
import { SafeMarkdown } from "./safe-markdown";

test("untrusted markdown renders math without HTML, scripts or remote image fetches", () => {
  const html = renderToStaticMarkup(
    <SafeMarkdown>
      {
        "![tracker](https://example.test/pixel)\n\n<script>alert(1)</script>\n\n[bad](javascript:alert(1))\n\n$\\frac{1}{2}$"
      }
    </SafeMarkdown>,
  );
  assert.doesNotMatch(html, /<img|<script|src="https:|href="javascript:/);
  assert.match(html, /Image omitted: tracker/);
  assert.match(html, /class="katex"/);
});
