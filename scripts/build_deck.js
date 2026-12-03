/**
 * Chain of Command — SEED Hackathon 2026 pitch deck.
 *
 * Design decisions, and why:
 *
 * - No cards. A deck about verification should not put every idea in an
 *   identical rounded box; that is the shape of a generated dashboard, not an
 *   argument. Structure comes from hairlines, indentation and type size.
 * - No accent stripe. The motif is a 2px vertical rule that marks a verified
 *   block (green) or a rejected one (rust). It recurs because the product's own
 *   unit of work is a claim paired with its evidence.
 * - Asymmetry. Columns are 5/7 or 7/5, never three equal thirds.
 * - One dark slide, at the product screenshot, so the deck has a rhythm.
 * - Numbers are typography, not tiles.
 *
 * Every figure is measured from the running system.
 */

const path = require("path");
const pptxgen = require("c:/Users/gargp/.copilot/skills/pptx/node_modules/pptxgenjs");
const { applyTheme } = require("c:/Users/gargp/.copilot/skills/pptx/scripts/apply_theme.js");

const OUT = path.join(__dirname, "..", "artifacts", "slides", "chain-of-command-deck.pptx");
const SHOT = path.join(__dirname, "..", "artifacts", "shots", "claims-band.png");

const THEME = {
  name: "Chain of Command",
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "14161A",
    lt1: "FBFAF7",
    dk2: "4A5058",
    lt2: "F1EFE9",
    accent1: "1A6B58",
    accent2: "A8442A",
    accent3: "8A9099",
    accent4: "DCD9D2",
    accent5: "E8E5DE",
    accent6: "2A2E34",
    hlink: "1A6B58",
    folHlink: "1A6B58",
  },
};

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";
pres.author = "Team #29 Utopians";
pres.company = "SEED Hackathon 2026";
pres.title = "Chain of Command";
pres.subject = "A self-assembling agent team that shows its evidence";

const C = pres.SchemeColor;
const W = 13.333;
const M = 0.95;
const CW = W - M * 2;

const HEAD = THEME.headFontFace;
const BODY = THEME.bodyFontFace;
const MONO = "Courier New";

// ---------------------------------------------------------------- layouts
function frame(name, opts = {}) {
  pres.defineSlideMaster({
    title: name,
    background: { color: C.background1 },
    objects: [
      {
        text: {
          text: "Chain of Command  ·  SEED Hackathon 2026  ·  Team #29 Utopians",
          options: {
            x: M, y: 6.98, w: CW - 1.4, h: 0.26,
            fontFace: BODY, fontSize: 8.5, color: C.accent3,
            margin: 0, valign: "middle", charSpacing: 0.6,
          },
        },
      },
    ],
    slideNumber: { x: W - M - 0.3, y: 6.98, w: 0.3, h: 0.26, color: C.accent3, fontSize: 8.5 },
    ...opts,
  });
}

frame("title");
frame("content");
frame("dark", { background: { color: "14161A" } });

// ---------------------------------------------------------------- helpers
function rule(slide, x, y, w, color, weight = 1) {
  slide.addShape(pres.ShapeType.line, {
    x, y, w, h: 0,
    line: { color: color || C.accent4, width: weight },
  });
}

function vrule(slide, x, y, h, color, weight = 2.5) {
  slide.addShape(pres.ShapeType.line, {
    x, y, w: 0, h,
    line: { color, width: weight },
  });
}

function eyebrow(slide, text, x, y, w, color) {
  slide.addText(text, {
    x, y, w, h: 0.24,
    fontFace: BODY, fontSize: 9, bold: true,
    color: color || C.accent3, margin: 0, valign: "middle", charSpacing: 1.6,
  });
}

function title(slide, text, y = 0.72) {
  slide.addText(text, {
    x: M, y, w: CW, h: 0.78,
    fontFace: HEAD, fontSize: 33, bold: true,
    color: C.text1, margin: 0, valign: "middle",
  });
}

