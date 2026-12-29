const ID_RE = /^[A-Za-z0-9-]{1,32}$/;
const KINDS = ["walk", "stairs", "lift", "ramp"];

const fail = (message) => { throw new Error(message); };
const isObject = (value) => value !== null && typeof value === "object" && !Array.isArray(value);
const isNonEmptyString = (value) => typeof value === "string" && value.trim() !== "";
const isFiniteInRange = (value, min, max) => typeof value === "number" && Number.isFinite(value) && value >= min && value <= max;

export function validateGraph(obj) {
  if (!isObject(obj)) fail("Dữ liệu bản đồ phải là một đối tượng.");
  if (!isNonEmptyString(obj.name)) fail("Tên bản đồ phải là chuỗi không rỗng.");
  if (!Array.isArray(obj.nodes)) fail("Danh sách điểm (nodes) phải là mảng.");
  if (!Array.isArray(obj.edges)) fail("Danh sách cạnh (edges) phải là mảng.");
  if (obj.nodes.length < 2) fail("Cần ít nhất hai điểm.");
  if (obj.nodes.length > 300) fail("Bản đồ có tối đa 300 điểm.");
  if (obj.edges.length > 600) fail("Bản đồ có tối đa 600 cạnh.");
  const nodes = new Map();
  for (let i = 0; i < obj.nodes.length; i++) {
    const node = obj.nodes[i];
    if (!isObject(node)) fail(`Điểm thứ ${i + 1} không hợp lệ.`);
    if (typeof node.id !== "string" || !ID_RE.test(node.id)) fail("Mã điểm phải gồm 1-32 ký tự chữ, số hoặc dấu gạch ngang.");
    if (nodes.has(node.id)) fail(`Mã điểm bị trùng: ${node.id}.`);
    if (!isNonEmptyString(node.label)) fail(`Nhãn của điểm ${node.id} phải là chuỗi không rỗng.`);
    if (!isFiniteInRange(node.x, -200, 200)) fail(`Tọa độ x của điểm ${node.id} phải nằm trong [-200, 200].`);
    if (!isFiniteInRange(node.z, -200, 200)) fail(`Tọa độ z của điểm ${node.id} phải nằm trong [-200, 200].`);
    if (!Number.isInteger(node.floor) || node.floor < 0 || node.floor > 15) fail(`Tầng của điểm ${node.id} phải là số nguyên từ 0 đến 15.`);
    nodes.set(node.id, node);
  }
  const pairs = new Map();
  for (let i = 0; i < obj.edges.length; i++) {
    const edge = obj.edges[i];
    if (!isObject(edge)) fail(`Cạnh thứ ${i + 1} không hợp lệ.`);
    if (typeof edge.a !== "string" || !nodes.has(edge.a)) fail(`Cạnh thứ ${i + 1} có điểm đầu không tồn tại.`);
    if (typeof edge.b !== "string" || !nodes.has(edge.b)) fail(`Cạnh thứ ${i + 1} có điểm cuối không tồn tại.`);
    if (edge.a === edge.b) fail(`Cạnh thứ ${i + 1} không được nối một điểm với chính nó.`);
    if (!KINDS.includes(edge.kind)) fail(`Loại cạnh thứ ${i + 1} không hợp lệ.`);
    if (typeof edge.meters !== "number" || !Number.isFinite(edge.meters) || edge.meters <= 0) fail(`Khoảng cách của cạnh thứ ${i + 1} phải là số hữu hạn lớn hơn 0.`);
    if (edge.hint !== undefined && typeof edge.hint !== "string") fail(`Gợi ý của cạnh thứ ${i + 1} phải là chuỗi.`);
    if (edge.reverseHint !== undefined && typeof edge.reverseHint !== "string") fail(`Gợi ý chiều ngược của cạnh thứ ${i + 1} phải là chuỗi.`);
    const key = edge.a < edge.b ? `${edge.a}\u0000${edge.b}` : `${edge.b}\u0000${edge.a}`;
    if (pairs.has(key)) fail(`Cạnh trùng giữa ${edge.a} và ${edge.b}.`);
    pairs.set(key, true);
    if(edge.meters>1000)fail("Đoạn đường quá dài.");
    const left=nodes.get(edge.a),right=nodes.get(edge.b);
    if(left.x===right.x&&left.z===right.z&&left.floor===right.floor)fail("Hai điểm nối không được trùng vị trí.");
    if (edge.kind === "walk" && nodes.get(edge.a).floor !== nodes.get(edge.b).floor) fail(`Cạnh đi bộ giữa ${edge.a} và ${edge.b} không được đổi tầng.`);
  }
  return obj;
}

export function findRoute(obj, fromId, toId, stepFree = false) {
  const graph = validateGraph(obj);
  if (typeof fromId !== "string") fail("Mã điểm bắt đầu phải là chuỗi.");
  if (typeof toId !== "string") fail("Mã điểm đích phải là chuỗi.");
  const byId = new Map(graph.nodes.map((node) => [node.id, node]));
  if (!byId.has(fromId)) fail(`Không tìm thấy điểm bắt đầu: ${fromId}.`);
  if (!byId.has(toId)) fail(`Không tìm thấy điểm đích: ${toId}.`);
  const adjacency = new Map(graph.nodes.map((node) => [node.id, []]));
  for (const edge of graph.edges) {
    adjacency.get(edge.a).push({ to: edge.b, kind: edge.kind, meters: edge.meters, hint: edge.hint });
    adjacency.get(edge.b).push({ to: edge.a, kind: edge.kind, meters: edge.meters, hint: edge.reverseHint });
  }
  if (fromId === toId) return { ids: [fromId], meters: 0, instructions: [] };
  const dist = new Map(graph.nodes.map((node) => [node.id, Infinity]));
  const prev = new Map();
  const done = new Map();
  dist.set(fromId, 0);
  while (true) {
    let u;
    for (const node of graph.nodes) {
      if (!done.get(node.id) && (u === undefined || dist.get(node.id) < dist.get(u))) u = node.id;
    }
    if (u === undefined || !Number.isFinite(dist.get(u))) break;
    done.set(u, true);
    if (u === toId) break;
    for (const edge of adjacency.get(u)) {
      if (stepFree && edge.kind === "stairs") continue;
      const v = edge.to;
      if (done.get(v)) continue;
      const next = dist.get(u) + edge.meters;
      if (next < dist.get(v)) {
        dist.set(v, next);
        prev.set(v, { from: u, edge });
      }
    }
  }
  if (!prev.has(toId)) fail(`Không tìm thấy đường đi${stepFree ? " không dùng cầu thang" : ""} từ ${fromId} đến ${toId}.`);
  const ids = [];
  const steps = [];
  let current = toId;
  while (current !== undefined) {
    ids.push(current);
    const link = prev.get(current);
    if (!link) break;
    steps.push(link.edge);
    current = link.from;
  }
  ids.reverse();
  steps.reverse();
  const verbs = ["Đi bộ", "Đi cầu thang", "Đi thang máy", "Đi theo đường dốc"];
  const instructions = steps.map((edge, i) => {
    if (typeof edge.hint === "string" && edge.hint.trim() !== "") return edge.hint;
    const destination = byId.get(ids[i + 1]);
    const verb = verbs[KINDS.indexOf(edge.kind)];
    return `${verb} đến ${destination.label} (${destination.floor===0?"tầng trệt":"lầu "+destination.floor}), khoảng ${edge.meters} m.`;
  });
  return { ids, meters: dist.get(toId), instructions };
}