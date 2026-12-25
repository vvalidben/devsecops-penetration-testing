"use strict";

const icons = {
  overview: '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
  projects: '<path d="M3 7V5a2 2 0 0 1 2-2h5l2 3h7a2 2 0 0 1 2 2v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7Z"/><path d="M3 9h18"/>',
  tasks: '<rect x="4" y="4" width="16" height="17" rx="2"/><path d="M9 4V2h6v2M8 10l1 1 2-2m2 1h4M8 16l1 1 2-2m2 1h4"/>',
  team: '<circle cx="9" cy="8" r="3"/><path d="M3 21v-3a6 6 0 0 1 12 0v3m1-16a3 3 0 0 1 0 6m5 10v-3a6 6 0 0 0-3-5"/>',
  activity: '<path d="M3 12h4l3-8 4 16 3-8h4"/>',
  shield: '<path d="M12 3 4 6v6c0 5 3.500 7.800 8 9.500 4.500-1.700 8-4.500 8-9.500V6l-8-3Z"/><path d="m8.500 12 2.500 2.500 4.500-5"/>',
  settings: '<path d="m9 3-1 3-3 1-2 3 2 2v3l3 2 1 4h6l1-4 3-2v-3l2-2-2-3-3-1-1-3H9Z"/><circle cx="12" cy="12" r="3"/>',
  search: '<circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 5 5"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  arrow: '<path d="M5 12h14m-5-5 5 5-5 5"/>',
  external: '<path d="M14 3h7v7m0-7L10 14M10 3H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-5"/>',
  calendar: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M16 3v4M8 3v4M3 11h18"/>',
  check: '<path d="m5 12 4 4L19 6"/>',
  checkcircle: '<circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 6-7"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  trend: '<path d="m3 17 6-6 4 4 8-10m-6 0h6v6"/>',
  flag: '<path d="M4 22V3m0 1c6-5 10 5 16 0v10c-6 5-10-5-16 0"/>',
  more: '<circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/>',
  x: '<path d="m6 6 12 12M6 18 18 6"/>',
  menu: '<path d="M4 6h16M4 12h16M4 18h16"/>',
  board: '<rect x="3" y="4" width="5" height="16" rx="1"/><rect x="10" y="4" width="5" height="11" rx="1"/><rect x="17" y="4" width="4" height="14" rx="1"/>',
  list: '<path d="M8 6h13M8 12h13M8 18h13M3 6h.1M3 12h.1M3 18h.1"/>',
  download: '<path d="M12 3v12m-5-5 5 5 5-5M3 16v5h18v-5"/>',
  trash: '<path d="M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7"/>',
  edit: '<path d="m16 3 5 5L9 20l-6 1 1-6L16 3Zm-3 3 5 5"/>',
  alert: '<path d="m12 3 10 18H2L12 3Z"/><path d="M12 9v5m0 3h.01"/>',
  archive: '<rect x="3" y="3" width="18" height="5" rx="1"/><path d="M5 8v13h14V8m-9 4h4"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v6m0-10h.01"/>',
  sparkles: '<path d="m12 3 2.5 6.5L21 12l-6.5 2.5L12 21l-2.5-6.5L3 12l6.5-2.5L12 3Z"/>',
};
const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
const esc = (value) => String(value ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[c]);
const icon = name => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${icons[name] || icons.projects}</svg>`;
const color = value => ["violet", "blue", "teal", "amber", "rose"].includes(value) ? value : "violet";
const statuses = {todo:"To do", in_progress:"In progress", review:"In review", done:"Done"};
const state = {data:null, build:null, view:"overview", projectId:null, layout:"list", filters:{q:"",status:"",priority:"",assignee_id:"",project_id:""}, projectsFilter:"active", editor:null};
const csrf = $('meta[name="csrf-token"]').content;

function hydrateIcons(root = document) {
  $$('[data-icon]', root).forEach(element => { element.innerHTML = icon(element.dataset.icon); element.removeAttribute("data-icon"); });
}
function initials(name) { return String(name || "?").split(/\s+/).slice(0,2).map(part => [...part][0]).join("").toUpperCase(); }
function avatar(name, tint = "violet", size = "small") { return `<span class="avatar ${color(tint)} ${size}" title="${esc(name || "Unassigned")}">${esc(initials(name))}</span>`; }
function shortDate(value) { return value ? new Date(value + "T12:00:00").toLocaleDateString("en-GB", {day:"numeric",month:"short"}) : "No due date"; }
function relativeDate(value) {
  const delta = Math.max(0, Date.now() - new Date(value).getTime());
  if (delta < 60000) return "Just now";
  if (delta < 3600000) return `${Math.floor(delta / 60000)}m ago`;
  if (delta < 86400000) return `${Math.floor(delta / 3600000)}h ago`;
  return new Date(value).toLocaleDateString("en-GB", {day:"numeric",month:"short",hour:"2-digit",minute:"2-digit"});
}
function dueLabel(task) { return `<span class="date-text ${task.due_date && task.due_date < state.data.today && task.status !== "done" ? "overdue" : ""}">${esc(shortDate(task.due_date))}</span>`; }
function statusBadge(value) { return `<span class="badge status-${esc(value)}">${esc(statuses[value] || value)}</span>`; }
function priorityBadge(value) { return `<span class="priority priority-${esc(value)}">${icon("flag")}${esc(value.charAt(0).toUpperCase() + value.slice(1))}</span>`; }
function toast(message, error = false) {
  const item = document.createElement("div"); item.className = `toast${error ? " error" : ""}`;
  item.innerHTML = `${icon(error ? "alert" : "checkcircle")}<span>${esc(message)}</span>`;
  $("#toasts").append(item); setTimeout(() => item.remove(), 4500);
}
async function api(path, method = "GET", data) {
  const response = await fetch(path, {method, credentials:"same-origin", headers:{"Content-Type":"application/json", "X-CSRF-Token":csrf}, ...(data === undefined ? {} : {body:JSON.stringify(data)}), signal:AbortSignal.timeout(20000)});
  const result = response.status === 204 ? null : await response.json();
  if (!response.ok) throw new Error(result?.message || "Something went wrong. Please try again.");
  return result;
}
async function reload() {
  const [data, build] = await Promise.all([api("/api/bootstrap"), api("/api/status").catch(() => null)]);
  state.data = data; state.build = build;
  $("#workspace-label").textContent = data.workspace_name;
  $(".workspace-avatar").textContent = initials(data.workspace_name);
  $("#build-label").textContent = build ? (build.commit === "unknown" ? "Local development build" : `Build ${build.version}`) : "";
  renderNavigation(); render();
}
function renderNavigation() {
  const nav = [["overview","Overview","overview"],["security","Pipeline security","shield"],["projects","Projects","projects"],["tasks","All tasks","tasks"],["team","Team","team"],["activity","Activity","activity"]];
  $("#navigation").innerHTML = nav.map(([id,label,symbol]) => `<a href="#${id}" class="nav-link ${state.view === id || id === "projects" && state.view === "project" ? "active" : ""}" ${state.view === id ? 'aria-current="page"' : ""}>${icon(symbol)}<span>${label}</span>${id === "tasks" ? `<span class="nav-count">${state.data.tasks.filter(t => t.status !== "done" && t.project_status === "active").length}</span>` : ""}</a>`).join("");
  $(".sidebar-settings").classList.toggle("active", state.view === "settings");
}
function heading(title, subtitle, actions = "") {
  return `<div class="page-heading"><div><h1>${esc(title)}</h1><p class="page-subtitle">${esc(subtitle)}</p></div><div class="heading-actions">${actions}</div></div>`;
}
function createButton(type = "task", project = "") { return `<button class="button primary" data-action="new-${type}" ${project ? `data-project="${project}"` : ""}>${icon("plus")}New ${type === "member" ? "member" : type}</button>`; }
function empty(title, description, action = "") { return `<div class="empty-state"><h3>${esc(title)}</h3><p>${esc(description)}</p>${action}</div>`; }
function activeTasks() { return state.data.tasks.filter(t => t.project_status === "active"); }

function projectTrack(project) {
  const total = project.task_count, done = project.completed_count;
  const label = `${project.name}: ${done} of ${total} tasks done`;
  if (!total || total > 12) return `<progress class="${color(project.color)}" value="${done}" max="${total || 1}" aria-label="${esc(label)}"></progress>`;
  const x = i => total === 1 ? 100 : 8 + i * 184 / (total - 1);
  return `<svg class="track ${color(project.color)}" viewBox="0 0 200 16" role="img" aria-label="${esc(label)}"><path class="track-rest" d="M8 8H192"/>${done > 1 ? `<path class="track-done" d="M8 8H${x(done - 1)}"/>` : ""}${Array.from({length:total}, (_,i) => `<circle class="${i < done ? "stop-done" : "stop-rest"}" cx="${x(i)}" cy="8" r="5"/>`).join("")}</svg>`;
}
function projectMembers(project) {
  const ids = new Set(state.data.tasks.filter(t => t.project_id === project.id).map(t => t.assignee_id));
  const members = state.data.users.filter(u => ids.has(u.id));
  return `<div class="avatar-stack">${members.slice(0,4).map(u => avatar(u.name,u.color)).join("") || '<span class="date-text">Unassigned</span>'}</div>`;
}
function projectDue(project) { return project.status === "archived" ? "Archived" : project.due_date ? `Due ${esc(shortDate(project.due_date))}` : "No due date"; }
function projectCard(project) {
  return `<article class="project-card"><div class="project-card-head"><h2><a href="#project/${project.id}">${esc(project.name)}</a></h2><button class="icon-button" data-action="edit-project" data-id="${project.id}" aria-label="Edit ${esc(project.name)}">${icon("more")}</button></div><p>${esc(project.description || "No description yet.")}</p>${projectTrack(project)}<div class="progress-label">${project.completed_count} of ${project.task_count} tasks done</div><div class="project-card-footer">${projectMembers(project)}<span class="date-text">${projectDue(project)}</span></div></article>`;
}
function projectRow(project) {
  return `<li class="project-row"><div class="project-row-name"><a href="#project/${project.id}">${esc(project.name)}</a><p>${esc(project.description || "No description yet.")}</p></div><div class="project-row-track">${projectTrack(project)}<span>${project.completed_count} of ${project.task_count} done</span></div>${projectMembers(project)}<span class="date-text">${projectDue(project)}</span></li>`;
}
function taskTable(tasks, compact = false) {
  if (!tasks.length) return empty("No tasks here", "Add a task, or change the filters to see more.", createButton("task", state.projectId));
  return `<div class="panel task-table-wrap"><table class="task-table"><thead><tr><th scope="col">Task</th>${compact ? "" : '<th scope="col">Project</th>'}<th scope="col">Status</th><th scope="col">Priority</th><th scope="col">Due</th><th scope="col">Owner</th></tr></thead><tbody>${tasks.map(task => `<tr><td><div class="task-title-cell"><button class="complete-button ${task.status === "done" ? "done" : ""}" data-action="toggle-task" data-id="${task.id}" aria-label="${task.status === "done" ? "Reopen" : "Complete"} ${esc(task.title)}" ${task.project_status === "archived" ? "disabled" : ""}>${task.status === "done" ? icon("check") : ""}</button><div><button class="task-title-button ${task.status === "done" ? "completed-title" : ""}" data-action="edit-task" data-id="${task.id}">${esc(task.title)}</button><div class="task-id">DF-${String(task.id).padStart(3,"0")}${compact ? ` in ${esc(task.project_name)}` : ""}</div></div></div></td>${compact ? "" : `<td><a class="table-project" href="#project/${task.project_id}">${esc(task.project_name)}</a></td>`}<td>${statusBadge(task.status)}</td><td>${priorityBadge(task.priority)}</td><td>${dueLabel(task)}</td><td>${task.assignee_name ? avatar(task.assignee_name,task.assignee_color) : '<span class="avatar small muted-avatar" title="Unassigned">–</span>'}</td></tr>`).join("")}</tbody></table></div>`;
}
function activityItems(items) {
  return items.map(item => `<div class="activity-item"><span class="activity-icon">${icon(({task:"checkcircle",project:"projects",member:"team",workspace:"sparkles"})[item.entity])}</span><div class="activity-copy"><p>${esc(item.message)}</p><time datetime="${esc(item.created_at)}">${esc(relativeDate(item.created_at))}</time></div></div>`).join("");
}
function weeklyChart(tasks) {
  const days = Array.from({length:7}, (_,i) => { const d = new Date(state.data.today + "T12:00:00"); d.setDate(d.getDate() - 6 + i); return d; });
  const counts = days.map(d => tasks.filter(t => t.completed_at?.slice(0,10) === `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,"0")}-${String(d.getDate()).padStart(2,"0")}`).length);
  const maximum = Math.max(1,...counts), total = counts.reduce((a,b)=>a+b,0);
  return `<section class="panel side-panel"><h2>Finished in the last 7 days</h2><p class="weekly-total">${total} ${total === 1 ? "task" : "tasks"}</p><svg class="weekly-graph" viewBox="0 0 280 92" role="img" aria-label="Tasks finished each day over the last seven days: ${counts.join(", ")}">${days.map((d,i)=>{const h=counts[i]/maximum*60;return `<rect class="chart-bar ${counts[i] ? "filled" : ""}" x="${i*40+6}" y="${68-Math.max(3,h)}" width="28" height="${Math.max(3,h)}"/><text class="chart-day" x="${i*40+20}" y="87" text-anchor="middle">${esc(d.toLocaleDateString("en-GB",{weekday:"short"}))}</text>`;}).join("")}</svg></section>`;
}
function overview() {
  const projects = state.data.projects.filter(p => p.status === "active");
  const tasks = activeTasks(), count = key => tasks.filter(t=>t.status===key).length;
  const overdue = tasks.filter(t=>t.status!=="done" && t.due_date && t.due_date<state.data.today).length;
  const upcoming = tasks.filter(t=>t.status!=="done").sort((a,b)=>(a.due_date || "9999").localeCompare(b.due_date || "9999")).slice(0,6);
  let offset = 0;
  const segments = ["done","review","in_progress","todo"].map(key => { const width = tasks.length ? count(key)/tasks.length*1000 : 0; const bar = `<rect class="fill-${key}" x="${offset}" y="0" width="${Math.max(0,offset + width < 999 ? width-3 : width)}" height="12"/>`; offset += width; return bar; }).join("");
  const today = new Date(state.data.today + "T12:00:00").toLocaleDateString("en-GB",{weekday:"long",day:"numeric",month:"long",year:"numeric"});
  return heading("Overview",today,createButton()) +
    `<section class="panel summary" aria-label="Task summary"><dl>${["done","review","in_progress","todo"].map(key=>`<div><dt><span class="key fill-${key}"></span>${statuses[key]}</dt><dd>${count(key)}</dd></div>`).join("")}<div class="${overdue ? "summary-alert" : ""}"><dt>Overdue</dt><dd>${overdue}</dd></div></dl><svg class="summary-bar" viewBox="0 0 1000 12" preserveAspectRatio="none" aria-hidden="true">${segments}</svg></section>
    <div class="dashboard-grid"><div><section><div class="section-heading"><h2>Projects</h2><a class="text-button" href="#projects">All projects</a></div>${projects.length ? `<ul class="panel project-list">${projects.slice(0,4).map(projectRow).join("")}</ul>` : empty("No active projects", "Create a project to start organizing tasks.", createButton("project"))}</section><section class="task-section"><div class="section-heading"><h2>Due next</h2><a class="text-button" href="#tasks">All tasks</a></div>${taskTable(upcoming,true)}</section></div>
    <aside class="dashboard-side"><section class="panel side-panel"><div class="section-heading"><h2>Recent activity</h2><a href="#activity" class="text-button">All activity</a></div>${activityItems(state.data.activity.slice(0,5)) || '<p class="section-note">No activity yet.</p>'}</section>${weeklyChart(tasks)}</aside></div>`;
}
// Archived audit results (18 November 2026). They describe recorded Jenkins runs,
// not the build that is currently serving this page.
const stations = [["Commit",""],["Secrets","Gitleaks"],["Code","Semgrep"],["Dependencies","Trivy"],["Build",""],["Image","Trivy"],["Deploy",""]];
const runs = [
  {title:"Unreviewed branch", note:"Before hardening", kind:"unsafe", stops:[0,4,6], end:6, remark:[4,"Deploy key printed in log"], outcome:"Deployed unchecked"},
  {title:"Commit with a fake secret", note:"After hardening", kind:"blocked", stops:[0], end:1, remark:[1,"1 leak found"], outcome:"Blocked"},
  {title:"Clean commit on main", note:"After hardening", kind:"safe", stops:[0,1,2,3,4,5,6], end:6, outcome:"Deployed"},
];
const changes = [
  ["Deploy key","Readable by every build","Release job only, masked"],
  ["Pipeline definition","Taken from the branch being built","Owned by the administrator"],
  ["Jenkins","Root, with the host Docker socket","Non-root, on an isolated agent"],
  ["Image registry","HTTP, no login","HTTPS, login required"],
  ["SQL injection test","Returned all 3 users","Returned 0 users"],
  ["High and critical image findings","4,000","0"],
];
function pipelineDiagram() {
  const x = i => 252 + i * 119, y = i => 106 + i * 80;
  const guides = stations.map(([name,tool],i) => `<path class="guide" d="M${x(i)} 66V${y(2) + 20}"/><text class="station" x="${x(i)}" y="${tool ? 26 : 44}" text-anchor="middle">${name}</text>${tool ? `<text class="station-tool" x="${x(i)}" y="46" text-anchor="middle">${tool}</text>` : ""}`).join("");
  const lines = runs.map((run,row) => {
    const top = y(row), halted = run.kind === "blocked";
    const rest = halted ? `<path class="line-rest" d="M${x(run.end) + 20} ${top}H${x(6)}"/>${stations.map((_,i) => i > run.end ? `<circle class="stop-skipped" cx="${x(i)}" cy="${top}" r="6"/>` : "").join("")}` : "";
    const stops = run.stops.map(i => `<circle class="stop" cx="${x(i)}" cy="${top}" r="9"/>${run.kind === "safe" && i ? `<path class="tick" d="m${x(i) - 4} ${top}l3 3 5-6"/>` : ""}`).join("");
    const signal = halted ? `<path class="signal-stop" d="M${x(run.end)} ${top - 17}V${top + 17}"/>` : "";
    const remark = run.remark ? `<text class="remark" x="${x(run.remark[0])}" y="${top + 34}" text-anchor="middle">${run.remark[1]}</text>` : "";
    return `<g class="run ${run.kind}"><text class="run-title" x="0" y="${top - 2}">${run.title}</text><text class="run-note" x="0" y="${top + 18}">${run.note}</text>${rest}<path class="line" pathLength="1" d="M${x(0)} ${top}H${x(run.end) - (halted ? 4 : 0)}"/>${stops}${signal}${remark}<text class="outcome" x="${x(6) + 26}" y="${top + 5}">${run.outcome}</text></g>`;
  }).join("");
  return `<div class="diagram-scroll" tabindex="0" role="group" aria-label="Pipeline diagram"><svg class="diagram" viewBox="0 0 1150 306" role="img" aria-label="Three recorded pipeline runs. Before hardening, an unreviewed branch skipped every check, printed the deploy key and was deployed. After hardening, a commit with a fake secret was blocked at secret detection, and a clean commit passed every check and was deployed.">${guides}${lines}</svg></div>`;
}
function securityPage() {
  const build = state.build || {}, local = !build.commit || build.commit === "unknown";
  return heading("Pipeline security","What happens to a commit on its way to production, before and after hardening the pipeline.",'<span class="recorded">Recorded 18 November 2026</span>') +
    `<section class="panel diagram-panel" aria-label="Recorded pipeline runs">${pipelineDiagram()}</section>
    <div class="dashboard-grid"><section class="panel task-table-wrap"><table class="compare-table"><thead><tr><th scope="col">What changed</th><th scope="col">Before</th><th scope="col">After</th></tr></thead><tbody>${changes.map(([label,before,after])=>`<tr><th scope="row">${label}</th><td class="was">${before}</td><td class="now">${after}</td></tr>`).join("")}</tbody></table></section>
    <aside class="dashboard-side"><section class="panel side-panel"><h2>Now running</h2><dl class="facts"><div><dt>Version</dt><dd>${esc(local ? "Local development" : build.version)}</dd></div><div><dt>Commit</dt><dd>${esc(local ? "Not built by the pipeline" : build.commit.slice(0,12))}</dd></div></dl></section><section class="panel side-panel"><h2>Known limits</h2><ul class="limits"><li>The isolated Docker service still runs in privileged mode.</li><li>Images are not signed yet.</li><li>Zero findings covers known high and critical issues on the recorded date.</li></ul></section></aside></div>`;
}
function projectsPage() {
  const projects = state.data.projects.filter(p => p.status === state.projectsFilter);
  return heading("Projects","Each stop on a line is a task. Filled stops are done.",createButton("project")) +
    `<div class="filter-bar"><div class="segmented"><button class="segment ${state.projectsFilter==="active" ? "active" : ""}" data-action="project-filter" data-filter="active">Active</button><button class="segment ${state.projectsFilter==="archived" ? "active" : ""}" data-action="project-filter" data-filter="archived">Archived</button></div><span class="filter-count">${projects.length} ${projects.length===1 ? "project" : "projects"}</span></div><div class="project-grid">${projects.length ? projects.map(projectCard).join("") : empty(state.projectsFilter==="archived" ? "No archived projects" : "No active projects",state.projectsFilter==="archived" ? "Archived projects stay here with their tasks and history." : "Create a project to start organizing tasks.",state.projectsFilter==="active" ? createButton("project") : "")}</div>`;
}
function options(values, selected, placeholder = "") {
  return (placeholder ? `<option value="">${esc(placeholder)}</option>` : "") + values.map(([value,label])=>`<option value="${esc(value)}" ${String(value)===String(selected) ? "selected" : ""}>${esc(label)}</option>`).join("");
}
function filteredTasks(projectId) {
  return state.data.tasks.filter(t => (projectId ? t.project_id===projectId : t.project_status==="active") &&
    (!state.filters.q || `${t.title} ${t.description} ${t.project_name}`.toLowerCase().includes(state.filters.q.toLowerCase())) &&
    ["status","priority","assignee_id","project_id"].every(key => !state.filters[key] || String(t[key])===state.filters[key]));
}
function board(tasks, projectId) {
  return `<div class="board">${Object.entries(statuses).map(([key,label])=>`<section class="board-column" data-drop-status="${key}"><div class="board-column-head"><div><span class="column-dot ${key}"></span>${label}<span class="count-label">${tasks.filter(t=>t.status===key).length}</span></div><button class="icon-button" data-action="new-task" data-status="${key}" data-project="${projectId || ""}" aria-label="Add task to ${label}">${icon("plus")}</button></div>${tasks.filter(t=>t.status===key).map(t=>`<article class="task-card" draggable="${t.project_status!=="archived"}" data-task-id="${t.id}"><div class="task-card-top"><span class="task-id">DF-${String(t.id).padStart(3,"0")}</span>${priorityBadge(t.priority)}</div>${projectId ? "" : `<a class="table-project" href="#project/${t.project_id}">${esc(t.project_name)}</a>`}<h3><button data-action="edit-task" data-id="${t.id}">${esc(t.title)}</button></h3>${t.description ? `<p>${esc(t.description)}</p>` : ""}<div class="task-card-footer">${dueLabel(t)}${t.assignee_name ? avatar(t.assignee_name,t.assignee_color) : '<span class="avatar small muted-avatar" title="Unassigned">–</span>'}</div></article>`).join("")}<button class="board-add" data-action="new-task" data-status="${key}" data-project="${projectId || ""}">${icon("plus")}Add task</button></section>`).join("")}</div>`;
}
function tasksPage(projectId = null) {
  const project = projectId ? state.data.projects.find(p=>p.id===projectId) : null;
  if (projectId && !project) return heading("Project not found", "This project may no longer exist.") + empty("Nothing to show", "Choose a project from your workspace.", '<a class="button primary" href="#projects">View projects</a>');
  const tasks = filteredTasks(projectId);
  let html = heading(project ? project.name : "All tasks",project ? project.description || "No description yet." : "Every task from your active projects.",`${project ? `<button class="button secondary" data-action="edit-project" data-id="${project.id}">${icon("edit")}Edit project</button>` : '<a href="/api/export/tasks.csv" class="button secondary">'+icon("download")+'Export CSV</a>'}${!project || project.status==="active" ? createButton("task",projectId) : ""}`);
  if (project) html += `<div class="project-progress">${projectTrack(project)}<span>${project.completed_count} of ${project.task_count} tasks done</span></div>${project.status==="archived" ? '<div class="archive-notice">'+icon("archive")+'This project is archived. Restore it in Edit project to continue working.</div>' : ""}`;
  html += `<div class="filter-bar"><label class="filter-search">${icon("search")}<input class="filter-input" id="task-search" type="search" maxlength="200" placeholder="Find a task" aria-label="Find a task" value="${esc(state.filters.q)}"></label><select class="filter-select" data-filter="status" aria-label="Filter by status">${options(Object.entries(statuses),state.filters.status,"All statuses")}</select><select class="filter-select" data-filter="priority" aria-label="Filter by priority">${options([["high","High priority"],["medium","Medium priority"],["low","Low priority"]],state.filters.priority,"All priorities")}</select><select class="filter-select" data-filter="assignee_id" aria-label="Filter by owner">${options(state.data.users.map(u=>[u.id,u.name]),state.filters.assignee_id,"Everyone")}</select><div class="segmented"><button class="segment ${state.layout==="list" ? "active" : ""}" data-action="layout" data-layout="list" aria-label="List view">${icon("list")}List</button><button class="segment ${state.layout==="board" ? "active" : ""}" data-action="layout" data-layout="board" aria-label="Board view">${icon("board")}Board</button></div><span class="filter-count" id="task-count">${tasks.length} tasks</span></div><div id="task-results">${state.layout==="board" ? board(tasks,projectId) : taskTable(tasks)}</div>`;
  return html;
}
function teamPage() {
  return heading("Team","People you can assign tasks to.",createButton("member")) +
    `<div class="team-grid">${state.data.users.map(u=>`<article class="member-card"><div class="member-top">${avatar(u.name,u.color,"large")}<button class="icon-button" data-action="edit-member" data-id="${u.id}" aria-label="Edit ${esc(u.name)}">${icon("more")}</button></div><h2>${esc(u.name)}</h2><p class="member-email">${esc(u.email)}</p><span class="member-role">${esc(u.role)}</span><div class="member-workload"><span>Open tasks</span><strong>${u.task_count}</strong></div></article>`).join("") || empty("No team members", "Add someone to start assigning tasks.",createButton("member"))}</div><p class="section-note">Adding a member does not send an email or create a login.</p>`;
}
function activityPage() {
  return heading("Activity","The latest changes in this workspace.") + `<div class="panel activity-page"><div class="activity-list">${activityItems(state.data.activity) || '<p class="section-note">No activity yet.</p>'}</div></div>`;
}
function settingsPage() {
  return heading("Settings","Workspace name, connected tools and data export.") + `<div class="settings-grid"><section class="panel settings-card"><h2>Workspace</h2><form id="settings-form"><div class="field"><label for="workspace-name">Workspace name</label><input id="workspace-name" name="workspace_name" value="${esc(state.data.workspace_name)}" required maxlength="60" autocomplete="organization"></div><button class="button primary" type="submit">Save changes</button></form><p class="section-note">Projects, tasks and team members are kept when the application restarts.</p></section><section class="panel settings-card"><h2>Connected tools</h2><a class="integration-link" href="http://localhost:3300/devsecops/target-app" target="_blank" rel="noopener"><div><strong>Gitea</strong><span>Source code and version history</span></div>${icon("external")}</a><a class="integration-link" href="http://localhost:8180/job/release/job/sprint4-main/" target="_blank" rel="noopener"><div><strong>Jenkins</strong><span>Builds, quality checks and releases</span></div>${icon("external")}</a><a class="integration-link" href="/api/export/tasks.csv"><div><strong>Export tasks</strong><span>Download every task as a CSV file</span></div>${icon("download")}</a><p class="section-note">This application has no user login. Keep it bound to localhost.</p></section></div>`;
}
function render() {
  if (!state.data) return;
  const labels = {overview:"Overview",security:"Pipeline security",projects:"Projects",tasks:"All tasks",team:"Team",activity:"Activity",settings:"Settings",project:"Project board"};
  document.title = `${labels[state.view] || "Overview"} | DevSecOps Penetration Testing`;
  const views = {overview,security:securityPage,projects:projectsPage,tasks:tasksPage,team:teamPage,activity:activityPage,settings:settingsPage,project:()=>tasksPage(state.projectId)};
  $("#main").innerHTML = (views[state.view] || overview)();
}
function route() {
  const parts = (location.hash.slice(1) || "overview").split("/");
  const allowed = ["overview","security","projects","tasks","team","activity","settings","project"];
  state.view = allowed.includes(parts[0]) ? parts[0] : "overview";
  state.projectId = state.view === "project" ? Number(parts[1]) : null;
  state.filters = {q:"",status:"",priority:"",assignee_id:"",project_id:""};
  state.layout = state.view === "project" ? "board" : "list";
  $("#sidebar").classList.remove("open"); $("#sidebar-shade").classList.remove("open"); $("#menu-toggle").setAttribute("aria-expanded","false");
  if (state.data) { renderNavigation(); render(); }
}

function field(label, name, value = "", opts = {}) {
  const id = `field-${name}`;
  const content = opts.select ? `<select name="${name}" id="${id}" ${opts.required ? "required" : ""}>${options(opts.select,value,opts.placeholder || "")}</select>` : opts.textarea ? `<textarea name="${name}" id="${id}" maxlength="${opts.max || 4000}" placeholder="${esc(opts.placeholder || "Add details")}">${esc(value)}</textarea>` : `<input name="${name}" id="${id}" type="${opts.type || "text"}" value="${esc(value)}" ${opts.required ? "required" : ""} maxlength="${opts.max || 160}" placeholder="${esc(opts.placeholder || "")}">`;
  return `<div class="field"><label for="${id}">${label}</label>${content}</div>`;
}
function colorField(selected = "violet") {
  return `<div class="field"><span class="field-label" id="color-label">Color</span><div class="color-picker" role="radiogroup" aria-labelledby="color-label">${["violet","blue","teal","amber","rose"].map(c=>`<label class="color-choice ${c}" title="${c}"><input type="radio" name="color" value="${c}" aria-label="${c}" ${c===selected ? "checked" : ""}><span></span></label>`).join("")}</div></div>`;
}
function openEditor(type, id, defaults = {}) {
  const collection = type === "task" ? state.data.tasks : type === "project" ? state.data.projects : state.data.users;
  const item = id ? collection.find(i=>i.id===Number(id)) : defaults;
  if (!item) return toast("This item no longer exists.",true);
  if (type === "task" && item.project_status === "archived") return toast("Restore this project before editing its tasks.",true);
  if (type === "task" && !state.data.projects.some(p=>p.status==="active")) return toast("Create or restore a project first.",true);
  state.editor = {type,id:id ? Number(id) : null};
  $("#dialog-title").textContent = `${id ? "Edit" : "Create"} ${type === "member" ? "team member" : type}`;
  $("#save-button").textContent = id ? "Save changes" : `Create ${type}`;
  $("#dialog-ref").textContent = id && type === "task" ? `DF-${String(id).padStart(3,"0")}` : "";
  $("#form-error").textContent = "";
  if (type === "task") {
    $("#dialog-fields").innerHTML = field("Task title","title",item.title,{required:true,placeholder:"What needs to get done?"}) + field("Description","description",item.description,{textarea:true}) + `<div class="field-grid">${field("Project","project_id",item.project_id || state.projectId || state.data.projects.find(p=>p.status==="active").id,{select:state.data.projects.filter(p=>p.status==="active").map(p=>[p.id,p.name]),required:true})}${field("Assignee","assignee_id",item.assignee_id || "",{select:[["","Unassigned"],...state.data.users.map(u=>[u.id,u.name])]})}${field("Status","status",item.status || "todo",{select:Object.entries(statuses)})}${field("Priority","priority",item.priority || "medium",{select:[["low","Low"],["medium","Medium"],["high","High"]]})}${field("Due date","due_date",item.due_date,{type:"date"})}</div>`;
  } else if (type === "project") {
    $("#dialog-fields").innerHTML = field("Project name","name",item.name,{required:true,max:100,placeholder:"e.g. Library website"}) + field("Description","description",item.description,{textarea:true,max:2000}) + `<div class="field-grid">${field("Target date","due_date",item.due_date,{type:"date"})}${id ? field("Project status","status",item.status,{select:[["active","Active"],["archived","Archived"]]}) : ""}</div>` + colorField(item.color);
  } else {
    $("#dialog-fields").innerHTML = field("Full name","name",item.name,{required:true,max:100,placeholder:"e.g. Samira Idrissi"}) + field("Email address","email",item.email,{required:true,type:"email",max:254,placeholder:"name@example.com"}) + field("Role","role",item.role || "developer",{select:["developer","reviewer","operator","designer","manager"].map(r=>[r,r.charAt(0).toUpperCase()+r.slice(1)])}) + colorField(item.color) + '<p class="section-note">Directory entry only. No invitation email is sent.</p>';
  }
  $("#dialog-secondary").innerHTML = id && (type === "task" || type === "member") ? `<button type="button" class="danger-text" data-action="delete-${type}" data-id="${id}">${icon("trash")}Delete ${type}</button>` : "";
  $("#editor-dialog").showModal();
}
async function saveEditor(event) {
  event.preventDefault();
  const button = $("#save-button"), current = state.editor;
  if (button.disabled) return;
  const data = Object.fromEntries(new FormData(event.target));
  if (current.type === "task") { data.project_id = Number(data.project_id); data.assignee_id = data.assignee_id ? Number(data.assignee_id) : null; }
  const collection = {task:"tasks",project:"projects",member:"users"}[current.type];
  button.disabled = true; $("#form-error").textContent = "";
  try {
    await api(`/api/${collection}${current.id ? "/"+current.id : ""}`,current.id ? "PATCH" : "POST",data);
    $("#editor-dialog").close(); await reload(); toast(`${current.type.charAt(0).toUpperCase()+current.type.slice(1)} ${current.id ? "updated" : "created"}.`);
  } catch (error) { $("#form-error").textContent = error.message; }
  finally { button.disabled = false; }
}
async function confirmDelete(type,id) {
  const item = (type === "task" ? state.data.tasks : state.data.users).find(i=>i.id===Number(id));
  if (!item) return;
  $("#confirm-title").textContent = `Delete this ${type}?`;
  $("#confirm-message").textContent = type === "task" ? `“${item.title}” will be permanently removed. Its activity history will be kept.` : `Remove ${item.name} from the directory? Members with assigned tasks must be reassigned first.`;
  $("#confirm-button").textContent = `Delete ${type}`;
  const dialog = $("#confirm-dialog"); dialog.returnValue = "";
  dialog.showModal();
  dialog.addEventListener("close", async () => {
    if (dialog.returnValue !== "confirm") return;
    try { await api(`/api/${type === "task" ? "tasks" : "users"}/${id}`,"DELETE"); $("#editor-dialog").close(); await reload(); toast(`${type === "task" ? "Task" : "Member"} deleted.`); }
    catch(error) { toast(error.message,true); }
  },{once:true});
}
async function moveTask(id,status) {
  const task = state.data.tasks.find(t=>t.id===Number(id));
  if (!task || task.status === status) return;
  try { await api(`/api/tasks/${id}`,"PATCH",{status}); await reload(); toast(status === "done" ? "Task done." : `Task moved to ${statuses[status]}.`); }
  catch(error) { toast(error.message,true); }
}
function openSearch() { $("#global-search").value = ""; renderSearch(""); $("#search-dialog").showModal(); $("#global-search").focus(); }
function renderSearch(value) {
  const query = value.trim().toLowerCase();
  if (!query) { $("#search-results").innerHTML = '<p class="search-empty">Type a project or task name.</p>'; return; }
  const projects = state.data.projects.filter(p=>`${p.name} ${p.description}`.toLowerCase().includes(query)).slice(0,5);
  const tasks = state.data.tasks.filter(t=>`${t.title} ${t.description} ${t.project_name}`.toLowerCase().includes(query)).slice(0,8);
  $("#search-results").innerHTML = (projects.length ? '<p class="search-group">Projects</p>'+projects.map(p=>`<button class="search-result" data-action="search-project" data-id="${p.id}">${icon("projects")}<span><strong>${esc(p.name)}</strong><small>${p.task_count} tasks, ${esc(p.status)}</small></span></button>`).join("") : "") + (tasks.length ? '<p class="search-group">Tasks</p>'+tasks.map(t=>`<button class="search-result" data-action="search-task" data-id="${t.id}">${icon("tasks")}<span><strong>${esc(t.title)}</strong><small>${esc(t.project_name)}, ${esc(statuses[t.status].toLowerCase())}</small></span></button>`).join("") : "") || '<p class="search-empty">No matches. Try another word.</p>';
}

document.addEventListener("click", event => {
  const target = event.target.closest("[data-action]");
  if (!target) return;
  const {action,id} = target.dataset;
  if (action === "retry") { reload().catch(error=>toast(error.message,true)); return; }
  if (!state.data) return;
  if (action.startsWith("new-")) openEditor(action.slice(4),null,{project_id:Number(target.dataset.project) || null,status:target.dataset.status});
  else if (action.startsWith("edit-")) openEditor(action.slice(5),id);
  else if (action.startsWith("delete-")) confirmDelete(action.slice(7),id);
  else if (action === "close-dialog") $("#editor-dialog").close();
  else if (action === "toggle-task") { const task = state.data.tasks.find(t=>t.id===Number(id)); moveTask(id,task.status === "done" ? "todo" : "done"); }
  else if (action === "layout") { state.layout=target.dataset.layout; render(); }
  else if (action === "project-filter") { state.projectsFilter=target.dataset.filter; render(); }
  else if (action === "search") openSearch();
  else if (action === "close-search") $("#search-dialog").close();
  else if (action === "search-project") { $("#search-dialog").close(); location.hash=`project/${id}`; }
  else if (action === "search-task") { $("#search-dialog").close(); openEditor("task",id); }
  else if (action === "retry") reload().catch(error=>toast(error.message,true));
});
document.addEventListener("change", event => {
  if (event.target.matches("select[data-filter]")) { state.filters[event.target.dataset.filter]=event.target.value; render(); }
});
document.addEventListener("input", event => {
  if (event.target.id === "task-search") { state.filters.q=event.target.value; const tasks=filteredTasks(state.projectId); $("#task-results").innerHTML=state.layout==="board" ? board(tasks,state.projectId) : taskTable(tasks); $("#task-count").textContent=`${tasks.length} tasks`; }
  if (event.target.id === "global-search") renderSearch(event.target.value);
});
document.addEventListener("submit", async event => {
  if (event.target.id !== "settings-form") return;
  event.preventDefault(); const button=$('button[type="submit"]',event.target); button.disabled=true;
  try { await api("/api/settings","PATCH",{workspace_name:new FormData(event.target).get("workspace_name")}); await reload(); toast("Workspace updated."); }
  catch(error) { toast(error.message,true); } finally { button.disabled=false; }
});
document.addEventListener("dragstart", event => { const card=event.target.closest("[data-task-id]"); if (!card) return; event.dataTransfer.setData("text/plain",card.dataset.taskId); event.dataTransfer.effectAllowed="move"; card.classList.add("dragging"); });
document.addEventListener("dragend", () => $$(".dragging,.drag-over").forEach(e=>e.classList.remove("dragging","drag-over")));
document.addEventListener("dragover", event => { const column=event.target.closest("[data-drop-status]"); if (column) { event.preventDefault(); column.classList.add("drag-over"); } });
document.addEventListener("dragleave", event => { const column=event.target.closest("[data-drop-status]"); if (column && !column.contains(event.relatedTarget)) column.classList.remove("drag-over"); });
document.addEventListener("drop", event => { const column=event.target.closest("[data-drop-status]"); if (!column) return; event.preventDefault(); column.classList.remove("drag-over"); moveTask(Number(event.dataTransfer.getData("text/plain")),column.dataset.dropStatus); });
document.addEventListener("keydown", event => { if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase()==="k" && state.data) { event.preventDefault(); if (!$("#search-dialog").open && !$("#editor-dialog").open) openSearch(); } });
$("#menu-toggle").addEventListener("click",()=>{const opened=$("#sidebar").classList.toggle("open"); $("#sidebar-shade").classList.toggle("open",opened); $("#menu-toggle").setAttribute("aria-expanded",String(opened));});
$("#sidebar-shade").addEventListener("click",()=>{$("#sidebar").classList.remove("open"); $("#sidebar-shade").classList.remove("open"); $("#menu-toggle").setAttribute("aria-expanded","false");});
$("#editor-form").addEventListener("submit",saveEditor);
window.addEventListener("hashchange",route);
hydrateIcons(); route();
reload().catch(error => { $("#main").innerHTML = empty("The workspace did not load",error.message,'<button class="button primary" data-action="retry">Try again</button>'); });