// ================================================================ 1 TITLE
{
  const s = pres.addSlide({ masterName: "title" });

  eyebrow(s, "SEED HACKATHON 2026  ·  BRIEF 02  ·  MULTI-AGENT SYSTEMS", M, 1.28, 8.0);

  s.addText("Chain of Command", {
    x: M, y: 1.72, w: 9.4, h: 1.5,
    fontFace: HEAD, fontSize: 66, bold: true,
    color: C.text1, margin: 0, valign: "middle",
  });

  s.addText(
    "One prompt goes in. A team is built for it, the work is checked, and the answer comes back with a source behind every claim.",
    {
      x: M, y: 3.42, w: 7.4, h: 1.15,
      fontFace: BODY, fontSize: 16, color: C.text2,
      margin: 0, valign: "top", lineSpacingMultiple: 1.35,
    }
  );

  rule(s, M, 4.95, 7.4);

  s.addText("Team #29 Utopians  ·  Pratham Agarwal, Gaurab Samadder, Santanu Shaw", {
    x: M, y: 5.12, w: 7.4, h: 0.3,
    fontFace: BODY, fontSize: 11, color: C.accent3,
    margin: 0, valign: "middle",
  });

  // Counterweight: the one number that matters, as type, not a tile.
  s.addText("0", {
    x: 9.55, y: 2.35, w: 2.85, h: 2.0,
    fontFace: HEAD, fontSize: 132, bold: true,
    color: C.accent1, margin: 0, align: "right", valign: "middle",
  });
  rule(s, 9.55, 4.42, 2.85, C.accent1, 2);
  s.addText("keys a judge needs", {
    x: 9.55, y: 4.56, w: 2.85, h: 0.3,
    fontFace: BODY, fontSize: 11, color: C.accent3,
    margin: 0, align: "right", valign: "middle",
  });
}

// ================================================================ 2 PROBLEM
{
  const s = pres.addSlide({ masterName: "content" });

  // Asymmetric: a narrow statement column, a wide evidence column.
  const lw = 4.15;
  const rx = M + lw + 0.85;
  const rw = CW - lw - 0.85;

  eyebrow(s, "THE PROBLEM", M, 1.55, lw);
  s.addText("One agent, three ways to fail", {
    x: M, y: 1.88, w: lw, h: 1.5,
    fontFace: HEAD, fontSize: 30, bold: true,
    color: C.text1, margin: 0, valign: "top", lineSpacingMultiple: 1.1,
  });
  s.addText(
    "The third one is the dangerous one, because nothing in the output marks it.",
    {
      x: M, y: 3.62, w: lw, h: 1.0,
      fontFace: BODY, fontSize: 13, italic: true, color: C.text2,
      margin: 0, valign: "top", lineSpacingMultiple: 1.35,
    }
  );

  const items = [
    ["01", "It forgets", "A decision from paragraph one is reversed by paragraph four.", C.accent3],
    ["02", "It contradicts itself", "Two sections disagree about the same number.", C.accent3],
    ["03", "It guesses, confidently", "An invented figure reads exactly like a sourced one.", C.accent2],
  ];
  let y = 1.55;
  items.forEach(([n, head, body, tone], i) => {
    const last = i === items.length - 1;
    s.addText(n, {
      x: rx, y, w: 0.5, h: 0.3,
      fontFace: MONO, fontSize: 11, bold: true,
      color: last ? tone : C.accent3, margin: 0, valign: "middle",
    });
    s.addText(head, {
      x: rx + 0.62, y: y - 0.04, w: rw - 0.62, h: 0.38,
      fontFace: BODY, fontSize: 17, bold: true,
      color: last ? C.accent2 : C.text1, margin: 0, valign: "middle",
    });
    s.addText(body, {
      x: rx + 0.62, y: y + 0.36, w: rw - 0.62, h: 0.62,
      fontFace: BODY, fontSize: 12.5, color: C.text2,
      margin: 0, valign: "top", lineSpacingMultiple: 1.3,
    });
    y += 1.62;
    if (!last) rule(s, rx, y - 0.28, rw);
  });
}

