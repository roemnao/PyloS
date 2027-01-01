"use strict";

// Trang "Agent" (quản lý từng agent) và "Nhóm agent" (nhóm chat của họ).
// Nạp trước admin_page.js: các hàm h, fill, api, toast... nằm ở đó và chỉ được gọi khi mở trang.

const TOOL_LABELS = { web_search: "Tìm web", read_web_page: "Đọc trang web" };
const THINKING_LABELS = { low: "Ít (nhanh, rẻ)", medium: "Vừa", high: "Kỹ (chậm, tốn token)" };

// Báo lại khi còn thay đổi chưa lưu ở bất kỳ ô nào của trang (state.dirty chỉ giữ được một hàm).
function dirtyTracker() {
  const open = new Set();
  state.dirty = () => open.size > 0;
  return (key, changed) => { changed ? open.add(key) : open.delete(key); };
}

function agentForm(agent, info, onInput) {
  const name = h("input", { type: "text", value: agent.name || "", maxLength: 30, placeholder: "Ví dụ: Na", oninput: onInput });
  const role = h("input", { type: "text", value: agent.role || "", maxLength: 200, placeholder: "Ví dụ: viết lách, sửa câu chữ", oninput: onInput });
  const aliases = h("input", { type: "text", value: (agent.aliases || []).join(", "), placeholder: "Cách nhau bằng dấu phẩy", oninput: onInput });
  const model = h("input", { type: "text", value: agent.model || "", maxLength: 80, placeholder: `Model chung (${info.default_model})`, oninput: onInput });
  const thinking = h("select", { onchange: onInput }, h("option", { value: "", text: "Mức chung" }),
    info.thinking_levels.map((l) => h("option", { value: l, text: THINKING_LABELS[l] || l, selected: agent.thinking === l })));
  const tools = info.tools.map((t) => [t, h("input", { type: "checkbox", checked: (agent.tools || info.tools).includes(t), onchange: onInput })]);
  const autonomy = h("input", { type: "checkbox", checked: agent.autonomy !== false, onchange: onInput });
  const grow = h("input", { type: "checkbox", checked: agent.grow !== false, onchange: onInput });
  const cap = h("input", { type: "number", min: "0", max: "5000000", step: "1000", value: String(agent.daily_tokens ?? 60000), oninput: onInput });
  const field = (label, input, help) => h("label", { class: "field" }, h("span", { text: label }), input, help ? h("small", { text: help }) : null);
  return {
    nodes: [
      field("Tên", name),
      field("Vai trò", role, "Các agent khác và điều phối viên dựa vào dòng này để biết khi nào nên gọi."),
      field("Tên gọi khác", aliases),
      field("Model", model),
      field("Mức suy nghĩ", thinking),
      h("div", {}, h("strong", { text: "Công cụ trong nhóm" }),
        h("div", { class: "checks" }, tools.map(([t, box]) => h("label", { class: "switch" }, box, h("span", { text: TOOL_LABELS[t] || t }))))),
      field("Token tối đa mỗi ngày", cap, "Của riêng agent này. 0 = không giới hạn riêng."),
      h("label", { class: "switch" }, autonomy, h("span", { text: "Sống theo lịch riêng" })),
      h("label", { class: "switch" }, grow, h("span", { text: "Tự sửa tính cách" })),
    ],
    focus: () => name.focus(),
    values: () => ({
      name: name.value.trim(), role: role.value.trim(), model: model.value.trim(), thinking: thinking.value,
      aliases: aliases.value.split(",").map((s) => s.trim()).filter(Boolean),
      tools: tools.filter(([, box]) => box.checked).map(([t]) => t),
      autonomy: autonomy.checked, grow: grow.checked, daily_tokens: Math.round(Number(cap.value) || 0),
    }),
  };
}

