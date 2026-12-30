"use strict";

// Đời sống riêng của một agent trên trang Agent: khoá API riêng, lịch, trí nhớ, phần tính cách tự phát triển.
// Nạp trước agents_page.js; các hàm h, fill, api, toast... nằm ở admin_page.js.

const SCORE_LABELS = { personality: "Cá tính", context: "Hiểu ngữ cảnh", mistakes: "Tránh lỗi" };
const MEMORY_KINDS = { lesson: "bài học", taste: "sở thích", fact: "điều đã biết" };
const VERSION_BY = { self: "tự đổi", owner: "bạn sửa", rollback: "tự quay lui" };

function scoreText(scores) {
  return Object.entries(SCORE_LABELS).map(([key, label]) => `${label} ${Number(scores?.[key] ?? 0).toLocaleString("vi-VN")}`).join(" · ");
}

function whenText(ms) {
  return new Date(ms).toLocaleString("vi-VN", { weekday: "short", day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
}

// Nút làm một việc rồi tải lại; đang làm thì khoá nút.
function actionButton(text, run, kind = "") {
  const button = h("button", { class: `btn small ${kind}`, type: "button", text, onclick: async () => {
    button.disabled = true;
    try { await run(); } catch (err) { reportError(err); } finally { button.disabled = false; }
  } });
  return button;
}

function agentLife(a, mark) {
  const base = `/api/agents/${a.id}`;
  let life = null;
  let loading = false;
  let drawn = "";
  const dirty = new Set();
  const setDirty = (key, on) => { on ? dirty.add(key) : dirty.delete(key); mark(`${key}:${a.id}`, on); };

  const parts = {
    keys: h("div", { class: "stack" }), schedule: h("div", { class: "stack" }),
    memory: h("div", { class: "stack" }), growth: h("div", { class: "stack" }),
  };
  const section = (title, body) => {
    const node = h("details", {}, h("summary", { text: title }), body);
    node.addEventListener("toggle", () => { if (node.open) load().catch(reportError); });
    return node;
  };
  const nodes = [
    section("Khoá API riêng", parts.keys), section("Lịch riêng", parts.schedule),
    section("Trí nhớ", parts.memory), section("Tự phát triển", parts.growth),
  ];

  async function load(force = false) {
    if (loading) return;
    loading = true;
    try {
      life = await api(`${base}/life`);
      const { now, ...rest } = life;
      const key = JSON.stringify(rest);
      // Đang gõ dở hoặc đang bấm trong khung nào đó thì không vẽ lại dưới tay người dùng.
      const busy = dirty.size > 0 || nodes.some((n) => n.contains(document.activeElement) && document.activeElement.matches("input, textarea"));
      if (key === drawn || (busy && drawn && !force)) return;
      drawn = key;
      drawKeys();
      drawSchedule();
      drawMemory();
      drawGrowth();
    } finally { loading = false; }
  }

  // ---------- khoá ----------

  function drawKeys() {
    fill(parts.keys,
      h("p", { class: "muted small", text: "Có khoá riêng thì agent này có hạn mức riêng, không phải nghỉ khi khoá chung hết. Chưa có thì dùng khoá chung ở trang Cài đặt." }),
      a.main ? h("p", { class: "muted small", text: "Khoá này dùng cho Pylos trong nhóm agent và khi sống theo lịch. Trên Zalo, Pylos vẫn dùng khoá chung." }) : null,
      Object.entries(life.keys.names).map(([service, name]) => {
        const has = life.keys.set[service];
        const input = h("input", { type: "password", autocomplete: "off", spellcheck: false, placeholder: has ? "Đã đặt. Dán khoá mới để thay" : "Dán khoá vào đây",
          oninput: () => { save.disabled = !input.value.trim(); setDirty(`key-${service}`, Boolean(input.value.trim())); } });
        const put = async (value) => {
          await api(`${base}/keys`, { method: "PUT", body: { service, value } });
          input.value = "";
          setDirty(`key-${service}`, false);
          toast(value ? `${a.name} dùng khoá ${name} riêng từ lượt sau` : `Đã gỡ khoá ${name} riêng của ${a.name}`, "ok");
          await load(true);
        };
        const save = actionButton("Lưu khoá", () => put(input.value.trim()), "primary");
        save.disabled = true;
        return h("div", { class: "stack" },
          h("label", { class: "field" }, h("span", {}, name, h("span", { class: `pill ${has ? "ok" : ""}`, text: has ? "Đã đặt" : "Dùng khoá chung" })), input),
          h("div", { class: "row" }, save,
            has && service === "gemini" ? actionButton("Kiểm tra", async () => {
              const result = await api(`${base}/keys/check`, { method: "POST" });
              toast(result.message, result.ok ? "ok" : "error");
            }) : null,
            has ? actionButton("Gỡ khoá", async () => { if (confirm(`Gỡ khoá ${name} riêng của ${a.name}?`)) await put(""); }, "danger") : null));
      }));
  }

  // ---------- lịch ----------

  function jobState(job) {
    if (job.doing) return "Đang làm…";
    const parts = [];
    if (job.waiting) parts.push(`Đang đợi: ${job.waiting}`);
    else if (job.next) parts.push(`Lần tới ${whenText(job.next)}`);
    if (job.ended) parts.push(`${job.ok ? "Lần trước" : "Lần trước chưa xong"} (${ago(job.ended)}): ${job.result || "xong"}`);
    return parts.join(". ");
  }

  function jobForm(job, done) {
    const own = !job || job.kind === "do";
    const key = `job-${job ? job.id : "new"}`;
    const touched = () => setDirty(key, true);
    const title = h("input", { type: "text", maxLength: 80, value: job?.title || "", placeholder: "Ví dụ: Tóm tắt tin công nghệ", oninput: touched });
    const when = h("input", { type: "text", maxLength: 80, value: job?.when || "", placeholder: "30 9 * * 1-5", oninput: touched });
    const prompt = h("textarea", { rows: 3, maxLength: 1000, value: job?.prompt || "", placeholder: "Tới giờ thì làm gì", oninput: touched });
    const once = h("input", { type: "checkbox", checked: Boolean(job?.once), onchange: touched });
    const field = (label, input, help) => h("label", { class: "field" }, h("span", { text: label }), input, help ? h("small", { text: help }) : null);
    return h("div", { class: "stack" },
      own ? field("Tên việc", title) : null,
      field("Giờ hẹn", when, "\"9:30\" (mỗi ngày), \"mỗi 4 giờ\", hoặc cron: phút giờ ngày tháng thứ. Giờ Việt Nam."),
      own ? field("Nội dung", prompt) : null,
      own ? h("label", { class: "switch" }, once, h("span", { text: "Chỉ chạy một lần" })) : null,
      h("div", { class: "row" },
        actionButton(job ? "Lưu" : "Thêm việc", async () => {
          const body = own ? { title: title.value, when: when.value, prompt: prompt.value, once: once.checked } : { when: when.value };
          await api(job ? `${base}/schedule/${job.id}` : `${base}/schedule`, { method: job ? "PATCH" : "POST", body });
          setDirty(key, false);
          done();
          toast("Đã lưu lịch", "ok");
          await load(true);
        }, "primary"),
        actionButton("Thôi", async () => { setDirty(key, false); done(); })));
  }

  function jobRow(job) {
    const editor = h("div");
    const on = h("input", { type: "checkbox", checked: job.enabled, "aria-label": `Bật việc ${job.title}`, onchange: async () => {
      try {
        await api(`${base}/schedule/${job.id}`, { method: "PATCH", body: { enabled: on.checked } });
        on.blur();
        await load(true);
      } catch (err) { on.checked = job.enabled; reportError(err); }
    } });
    return h("li", {},
      h("div", { class: "row between" },
        h("label", { class: "switch" }, on, h("strong", { text: job.title })),
        h("span", { class: "muted small", text: job.text })),
      job.by === "self" ? h("p", { class: "small muted", text: `${a.name} tự đặt` }) : null,
      job.prompt ? h("p", { class: "small", text: job.prompt }) : null,
      h("p", { class: "small muted", text: jobState(job) }),
      h("div", { class: "row" },
        actionButton("Chạy ngay", async () => {
          await api(`${base}/schedule/${job.id}/run`, { method: "POST" });
          toast(`Đã gọi ${a.name} làm việc này`, "ok");
        }),
        actionButton("Sửa", async () => { fill(editor, jobForm(job, () => fill(editor))); }),
        job.by === "system" ? null : actionButton("Xoá", async () => {
          if (!confirm(`Xoá việc "${job.title}"?`)) return;
          await api(`${base}/schedule/${job.id}`, { method: "DELETE" });
          setDirty(`job-${job.id}`, false);
          await load(true);
        }, "danger")),
      editor);
  }

  function drawSchedule() {
    const adder = h("div");
    fill(parts.schedule,
      h("p", { class: "muted small", text: life.autonomy
        ? "Đồng hồ trung tâm gọi agent dậy đúng giờ, không cần ai nhắn. Mỗi agent chạy độc lập."
        : "Đang tắt \"Sống theo lịch riêng\" ở phần Cài đặt nên các việc này không chạy." }),
      h("ul", { class: "waiting" }, life.schedule.map(jobRow)),
      adder,
      h("div", { class: "row" }, actionButton("Thêm việc", async () => { fill(adder, jobForm(null, () => fill(adder))); })));
  }

  // ---------- trí nhớ ----------

  function memoryList(items, meta) {
    return h("ul", { class: "waiting" }, items.map((item) => h("li", {},
      h("p", { class: "small", text: item.text }),
      h("div", { class: "row between" }, h("span", { class: "muted small", text: meta(item) }),
        actionButton("Quên", async () => {
          await api(`${base}/memory/${encodeURIComponent(item.id)}`, { method: "DELETE" });
          await load(true);
        })))));
  }

  function drawMemory() {
    const m = life.memory;
    const block = (title, count, body, empty) => [h("h3", { text: `${title} (${num(count)})` }), count ? body() : h("p", { class: "muted small", text: empty })];
    fill(parts.memory,
      block("Dài hạn", m.long.length, () => memoryList(m.long, (i) =>
        `${MEMORY_KINDS[i.kind] || "bài học"}, gặp ${num(i.met)} lần, quan trọng ${num(i.importance)}/10`),
      "Chưa có. Điều gặp nhiều lần hoặc quan trọng sẽ lên đây sau mỗi đêm."),
      block("Ngắn hạn", m.short.length, () => memoryList(m.short, (i) => `${ago(i.t)}, quan trọng ${num(i.importance)}/10`), "Chưa có ghi chú mới."),
      block("Lỗi cũ tự tìm ra", m.mistakes.length, () => h("ul", { class: "small" }, m.mistakes.map((text) => h("li", { text }))), "Chưa ghi lỗi nào."),
      block("Nhật ký", m.diary.length, () => h("ul", { class: "waiting" }, m.diary.map((d) => h("li", {},
        h("strong", { class: "small", text: d.title }), h("span", { class: "muted small", text: ` · ${ago(d.t)}` }),
        h("p", { class: "small pre", text: d.text })))), "Chưa làm việc nào theo lịch riêng."));
  }

  // ---------- tự phát triển ----------

  function trialRow(t) {
    const rolled = t.action === "rollback";
    const what = rolled ? "Quay lui" : { add: "Thêm", replace: "Đổi", remove: "Bỏ dòng" }[t.action] || "Thử";
    return h("li", {},
      h("div", { class: "row between" }, h("span", { class: `pill ${t.kept ? "ok" : rolled ? "warn" : ""}`, text: t.kept ? "Giữ" : rolled ? "Quay lui" : "Không giữ" }),
        h("span", { class: "muted small", text: ago(t.t) })),
      h("p", { class: "small", text: `${what}: ${t.text || t.old_text || ""}` }),
      t.action === "replace" ? h("p", { class: "small muted", text: `Dòng cũ: ${t.old_text}` }) : null,
      h("p", { class: "small muted", text: [t.reason, t.why ? `Lý do thử: ${t.why}` : ""].filter(Boolean).join(". ") }),
      t.old ? h("p", { class: "small", text: `Trước: ${scoreText(t.old)}` }) : null,
      t.new ? h("p", { class: "small", text: `Sau: ${scoreText(t.new)}` }) : null,
      t.samples?.length ? h("details", {}, h("summary", { class: "small", text: "Xem câu trả lời của hai bản" }),
        t.samples.map((s) => h("div", { class: "trial" }, h("p", { class: "small muted pre", text: s.situation }),
          h("p", { class: "small pre" }, h("strong", { text: "Trước: " }), s.old), h("p", { class: "small pre" }, h("strong", { text: "Sau: " }), s.new)))) : null);
  }

  function drawGrowth() {
    const g = life.growth;
    const area = h("textarea", { rows: Math.max(4, g.lines.length + 1), spellcheck: false, value: g.lines.join("\n"),
      "aria-label": `Điều ${a.name} tự rút ra`, placeholder: "Chưa có gì. Mỗi dòng là một nét tính cách." });
    const lines = () => area.value.split("\n").map((s) => s.trim()).filter(Boolean);
    const save = actionButton("Lưu", async () => {
      await api(`${base}/growth`, { method: "PUT", body: { lines: lines() } });
      setDirty("growth", false);
      toast("Đã lưu, có hiệu lực từ lượt nói sau", "ok");
      await load(true);
    }, "primary");
    save.disabled = true;
    area.addEventListener("input", () => {
      const changed = lines().join("\n") !== g.lines.join("\n");
      save.disabled = !changed;
      setDirty("growth", changed);
    });
    const restore = (v, label) => actionButton(label, async () => {
      if (!confirm(`Đưa phần tự phát triển của ${a.name} về bản ${v}?`)) return;
      await api(`${base}/growth/restore`, { method: "POST", body: { v } });
      setDirty("growth", false);
      await load(true);
    });
    fill(parts.growth,
      h("p", { class: "muted small", text: life.grow
        ? "Agent tự thử từng thay đổi nhỏ, chấm mù bản cũ với bản mới, hơn rõ mới giữ. Sống thật mà điểm tụt thì tự quay lui. Phần này nối vào sau Nhân cách do bạn viết."
        : "Đang tắt \"Tự sửa tính cách\" ở phần Cài đặt: agent chỉ ghi nhớ và tự chấm." }),
      h("label", { class: "field" }, h("span", { text: `Điều tự rút ra (bản ${g.version})` }), area,
        h("small", { text: `Mỗi dòng một điều, tối đa ${g.max_lines} dòng. Bạn sửa hay xoá lúc nào cũng được.` })),
      h("div", { class: "row" }, save),
      h("h3", { text: "Điểm tự chấm khi nói chuyện thật (0-10)" }),
      g.live.length ? h("div", { class: "scroll-x" }, h("table", { class: "small" },
        h("thead", {}, h("tr", {}, ["Khi nào", "Bản", ...Object.values(SCORE_LABELS)].map((text) => h("th", { text })))),
        h("tbody", {}, [...g.live].reverse().slice(0, 10).map((s) => h("tr", { title: s.why || "" }, h("td", { text: ago(s.t) }), h("td", { text: String(s.v) }),
          Object.keys(SCORE_LABELS).map((key) => h("td", { text: Number(s.scores?.[key] ?? 0).toLocaleString("vi-VN") })))))))
        : h("p", { class: "muted small", text: "Chưa có. Agent tự chấm mỗi tối nếu trong ngày có nói từ 3 câu trở lên." }),
      h("h3", { text: "Các lần thử" }),
      g.trials.length ? h("ul", { class: "waiting" }, g.trials.map(trialRow)) : h("p", { class: "muted small", text: "Chưa thử thay đổi nào." }),
      g.versions.length ? h("details", {}, h("summary", { text: `Các phiên bản (${num(g.versions.length)})` }),
        h("ul", { class: "waiting" }, g.versions.map((v, index) => h("li", {},
          h("div", { class: "row between" }, h("strong", { class: "small", text: `Bản ${v.v}, ${VERSION_BY[v.by] || v.by}` }), h("span", { class: "muted small", text: ago(v.t) })),
          v.reason ? h("p", { class: "small muted", text: v.reason }) : null,
          h("ul", { class: "small" }, v.lines.length ? v.lines.map((text) => h("li", { text })) : h("li", { class: "muted", text: "(trống)" })),
          index ? restore(v.v, "Dùng lại bản này") : h("span", { class: "small muted", text: "Đang dùng" }))),
        h("li", {}, restore(0, "Về lúc chưa tự phát triển gì")))) : null);
  }

  return {
    nodes,
    refresh: () => { if (nodes.some((n) => n.open)) load().catch(() => { /* mất kết nối thoáng qua */ }); },
    forget: () => { for (const key of [...dirty]) setDirty(key, false); },
  };
}
