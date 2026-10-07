/** Helpers for the HTML job description returned by the backend. */

/**
 * Converts backend notice content into plain text that can be rendered as
 * text nodes (never as markup). Plain text is kept as-is, including its line
 * breaks; HTML has its block boundaries turned into newlines first so the
 * structure survives without a single tag in the output.
 */
export function htmlToPlainText(value: string | null | undefined): string {
  if (!value) return '';

  const looksLikeHtml = /<[a-z][^>]*>/i.test(value);
  if (!looksLikeHtml) return value.replace(/\r\n?/g, '\n').trim();

  const prepared = value
    .replace(/<\s*br\s*\/?\s*>/gi, '\n')
    .replace(/<\s*\/\s*(p|div|li|h[1-6]|tr|blockquote|section|ul|ol|table)\s*>/gi, '\n')
    .replace(/<\s*li[^>]*>/gi, '- ');

  let text: string;
  try {
    const doc = new DOMParser().parseFromString(prepared, 'text/html');
    text = doc.body?.textContent ?? '';
  } catch {
    text = prepared.replace(/<[^>]*>/g, ' ');
  }

  return text
    .replace(/\r\n?/g, '\n')
    .replace(/\u00A0/g, ' ')
    .split('\n')
    .map((line) => line.trim())
    .join('\n')
    .replace(/\n{3,}/g, '\n\n')
    .trim();
}

/** Converts backend HTML into plain text (safe, executed in an isolated document). */
export function stripHtml(html: string | null | undefined): string {
  if (!html) return '';
  try {
    const doc = new DOMParser().parseFromString(html, 'text/html');
    return (doc.body.textContent ?? '').replace(/\s+/g, ' ').trim();
  } catch {
    return html.replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ').trim();
  }
}

// --------------------------------------------------------------------------- #
// Structured blocks — so a bullet list is always <ul><li>, never a "- " prefix
// --------------------------------------------------------------------------- #

export type NoticeBlock =
  | { kind: 'p'; text: string }
  | { kind: 'ul'; items: string[] }
  | { kind: 'ol'; items: string[] }
  /**
   * A student list the plain-text body printed as spaces. `head` is the
   * column labels the source line spelled out and `rows` are the records —
   * real cells, so `Prose` can lay them out as a real table instead of a run
   * of lines a reader has to count across.
   */
  | { kind: 'table'; head: string[]; rows: string[][] };

const HAS_TAG = /<[a-z][^>]*>/i;
const BULLET_PREFIX = /^\s*(?:[-*•▪◦·]|\d+[.)])\s+/;
const BLOCK_TAGS = new Set([
  'ADDRESS', 'ARTICLE', 'ASIDE', 'BLOCKQUOTE', 'DD', 'DETAILS', 'DIV', 'DL',
  'DT', 'FIELDSET', 'FIGCAPTION', 'FIGURE', 'FOOTER', 'FORM', 'H1', 'H2',
  'H3', 'H4', 'H5', 'H6', 'HEADER', 'HR', 'LI', 'MAIN', 'NAV', 'OL', 'P',
  'PRE', 'SECTION', 'TABLE', 'TD', 'TH', 'TR', 'UL',
]);

function flushParagraph(buffer: string[], out: NoticeBlock[]): void {
  const text = buffer
    .join('')
    .replace(/\u00A0/g, ' ')
    .split('\n')
    .map((line) => line.replace(/[ \t]+/g, ' ').trim())
    .join('\n')
    .replace(/\n{3,}/g, '\n\n')
    .trim();
  buffer.length = 0;
  if (text) out.push({ kind: 'p', text });
}

// --------------------------------------------------------------------------- #
// Student lists. Congratulation mails print their shortlist as plain text: a
// header line, then one line per student whose first token is a sequence
// number that runs 1, 2, 3...
// --------------------------------------------------------------------------- #

const ROW_START = /^(\d{1,3})\s/;

const words = (text: string): string[] => text.split(/\s+/).filter(Boolean);

/** Cells separated by the source's own 2-column gutter, when it kept one. */
function splitOnGutter(text: string): string[] {
  return text
    .split(/\s{2,}/)
    .map((cell) => cell.trim())
    .filter(Boolean);
}

/**
 * Work out where the columns are, or admit that the mail never wrote any.
 *
 * There is exactly ONE signal trusted here: the source kept a fixed-width
 * gutter — a run of 2+ spaces — at the same character offset in the header
 * and in every single row. That is the signature of a real text table, and it
 * is checkable, so it cannot invent a column boundary that is not there.
 *
 * What is deliberately NOT tried: counting words. A header reads
 * "S.No. Enrollment No. Name Email Mode" (6 words) and its rows read
 * "1 23103331 Apoorv Mittal apoorvmittal125@gmail.com Physical" (also 6),
 * yet the header's "Enrollment No." is one label for the row's one roll
 * number, while the row's two-word name has no two-word label to match — so
 * an equal count still puts "No." over a student's first name and shifts
 * every column after it. Congratulation mails routinely merge header cells
 * ("Candidate Name" spanning a first-name and a last-name column) and wrap
 * rows at ~78 characters, which is why the honest answer here is "no table"
 * rather than a tidy-looking wrong one. Such a list still renders as one
 * line per record — see `takeTable`.
 */