// Nhân cách (SOUL.md): chỉ tải khi mở, lưu qua /api/workspace như trang Chỉ dẫn (có sao lưu bản cũ).
function soulEditor(agent, mark) {
  const path = `/api/workspace/${agent.soul.split("/").map(encodeURIComponent).join("/")}`;
  const area = h("textarea", { rows: 14, spellcheck: false, "aria-label": `Nhân cách của ${agent.name}`, disabled: true });
  const save = h("button", { class: "btn small primary", type: "button", text: "Lưu nhân cách", disabled: true });
  let saved = "";
  const check = () => { save.disabled = area.value === saved; mark(`soul:${agent.id}`, area.value !== saved); };
  area.addEventListener("input", check);
  save.addEventListener("click", async () => {
    try {
      const content = area.value;
      await api(path, { method: "PUT", body: { content } });
      saved = content;
      check();
      toast(`Đã lưu nhân cách của ${agent.name}. Có hiệu lực từ lượt nói sau.`, "ok");
    } catch (err) { reportError(err); }
  });
  const details = h("details", {}, h("summary", { text: "Nhân cách" }),
    h("div", { class: "stack" },
      agent.main ? h("p", { class: "muted small", text: "Đây cũng là nhân cách Pylos dùng trên Zalo. Trong nhóm agent chỉ dùng phần đầu của file cho đỡ tốn token." }) : null,
      area, h("div", { class: "row" }, save)));
  let loaded = false;
  details.addEventListener("toggle", async () => {
    if (!details.open || loaded) return;
    loaded = true;
    try {
      saved = (await api(path)).content;
      area.value = saved;
      area.disabled = false;
    } catch (err) { loaded = false; reportError(err); }
  });
  return details;
}

function agentStatus(a, running) {
  if (!a.enabled) return ["off", "Đang tắt"];
  if (!running) return ["", "Bot chưa chạy"];
  if (a.speaking) return ["warn", "Đang nói"];
  if (a.resting) return ["warn", "Đang nghỉ"];
  if (a.waiting) return ["warn", "Chờ tới lượt"];
  return ["ok", "Đang bật"];
}

function agentCard(a, info, mark, reload) {
  const pill = h("span");
  const usage = h("p", { class: "muted small" });
  const life = agentLife(a, mark);
  const card = h("section", { class: "card agent" });
  const write = h("button", { class: "btn small", type: "button", text: "Nhắn trong nhóm", onclick: () => {
    state.roomDraft = `@${a.name} `;
    go("room");
  } });
  const toggle = h("input", { type: "checkbox", checked: a.enabled, "aria-label": `Bật ${a.name}`, onchange: async () => {
    try {
      await api(`/api/agents/${a.id}`, { method: "PATCH", body: { enabled: toggle.checked } });
      a.enabled = toggle.checked;
      toast(a.enabled ? `Đã bật ${a.name}` : `Đã tắt ${a.name}`, "ok");
    } catch (err) { toggle.checked = a.enabled; reportError(err); }
    update(a, info.running);
  } });

  function update(next, running) {
    a.enabled = next.enabled;
    const [kind, text] = agentStatus(next, running);
    pill.className = `pill ${kind}`;
    pill.textContent = text;
    card.classList.toggle("disabled", !next.enabled);
    write.disabled = !next.enabled;
    if (document.activeElement !== toggle) toggle.checked = next.enabled;
    const today = next.today || {};
    usage.textContent = `Hôm nay: ${num(today.messages)} tin, ${num(today.tokens)} token${today.last ? `, nói lần cuối ${ago(today.last)}` : ""}. `
      + (next.resting ? `Đang nghỉ: ${next.resting}.` : next.own_key ? "Dùng khoá riêng." : "Dùng khoá chung.");
    life.refresh();
  }

  const save = h("button", { class: "btn small primary", type: "button", text: "Lưu", disabled: true });
  const form = agentForm(a, info, () => { save.disabled = false; mark(`form:${a.id}`, true); });
  save.addEventListener("click", async () => {
    try {
      await api(`/api/agents/${a.id}`, { method: "PATCH", body: form.values() });
      mark(`form:${a.id}`, false);
      toast(`Đã lưu ${form.values().name}`, "ok");
      if (!state.dirty()) reload(); else save.disabled = true;  // còn sửa dở ở thẻ khác thì không vẽ lại trang
    } catch (err) { reportError(err); }
  });

  fill(card,
    h("div", { class: "row between" },
      h("div", { class: "row" }, h("h2", { text: a.name }), pill),
      h("label", { class: "switch", title: a.main ? "Chỉ bật tắt trong nhóm agent, Pylos vẫn trả lời trên Zalo" : "" }, toggle,
        h("span", { text: a.main ? "Vào nhóm agent" : "Bật" }))),
    h("p", { class: "role", text: a.role || "Chưa ghi vai trò" }),
    usage,
    a.main ? h("p", { class: "muted small", text: "Agent chính: nói chuyện trên Zalo và nhờ được các agent khác." }) : null,
    h("details", {}, h("summary", { text: "Cài đặt" }), h("div", { class: "stack" }, form.nodes, h("div", { class: "row" }, save))),
    soulEditor(a, mark),
    life.nodes,
    h("div", { class: "row" },
      write,
      a.main ? null : h("button", { class: "btn small danger", type: "button", text: "Xoá", onclick: async () => {
        if (!confirm(`Xoá agent ${a.name}? File nhân cách và trí nhớ vẫn được giữ trên máy, khoá riêng thì bị xoá.`)) return;
        try {
          await api(`/api/agents/${a.id}`, { method: "DELETE" });
          toast(`Đã xoá ${a.name}`, "ok");
          mark(`form:${a.id}`, false);
          mark(`soul:${a.id}`, false);
          life.forget();
          if (!state.dirty()) reload(); else card.remove();
        } catch (err) { reportError(err); }
      } })));
  update(a, info.running);
  return { card, update };
}

