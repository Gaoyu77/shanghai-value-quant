const $ = (s) => document.querySelector(s);
const pct = (x) => (x > 0 ? "+" : "") + (100 * x).toFixed(2) + "%",
  cell = (x, d = false) =>
    '<td class="' +
    (x >= 0 ? "up" : "down") +
    '">' +
    pct(x).replace(d ? "%" : "_", "") +
    "</td>";
$("#annual").innerHTML = years
  .map(
    ([y, a, b]) =>
      "<tr><td>" +
      y +
      "</td>" +
      cell(+a) +
      cell(+b) +
      cell(a - b, true) +
      "</tr>",
  )
  .join("");
let range = 3,
  mode = 0,
  series = [],
  cursor = -1,
  left = 0,
  end = 0;
const can = $("canvas"),
  ctx = can.getContext("2d"),
  tip = $(".tip"),
  base = $("#base"),
  fmt = (x) => (mode === 1 ? x.toFixed(4) : pct(x));
function update() {
  let date = 2026 - [1, 3, 5, 6][range] + "-12-09",
    start = range === 3 ? 0 : nav.findLastIndex((x) => x[0] <= date),
    peak = [0, 0];
  series = nav.slice(start).map((row) => [
    row[0],
    ...[1, +base.value].map((j, i) => {
      let v = row[j] / nav[start][j];
      peak[i] = Math.max(peak[i], v);
      return mode === 2 ? v / peak[i] - 1 : mode === 1 ? v : v - 1;
    }),
  ]);
  for (let i = 1; i <= 2; i++)
    $("#v" + (i === 1 ? "a" : "b")).textContent = fmt(
      mode === 2 ? Math.min(...series.map((r) => r[i])) : series.at(-1)[i],
    );
  $("#note").textContent =
    series[0][0] +
    " 至 2026-12-09　" +
    [
      "按区间起点计算累计收益",
      "区间首日净值归一为 1",
      "按区间内前高计算，图例为最大回撤",
    ][mode];
  cursor = -1;
  draw();
}
function draw() {
  let w = can.clientWidth,
    h = can.clientHeight,
    r = devicePixelRatio || 1;
  can.width = w * r;
  can.height = h * r;
  ctx.scale(r, r);
  left = mode === 1 ? 36 : 47;
  end = w - 12;
  let vals = series.flatMap((a) => a.slice(1)),
    min = Math.min(...vals),
    max = Math.max(...vals),
    step =
      [0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.25, 0.3, 0.4, 0.5, 1].find(
        (x) => x >= (max - min) / 6,
      ) || 1,
    lo = Math.floor(min / step) * step,
    hi = Math.ceil(max / step) * step,
    n = series.length - 1,
    X = (i) => left + (i / n) * (end - left),
    Y = (v) => 12 + ((hi - v) / (hi - lo)) * (h - 46);
  ctx.font = "12px Arial";
  ctx.textAlign = "right";
  ctx.fillStyle = "#6d8093";
  for (let v = lo; v <= hi + 0.00001; v += step) {
    let y = Y(v);
    ctx.fillText(
      mode === 1 ? v.toFixed(2) : Math.round(v * 100) + "%",
      left - 9,
      y + 4,
    );
    ctx.beginPath();
    ctx.moveTo(left, y);
    ctx.lineTo(end, y);
    ctx.strokeStyle = Math.abs(v) < 0.00001 ? "#aab8c4" : "#e5eaf0";
    ctx.stroke();
  }
  let count = w < 500 ? 3 : 6;
  for (let j = 0; j <= count; j++) {
    let i = Math.round((n * j) / count);
    ctx.textAlign = j === 0 ? "left" : j === count ? "right" : "center";
    ctx.fillText(series[i][0].slice(0, 7).replace("-", "."), X(i), h - 9);
  }
  for (let j of [1, 2]) {
    ctx.beginPath();
    series.forEach((a, i) => ctx.lineTo(X(i), Y(a[j])));
    ctx.strokeStyle = j === 1 ? "#1466ae" : "#c29244";
    ctx.lineWidth = j === 1 ? 1.9 : 1.6;
    ctx.lineJoin = "round";
    ctx.stroke();
    if (j === 1) {
      ctx.lineTo(end, h - 34);
      ctx.lineTo(left, h - 34);
      ctx.closePath();
      let g = ctx.createLinearGradient(0, 0, 0, h);
      g.addColorStop(0, "#3287d42d");
      g.addColorStop(1, "#3287d402");
      ctx.fillStyle = g;
      ctx.fill();
    }
  }
  tip.hidden = cursor < 0;
  if (cursor < 0) return;
  let x = X(cursor),
    row = series[cursor];
  ctx.beginPath();
  ctx.moveTo(x, 10);
  ctx.lineTo(x, h - 34);
  ctx.strokeStyle = "#99abba";
  ctx.stroke();
  for (let j of [1, 2]) {
    ctx.beginPath();
    ctx.arc(x, Y(row[j]), 4, 0, Math.PI * 2);
    ctx.fillStyle = j === 1 ? "#1466ae" : "#c29244";
    ctx.fill();
  }
  tip.textContent =
    row[0] +
    "\n价值优选　" +
    fmt(row[1]) +
    "\n" +
    base.selectedOptions[0].text +
    "　" +
    fmt(row[2]);
  tip.style.left =
    Math.max(
      0,
      Math.min(
        w - tip.offsetWidth,
        x > w / 2 ? x - tip.offsetWidth - 9 : x + 9,
      ),
    ) + "px";
}
can.onpointermove = can.onpointerdown = (e) => {
  cursor = Math.min(
    series.length - 1,
    Math.max(
      0,
      Math.round(
        ((e.clientX - can.getBoundingClientRect().left - left) / (end - left)) *
          (series.length - 1),
      ),
    ),
  );
  draw();
};
can.onpointerleave = can.onblur = () => {
  cursor = -1;
  draw();
};
can.onkeydown = (e) => {
  if (["ArrowRight", "ArrowLeft"].includes(e.key)) {
    e.preventDefault();
    cursor = Math.min(
      series.length - 1,
      Math.max(
        0,
        (cursor < 0 ? series.length - 1 : cursor) +
          (e.key === "ArrowRight" ? 1 : -1),
      ),
    );
    draw();
  }
};
for (let id of ["ranges", "modes"]) {
  let buttons = [...$("#" + id).children];
  buttons.forEach(
    (btn, i) =>
      (btn.onclick = () => {
        buttons.forEach((b) => b.classList.toggle("on", b === btn));
        if (id === "ranges") range = i;
        else mode = i;
        update();
      }),
  );
}
base.onchange = update;
update();
new ResizeObserver(draw).observe(can);
let links = [...document.querySelectorAll("nav a")];
onscroll = () => {
  let curr =
    links.filter((a) => $(a.hash).getBoundingClientRect().top < 150).at(-1) ||
    links[0];
  if (scrollY + innerHeight >= document.body.offsetHeight - 2)
    curr = links.at(-1);
  links.forEach((a) => a.classList.toggle("active", a === curr));
};

