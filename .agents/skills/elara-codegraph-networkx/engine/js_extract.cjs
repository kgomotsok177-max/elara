// Scope-aware JavaScript extractor for elara-codegraph-networkx (2026-12-06).
// Usage: node js_extract.cjs <file.js>  ->  {"functions": [...]} on stdout.
// Parses with esprima (a real AST: strings and comments can never become calls), tracks lexical scopes
// (function declarations hoist, var/let/const and params shadow), and emits per named function:
//   targets: [[id, "call"]]      a call whose callee identifier resolves to a function in scope
//            [[id, "may_call"]]  a function used as a value (onload = f, addEventListener(.., f), cb(f))
//            [["ext:name", "call"]] anything else (methods on other objects, globals, the platform)
// Anonymous functions (IIFEs, inline callbacks, object methods) run as part of their nearest named encloser,
// so their calls are attributed to it. The program body is '<module>', an entry: it runs when loaded.
'use strict';
const fs = require('fs');
const path = require('path');

function loadEsprima() {
  const tries = [process.env.ESPRIMA_PATH, 'esprima',
    path.join(process.env.APPDATA || '', 'npm', 'node_modules', 'openclaw', 'node_modules', 'esprima')];
  for (const t of tries) {
    if (!t) continue;
    try { return require(t); } catch (e) { /* next */ }
  }
  throw new Error('esprima not found (set ESPRIMA_PATH)');
}
// Parser order (2026-12-06): acorn (current ECMAScript: spread, optional catch, ?. and ??, class fields), installed in
// this engine folder; esprima 4 (stops at ES2017) only when acorn is absent. Both emit ESTree, so the walk is shared.
function loadAcorn() {
  for (const t of [path.join(__dirname, 'node_modules', 'acorn'), 'acorn']) {
    try { return require(t); } catch (e) { /* next */ }
  }
  return null;
}
const acorn = loadAcorn();

const file = process.argv[2];
const src = fs.readFileSync(file, 'utf8');
let ast;
if (acorn) {
  const opts = (sourceType) => ({ ecmaVersion: 'latest', sourceType, locations: true, allowHashBang: true,
    allowReturnOutsideFunction: sourceType === 'script' });
  try { ast = acorn.parse(src, opts('script')); }
  catch (e) { ast = acorn.parse(src, opts('module')); }
} else {
  const esprima = loadEsprima();
  try { ast = esprima.parseScript(src, { loc: true, tolerant: true }); }
  catch (e) { ast = esprima.parseModule(src, { loc: true, tolerant: true }); }
}
const PARSER = acorn ? 'acorn ' + acorn.version : 'esprima';
const P = file.replace(/\\/g, '/');

const fns = [];
const byNode = new WeakMap();
function newFn(qual, line, entry, reason) {
  const f = { id: P + '::' + qual, name: qual.split('.').pop(), qual, path: P, lineno: line, calls: [],
    targets: [], stmt_count: 0, is_entry: entry, entry_reason: reason, sec: [] };
  fns.push(f);
  return f;
}
const isFn = (n) => n && (n.type === 'FunctionExpression' || n.type === 'ArrowFunctionExpression');
const line = (n) => (n.loc ? n.loc.start.line : 1);

// Hoist the declarations of one scope body (a statement list) into a Map; create nodes for named functions.
function hoist(stmts, owner, scope) {
  const childQual = (name) => (owner.qual === '<module>' ? name : owner.qual + '.' + name);
  for (const s of stmts || []) {
    if (!s) continue;
    if (s.type === 'FunctionDeclaration' && s.id) {
      const f = newFn(uniq(childQual(s.id.name)), line(s), false, '');
      byNode.set(s, f);
      scope.set(s.id.name, f.id);
    } else if (s.type === 'VariableDeclaration') {
      for (const d of s.declarations) {
        if (d.id.type !== 'Identifier') continue;
        if (isFn(d.init)) {
          const f = newFn(uniq(childQual(d.id.name)), line(d), false, '');
          byNode.set(d.init, f);
          scope.set(d.id.name, f.id);
        } else if (!scope.has(d.id.name)) {
          scope.set(d.id.name, null); // a non-function binding shadows outer functions of that name
        }
      }
    } else if (s.type === 'ExportNamedDeclaration' || s.type === 'ExportDefaultDeclaration') {
      if (s.declaration) hoist([s.declaration], owner, scope);
    }
  }
}
const seenQual = new Map();
function uniq(q) {
  const n = (seenQual.get(q) || 0) + 1;
  seenQual.set(q, n);
  return n === 1 ? q : q + '#' + n;
}
function resolve(name, scopes) {
  for (let i = scopes.length - 1; i >= 0; i--) if (scopes[i].has(name)) return scopes[i].get(name);
  return undefined;
}
function bindPattern(p, scope) {
  if (!p) return;
  if (p.type === 'Identifier') scope.set(p.name, null);
  else if (p.type === 'AssignmentPattern') bindPattern(p.left, scope);
  else if (p.type === 'RestElement') bindPattern(p.argument, scope);
  else if (p.type === 'ArrayPattern') p.elements.forEach((e) => bindPattern(e, scope));
  else if (p.type === 'ObjectPattern') p.properties.forEach((pr) => bindPattern(pr.value || pr.argument, scope));
}