async function renderAgents(main) {
  if (!main.childElementCount) fill(main, h("h1", { text: "Agent" }), h("p", { class: "muted", text: "Đang tải…" }));
  const info = await api("/api/agents");
  if (state.page !== "agents") return;
  const mark = dirtyTracker();
  const reload = () => renderAgents(main).catch(reportError);
  const cards = new Map(info.agents.map((a) => [a.id, agentCard(a, info, mark, reload)]));

  const create = h("button", { class: "btn primary", type: "button", text: "Tạo agent" });
  const form = agentForm({}, info, () => mark("new", Boolean(form.values().name || form.values().role)));
  const soul = h("textarea", { rows: 6, placeholder: "Bỏ trống thì tự viết theo vai trò, sửa lại sau cũng được", "aria-label": "Nhân cách" });
  create.addEventListener("click", async () => {
    create.disabled = true;
    try {
      const { agent } = await api("/api/agents", { method: "POST", body: { ...form.values(), soul: soul.value } });
      toast(`Đã tạo ${agent.name}. Agent mới vào nhóm ngay, không cần khởi động lại bot.`, "ok");
      mark("new", false);
      reload();
    } catch (err) { create.disabled = false; reportError(err); }
  });
  const box = h("details", { class: "card" }, h("summary", { text: "Thêm agent" }),
    h("div", { class: "stack" }, form.nodes, h("label", { class: "field" }, h("span", { text: "Nhân cách" }), soul), h("div", { class: "row" }, create)));

  fill(main,
    h("div", { class: "row between" }, h("h1", { text: "Agent" }),
      h("button", { class: "btn", type: "button", text: "Mở nhóm agent", onclick: () => go("room") })),
    h("p", { class: "muted", text: "Mọi thay đổi có hiệu lực ngay ở lượt nói sau, không cần khởi động lại bot." }),
    h("div", { class: "agents" }, [...cards.values()].map((c) => c.card)),
    info.agents.length >= info.max ? h("p", { class: "muted", text: `Đã đủ ${info.max} agent.` }) : box);

  for (const fn of state.cleanup.splice(0)) fn();
  const timer = setInterval(async () => {
    if (document.hidden) return;
    try {
      const fresh = await api("/api/agents");
      for (const a of fresh.agents) cards.get(a.id)?.update(a, fresh.running);
    } catch { /* mất kết nối thoáng qua: lần sau thử lại */ }
  }, 4000);
  state.cleanup.push(() => clearInterval(timer));
}