$("#six").innerHTML = [
  "累计收益",
  "费后年化",
  "年化波动",
  "最大回撤",
  "夏普比率",
  "期末净值",
]
  .map(
    (t, i) =>
      "<div>" +
      t +
      "<strong>" +
      (i < 4
        ? (six[i] * 100).toFixed(2) + "%"
        : six[i].toFixed(i === 4 ? 3 : 4)) +
      "</strong></div>",
  )
  .join("");
const ink = "#125782",
  amber = "#c8903b",
  navy = "#112f47",
  gray = "#63778b";
const txt = (x, y, v, c = gray, anchor = "middle", s = 13, b = 400) =>
  '<text x="' +
  x +
  '" y="' +
  y +
  '" text-anchor="' +
  anchor +
  '" fill="' +
  c +
  '" font-size="' +
  s +
  '" font-weight="' +
  b +
  '">' +
  v +
  "</text>";
const line = (x, y, x1, y1, c = "#dce5eb", dash = "") =>
  '<line x1="' +
  x +
  '" x2="' +
  x1 +
  '" y1="' +
  y +
  '" y2="' +
  y1 +
  '" stroke="' +
  c +
  '" stroke-dasharray="' +
  dash +
  '"/>';
function historyPlot() {
  const small = innerWidth < 761,
    W = small ? 398 : 740,
    H = small ? 387 : 456,
    l = small ? 44 : 52,
    R = W - (small ? 50 : 60),
    bt = small ? 224 : 267,
    z = bt + 38,
    h = H - z - 35,
    X = (i) => l + ((R - l) * i) / (nav.length - 1),
    Y = (v) => bt - ((bt - 20) * (v - 0.4)) / 2.4,
    D = (v) => z - (v * h) / 0.16;
  let peak = 0;
  const dd = nav.map((a) => {
      peak = Math.max(a[1], peak);
      return a[1] / peak - 1;
    }),
    low = dd.indexOf(Math.min(...dd)),
    high = nav.findIndex((v) => v[1] === peak);
  let svg = "";
  for (let i = 1; i <= 7; i++) {
    let y = Y(i * 0.4);
    svg +=
      line(l, y, R, y) + txt(l - 9, y + 4, (i * 0.4).toFixed(1), gray, "end");
  }
  for (let i of [0, -5, -10, -15]) {
    let y = D(i / 100);
    svg += line(l, y, R, y) + txt(l - 8, y + 4, i + "%", gray, "end", 12);
  }
  for (let i = 0; i <= 6; i++) {
    let x = X(
      i === 6
        ? nav.length - 1
        : nav.findLastIndex((row) => row[0].startsWith(String(2020 + i))),
    );
    if (i > 0 && i < 6) svg += line(x, 20, x, H - 35, "#d9e1e7", "3 4");
    svg += txt(x, H - 7, 2020 + i + ".12", gray, "middle", small ? 11 : 13);
  }
  function path(v) {
    return v
      .map((u, i) => (i ? "L" : "M") + X(i).toFixed(2) + " " + u.toFixed(2))
      .join("");
  }
  svg +=
    '<path d="' +
    path(dd.map(D)) +
    "L" +
    R +
    " " +
    z +
    "H" +
    l +
    'Z" fill="#a5bfd2"/><path d="' +
    path(dd.map(D)) +
    '" fill="none" stroke="#6c94b3" stroke-width=".85"/>';
  for (let j of [4, 1]) {
    let c = j === 1 ? ink : amber,
      v = nav.at(-1)[j],
      y = Y(v);
    svg +=
      '<path d="' +
      path(nav.map((a) => Y(a[j]))) +
      '" fill="none" stroke="' +
      c +
      '" stroke-width="' +
      (small ? 1.25 : 1.8) +
      '" stroke-linejoin="round"/><circle cx="' +
      R +
      '" cy="' +
      y +
      '" fill="' +
      c +
      '" r="3"/>' +
      txt(
        R + 6,
        y + 5,
        v.toFixed(4),
        j === 1 ? ink : "#915d1d",
        "start",
        small ? 12 : 14,
        600,
      );
  }
  let x = X(high),
    y = Y(peak);
  svg +=
    line(x, y, x, D(dd[high]), "#859cae", "3 3") +
    txt(x - 7, y - 5, nav[high][0].replaceAll("-", ".") + "　" + peak.toFixed(4), navy, "end", small ? 12 : 14, 600) +
    '<circle cx="' +
    x +
    '" cy="' +
    y +
    '" r="3.4" fill="' +
    ink +
    '"/>';
  x = X(low);
  y = D(dd[low]);
  svg +=
    '<circle cx="' +
    x +
    '" cy="' +
    y +
    '" r="3.2" fill="' +
    navy +
    '"/>' +
    line(x - 4, y, x - 18, y, navy) +
    txt(
      x - 22,
      y + 4,
      nav[low][0].replaceAll("-", ".") + "　" + pct(dd[low]).replace("-", "−"),
      navy,
      "end",
      small ? 12 : 14,
      600,
    );
  $("#historyChart").setAttribute("viewBox", "0 0 " + W + " " + H);
  $("#historyChart").innerHTML = svg;
}
historyPlot();
window.addEventListener("resize", historyPlot);
let bars = "",
  by = (v) => 122 - v * 340;
