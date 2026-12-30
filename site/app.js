// Everything on this page comes from progress.json and scenes.json. Names, logins and authors were typed by strangers, so
// they only ever become text or a part of an address, never HTML.

const words = {
  en: {
    other: "中文", join: "How to take part", first: "First, these places", browse: "All objects", search: "Name", state: "State", category: "Category", scene: "Scene", triangles: "Triangles", sort: "Order",
    clear: "Clear filters", categories: "By category", people: "Who made it", person: "Name", made: "Made", reviewed: "Reviewed", textures: "Textures, the second stage",
    "textures-text": "Armor, weapons, horses, people, ground, plants and menus come after the scenes. This is how many pictures the game has of each.",
    legal: "Unofficial and not connected to TaleWorlds Entertainment. The boxes are drawn from the size of each object, next to a person of 1.75 m. Only finished work has a picture.",
    done: "Finished", review: "In review", claimed: "Being made", open: "Free", any: "All", all: "Show all", claim: "Claim", by: name => `by ${name}`,
    percent: (n, all) => `${n} of the ${all} objects that stand in scenes are remade`, found: n => `${n} ${n === "1" ? "object" : "objects"}`, more: n => `Show ${n} more`, rest: n => `${n} more`,
    placed: n => `placed ${n}×`, scenes: n => `in ${n} ${n === "1" ? "scene" : "scenes"}`, here: n => `${n}× here`, was: n => `original ${n}`, memory: n => `${n} MB video memory`, metres: "m", faces: n => `${n} triangles`, size: "wide × deep × high",
    "sort-placed": "Placed most often", "sort-name": "Name", "sort-small": "Smallest first", "sort-large": "Largest first", generated: when => `As of ${when}`, few: "up to 3,000", some: "3,000 – 10,000", many: "10,000 – 40,000", most: "more than 40,000",
  },
  zh: {
    other: "English", join: "怎样参与", first: "先做完这几处", browse: "全部物体", search: "名称", state: "状态", category: "分类", scene: "场景", triangles: "面数", sort: "排序",
    clear: "清除筛选", categories: "按分类", people: "谁做的", person: "名字", made: "做了", reviewed: "审了", textures: "贴图，第二阶段",
    "textures-text": "盔甲、武器、马、人、地面、植物和界面放在场景之后做。游戏里每一类有这么多张图。",
    legal: "非官方项目，和 TaleWorlds Entertainment 没有关系。方框是按每件物体的尺寸画的，旁边是 1.75 米高的人。只有做好的才有图片。",
    done: "已完成", review: "审查中", claimed: "有人在做", open: "等人认领", any: "全部", all: "全部列出", claim: "认领", by: name => name,
    percent: (n, all) => `场景里一共摆着 ${all} 件物体，其中 ${n} 件已经换新`, found: n => `${n} 种`, more: n => `再显示 ${n} 种`, rest: n => `还有 ${n} 种`,
    placed: n => `摆了 ${n} 个`, scenes: n => `在 ${n} 个场景里`, here: n => `这里有 ${n} 个`, was: n => `原来 ${n}`, memory: n => `占显存 ${n} MB`, metres: "米", faces: n => `${n} 面`, size: "宽 × 深 × 高",
    "sort-placed": "摆得最多的在前", "sort-name": "按名称", "sort-small": "从小到大", "sort-large": "从大到小", generated: when => `更新于 ${when}`, few: "3,000 以下", some: "3,000 – 10,000", many: "10,000 – 40,000", most: "40,000 以上",
  },
};
const STATES = ["open", "claimed", "review", "done"];
const LOTS = { few: most => most <= 3000, some: most => most > 3000 && most <= 10000, many: most => most > 10000 && most <= 40000, most: most => most > 40000 };
const bulk = item => Math.max(...item.size);
const SORTS = { placed: (a, b) => b.placed - a.placed, name: (a, b) => a.name.localeCompare(b.name), small: (a, b) => bulk(a) - bulk(b), large: (a, b) => bulk(b) - bulk(a) };
const FIELDS = { search: "", state: "open", category: "", scene: "", triangles: "", sort: "placed" };
const DRAWN = new Set(["svg", "rect", "circle"]);
const PAGE = 60, GITHUB = "https://github.com/";

let language = "en", data, scenes, shown = PAGE;
const at = id => document.getElementById(id);
const say = (key, ...more) => typeof words[language][key] === "function" ? words[language][key](...more) : words[language][key];
const count = n => n.toLocaleString("en-US");
const title = thing => language === "zh" ? thing.zh : thing.en[0].toUpperCase() + thing.en.slice(1);

/** make("p", { class: "note" }, "text", child): an element with attributes and children. Strings become text. */
function make(tag, options = {}, ...children) {
  const out = DRAWN.has(tag) ? document.createElementNS("http://www.w3.org/2000/svg", tag) : document.createElement(tag);
  for (const [key, value] of Object.entries(options)) key.startsWith("on") ? out.addEventListener(key.slice(2), value) : out.setAttribute(key, value);
  out.append(...children);
  return out;
}