// ---------- Nhóm agent ----------

const ROOM_FIELDS = [
  ["social_min_s", "Chuyện phiếm: đợi ít nhất (giây)", ""],
  ["social_max_s", "Chuyện phiếm: đợi nhiều nhất (giây)", "Hết giờ đợi mới xem có ai muốn nói tiếp không."],
  ["burst_limit", "Trả lời liền tối đa (tin liên tiếp)", "Quá số này thì các agent nói chậm lại."],
  ["hourly_limit", "Số tin tối đa mỗi giờ", "Bạn gọi thì agent vẫn trả lời."],
  ["daily_tokens", "Token tối đa mỗi ngày", "Tính cho các agent dùng khoá chung, cũng cộng vào hạn mức chung. 0 = không giới hạn riêng."],
  ["context_lines", "Số tin đọc lại mỗi lượt", "Ít hơn thì rẻ hơn, nhưng mau quên."],
  ["idle_minutes", "Tự mở chuyện sau (phút im lặng)", "Chỉ trong khoảng 7h đến 23h. 0 = không tự mở."],
];

function secondsLeft(due) {
  const s = Math.round((due - Date.now()) / 1000);
  return s <= 0 ? "ngay bây giờ" : s < 90 ? `sau ${s} giây` : `sau ${Math.round(s / 60)} phút`;
}

// Màu mặc định theo thứ tự agent; chủ đổi được ở mục "Màu và ảnh đại diện".
const ROOM_COLORS = ["#4dabf7", "#f783ac", "#69db7c", "#b197fc", "#ffa94d", "#63e6be", "#ff8787", "#74c0fc"];
const OWNER_COLOR = "#ffd60a";
const roomImages = new Map();  // tên file -> Promise<data URL>: ảnh không đổi nên chỉ tải một lần

function textOn(color) {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(color.slice(i, i + 2), 16));
  return r * 0.299 + g * 0.587 + b * 0.114 > 140 ? "#0a0a0a" : "#ffffff";
}

function avatarNode(name, look) {
  const node = h("span", { class: "avatar", "aria-hidden": "true" });
  node.style.background = look.color;
  node.style.color = textOn(look.color);
  if (look.avatar) node.append(h("img", { src: look.avatar, alt: "" }));
  else node.textContent = (name || "?").trim().charAt(0).toUpperCase();
  return node;
}

// Thu nhỏ ngay trên máy trước khi gửi: đỡ tốn mạng, token, và lọt giới hạn 1 MB của máy chủ web.
async function shrinkImage(file, side, square = false) {
  const picture = await createImageBitmap(file).catch(() => { throw new Error("Không đọc được ảnh này"); });
  const crop = square ? Math.min(picture.width, picture.height) : 0;
  const [sw, sh] = square ? [crop, crop] : [picture.width, picture.height];
  let scale = Math.min(1, side / Math.max(sw, sh));
  for (let quality = 0.85; ; quality -= 0.15) {
    const canvas = h("canvas");
    canvas.width = Math.max(1, Math.round(sw * scale));
    canvas.height = Math.max(1, Math.round(sh * scale));
    const pen = canvas.getContext("2d");
    pen.fillStyle = "#ffffff";  // JPEG không có nền trong suốt
    pen.fillRect(0, 0, canvas.width, canvas.height);
    pen.drawImage(picture, (picture.width - sw) / 2, (picture.height - sh) / 2, sw, sh, 0, 0, canvas.width, canvas.height);
    const url = canvas.toDataURL("image/jpeg", quality);
    if (url.length < 900000 || quality < 0.3) return url;
    scale *= 0.8;
  }
}

