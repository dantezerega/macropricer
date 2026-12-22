// The view renderer must never pass raw HTML or script links through. SYNTHETIC input.
import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { ViewMarkdown, stripFrontMatter } from "@/components/ViewMarkdown";

const md = `---
meeting: 2027-01-27
status: paper   # comment
---

# SYNTHETIC heading

Text with **bold**, \`code\` and [a link](https://example.com).

<script>alert(1)</script>
[bad](javascript:alert(1))

- one
- two
<!-- hidden note -->`;

describe("view markdown", () => {
  it("reads front matter", () => {
    expect(stripFrontMatter(md).meta).toEqual({ meeting: "2027-01-27", status: "paper" });
  });
  it("renders a safe subset", () => {
    const html = renderToStaticMarkup(<ViewMarkdown markdown={md} />);
    expect(html).toContain("<h3>SYNTHETIC heading</h3>");
    expect(html).toContain("<strong>bold</strong>");
    expect(html).toContain('<a href="https://example.com" rel="nofollow noopener">a link</a>');
    expect(html).toContain("<li>two</li>");
    expect(html).not.toContain("<script>");
    expect(html).toContain("&lt;script&gt;");
    expect(html).not.toContain('href="javascript');
    expect(html).not.toContain("hidden note");
    expect(html).not.toContain("meeting:");
  });
});