for (let v of [-0.2, -0.1, 0, 0.1, 0.2, 0.3])
  bars +=
    line(32, by(v), 366, by(v), v ? "#e1e8ec" : "#a7b5bf") +
    txt(29, by(v) + 4, Math.round(100 * v) + "%", gray, "end", 11);
years.forEach(([y, a, b], i) => {
  let cx = 59 + i * 56;
  bars += txt(cx, 239, y, navy, "middle", 13);
  [a, b].forEach((r, j) => {
    let v = Number(r),
      x = cx + (j ? 11 : -11),
      c = j ? amber : ink;
    bars +=
      '<rect x="' +
      (x - 8) +
      '" y="' +
      Math.min(by(v), by(0)) +
      '" width="16" height="' +
      Math.abs(340 * v) +
      '" fill="' +
      c +
      '"/>' +
      txt(
        x,
        by(v) + (v > 0 ? -6 : 14),
        (100 * v).toFixed(1),
        j ? "#905c1b" : ink,
        "middle",
        11.5,
        600,
      );
  });
});
$("#barChart").innerHTML = bars;
let heatMode = 0;
const sign = (v) => (v > 0 ? "+" : "") + (100 * v).toFixed(2).replace("-", "−"),
  pairAt = (k) => (k < 72 ? months[k] : years[k - 72].slice(1).map(Number)),
  val = (k) => {
    let [a, b] = pairAt(k);
    return heatMode === 2 ? a - b : pairAt(k)[heatMode];
  },
  label = (k) =>
    k >= 72
      ? 2021 + k - 72 + " 年" + (k === 77 ? "至 12 月 9 日" : "")
      : 2021 +
        Math.floor(k / 12) +
        " 年 " +
        ((k % 12) + 1) +
        " 月" +
        (k === 71 ? "至 9 日" : "");