// Security facts (2026-12-06, OWASP Top 10:2025 A05 Injection / CWE-79, CWE-94, CWE-601). Each fact is
// {kind: 'sink'|'source'|'sanitizer', what, line, literal}. A sink whose value is a constant string carries
// literal=true and cannot carry taint; the security layer ignores it for flow but still counts it.
const isConst = (v) => !!v && (v.type === 'Literal' ||
  (v.type === 'TemplateLiteral' && v.expressions.length === 0) ||
  (v.type === 'BinaryExpression' && v.operator === '+' && isConst(v.left) && isConst(v.right)));
// An HTML value is safe when every dynamic part passes through an escaper (esc(x), escapeHtml(x), DOMPurify.sanitize(x)).
const SAFE_FN = /^(esc|escape|escapeHtml|escapeHTML|escHtml|escAttr|encodeURIComponent)$/;
const isSafeHtml = (v) => !!v && (isConst(v) ||
  (v.type === 'CallExpression' && ((v.callee.type === 'Identifier' && SAFE_FN.test(v.callee.name)) ||
    (v.callee.type === 'MemberExpression' && v.callee.object.type === 'Identifier' && v.callee.object.name === 'DOMPurify'))) ||
  (v.type === 'BinaryExpression' && v.operator === '+' && isSafeHtml(v.left) && isSafeHtml(v.right)) ||
  (v.type === 'TemplateLiteral' && v.expressions.every(isSafeHtml)));
const propName = (m) => (m && m.type === 'MemberExpression' && !m.computed && m.property.type === 'Identifier') ? m.property.name : null;
const objName = (m) => (m && m.type === 'MemberExpression' && m.object.type === 'Identifier') ? m.object.name : null;
function fact(owner, kind, what, node, literal) {
  owner.sec.push({ kind, what, line: line(node), literal: !!literal });
}
function secAssign(n, owner) {
  const p = propName(n.left);
  if (p === 'innerHTML' || p === 'outerHTML') fact(owner, 'sink', 'dom-html:' + p, n, isSafeHtml(n.right));
  else if ((n.left.type === 'Identifier' && n.left.name === 'location') || (objName(n.left) === 'location' && p === 'href') ||
           (p === 'location' && objName(n.left) === 'window')) fact(owner, 'sink', 'navigation:location', n, isConst(n.right));
  else if (p === 'textContent' || p === 'innerText') fact(owner, 'sanitizer', 'dom-text:' + p, n, true);
}
function secCall(n, owner) {
  const c = n.callee;
  const p = propName(c);
  const a0 = n.arguments[0];
  if (c.type === 'Identifier' && c.name === 'eval') fact(owner, 'sink', 'code:eval', n, isConst(a0));
  else if (n.type === 'NewExpression' && c.type === 'Identifier' && c.name === 'Function') fact(owner, 'sink', 'code:Function', n, n.arguments.every(isConst));
  else if (c.type === 'Identifier' && (c.name === 'setTimeout' || c.name === 'setInterval') && a0 && (a0.type === 'Literal' || a0.type === 'TemplateLiteral'))
    fact(owner, 'sink', 'code:' + c.name + '(string)', n, isConst(a0));
  else if (p === 'insertAdjacentHTML') fact(owner, 'sink', 'dom-html:insertAdjacentHTML', n, isSafeHtml(n.arguments[1]));
  else if ((p === 'write' || p === 'writeln') && objName(c) === 'document') fact(owner, 'sink', 'dom-html:document.' + p, n, n.arguments.every(isConst));
  else if (p === 'sanitize' && objName(c) === 'DOMPurify') fact(owner, 'sanitizer', 'DOMPurify.sanitize', n, true);
  else if (c.type === 'Identifier' && /^(encodeURIComponent|encodeURI)$/.test(c.name)) fact(owner, 'sanitizer', c.name, n, true);
  else if (c.type === 'Identifier' && /esc(ape)?(html|attr)?$/i.test(c.name)) fact(owner, 'sanitizer', 'escape:' + c.name, n, true);
  else if (n.type === 'NewExpression' && c.type === 'Identifier' && c.name === 'URLSearchParams') fact(owner, 'source', 'url:URLSearchParams', n, false);
  else if (p === 'addEventListener' && a0 && a0.type === 'Literal' && a0.value === 'message') fact(owner, 'source', 'postMessage:message', n, false);
}
function secRead(n, owner) {
  const p = propName(n), o = objName(n);
  if (o === 'location' && (p === 'hash' || p === 'search' || p === 'href')) fact(owner, 'source', 'url:location.' + p, n, false);
  else if (o === 'document' && (p === 'referrer' || p === 'URL' || p === 'documentURI')) fact(owner, 'source', 'url:document.' + p, n, false);
  else if (o === 'window' && p === 'name') fact(owner, 'source', 'window.name', n, false);
}