function fill(target, parts, total) {
  target.replaceChildren(...parts.filter(([, n]) => n).map(([state, n]) => {
    const part = make("i", { class: `is-${state}` });
    part.style.setProperty("--part", `${100 * n / total}%`);
    return part;
  }));
  return target;
}

/** The front of the box around an object, next to a person, both to scale. */
function figure(item) {
  if (item.state === "done") return make("img", { class: "figure", src: `previews/${encodeURIComponent(item.name)}.webp`, alt: "", loading: "lazy", width: 400, height: 400 });
  const [wide, , high] = item.size, person = 1.75, gap = 0.15, all = wide + gap + 0.5;
  const scale = Math.min(84 / all, 56 / Math.max(high, person)), left = (88 - all * scale) / 2, x = left + (wide + gap) * scale, unit = person * scale;
  const tall = Math.max(high * scale, 1);
  return make("svg", { class: "figure", viewBox: "0 0 88 60", "aria-hidden": "true" },
    make("rect", { class: "object", x: left, y: 58 - tall, width: Math.max(wide * scale, 1), height: tall }),
    make("circle", { class: "body", cx: x + 0.25 * scale, cy: 58 - unit * 0.925, r: unit * 0.075 }),
    make("rect", { class: "body", x, y: 58 - unit * 0.83, width: 0.5 * scale, height: unit * 0.83, rx: 0.16 * scale }));
}

function action(item) {
  const base = `${GITHUB}${data.repository}`;
  if (item.state === "open") {
    const address = new URLSearchParams({ template: "claim.yml", title: `claim: ${item.name}`, mesh: item.name });
    return make("a", { class: "claim", href: `${base}/issues/new?${address}`, "aria-label": `${say("claim")} ${item.name}` }, say("claim"));
  }
  const place = item.state === "done" ? `${base}/tree/main/props/${encodeURIComponent(item.name)}` : `${base}/${item.state === "review" ? "pull" : "issues"}/${Number(item.number)}`;
  const who = item.author || item.github;
  return make("div", {}, make("a", { href: place, class: "state" }, make("span", { class: `dot is-${item.state}` }), say(item.state)), who ? make("div", { class: "note" }, say("by", who)) : "");
}

function row(item, here) {
  const placed = say("placed", count(item.placed));
  return make("li", {},
    figure(item),
    make("div", {}, make("h3", { class: "title" }, item.name), make("span", { class: "note" }, title(data.categories.find(one => one.id === item.category)))),
    make("div", { class: "value", title: say("size") }, `${item.size.map(n => n.toFixed(2)).join(" × ")} ${say("metres")}`),
    here ? make("div", { class: "value" }, say("here", count(here)), make("small", {}, placed)) : make("div", { class: "value" }, placed, make("small", {}, say("scenes", count(item.scenes)))),
    item.triangles ? make("div", { class: "value" }, say("faces", item.triangles.map(count).join(" → ")), make("small", {}, say("memory", item.memory)))
      : make("div", { class: "value" }, say("faces", item.aim.map(count).join(" – ")), make("small", {}, say("was", count(item.original)))),
    make("div", { class: "what" }, action(item)));
}

function list() {
  const want = Object.fromEntries(Object.keys(FIELDS).map(id => [id, at(id).value.trim()]));
  const here = Object.hasOwn(scenes, want.scene) ? scenes[want.scene] : null, name = want.search.toLowerCase();
  const out = data.items.filter(item => (!name || item.name.includes(name)) && (!want.state || item.state === want.state) && (!want.category || item.category === want.category)
    && (!want.scene || here && Object.hasOwn(here, item.name)) && (!want.triangles || LOTS[want.triangles](item.aim[1])));
  out.sort(here && want.sort === "placed" ? (a, b) => here[b.name] - here[a.name] : SORTS[want.sort]);
  at("items").replaceChildren(...out.slice(0, shown).map(item => row(item, here?.[item.name])));
  at("found").textContent = say("found", count(out.length));
  at("more").hidden = out.length <= shown;
  at("more").textContent = say("more", count(Math.min(PAGE, out.length - shown)));
  const changed = Object.entries(FIELDS).filter(([id, usual]) => want[id] !== usual).map(([id]) => [id, want[id]]);
  at("clear").hidden = !changed.length;
  history.replaceState(null, "", `?${new URLSearchParams([...changed, ["lang", language]])}`);
}

function filter(values) {
  for (const [id, usual] of Object.entries(FIELDS)) at(id).value = values[id] ?? usual;
  shown = PAGE;
  list();
}

function jump(values) {
  filter(values);
  at("browse").scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
}