// ================================================================ 3 SOLUTION
{
  const s = pres.addSlide({ masterName: "content" });

  eyebrow(s, "THE SOLUTION", M, 1.55, CW);
  title(s, "The team builds itself", 1.88);

  // A timeline on one rule, not five boxes.
  const ty = 4.15;
  rule(s, M, ty, CW, C.accent4, 1.5);

  const steps = [
    ["01", "Planner", "Prompt becomes a dependency graph"],
    ["02", "Agent factory", "Specialists created at run time"],
    ["03", "Workers", "Run in parallel, message each other"],
    ["04", "Reviewers", "Reject a claim, send it back"],
    ["05", "Synthesis", "Accepted claims only"],
  ];
  const colW = CW / 5;
  steps.forEach(([n, head, body], i) => {
    const x = M + i * colW;
    s.addShape(pres.ShapeType.ellipse, {
      x: x - 0.055, y: ty - 0.055, w: 0.11, h: 0.11,
      fill: { color: i === 4 ? C.accent1 : C.background1 },
      line: { color: C.accent1, width: 1.5 },
    });
    s.addText(n, {
      x, y: ty - 0.62, w: colW - 0.3, h: 0.26,
      fontFace: MONO, fontSize: 10, bold: true,
      color: C.accent1, margin: 0, valign: "middle",
    });
    s.addText(head, {
      x, y: ty + 0.24, w: colW - 0.3, h: 0.34,
      fontFace: BODY, fontSize: 14.5, bold: true,
      color: C.text1, margin: 0, valign: "middle",
    });
    s.addText(body, {
      x, y: ty + 0.62, w: colW - 0.32, h: 0.9,
      fontFace: BODY, fontSize: 11.5, color: C.text2,
      margin: 0, valign: "top", lineSpacingMultiple: 1.3,
    });
  });

  rule(s, M, 5.95, CW);
  s.addText(
    "No medical agent, no travel agent, no finance agent in the codebase. The roles come from the prompt.",
    {
      x: M, y: 6.11, w: CW, h: 0.4,
      fontFace: BODY, fontSize: 13, italic: true, color: C.text2,
      margin: 0, valign: "middle",
    }
  );
}

// ================================================================ 4 CLAIM ANATOMY
{
  const s = pres.addSlide({ masterName: "content" });

  eyebrow(s, "THE APPROACH", M, 1.55, CW);
  title(s, "A claim is only accepted with its evidence", 1.88);

  const lw = 6.55;
  const rx = M + lw + 0.75;
  const rw = CW - lw - 0.75;

  // left: the claim, marked by the green rule (the deck's motif)
  vrule(s, M, 2.95, 2.35, C.accent1);
  s.addText("ACCEPTED  ·  SOURCED FACT", {
    x: M + 0.28, y: 2.95, w: lw - 0.28, h: 0.26,
    fontFace: BODY, fontSize: 9, bold: true,
    color: C.accent1, margin: 0, valign: "middle", charSpacing: 1.4,
  });
  s.addText(
    "A Bloom filter is a space-efficient probabilistic data structure used to test whether an element is a member of a set.",
    {
      x: M + 0.28, y: 3.31, w: lw - 0.28, h: 1.15,
      fontFace: HEAD, fontSize: 19, color: C.text1,
      margin: 0, valign: "top", lineSpacingMultiple: 1.3,
    }
  );
  s.addText("en.wikipedia.org/wiki/Bloom_filter", {
    x: M + 0.28, y: 4.65, w: lw - 0.28, h: 0.28,
    fontFace: MONO, fontSize: 10, color: C.accent3,
    margin: 0, valign: "middle",
  });

  // right: the evidence, quieter
  s.addText("THE STORED PASSAGE IT POINTS AT", {
    x: rx, y: 2.95, w: rw, h: 0.26,
    fontFace: BODY, fontSize: 9, bold: true,
    color: C.accent3, margin: 0, valign: "middle", charSpacing: 1.4,
  });
  s.addText(
    "In computing, a Bloom filter is a space-efficient probabilistic data structure, conceived by Burton Howard Bloom in 1970, that is used to test whether an element is a member of a set.",
    {
      x: rx, y: 3.31, w: rw, h: 1.5,
      fontFace: BODY, fontSize: 12.5, color: C.text2,
      margin: 0, valign: "top", lineSpacingMultiple: 1.4,
    }
  );

  rule(s, M, 5.72, CW);
  s.addText(
    "A URL on its own is never evidence. The data model refuses to build a passage with an empty excerpt, so a citation that looks valid cannot exist.",
    {
      x: M, y: 5.88, w: CW, h: 0.7,
      fontFace: BODY, fontSize: 13, italic: true, color: C.text2,
      margin: 0, valign: "top", lineSpacingMultiple: 1.35,
    }
  );
}