function enterFunction(fnNode, owner, scopes) {
  const named = byNode.get(fnNode);
  const me = named || owner; // anonymous functions run as part of their encloser
  const scope = new Map();
  fnNode.params.forEach((p) => bindPattern(p, scope));
  if (fnNode.id && fnNode.type === 'FunctionExpression' && !named) scope.set(fnNode.id.name, null);
  const body = fnNode.body.type === 'BlockStatement' ? fnNode.body.body : null;
  if (body) hoist(body, me, scope);
  scopes.push(scope);
  if (body) body.forEach((s) => walk(s, me, scopes));
  else walk(fnNode.body, me, scopes);
  scopes.pop();
}

function walk(n, owner, scopes) {
  if (!n || typeof n.type !== 'string') return;
  if (/Statement$|Declaration$/.test(n.type)) owner.stmt_count++;
  switch (n.type) {
    case 'FunctionDeclaration':
    case 'FunctionExpression':
    case 'ArrowFunctionExpression':
      return enterFunction(n, owner, scopes);
    case 'BlockStatement': {
      const scope = new Map();
      hoist(n.body, owner, scope);
      scopes.push(scope);
      n.body.forEach((s) => walk(s, owner, scopes));
      scopes.pop();
      return;
    }
    case 'VariableDeclarator':
      if (n.id.type !== 'Identifier') bindPattern(n.id, scopes[scopes.length - 1]);
      return walk(n.init, owner, scopes);
    case 'AssignmentExpression': {
      secAssign(n, owner);
      walk(n.left, owner, scopes);
      return walk(n.right, owner, scopes);
    }
    case 'CallExpression':
    case 'NewExpression': {
      const c = n.callee;
      secCall(n, owner);
      if (c.type === 'Identifier') {
        const t = resolve(c.name, scopes);
        owner.calls.push(c.name);
        owner.targets.push(t ? [t, 'call'] : ['ext:' + c.name, 'call']);
      } else if (c.type === 'MemberExpression' && !c.computed && c.property.type === 'Identifier') {
        owner.calls.push(c.property.name);
        owner.targets.push(['ext:' + c.property.name, 'call']);
        walk(c.object, owner, scopes);
      } else {
        walk(c, owner, scopes);
      }
      n.arguments.forEach((a) => walk(a, owner, scopes));
      return;
    }
    case 'Identifier': {
      const t = resolve(n.name, scopes);
      if (t) owner.targets.push([t, 'may_call']);
      return;
    }
    case 'MemberExpression':
      secRead(n, owner);
      walk(n.object, owner, scopes);
      if (n.computed) walk(n.property, owner, scopes);
      return;
    case 'Property':
    case 'MethodDefinition':
      if (n.computed) walk(n.key, owner, scopes);
      return walk(n.value, owner, scopes);
    case 'LabeledStatement':
      return walk(n.body, owner, scopes);
    case 'BreakStatement':
    case 'ContinueStatement':
      return;
    case 'CatchClause': {
      const scope = new Map();
      bindPattern(n.param, scope);
      scopes.push(scope);
      walk(n.body, owner, scopes);
      scopes.pop();
      return;
    }
    default:
      for (const k of Object.keys(n)) {
        if (k === 'loc' || k === 'range' || k === 'type') continue;
        const v = n[k];
        if (Array.isArray(v)) v.forEach((x) => walk(x, owner, scopes));
        else if (v && typeof v.type === 'string') walk(v, owner, scopes);
      }
  }
}

const mod = newFn('<module>', 1, true, 'module (runs when the script loads)');
const top = new Map();
hoist(ast.body, mod, top);
const scopes = [top];
ast.body.forEach((s) => walk(s, mod, scopes));
process.stdout.write(JSON.stringify({ functions: fns, parser: PARSER, parse_errors: (ast.errors || []).map(String) }));
