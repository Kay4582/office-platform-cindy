/*!
 * R-404 成员管理「部门与角色」字典 — 前端纯函数模型（2026-12-17）
 * 独立文件：无 DOM / 网络 / 定时器依赖；浏览器挂 window.HrDictModel，Node 使用 module.exports。
 * 契约：R-404 后端（e400e19）
 *   GET    /api/member-dicts                      -> {ok, depts:[{name,count,sort,fixed}], roles:[{code,label,perm,count,sort,builtin,fixed}]}
 *   POST   /api/member-dicts/depts  {name}        -> 201 {ok,item}
 *   PATCH  /api/member-dicts/depts/<old> {name}   -> 200 {ok,changed,item}
 *   DELETE /api/member-dicts/depts/<name>         -> 200 | 409 {code:"dict_in_use",count}
 *   POST   /api/member-dicts/roles  {label}       -> 201 {ok,item:{code:"r-xxxx",label,...}}
 *   PATCH  /api/member-dicts/roles/<code> {label} -> 200 {ok,item}
 *   DELETE /api/member-dicts/roles/<code>         -> 200 | 400 fixed_dict | 409 dict_in_use
 * 文案/交互口径：《R-404 成员管理部门与角色字典 · 最小视觉口径》a0369e79574c。
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.HrDictModel = factory();
}(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  var MAX_NAME_LEN = 20;
  var FIXED_DEPT = '未分配';
  var FIXED_ROLE_CODE = 'boss';
  var FIXED_ROLE_LABEL = '负责人';
  var BUILTIN_ROLE_CODES = ['partner', 'hrbp', 'governor'];
  var BUILTIN_ROLE_DEFAULT_LABELS = { partner: '伙伴', hrbp: 'HRBP', governor: '治理员' };
  var CONTROL_RE = /[\u0000-\u001f\u007f]/;

  var MSG = {
    deptRequired: '请填写部门名称',
    roleRequired: '请填写角色名称',
    deptTooLong: '部门名称须为 1–20 字',
    roleTooLong: '角色名称须为 1–20 字',
    deptDuplicate: '已有同名部门',
    roleDuplicate: '已有同名角色',
    deptFixedRename: '系统默认项不可重命名',
    deptFixedDelete: '系统默认项不可删除',
    roleFixedRename: '系统固定角色不可重命名',
    roleFixedDelete: '系统角色不可删除',
    deptNotFound: '部门不存在',
    roleNotFound: '角色不存在',
    blockTitle: '暂时不能删除',
    know: '知道了',
    confirmDeptTitle: '删除部门？',
    confirmRoleTitle: '删除角色？',
    confirmBody: '删除后不可恢复。',
    cancel: '取消',
    confirmDelete: '确认删除',
    toastAdded: '已添加',
    toastSaved: '已保存',
    toastDeleted: '已删除',
    fallbackError: '操作失败，请重试',
    deptNoteFixed: '系统默认',
    roleNoteFixed: '系统固定',
    roleDeleteDisabledTitle: '系统角色不可删除'
  };

  function trimStr(v) { return typeof v === 'string' ? v.trim() : ''; }
  function hasControl(s) { return CONTROL_RE.test(s); }
  function toCount(v) { var n = Number(v); return isFinite(n) && n > 0 ? Math.floor(n) : 0; }
  function toSort(v, d) { var n = Number(v); return isFinite(n) ? n : (d === undefined ? 0 : d); }
  function ok(extra) { var o = { ok: true }; if (extra) { for (var k in extra) if (Object.prototype.hasOwnProperty.call(extra, k)) o[k] = extra[k]; } return o; }
  function fail(code, error) { return { ok: false, code: code, error: error }; }
  function kindOf(kind) { return kind === 'role' || kind === 'roles' ? 'role' : 'dept'; }

  /** 归一化 GET /api/member-dicts 载荷：补固定项、清空项、统一字段、排序（固定项在前，其余按 sort 升序）。 */
  function normalizeDicts(payload) {
    payload = payload || {};
    var rawDepts = Array.isArray(payload.depts) ? payload.depts : [];
    var rawRoles = Array.isArray(payload.roles) ? payload.roles : [];
    var depts = [], seenD = {};
    rawDepts.forEach(function (d) {
      if (!d || typeof d !== 'object') return;
      var name = trimStr(d.name);
      if (!name || seenD[name]) return;
      seenD[name] = true;
      var fixed = d.fixed === true || name === FIXED_DEPT;
      depts.push({ name: name, count: toCount(d.count), sort: toSort(d.sort, fixed ? -1 : 0), fixed: fixed });
    });
    if (!seenD[FIXED_DEPT]) depts.unshift({ name: FIXED_DEPT, count: 0, sort: -1, fixed: true });
    depts.sort(function (a, b) {
      if (a.fixed !== b.fixed) return a.fixed ? -1 : 1;
      if (a.sort !== b.sort) return a.sort - b.sort;
      return a.name < b.name ? -1 : (a.name > b.name ? 1 : 0);
    });

    var roles = [], seenR = {};
    rawRoles.forEach(function (r) {
      if (!r || typeof r !== 'object') return;
      var code = trimStr(r.code);
      if (!code || seenR[code]) return;
      seenR[code] = true;
      var fixed = r.fixed === true || code === FIXED_ROLE_CODE;
      var builtin = fixed || r.builtin === true || BUILTIN_ROLE_CODES.indexOf(code) >= 0;
      roles.push({
        code: code,
        label: trimStr(r.label) || (code === FIXED_ROLE_CODE ? FIXED_ROLE_LABEL : (BUILTIN_ROLE_DEFAULT_LABELS[code] || code)),
        perm: trimStr(r.perm),
        count: toCount(r.count),
        sort: toSort(r.sort, fixed ? -1 : 0),
        builtin: !!builtin,
        fixed: fixed
      });
    });
    if (!seenR[FIXED_ROLE_CODE]) {
      roles.unshift({ code: FIXED_ROLE_CODE, label: FIXED_ROLE_LABEL, perm: 'boss', count: 1, sort: -1, builtin: true, fixed: true });
    }
    roles.sort(function (a, b) {
      if (a.fixed !== b.fixed) return a.fixed ? -1 : 1;
      if (a.sort !== b.sort) return a.sort - b.sort;
      return a.code < b.code ? -1 : (a.code > b.code ? 1 : 0);
    });
    return { depts: depts, roles: roles };
  }

  /** 校验部门名称（新增/重命名共用）。opts.oldName 存在时按重命名处理（同名=未改动）。 */
  function validateDeptName(raw, depts, opts) {
    opts = opts || {};
    var name = trimStr(raw);
    if (!name) return fail('missing_field', MSG.deptRequired);
    if (name.length > MAX_NAME_LEN || hasControl(name)) return fail('invalid_field', MSG.deptTooLong);
    var oldName = typeof opts.oldName === 'string' ? opts.oldName.trim() : '';
    if (oldName && name === oldName) return ok({ name: name, unchanged: true });
    var list = Array.isArray(depts) ? depts : [];
    for (var i = 0; i < list.length; i++) {
      var d = list[i];
      var dn = typeof d === 'string' ? trimStr(d) : trimStr(d && d.name);
      if (dn && dn === name && dn !== oldName) return fail('duplicate_dict', MSG.deptDuplicate);
    }
    if (name === FIXED_DEPT && oldName !== FIXED_DEPT) return fail('duplicate_dict', MSG.deptDuplicate);
    return ok({ name: name, unchanged: false });
  }

  /** 校验角色名称（新增/重命名共用）。opts.oldCode 存在时按重命名处理（同名=未改动；固定角色不可改）。 */
  function validateRoleLabel(raw, roles, opts) {
    opts = opts || {};
    var oldCode = trimStr(opts.oldCode);
    if (oldCode === FIXED_ROLE_CODE) return fail('fixed_dict', MSG.roleFixedRename);
    var label = trimStr(raw);
    if (!label) return fail('missing_field', MSG.roleRequired);
    if (label.length > MAX_NAME_LEN || hasControl(label)) return fail('invalid_field', MSG.roleTooLong);
    var list = Array.isArray(roles) ? roles : [];
    var oldRole = null;
    if (oldCode) {
      for (var j = 0; j < list.length; j++) {
        if (list[j] && trimStr(list[j].code) === oldCode) { oldRole = list[j]; break; }
      }
      if (!oldRole) return fail('dict_not_found', MSG.roleNotFound);
      if (trimStr(oldRole.label) === label) return ok({ label: label, unchanged: true, oldCode: oldCode });
    }
    for (var i = 0; i < list.length; i++) {
      var r = list[i];
      if (!r || typeof r !== 'object') continue;
      var rc = trimStr(r.code);
      if (oldCode && rc === oldCode) continue;
      if (trimStr(r.label) === label) return fail('duplicate_dict', MSG.roleDuplicate);
    }
    if (label === FIXED_ROLE_LABEL && oldCode !== FIXED_ROLE_CODE) return fail('duplicate_dict', MSG.roleDuplicate);
    return ok({ label: label, unchanged: false, oldCode: oldCode || '' });
  }

  /** 行状态：能否重命名/删除、删除按钮形态、固定项说明。kind: 'dept' | 'role'。 */
  function rowState(kind, item) {
    item = item || {};
    if (kindOf(kind) === 'dept') {
      var isFixedD = item.fixed === true || trimStr(item.name) === FIXED_DEPT;
      return {
        kind: 'dept', fixed: isFixedD, builtin: false,
        canRename: !isFixedD, deleteMode: isFixedD ? 'hidden' : 'enabled',
        deleteDisabledTitle: '', note: isFixedD ? MSG.deptNoteFixed : ''
      };
    }
    var code = trimStr(item.code);
    var isFixedR = item.fixed === true || code === FIXED_ROLE_CODE;
    var isBuiltin = isFixedR || item.builtin === true || BUILTIN_ROLE_CODES.indexOf(code) >= 0;
    return {
      kind: 'role', fixed: isFixedR, builtin: isBuiltin,
      canRename: !isFixedR,
      deleteMode: isFixedR ? 'hidden' : (isBuiltin ? 'disabled' : 'enabled'),
      deleteDisabledTitle: isBuiltin && !isFixedR ? MSG.roleDeleteDisabledTitle : '',
      note: isFixedR ? MSG.roleNoteFixed : ''
    };
  }

  function inUseText(kind, count) {
    var n = toCount(count);
    if (kindOf(kind) === 'role') return '该角色仍被 ' + n + ' 位成员使用，请先迁移这些人后再删除。';
    return '该部门仍被 ' + n + ' 位成员使用，请先迁移这些人后再删除。';
  }

  /** 点「删除」后的决策：blocked（被引用/固定不可删）或 confirm（N=0 二次确认）。 */
  function deleteDecision(kind, item) {
    var k = kindOf(kind);
    item = item || {};
    var st = rowState(k, item);
    if (st.fixed) {
      return { action: 'blocked', title: MSG.blockTitle, message: k === 'role' ? MSG.roleFixedDelete : MSG.deptFixedDelete, button: MSG.know, count: 0 };
    }
    if (st.deleteMode === 'disabled') {
      return { action: 'blocked', title: MSG.blockTitle, message: MSG.roleDeleteDisabledTitle, button: MSG.know, count: 0 };
    }
    var cnt = toCount(item.count);
    if (cnt > 0) {
      return { action: 'blocked', title: MSG.blockTitle, message: inUseText(k, cnt), button: MSG.know, count: cnt };
    }
    return {
      action: 'confirm', title: k === 'role' ? MSG.confirmRoleTitle : MSG.confirmDeptTitle, message: MSG.confirmBody,
      cancel: MSG.cancel, confirm: MSG.confirmDelete, count: 0
    };
  }

  function usageLabel(count) { return toCount(count) + ' 人使用'; }

  /** 成员表单-部门候选：字典顺序（未分配固定在前）+ 保留当前自定义值（不在字典里则追加）。 */
  function memberDeptOptions(depts, current) {
    var out = [], seen = {};
    var list = Array.isArray(depts) ? depts : [];
    var hasFixed = false;
    list.forEach(function (d) {
      var name = typeof d === 'string' ? trimStr(d) : trimStr(d && d.name);
      if (!name || seen[name]) return;
      seen[name] = true;
      if (name === FIXED_DEPT) hasFixed = true;
      out.push(name);
    });
    if (!hasFixed) out.unshift(FIXED_DEPT);
    else out.sort(function (a, b) { if (a === FIXED_DEPT) return -1; if (b === FIXED_DEPT) return 1; return 0; });
    var cur = trimStr(current);
    if (cur && !seen[cur]) out.push(cur);
    return out;
  }

  /** 成员表单-角色候选：字典角色（不含固定「负责人」行；value=code，text=label）+ 保留当前自定义 code。 */
  function memberRoleOptions(roles, currentCode, currentLabel) {
    var out = [], seen = {};
    var list = Array.isArray(roles) ? roles : [];
    list.forEach(function (r) {
      if (!r || typeof r !== 'object') return;
      var code = trimStr(r.code);
      if (!code || code === FIXED_ROLE_CODE || r.fixed === true) return;
      if (seen[code]) return;
      seen[code] = true;
      out.push({ code: code, label: trimStr(r.label) || (BUILTIN_ROLE_DEFAULT_LABELS[code] || code), perm: trimStr(r.perm), builtin: r.builtin === true || BUILTIN_ROLE_CODES.indexOf(code) >= 0 });
    });
    if (!out.length) {
      BUILTIN_ROLE_CODES.forEach(function (c) { out.push({ code: c, label: BUILTIN_ROLE_DEFAULT_LABELS[c], perm: c, builtin: true }); seen[c] = true; });
    }
    var cur = trimStr(currentCode);
    if (cur && out.length && !seen[cur]) {
      out.push({ code: cur, label: trimStr(currentLabel) || cur, perm: '', builtin: false, custom: true });
    }
    return out;
  }

  function roleLabelByCode(roles, code) {
    var c = trimStr(code);
    if (c === FIXED_ROLE_CODE) return FIXED_ROLE_LABEL;
    var list = Array.isArray(roles) ? roles : [];
    for (var i = 0; i < list.length; i++) {
      if (list[i] && trimStr(list[i].code) === c) return trimStr(list[i].label) || c;
    }
    return c;
  }

  /** role_dict code → label 映射（始终含负责人 fixed；缺内置三枚举时补默认 label；自定义 code 按字典 label）。 */
  function roleLabelMap(roles) {
    var map = {};
    map[FIXED_ROLE_CODE] = FIXED_ROLE_LABEL;
    BUILTIN_ROLE_CODES.forEach(function (c) { map[c] = BUILTIN_ROLE_DEFAULT_LABELS[c]; });
    var list = Array.isArray(roles) ? roles : [];
    list.forEach(function (r) {
      if (!r || typeof r !== 'object') return;
      var code = trimStr(r.code);
      if (!code) return;
      var label = trimStr(r.label);
      if (label) map[code] = label;
    });
    return map;
  }

  /** 合并 role_dict label 映射：baseMap（如历史/内置）← role_dict 字典覆盖；用于成员列表/详情按 perm 回显角色名。 */
  function mergeRoleLabelMap(roles, baseMap) {
    var out = {};
    var base = (baseMap && typeof baseMap === 'object') ? baseMap : {};
    Object.keys(base).forEach(function (k) { out[k] = base[k]; });
    var m = roleLabelMap(roles);
    Object.keys(m).forEach(function (k) { out[k] = m[k]; });
    return out;
  }

  /** 后端错误体 → 前端处理：inline（就地红字）或 blocked（暂时不能删除弹窗）。 */
  function mapError(kind, err) {
    var k = kindOf(kind);
    err = err || {};
    var code = typeof err.code === 'string' ? err.code : '';
    var msg = typeof err.error === 'string' ? err.error : '';
    if (code === 'dict_in_use') {
      return { mode: 'blocked', title: MSG.blockTitle, message: msg || inUseText(k, err.count), button: MSG.know, count: toCount(err.count) };
    }
    if (code === 'duplicate_dict') return { mode: 'inline', message: msg || (k === 'role' ? MSG.roleDuplicate : MSG.deptDuplicate) };
    if (code === 'fixed_dict') return { mode: 'inline', message: msg || (k === 'role' ? MSG.roleFixedRename : MSG.deptFixedRename) };
    if (code === 'dict_not_found') return { mode: 'inline', message: msg || (k === 'role' ? MSG.roleNotFound : MSG.deptNotFound) };
    if (code === 'missing_field') return { mode: 'inline', message: msg || (k === 'role' ? MSG.roleRequired : MSG.deptRequired) };
    if (code === 'invalid_field') return { mode: 'inline', message: msg || (k === 'role' ? MSG.roleTooLong : MSG.deptTooLong) };
    return { mode: 'inline', message: msg || MSG.fallbackError };
  }

  /** 拼字典 API 路径（含 encodeURIComponent）。key 为空时返回集合路径。 */
  function dictEndpoint(kind, key) {
    var base = '/api/member-dicts/' + (kindOf(kind) === 'role' ? 'roles' : 'depts');
    var k = trimStr(key);
    return k ? (base + '/' + encodeURIComponent(k)) : base;
  }

  /** 新增/重命名请求体（与后端白名单一致：部门 {name}、角色 {label}）。 */
  function dictPayload(kind, value) {
    return kindOf(kind) === 'role' ? { label: trimStr(value) } : { name: trimStr(value) };
  }

  return {
    MAX_NAME_LEN: MAX_NAME_LEN,
    FIXED_DEPT: FIXED_DEPT,
    FIXED_ROLE_CODE: FIXED_ROLE_CODE,
    FIXED_ROLE_LABEL: FIXED_ROLE_LABEL,
    BUILTIN_ROLE_CODES: BUILTIN_ROLE_CODES.slice(),
    MSG: MSG,
    normalizeDicts: normalizeDicts,
    validateDeptName: validateDeptName,
    validateRoleLabel: validateRoleLabel,
    rowState: rowState,
    inUseText: inUseText,
    deleteDecision: deleteDecision,
    usageLabel: usageLabel,
    memberDeptOptions: memberDeptOptions,
    memberRoleOptions: memberRoleOptions,
    roleLabelByCode: roleLabelByCode,
    roleLabelMap: roleLabelMap,
    mergeRoleLabelMap: mergeRoleLabelMap,
    mapError: mapError,
    dictEndpoint: dictEndpoint,
    dictPayload: dictPayload
  };
}));