// ================================================================ 5 REJECT / REPAIR
{
  const s = pres.addSlide({ masterName: "content" });

  eyebrow(s, "THE APPROACH", M, 1.55, CW);
  title(s, "When a claim fails, only that claim goes back", 1.88);

  // Stacked, because it is a sequence: rejected, then repaired.
  vrule(s, M, 2.95, 1.28, C.accent2);
  s.addText("REJECTED", {
    x: M + 0.28, y: 2.95, w: 3.0, h: 0.26,
    fontFace: BODY, fontSize: 9, bold: true,
    color: C.accent2, margin: 0, valign: "middle", charSpacing: 1.4,
  });
  s.addText("“The measured improvement was 47 percent.”", {
    x: M + 0.28, y: 3.25, w: 6.2, h: 0.42,
    fontFace: HEAD, fontSize: 19, color: C.text1, margin: 0, valign: "middle",
  });
  s.addText(
    [
      { text: "untraceable_number", options: { fontFace: MONO, color: C.accent2, bold: true } },
      { text: "  —  47 appears in none of the evidence attached to it.", options: { color: C.text2 } },
    ],
    {
      x: M + 0.28, y: 3.73, w: 6.2, h: 0.4,
      fontFace: BODY, fontSize: 12, margin: 0, valign: "middle",
    }
  );

  s.addText("sent back to the agent that wrote it", {
    x: 7.6, y: 3.55, w: 4.7, h: 0.3,
    fontFace: BODY, fontSize: 11, italic: true, color: C.accent3,
    margin: 0, align: "right", valign: "middle",
  });

  vrule(s, M, 4.55, 1.28, C.accent1);
  s.addText("REPAIRED", {
    x: M + 0.28, y: 4.55, w: 3.0, h: 0.26,
    fontFace: BODY, fontSize: 9, bold: true,
    color: C.accent1, margin: 0, valign: "middle", charSpacing: 1.4,
  });
  s.addText("“The measured improvement was 12 percent.”", {
    x: M + 0.28, y: 4.85, w: 6.2, h: 0.42,
    fontFace: HEAD, fontSize: 19, color: C.text1, margin: 0, valign: "middle",
  });
  s.addText(
    [
      { text: 'calc="12 = 3 / 25 * 100"', options: { fontFace: MONO, color: C.accent1, bold: true } },
      { text: ", with the inputs stored.", options: { color: C.text2 } },
    ],
    {
      x: M + 0.28, y: 5.33, w: 6.2, h: 0.4,
      fontFace: BODY, fontSize: 12, margin: 0, valign: "middle",
    }
  );

  rule(s, M, 5.95, CW);
  s.addText(
    "The reviewer did not rewrite the answer. It rejected one claim and sent it back to the agent responsible. The rest of the work survived.",
    {
      x: M, y: 6.11, w: CW, h: 0.7,
      fontFace: BODY, fontSize: 13, italic: true, color: C.text2,
      margin: 0, valign: "top", lineSpacingMultiple: 1.35,
    }
  );
}

// ================================================================ 6 IMPACT
{
  const s = pres.addSlide({ masterName: "content" });

  eyebrow(s, "THE IMPACT", M, 1.55, CW);
  title(s, "Measured, not estimated", 1.88);

  // Left: three numbers as typography, separated by rules. No tiles.
  const lw = 6.3;
  const big = [
    ["18", "MCP tools on the public endpoint"],
    ["141", "automated tests passing"],
    ["47/47", "submission checks against the live URL"],
  ];
  let y = 2.95;
  big.forEach(([n, k], i) => {
    s.addText(n, {
      x: M, y, w: 2.5, h: 0.95,
      fontFace: HEAD, fontSize: 46, bold: true,
      color: C.text1, margin: 0, valign: "middle",
    });
    s.addText(k, {
      x: M + 2.65, y: y + 0.18, w: lw - 2.65, h: 0.6,
      fontFace: BODY, fontSize: 12.5, color: C.text2,
      margin: 0, valign: "middle", lineSpacingMultiple: 1.25,
    });
    y += 1.28;
    if (i < big.length - 1) rule(s, M, y - 0.14, lw);
  });

  // Right: the run itself, as a compact table.
  const rx = M + lw + 0.9;
  const rw = CW - lw - 0.9;
  s.addText("ONE LIVE RUN", {
    x: rx, y: 2.95, w: rw, h: 0.26,
    fontFace: BODY, fontSize: 9, bold: true,
    color: C.accent3, margin: 0, valign: "middle", charSpacing: 1.4,
  });
  const rows = [
    ["agents created", "2"],
    ["tool calls", "10"],
    ["claims accepted", "2 / 2"],
    ["review rounds", "1"],
    ["wall clock", "0.75 s"],
    ["keys required", "0"],
  ];
  let ry = 3.31;
  rows.forEach(([k, v], i) => {
    s.addText(k, {
      x: rx, y: ry, w: rw - 1.1, h: 0.34,
      fontFace: BODY, fontSize: 12, color: C.text2,
      margin: 0, valign: "middle",
    });
    s.addText(v, {
      x: rx + rw - 1.1, y: ry, w: 1.1, h: 0.34,
      fontFace: MONO, fontSize: 12, bold: true,
      color: i === rows.length - 1 ? C.accent1 : C.text1,
      margin: 0, align: "right", valign: "middle",
    });
    ry += 0.46;
    if (i < rows.length - 1) rule(s, rx, ry - 0.04, rw, C.accent5);
  });

  s.addText("keyless profile — real retrieved sources, no model key", {
    x: rx, y: ry + 0.12, w: rw, h: 0.3,
    fontFace: BODY, fontSize: 10, italic: true, color: C.accent3,
    margin: 0, valign: "middle",
  });
}

