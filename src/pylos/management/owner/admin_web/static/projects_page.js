"use strict";

// Trang "Dự án": các agent cùng làm, chủ xem file, lịch sử, chạy thử và tải về.
// Nạp trước admin_page.js: h, fill, api, toast... nằm ở đó và chỉ được gọi khi mở trang.

let projectOpen = null;  // mã dự án đang xem, giữ khi chuyển trang

async function renderProjects(main) {
  const data = await api("/api/projects");
  if (projectOpen && data.projects.some((p) => p.id === projectOpen)) return drawProject(main, projectOpen, "main", data.github_ready);
  projectOpen = null;
  const name = h("input", { type: "text", maxLength: 60, placeholder: "Ví dụ: Game rắn săn mồi", "aria-label": "Tên dự án" });
  const brief = h("textarea", { rows: 4, maxLength: 4000, placeholder: "Muốn làm gì, cho ai dùng, cần có những gì", "aria-label": "Yêu cầu" });
  const create = async () => {
    try {
      const made = await api("/api/projects", { method: "POST", body: { name: name.value, brief: brief.value } });
      projectOpen = made.project.id;
      await renderProjects(main);
    } catch (err) { reportError(err); }
  };
  fill(main,
    h("h1", { text: "Dự án" }),
    data.projects.length ? data.projects.map((p) => h("div", { class: "card" },
      h("div", { class: "row" }, h("h2", { text: p.name }), p.active ? h("span", { class: "pill ok", text: "Đang làm" }) : null),
      h("p", { class: "muted", style: "white-space:pre-wrap", text: p.brief.slice(0, 300) || "Chưa ghi yêu cầu." }),
      h("button", { class: "btn", type: "button", text: "Mở", onclick: () => { projectOpen = p.id; renderProjects(main).catch(reportError); } })))
      : h("div", { class: "card" }, h("p", { class: "empty", text: "Chưa có dự án nào. Tạo một dự án rồi bật Đang làm để các agent bắt đầu." })),
    h("div", { class: "card" }, h("h2", { text: "Dự án mới" }),
      h("label", { class: "field" }, h("span", { text: "Tên" }), name),
      h("label", { class: "field" }, h("span", { text: "Yêu cầu" }), brief, h("small", { text: "Agent nào cũng đọc phần này. Ghi càng rõ thì làm càng đúng." })),
      h("button", { class: "btn primary", type: "button", text: "Tạo dự án", onclick: create })));
}