function choices(id, pairs) {
  const before = at(id).value;
  at(id).replaceChildren(...pairs.map(([value, text]) => make("option", { value }, text)));
  at(id).value = pairs.some(([value]) => value === before) ? before : FIELDS[id];
}

function draw() {
  document.documentElement.lang = language === "zh" ? "zh-Hans" : "en";
  for (const one of document.querySelectorAll("[data-text]")) one.textContent = say(one.dataset.text);
  for (const one of document.querySelectorAll("[data-page]")) one.href = `${GITHUB}${data.repository}/blob/main/${one.dataset.page}${language === "zh" ? ".zh-CN" : ""}.md`;
  at("language").textContent = say("other");
  at("language").lang = language === "zh" ? "en" : "zh-Hans";

  const { total } = data, placed = state => data.items.reduce((n, item) => n + (item.state === state ? item.placed : 0), 0);
  at("percent").textContent = `${(100 * total.placed.share).toFixed(1)}%`;
  at("percent-text").textContent = say("percent", count(total.placed.done), count(total.placed.total));
  fill(at("total-bar"), ["done", "review", "claimed"].map(state => [state, placed(state)]), total.placed.total);
  at("states").replaceChildren(...["done", "review", "claimed", "open"].map(state => make("li", {}, make("button", { type: "button", onclick: () => jump({ state }) },
    make("span", { class: `dot is-${state}` }), make("b", {}, count(total.states[state])), make("span", {}, say(state))))));

  at("first").replaceChildren(...data.first.map(step => {
    const { kinds } = data.scenes.find(one => one.id === step.scene), some = step.missing.slice(0, 14);
    return make("li", {},
      make("div", {}, make("h3", {}, language === "zh" ? step.title_zh : step.title, make("span", {}, `${kinds.done} / ${kinds.total}`)), fill(make("div", { class: "bar", "aria-hidden": "true" }), [["done", kinds.done]], kinds.total)),
      make("div", { class: "missing" }, ...some.map(name => make("button", { type: "button", onclick: () => jump({ search: name, state: "" }) }, name)),
        make("button", { type: "button", class: "all", onclick: () => jump({ scene: step.scene, state: "" }) }, step.missing.length > some.length ? say("rest", count(step.missing.length - some.length)) : say("all"))));
  }));

  choices("state", [["", say("any")], ...STATES.map(state => [state, say(state)])]);
  choices("category", [["", say("any")], ...data.categories.map(one => [one.id, title(one)])]);
  choices("triangles", [["", say("any")], ...Object.keys(LOTS).map(lot => [lot, say(lot)])]);
  choices("sort", Object.keys(SORTS).map(sort => [sort, say(`sort-${sort}`)]));
  at("scenes").replaceChildren(...data.scenes.map(scene => make("option", { value: scene.id }, `${scene.kinds.done} / ${scene.kinds.total}`)));

  at("categories").replaceChildren(...data.categories.map(one => make("li", {}, make("button", { type: "button", onclick: () => jump({ category: one.id, state: "" }) },
    make("span", { class: "line" }, make("span", { class: "label" }, title(one)), make("span", {}, `${one.kinds.done} / ${one.kinds.total}`)), fill(make("span", { class: "bar", "aria-hidden": "true" }), [["done", one.kinds.done]], one.kinds.total)))));
  at("people").replaceChildren(...data.people.map(one => make("tr", {}, make("td", {}, make("a", { href: `${GITHUB}${encodeURIComponent(one.github)}` }, one.author)), make("td", {}, count(one.made)), make("td", {}, count(one.reviewed)))));
  at("textures").replaceChildren(...data.textures.map(one => make("li", {}, title(one), make("b", {}, count(one.total)))));
  at("generated").textContent = say("generated", new Date(data.generated).toLocaleString(language === "zh" ? "zh-CN" : "en-GB", { dateStyle: "medium", timeStyle: "short" }));
}

const asked = new URLSearchParams(location.search);
language = Object.hasOwn(words, asked.get("lang")) ? asked.get("lang") : navigator.language.toLowerCase().startsWith("zh") ? "zh" : "en";
[data, scenes] = await Promise.all(["progress.json", "scenes.json"].map(async name => {
  const answer = await fetch(name);
  if (!answer.ok) throw new Error(`${name}: ${answer.status}`);
  return answer.json();
}));
draw();
filter(Object.fromEntries([...asked].filter(([id, value]) => Object.hasOwn(FIELDS, id) && (at(id).tagName !== "SELECT" || [...at(id).options].some(one => one.value === value)))));
for (const id of Object.keys(FIELDS)) at(id).addEventListener("input", () => { shown = PAGE; list(); });
at("clear").addEventListener("click", () => filter({}));
at("more").addEventListener("click", () => { shown += PAGE; list(); });
at("language").addEventListener("click", () => { language = language === "zh" ? "en" : "zh"; draw(); list(); });