// ================================================================ 7 PRODUCT (dark)
{
  const s = pres.addSlide({ masterName: "dark" });

  s.addText("THE PRODUCT", {
    x: M, y: 0.72, w: CW, h: 0.26,
    fontFace: BODY, fontSize: 9, bold: true,
    color: "8A9099", margin: 0, valign: "middle", charSpacing: 1.6,
  });
  s.addText("This is the actual product", {
    x: M, y: 1.02, w: CW, h: 0.72,
    fontFace: HEAD, fontSize: 33, bold: true,
    color: "FBFAF7", margin: 0, valign: "middle",
  });

  const imgW = CW;
  const imgH = imgW / 3.914;
  s.addImage({ path: SHOT, x: M, y: 1.95, w: imgW, h: imgH });

  s.addText(
    [
      { text: "Rendered from the run store, not typed by hand.   ", options: { color: "8A9099" } },
      { text: "chain-of-command-sandy.vercel.app/mcp", options: { fontFace: MONO, color: "6FBF9F", bold: true } },
    ],
    {
      x: M, y: 1.95 + imgH + 0.34, w: CW, h: 0.34,
      fontFace: BODY, fontSize: 12, margin: 0, valign: "middle",
    }
  );
}

// ================================================================ 8 CLOSE
{
  const s = pres.addSlide({ masterName: "content" });

  eyebrow(s, "WHAT WE WOULD FIX NEXT", M, 1.55, CW);

  const items = [
    ["01", "Keyless is not a model", "It answers from retrieved sources and says when it found nothing. It will not match a frontier model on open reasoning."],
    ["02", "Contradiction is shallow", "Shared subject plus a disagreeing number. Real entailment is the next step."],
    ["03", "Grading needs a human", "The harness exists. The scores are the missing input."],
  ];
  let y = 2.0;
  items.forEach(([n, head, body], i) => {
    s.addText(n, {
      x: M, y, w: 0.5, h: 0.3,
      fontFace: MONO, fontSize: 11, bold: true,
      color: C.accent3, margin: 0, valign: "middle",
    });
    s.addText(head, {
      x: M + 0.62, y: y - 0.04, w: 3.6, h: 0.38,
      fontFace: BODY, fontSize: 16, bold: true,
      color: C.text1, margin: 0, valign: "middle",
    });
    s.addText(body, {
      x: M + 4.4, y: y - 0.04, w: CW - 4.4, h: 0.62,
      fontFace: BODY, fontSize: 12.5, color: C.text2,
      margin: 0, valign: "top", lineSpacingMultiple: 1.3,
    });
    y += 1.18;
    if (i < items.length - 1) rule(s, M, y - 0.24, CW);
  });

  rule(s, M, 5.42, CW, C.accent1, 2);
  s.addText("A team of agents is worth its cost only when its work can be checked.", {
    x: M, y: 5.65, w: CW, h: 1.0,
    fontFace: HEAD, fontSize: 27, bold: true,
    color: C.text1, margin: 0, valign: "top", lineSpacingMultiple: 1.2,
  });
}

// ---------------------------------------------------------------- write
(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
})();