async function drawProject(main, id, branch, githubReady) {
  const base = `/api/projects/${encodeURIComponent(id)}`;
  const data = await api(`${base}?branch=${encodeURIComponent(branch)}`);
  branch = data.branch;
  const p = data.project;
  const query = `branch=${encodeURIComponent(branch)}`;
  const redraw = (to = branch) => drawProject(main, id, to, githubReady).catch(reportError);
  const act = (work, to) => async (e) => {
    const button = e.currentTarget;
    button.disabled = true;
    try {
      const done = await work();
      if (done === false) return;
      toast((done && done.message) || "Đã xong.");
      await redraw(to);
    } catch (err) { reportError(err); } finally { button.disabled = false; }
  };
  const viewTitle = h("h2", { text: "Nội dung" });
  const view = h("pre", { class: "project-view", tabindex: "0", text: "Chọn một file để xem." });
  const show = (title, load) => async () => {
    try {
      const text = (await load()).text;
      viewTitle.textContent = title;
      view.textContent = text || "(trống)";
      viewTitle.scrollIntoView({ behavior: "smooth", block: "start" });
    } catch (err) { reportError(err); }
  };
  const openFile = (path) => show(path, () => api(`${base}/file?path=${encodeURIComponent(path)}&${query}`));

  async function run() {
    const tab = window.open("", "_blank");  // mở ngay trong cú chạm, đợi xong mới mở thì điện thoại chặn
    try {
      const { url } = await api(`${base}/preview`, { method: "POST", body: { branch } });
      if (!tab) throw new ApiError("Trình duyệt chặn tab mới. Cho phép mở tab rồi bấm lại.");
      tab.opener = null;
      tab.location.replace(new URL(url, location.href).href);
    } catch (err) { if (tab) tab.close(); reportError(err); }
  }

  async function download() {
    try {
      const res = await fetch(sidePath(`${base}/zip?${query}`), { headers: { Authorization: `Bearer ${state.token}` } });
      if (!res.ok) throw new ApiError(`Không tải được (HTTP ${res.status})`);
      const link = h("a", { href: URL.createObjectURL(await res.blob()), download: `${id}.zip` });
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 60000);
    } catch (err) { reportError(err); }
  }

  const branchSelect = h("select", { "aria-label": "Nhánh", onchange: (e) => redraw(e.target.value) },
    data.branches.map((b) => h("option", { value: b.name, text: b.name === "main" ? "main (bản chính)" : `${b.name} · ${b.author} · ${b.ahead} commit`, selected: b.name === branch })));
  const brief = h("textarea", { rows: 4, maxLength: 4000, value: p.brief, "aria-label": "Yêu cầu" });
  const repo = h("input", { type: "text", value: p.github, maxLength: 160, placeholder: "tai-khoan/ten-kho", "aria-label": "Kho GitHub" });
  const patch = (body) => api(base, { method: "PATCH", body });

  fill(main,
    h("div", { class: "row" }, h("button", { class: "btn small", type: "button", text: "← Các dự án", onclick: () => { projectOpen = null; renderProjects(main).catch(reportError); } })),
    h("div", { class: "row" }, h("h1", { text: p.name }), h("span", { class: `pill ${p.active ? "ok" : ""}`, text: p.active ? "Đang làm" : "Đang dừng" })),
    h("div", { class: "row", style: "margin-bottom:1rem" },
      h("button", { class: "btn primary", type: "button", text: "Chạy thử", onclick: run }),
      h("button", { class: "btn", type: "button", text: "Tải .zip", onclick: download }),
      h("button", { class: "btn", type: "button", text: p.active ? "Dừng dự án" : "Cho agent làm", onclick: act(() => patch({ active: !p.active })) }),
      h("button", { class: "btn", type: "button", text: "Tải lại", onclick: () => redraw() })),
    h("div", { class: "card" }, h("h2", { text: "File" }), branchSelect,
      branch === "main" ? null : h("div", { class: "row", style: "margin-top:.75rem" },
        h("button", { class: "btn small", type: "button", text: "Xem thay đổi", onclick: show(`Thay đổi của ${branch}`, () => api(`${base}/diff?${query}`)) }),
        p.github ? null : h("button", { class: "btn small", type: "button", text: "Gộp vào main", onclick: act(() => confirm(`Gộp ${branch} vào main?`) && api(`${base}/merge`, { method: "POST", body: { branch } }), "main") })),
      h("ul", { class: "project-files" }, data.files.map((f) => h("li", {},
        h("button", { class: "btn ghost small mono", type: "button", text: f.path, onclick: openFile(f.path) }), h("span", { class: "muted small", text: ` ${num(f.size)} byte` }))))),
    h("div", { class: "card" }, viewTitle, view),
    h("div", { class: "card" }, h("h2", { text: "Lịch sử" }),
      h("ul", { class: "project-files" }, data.log.map((c, i) => h("li", {},
        h("div", {}, h("strong", { text: c.author }), ` · ${c.subject}`),
        h("div", { class: "row muted small" }, h("span", { class: "mono", text: c.sha }), timeText(c.t),
          branch === "main" && i > 0 ? h("button", { class: "btn ghost small", type: "button", text: "Quay về bản này",
            onclick: act(() => confirm("Đưa main về nội dung của bản này? Các bản sau vẫn còn trong lịch sử.") && api(`${base}/restore`, { method: "POST", body: { sha: c.sha } })) }) : null))))),
    h("div", { class: "card" }, h("h2", { text: "Yêu cầu" }), brief,
      h("p", {}, h("button", { class: "btn", type: "button", text: "Lưu yêu cầu", onclick: act(() => patch({ brief: brief.value })) }))),
    h("div", { class: "card" }, h("h2", { text: "GitHub" }),
      h("p", { class: "muted", text: "Tạo một kho trống trên GitHub rồi ghi tên vào đây. Agent đẩy nhánh và mở pull request, bạn duyệt và gộp trên GitHub." }),
      githubReady ? null : h("p", { class: "error", text: "Chưa có khoá: đặt GITHUB_PROJECTS_TOKEN ở trang Cài đặt." }), repo,
      h("div", { class: "row", style: "margin-top:.75rem" },
        h("button", { class: "btn", type: "button", text: "Lưu kho", onclick: act(() => patch({ github: repo.value })) }),
        p.github ? h("button", { class: "btn", type: "button", text: "Đồng bộ main", onclick: act(() => api(`${base}/sync`, { method: "POST" }), "main") }) : null)));
}