function info(k) {
  let [a, b] = pairAt(k);
  return [
    label(k),
    "策略 " + sign(a) + "%",
    "沪深300 " + sign(b) + "%",
    "收益差 " + sign(a - b) + " 个百分点",
  ];
}
function detail(k) {
  const v = Array.from({ length: 71 }, (_, j) => val(j)),
    wins = v.filter((t) => t > 0).length,
    best = v.indexOf(Math.max(...v)),
    low = v.indexOf(Math.min(...v)),
    unit = heatMode === 2 ? " 个百分点" : "%";
  let arr =
    k == null
      ? [
          [heatMode === 2 ? "跑赢指数" : "正收益月份", wins + " / 71"],
          ["最高 · " + label(best), sign(v[best]) + unit],
          ["最低 · " + label(low), sign(v[low]) + unit],
        ]
      : info(k).map((x, i) =>
          i ? [x.split(" ")[0], x.slice(x.indexOf(" ") + 1)] : [x, ""],
        );
  $("#monthinfo").innerHTML = arr
    .map(([t, n]) => "<span>" + t + "<b>" + n + "</b></span>")
    .join("");
}
function color(v) {
  const scale = heatMode === 2 ? 0.1 : 0.08,
    t = Math.min(1, Math.abs(v) / scale),
    hue = v < 0 ? [0, 113, 100] : [183, 48, 48],
    bg = [246, 247, 248].map((x, i) => Math.round(x + (hue[i] - x) * t));
  return (
    "background:rgb(" +
    bg.join(",") +
    ");color:" +
    (t > 0.72 ? "#fff" : t > 0.37 ? "#071b2d" : v < 0 ? "#005e56" : "#89282a")
  );
}
function tile(k) {
  const annual = k >= 72,
    v = val(k),
    desc = info(k).join("，");
  return (
    '<button aria-label="' +
    desc +
    '" data-k="' +
    k +
    '" class="' +
    (annual ? "total " : "") +
    ([71, 77].includes(k) ? "stub" : "") +
    '" style="' +
    (annual ? "" : color(v)) +
    '">' +
    sign(v) +
    (annual && innerWidth > 760 && heatMode !== 2 ? "%" : "") +
    "</button>"
  );
}
function heat() {
  const compact = innerWidth <= 760,
    header = (v) => '<div class="mon">' + v + "</div>",
    yearcell = (i) => '<div class="yr">' + (2021 + i) + "</div>",
    yearhead = '<div class="mon total">年度</div>';
  let res = header(compact ? "月份" : "年份");
  if (compact) {
    for (let i = 0; i < 6; i++) res += yearcell(i);
    for (let j = 0; j <= 12; j++) {
      res += j === 12 ? yearhead : header(j + 1 + "月");
      for (let i = 0; i < 6; i++) res += tile(j === 12 ? 72 + i : 12 * i + j);
    }
  } else {
    for (let j = 1; j <= 12; j++) res += header(j + "月");
    res += yearhead;
    for (let i = 0; i < 6; i++) {
      res += yearcell(i);
      for (let j = 0; j < 12; j++) res += tile(12 * i + j);
      res += tile(72 + i);
    }
  }
  $("#tiles").innerHTML = res;
  detail(null);
  $("#heatScale").textContent = [
    "策略费后收益率（%）",
    "沪深300 价格指数收益率（%）",
    "策略收益率减去指数收益率（百分点）",
  ][heatMode];
  $("#colorKey").innerHTML =
    heatMode === 2 ? "≤ −10<i></i>≥ +10" : "≤ −8%<i></i>≥ +8%";
  $("#monthnote").textContent =
    heatMode === 2
      ? "年度收益差为各自年度复合收益率之差。"
      : "按相邻月末净值计算，年度收益按月复合。";
  $("#tiles")
    .querySelectorAll("button")
    .forEach((b) => {
      b.onclick = () => {
        const was = b.classList.contains("sel");
        $("#tiles .sel")?.classList.remove("sel");
        if (!was) b.classList.add("sel");
        detail(was ? null : +b.dataset.k);
      };
      b.onpointerenter = () => {
        if (!$("#tiles .sel")) detail(+b.dataset.k);
      };
      b.onfocus = b.onpointerenter;
    });
}
$("#tiles").onpointerleave = () => {
  if (!$("#tiles .sel")) detail(null);
};
$("#tiles").onfocusout = () => {
  if (!$("#tiles .sel")) detail(null);
};
$("#heatTabs")
  .querySelectorAll("button")
  .forEach(
    (b, i) =>
      (b.onclick = () => {
        heatMode = i;
        $("#heatTabs .on").classList.remove("on");
        b.classList.add("on");
        heat();
      }),
  );
matchMedia("(max-width:760px)").addEventListener("change", heat);
heat();