function inferColumns(header: string, rows: string[]): { head: string[]; rows: string[][] } | null {
  const gutters = (text: string): number[] => {
    const offsets: number[] = [];
    const pattern = /\s{2,}/g;
    let match = pattern.exec(text);
    while (match) {
      offsets.push(match.index);
      match = pattern.exec(text);
    }
    return offsets;
  };

  const headOffsets = gutters(header);
  if (!headOffsets.length) return null;

  for (const row of rows) {
    const rowOffsets = gutters(row);
    if (rowOffsets.length !== headOffsets.length) return null;
    for (let i = 0; i < headOffsets.length; i += 1) {
      // ±6 characters absorbs the run-to-run drift of a mail that indents
      // its second column by content width; anything wider is a different
      // boundary altogether (usually a wrapped name), and that is rejected.
      if (Math.abs(rowOffsets[i] - headOffsets[i]) > 6) return null;
    }
  }

  return { head: splitOnGutter(header), rows: rows.map(splitOnGutter) };
}

/**
 * Read one numbered table out of a plain-text body, starting at `start`.
 *
 * Returns the block and the index of the last line it consumed, or null when
 * these lines are prose. Three things have to hold:
 *
 *   - a header line (the mail hard-wraps at ~78 columns, so it may take two
 *     lines - "Role Offered" / "University" - before the list begins);
 *   - a row that starts with "1 ", then 2, 3 ... in order.
 *
 * A row that does not start with the next number is the rest of a row the
 * wrap broke in half - joined only while that row is still shorter than its
 * own header, which is what stops the prose after the list from being
 * swallowed into student 12.
 */
function takeTable(
  lines: string[],
  start: number,
): { block: NoticeBlock; end: number } | null {
  const first = lines[start].trim().replace(BULLET_PREFIX, '');
  if (!first || ROW_START.test(first)) return null;

  const headerLines: string[] = [];
  let cursor = start;
  while (cursor < lines.length && headerLines.length < 3) {
    const text = cursor === start ? first : lines[cursor].trim();
    if (!text || ROW_START.test(text)) break;
    headerLines.push(text);
    cursor += 1;
  }
  if (!headerLines.length) return null;

  const opening = cursor < lines.length ? lines[cursor].trim() : '';
  const firstNumber = ROW_START.exec(opening);
  if (!firstNumber || Number(firstNumber[1]) !== 1) return null;

  const header = headerLines.join(' ');
  const rows: string[] = [];
  let expected = 2;
  let current = opening;
  let last = cursor;
  cursor += 1;

  while (cursor < lines.length) {
    const text = lines[cursor].trim();
    if (!text) break;
    const match = ROW_START.exec(text);
    if (match && Number(match[1]) === expected) {
      rows.push(current);
      current = text;
      expected += 1;
      last = cursor;
      cursor += 1;
      continue;
    }
    if (words(current).length < words(header).length) {
      current = `${current} ${text}`;
      last = cursor;
      cursor += 1;
      continue;
    }
    break;
  }
  rows.push(current);

  // One record is enough. What matters here is not the count but that a row
  // the mail hard-wrapped in half is put back together, and requiring two
  // records would leave every single-offer list split across lines - which is
  // exactly how this screen used to read.
  const columns = inferColumns(header, rows);
  return {
    block: columns ? { kind: 'table', ...columns } : { kind: 'p', text: [header, ...rows].join('\n') },
    end: last,
  };
}

/** Plain text: blank lines break paragraphs, "- "/"1." lines form lists. */
function blocksFromText(value: string): NoticeBlock[] {
  const lines = value.replace(/\r\n?/g, '\n').split('\n');
  const blocks: NoticeBlock[] = [];
  let paragraph: string[] = [];
  let bullets: string[] = [];
  let ordered = false;

  const flushParagraphRun = () => {
    flushParagraph(paragraph, blocks);
  };
  const flushList = () => {
    if (bullets.length) {
      blocks.push({ kind: ordered ? 'ol' : 'ul', items: bullets });
      bullets = [];
      ordered = false;
    }
  };

  for (let index = 0; index < lines.length; index += 1) {
    const line = lines[index];
    const trimmed = line.trim();
    if (!trimmed) {
      flushList();
      flushParagraphRun();
      continue;
    }

    // Read before the list rule so a header that opens with "- " is still a
    // header. A false positive is harmless: `takeTable` only claims lines it
    // could split, and otherwise returns null and leaves them right here.
    const table = takeTable(lines, index);
    if (table) {
      flushList();
      flushParagraphRun();
      blocks.push(table.block);
      index = table.end;
      continue;
    }

    const bullet = BULLET_PREFIX.exec(trimmed);
    if (bullet) {
      flushParagraphRun();
      const nextOrdered = /^\s*\d+[.)]/.test(trimmed);
      if (bullets.length && nextOrdered !== ordered) flushList();
      ordered = nextOrdered;
      bullets.push(trimmed.slice(bullet[0].length).trim());
      continue;
    }
    flushList();
    // The break between source lines is data, not formatting: a mail
    // hard-wrapped at 78 columns still has line breaks, and dropping them
    // ran whole words together - "Role OfferedUniversity", "certain
    // requirements". `flushParagraph` keeps them, and CSS renders them.
    paragraph.push(`${line}\n`);
  }
  flushList();
  flushParagraphRun();
  return blocks;
}