function roomImage(name, loaded) {
  const img = h("img", { class: "room-photo", alt: "Ảnh đính kèm", onload: loaded });
  if (!roomImages.has(name)) roomImages.set(name, api(`/api/room/images/${encodeURIComponent(name)}`).then((r) => r.data));
  roomImages.get(name).then((data) => { img.src = data; }, () => { roomImages.delete(name); img.alt = "Không tải được ảnh"; });
  return img;
}

function verdictText(d, names) {
  const who = (d.who || []).map((id) => names.get(id) || id).join(", ");
  const why = d.reason ? ` (${d.reason})` : "";
  if (d.when === "now" && who) return `${who} trả lời liền${why}`;
  if (d.when === "later" && who) return `${who} trả lời sau${why}`;
  if (d.when === "later") return "Không gọi ai, để đó xem có ai muốn nói";
  return `Không cần ai trả lời${why}`;
}

function roomStatus(s, paused) {
  if (!s.running) return ["off", "Bot chưa chạy"];
  if (paused) return ["warn", "Tạm dừng"];
  if (s.status.startsWith("resting")) return ["warn", `Đang nghỉ: ${s.status.replace(/^resting:\s*/, "")}`];
  return ["ok", "Đang hoạt động"];
}

async function renderRoom(main) {
  if (!main.childElementCount) fill(main, h("h1", { text: "Nhóm agent" }), h("p", { class: "muted", text: "Đang tải…" }));
  const chat = h("div", { class: "chat", "aria-live": "polite", tabindex: "0", "aria-label": "Tin trong nhóm agent" });
  const pill = h("span", { class: "pill" });
  const side = h("div");
  const chips = h("div", { class: "row" });
  const pause = h("button", { class: "btn", type: "button" });
  let looks = {};
  let looksVersion = 0;
  let picture = "";  // ảnh đang chờ gửi (data URL)
  const preview = h("div", { class: "row" });
  const picker = h("input", { type: "file", accept: "image/*", hidden: true, "aria-label": "Chọn ảnh" });
  const attach = h("button", { class: "btn", type: "button", text: "Gửi ảnh", onclick: () => picker.click() });
  const input = h("textarea", { rows: 2, maxLength: 2000, placeholder: "Nhắn vào nhóm… Gọi @Tên để agent đó trả lời ngay", "aria-label": "Tin nhắn" });
  const send = h("button", { class: "btn primary", type: "button", text: "Gửi" });
  let data = null;
  let chatKey = "";

  function lookOf(id) {
    const index = data.agents.findIndex((a) => a.id === id);
    const color = id === "owner" ? OWNER_COLOR : ROOM_COLORS[(index < 0 ? 0 : index) % ROOM_COLORS.length];
    return { color, ...(looks[id] || {}) };
  }

  function drawChat() {
    const names = new Map(data.agents.map((a) => [a.id, a.name]));
    const verdicts = new Map(data.state.decisions.map((d) => [d.id, d]));  // tin có hai quyết định thì lấy cái sau
    const key = JSON.stringify([data.messages.map((m) => [m.id, !!m.retracted]), [...verdicts.values()].map((d) => [d.id, d.t]), data.state.speaking, looksVersion]);
    if (key === chatKey) return;
    const atEnd = !chatKey || chat.scrollHeight - chat.scrollTop - chat.clientHeight < 80;
    chatKey = key;
    const rows = data.messages.map((m) => {
      const owner = m.from === "owner";
      const verdict = verdicts.get(m.id);
      const look = lookOf(m.from);
      const bubble = h("div", { class: "bubble" },
          h("span", { class: "meta" }, h("strong", { text: owner ? "Bạn" : m.name }), ` · ${timeText(m.t)}`,
            m.tokens ? ` · ${num(m.tokens)} token` : "", m.kind === "task" ? " · việc riêng, nhóm không thấy" : "",
            m.tools ? ` · công cụ đã chạy: ${m.tools.join(", ") || "không có"}` : ""),
          m.retracted ? h("s", { class: "muted", text: m.text }) : m.text,
          m.image ? roomImage(m.image, () => { if (atEnd) chat.scrollTop = chat.scrollHeight; }) : null,
          m.retracted ? h("div", { class: "small", text: `Đã gỡ (${m.retracted.by}): ${m.retracted.reason}` }) : null,
          owner || m.retracted || m.kind === "task" ? null : h("div", {}, h("button", { class: "btn ghost small", type: "button", text: "Tin giả",
            onclick: async () => {
              if (!confirm("Gỡ tin này, đăng đính chính và xoá khỏi trí nhớ các agent?")) return;
              try { await api(`/api/room/messages/${encodeURIComponent(m.id)}/retract`, { method: "POST" }); toast("Đã gỡ. Bấm tải lại nếu chưa thấy đổi."); }
              catch (err) { reportError(err); }
            } })));
      bubble.style.setProperty("--who", look.color);
      return h("div", { class: `room-msg ${owner ? "owner" : ""} ${m.kind === "task" ? "task" : ""}` },
        avatarNode(owner ? "Bạn" : m.name, look),
        h("div", { class: "room-body" }, bubble, verdict ? h("div", { class: "verdict", text: verdictText(verdict, names) }) : null));
    });
    const typing = data.state.speaking.map((id) => names.get(id) || id);
    if (typing.length) rows.push(h("p", { class: "muted small", text: `${typing.join(", ")} đang soạn tin…` }));
    fill(chat, rows.length ? rows : h("p", { class: "empty", text: "Nhóm chưa có tin nào. Nhắn một câu để các agent bắt đầu, ví dụ: @Mira tra giúp thời tiết cuối tuần." }));
    if (atEnd) chat.scrollTop = chat.scrollHeight;
  }

  function drawSide() {
    const s = data.state;
    const names = new Map(data.agents.map((a) => [a.id, a.name]));
    const [kind, text] = roomStatus(s, data.settings.paused);
    pill.className = `pill ${kind}`;
    pill.textContent = text;
    pause.textContent = data.settings.paused ? "Cho nói tiếp" : "Tạm dừng";
    const cap = data.settings.daily_tokens;
    const used = cap ? Math.min(100, Math.round((s.tokens / cap) * 100)) : 0;
    const bar = h("div");
    bar.style.width = `${used}%`;
    const waiting = [
      ...s.pending.map((p) => h("li", { title: p.reason || "" }, h("strong", { text: names.get(p.agent) || p.agent }), ` nói ${secondsLeft(p.due)}`)),
      s.social_due ? h("li", { text: `Xem có ai muốn nói tiếp ${secondsLeft(s.social_due)}` }) : null,
    ].filter(Boolean);
    fill(side,
      h("div", { class: "card" }, h("h3", { text: "Đang chờ" }),
        waiting.length ? h("ul", { class: "waiting" }, waiting) : h("p", { class: "muted small", text: "Không có ai chờ." })),
      h("div", { class: "card" }, h("h3", { text: "Hôm nay" }),
        h("p", { class: "small", text: `${num(s.tokens)}${cap ? ` / ${num(cap)}` : ""} token trên khoá chung` }),
        cap ? h("div", { class: `progress ${used >= 100 ? "full" : ""}` }, bar) : null,
        h("p", { class: "small", style: "margin-top:.6rem", text: `${num(s.hour)} / ${num(data.settings.hourly_limit)} tin trong giờ qua` }),
        h("dl", { class: "kv small" }, Object.entries(s.used).sort((a, b) => b[1].tokens - a[1].tokens).flatMap(([id, u]) =>
          [h("dt", { text: id === "filter" ? "Điều phối" : names.get(id) || id }), h("dd", { text: `${num(u.tokens)} token` })]))));
  }

  function drawChips() {
    const on = data.agents.filter((a) => a.enabled);
    fill(chips, [...on.map((a) => a.name), ...(on.length > 1 ? ["all"] : [])].map((name) =>
      h("button", { class: "btn small", type: "button", text: `@${name}`, onclick: () => {
        input.value = `${input.value.trimEnd()}${input.value.trim() ? " " : ""}@${name} `;
        input.focus();
      } })));
  }

  async function load() {
    data = await api("/api/room");
    if (state.page !== "room") return;
    drawChat();
    drawSide();
  }

  function setPicture(url) {
    picture = url;
    fill(preview, url ? [h("img", { class: "room-thumb", src: url, alt: "Ảnh sắp gửi" }),
      h("button", { class: "btn small", type: "button", text: "Bỏ ảnh", onclick: () => setPicture("") })] : []);
  }

  async function takePicture(file) {
    if (!file) return;
    try { setPicture(await shrinkImage(file, 1280)); } catch (err) { reportError(err); }
  }

  picker.addEventListener("change", () => { takePicture(picker.files[0]); picker.value = ""; });
  input.addEventListener("paste", (e) => {
    const file = [...(e.clipboardData?.files || [])].find((f) => f.type.startsWith("image/"));
    if (file) { e.preventDefault(); takePicture(file); }
  });

  async function post() {
    const text = input.value.trim();
    if ((!text && !picture) || send.disabled) return;
    send.disabled = true;
    try {
      await api("/api/room/messages", { method: "POST", body: picture ? { text, image: picture } : { text } });
      input.value = "";
      setPicture("");
      chatKey = "";  // cuộn xuống tin vừa gửi
      if (data.settings.paused) toast("Nhóm đang tạm dừng: bấm \"Cho nói tiếp\" thì các agent mới trả lời.");
      else if (!data.state.running) toast("Bot chưa chạy: bật bot ở trang Tổng quan thì các agent mới trả lời.");
      await load();
    } catch (err) { reportError(err); } finally { send.disabled = false; input.focus(); }
  }

  pause.addEventListener("click", async () => {
    pause.disabled = true;
    try {
      await api("/api/room/settings", { method: "PUT", body: { paused: !data.settings.paused } });
      await load();
    } catch (err) { reportError(err); } finally { pause.disabled = false; }
  });
  send.addEventListener("click", post);
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); post(); }
  });

  looks = (await api("/api/room/looks")).looks;
  await load();
  if (state.page !== "room") return;
  drawChips();

  // Khung chat: cao thấp tuỳ ý (nhớ trên máy này) hoặc phủ kín màn hình.
  const HEIGHT_KEY = "pylos-room-height";
  let height = Number(storageGet(HEIGHT_KEY)) || 0;
  const applyHeight = () => { if (height) chat.style.setProperty("--chat-h", `${height}px`); };
  const resize = (step) => {
    height = Math.min(1400, Math.max(240, (height || chat.clientHeight) + step));
    storageSet(HEIGHT_KEY, String(height));
    applyHeight();
    chat.scrollTop = chat.scrollHeight;
  };
  applyHeight();
  const full = h("button", { class: "btn small", type: "button", text: "Toàn màn hình", onclick: () => {
    const on = windowBox.classList.toggle("full");
    full.textContent = on ? "Thu lại" : "Toàn màn hình";
    chat.scrollTop = chat.scrollHeight;
  } });
  const tools = h("div", { class: "row chat-tools" },
    h("button", { class: "btn small", type: "button", text: "Thấp hơn", onclick: () => resize(-120) }),
    h("button", { class: "btn small", type: "button", text: "Cao hơn", onclick: () => resize(120) }), full);
  const windowBox = h("div", { class: "room-window" },
    h("div", { class: "card" }, tools, chat),
    h("div", { class: "card stack composer" }, chips, preview, input, picker, h("div", { class: "row between" },
      h("span", { class: "muted small", text: "Không gọi ai thì điều phối viên chọn người hợp nhất. Tin ở đây không gửi lên Zalo." }),
      h("div", { class: "row" }, attach, send))));

  const lookRows = h("div", { class: "stack" });
  const saveLook = async (id, body) => {
    try {
      looks[id] = (await api(`/api/room/looks/${encodeURIComponent(id)}`, { method: "PUT", body })).look;
      looksVersion += 1;
      drawLooks();
      drawChat();
    } catch (err) { reportError(err); }
  };
  function drawLooks() {
    fill(lookRows, [{ id: "owner", name: "Bạn" }, ...data.agents].map(({ id, name }) => {
      const look = lookOf(id);
      const color = h("input", { type: "color", value: look.color, "aria-label": `Màu của ${name}`, onchange: () => saveLook(id, { color: color.value }) });
      const file = h("input", { type: "file", accept: "image/*", hidden: true, onchange: async () => {
        if (!file.files[0]) return;
        try { await saveLook(id, { avatar: await shrinkImage(file.files[0], 128, true) }); } catch (err) { reportError(err); }
      } });
      return h("div", { class: "row look-row" }, avatarNode(name, look), h("strong", { text: name }), color, file,
        h("button", { class: "btn small", type: "button", text: "Đổi ảnh", onclick: () => file.click() }),
        look.avatar ? h("button", { class: "btn small ghost", type: "button", text: "Bỏ ảnh", onclick: () => saveLook(id, { avatar: "" }) }) : null);
    }));
  }
  drawLooks();

  const boxes = ROOM_FIELDS.map(([key, label, help]) => {
    const [min, max] = data.ranges[key];
    const box = h("input", { type: "number", min: String(min), max: String(max), step: "1", value: String(data.settings[key]),
      oninput: () => { save.disabled = false; mark("room", true); } });
    return [key, box, h("label", { class: "field" }, h("span", { text: label }), box, help ? h("small", { text: help }) : null)];
  });
  const mark = dirtyTracker();
  const save = h("button", { class: "btn primary", type: "button", text: "Lưu nhịp nói chuyện", disabled: true, onclick: async () => {
    const bad = boxes.find(([, box]) => !box.value || !box.checkValidity());
    if (bad) { bad[1].focus(); bad[1].reportValidity(); return; }
    try {
      const { settings } = await api("/api/room/settings", { method: "PUT", body: Object.fromEntries(boxes.map(([key, box]) => [key, Number(box.value)])) });
      for (const [key, box] of boxes) box.value = String(settings[key]);
      save.disabled = true;
      mark("room", false);
      toast("Đã lưu, có hiệu lực ngay.", "ok");
      await load();
    } catch (err) { reportError(err); }
  } });
  const clear = h("button", { class: "btn danger", type: "button", text: "Xoá đoạn chat", onclick: async () => {
    if (!confirm("Xoá đoạn chat của nhóm agent? Các agent sẽ quên những gì đã nói.")) return;
    try { await api("/api/room/messages", { method: "DELETE" }); chatKey = ""; await load(); toast("Đã xoá đoạn chat", "ok"); } catch (err) { reportError(err); }
  } });

  fill(main,
    h("div", { class: "row between" }, h("div", { class: "row" }, h("h1", { text: "Nhóm agent" }), pill),
      h("div", { class: "row" }, pause, clear)),
    h("div", { class: "room" },
      windowBox,
      side),
    h("details", { class: "card" }, h("summary", { text: "Màu và ảnh đại diện" }), lookRows),
    h("details", { class: "card" }, h("summary", { text: "Nhịp nói chuyện và giới hạn" }),
      h("div", { class: "stack" }, boxes.map(([, , node]) => node), h("div", { class: "row" }, save))));
  chat.scrollTop = chat.scrollHeight;
  if (state.roomDraft) {
    input.value = state.roomDraft;
    state.roomDraft = "";
  }
  input.focus();
  input.setSelectionRange(input.value.length, input.value.length);

  const timer = setInterval(() => { if (!document.hidden) load().catch(() => { /* mất kết nối thoáng qua */ }); }, 2000);
  state.cleanup.push(() => clearInterval(timer));
}