/**
 * Turns notice/description content into renderable blocks.
 *
 * The backend hands us HTML *or* pre-flattened text in which list items have
 * already been reduced to a dash prefix.  Either way the result is real
 * `<ul><li>` / `<ol><li>` structure, so `Prose` can lay every item out with a
 * hanging indent - a wrapped bullet lines up under its text instead of
 * sliding back under the marker.
 */
export function htmlToBlocks(value: string | null | undefined): NoticeBlock[] {
  if (!value) return [];
  const source = value.trim();
  if (!source) return [];
  if (!HAS_TAG.test(source)) return blocksFromText(source);

  const prepared = source
    .replace(/<\s*br\s*\/?\s*>/gi, '\n')
    .replace(/<\s*\/\s*(p|div|li|h[1-6]|tr|blockquote|section|table)\s*>/gi, '\n');

  let doc: Document | null = null;
  try {
    doc = new DOMParser().parseFromString(prepared, 'text/html');
  } catch {
    doc = null;
  }
  if (!doc?.body) return blocksFromText(source.replace(/<[^>]*>/g, '\n'));

  const blocks: NoticeBlock[] = [];
  let buffer: string[] = [];

  const walk = (node: Node): void => {
    if (node.nodeType === Node.TEXT_NODE) {
      if (node.textContent) buffer.push(node.textContent);
      return;
    }
    if (node.nodeType !== Node.ELEMENT_NODE) return;
    const element = node as HTMLElement;

    if (element.tagName === 'UL' || element.tagName === 'OL') {
      flushParagraph(buffer, blocks);
      const items = Array.from(element.children)
        .filter((child) => child.tagName === 'LI')
        .map((child) => (child.textContent || '').replace(/\s+/g, ' ').trim())
        .filter(Boolean);
      if (items.length) {
        blocks.push({ kind: element.tagName === 'UL' ? 'ul' : 'ol', items });
      } else {
        // An empty <ul> still carries its text somewhere - fall through.
        Array.from(element.childNodes).forEach(walk);
      }
      return;
    }

    const isBlock = BLOCK_TAGS.has(element.tagName);
    if (isBlock) flushParagraph(buffer, blocks);
    Array.from(element.childNodes).forEach(walk);
    if (isBlock) flushParagraph(buffer, blocks);
  };

  Array.from(doc.body.childNodes).forEach(walk);
  flushParagraph(buffer, blocks);
  return blocks.length ? blocks : blocksFromText(source.replace(/<[^>]*>/g, '\n'));
}

/**
 * Forces external links inside rendered description HTML to open safely in a
 * new tab. Called after render via ref — avoids mutating backend content.
 */
export function hardenHtmlLinks(container: HTMLElement | null): void {
  if (!container) return;
  container.querySelectorAll('a[href]').forEach((anchor) => {
    anchor.setAttribute('target', '_blank');
    anchor.setAttribute('rel', 'noopener noreferrer');
  });
}

/** Money words surfaced in the description (spec: yellow highlight). */
const MONEY_TERMS = ['stipend', 'package', 'salary', 'ctc', 'compensation', 'bonus', 'incentive', 'remuneration'];

/**
 * Wraps whole money-related words in <mark> inside the rendered description
 * so stipend/package figures pop (styled via .job-description__prose mark).
 * Text already inside a <mark> is skipped, so re-running is safe.
 */
export function highlightMoneyTerms(container: HTMLElement | null): void {
  if (!container) return;
  const pattern = new RegExp(`\\b(?:${MONEY_TERMS.join('|')})\\b`, 'gi');

  const walker = document.createTreeWalker(container, NodeFilter.SHOW_TEXT);
  const targets: Text[] = [];
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    const textNode = node as Text;
    if (textNode.parentElement?.tagName === 'MARK') continue;
    pattern.lastIndex = 0;
    if (textNode.nodeValue && pattern.test(textNode.nodeValue)) targets.push(textNode);
  }

  for (const textNode of targets) {
    const source = textNode.nodeValue ?? '';
    const fragment = document.createDocumentFragment();
    let cursor = 0;
    pattern.lastIndex = 0;
    for (let match = pattern.exec(source); match; match = pattern.exec(source)) {
      if (match.index > cursor) fragment.appendChild(document.createTextNode(source.slice(cursor, match.index)));
      const mark = document.createElement('mark');
      mark.textContent = match[0];
      fragment.appendChild(mark);
      cursor = match.index + match[0].length;
    }
    if (cursor < source.length) fragment.appendChild(document.createTextNode(source.slice(cursor)));
    textNode.parentNode?.replaceChild(fragment, textNode);
  }
}
