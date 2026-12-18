/* ==========================================================================
   OPC 办公平台 · 前端应用（原生 JS，无外部依赖）
   视角：负责人工作台（总览 / 收件箱 / 群聊）、员工工作台（我的工位 / 我的群组 / 私聊负责人）、治理员群治理
   ========================================================================== */
(function () {
  'use strict';

  // 身份：正式版固定老板本机视角；本机运维模式（staff_mode）下经 #/ops 进入成员端/治理员治理
  var BOSS_USER = { id: 'boss', name: '负责人', alias: '', role: '老板', dept: '—', color: '#1d2521', is_boss: true };
  var DAYS = ['周日', '周一', '周二', '周三', '周四', '周五', '周六'];

  var ICONS = {
    home: '<rect x="3" y="3" width="7.5" height="7.5" rx="1.8"/><rect x="13.5" y="3" width="7.5" height="7.5" rx="1.8"/><rect x="3" y="13.5" width="7.5" height="7.5" rx="1.8"/><rect x="13.5" y="13.5" width="7.5" height="7.5" rx="1.8"/>',
    inbox: '<path d="M22 12h-6l-2 3h-4l-2-3H2"/><path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"/>',
    users: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    chat: '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
    desk: '<rect x="2" y="3" width="20" height="14" rx="2"/><path d="M8 21h8"/><path d="M12 17v4"/>',
    shield: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/>',
    send: '<path d="M12 19V5"/><path d="m5 12 7-7 7 7"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    chevRight: '<path d="m9 18 6-6-6-6"/>',
    arrowLeft: '<path d="m12 19-7-7 7-7"/><path d="M19 12H5"/>',
    x: '<path d="M18 6 6 18M6 6l12 12"/>',
    check: '<path d="M20 6 9 17l-5-5"/>',
    checkCircle: '<circle cx="12" cy="12" r="10"/><path d="m9 12 2 2 4-4"/>',
    alert: '<circle cx="12" cy="12" r="10"/><line x1="12" x2="12" y1="8" y2="12"/><line x1="12" x2="12.01" y1="16" y2="16"/>',
    lock: '<rect width="18" height="11" x="3" y="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>',
    flag: '<path d="M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1z"/><line x1="4" x2="4" y1="22" y2="15"/>',
    reply: '<polyline points="9 14 4 9 9 4"/><path d="M20 20v-7a4 4 0 0 0-4-4H4"/>',
    file: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/><path d="M8 13h8M8 17h5"/>',
    spark: '<path d="M9 18h6"/><path d="M10 22h4"/><path d="M12 2a7 7 0 0 0-4 12.7c.6.5 1 1.3 1 2.3h6c0-1 .4-1.8 1-2.3A7 7 0 0 0 12 2z"/>',
    mail: '<rect width="20" height="16" x="2" y="4" rx="2"/><path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7"/>',
    map: '<path d="M3 6.5 9 4l6 2.5L21 4v13.5L15 20l-6-2.5L3 20z"/><path d="M9 4v13.5"/><path d="M15 6.5V20"/>',
    refresh: '<path d="M21 12a9 9 0 1 1-2.64-6.36"/><path d="M21 3v6h-6"/>',
    search: '<circle cx="11" cy="11" r="7"/><path d="m21 21-4.3-4.3"/>',
    chevDown: '<path d="m6 9 6 6 6-6"/>',
    req: '<path d="M9 5H7a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2h-2"/><rect x="9" y="3" width="6" height="4" rx="1"/><path d="M9 12h6M9 16h4"/>',
    idcard: '<rect x="2" y="4" width="20" height="16" rx="2"/><circle cx="8" cy="11" r="2"/><path d="M5 16.5c.6-1.2 1.7-1.8 3-1.8s2.4.6 3 1.8"/><path d="M14 10h4M14 14h3"/>',
    gear: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>',
    team: '<circle cx="8" cy="8" r="3"/><path d="M2 21v-1.5A4.5 4.5 0 0 1 6.5 15h3A4.5 4.5 0 0 1 14 19.5V21"/><circle cx="17" cy="9" r="2.5"/><path d="M17 14.5c2.8 0 5 2 5 4.5"/>'
  };

  var AUDIT_LABELS = {
    'auth.required': '未登录访问被拒',
    'status.set': '设置工位状态', 'status.clear': '清除工位状态',
    'daily.draft': '保存日报草稿', 'daily.submit': '提交日报',
    'idea.draft': '保存想法草稿', 'idea.submit': '提交想法', 'idea.share': '调整想法可见范围',
    'idea.withdraw': '撤回想法', 'idea.delete': '丢弃想法草稿', 'idea.read': '读取想法', 'idea.list': '查看想法列表',
    'group.create': '创建项目群', 'group.rename': '修改群名', 'group.invite': '邀请成员',
    'group.invite_boss': '邀请{boss}入群', 'group.accept': '{boss}接受群邀请', 'group.decline': '{boss}婉拒群邀请',
    'group.leave': '退出群聊', 'group.remove': '移除成员', 'group.dissolve': '解散群聊',
    'group.msg': '群内发言', 'group.read': '查看群聊', 'group.respond': '回应群聊邀请',
    'report.send': '发送汇报卡', 'report.read': '查阅汇报卡', 'report.list': '越权查看汇报列表',
    'report.mark': '标记群内汇报', 'governance.view_messages': '查看群聊记录（治理）',
    'desk.view': '查看工位详情',
    'pm.send': '发送私聊', 'pm.read': '查阅私聊', 'pm.list': '越权查看私聊分栏',
    'governance.disable': '停用群聊', 'governance.restore': '恢复群聊', 'governance.read': '查看群治理',
    'mcp.auth': 'MCP 鉴权', 'mcp.read': 'MCP 读取', 'mcp.tool': 'MCP 工具调用', 'mcp.token.revoke': '撤销 MCP 令牌',
    'audit.read': '读取审计日志',
    'roster.hire': '新增员工入职', 'roster.offboard': '办理离职', 'roster.slot_add': '增加预留工位',
    'dm.send': '发送私聊', 'dm.read': '阅读私聊', 'governance.view_dm': '查看私聊记录',
    'weekly.draft': '保存周报草稿', 'weekly.submit': '提交周报', 'weekly.read': '标记周报已阅',
    'okr.draft': '保存 OKR 草稿', 'okr.submit': '提交 OKR', 'okr.update': '更新 OKR 进度',
    'perf.draft': '保存绩效草稿', 'perf.confirm': '确认发布绩效'
  };

  // ---------- R-317 统一配置（读 /api/config；兼容嵌套口径 A 与平铺口径 B；缺省兜底） ----------
  // 中性开源默认（真实安装默认由 /api/config 的 config/defaults 提供；仅配置缺失时兜底）
  var CFG_NEUTRAL_DEFAULTS = {
    companyName: 'OPC', companyEn: '', shortName: 'OPC', platformTitle: '办公平台', edition: '',
    seal: 'O', bossLabel: '负责人'
  };
  var CFG_DEFAULTS = Object.assign({ version: '', port: 8792, statusExpireMinutes: 120, users: [], depts: [], boss: null }, CFG_NEUTRAL_DEFAULTS);
  var CONFIG = { cur: Object.assign({}, CFG_DEFAULTS), defaults: Object.assign({}, CFG_DEFAULTS), defaultsRaw: null, source: 'default', warning: '', loaded: false };
  function cfgStr(v) { return (v === undefined || v === null) ? '' : String(v).trim(); }
  function cfgClone(o) { return JSON.parse(JSON.stringify(o)); }
  function cfgParseShape(raw) {
    var out = {};
    if (!raw || typeof raw !== 'object') return out;
    var co = raw.company || {}, pl = raw.platform || {}, sv = raw.server || {};
    out.companyName = cfgStr(co.name); out.companyEn = cfgStr(co.nameEn || co.name_en); out.shortName = cfgStr(co.shortName || co.short_name);
    out.platformTitle = cfgStr(pl.title); out.edition = cfgStr(pl.edition); out.seal = cfgStr(pl.seal); out.bossLabel = cfgStr(pl.bossLabel || pl.boss_label);
    out.port = typeof sv.port === 'number' ? sv.port : undefined;
    out.statusExpireMinutes = typeof sv.statusExpireMinutes === 'number' ? sv.statusExpireMinutes : undefined;
    out.users = Array.isArray(raw.members) ? raw.members : [];
    out.depts = Array.isArray(raw.departments) ? raw.departments : [];
    out.boss = raw.boss || null;
    out.pageTitleRaw = cfgStr(raw.page_title);
    return out;
  }
  function cfgComposePageTitle(c) {
    var title = c.platformTitle || '办公平台';
    var ed = c.edition || '';
    if (ed && title.indexOf(ed) < 0) title += ' ' + ed;
    return (c.companyName || CFG_DEFAULTS.companyName) + ' · ' + title;
  }
  function normalizeConfig(payload, base) {
    payload = payload || {};
    var rawCfg = (payload.config && typeof payload.config === 'object') ? payload.config : {};
    var baseCfg = base || CFG_DEFAULTS;
    var parsed = cfgParseShape(rawCfg);
    var keys = ['companyName', 'companyEn', 'platformTitle', 'edition', 'seal', 'bossLabel'];
    var out = {};
    keys.forEach(function (k) { out[k] = parsed[k] || baseCfg[k] || CFG_DEFAULTS[k]; });
    // 选填英文名/简称：配置明确为空时保留空串（不回落默认值），供全站隐藏相关位置
    if (rawCfg && rawCfg.company && typeof rawCfg.company === 'object') {
      if (Object.prototype.hasOwnProperty.call(rawCfg.company, 'nameEn') || Object.prototype.hasOwnProperty.call(rawCfg.company, 'name_en')) out.companyEn = parsed.companyEn || '';
      if (Object.prototype.hasOwnProperty.call(rawCfg.company, 'shortName') || Object.prototype.hasOwnProperty.call(rawCfg.company, 'short_name')) out.shortName = parsed.shortName || '';
    } else {
      out.shortName = parsed.shortName || baseCfg.shortName || '';
    }
    out.port = parsed.port || baseCfg.port || CFG_DEFAULTS.port;
    out.statusExpireMinutes = parsed.statusExpireMinutes || baseCfg.statusExpireMinutes || CFG_DEFAULTS.statusExpireMinutes;
    out.users = (parsed.users && parsed.users.length) ? parsed.users : (baseCfg.users || []);
    out.depts = (parsed.depts && parsed.depts.length) ? parsed.depts : (baseCfg.depts || []);
    out.boss = parsed.boss || baseCfg.boss || null;
    var warning = cfgStr(payload.warning);
    var badName = false;
    if (out.companyName.length < 2 || out.companyName.length > 40) {
      out.companyName = CFG_DEFAULTS.companyName;
      badName = true;
      if (!warning) warning = '配置中的公司名称不合法（需 2–40 字），已使用默认名称「' + CFG_DEFAULTS.companyName + '」';
    }
    out.pageTitle = (!badName && parsed.pageTitleRaw) ? parsed.pageTitleRaw : cfgComposePageTitle(out);
    return { cfg: out, warning: warning };
  }
  function cfg() { return CONFIG.cur; }
  function bossLabel() { return CONFIG.cur.bossLabel || CFG_NEUTRAL_DEFAULTS.bossLabel; }
  function companyLabel() { return CONFIG.cur.companyName || CFG_NEUTRAL_DEFAULTS.companyName; }
  function bossSeal() { var ch = Array.from(bossLabel()); return ch[0] || Array.from(CFG_NEUTRAL_DEFAULTS.bossLabel)[0]; }
  function displayNameOf(u) { if (!u) return ''; return (u.id === 'boss' || u.is_boss || u.sender_id === 'boss') ? bossLabel() : (u.name || ''); }
  function displayOwnerName(g) {
    if (!g) return '';
    if (g.owner_id === 'boss' || (g.owner && (g.owner.id === 'boss' || g.owner.is_boss))) return bossLabel();
    return g.owner_name || (g.owner && g.owner.name) || '';
  }
  // 后端 R-334 合入前，服务端系统消息/错误文案可能仍带安装默认称谓；按当前称谓本地化展示（不改变用户消息正文）
  var SERVER_LEGACY_BOSS = '\u738b\u603b';
  function localizeBossText(t) {
    var v = String(t == null ? '' : t);
    var label = bossLabel();
    // R-337：当前称谓本身包含旧称谓子串时不替换（避免重复拼接）；引号内（群名/称谓）保留原文
    if (label === SERVER_LEGACY_BOSS || label.indexOf(SERVER_LEGACY_BOSS) >= 0) return v;
    return v.split(/(「[^」]*」|“[^”]*”|"[^"]*")/).map(function (seg, i) {
      return (i % 2 === 1) ? seg : seg.split(SERVER_LEGACY_BOSS).join(label);
    }).join('');
  }
  function auditLabel(action) {
    var tpl = AUDIT_LABELS[action] || action;
    return String(tpl).replace(/\{boss\}/g, bossLabel());
  }
  function applyBrand() {
    var c = CONFIG.cur;
    BOSS_USER.name = bossLabel();
    document.title = c.pageTitle;
    var nameEl = document.querySelector('.brand-name'); if (nameEl) nameEl.textContent = c.companyName;
    var sealEl = document.querySelector('.seal');
    if (sealEl) {
      var st = c.seal || c.companyName.slice(0, 1);
      sealEl.textContent = st.length > 1 ? st.slice(0, 2) : st;
      sealEl.classList.toggle('seal-long', st.length > 1);
    }
    var brand = document.getElementById('brandLink');
    if (brand) brand.setAttribute('aria-label', c.companyName + ' · ' + c.platformTitle + (c.edition && c.platformTitle.indexOf(c.edition) < 0 ? ' ' + c.edition : ''));
    var sub = document.getElementById('brandSub');
    if (sub) {
      var subTxt = c.pageTitle.indexOf(c.companyName + ' · ') === 0 ? c.pageTitle.slice(c.companyName.length + 3) : (c.platformTitle + (c.edition && c.platformTitle.indexOf(c.edition) < 0 ? ' ' + c.edition : ''));
      sub.textContent = subTxt;
    }
  }
  async function loadConfig() {
    try {
      var r = await api('/api/config', { noAuth: true });
      var n = normalizeConfig(r, CFG_DEFAULTS);
      CONFIG.cur = n.cfg; CONFIG.defaults = Object.assign({}, CFG_DEFAULTS);
      CONFIG.source = 'config';
      CONFIG.warning = n.warning || '';
      CONFIG.defaultsRaw = (r && r.defaults) ? r.defaults : null;
    } catch (e) {
      CONFIG.cur = Object.assign({}, CFG_DEFAULTS);
      CONFIG.cur.pageTitle = cfgComposePageTitle(CONFIG.cur);
      CONFIG.defaults = Object.assign({}, CFG_DEFAULTS);
      CONFIG.defaults.pageTitle = cfgComposePageTitle(CONFIG.defaults);
      CONFIG.source = 'default'; CONFIG.warning = '';
    }
    CONFIG.loaded = true;
    applyBrand();
    if (CONFIG.warning) notifyWarn('配置读取失败，已使用默认配置：' + CONFIG.warning);
  }
  // ---------- R-328 系统配置页（#/boss/settings；仅老板；依 PRD v0.2 + UI 稿） ----------
  var CFG_PAGE_FIELDS = [
    { key: 'companyName', sec: 'company', sk: 'name', group: 'brand', label: '公司名称（中文）', required: true, min: 2, max: 40, re: /^[^\x00-\x1f\x7f<>\u2028\u2029]+$/, ph: '如：星河科技', hint: '2–40 字，将显示在顶栏、页签标题与欢迎语' },
    { key: 'companyEn', sec: 'company', sk: 'nameEn', group: 'brand', label: '公司英文名', required: false, min: 2, max: 60, re: /^[A-Za-z0-9 &.,'-]*$/, ph: '如：Xinghe Tech', hint: '选填；留空时全站不显示英文名' },
    { key: 'shortName', sec: 'company', sk: 'shortName', group: 'brand', label: '公司简称', required: false, min: 2, max: 12, re: /^[0-9A-Za-z一-鿿]*$/, ph: '如：星河', hint: '选填；用于空间较窄处' },
    { key: 'platformTitle', sec: 'platform', sk: 'title', group: 'platform', label: '平台标题', required: true, min: 2, max: 20, re: /^[^\x00-\x1f\x7f<>\u2028\u2029]+$/, ph: '如：办公平台', hint: '' },
    { key: 'edition', sec: 'platform', sk: 'edition', group: 'platform', label: '版本显示', required: false, min: 0, max: 20, re: /^[0-9A-Za-z一-鿿 .·-]*$/, ph: '如：正式版', hint: '选填；留空时按默认值显示' },
    { key: 'seal', sec: 'platform', sk: 'seal', group: 'platform', label: '印章字', required: true, min: 1, max: 1, re: /^[一-鿿A-Za-z]$/, ph: '例', hint: '1 个汉字或 1 个英文字母（小写字母自动转大写）' },
    { key: 'bossLabel', sec: 'platform', sk: 'bossLabel', group: 'platform', label: '老板称谓', required: true, min: 2, max: 10, re: /^[一-鿿A-Za-z0-9]+$/, ph: '如：负责人', hint: '保存后全站同步：欢迎语、顶栏、老板主位标签、员工端与治理页固定文案' }
  ];
  function cfgFieldByKey(k) { for (var i = 0; i < CFG_PAGE_FIELDS.length; i++) if (CFG_PAGE_FIELDS[i].key === k) return CFG_PAGE_FIELDS[i]; return null; }
  function cfgCharLen(s) { return Array.from(String(s == null ? '' : s)).length; }
  function cfgProtDefault() { return { hard_uids: [], second_uids: [] }; }
  function cfgEmptyDraft() { return { companyName: '', companyEn: '', shortName: '', platformTitle: '', edition: '', seal: '', bossLabel: '', hard_uids: [], second_uids: [] }; }
  function cfgDraftFromState() {
    var c = CONFIG.cur || {};
    var d = cfgEmptyDraft();
    ['companyName', 'companyEn', 'shortName', 'platformTitle', 'edition', 'seal', 'bossLabel'].forEach(function (k) { d[k] = c[k] || ''; });
    return d;
  }
  function cfgDefaultsDraft() {
    var raw = (CONFIG.defaultsRaw && typeof CONFIG.defaultsRaw === 'object') ? CONFIG.defaultsRaw : null;
    if (!raw) return Object.assign({}, CFG_NEUTRAL_DEFAULTS);
    var co = raw.company || {}, pl = raw.platform || {};
    return {
      companyName: cfgStr(co.name) || CFG_NEUTRAL_DEFAULTS.companyName,
      companyEn: cfgStr(co.nameEn || co.name_en),
      shortName: cfgStr(co.shortName || co.short_name),
      platformTitle: cfgStr(pl.title) || CFG_NEUTRAL_DEFAULTS.platformTitle,
      edition: cfgStr(pl.edition) || CFG_NEUTRAL_DEFAULTS.edition,
      seal: cfgStr(pl.seal) || CFG_NEUTRAL_DEFAULTS.seal,
      bossLabel: cfgStr(pl.bossLabel || pl.boss_label) || CFG_NEUTRAL_DEFAULTS.bossLabel
    };
  }
  function cfgDefaultEdition() {
    var d = cfgDefaultsDraft();
    return d.edition || CFG_NEUTRAL_DEFAULTS.edition;
  }
  function cfgValidateField(f, raw) {
    var v = String(raw == null ? '' : raw).trim();
    var n = cfgCharLen(v);
    if (f.key === 'companyName') {
      if (!v) return '请填写公司名称';
      if (n < 2 || n > 40) return '公司名称需 2–40 字，当前 ' + n + ' 字';
      if (!f.re.test(v)) return '公司名称不能包含 < > 或控制字符';
      return '';
    }
    if (f.key === 'companyEn') {
      if (!v) return '';
      if (n < 2 || n > 60) return '公司英文名需 2–60 个字符，当前 ' + n + ' 个';
      if (!f.re.test(v)) return "公司英文名只能使用英文、数字、空格与 & . , - '";
      return '';
    }
    if (f.key === 'shortName') {
      if (!v) return '';
      if (n < 2 || n > 12) return '公司简称需 2–12 字，当前 ' + n + ' 字';
      if (!f.re.test(v)) return '公司简称只能使用中文、字母和数字';
      return '';
    }
    if (f.key === 'platformTitle') {
      if (!v) return '请填写平台标题';
      if (n < 2 || n > 20) return '平台标题需 2–20 字，当前 ' + n + ' 字';
      if (!f.re.test(v)) return '平台标题不能包含 < > 或控制字符';
      return '';
    }
    if (f.key === 'edition') {
      if (!v) return '';
      if (n > 20) return '版本显示最多 20 个字符，当前 ' + n + ' 个';
      if (!f.re.test(v)) return '版本显示只能使用数字、字母、中文、空格与 . · -';
      return '';
    }
    if (f.key === 'seal') {
      if (!v) return '请填写印章字';
      if (!f.re.test(v)) return '印章字只能填 1 个汉字或 1 个英文字母';
      return '';
    }
    if (f.key === 'bossLabel') {
      if (!v) return '请填写老板称谓';
      if (n < 2 || n > 10) return '老板称谓需 2–10 字，当前 ' + n + ' 字';
      if (!f.re.test(v)) return '老板称谓只能使用中文、字母和数字';
      return '';
    }
    return '';
  }
  function cfgValidateProtection() {
    var d = S.cfgDraft || cfgEmptyDraft();
    var hard = d.hard_uids || [], second = d.second_uids || [];
    var out = { hard: '', second: '', global: '' };
    if (!hard.length) out.hard = '硬锁名单至少保留 1 人（关键角色不可开除）。';
    if (!second.length) out.second = '二级保护名单至少保留 1 人。';
    var seen = {}, dup = false, bad = false;
    hard.concat(second).forEach(function (u) { if (seen[u]) dup = true; seen[u] = true; });
    var validIds = {};
    (S.cfgCandidates || []).forEach(function (m) { validIds[m.id] = true; });
    if (Object.keys(validIds).length) hard.concat(second).forEach(function (u) { if (!validIds[u]) bad = true; });
    if (dup) out.global = '同一成员不能同时在两组，请检查名单。';
    else if (bad) out.global = '只能选择在岗正式成员（不含' + bossLabel() + '与临时员工）。';
    return out;
  }
  function cfgProtErrorText() {
    var pe = cfgValidateProtection();
    if (pe.hard) return pe.hard;
    if (pe.second) return pe.second;
    return pe.global || '';
  }
  function cfgPreviewVal(key) {
    var f = cfgFieldByKey(key);
    var d = S.cfgDraft || cfgEmptyDraft();
    var raw = String(d[key] == null ? '' : d[key]).trim();
    if (raw) {
      if (!f || !cfgValidateField(f, raw)) return raw;
    } else {
      // 预览跟随当前输入：选填空值即隐藏/按默认显示，不沿用已保存旧值
      if (key === 'edition') return cfgDefaultEdition();
      if (key === 'companyEn' || key === 'shortName') return '';
    }
    var saved = S.cfgSaved || {};
    var sv = String(saved[key] == null ? '' : saved[key]).trim();
    if (sv && f && !cfgValidateField(f, sv)) return sv;
    if (key === 'edition') return cfgDefaultEdition();
    var dft = cfgDefaultsDraft();
    return dft[key] || CFG_NEUTRAL_DEFAULTS[key] || '';
  }
  function cfgPreviewTitleText() {
    var name = cfgPreviewVal('companyName');
    var title = cfgPreviewVal('platformTitle');
    var ed = cfgPreviewVal('edition');
    if (ed && title.indexOf(ed) < 0) title += ' ' + ed;
    return name + ' · ' + title;
  }
  function cfgBrandSubText() {
    var title = cfgPreviewVal('platformTitle');
    var ed = cfgPreviewVal('edition');
    if (ed && title.indexOf(ed) < 0) title += ' ' + ed;
    return title;
  }
  function cfgUpdatePreview() {
    if (!S.cfgDraft) return;
    var name = cfgPreviewVal('companyName');
    var seal = cfgPreviewVal('seal');
    var boss = cfgPreviewVal('bossLabel');
    var en = cfgPreviewVal('companyEn');
    var sn = cfgPreviewVal('shortName');
    var el;
    el = document.getElementById('cfgPreviewSeal'); if (el) el.textContent = seal.slice(0, 1);
    el = document.getElementById('cfgPreviewName'); if (el) el.textContent = name;
    el = document.getElementById('cfgPreviewSub'); if (el) el.textContent = cfgBrandSubText();
    el = document.getElementById('cfgPreviewTabText'); if (el) { el.textContent = cfgPreviewTitleText(); el.title = cfgPreviewTitleText(); }
    el = document.getElementById('cfgPreviewGreeting'); if (el) el.textContent = greeting() + '，' + boss + '。';
    el = document.getElementById('cfgPreviewEn'); if (el) el.textContent = '英文名：' + (en || '（未填写，不显示）');
    el = document.getElementById('cfgPreviewSn'); if (el) el.textContent = '简称：' + (sn || '（未填写，不显示）');
    el = document.getElementById('cfgPreviewBoss'); if (el) el.textContent = '老板主位标签：' + boss;
    el = document.getElementById('cfgPreviewSealSide'); if (el) el.textContent = seal.slice(0, 1);
    var tSeal = document.querySelector('.cfg-preview-toggle .seal'); if (tSeal) tSeal.textContent = seal.slice(0, 1);
    var tName = document.querySelector('.cfg-preview-toggle-text .brand-name'); if (tName) tName.textContent = name;
    var tSub = document.querySelector('.cfg-preview-toggle-text .cfg-preview-title'); if (tSub) tSub.textContent = cfgBrandSubText();
    var chip = document.getElementById('cfgPreviewChip');
    if (chip) { chip.textContent = S.cfgDirty ? '预览，保存后生效' : '已生效'; chip.className = 'chip-xs ' + (S.cfgDirty ? 'accent' : 'ok'); }
    var chipMini = document.getElementById('cfgPreviewChipMini');
    if (chipMini) { chipMini.textContent = S.cfgDirty ? '预览，保存后生效' : '已生效'; chipMini.className = 'chip-xs ' + (S.cfgDirty ? 'accent' : 'ok'); }
    var rb = document.getElementById('cfgRestoreBtn');
    if (rb) { var isDef = cfgIsDefault(); rb.disabled = isDef; rb.title = isDef ? '当前已是默认配置' : '恢复默认'; }
    var dirtyNote = document.getElementById('cfgFormFootHint'); if (dirtyNote) dirtyNote.textContent = S.cfgDirty ? '有未保存的修改' : '';
  }
  function cfgIsDefault() {
    var d = S.cfgDraft || cfgEmptyDraft();
    var df = cfgDefaultsDraft();
    return CFG_PAGE_FIELDS.every(function (f) { return String(d[f.key] == null ? '' : d[f.key]).trim() === String(df[f.key] == null ? '' : df[f.key]).trim(); });
  }
  function cfgSetErrorUI(key, msg) {
    var wrap = document.querySelector('[data-cfg-wrap="' + key + '"]');
    var errEl = document.getElementById('cfgErr-' + key);
    var inp = document.getElementById('cfg-' + key);
    if (errEl) { errEl.innerHTML = msg ? '<span class="cfg-err-ico" aria-hidden="true">!</span>' + esc(msg) : ''; }
    if (wrap) wrap.classList.toggle('has-error', !!msg);
    if (inp) { if (msg) inp.setAttribute('aria-invalid', 'true'); else inp.removeAttribute('aria-invalid'); }
  }
  function cfgFieldHTML(f, d) {
    var v = d[f.key] == null ? '' : String(d[f.key]);
    var n = cfgCharLen(String(v).trim());
    var count = f.key === 'seal' ? '' : (n + '/' + f.max);
    var touched = !!(S.cfgTouched && S.cfgTouched[f.key]);
    var srvErr = (S.cfgServerErrors && S.cfgServerErrors[f.key]) || '';
    var err = touched ? (srvErr || cfgValidateField(f, v)) : '';
    var hintTxt = f.key === 'edition' ? ('选填；留空时按默认值「' + cfgDefaultEdition() + '」显示') : f.hint;
    var star = f.required ? '<span class="cfg-req" aria-hidden="true">*</span>' : '';
    var reqAttr = f.required ? ' required aria-required="true"' : '';
    if (f.key === 'seal') {
      var sealVal = cfgPreviewVal('seal').slice(0, 1);
      return '<div class="field cfg-field' + (err ? ' has-error' : '') + '" data-cfg-wrap="seal">' +
        '<label for="cfg-seal"><span>' + esc(f.label) + ' ' + star + '</span></label>' +
        '<div class="cfg-seal-row">' +
          '<input class="input cfg-input-seal" id="cfg-seal" name="seal" data-cfg-field="seal" value="' + esc(v) + '" maxlength="1" autocomplete="off" placeholder="' + esc(f.ph) + '"' + reqAttr + ' aria-describedby="cfgErr-seal">' +
          '<span class="seal" id="cfgPreviewSealSide" aria-hidden="true">' + esc(sealVal) + '</span>' +
          '<div class="cfg-seal-meta"><span class="cfg-hint" id="cfgHint-seal">' + esc(hintTxt) + '</span><span class="cfg-hint">显示在顶栏与页签图标位</span></div>' +
        '</div>' +
        '<div class="cfg-field-foot"><div class="cfg-error" id="cfgErr-seal" role="alert">' + (err ? '<span class="cfg-err-ico" aria-hidden="true">!</span>' + esc(err) : '') + '</div><span class="cfg-count" aria-hidden="true"></span></div>' +
      '</div>';
    }
    return '<div class="field cfg-field' + (err ? ' has-error' : '') + '" data-cfg-wrap="' + f.key + '">' +
      '<label for="cfg-' + f.key + '"><span>' + esc(f.label) + ' ' + star + '</span></label>' +
      '<input class="input" id="cfg-' + f.key + '" name="' + f.key + '" data-cfg-field="' + f.key + '" value="' + esc(v) + '" maxlength="' + f.max + '" autocomplete="off" placeholder="' + esc(f.ph) + '"' + reqAttr + ' aria-describedby="cfgErr-' + f.key + '">' +
      '<div class="cfg-field-foot"><div class="cfg-hint" id="cfgHint-' + f.key + '">' + esc(hintTxt) + '</div><div class="cfg-error" id="cfgErr-' + f.key + '" role="alert">' + (err ? '<span class="cfg-err-ico" aria-hidden="true">!</span>' + esc(err) : '') + '</div><span class="cfg-count" id="cfgCount-' + f.key + '" aria-hidden="true">' + esc(count) + '</span></div>' +
    '</div>';
  }
  function cfgCandById(uid) {
    var list = S.cfgCandidates || [];
    for (var i = 0; i < list.length; i++) if (list[i].id === uid) return list[i];
    return null;
  }
  function cfgProtChipHTML(uid, group) {
    var u = cfgCandById(uid) || { id: uid, name: uid, alias: '', role: '' };
    var gLabel = group === 'hard' ? '硬锁' : '二级保护';
    return '<span class="cfg-prot-chip" data-uid="' + esc(uid) + '">' + avatar(u, 'xs') +
      '<span class="cfg-prot-name">' + esc(u.name || uid) + '</span>' + (u.alias ? '<span class="cfg-prot-alias">' + esc(u.alias) + '</span>' : '') +
      '<button type="button" class="cfg-prot-x" data-act="cfg-prot-remove" data-group="' + group + '" data-uid="' + esc(uid) + '" aria-label="将 ' + esc((u.name || uid)) + ' 从' + gLabel + '名单移除">×</button></span>';
  }
  function cfgProtBoxHTML(group, title, iconName, countKey, hintTxt, keyField) {
    var d = S.cfgDraft || cfgEmptyDraft();
    var uids = d[countKey] || [];
    var chips = uids.length ? uids.map(function (u) { return cfgProtChipHTML(u, group); }).join('') : '<div class="cfg-prot-empty">还没有成员，点下方添加</div>';
    var errTxt = (S.cfgProtShown && S.cfgProtShown[group]) ? (S.cfgProtShown[group] || '') : '';
    return '<div class="cfg-prot-box' + (errTxt ? ' has-error' : '') + '" data-prot-box="' + group + '">' +
      '<div class="cfg-prot-head"><div class="cfg-prot-title">' + icon(iconName, 'ico-sm') + '<span>' + title + '</span> <span class="cfg-prot-key">' + keyField + '</span> <span class="cfg-req" aria-hidden="true">*</span></div><span class="cfg-prot-n">' + uids.length + ' 人</span></div>' +
      '<div class="cfg-prot-hint">' + hintTxt + '</div>' +
      '<div class="cfg-prot-chips">' + chips + '</div>' +
      '<button type="button" class="btn btn-ghost btn-sm cfg-prot-add" data-act="cfg-prot-add" data-group="' + group + '" aria-haspopup="dialog">' + icon('plus', 'ico-sm') + '添加成员</button>' +
      '<div class="cfg-error cfg-prot-err" id="cfgProtErr-' + group + '" role="alert">' + (errTxt ? '<span class="cfg-err-ico" aria-hidden="true">!</span>' + esc(errTxt) : '') + '</div>' +
    '</div>';
  }
  // ---------- R-332 系统信息与数据备份卡（配置页底部；仅老板可读可备） ----------
  function sysbkFormatSize(n) {
    n = Number(n) || 0;
    if (n < 1024) return n + ' B';
    if (n < 1024 * 1024) return (n / 1024).toFixed(1) + ' KB';
    return (n / 1024 / 1024).toFixed(1) + ' MB';
  }
  function sysbkFormatTime(iso, withSec) {
    if (!iso) return '';
    var d = new Date(iso);
    if (isNaN(d.getTime())) return '';
    function p2(n) { return (n < 10 ? '0' : '') + n; }
    return p2(d.getHours()) + ':' + p2(d.getMinutes()) + (withSec === false ? '' : ':' + p2(d.getSeconds()));
  }
  async function sysbkLoad() {
    if (!S.isBoss) return;
    if (!S.sysbk) S.sysbk = { data: null, error: '', loading: false };
    S.sysbk.loading = true; S.sysbk.error = '';
    try {
      var d = await api('/api/system/status');
      S.sysbk.data = (d && typeof d === 'object') ? d : null;
    } catch (e) {
      S.sysbk.error = (e && e.message) ? e.message : '系统信息读取失败';
    }
    S.sysbk.loading = false;
  }
  async function sysbkReloadAndRender() {
    await sysbkLoad();
    if (S.route && S.route.page === 'boss-settings') render();
  }
  function sysbkCardHTML() {
    var b = S.sysbk || {};
    var head = '<div class="card-head"><h2 class="card-title">系统信息与数据备份</h2><span class="card-note">仅' + esc(bossLabel()) + '可见</span></div>';
    if (b.loading && !b.data) {
      return '<section class="card sysbk-card" aria-label="系统信息与数据备份">' + head + '<div class="sysbk-body"><p class="sysbk-muted">正在读取系统信息…</p></div></section>';
    }
    if (b.error && !b.data) {
      return '<section class="card sysbk-card" aria-label="系统信息与数据备份">' + head + '<div class="sysbk-body"><div class="sysbk-err" role="alert">' + esc(b.error) + '</div><div class="sysbk-actions"><button type="button" class="btn btn-sm" data-act="sysbk-retry">重试</button></div></div></section>';
    }
    var d = b.data || {};
    var ver = d.version || {};
    var df = d.data_file || {};
    var bk = d.backups || {};
    var auto = bk.auto || {};
    var man = bk.manual || {};
    var verText = ver.brand || ver.app || '—';
    var dataLine = (df.name ? esc(df.name) : '—') + ' · ' + esc(sysbkFormatSize(df.size_bytes)) + (df.mtime ? ' · 最近写入 ' + esc(sysbkFormatTime(df.mtime, false)) : '');
    var autoTxt = (Number(auto.count) > 0 && auto.latest_at)
      ? ('最近 ' + esc(sysbkFormatTime(auto.latest_at)) + ' · ' + esc(String(auto.count)) + '/' + esc(String(auto.limit || 7)) + ' 份（保留最近 7 份）')
      : '暂无备份';
    var manTxt = (Number(man.count) > 0 && man.latest_at)
      ? ('最近 ' + esc(sysbkFormatTime(man.latest_at)) + ' · 共 ' + esc(String(man.count)) + ' 份（不自动删除）')
      : '暂无手动备份';
    var writable = d.backup_dir_writable !== false;
    var rows = [
      ['当前版本', esc(verText)],
      ['运行状态', '本机服务运行中'],
      ['数据文件', dataLine],
      ['自动备份', autoTxt],
      ['手动备份', manTxt]
    ].map(function (r) {
      return '<div class="sysbk-row"><span class="sysbk-k">' + r[0] + '</span><span class="sysbk-v">' + r[1] + '</span></div>';
    }).join('');
    var note = '<p class="sysbk-note">备份保存在本机；升级或大批量改动前建议先点「立即备份」。</p>';
    if (!writable) note += '<p class="sysbk-err" role="status">备份目录暂不可写，请检查磁盘空间或目录权限。</p>';
    var btn = '<button type="button" class="btn sysbk-btn" data-act="sysbk-open"' + ((!writable || b.loading) ? ' disabled' : '') + '>' + (b.loading ? '读取中…' : '立即备份') + '</button>';
    return '<section class="card sysbk-card" aria-label="系统信息与数据备份">' + head +
      '<div class="sysbk-body">' + rows + note +
      '<div class="sysbk-actions">' + btn + '</div></div></section>';
  }
  function openSysbkModal() {
    openModal(modalHead('立即备份当前数据？') +
      '<div class="modal-body">' +
        '<p class="empty-text" style="margin:0 0 10px">将在本机生成一份新的手动备份（不纳入自动 7 份轮转、不会自动删除），不中断服务、不影响正在使用的数据。</p>' +
        '<div class="form-error sysbk-modal-error" role="alert"></div>' +
      '</div>' +
      '<div class="modal-foot"><button type="button" class="btn" data-act="modal-close" data-autofocus="1">取消</button><button type="button" class="btn btn-primary" data-act="sysbk-confirm">确认备份</button></div>');
  }
  async function submitSysbkBackup(btn) {
    var box = document.querySelector('#modalRoot .sysbk-modal-error');
    function fail(msg) { if (box) { box.textContent = msg; box.classList.add('show'); } }
    if (btn) { btn.disabled = true; btn.dataset.label = btn.textContent; btn.textContent = '备份中…'; }
    S.modalBusy = true;
    try {
      var d = await api('/api/backup', { method: 'POST', body: { confirm: true } });
      S.modalBusy = false;
      closeModal();
      notify('已备份：' + ((d && d.file_name) ? d.file_name : ''), 3000);
      await sysbkLoad();
      if (S.route && S.route.page === 'boss-settings') render();
    } catch (e) {
      S.modalBusy = false;
      fail((e && e.message) ? e.message : '备份失败，请检查磁盘空间或目录权限');
      if (btn) { btn.disabled = false; btn.textContent = btn.dataset.label || '确认备份'; }
    }
  }
  function renderSettingsPage() {
    var d = S.cfgDraft || cfgEmptyDraft();
    S.cfgDraft = d;
    var groupA = CFG_PAGE_FIELDS.filter(function (f) { return f.group === 'brand'; }).map(function (f) { return cfgFieldHTML(f, d); }).join('');
    var groupB = CFG_PAGE_FIELDS.filter(function (f) { return f.group === 'platform' && f.key !== 'bossLabel'; }).map(function (f) { return cfgFieldHTML(f, d); }).join('');
    var groupC = CFG_PAGE_FIELDS.filter(function (f) { return f.key === 'bossLabel'; }).map(function (f) { return cfgFieldHTML(f, d); }).join('');
    var protHard = cfgProtBoxHTML('hard', '硬锁 · 不可开除', 'lock', 'hard_uids', '不可办理离职；接口直调返回 403', 'hard_uids');
    var protSecond = cfgProtBoxHTML('second', '二级保护', 'shield', 'second_uids', '办理离职需输入员工姓名并填写原因（二级特别确认）', 'second_uids');
    var pe = S.cfgProtShown || {};
    var protGlobalErr = pe.global || '';
    var formErr = S.cfgFormError || '';
    var name = cfgPreviewVal('companyName');
    var seal = cfgPreviewVal('seal').slice(0, 1);
    var boss = cfgPreviewVal('bossLabel');
    var en = cfgPreviewVal('companyEn');
    var sn = cfgPreviewVal('shortName');
    var isDef = cfgIsDefault();
    var chipTxt = S.cfgDirty ? '预览，保存后生效' : '已生效';
    var chipCls = S.cfgDirty ? 'accent' : 'ok';
    return '<div class="settings-page">' +
      '<div class="cfg-back-row"><a class="btn btn-ghost btn-sm" href="#/boss">' + icon('arrowLeft', 'ico-sm') + '返回工作台</a></div>' +
      '<div class="page-head settings-head">' +
        '<div><h1 class="page-title">系统配置</h1><p class="page-sub">修改公司和平台信息，保存后立即在全站生效。</p></div>' +
        '<div class="page-actions"><button type="button" class="btn btn-sm" id="cfgRestoreBtn" data-act="cfg-restore-open"' + (isDef ? ' disabled title="当前已是默认配置"' : '') + '>恢复默认</button></div>' +
      '</div>' +
      (CONFIG.warning ? '<div class="notice-bar warn cfg-warn" role="status">' + icon('alert') + '<span>' + esc(CONFIG.warning) + '</span></div>' : '') +
      '<form class="settings-grid" data-form="config-page" novalidate>' +
        '<section class="card settings-preview-card' + (S.cfgPreviewOpen ? ' is-open' : '') + '" aria-label="实时预览">' +
          '<button type="button" class="cfg-preview-toggle" data-act="cfg-preview-toggle" aria-expanded="' + (S.cfgPreviewOpen ? 'true' : 'false') + '">' +
            '<span class="seal" aria-hidden="true">' + esc(seal) + '</span>' +
            '<span class="cfg-preview-toggle-text"><span class="brand-name">' + esc(name) + '</span><span class="cfg-preview-title">' + esc(cfgBrandSubText()) + '</span></span>' +
            '<span class="cfg-preview-toggle-summary">预览 <span class="chip-xs ' + chipCls + '" id="cfgPreviewChipMini">' + chipTxt + '</span></span>' +
            '<span class="cfg-preview-chev" aria-hidden="true">' + icon('chevRight', 'ico-sm') + '</span>' +
          '</button>' +
          '<div class="card-head cfg-preview-head"><h2 class="card-title">预览 <span class="chip-xs ' + chipCls + '" id="cfgPreviewChip">' + chipTxt + '</span></h2><span class="card-note">随输入实时变化</span></div>' +
          '<div class="cfg-preview-body">' +
            '<div class="cfg-preview-brand"><span class="seal" id="cfgPreviewSeal" aria-hidden="true">' + esc(seal) + '</span>' +
              '<div class="cfg-preview-titles"><div class="brand-name" id="cfgPreviewName">' + esc(name) + '</div><div class="cfg-preview-title" id="cfgPreviewSub">' + esc(cfgBrandSubText()) + '</div></div></div>' +
            '<div class="cfg-preview-tab" aria-hidden="true"><span class="cfg-tab-dot"></span><span class="cfg-tab-text" id="cfgPreviewTabText" title="' + esc(cfgPreviewTitleText()) + '">' + esc(cfgPreviewTitleText()) + '</span></div>' +
            '<div class="cfg-preview-greeting" id="cfgPreviewGreeting">' + esc(greeting() + '，' + boss + '。') + '</div>' +
            '<div class="cfg-preview-lines">' +
              '<div id="cfgPreviewEn">英文名：' + esc(en || '（未填写，不显示）') + '</div>' +
              '<div id="cfgPreviewSn">简称：' + esc(sn || '（未填写，不显示）') + '</div>' +
              '<div id="cfgPreviewBoss">老板主位标签：' + esc(boss) + '</div>' +
            '</div>' +
            '<p class="card-foot cfg-preview-foot">印章 / 顶栏品牌 / 页签标题 / 欢迎语称谓 / 老板主位标签 / 员工端与治理页品牌，将随保存一起更新。</p>' +
          '</div>' +
        '</section>' +
        '<section class="card settings-form-card">' +
          (formErr ? '<div class="form-error show cfg-form-error" role="alert">' + esc(formErr) + '</div>' : '<div class="form-error cfg-form-error" role="alert"></div>') +
          '<div class="cfg-group"><div class="card-head"><h2 class="card-title">品牌名称</h2></div>' + groupA + '</div>' +
          '<div class="cfg-group"><div class="card-head"><h2 class="card-title">平台显示</h2></div>' + groupB + '</div>' +
          '<div class="cfg-group"><div class="card-head"><h2 class="card-title">称谓</h2></div>' + groupC + '</div>' +
          '<div class="cfg-group cfg-group-prot"><div class="card-head"><h2 class="card-title">人事保护名单</h2><span class="card-note">仅' + esc(bossLabel()) + '可改 · 随保存立即生效</span></div>' +
            '<div class="cfg-prot-grid">' + protHard + protSecond + '</div>' +
            (protGlobalErr ? '<div class="cfg-error cfg-prot-global show" role="alert"><span class="cfg-err-ico" aria-hidden="true">!</span>' + esc(protGlobalErr) + '</div>' : '') +
          '</div>' +
          '<div class="cfg-form-foot">' +
            '<span class="cfg-form-foot-hint" id="cfgFormFootHint">' + (S.cfgDirty ? '有未保存的修改' : '') + '</span>' +
            '<button type="button" class="btn cfg-cancel-btn" data-act="cfg-cancel">取消</button>' +
            '<button type="submit" class="btn btn-primary cfg-save-btn">保存配置</button>' +
          '</div>' +
        '</section>' +
      '</form>' +
      sysbkCardHTML() +
    '</div>';
  }
  function openCfgLeaveModal() {
    openModal(modalHead('有未保存的修改，确定离开？') +
      '<div class="modal-body"><p class="empty-text" style="margin:0">离开后，本次修改不会保存。</p></div>' +
      '<div class="modal-foot"><button type="button" class="btn" data-act="cfg-leave-confirm">离开</button><button type="button" class="btn btn-primary" data-act="cfg-leave-cancel" data-autofocus="1">继续编辑</button></div>');
  }
  function openCfgRestoreModal() {
    var df = cfgDefaultsDraft();
    var kv = [
      ['公司名称', df.companyName], ['英文名', df.companyEn || '（空）'], ['简称', df.shortName || '（空）'],
      ['平台标题', df.platformTitle], ['版本显示', df.edition], ['印章字', df.seal], ['老板称谓', df.bossLabel]
    ].map(function (r) { return '<div class="cfg-kv-row"><span class="cfg-kv-k">' + esc(r[0]) + '</span><span class="cfg-kv-v">' + esc(r[1]) + '</span></div>'; }).join('');
    openModal(modalHead('恢复默认配置？') +
      '<div class="modal-body">' +
        '<p class="empty-text" style="margin:0 0 10px">将回填 7 个字段为安装默认值并立即全站生效（旧配置自动留备份；人事保护名单不受影响）。</p>' +
        '<div class="cfg-kv">' + kv + '<div class="cfg-kv-note">人事保护名单：不受影响，保持已保存的名单</div></div>' +
        '<div class="form-error cfg-reset-error" role="alert"></div>' +
      '</div>' +
      '<div class="modal-foot"><button type="button" class="btn" data-act="modal-close" data-autofocus="1">取消</button><button type="button" class="btn btn-primary" data-act="cfg-restore-confirm">恢复默认</button></div>');
  }
  async function submitConfigReset(btn) {
    var errBox = document.querySelector('#modalRoot .cfg-reset-error');
    function fail(msg) { if (errBox) { errBox.textContent = msg; errBox.classList.add('show'); } }
    if (btn) { btn.disabled = true; btn.dataset.label = btn.textContent; btn.textContent = '正在恢复…'; }
    S.modalBusy = true;
    try {
      var resetRes = await api('/api/config/reset', { method: 'POST', body: {} });
      var cr = (resetRes && resetRes.config) ? resetRes : await api('/api/config', { noAuth: true });
      var ndReset = cfgApplyPayload(cr);
      closeModal();
      S.cfgDraft = Object.assign({}, ndReset, { hard_uids: ndReset.hard_uids.slice(), second_uids: ndReset.second_uids.slice() });
      S.cfgSaved = Object.assign({}, S.cfgDraft, { hard_uids: ndReset.hard_uids.slice(), second_uids: ndReset.second_uids.slice() });
      S.cfgBaseline = JSON.stringify(cfgNormDraft(S.cfgDraft)); S.cfgDirty = false; S.cfgTouched = {}; S.cfgServerErrors = {}; S.cfgFormError = ''; S.cfgProtShown = {};
      notify('已恢复默认配置并生效');
      render();
      return true;
    } catch (e) {
      S.modalBusy = false;
      fail('恢复默认失败，请重试');
      if (btn) { btn.disabled = false; btn.textContent = btn.dataset.label || '恢复默认'; }
      return false;
    }
  }
  function cfgNormDraft(d) {
    var o = {};
    CFG_PAGE_FIELDS.forEach(function (f) { o[f.key] = String(d[f.key] == null ? '' : d[f.key]).trim(); });
    o.hard_uids = (d.hard_uids || []).slice();
    o.second_uids = (d.second_uids || []).slice();
    return o;
  }
  function cfgDirtyNow() {
    var cur = cfgNormDraft(S.cfgDraft || cfgEmptyDraft());
    return JSON.stringify(cur) !== S.cfgBaseline;
  }
  function cfgApplyPayload(cr) {
    var nc = normalizeConfig(cr, CFG_DEFAULTS);
    var rawCfg = (cr && cr.config && typeof cr.config === 'object') ? cr.config : {};
    CONFIG.cur = nc.cfg; CONFIG.source = 'config'; CONFIG.warning = nc.warning || '';
    CONFIG.defaultsRaw = (cr && cr.defaults) ? cr.defaults : null;
    // 保护名单与候选（按后端最终字段兼容）
    var hrRaw = (rawCfg && rawCfg.hr && typeof rawCfg.hr === 'object') ? rawCfg.hr : {};
    var protRaw = (hrRaw.protection && typeof hrRaw.protection === 'object') ? hrRaw.protection : null;
    var prot = { hard_uids: [], second_uids: [] };
    if (protRaw) {
      prot.hard_uids = Array.isArray(protRaw.hard_uids) ? protRaw.hard_uids.filter(function (x) { return typeof x === 'string' && x; }) : [];
      prot.second_uids = Array.isArray(protRaw.second_uids) ? protRaw.second_uids.filter(function (x) { return typeof x === 'string' && x; }) : [];
    }
    // 保护名单候选只认服务端计算字段 config.hr.protection_candidates（前端不自行从 members 过滤，也不提交 candidates）
    var candRaw = Array.isArray(hrRaw.protection_candidates) ? hrRaw.protection_candidates : [];
    var cands = [];
    candRaw.forEach(function (m) {
      if (!m || typeof m !== 'object' || !m.id) return;
      cands.push({ id: String(m.id), name: m.name || String(m.id), alias: m.alias || '', role: m.role || '', dept: m.dept || '', color: m.color || '#8a8f8a' });
    });
    S.cfgCandidates = cands;
    var p = cfgParseShape(rawCfg);
    var dfDraft = cfgDefaultsDraft();
    var draft = {
      companyName: p.companyName || CONFIG.cur.companyName || '',
      companyEn: p.companyEn || '',
      shortName: p.shortName || '',
      platformTitle: p.platformTitle || CONFIG.cur.platformTitle || '',
      edition: p.edition || '',
      seal: p.seal || CONFIG.cur.seal || '',
      bossLabel: p.bossLabel || CONFIG.cur.bossLabel || '',
      hard_uids: prot.hard_uids.slice(), second_uids: prot.second_uids.slice()
    };
    // 用已保存的原始值刷新展示配置（edition 为空按默认值显示）
    CONFIG.cur.companyName = draft.companyName || CFG_NEUTRAL_DEFAULTS.companyName;
    CONFIG.cur.companyEn = draft.companyEn;
    CONFIG.cur.shortName = draft.shortName;
    CONFIG.cur.platformTitle = draft.platformTitle || dfDraft.platformTitle || CFG_NEUTRAL_DEFAULTS.platformTitle;
    CONFIG.cur.edition = draft.edition || dfDraft.edition || CFG_NEUTRAL_DEFAULTS.edition;
    CONFIG.cur.seal = draft.seal || dfDraft.seal || CFG_NEUTRAL_DEFAULTS.seal;
    CONFIG.cur.bossLabel = draft.bossLabel || dfDraft.bossLabel || CFG_NEUTRAL_DEFAULTS.bossLabel;
    CONFIG.cur.pageTitle = p.pageTitleRaw || cfgComposePageTitle(CONFIG.cur);
    applyBrand();
    S.cfgSaved = Object.assign({}, draft, { hard_uids: draft.hard_uids.slice(), second_uids: draft.second_uids.slice() });
    S.cfgPayloadDraft = draft;
    return draft;
  }
  async function submitConfigPage(form, submitBtn) {
    var d = S.cfgDraft || cfgEmptyDraft();
    S.cfgServerErrors = {};
    S.cfgTouched = {}; CFG_PAGE_FIELDS.forEach(function (f) { S.cfgTouched[f.key] = true; });
    var firstBad = null;
    CFG_PAGE_FIELDS.forEach(function (f) {
      var msg = cfgValidateField(f, d[f.key]);
      cfgSetErrorUI(f.key, msg);
      if (msg) { if (!firstBad) firstBad = document.getElementById('cfg-' + f.key); }
      else S.cfgTouched[f.key] = true;
    });
    var pe = cfgValidateProtection();
    S.cfgProtShown = {};
    if (pe.hard) S.cfgProtShown.hard = pe.hard;
    if (pe.second) S.cfgProtShown.second = pe.second;
    if (pe.global) S.cfgProtShown.global = pe.global;
    var protErr = !!(pe.hard || pe.second || pe.global);
    if (firstBad || protErr) {
      // 重新渲染以显示 D 组错误/全部 touched，再聚焦首错
      render();
      var focusEl = firstBad ? document.getElementById(firstBad.id) : document.querySelector('.cfg-prot-box.has-error .cfg-prot-add') || document.querySelector('[data-act="cfg-prot-add"]');
      if (focusEl) { try { focusEl.focus(); focusEl.scrollIntoView({ block: 'center' }); } catch (e) { /* noop */ } }
      if (!firstBad) notify('请先修正人事保护名单', 3500);
      return false;
    }
    // 必填/选填规范化（edition 空串按后端归一默认）
    var body = {
      company: { name: String(d.companyName || '').trim(), nameEn: String(d.companyEn || '').trim(), shortName: String(d.shortName || '').trim() },
      platform: { title: String(d.platformTitle || '').trim(), edition: String(d.edition || '').trim(), seal: String(d.seal || '').trim(), bossLabel: String(d.bossLabel || '').trim() },
      hr: { protection: { hard_uids: (d.hard_uids || []).slice(), second_uids: (d.second_uids || []).slice() } }
    };
    S.modalBusy = true;
    if (submitBtn) { submitBtn.disabled = true; submitBtn.setAttribute('aria-busy', 'true'); submitBtn.dataset.label = submitBtn.textContent; submitBtn.textContent = '保存中…'; }
    var cancelBtn = form ? form.querySelector('[data-act="cfg-cancel"]') : null;
    if (cancelBtn) cancelBtn.disabled = true;
    try {
      var putRes = await api('/api/config', { method: 'PUT', body: body });
      var cr = (putRes && putRes.config) ? putRes : await api('/api/config', { noAuth: true });
      var sentProt = { hard_uids: body.hr.protection.hard_uids.slice(), second_uids: body.hr.protection.second_uids.slice() };
      var nd0 = cfgApplyPayload(cr);
      if (!(cr && cr.config && cr.config.hr && cr.config.hr.protection)) { nd0.hard_uids = sentProt.hard_uids; nd0.second_uids = sentProt.second_uids; }
      S.cfgDraft = nd0;
      S.cfgSaved = Object.assign({}, nd0, { hard_uids: nd0.hard_uids.slice(), second_uids: nd0.second_uids.slice() });
      S.cfgBaseline = JSON.stringify(cfgNormDraft(S.cfgDraft));
      S.cfgDirty = false; S.cfgTouched = {}; S.cfgServerErrors = {}; S.cfgFormError = ''; S.cfgProtShown = {};
      notify('配置已保存并生效');
      render();
      return true;
    } catch (e) {
      var list = (e && e.data && (e.data.fields || e.data.errors)) || null;
      var mapped = [];
      if (Array.isArray(list)) {
        var fieldMap = { 'company.name': 'companyName', 'company.nameEn': 'companyEn', 'company.shortName': 'shortName', 'platform.title': 'platformTitle', 'platform.edition': 'edition', 'platform.seal': 'seal', 'platform.bossLabel': 'bossLabel' };
        var firstKey = '', firstGroup = '', firstMsg = '';
        S.cfgServerErrors = {};
        S.cfgProtShown = {};
        list.forEach(function (it) {
          var k = fieldMap[it.field] || '';
          if (k) {
            mapped.push(k); S.cfgTouched[k] = true;
            S.cfgServerErrors[k] = it.message || '校验不通过';
            if (!firstKey) { firstKey = k; firstMsg = it.message || ''; }
          } else if (it.field && String(it.field).indexOf('hr.protection') === 0) {
            var g = /second/.test(it.field) ? 'second' : 'hard';
            S.cfgProtShown[g] = it.message || '保护名单校验不通过';
            if (!firstGroup) { firstGroup = g; if (!firstMsg) firstMsg = it.message || ''; }
          }
        });
        if (mapped.length || (S.cfgProtShown && (S.cfgProtShown.hard || S.cfgProtShown.second))) {
          render();
          if (firstMsg) notify(firstMsg, 4000);
          try {
            var fEl = firstKey ? document.getElementById('cfg-' + firstKey) : null;
            if (!fEl && firstGroup) fEl = document.querySelector('[data-prot-box="' + firstGroup + '"] .cfg-prot-add');
            if (fEl) { fEl.focus(); fEl.scrollIntoView({ block: 'center' }); }
          } catch (e2) { /* noop */ }
          return false;
        }
      }
      var msg = '保存失败，请重试';
      if (e && e.status === 403) msg = '仅' + bossLabel() + '可保存系统配置';
      else if (e && e.message && !/请求失败/.test(e.message)) msg = e.message;
      S.cfgFormError = msg;
      var fe = document.querySelector('.cfg-form-error');
      if (fe) { fe.textContent = msg; fe.classList.add('show'); }
      notify(msg, 4000);
      return false;
    } finally {
      S.modalBusy = false;
      if (submitBtn) { submitBtn.disabled = false; submitBtn.removeAttribute('aria-busy'); submitBtn.textContent = submitBtn.dataset.label || '保存配置'; }
      var cb2 = document.querySelector('form[data-form="config-page"] [data-act="cfg-cancel"]'); if (cb2) cb2.disabled = false;
    }
  }
  function openCfgProtModal(group) {
    if (S.cfgModalGroup === group) { /* 重新渲染候选 */ }
    S.cfgModalGroup = group;
    var d = S.cfgDraft || cfgEmptyDraft();
    var ownKey = group === 'hard' ? 'hard_uids' : 'second_uids';
    var otherKey = group === 'hard' ? 'second_uids' : 'hard_uids';
    var own = {}, other = {};
    (d[ownKey] || []).forEach(function (u) { own[u] = true; });
    (d[otherKey] || []).forEach(function (u) { other[u] = true; });
    var groupLabel = group === 'hard' ? '硬锁' : '二级保护';
    var otherLabel = group === 'hard' ? '二级保护' : '硬锁';
    var cands = (S.cfgCandidates || []);
    var rows = cands.length ? cands.map(function (m) {
      var inOwn = !!own[m.id], inOther = !!other[m.id];
      var state = inOwn ? '已选 · 本组' : (inOther ? ('已在' + otherLabel + '，点击移入' + groupLabel) : '');
      var cls = 'cfg-pick-row' + (inOwn ? ' is-used' : '') + (!inOwn && inOther ? ' is-move' : '');
      return '<button type="button" class="' + cls + '" data-act="cfg-prot-pick" data-group="' + group + '" data-uid="' + esc(m.id) + '"' + (inOwn ? ' disabled aria-disabled="true"' : '') + '>' +
        avatar(m, 'xs') + '<span class="cfg-pick-main"><span class="cfg-pick-name">' + esc(m.name) + (m.alias ? '（' + esc(m.alias) + '）' : '') + '</span><span class="cfg-pick-role">' + esc(m.role || '') + '</span>' + (state ? '<span class="cfg-pick-state">' + esc(state) + '</span>' : '') + '</span>' +
        ((inOwn || inOther) ? '<span class="cfg-pick-check" aria-label="' + (inOwn ? '已选' : '已在另一组') + '">' + icon('check', 'ico-sm') + '</span>' : '') + '</button>';
    }).join('') : '';
    var title = group === 'hard' ? '选择硬锁成员' : '选择二级保护成员';
    openModal(modalHead(title, '候选为在岗正式成员，不含' + esc(bossLabel()) + '与临时员工。<br>已在本组显示「已选 · 本组」；已在' + otherLabel + '的可点击移入' + groupLabel + '，自动从原组移除。') +
      '<div class="modal-body"><div class="cfg-pick-list">' + (rows || '<div class="empty-mini">' + icon('alert') + '<span>没有可添加的在岗成员</span></div>') + '</div></div>' +
      '<div class="modal-foot"><button type="button" class="btn" data-act="modal-close" data-autofocus="1">关闭</button></div>');
  }

  // ---------- 应用状态 ----------
  var S = {
    token: sessionStorage.getItem('opc3_token') || '',
    role: sessionStorage.getItem('opc3_role') || '',
    me: null, isBoss: false, isGovernor: false, isHrbp: false, nav: {},
    users: { boss: BOSS_USER },
    data: {}, drafts: {}, dailyDraftDay: {},
    route: { page: 'boot' },
    inboxFilter: 'all', inboxEmp: null, reportsFilter: 'all', gid: null, ideaVis: 'wang',
    ideaAll: { loading: false, loaded: false, items: [], error: '' },
    officeView: (sessionStorage.getItem('opc3_office_view') === 'list' ? 'list' : 'map'),
    officeZoom: 1, officePan: { x: 0, y: 0 }, officeFocus: null, officeUpdated: null,
    openDeskUid: null, modalKind: '', modalTrigger: null, modalBusy: false, sending: false,
    pendingScroll: null, scrollTopPending: false, error: '', ready: false, polling: false, staffMode: false, rfDirty: false,
    autoRefresh: (function () { try { return localStorage.getItem('opc3_auto_refresh') !== '0'; } catch (e) { return true; } })(),
    cfgDraft: null, cfgSaved: null, cfgBaseline: '', cfgDirty: false, cfgPendingHash: '', cfgTouched: {}, cfgServerErrors: {}, cfgErrTimers: {}, cfgProtShown: {}, cfgPreviewOpen: false, cfgCandidates: [], cfgFormError: '', cfgModalGroup: '',
    sysbk: { data: null, error: '', loading: false },
    req: {
      loaded: false, payload: null, lastGood: null, inFlight: false, loading: false, manualRefreshing: false, retryLoading: false,
      filters: { project: '', status: 'all', priority: '', owner: '', category: '', batch: '', search: '', sort: 'default' },
      folds: { completed: false, cancelled: false },
      detailId: '', detailSnapshot: null, detailMissing: false, detailTriggerId: '',
      editing: false, editDraft: null, editErr: null, editBusy: false, editOwners: [], editOwnerQuery: '',
      newProject: null, newReq: null, deleteConfirm: null, statusBusy: false, statusErr: '',
      sheetOpen: false, draft: null, warningsOpen: false, composing: false, searchTimer: null, detailPending: false
    },
    hr: {
      loaded: false, loading: false, inFlight: false, refreshing: false, retrying: false,
      tab: 'roster',
      status: null, statusError: '',
      roster: null, rosterError: '', lastGoodRoster: null,
      work: null, workLoading: false, workLoaded: false, workError: '', workUid: '', workInFlight: false,
      edit: null, confirm: null, workDetail: null, savedNotice: null
    },
    people: null, dmConv: null, wkStart: null, wkDraft: null, wkDirty: false, wkErr: {}, okrPeriod: '2026 Q4', okrEdit: null, okrDirty: false, okrErr: {}, okrTeamFilter: 'all', teamWeekStart: null, perfPeriod: null, perfTeamFilter: 'active', rosterView: 'active', govDmUser: '', perfOpen: null
  };

  // ---------- 基础工具 ----------
  function $(sel) { return document.querySelector(sel); }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function icon(name, cls) {
    return '<svg class="ico ' + (cls || '') + '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + (ICONS[name] || '') + '</svg>';
  }
  function pad(n) { return String(n).padStart(2, '0'); }
  function parseIso(s) { if (!s) return null; var d = new Date(s); return isNaN(d.getTime()) ? null : d; }
  function dayStart(d) { return new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime(); }
  function fmtHM(d) { return pad(d.getHours()) + ':' + pad(d.getMinutes()); }
  function fmtHMS(d) { return fmtHM(d) + ':' + pad(d.getSeconds()); }
  function fmtToday() {
    var d = new Date();
    return d.getFullYear() + '年' + (d.getMonth() + 1) + '月' + d.getDate() + '日 · 星期' + '日一二三四五六'[d.getDay()];
  }
  function fmtClock() {
    var d = new Date();
    return (d.getMonth() + 1) + '月' + d.getDate() + '日 ' + DAYS[d.getDay()] + ' · ' + fmtHM(d);
  }
  function greeting() {
    var h = new Date().getHours();
    if (h < 5) return '夜深了';
    if (h < 11) return '早上好';
    if (h < 13) return '中午好';
    if (h < 18) return '下午好';
    return '晚上好';
  }
  function fmtRel(iso) {
    var d = parseIso(iso); if (!d) return '';
    var nowD = new Date();
    var diff = (nowD.getTime() - d.getTime()) / 1000;
    if (diff < 60) return '刚刚';
    if (diff < 3600) return Math.max(1, Math.floor(diff / 60)) + ' 分钟前';
    var dayDiff = Math.round((dayStart(nowD) - dayStart(d)) / 86400000);
    if (dayDiff === 0) return Math.floor(diff / 3600) + ' 小时前';
    if (dayDiff === 1) return '昨天';
    if (dayDiff < 7) return dayDiff + ' 天前';
    return (d.getMonth() + 1) + '月' + d.getDate() + '日';
  }
  function fmtListTime(iso) {
    var d = parseIso(iso); if (!d) return '';
    var n = new Date();
    var dayDiff = Math.round((dayStart(n) - dayStart(d)) / 86400000);
    if (dayDiff === 0) return fmtHM(d);
    if (dayDiff === 1) return '昨天';
    if (d.getFullYear() === n.getFullYear()) return (d.getMonth() + 1) + '/' + d.getDate();
    return d.getFullYear() + '/' + (d.getMonth() + 1) + '/' + d.getDate();
  }
  function fmtFull(iso) {
    var d = parseIso(iso); if (!d) return '—';
    var n = new Date();
    var date = (d.getFullYear() === n.getFullYear() ? '' : d.getFullYear() + '年') + (d.getMonth() + 1) + '月' + d.getDate() + '日 ' + DAYS[d.getDay()];
    return date + ' ' + fmtHM(d);
  }
  function fmtDayLabel(iso) {
    var d = parseIso(iso); if (!d) return '';
    var n = new Date();
    var dayDiff = Math.round((dayStart(n) - dayStart(d)) / 86400000);
    if (dayDiff === 0) return '今天 · ' + (d.getMonth() + 1) + '月' + d.getDate() + '日';
    if (dayDiff === 1) return '昨天 · ' + (d.getMonth() + 1) + '月' + d.getDate() + '日';
    return (d.getFullYear() === n.getFullYear() ? '' : d.getFullYear() + '年') + (d.getMonth() + 1) + '月' + d.getDate() + '日 ' + DAYS[d.getDay()];
  }
  function isDesktop() { return window.matchMedia('(min-width: 761px)').matches; }
  function rememberUser(u) { if (u && u.id && !S.users[u.id]) S.users[u.id] = u; }
  function rememberUsers(list) { (list || []).forEach(rememberUser); }
  function userName(id) { if (id === 'anonymous' || id === '') return '未登录访客'; return (S.users[id] && S.users[id].name) || id; }

  var SILHOUETTE_SVG = '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><circle cx="12" cy="8.4" r="4.1"/><path d="M4.2 20.6c0-3.9 3.5-6.6 7.8-6.6s7.8 2.7 7.8 6.6z"/></svg>';
  function avatar(u, size) {
    if (!u) return '';
    var sz = 'av av-' + (size || 'md');
    if (u.is_boss || u.id === 'boss') return '<span class="' + sz + ' av-boss" aria-hidden="true">' + esc(bossSeal()) + '</span>';
    var _hasAv = (typeof u.avatarUrl === 'string') || (typeof u.avatar_url === 'string');
    var _avUrl = String((u.avatarUrl || u.avatar_url) || '');
    if (_hasAv && !_avUrl) {
      return '<span class="' + sz + ' av-fallback" aria-hidden="true"><span class="av-sil">' + SILHOUETTE_SVG + '</span></span>';
    }
    if (u.id || _avUrl) {
      var _src = _avUrl || ('/assets/avatars/' + encodeURIComponent(u.id) + '.jpg');
      return '<span class="' + sz + '" aria-hidden="true"><span class="av-sil">' + SILHOUETTE_SVG + '</span>' +
        '<img src="' + esc(_src) + '" alt="" loading="lazy" onerror="this.parentNode.classList.add(\'av-fallback\'); this.remove()"></span>';
    }
    return '<span class="' + sz + ' av-fallback" aria-hidden="true"><span class="av-sil">' + SILHOUETTE_SVG + '</span></span>';
  }
  function statusPill(st) {
    return '<span class="status-pill ' + st.cls + '"><span class="dot ' + st.cls + '"></span>' + esc(st.label) + '</span>';
  }
  function statusMeta(st) {
    return st.at === '—' ? '尚未设置' : fmtRel(st.at);
  }
  function emptyBlock(iconName, title, text) {
    return '<div class="empty"><span class="empty-mark">' + icon(iconName) + '</span><div class="empty-title">' + esc(title) + '</div><p class="empty-text">' + esc(text) + '</p></div>';
  }
  function notify(msg, ms) {
    var t = document.getElementById('toast'); if (!t) return;
    t.classList.remove('toast-warn');
    t.textContent = msg; t.classList.add('show');
    clearTimeout(t._tm); t._tm = setTimeout(function () { t.classList.remove('show'); }, ms || 2600);
  }
  function notifyWarn(msg) {
    var t = document.getElementById('toast'); if (!t) return;
    clearTimeout(t._tm);
    t.classList.add('show', 'toast-warn');
    t.innerHTML = '<span>' + esc(msg) + '</span><button type="button" class="toast-x" aria-label="关闭提示" data-act="toast-close">×</button>';
  }

  // ---------- API ----------
  async function api(path, opts) {
    opts = opts || {};
    var headers = { 'Content-Type': 'application/json' };
    if (!opts.noAuth && S.token) headers['Authorization'] = 'Bearer ' + S.token;
    var res;
    try {
      res = await fetch(path, { method: opts.method || 'GET', headers: headers, body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined });
    } catch (e) {
      var ne = new Error('暂时连不上本机服务，请确认平台已启动后重试');
      ne.network = true; throw ne;
    }
    var data = {};
    try { data = await res.json(); } catch (e) { /* ignore */ }
    if (!res.ok) {
      var err = new Error(localizeBossText(data.error || ('请求失败（' + res.status + '）')));
      err.status = res.status; if (data.code) err.code = data.code; if (data.error) { data.error = localizeBossText(data.error); } if (Array.isArray(data.fields)) data.fields.forEach(function (x) { if (x && x.message) x.message = localizeBossText(x.message); }); err.data = data; throw err;
    }
    return data;
  }

  function applyMe(me) {
    S.me = me.user; S.isBoss = !!me.user.is_boss; S.isGovernor = !!me.is_governor; S.isHrbp = !!(me.is_hrbp || me.user.is_hrbp); S.nav = me.nav || {};
    rememberUser(me.user);
  }
  function applyNav(nav) { if (nav) { S.nav = nav; renderChrome(); } }

  async function loginAs(uid, keepHash) {
    closeModal();
    var r = await api('/api/login', { method: 'POST', body: { user_id: uid }, noAuth: true });
    S.token = r.token; S.role = uid;
    sessionStorage.setItem('opc3_token', S.token); sessionStorage.setItem('opc3_role', uid);
    rememberUser(r.user);
    var me = await api('/api/me');
    applyMe(me);
    S.data = {}; S.drafts = {}; S.inboxEmp = null; S.gid = null; S.inboxFilter = 'all'; S.reportsFilter = 'all'; S.ideaVis = 'wang'; S.pendingScroll = null; S.error = '';
    S.officeZoom = 1; S.officePan = { x: 0, y: 0 }; S.officeFocus = null; S.officeUpdated = null; S.openDeskUid = null; S.modalKind = ''; S.modalTrigger = null; S.dmConv = null; S.wkStart = null; S.wkDraft = null; S.wkDirty = false; S.okrEdit = null; S.okrDirty = false; S.teamWeekStart = null; S.perfPeriod = null; S.govDmUser = ''; S.rosterView = 'active';
    if (keepHash) return r.user;
    var target = (uid === 'boss') ? '#/boss' : ((r.user && /治理|董事会秘书/.test(r.user.role || '')) ? '#/emp/gov' : '#/emp');
    if (uid !== 'boss') notify('已进入 ' + r.user.name + ' · ' + r.user.role + ' 视角');
    if (location.hash !== target) { location.hash = target; } else { await renderRoute(); }
    return r.user;
  }

  // ---------- 路由 ----------
  function parseHash() {
    var raw = (location.hash || '').replace(/^#\/?/, '');
    var qi = raw.indexOf('?');
    var qs = qi >= 0 ? raw.slice(qi + 1) : '';
    var h = qi >= 0 ? raw.slice(0, qi) : raw;
    var qUid = '';
    if (qs) { var um = /(?:^|&)uid=([^&]*)/.exec(qs); if (um) { try { qUid = decodeURIComponent(um[1]); } catch (eU) { qUid = um[1]; } } }
    var p = h.split('/').filter(Boolean).map(function (x) { try { return decodeURIComponent(x); } catch (e) { return x; } });
    if (p[0] === 'boss') {
      if (p[1] === 'inbox') {
        if (p[2] === 'reports') return { page: 'boss-reports' };
        if (p[2] === 'pm' && p[3]) return { page: 'boss-pm', emp: p[3] };
        if (p[2] === 'peer') return { page: 'boss-peer', conv: p[3] || null };
        return { page: 'boss-inbox' };
      }
      if (p[1] === 'groups') {
        if (p[2]) return { page: 'boss-group', gid: p[2] };
        return { page: 'boss-groups' };
      }
      if (p[1] === 'team') {
        if (p[2] === 'okr') return { page: 'boss-team-okr', tab: 'okr' };
        if (p[2] === 'perf') return { page: 'boss-team-perf', tab: 'perf' };
        return { page: 'boss-team-weekly', tab: 'weekly' };
      }
      if (p[1] === 'overview') return { page: 'boss-overview' };
      if (p[1] === 'office') return { page: 'boss-office' };
      if (p[1] === 'requirements') return { page: 'boss-requirements', uid: qUid };
      if (p[1] === 'roster') return { page: 'boss-roster', uid: qUid };
      if (p[1] === 'hr') {
        if (p[2] === 'recruit') {
          if (p[3] === 'new') return { page: 'boss-hr', tab: 'recruit', hrSub: 'new', hrId: p[4] || '' };
          if (p[3]) return { page: 'boss-hr', tab: 'recruit', hrSub: 'detail', hrId: p[3] };
          return { page: 'boss-hr', tab: 'recruit', hrSub: 'list', hrId: '' };
        }
        var hrT = p[2] || '';
        var hrTab = (hrT === 'offboarded' || hrT === 'logs') ? hrT : 'active';
        return { page: 'boss-hr', tab: hrTab, uid: qUid };
      }
      if (p[1] === 'settings') return { page: 'boss-settings' };
      return { page: 'boss-home' };
    }
    if (p[0] === 'emp') {
      if (p[1] === 'groups') {
        if (p[2]) return { page: 'emp-group', gid: p[2] };
        return { page: 'emp-groups' };
      }
      if (p[1] === 'pm') return { page: 'emp-pm', conv: p[2] || null };
      if (p[1] === 'report') {
        if (p[2] === 'okr') return { page: 'emp-report', tab: 'okr' };
        if (p[2] === 'perf') return { page: 'emp-report', tab: 'perf' };
        return { page: 'emp-report', tab: 'weekly' };
      }
      if (p[1] === 'gov') {
        if (p[2] === 'roster') return { page: 'gov-roster' };
        if (p[2] === 'dm') return { page: 'gov-dm' };
        return { page: 'gov' };
      }
      return { page: 'emp-desk' };
    }
    if (p[0] === 'gov') return { page: 'gov' };
    if (p[0] === 'ops') return { page: 'ops' };
    return { page: '' };
  }
  function defaultHash() { return S.isBoss ? '#/boss' : '#/emp'; }
  function isGovPage(p) { return p === 'gov' || p === 'gov-roster' || p === 'gov-dm'; }
  function guardRoute(route) {
    if (!route.page) return defaultHash();
    if (route.page === 'ops') return null;
    if (S.isBoss) return route.page.indexOf('boss') === 0 ? null : '#/boss';
    if (route.page.indexOf('boss') === 0) return (S.isHrbp && route.page.indexOf('boss-team') === 0) ? null : '#/emp';
    if (isGovPage(route.page) && !S.isGovernor) return '#/emp';
    return null;
  }

  // ---------- 数据加载 ----------
  async function loadRoute(route) {
    S.error = '';
    switch (route.page) {
      case 'boss-home':
      case 'boss-office':
      case 'boss-overview': {
        var results = await Promise.all([api('/api/office'), api('/api/audit')]);
        S.data.office = results[0]; S.data.audit = (results[1] && results[1].logs) || [];
        if (route.page !== 'boss-overview') S.officeUpdated = new Date();
        rememberUsers(S.data.office.desks.reduce(function (acc, d) { return acc.concat((d.items || []).map(function (i) { return i.user; })); }, []));
        break;
      }
      case 'boss-requirements': {
        if (!S.req.loaded && !S.req.payload) {
          S.req.loading = true;
          render();
        }
        await reqLoad('route');
        break;
      }
      case 'boss-roster': {
        S.hr.focusUid = route.uid || '';
        if (route.uid) S.hr.tab = 'roster';
        await hrLoad('route');
        // R-404 回归修复：轮询（S.polling=true）时不因字典已加载的立即 resolve 触发整页 render()（保批2 R406-01D 名册页不重建）
        if (S.isBoss) { hrDictLoad(false).then(function (ok) { if (ok && !S.polling) hrRerenderIfHr(); }); }
        if (S.hr.tab === 'work' && !S.hr.workLoaded && !S.hr.workInFlight) await hrLoadWork('initial');
        if (route.uid) hrFocusRow(route.uid);
        break;
      }
      case 'boss-hr': {
        var hh = hrmEnsure();
        hh.focusUid = route.uid || '';
        hh.tab = route.uid ? 'active' : (route.tab || 'active');
        hh.search = '';
        hh.changesLimit = 20;
        if (hh.tab === 'recruit') {
          var rr = m23Ensure();
          rr.sub = route.hrSub || 'list'; rr.id = route.hrId || '';
          if (rr.sub === 'list') {
            rr.listError = '';
            try { var lr = await api('/api/hr/requests?type=hire'); rr.list = lr.requests || []; } catch (e0) { rr.listError = m23ErrText(e0); }
          } else if (rr.sub === 'new') {
            if (route.hrId) { try { var dr = await api('/api/hr/requests/' + encodeURIComponent(route.hrId)); rr.wiz = m23WizardFromRequest(dr.request); } catch (e1) { rr.wiz = m23NewWizard(); } }
            else { rr.wiz = m23NewWizard(); }
          } else if (rr.sub === 'detail') {
            rr.detail = null; rr.detailError = '';
            try { var dd = await api('/api/hr/requests/' + encodeURIComponent(route.hrId)); rr.detail = dd.request; } catch (e2) { rr.detailError = m23ErrText(e2); }
          }
        }
        await hrmLoadAll();
        if (route.uid) hrmFocusRow(route.uid);
        break;
      }
      case 'boss-settings': {
        var cr = await api('/api/config', { noAuth: true });
        var draft0 = cfgApplyPayload(cr);
        S.cfgDraft = Object.assign({}, draft0, { hard_uids: draft0.hard_uids.slice(), second_uids: draft0.second_uids.slice() });
        S.cfgSaved = Object.assign({}, S.cfgDraft);
        S.cfgBaseline = JSON.stringify(cfgNormDraft(S.cfgDraft));
        S.cfgDirty = false; S.cfgTouched = {}; S.cfgErrTimers = {}; S.cfgProtShown = {}; S.cfgFormError = ''; S.cfgPreviewOpen = false; S.cfgModalGroup = ''; S.cfgServerErrors = {};
        await sysbkLoad();
        break;
      }
      case 'boss-inbox':
      case 'boss-pm': {
        var th = await api('/api/pm/threads');
        S.data.threads = th.threads || [];
        rememberUsers(S.data.threads.map(function (t) { return t.emp; }));
        var emp = route.page === 'boss-pm' ? route.emp : null;
        if (!emp && isDesktop()) {
          emp = (S.inboxEmp && S.data.threads.some(function (t) { return t.emp.id === S.inboxEmp; })) ? S.inboxEmp : (S.data.threads[0] ? S.data.threads[0].emp.id : null);
        }
        if (S.inboxEmp !== emp && emp) S.pendingScroll = 'thread';
        S.inboxEmp = emp; S.data.threadEmp = emp; S.data.thread = null; S.data.threadError = '';
        if (emp) {
          try {
            var tr = await api('/api/pm/' + encodeURIComponent(emp));
            rememberUser(tr.emp);
            var needRead = tr.messages.some(function (m) { return !m.from_boss && !m.read_by_boss; });
            if (needRead) {
              var rr = await api('/api/pm/' + encodeURIComponent(emp) + '/read', { method: 'POST' });
              applyNav(rr.nav);
              tr = await api('/api/pm/' + encodeURIComponent(emp));
            }
            S.data.thread = tr;
            if (route.page === 'boss-inbox') history.replaceState(null, '', '#/boss/inbox/pm/' + encodeURIComponent(emp));
          } catch (e) {
            S.data.thread = null; S.data.threadError = e.message || '会话不可用';
          }
        }
        break;
      }
      case 'boss-reports': {
        var rep = await api('/api/reports');
        S.data.reports = rep.reports || []; S.data.reportsUnread = rep.unread || 0;
        rememberUsers(S.data.reports.map(function (x) { return x.sender; }));
        break;
      }
      case 'boss-groups':
      case 'boss-group': {
        var gs = await api('/api/groups');
        S.data.myGroups = gs.groups || []; S.data.invites = gs.invites || [];
        // R-324-B BX-05：管理端（is_boss）群聊空态「去看群汇报（N）」按群汇报实际数量显示；为 0 时隐藏，不留空页链接
        S.data.reportStats = null;
        if (gs.is_boss && !(gs.groups || []).length) {
          // R-337：仅群列表为空态时才需要群汇报总数，避免每 5s 轮询重复拉全量 /api/reports
          try {
            var repSum = await api('/api/reports');
            S.data.reportStats = { total: (repSum.reports || []).length, unread: repSum.unread || 0 };
          } catch (eRep) { S.data.reportStats = { total: 0, unread: 0 }; }
        }
        rememberUsers(S.data.invites.map(function (i) { return i.owner; }));
        if (gs.people && gs.people.length) { S.data.people = gs.people; rememberUsers(gs.people); }
        else if (!S.data.people || !S.data.people.length) {
          var ppl = [];
          try {
            var of = await api('/api/office');
            (of.desks || []).forEach(function (d) { (d.items || []).forEach(function (it) { if (it && it.user && !it.user.is_boss) ppl.push(it.user); }); });
          } catch (e1) { /* ignore */ }
          if (!ppl.length) ppl = (CONFIG.cur.users || []).filter(function (u) { return u && !u.is_boss && u.id !== 'boss'; });
          S.data.people = ppl; rememberUsers(ppl);
        }
        var gid = (route.page === 'boss-group') ? route.gid : null;
        if (!gid && isDesktop()) {
          gid = (S.gid && S.data.myGroups.some(function (g) { return g.id === S.gid; })) ? S.gid : (S.data.myGroups[0] ? S.data.myGroups[0].id : null);
        }
        if (!isDesktop() && route.page === 'boss-groups') gid = null;
        if (S.gid !== gid && gid) S.pendingScroll = 'thread';
        S.gid = gid; S.data.detail = null; S.data.detailError = '';
        if (gid) {
          try {
            S.data.detail = await api('/api/groups/' + encodeURIComponent(gid));
            rememberUsers(S.data.detail.members);
            if (route.page === 'boss-groups') history.replaceState(null, '', '#/boss/groups/' + encodeURIComponent(gid));
          } catch (e) { S.data.detail = null; S.data.detailError = e.message || '群聊不可用'; }
        }
        break;
      }
      case 'emp-desk': {
        var d = await api('/api/office');
        S.data.officeEmp = d;
        rememberUsers(d.people || []);
        var dl = d.daily || { done: '', block: '', next: '', day: '' };
        // R-325：跨天（daily 为空或 daily.day 变化）清掉昨天留在内存里的日报草稿，新一天从空白/当天记录开始
        var nowDay = new Date();
        var todayKey = dl.day || (nowDay.getFullYear() + '-' + ('0' + (nowDay.getMonth() + 1)).slice(-2) + '-' + ('0' + nowDay.getDate()).slice(-2));
        if (S.dailyDraftDay[d.me.id] !== todayKey) {
          ['done', 'block', 'next'].forEach(function (k) { S.drafts['daily:' + d.me.id + ':' + k] = dl[k] || ''; });
          S.dailyDraftDay[d.me.id] = todayKey;
        }
        ['done', 'block', 'next'].forEach(function (k) {
          var key = 'daily:' + d.me.id + ':' + k;
          if (S.drafts[key] === undefined) S.drafts[key] = dl[k] || '';
        });
        if (S.drafts['idea:' + d.me.id + ':new'] === undefined) S.drafts['idea:' + d.me.id + ':new'] = '';
        break;
      }
      case 'emp-groups':
      case 'emp-group': {
        var gs2 = await api('/api/groups');
        S.data.myGroups = gs2.groups || []; S.data.people = gs2.people || [];
        rememberUsers(S.data.people);
        var gid2 = (route.page === 'emp-group') ? route.gid : null;
        if (!gid2 && isDesktop()) {
          gid2 = (S.gid && S.data.myGroups.some(function (g) { return g.id === S.gid; })) ? S.gid : (S.data.myGroups[0] ? S.data.myGroups[0].id : null);
        }
        if (!isDesktop() && route.page === 'emp-groups') gid2 = null;
        if (S.gid !== gid2 && gid2) S.pendingScroll = 'thread';
        S.gid = gid2; S.data.detail = null; S.data.detailError = '';
        if (gid2) {
          try {
            S.data.detail = await api('/api/groups/' + encodeURIComponent(gid2));
            rememberUsers(S.data.detail.members);
            if (route.page === 'emp-groups') history.replaceState(null, '', '#/emp/groups/' + encodeURIComponent(gid2));
          } catch (e) { S.data.detail = null; S.data.detailError = e.message || '群聊不可用'; }
        }
        break;
      }
      case 'emp-pm': {
        var dml = await api('/api/dm/conversations');
        S.data.dmConvs = dml.conversations || [];
        var wantConv = route.conv || null;
        if (!wantConv && isDesktop() && S.data.dmConvs.length) {
          wantConv = (S.dmConv && S.data.dmConvs.some(function (c) { return c.conv_id === S.dmConv; })) ? S.dmConv : S.data.dmConvs[0].conv_id;
        }
        S.data.dmConv = wantConv; S.dmConv = wantConv;
        S.data.dmThread = null; S.data.dmError = '';
        if (wantConv) {
          try {
            S.data.dmThread = await api('/api/dm/conversations/' + encodeURIComponent(wantConv) + '/messages');
            var curConv = null;
            S.data.dmConvs.forEach(function (c) { if (c.conv_id === wantConv) curConv = c; });
            if (curConv && curConv.unread > 0) {
              try { await api('/api/dm/conversations/' + encodeURIComponent(wantConv) + '/read', { method: 'POST' }); curConv.unread = 0; } catch (e0) { /* noop */ }
            }
            if (curConv && curConv.type === 'boss' && S.data.dmThread) {
              try {
                var pmr = await api('/api/pm/' + encodeURIComponent(S.role));
                var pmMap = {}; (pmr.messages || []).forEach(function (pm) { pmMap[pm.id] = pm; });
                (S.data.dmThread.messages || []).forEach(function (mm) { var pm = pmMap[mm.id]; if (pm) { mm.read_by_boss = !!pm.read_by_boss; mm.read_by_emp = !!pm.read_by_emp; } });
              } catch (e1) { /* 旧回执字段可选 */ }
            }
            if (isDesktop() && !route.conv) history.replaceState(null, '', '#/emp/pm/' + encodeURIComponent(wantConv));
          } catch (e) { S.data.dmError = e.message || '会话不可用'; }
        }
        break;
      }
      case 'gov': {
        var got = await Promise.all([api('/api/governance/groups'), api('/api/governance/audit')]);
        S.data.gov = got[0]; S.data.govAudit = (got[1] && got[1].logs) || [];
        (S.data.gov.groups || []).forEach(function (g) { rememberUser(g.owner); rememberUsers(g.members); });
        break;
      }
      case 'ops': {
        if (S.staffMode) {
          if (!S.isBoss) await loginAs('boss', true);
          S.data.opsOffice = await api('/api/office');
        }
        break;
      }
      case 'boss-peer': {
        var bp = await api('/api/boss/dm/peer');
        S.data.peerConvs = bp.conversations || [];
        var pconv = route.conv || null;
        if (!pconv && isDesktop() && S.data.peerConvs.length) pconv = S.data.peerConvs[0].conv_id;
        S.data.peerConv = pconv; S.data.peerThread = null; S.data.peerError = '';
        if (pconv) {
          try {
            S.data.peerThread = await api('/api/boss/dm/peer/' + encodeURIComponent(pconv) + '/messages');
            if (isDesktop() && !route.conv) history.replaceState(null, '', '#/boss/inbox/peer/' + encodeURIComponent(pconv));
          } catch (e) { S.data.peerError = e.message || '会话不可用'; }
        }
        break;
      }
      case 'boss-team-weekly': {
        if (!S.teamWeekStart) S.teamWeekStart = weekStartOf(new Date());
        S.data.teamWeekly = await api('/api/weekly/team?week_start=' + encodeURIComponent(S.teamWeekStart));
        break;
      }
      case 'boss-team-okr': {
        S.data.teamOkr = await api('/api/okr/team?period=' + encodeURIComponent(S.okrPeriod));
        break;
      }
      case 'boss-team-perf': {
        if (!S.perfPeriod) S.perfPeriod = currentMonthStr();
        S.data.teamPerf = await api('/api/perf/team?period=' + encodeURIComponent(S.perfPeriod));
        break;
      }
      case 'emp-report': {
        if (route.tab === 'okr') {
          var om = await api('/api/okr/me?period=' + encodeURIComponent(S.okrPeriod));
          S.data.okrMe = om;
          if (!S.okrEdit) S.okrDirty = false;
          if (S.okrEdit && !S.okrDirty && om.sheet) S.okrEdit = okrEditFromSheet(om.sheet);
          if (S.okrEdit && S.okrEdit.period !== om.period) S.okrEdit = null;
        } else if (route.tab === 'perf') {
          S.data.perfMe = await api('/api/perf/me');
        } else {
          if (!S.wkStart) S.wkStart = weekStartOf(new Date());
          var wm = await api('/api/weekly/me?week_start=' + encodeURIComponent(S.wkStart));
          S.data.wkMe = wm;
          if (!S.wkDraft || S.wkDraft.week_start !== wm.week_start || !S.wkDirty) {
            S.wkDraft = { week_start: wm.week_start, task: wm.task || '', why: wm.why || '', problem: wm.problem || '', result: wm.result || '' };
            if (!S.wkDirty) S.wkErr = {};
          }
        }
        break;
      }
      case 'gov-roster': {
        var rres = await Promise.all([api('/api/roster/summary?include_offboarded=1'), api('/api/roster/events')]);
        S.data.rosterSummary = rres[0]; S.data.rosterEvents = rres[1].events || [];
        rememberUsers(rres[0].active || []);
        try { var ppl2 = await api('/api/people', { noAuth: true }); S.people = ppl2.people || []; } catch (e2) { /* noop */ }
        break;
      }
      case 'gov-dm': {
        S.data.govDm = await api('/api/governance/dm' + (S.govDmUser ? '?user=' + encodeURIComponent(S.govDmUser) : ''));
        break;
      }
      default:
        break;
    }
    var me = await api('/api/me');
    applyMe(me);
  }

  async function reloadCurrent() {
    var route = parseHash();
    await loadRoute(route);
    render();
  }

  var loadingRoute = false;
  async function renderRoute() {
    if (!S.ready || loadingRoute) return;
    loadingRoute = true;
    try {
      var route = parseHash();
      var redirect = guardRoute(route);
      if (redirect) { location.hash = redirect; return; }
      if (S.route.page === 'boss-requirements' && route.page !== 'boss-requirements') {
        clearTimeout(S.req.searchTimer); S.req.searchTimer = null; S.req.composing = false;
        if (S.modalKind === 'req-detail' || S.modalKind === 'req-sheet') closeModal();
      }
      if (route.page !== 'boss-requirements') { clearTimeout(S.req.searchTimer); S.req.searchTimer = null; }
      if (S.route.page === 'boss-roster' && route.page !== 'boss-roster') {
        if (S.modalKind === 'hr-edit' || S.modalKind === 'hr-confirm' || S.modalKind === 'hr-work-detail') closeModal();
      }
      S.route = route;
      try {
        await loadRoute(route);
      } catch (e) {
        if (e.status === 401) {
          loadingRoute = false;
          try { await reLogin(); } catch (e2) { S.token = ''; S.error = e2.message || '暂时连不上本机服务，请确认平台已启动后重试'; render(); return; }
          if (S.token) { await renderRoute(); }
          return;
        }
        S.error = e.message || '加载失败';
      }
      render();
      if (S.scrollTopPending) {
        S.scrollTopPending = false;
        try { window.scrollTo(0, 0); document.documentElement.scrollTop = 0; document.body.scrollTop = 0; } catch (e3) { /* noop */ }
      }
    } finally {
      loadingRoute = false;
    }
  }

  async function reLogin() {
    var uid = (S.staffMode && S.role && S.role !== 'boss') ? S.role : 'boss';
    var r;
    try {
      r = await api('/api/login', { method: 'POST', body: { user_id: uid }, noAuth: true });
    } catch (e) {
      if (uid !== 'boss') { S.role = 'boss'; S.staffMode = false; r = await api('/api/login', { method: 'POST', body: { user_id: 'boss' }, noAuth: true }); uid = 'boss'; }
      else throw e;
    }
    S.token = r.token; S.role = uid;
    sessionStorage.setItem('opc3_token', S.token); sessionStorage.setItem('opc3_role', uid);
    rememberUser(r.user);
    applyMe(await api('/api/me'));
  }

  // ---------- 渲染：框架（导航 / 时钟 / 身份） ----------

  function navModel() {
    var activePage = S.route.page;
    var teamActive = activePage.indexOf('boss-team') === 0;
    if (S.isBoss) {
      var inboxActive = ['boss-inbox', 'boss-pm', 'boss-reports', 'boss-peer'].indexOf(activePage) >= 0;
      var groupsActive = ['boss-groups', 'boss-group'].indexOf(activePage) >= 0;
      var officeActive = activePage === 'boss-home' || activePage === 'boss-office' || activePage === 'boss-roster';
      var overviewActive = activePage === 'boss-overview';
      var reqActive = activePage === 'boss-requirements';
      var hrActive = activePage === 'boss-hr';
      var groupBadge = (S.nav.invites || 0) + (S.nav.groups_unread || 0);
      return {
        brandSub: '', brandHref: '#/boss',
        items: [
          { key: 'office', label: '办公室', href: '#/boss', icon: 'map', active: officeActive },
          { key: 'home', label: '总览', href: '#/boss/overview', icon: 'home', active: overviewActive },
          { key: 'req', label: '需求', href: '#/boss/requirements', icon: 'req', active: reqActive },
          { key: 'inbox', label: '收件箱', href: '#/boss/inbox', icon: 'inbox', active: inboxActive, badge: S.nav.inbox_unread || 0 },
          { key: 'groups', label: '群聊', href: '#/boss/groups', icon: 'users', active: groupsActive, badge: groupBadge },
          { key: 'hr', label: '人事', href: '#/boss/hr', icon: 'idcard', active: hrActive },
          { key: 'team', label: '团队', href: '#/boss/team', icon: 'team', active: teamActive }
        ]
      };
    }
    var eGroups = ['emp-groups', 'emp-group'].indexOf(activePage) >= 0;
    var ePm = activePage === 'emp-pm';
    var eReport = activePage === 'emp-report';
    var eGov = isGovPage(activePage);
    var eDesk = !eGroups && !ePm && !eReport && !eGov;
    var items = [
      { key: 'desk', label: '我的工位', href: '#/emp', icon: 'desk', active: eDesk },
      { key: 'groups', label: '我的群组', href: '#/emp/groups', icon: 'users', active: eGroups, badge: S.nav.groups_unread || 0 },
      { key: 'pm', label: '私聊', href: '#/emp/pm', icon: 'chat', active: ePm, badge: S.nav.pm_unread || 0 },
      { key: 'report', label: '周报·OKR·绩效', href: '#/emp/report', icon: 'file', active: eReport }
    ];
    if (S.isGovernor) items.push({ key: 'gov', label: '治理', href: '#/emp/gov', icon: 'shield', active: eGov });
    if (S.isHrbp) items.push({ key: 'team', label: '团队', href: '#/boss/team', icon: 'team', active: teamActive });
    return { brandSub: eGov ? '治理' : '伙伴工作台', brandHref: '#/emp', items: items };
  }

  function renderChrome() {
    var m = navModel();
    applyBrand();
    var brand = document.getElementById('brandLink'); if (brand) brand.setAttribute('href', m.brandHref);
    var setBtn = document.getElementById('settingsBtn');
    if (setBtn) {
      setBtn.hidden = !S.isBoss;
      var onSettings = S.route && S.route.page === 'boss-settings';
      setBtn.classList.toggle('active', !!onSettings);
      if (onSettings) setBtn.setAttribute('aria-current', 'page'); else setBtn.removeAttribute('aria-current');
    }
    var navEl = document.getElementById('mainnav');
    if (navEl) {
      var navHtml = m.items.map(function (it) {
        var badge = it.badge ? '<span class="nav-badge">' + (it.badge > 99 ? '99+' : it.badge) + '</span>' : '';
        return '<a class="nav-item' + (it.active ? ' active' : '') + '" href="' + it.href + '"' + (it.active ? ' aria-current="page"' : '') + '>' + icon(it.icon) + '<span>' + it.label + '</span>' + badge + '</a>';
      }).join('');
      if (navEl.innerHTML !== navHtml) navEl.innerHTML = navHtml;
    }
    var tabEl = document.getElementById('tabbar');
    if (tabEl) {
      var tabHtml = m.items.map(function (it) {
        var badge = it.badge ? '<span class="tab-badge">' + (it.badge > 99 ? '99+' : it.badge) + '</span>' : '';
        var lbl = it.key === 'report' ? '<span class="lbl-full">' + it.label + '</span><span class="lbl-short">周报</span>' : it.label;
        return '<a class="tab-item' + (it.active ? ' active' : '') + '" data-key="' + it.key + '" href="' + it.href + '"' + (it.active ? ' aria-current="page"' : '') + '>' + icon(it.icon) + '<span class="tab-lbl">' + lbl + '</span>' + badge + '</a>';
      }).join('');
      if (tabEl.innerHTML !== tabHtml) tabEl.innerHTML = tabHtml;
    }
    var wl = document.getElementById('whoLabel'); if (wl && S.me) { var wlTxt = S.isBoss ? bossLabel() : (S.me.name || '伙伴'); if (wl.textContent !== wlTxt) wl.textContent = wlTxt; }
    var clock = document.getElementById('clock'); if (clock) { var clkTxt = fmtClock(); if (clock.textContent !== clkTxt) clock.textContent = clkTxt; }
    autoRefreshBtnPaint();
  }

  // ---------- 渲染入口 ----------
  function viewHTML() {
    if (S.error) {
      return '<div class="card error-box"><span class="empty-mark" style="margin:0 auto 8px">' + icon('alert') + '</span><div class="empty-title">页面没打开</div><p class="empty-text" style="margin:8px auto">' + esc(S.error) + '</p><button class="btn btn-primary" data-act="retry">重试</button></div>';
    }
    switch (S.route.page) {
      case 'boss-home':
      case 'boss-office': return S.data.office ? renderBossOffice() : '<div class="skeleton-note">正在打开 2D 仿真办公室…</div>';
      case 'boss-overview': return S.data.office ? renderBossHome() : '<div class="skeleton-note">正在打开总览…</div>';
      case 'boss-inbox':
      case 'boss-pm': return S.data.threads ? renderBossInbox() : '<div class="skeleton-note">正在打开收件箱…</div>';
      case 'boss-reports': return S.data.reports ? renderBossReports() : '<div class="skeleton-note">正在打开群汇报…</div>';
      case 'boss-groups':
      case 'boss-group': return S.data.myGroups ? renderBossGroups() : '<div class="skeleton-note">正在打开群聊…</div>';
      case 'emp-desk': return S.data.officeEmp ? renderEmpDesk() : '<div class="skeleton-note">正在打开我的工位…</div>';
      case 'emp-groups':
      case 'emp-group': return S.data.myGroups ? renderEmpGroups() : '<div class="skeleton-note">正在打开我的群组…</div>';
      case 'emp-pm': return S.data.dmConvs ? renderEmpPM() : '<div class="skeleton-note">正在打开私聊…</div>';
      case 'emp-report': return renderEmpReport();
      case 'boss-peer': return renderBossPeer();
      case 'boss-team-weekly': return renderTeamWeekly();
      case 'boss-team-okr': return renderTeamOkr();
      case 'boss-team-perf': return renderTeamPerf();
      case 'gov': return S.data.gov ? renderGov() : '<div class="skeleton-note">正在打开群治理…</div>';
      case 'boss-settings': return renderSettingsPage();
      case 'boss-requirements': return renderRequirementsPage();
      case 'boss-roster': return renderHrPage();
      case 'boss-hr': return renderHrmPage();
      case 'ops': return renderOps();
      case 'gov-roster': return S.data.rosterSummary ? renderGovRoster() : '<div class="skeleton-note">正在打开人员与工位…</div>';
      case 'gov-dm': return S.data.govDm ? renderGovDm() : '<div class="skeleton-note">正在打开私聊记录…</div>';
      default: return '<div class="skeleton-note">正在打开办公室…</div>';
    }
  }

  function render() {
    var app = document.getElementById('app');
    var active = document.activeElement;
    var focusKey = null, selStart = null, selEnd = null;
    if (active && app.contains(active)) {
      if (active.dataset && active.dataset.focusKey) focusKey = active.dataset.focusKey;
      else if (active.id) focusKey = '#' + active.id;
      try { if (typeof active.selectionStart === 'number') { selStart = active.selectionStart; selEnd = active.selectionEnd; } } catch (e) { /* noop */ }
    }
    // R-406：整页重绘前保存窗口滚动、内部滚动（纵/横）与展开的 details 菜单；同页重绘后原位还原（路由切换由 scrollTopPending 走回顶）
    S.rfDirty = false; // R-406：本轮重绘已消费掉“推迟补刷”标记
    var keepUi = !S.scrollTopPending;
    var winX = 0, winY = 0;
    if (keepUi) { try { winX = window.scrollX || window.pageXOffset || 0; winY = window.scrollY || window.pageYOffset || document.documentElement.scrollTop || 0; } catch (eW) { /* noop */ } }
    var scrollState = {};
    app.querySelectorAll('[data-scroll-key]').forEach(function (el) {
      scrollState[el.dataset.scrollKey] = { top: el.scrollTop, left: el.scrollLeft, nearBottom: (el.scrollHeight - el.scrollTop - el.clientHeight) < 90 };
    });
    var openDetails = {};
    if (keepUi) { var di = 0; app.querySelectorAll('details').forEach(function (d) { if (d.open) openDetails[di] = true; di++; }); }
    renderChrome();
    app.innerHTML = viewHTML();
    app.classList.toggle('app-reading', parseHash().page === 'emp-desk');
    fitShells();
    if (document.getElementById('officeViewport')) applyOfficeTransform();
    if (keepUi) {
      var dj = 0;
      app.querySelectorAll('details').forEach(function (d) { if (openDetails[dj]) d.setAttribute('open', ''); dj++; });
    }
    app.querySelectorAll('[data-scroll-key]').forEach(function (el) {
      var key = el.dataset.scrollKey;
      var prev = scrollState[key];
      if (S.pendingScroll === key) { el.scrollTop = el.scrollHeight; S.pendingScroll = null; }
      else if (prev) { el.scrollTop = prev.nearBottom ? el.scrollHeight : prev.top; if (!prev.nearBottom && prev.left) el.scrollLeft = prev.left; }
    });
    app.querySelectorAll('textarea').forEach(function (ta) { autoGrow(ta); updateComposerState(ta); });
    if (focusKey) {
      var el = focusKey.charAt(0) === '#' ? app.querySelector(focusKey) : app.querySelector('[data-focus-key="' + focusKey + '"]');
      if (el) {
        el.focus({ preventScroll: true });
        if (selStart !== null && typeof el.setSelectionRange === 'function') { try { el.setSelectionRange(selStart, selEnd); } catch (e) { /* noop */ } }
      }
    }
    if (keepUi && (winX || winY)) { try { window.scrollTo(winX, winY); } catch (eW2) { /* noop */ } }
  }

  // 手机端：聊天壳高度按实际位置贴合视口，保证输入框与底部导航都露出
  function fitShells() {
    var app = document.getElementById('app');
    if (!app) return;
    app.querySelectorAll('.chat-shell').forEach(function (sh) {
      if (isDesktop()) { sh.style.height = ''; return; }
      var rect = sh.getBoundingClientRect();
      var h = Math.floor(window.innerHeight - rect.top - 74);
      if (h < 360) h = 360;
      sh.style.height = h + 'px';
    });
  }
  var resizeTimer = null;
  window.addEventListener('resize', function () {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(function () { if (S.ready) { fitShells(); clampOfficePan(); applyOfficeTransform(); } }, 90);
  });

  function autoGrow(ta) {
    if (!ta || !ta.matches || !ta.matches('textarea')) return;
    ta.style.height = 'auto';
    var h = Math.min(Math.max(ta.scrollHeight, 24), 120);
    ta.style.height = h + 'px';
  }
  function updateComposerState(ta) {
    var box = ta.closest('.composer-box'); if (!box) return;
    var btn = box.querySelector('.send-btn'); if (btn) btn.disabled = ta.value.trim().length === 0;
  }

  // ---------- 老板默认首页：2D 俯视仿真办公室（R-123 全员版：4 部门 12 位伙伴 + 老板 = 13 工位；R-303 集成层） ----------
  // 视觉布局沿用 R-123（上排 4 部门 → 横向走道 → 下排 老板工位/会议区/休息区）；
  // R-303 集成层：缩放、点击定位、工位/主位详情、10 秒内实时同步（局部更新）、双端适配。
  // 数据兼容：/api/office 的 desks 若含老板/主位字段（uid=boss / is_boss / main_seat），以接口为准不重复渲染；否则本地固定主位兜底。
  var OFFICE_BOSS_DEPT = '决策与总经办';
  var OFFICE_ZOOM_MIN = 1, OFFICE_ZOOM_MAX = 1.8, OFFICE_ZOOM_STEP = 0.15, OFFICE_FOCUS_ZOOM = 1.3;

  // ---------- R-322 真实工作状态归一化（主路径：live / status / manual_status / current_work / last_work / live_available） ----------
  // R-324-B BX-04：manual_status 只作本人备注，取值只看备注本身（超时后 status_info.label 会变「未确认」，value 才是本人所选）
  var MANUAL_NOTE_VALUES = ['工作中', '休息', '离开'];
  function manualNoteValue(ms) {
    var raw = '';
    if (typeof ms === 'string') raw = ms;
    else if (ms && typeof ms === 'object') raw = (typeof ms.value === 'string' && ms.value.trim()) || (typeof ms.label === 'string' ? ms.label : '');
    raw = String(raw || '').trim();
    return MANUAL_NOTE_VALUES.indexOf(raw) >= 0 ? raw : '';
  }
  function officeLiveInfo(o) {
    o = o || {};
    var avail;
    if (o.live_available !== undefined) avail = o.live_available !== false;
    else if (o.live !== undefined) avail = o.live !== false;
    else avail = false; // 旧接口无 live 字段 → 降级，绝不把旧人工上报当真实工作中
    return { available: avail, warning: o.live_warning || '' };
  }
  function normWork(it, liveAvailable) {
    it = it || {};
    var st = it.status;
    var rawLabel = '', rawCls = '', rawSrc = '', rawAt = '';
    if (typeof st === 'string') rawLabel = st;
    else if (st && typeof st === 'object') { rawLabel = st.label || ''; rawCls = st.cls || ''; rawSrc = st.src || ''; rawAt = st.at || ''; }
    var cw = (it.current_work && typeof it.current_work === 'object') ? it.current_work : null;
    var lw = (it.last_work && typeof it.last_work === 'object') ? it.last_work : null;
    var live = it.live === true;
    var eff = (liveAvailable === false || !live) ? '未确认' : (rawLabel || '未确认');
    var cls = 'unknown';
    if (eff === '工作中') cls = 'working';
    else if (eff === '空闲') cls = 'idle';
    else if (eff === '休息') cls = 'rest';
    else if (eff === '离开') cls = 'leave';
    else if (eff === '未知') cls = 'unknown';
    var manual = manualNoteValue(it.manual_status);
    var sourceLabel = cw ? 'Cindy 当前任务' : (live ? (rawSrc || '本人 MCP 上报') : '');
    return {
      label: eff, cls: cls, live: live, liveAvailable: liveAvailable !== false,
      src: rawSrc, at: rawAt, currentWork: cw, lastWork: lw, manual: manual, sourceLabel: sourceLabel,
      title: (cw && cw.title) ? String(cw.title) : '',
      workTitle: (cls === 'working' && cw && cw.title) ? String(cw.title) : ''
    };
  }
  function workPillHTML(w) {
    var emptyDot = w.label === '未知' ? ' is-empty' : '';
    return '<span class="status-pill ' + w.cls + '"><span class="dot ' + w.cls + emptyDot + '"></span>' + esc(w.label) + '</span>';
  }
  function fmtWorkHM(iso) { var d = parseIso(iso); return d ? fmtHM(d) : ''; }
  function fmtWorkUpdated(iso) {
    var d = parseIso(iso); if (!d) return '';
    var diff = (Date.now() - d.getTime()) / 1000;
    return (diff >= 0 && diff < 60) ? '刚刚' : fmtHM(d);
  }
  function fmtWorkAgo(iso) {
    var d = parseIso(iso); if (!d) return '';
    var diff = Math.max(0, (Date.now() - d.getTime()) / 1000);
    if (diff < 60) return '刚刚';
    if (diff < 3600) return Math.max(1, Math.floor(diff / 60)) + ' 分钟前';
    return fmtRel(iso);
  }
  function workMetaText(w) {
    if (w.cls === 'working') return (w.sourceLabel || 'Cindy 当前任务') + ' · ' + (fmtWorkAgo(w.currentWork && w.currentWork.updated_at) || '刚刚');
    if (w.label === '空闲') return '空闲（近期有活动）';
    if (w.label === '休息' || w.label === '离开') return w.src ? (w.src + (w.at && w.at !== '—' ? ' · ' + fmtRel(w.at) : '')) : '本人设置';
    if (w.liveAvailable === false) return '真实工作状态未接入';
    return w.src || '暂无真实工作数据';
  }
  function workBubbleHTML(w) {
    var emptyDot = w.label === '未知' ? ' is-empty' : '';
    var titleHtml = w.workTitle ? '<span class="seat-work-title"> · ' + esc(w.workTitle) + '</span>' : '';
    return '<span class="dot ' + w.cls + emptyDot + '"></span>' + esc(w.label) + titleHtml;
  }
  function workRowLine(w) {
    if (!w.workTitle) return '';
    return '<span class="office-row-work">' + icon('spark', 'ico-sm') + '<span>' + esc(w.workTitle) + '</span></span>';
  }

  function officeData(o) {
    o = o || {};
    var liveInfo = officeLiveInfo(o);
    var desks = [], bossFromDesks = null;
    (o.desks || []).forEach(function (d) {
      var items = [];
      (d.items || []).forEach(function (it) {
        if (!it || !it.user) return;
        if (it.user.is_boss || it.user.id === 'boss' || it.is_boss || it.main_seat || it.kind === 'boss') {
          if (!bossFromDesks) bossFromDesks = { user: it.user, status: it.status, desk: it.desk || null };
          return;
        }
        // R-406：不把派生 work 写回原始 payload（S.data.office 保持可稳定比较；无变化时不重设 DOM）
        items.push(Object.assign({}, it, { work: normWork(it, liveInfo.available) }));
      });
      desks.push({ dept: d.dept, items: items });
    });
    var rawBoss = bossFromDesks || o.boss || o.boss_seat || o.boss_desk || o.main_seat || null;
    var bu = Object.assign({}, BOSS_USER, (rawBoss && rawBoss.user) || o.boss_user || {});
    bu.is_boss = true; bu.name = bu.name || bossLabel(); bu.role = bu.role || '老板';
    var bossSeat = {
      user: bu,
      status: { label: '未知', cls: 'unknown', src: bossLabel() + '主位不参与状态统计', at: '—' },
      desk: { id: (rawBoss && rawBoss.desk && rawBoss.desk.id) || 'OPC-BOSS', dept: OFFICE_BOSS_DEPT }
    };
    var empCount = desks.reduce(function (n, d) { return n + d.items.length; }, 0);
    var stats = { total: 0, working: 0, idle: 0, unknown: 0 };
    desks.forEach(function (d) {
      d.items.forEach(function (it) {
        var w = it.work;
        stats.total++;
        if (w.cls === 'working') stats.working++;
        else if (w.cls === 'idle') stats.idle++;
        else stats.unknown++;
      });
    });
    return { desks: desks, bossSeat: bossSeat, empCount: empCount, seatCount: empCount + 1, stats: stats, liveAvailable: liveInfo.available, liveWarning: liveInfo.warning };
  }

  function officeSeatHTML(it) {
    var u = it.user;
    var focusCls = S.officeFocus === u.id ? ' is-focus' : '';
    if (u.is_boss || u.id === 'boss') {
      return '<button type="button" class="seat seat-boss' + focusCls + '" data-act="desk-open" data-uid="' + esc(u.id) + '" data-from="map" title="' + esc(u.name + ' · 主位 · 固定主位，不参与 12 位员工状态统计') + '" aria-label="' + esc(u.name + '，主位，不参与 12 位员工状态统计，点开详情') + '">' +
        '<span class="seat-bubble seat-main-bubble"><span class="seat-main-dot" aria-hidden="true"></span>主位</span>' +
        '<span class="seat-desk"><span class="seat-monitor" aria-hidden="true"></span></span>' +
        '<span class="seat-chair">' + avatar(u, 'lg') + '</span>' +
        '<span class="seat-plate"><b>' + esc(u.name) + '</b><em>' + esc(u.role) + '</em></span>' +
      '</button>';
    }
    var w = it.work || normWork(it, false);
    var title = u.name + ' · ' + u.role + ' · ' + w.label + (w.workTitle ? ' · ' + w.workTitle : '') + '（' + workMetaText(w) + '）';
    return '<button type="button" class="seat st-' + w.cls + focusCls + '" data-act="desk-open" data-uid="' + esc(u.id) + '" data-from="map" title="' + esc(title) + '" aria-label="' + esc(u.name + '，' + u.role + '，' + w.label + (w.workTitle ? '，' + w.workTitle : '') + '，点开详情') + '">' +
      '<span class="seat-bubble">' + workBubbleHTML(w) + '</span>' +
      '<span class="seat-desk"><span class="seat-monitor" aria-hidden="true"></span></span>' +
      '<span class="seat-chair">' + avatar(u, 'lg') + '</span>' +
      '<span class="seat-plate"><b>' + esc(u.name) + '</b><em>' + esc(u.role) + '</em></span>' +
    '</button>';
  }

  function meetingHTML() {
    return '<div class="room room-meeting" aria-hidden="true">' +
      '<span class="mt-chair c1"></span><span class="mt-chair c2"></span><span class="mt-chair c3"></span>' +
      '<span class="mt-table"></span>' +
      '<span class="mt-chair c4"></span><span class="mt-chair c5"></span><span class="mt-chair c6"></span>' +
    '</div>';
  }

  function restHTML() {
    return '<div class="room room-rest" aria-hidden="true">' +
      '<span class="rs-sofa"><i></i><i></i></span>' +
      '<span class="rs-table"></span>' +
      '<span class="rs-plant p1"></span><span class="rs-plant p2"></span><span class="rs-plant p3"></span>' +
    '</div>';
  }

  function officeQuickItems(o) {
    var pending = (o.agenda && o.agenda.pending) || [];
    var risks = (o.agenda && o.agenda.risks) || [];
    var unreadNames = (o.unread_pm || []).map(function (x) { return x.emp && x.emp.name; }).filter(Boolean).join('、');
    return [
      { key: 'pending', href: '#/boss/overview', icon: 'flag', label: '待您拍板', value: pending.length, sub: pending.length ? '等您定的事 · 点击看总览' : '暂无待拍板', accent: true },
      { key: 'risks', href: '#/boss/overview', icon: 'alert', label: '项目卡点', value: risks.length, sub: risks.length ? '需要协调或留意' : '目前没有卡点', accent: true },
      { key: 'pm', href: '#/boss/inbox', icon: 'chat', label: '私聊未读', value: o.unread_pm_total || 0, sub: o.unread_pm_total ? ('来自 ' + (unreadNames || '伙伴')) : '按员工分栏', accent: true },
      { key: 'reports', href: '#/boss/inbox/reports', icon: 'inbox', label: '群汇报待阅', value: o.unread_reports_total || 0, sub: o.unread_reports_total ? '来源群和发起人已标明' : '暂无待阅', accent: true },
      { key: 'invites', href: '#/boss/groups', icon: 'users', label: '群聊邀请', value: o.group_invites || 0, sub: o.group_invites ? (o.group_invites + ' 条邀请待确认') : (o.groups_total ? ('平台 ' + o.groups_total + ' 个工作群 · 待确认邀请 0') : '暂无群聊'), accent: true }
    ];
  }
  function quickTile(item) {
    return '<a class="quick-tile' + (item.accent && item.value ? ' is-accent' : '') + '" href="' + item.href + '" data-quick="' + item.key + '" aria-label="' + esc(item.label + ' ' + item.value + '，' + item.sub) + '">' +
      '<span class="quick-ico">' + icon(item.icon) + '</span>' +
      '<span class="quick-main"><span class="quick-label">' + esc(item.label) + '</span><span class="quick-sub">' + esc(item.sub || '') + '</span></span>' +
      '<span class="quick-num">' + item.value + '</span>' +
    '</a>';
  }

  function officeHeroSummaryHTML(model, o) {
    var s = model.stats;
    var pending = (o.agenda && o.agenda.pending) || [];
    return model.empCount + ' 位伙伴在岗，<b>' + s.working + '</b> 位工作中；' +
      (o.unread_pm_total ? '<span class="hl-accent">' + o.unread_pm_total + ' 条私聊未读</span>' : '私聊暂无未读') + '，' +
      (o.unread_reports_total ? '<span class="hl-accent">' + o.unread_reports_total + ' 份群汇报待阅</span>' : '没有待阅的群汇报') + '，' +
      (pending.length ? '<b>' + pending.length + '</b> 件事等您拍板' : '暂无待您拍板的事') + '。';
  }

  function officeUpdatedText() {
    if (!autoRefreshOn()) return S.officeUpdated ? ('上次更新 ' + fmtHMS(S.officeUpdated) + '（自动刷新已关闭）') : '自动刷新已关闭';
    return S.officeUpdated ? ('上次更新 ' + fmtHMS(S.officeUpdated) + '（每 5 秒自动刷新）') : '每 5 秒自动刷新';
  }
  function updateOfficeUpdatedLabel() {
    var el = document.getElementById('officeUpdated');
    if (!el) return;
    var txt = officeUpdatedText();
    if (el.textContent !== txt) el.textContent = txt;
  }

  function officeTransformStyle(z, pan) {
    z = z || 1; pan = pan || { x: 0, y: 0 };
    return 'translate(' + Math.round(pan.x) + 'px, ' + Math.round(pan.y) + 'px) scale(' + Number(z).toFixed(3) + ')';
  }
  function offsetIn(el, ancestor) {
    var x = 0, y = 0, n = el, guard = 0;
    while (n && n !== ancestor && guard < 40) { x += n.offsetLeft; y += n.offsetTop; n = n.offsetParent; guard++; }
    return { x: x, y: y, w: el.offsetWidth, h: el.offsetHeight };
  }
  function clampOfficePan() {
    var floor = document.getElementById('officeFloor'), vp = document.getElementById('officeViewport');
    if (!floor || !vp) return;
    var z = S.officeZoom || 1;
    var W = floor.offsetWidth, H = floor.offsetHeight;
    var vw = vp.clientWidth, vh = vp.clientHeight;
    var maxX = Math.max(0, (W * z - vw) / 2);
    var maxY = Math.max(0, (H * z - vh) / 2);
    S.officePan.x = Math.max(-maxX, Math.min(maxX, S.officePan.x || 0));
    S.officePan.y = Math.max(-maxY, Math.min(maxY, S.officePan.y || 0));
  }
  function applyOfficeTransform() {
    var floor = document.getElementById('officeFloor');
    if (!floor) return;
    var vp = document.getElementById('officeViewport');
    var atFit = (S.officeZoom || 1) <= 1.001;
    floor.style.transform = atFit ? 'none' : officeTransformStyle(S.officeZoom, S.officePan);
    floor.classList.toggle('is-zoomed', !atFit);
    if (vp) vp.classList.toggle('is-zoomed', !atFit);
    var lbl = document.getElementById('officeZoomLabel');
    if (lbl) lbl.textContent = Math.round(S.officeZoom * 100) + '%';
    var ph = document.getElementById('officePanHint');
    if (ph) ph.hidden = atFit;
    var zin = document.querySelector('.zoom-ctl [data-act="office-zoom-in"]');
    if (zin) zin.disabled = S.officeZoom >= OFFICE_ZOOM_MAX - 0.001;
    var zout = document.querySelector('.zoom-ctl [data-act="office-zoom-out"]');
    if (zout) zout.disabled = S.officeZoom <= OFFICE_ZOOM_MIN + 0.001;
  }
  function setOfficeZoom(z) {
    var nz = Math.max(OFFICE_ZOOM_MIN, Math.min(OFFICE_ZOOM_MAX, Math.round((Number(z) || 1) * 100) / 100));
    if (nz <= 1) { S.officeZoom = 1; S.officePan = { x: 0, y: 0 }; }
    else { S.officeZoom = nz; clampOfficePan(); }
    applyOfficeTransform();
  }
  function focusOfficeSeat(uid, opts) {
    opts = opts || {};
    S.officeFocus = uid;
    var floor = document.getElementById('officeFloor');
    if (!floor) return;
    floor.querySelectorAll('.seat.is-focus').forEach(function (el) { el.classList.remove('is-focus'); });
    var seat = null;
    floor.querySelectorAll('.seat[data-uid]').forEach(function (el) { if (el.dataset.uid === String(uid)) seat = el; });
    if (!seat) return;
    seat.classList.add('is-focus');
    if (opts.noZoom) return;
    var target = Math.min(OFFICE_ZOOM_MAX, Math.round(Math.max(S.officeZoom || 1, OFFICE_FOCUS_ZOOM) * 100) / 100);
    S.officeZoom = target;
    var vp = document.getElementById('officeViewport');
    if (vp) vp.classList.toggle('is-zoomed', target > 1.001);
    var W = floor.offsetWidth, H = floor.offsetHeight;
    var pos = offsetIn(seat, floor);
    var dx = (pos.x + pos.w / 2) - W / 2;
    var dy = (pos.y + pos.h / 2) - H / 2;
    S.officePan.x = -target * dx;
    S.officePan.y = -target * dy;
    clampOfficePan();
    applyOfficeTransform();
  }

  function officeZoomCtlHTML() {
    return '<div class="zoom-ctl" role="group" aria-label="地图缩放">' +
      '<button type="button" class="zoom-btn" data-act="office-zoom-out" aria-label="缩小地图" title="缩小（键盘 -）"' + (S.officeZoom <= OFFICE_ZOOM_MIN + 0.001 ? ' disabled' : '') + '>−</button>' +
      '<span class="zoom-pct" id="officeZoomLabel" aria-live="polite">' + Math.round((S.officeZoom || 1) * 100) + '%</span>' +
      '<button type="button" class="zoom-btn" data-act="office-zoom-in" aria-label="放大地图" title="放大（键盘 +）"' + (S.officeZoom >= OFFICE_ZOOM_MAX - 0.001 ? ' disabled' : '') + '>+</button>' +
      '<button type="button" class="zoom-btn zoom-reset" data-act="office-zoom-reset" aria-label="复位地图缩放" title="复位（键盘 0）">复位</button>' +
    '</div>';
  }

  function bossRowHTML(bossSeat) {
    var u = bossSeat.user;
    return '<button type="button" class="office-row office-row-boss' + (S.officeFocus === u.id ? ' is-focus' : '') + '" data-act="desk-open" data-uid="' + esc(u.id) + '" data-from="list" aria-label="' + esc(u.name + '，主位，固定主位，不参与 12 位员工状态统计，点开详情') + '">' +
      avatar(u, 'lg') +
      '<span class="office-row-main"><span class="office-row-name">' + esc(u.name) + ' <em>主位</em></span><span class="office-row-role">' + esc(u.role) + ' · ' + esc(OFFICE_BOSS_DEPT) + ' · 主位</span></span>' +
      '<span class="office-row-side"><span class="status-pill main-seat"><span class="dot main-seat-dot"></span>主位</span><span class="office-row-meta">固定主位 · 不参与 12 位员工状态统计</span></span>' +
      icon('chevRight', 'entry-arrow') +
    '</button>';
  }

  function renderBossOffice() {
    var o = S.data.office;
    var model = officeData(o);
    var desks = model.desks;
    var bossSeat = model.bossSeat;
    var empCount = model.empCount;
    var seatCount = model.seatCount;
    var s = model.stats;
    var sl = officeSlotsInfo(o);
    var slotsTotal = (sl.seat_counts && sl.seat_counts.slots_total) || seatCount;
    var activeTotal = (sl.seat_counts && sl.seat_counts.active_total) || (empCount + 1);
    var summary = officeHeroSummaryHTML(model, o);

    var hero = '<section class="hero">' +
      '<div><span class="eyebrow">' + esc(fmtToday()) + '</span><h1>' + esc(greeting()) + '，' + esc(bossLabel()) + '。</h1><p class="hero-sub" id="officeHeroSummary">' + summary + '</p></div>' +
      '<div class="pulse" aria-label="工位状态汇总">' +
        '<div class="pulse-item"><div class="pulse-num" data-pulse="total">' + empCount + '</div><div class="pulse-label">在员工位</div></div>' +
        '<div class="pulse-item"><div class="pulse-num num-ok"><span class="dot working"></span><span data-pulse="working">' + s.working + '</span></div><div class="pulse-label">工作中</div></div>' +
        '<div class="pulse-item"><div class="pulse-num"><span class="dot idle"></span><span data-pulse="idle">' + s.idle + '</span></div><div class="pulse-label">空闲</div></div>' +
        '<div class="pulse-item"><div class="pulse-num num-unknown"><span class="dot unknown"></span><span data-pulse="unknown">' + s.unknown + '</span></div><div class="pulse-label">未确认</div></div>' +
      '</div>' +
      '<a class="btn btn-soft btn-sm office-roster-entry" id="bossRosterEntry" href="#/boss/roster">伙伴名册</a>' +
    '</section>';

    var quick = '<section class="office-quick" aria-label="待办与未读入口">' +
      officeQuickItems(o).map(quickTile).join('') +
    '</section>';

    var legend = '<div class="legend" aria-label="状态图例（6 种，文字 + 色点）">' +
      '<span class="legend-item"><span class="dot working"></span>工作中</span>' +
      '<span class="legend-item"><span class="dot idle"></span>空闲</span>' +
      '<span class="legend-item"><span class="dot unknown"></span>未确认</span>' +
      '<span class="legend-item"><span class="dot unknown is-empty"></span>未知</span>' +
      (sl.hasSlots ? '<span class="legend-item"><span class="legend-swatch-reserved" aria-hidden="true"></span>预留工位</span>' : '') +
    '</div>';
    var liveBanner = (!model.liveAvailable) ? '<div class="live-banner" role="status">' + icon('alert', 'ico-sm') + '<span>真实工作状态未接入，当前显示为未确认' + (model.liveWarning ? '（' + esc(model.liveWarning) + '）' : '') + '</span></div>' : '';


    var viewToggle = '<div class="seg seg-sm" role="tablist" aria-label="办公室视图">' +
      '<button type="button" class="seg-btn' + (S.officeView !== 'list' ? ' active' : '') + '" data-act="office-view" data-v="map" aria-pressed="' + (S.officeView !== 'list' ? 'true' : 'false') + '">' + icon('map', 'ico-sm') + '地图</button>' +
      '<button type="button" class="seg-btn' + (S.officeView === 'list' ? ' active' : '') + '" data-act="office-view" data-v="list" aria-pressed="' + (S.officeView === 'list' ? 'true' : 'false') + '">' + icon('users', 'ico-sm') + '清单</button>' +
    '</div>';

    var isList = S.officeView === 'list';
    var deptZones = desks.map(function (d, idx) {
      var items = d.items || [];
      var resSlots = (sl.reservedByDept[d.dept] || []);
      var cells = items.length + resSlots.length;
      return '<div class="fp-zone fp-dept fp-dept-' + (idx + 1) + '" data-dept="' + esc(d.dept) + '">' +
        '<div class="fp-zone-title"><span class="fp-dept-name">' + esc(d.dept) + '</span><span class="fp-tag">' + items.length + ' 位伙伴</span>' + (resSlots.length ? '<span class="fp-tag fp-tag-reserved">预留 ' + resSlots.length + '</span>' : '') + '</div>' +
        '<div class="fp-desks fp-desks-' + (cells || 1) + '">' + items.map(function (it) { return officeSeatHTML(it); }).join('') + resSlots.map(function (rs) { return reservedSeatHTML(rs); }).join('') + '</div>' +
      '</div>';
    }).join('');

    var bossZone = '<div class="fp-zone fp-boss-zone" data-dept="' + esc(OFFICE_BOSS_DEPT) + '">' +
      '<div class="fp-zone-title"><span class="fp-dept-name">' + esc(bossLabel()) + '工位</span><span class="fp-tag boss-tag">固定 · ' + esc(bossSeal()) + '印</span></div>' +
      '<div class="fp-boss-seat">' + officeSeatHTML(bossSeat) + '</div>' +
    '</div>';

    var floor = '<div class="fp-viewport" id="officeViewport" data-office-viewport="1">' +
      '<div class="fp' + (S.officeZoom > 1.001 ? ' is-zoomed' : '') + '" id="officeFloor" style="transform:' + officeTransformStyle(S.officeZoom, S.officePan) + '" role="group" aria-label="2D 俯视仿真办公室全员版：4 个部门 ' + empCount + ' 位伙伴 + ' + bossLabel() + '，共 ' + slotsTotal + ' 个工位（含预留 ' + sl.reservedCount + ' 个）">' +
        '<div class="fp-depts">' + deptZones + '</div>' +
        '<div class="fp-aisle fp-aisle-h" aria-hidden="true"><span>走道</span></div>' +
        '<div class="fp-public">' +
          bossZone +
          '<div class="fp-zone fp-meeting"><div class="fp-room-label">会议区</div>' + meetingHTML() + '</div>' +
          '<div class="fp-zone fp-rest"><div class="fp-room-label">休息区</div>' + restHTML() + '</div>' +
        '</div>' +
      '</div>' +
    '</div>';

    function listRows(items) {
      return items.map(function (it) {
        var u = it.user, w = it.work || normWork(it, false);
        if (u.is_boss || u.id === 'boss') return bossRowHTML(bossSeat);
        return '<button type="button" class="office-row' + (S.officeFocus === u.id ? ' is-focus' : '') + '" data-act="desk-open" data-uid="' + esc(u.id) + '" data-from="list" aria-label="' + esc(u.name + '，' + u.role + '，' + w.label + (w.workTitle ? '，' + w.workTitle : '') + '，点开详情') + '">' +
          avatar(u, 'lg') +
          '<span class="office-row-main"><span class="office-row-name">' + esc(u.name) + (u.alias ? ' <em>' + esc(u.alias) + '</em>' : '') + '</span><span class="office-row-role">' + esc(u.role) + ' · ' + esc(u.dept) + '</span>' + workRowLine(w) + '</span>' +
          '<span class="office-row-side">' + workPillHTML(w) + '<span class="office-row-meta">' + esc(workMetaText(w)) + '</span></span>' +
          icon('chevRight', 'entry-arrow') +
        '</button>';
      }).join('');
    }
    var list = '<div class="office-list">' +
      desks.map(function (d) {
        var nRes = (sl.reservedByDept[d.dept] || []).length;
        return '<div class="office-list-group"><div class="office-list-dept">' + esc(d.dept) + ' <span>' + (d.items || []).length + ' 人</span></div>' + listRows(d.items || []) + reservedSummaryRow(nRes) + '</div>';
      }).join('') +
      '<div class="office-list-group"><div class="office-list-dept">' + esc(bossLabel()) + '工位 <span>固定 · ' + esc(bossSeal()) + '印</span></div>' + bossRowHTML(bossSeat) + '</div>' +
    '</div>';

    var zoomCtl = isList ? '' : officeZoomCtlHTML();
    var mapCard = '<section class="card office-card">' +
      '<div class="card-head">' +
        '<h2 class="card-title">2D 俯视仿真办公室 <span class="count-pill brand">全员版 · ' + desks.length + ' 部门 ' + slotsTotal + ' 工位</span></h2>' +
        (sl.hasSlots ? '<span class="card-note office-seat-stat" id="officeSeatStat">在岗 ' + activeTotal + ' · 预留 ' + sl.reservedCount + '</span>' : '') +
        '<div class="office-tools">' + viewToggle + zoomCtl + '<button type="button" class="btn btn-sm btn-ghost" data-act="office-refresh" title="刷新最新工位状态">' + icon('refresh', 'ico-sm') + '刷新</button>' +
          '<span class="card-note office-updated" id="officeUpdated">' + esc(officeUpdatedText()) + '</span></div>' +
      '</div>' +
      '<div class="office-legend-row">' + legend + '<span class="office-pan-hint" id="officePanHint"' + (S.officeZoom > 1.001 ? '' : ' hidden') + '>按住拖动可平移</span></div>' +
      (isList ? list : floor) +

    '</section>';

    return hero + liveBanner + quick + mapCard;
  }

  // 老板主位本地兜底（/api/office 契约保持 0918106：不含 boss 字段；老板不计入 12 位员工统计）
  function localBossDesk() {
    return {
      user: BOSS_USER,
      status: { label: '未知', cls: 'unknown', src: bossLabel() + '账号不设置工位状态', at: '—', value: '' },
      desk: { id: 'OPC-BOSS', dept: '总经理办公室' },
      dynamics: { daily: { state: 'none' }, ideas: [], reports: [] },
      note: bossLabel() + '账号不设置工位状态；' + bossLabel() + '工位不展示日报、想法与汇报卡动态。'
    };
  }

  // ---------- R-405 工位详情头像放大查看 lightbox（独立逻辑，不改既有 avatar()/modal 行为） ----------
  function avatarZoomHTML(u) {
    if (!u || u.is_boss || u.id === 'boss') return avatar(u, 'xl');
    var name = String(u.name || '成员');
    return '<button type="button" class="avatar-lightbox-trigger" disabled data-avatar-zoom="pending" data-avatar-name="' + esc(name) + '" aria-label="放大查看' + esc(name) + '的头像">' + avatar(u, 'xl') + '</button>';
  }
  function avatarZoomReady(btn) {
    if (!btn || btn.getAttribute('data-avatar-zoom') !== 'pending') return;
    var img = btn.querySelector('img');
    if (!img || !(img.complete && img.naturalWidth > 0)) return;
    btn.disabled = false;
    btn.setAttribute('data-avatar-zoom', 'ready');
    btn.setAttribute('data-act', 'avatar-lightbox-open');
    btn.setAttribute('title', '点击放大查看头像');
  }
  function avatarZoomFail(btn) {
    if (!btn || btn.getAttribute('data-avatar-zoom') !== 'pending') return;
    btn.setAttribute('data-avatar-zoom', 'none');
    btn.classList.add('is-noimg');
    btn.removeAttribute('aria-label');
    btn.removeAttribute('data-avatar-name');
  }
  // 仅真实头像图加载成功后才可点；占位/加载失败保持 disabled（不可点/不进 Tab、无 zoom-in、不弹）
  document.addEventListener('load', function (e) {
    var img = e.target;
    if (img && img.tagName === 'IMG' && img.closest) avatarZoomReady(img.closest('.avatar-lightbox-trigger'));
  }, true);
  document.addEventListener('error', function (e) {
    var img = e.target;
    if (img && img.tagName === 'IMG' && img.closest) avatarZoomFail(img.closest('.avatar-lightbox-trigger'));
  }, true);
  var avatarLightboxPrev = null;
  function openAvatarLightbox(src, name, trigger) {
    if (!src) return;
    closeAvatarLightbox(false);
    avatarLightboxPrev = trigger || document.activeElement || null;
    var lb = document.createElement('div');
    lb.id = 'avatarLightbox';
    lb.className = 'avatar-lightbox';
    lb.setAttribute('role', 'dialog');
    lb.setAttribute('aria-modal', 'true');
    lb.setAttribute('aria-label', '头像放大查看');
    lb.innerHTML = '<div class="avatar-lightbox-panel">' +
      '<button type="button" class="avatar-lightbox-close" data-act="avatar-lightbox-close" aria-label="关闭头像查看">' + icon('x') + '</button>' +
      '<img class="avatar-lightbox-img" src="' + esc(src) + '" alt="' + esc(String(name || '成员')) + '的头像">' +
      '</div>';
    document.body.appendChild(lb);
    var lbBtn = lb.querySelector('.avatar-lightbox-close');
    if (lbBtn) { try { lbBtn.focus({ preventScroll: true }); } catch (e0) { /* noop */ } }
  }
  function closeAvatarLightbox(restoreFocus) {
    var lb = document.getElementById('avatarLightbox');
    if (lb && lb.parentNode) lb.parentNode.removeChild(lb);
    var prev = avatarLightboxPrev; avatarLightboxPrev = null;
    if (restoreFocus === false) return;
    if (prev && document.contains && document.contains(prev) && typeof prev.focus === 'function') { try { prev.focus({ preventScroll: true }); } catch (e1) { /* noop */ } return; }
    var modal = document.querySelector('#modalRoot .modal');
    if (modal && typeof modal.focus === 'function') { try { modal.focus({ preventScroll: true }); } catch (e2) { /* noop */ } }
  }

  async function openDeskModal(uid, opts) {
    opts = opts || {};
    try {
      var d;
      try {
        d = await api('/api/office/desk/' + encodeURIComponent(uid));
      } catch (e0) {
        if (uid === 'boss') { d = localBossDesk(); } else { throw e0; }
      }
      var u = d.user, st = d.status, dy = d.dynamics || { daily: { state: 'none' }, ideas: [], reports: [] };
      var isBossDesk = !!(u.is_boss || u.id === 'boss');
      var deskLiveAvail = (d.live_available !== undefined) ? d.live_available !== false : ((d.live !== undefined) ? true : false);
      var w = isBossDesk ? null : normWork(d, deskLiveAvail);
      var deptLabel = (u.dept && u.dept !== '—') ? u.dept : ((d.desk && d.desk.dept) || '总经理办公室');
      var items = [];
      if (dy.daily && dy.daily.state === 'submitted') {
        items.push('<div class="dyn-item"><div class="dyn-head"><span class="tag brand">' + icon('file', 'ico-sm') + '今日日报 · 已本人确认提交</span><span class="dyn-time">' + esc(fmtListTime(dy.daily.updated_at)) + '</span></div>' +
          '<p class="dyn-text">' + esc(dy.daily.done) + '</p>' +
          (dy.daily.next ? '<p class="dyn-sub">下一步：' + esc(dy.daily.next) + '</p>' : '') + '</div>');
      }
      (dy.ideas || []).forEach(function (x) {
        items.push('<div class="dyn-item"><div class="dyn-head"><span class="tag brand">' + icon('spark', 'ico-sm') + '想法 · 仅老板可见（默认）</span><span class="dyn-time">' + esc(fmtListTime(x.updated_at)) + '</span></div>' +
          '<p class="dyn-text">' + esc(x.text) + '</p></div>');
      });
      (dy.reports || []).forEach(function (r) {
        items.push('<div class="dyn-item"><div class="dyn-head"><span class="tag accent">' + icon('flag', 'ico-sm') + '汇报卡 · 来自「' + esc(r.group_name || '群聊') + '」' + (r.kind === 'msg_report' ? '（群内消息汇报）' : '') + '</span><span class="dyn-time">' + esc(fmtListTime(r.created_at)) + '</span></div>' +
          '<p class="dyn-text">' + esc(r.conclusion) + '</p></div>');
      });
      var statusDetail, workBlock = '', manualNote = '', pillHtml;
      if (isBossDesk) {
        pillHtml = statusPill(st);
        statusDetail = st.at === '—' ? esc(st.src || (bossLabel() + '账号不设置工位状态')) : (esc(st.src) + ' · 更新于 ' + esc(fmtFull(st.at)) + '（' + esc(fmtRel(st.at)) + '）');
      } else {
        pillHtml = workPillHTML(w);
        statusDetail = w.cls === 'working' ? (esc(w.sourceLabel || 'Cindy 当前任务') + ' · 实时') : (w.liveAvailable === false ? '真实工作状态未接入' : (w.src ? esc(w.src) : ''));
        if (w.workTitle) {
          var metaParts = [];
          metaParts.push('来源：' + (w.sourceLabel || 'Cindy 当前任务'));
          var stHm = fmtWorkHM(w.currentWork && w.currentWork.started_at);
          if (stHm) metaParts.push('开始 ' + stHm);
          var upTxt = fmtWorkUpdated(w.currentWork && w.currentWork.updated_at);
          if (upTxt) metaParts.push('更新 ' + upTxt);
          workBlock = '<div class="work-now is-working">' +
            '<div class="work-now-label"><span class="dot working"></span>当前在做</div>' +
            '<div class="work-now-title">' + esc(w.workTitle) + '</div>' +
            '<div class="work-now-meta">' + esc(metaParts.join(' · ')) + '</div>' +
            (w.currentWork && Number(w.currentWork.running_count) > 1 ? '<div class="work-now-meta">另有 ' + (Number(w.currentWork.running_count) - 1) + ' 个会话运行中</div>' : '') +
          '</div>';
        } else {
          var lw = w.lastWork;
          var lwTitle = (lw && lw.title) ? String(lw.title) : '';
          var lwAt = lw && lw.at ? lw.at : '';
          var mainTxt = '', subTxt = '';
          if (!w.liveAvailable || !w.live) {
            if (w.liveAvailable && w.label === '未确认' && lwTitle) {
              mainTxt = '未确认（最近一次上报：' + lwTitle + (lwAt ? ' · ' + fmtWorkAgo(lwAt) : '') + '）';
            } else {
              mainTxt = '暂无真实工作数据';
            }
            subTxt = '';
          } else if (w.label === '未确认') {
            mainTxt = lwTitle ? ('未确认（最近一次上报：' + lwTitle + (lwAt ? ' · ' + fmtWorkAgo(lwAt) : '') + '）') : '暂无真实工作数据';
          } else {
            mainTxt = '当前没有进行中的工作';
            if (lwTitle) subTxt = '最近一次：' + lwTitle + (lwAt ? ' · ' + fmtWorkAgo(lwAt) : '');
          }
          workBlock = '<div class="work-now is-neutral">' +
            '<div class="work-now-main">' + esc(mainTxt) + '</div>' +
            (subTxt ? '<div class="work-now-sub">' + esc(subTxt) + '</div>' : '') +
          '</div>';
        }
        if (w.manual) {
          manualNote = '<div class="manual-note">本人备注：' + esc(w.manual) + '（仅备注）</div>';
        }
      }
      var aliasHtml = u.alias ? '<span class="alias">' + esc(u.alias) + '</span>' : '';
      var idBlock = '<div class="desk-id">' + avatarZoomHTML(u) + '<div><div class="me-name">' + esc(u.name) + aliasHtml + '</div>' +
          '<div class="me-role">' + esc(u.role) + ' · ' + esc(deptLabel) + ' · 工位 ' + esc(d.desk ? d.desk.id : ('OPC-' + u.id.toUpperCase())) + '</div></div></div>';
      var liveWorkHtml = workBlock;
      var liveStatusHtml = '<div class="row">' + pillHtml + (statusDetail ? '<span class="me-meta">' + statusDetail + '</span>' : '') + '</div>' + manualNote;
      var liveDynHtml = '<div class="desk-dyn-head"><h3 class="dyn-title">当天获准展示的动态</h3><span class="card-note">' + esc(fmtToday()) + '</span></div>' +
        (items.length ? items.join('') : '<div class="empty-mini">' + icon('checkCircle') + '<span>今天暂无获准展示的动态。</span></div>');
      var body = '<div class="desk-modal" data-desk-modal="' + esc(u.id) + '">' + idBlock +
        '<div class="desk-live-work" data-desk-live="work">' + liveWorkHtml + '</div>' +
        '<div class="desk-status-box" data-desk-live="status">' + liveStatusHtml + '</div>' +
        '<div class="desk-live-dyn" data-desk-live="dyn">' + liveDynHtml + '</div>' +
      '</div>';
      var title = '工位详情 · ' + u.name;
      var sub = esc(u.role) + ' · ' + esc(deptLabel);
      if (opts.refresh) {
        var inner = document.getElementById('deskModalInner');
        if (!inner) return;
        var rootEl = inner.querySelector('.desk-modal');
        if (!rootEl || rootEl.getAttribute('data-desk-modal') !== String(u.id)) {
          // 弹窗目标不一致（极少见）：整块替换但保留弹窗内滚动
          var modalBody0 = inner.closest('.modal-body');
          var keepScroll0 = modalBody0 ? modalBody0.scrollTop : 0;
          inner.innerHTML = body;
          if (modalBody0) modalBody0.scrollTop = keepScroll0;
        } else {
          // R-406：只更新数据字段（当前在做 / 状态与备注 / 当天动态），不重建弹窗 DOM、不重置弹窗内滚动
          var patchMap = { work: liveWorkHtml, status: liveStatusHtml, dyn: liveDynHtml };
          Object.keys(patchMap).forEach(function (k) {
            var region = rootEl.querySelector('[data-desk-live="' + k + '"]');
            if (region && region.innerHTML !== patchMap[k]) region.innerHTML = patchMap[k];
          });
          var nameEl = rootEl.querySelector('.me-name');
          var nameHtml = esc(u.name) + aliasHtml;
          if (nameEl && nameEl.innerHTML !== nameHtml) nameEl.innerHTML = nameHtml;
          var roleEl = rootEl.querySelector('.me-role');
          var roleHtml = esc(u.role) + ' · ' + esc(deptLabel) + ' · 工位 ' + esc(d.desk ? d.desk.id : ('OPC-' + u.id.toUpperCase()));
          if (roleEl && roleEl.innerHTML !== roleHtml) roleEl.innerHTML = roleHtml;
        }
        var mt = document.querySelector('#modalRoot .modal-title'); if (mt && mt.textContent !== title) mt.textContent = title;
        var ms = document.querySelector('#modalRoot .modal-sub'); if (ms && ms.innerHTML !== sub) ms.innerHTML = sub;
        S.openDeskUid = uid; S.modalKind = 'desk';
        return;
      }
      S.openDeskUid = uid; S.modalKind = 'desk';
      openModal(modalHead(title) +
        '<div class="modal-body"><div id="deskModalInner">' + body + '</div></div>' +
        '<div class="modal-foot"><button type="button" class="btn" data-act="modal-close">关闭</button></div>');
    } catch (e) { if (!opts.refresh) notify(e.message || '工位详情加载失败'); }
  }

  // 轮询/手动刷新：数据未变只更新时间；有变化只局部更新工位气泡/桌面色调/计数/统计/列表行，不重建整页；弹窗打开时同步刷新详情
  function updateOfficeHeaderLive(model) {
    var o = S.data.office || {};
    var root = document.getElementById('app');
    if (!root) return;
    officeQuickItems(o).forEach(function (item) {
      var a = root.querySelector('.quick-tile[data-quick="' + item.key + '"]');
      if (!a) return;
      var num = a.querySelector('.quick-num'); var numTxt = String(item.value); if (num && num.textContent !== numTxt) num.textContent = numTxt;
      var sub = a.querySelector('.quick-sub'); var subTxt = item.sub || ''; if (sub && sub.textContent !== subTxt) sub.textContent = subTxt;
      var accent = !!(item.accent && item.value);
      if (a.classList.contains('is-accent') !== accent) a.classList.toggle('is-accent', accent);
      var aria = item.label + ' ' + item.value + '，' + item.sub;
      if (a.getAttribute('aria-label') !== aria) a.setAttribute('aria-label', aria);
    });
    var hs = document.getElementById('officeHeroSummary');
    if (hs) {
      var hsHtml = officeHeroSummaryHTML(model, o);
      if (hs.innerHTML !== hsHtml) hs.innerHTML = hsHtml;
    }
    var pulseMap = { total: model.empCount, working: model.stats.working, idle: model.stats.idle, unknown: model.stats.unknown };
    Object.keys(pulseMap).forEach(function (k) {
      var el = root.querySelector('[data-pulse="' + k + '"]'); var val = String(pulseMap[k]);
      if (el && el.textContent !== val) el.textContent = val;
    });
    updateOfficeUpdatedLabel();
  }

  function patchOfficeLive() {
    var root = document.getElementById('app');
    var o = S.data.office;
    if (!root || !o) return false;
    var model = officeData(o);
    if (S.officeView === 'list') {
      var rows = root.querySelectorAll('.office-list .office-row');
      if (rows.length !== model.empCount + 1) return false;
      model.desks.forEach(function (d) {
        d.items.forEach(function (it) {
          var u = it.user, w = it.work || normWork(it, false);
          var row = null;
          rows.forEach(function (el) { if (el.dataset.uid === u.id) row = el; });
          if (!row) return;
          var mainEl = row.querySelector('.office-row-main');
          var rowMainHtml = '<span class="office-row-name">' + esc(u.name) + (u.alias ? ' <em>' + esc(u.alias) + '</em>' : '') + '</span><span class="office-row-role">' + esc(u.role) + ' · ' + esc(u.dept) + '</span>' + workRowLine(w);
          if (mainEl && mainEl.innerHTML !== rowMainHtml) mainEl.innerHTML = rowMainHtml;
          var side = row.querySelector('.office-row-side');
          var rowSideHtml = workPillHTML(w) + '<span class="office-row-meta">' + esc(workMetaText(w)) + '</span>';
          if (side && side.innerHTML !== rowSideHtml) side.innerHTML = rowSideHtml;
          var rowAria = u.name + '，' + u.role + '，' + w.label + (w.workTitle ? '，' + w.workTitle : '') + '，点开详情';
          if (row.getAttribute('aria-label') !== rowAria) row.setAttribute('aria-label', rowAria);
        });
      });
      updateOfficeHeaderLive(model);
      return true;
    }
    var seatEls = root.querySelectorAll('#officeFloor .seat');
    if (seatEls.length !== model.empCount + 1 + officeSlotsInfo(o).reservedCount) return false;
    model.desks.forEach(function (d) {
      d.items.forEach(function (it) {
        var u = it.user, w = it.work || normWork(it, false);
        var seat = null;
        seatEls.forEach(function (el) { if (el.dataset.uid === u.id) seat = el; });
        if (!seat) return;
        var focusCls = S.officeFocus === u.id ? ' is-focus' : '';
        var newCls = 'seat st-' + w.cls + focusCls;
        if (seat.className !== newCls) seat.className = newCls;
        var bubble = seat.querySelector('.seat-bubble');
        var bubbleHTML = workBubbleHTML(w);
        if (bubble && bubble.innerHTML !== bubbleHTML) bubble.innerHTML = bubbleHTML;
        var seatAria = u.name + '，' + u.role + '，' + w.label + (w.workTitle ? '，' + w.workTitle : '') + '，点开详情';
        if (seat.getAttribute('aria-label') !== seatAria) seat.setAttribute('aria-label', seatAria);
        var seatTitle = u.name + ' · ' + u.role + ' · ' + w.label + (w.workTitle ? ' · ' + w.workTitle : '') + '（' + workMetaText(w) + '）';
        if (seat.getAttribute('title') !== seatTitle) seat.setAttribute('title', seatTitle);
      });
    });
    updateOfficeHeaderLive(model);
    return true;
  }

  async function refreshOfficeData(opts) {
    opts = opts || {};
    var prevJson = JSON.stringify(S.data.office || null);
    var res = await Promise.all([api('/api/office'), api('/api/me')]);
    var o = res[0], me = res[1];
    applyMe(me);
    var changed = JSON.stringify(o) !== prevJson;
    S.data.office = o;
    if (changed) S.officeUpdated = new Date();
    var route = parseHash();
    var onOffice = route.page === 'boss-home' || route.page === 'boss-office';
    if (!onOffice) { renderChrome(); return false; }
    if (changed) {
      var live = patchOfficeLive();
      if (!live) {
        // R-406：需整页重绘时，若轮询且用户交互中/弹窗打开→推迟到交互结束后补刷（数据已在内存）
        if (opts.fromPoll && (rfInteracting() || rfModalOpen())) { S.rfDirty = true; renderChrome(); }
        else render();
      } else renderChrome();
    } else {
      // R-406：无变化不触碰主内容 DOM（不重写“上次更新”时间文案；main childList=0）
      renderChrome();
    }
    var mr = document.getElementById('modalRoot');
    if (S.openDeskUid && mr && mr.children.length) {
      if (S.openDeskUid !== 'boss') await openDeskModal(S.openDeskUid, { refresh: true });
    }
    return changed;
  }

  async function refreshOfficeNow() {
    if (S.polling) return;
    S.polling = true;
    try { await refreshOfficeData({ manual: true }); notify('已刷新最新工位状态'); }
    catch (e) { notify(e.message || '刷新失败'); }
    finally { S.polling = false; }
  }

  // ---------- R-407 想法墙：重新定位文案＋完整本地时间＋「全部想法」弹窗（只读） ----------
  var IDEA_WALL_SUB = '不只聊工作：生活里的小事、在公司的真实体会和感受、开心的或想吐槽的情绪，都可以写在这里';
  var IDEA_EMPTY_TITLE = '还没有想法';
  var IDEA_EMPTY_TEXT = '生活里的小事、在公司的真实体会和感受、开心的或想吐槽的情绪，都会显示在这里。';
  function ideaStamp(iso) {
    var d = parseIso(iso); if (!d) return '—';
    return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()) + ' ' + pad(d.getHours()) + ':' + pad(d.getMinutes());
  }
  function ideaTimeField(x) { return (x && (x.created_at || x.updated_at)) || ''; }
  function ideaAuthorSub(x) {
    var alias = String((x && x.alias) || '').trim(), role = String((x && x.role) || '').trim();
    return [alias, role].filter(Boolean).join(' · ');
  }
  function ideaSortDesc(list) {
    return list.slice().sort(function (a, b) {
      var da = parseIso(ideaTimeField(a)), db = parseIso(ideaTimeField(b));
      return (db ? db.getTime() : 0) - (da ? da.getTime() : 0);
    });
  }
  function ideaAllItemHTML(x) {
    var sub = ideaAuthorSub(x), raw = ideaTimeField(x);
    return '<article class="idea-all-item">' +
      '<div class="idea-all-head">' + avatar({ id: x.author_id, name: x.name, color: x.color }, 'sm') +
        '<span class="idea-all-author">' + esc(x.name || '') + '</span>' +
        (sub ? '<span class="idea-all-role">' + esc(sub) + '</span>' : '') +
        '<time class="idea-all-time" datetime="' + esc(raw) + '">' + esc(ideaStamp(raw)) + '</time>' +
      '</div>' +
      '<p class="idea-all-text">' + esc(String(x.text || '')) + '</p>' +
    '</article>';
  }
  function ideaAllBodyHTML() {
    var a = S.ideaAll || {};
    if (a.loading) return '<div class="idea-all-state" role="status">正在加载想法…</div>';
    if (a.error) return '<div class="idea-all-state idea-all-error" role="alert">' + icon('alert') + '<span>' + esc(a.error) + '</span><button type="button" class="btn btn-sm" data-act="idea-all-retry">重试</button></div>';
    var items = a.items || [];
    if (!items.length) return emptyBlock('spark', IDEA_EMPTY_TITLE, IDEA_EMPTY_TEXT);
    return items.map(ideaAllItemHTML).join('');
  }
  function ideaAllModalHTML() {
    var a = S.ideaAll || {};
    var n = a.loaded ? (a.items || []).length : 0;
    return '<div class="modal-backdrop idea-all-backdrop"><div class="modal idea-all-modal" role="dialog" aria-modal="true" aria-labelledby="ideaAllTitle" tabindex="-1">' +
      '<div class="modal-head idea-all-head">' +
        '<div class="idea-all-head-main"><div class="idea-all-title-row"><h2 class="modal-title" id="ideaAllTitle">全部想法</h2>' + (a.loaded ? '<span class="count-pill">' + n + '</span>' : '') + '</div>' +
          '<div class="modal-sub" role="status">' + (a.loaded ? ('按想法时间倒序 · 共 ' + n + ' 条') : '按想法时间倒序') + '</div></div>' +
        '<button type="button" class="modal-x" data-act="modal-close" data-focus-key="idea-all-x" aria-label="关闭">' + icon('x') + '</button>' +
      '</div>' +
      '<div class="modal-body idea-all-body">' + ideaAllBodyHTML() + '</div>' +
      '<div class="modal-foot idea-all-foot"><button type="button" class="btn" data-act="modal-close" data-focus-key="idea-all-foot-close">关闭</button></div>' +
    '</div></div>';
  }
  function ideaAllPaint() {
    if (S.modalKind !== 'idea-all') return;
    var root = document.getElementById('modalRoot');
    if (!root || !root.querySelector('.idea-all-modal')) return;
    var body = root.querySelector('.idea-all-body');
    var keep = body ? body.scrollTop : 0;
    var hadFocus = root.contains(document.activeElement);
    root.innerHTML = ideaAllModalHTML();
    var nb = root.querySelector('.idea-all-body');
    if (nb) nb.scrollTop = keep;
    if (hadFocus) {
      var xb = root.querySelector('.idea-all-modal .modal-x');
      if (xb) { try { xb.focus({ preventScroll: true }); } catch (e0) { /* noop */ } }
    }
  }
  async function ideaAllFetch() {
    if (!S.isBoss) return;
    S.ideaAll = { loading: true, loaded: false, items: [], error: '' };
    ideaAllPaint();
    try {
      var r = await api('/api/ideas');
      if (S.modalKind !== 'idea-all') return;
      var list = (r && Array.isArray(r.ideas)) ? r.ideas : [];
      S.ideaAll = { loading: false, loaded: true, items: ideaSortDesc(list), error: '' };
    } catch (e) {
      if (S.modalKind !== 'idea-all') return;
      S.ideaAll = { loading: false, loaded: false, items: [], error: (e && e.message) || '想法加载失败，请重试' };
    }
    ideaAllPaint();
  }
  function openIdeaAllModal(trigger) {
    if (!S.isBoss) return;
    var root = document.getElementById('modalRoot');
    if (!root) return;
    var trig = trigger || document.activeElement;
    S.modalTrigger = (trig && trig !== document.body && typeof trig.focus === 'function') ? trig : null;
    S.modalBusy = false; S.modalKind = 'idea-all'; S.openDeskUid = null;
    S.ideaAll = { loading: true, loaded: false, items: [], error: '' };
    root.innerHTML = ideaAllModalHTML();
    document.body.style.overflow = 'hidden';
    var first = root.querySelector('.idea-all-modal .modal-x') || root.querySelector('.idea-all-modal');
    setTimeout(function () { try { (first || root.querySelector('.idea-all-modal')).focus({ preventScroll: true }); } catch (e0) { /* noop */ } }, 40);
    ideaAllFetch();
  }

  // ---------- 老板首页 ----------
  function renderBossHome() {
    var o = S.data.office;
    var hm = officeData(o);
    var s = hm.stats;
    var pending = (o.agenda && o.agenda.pending) || [];
    var risks = (o.agenda && o.agenda.risks) || [];
    var deliver = (o.agenda && o.agenda.deliver) || [];
    var pmUnread = o.unread_pm || [];
    var repUnread = o.unread_reports || [];
    var unreadNames = pmUnread.map(function (x) { return x.emp.name; }).join('、');

    var summary = hm.empCount + ' 位伙伴在岗，<b>' + s.working + '</b> 位工作中；' +
      (o.unread_pm_total ? '<span class="hl-accent">' + o.unread_pm_total + ' 条私聊未读</span>' : '私聊暂无未读') + '，' +
      (o.unread_reports_total ? '<span class="hl-accent">' + o.unread_reports_total + ' 份群汇报待阅</span>' : '没有待阅的群汇报') + '，' +
      (pending.length ? '<b>' + pending.length + '</b> 件事等您拍板' : '暂无待您拍板的事') + '。';

    var hero = '' +
      '<section class="hero">' +
        '<div>' +
          '<span class="eyebrow">' + esc(fmtToday()) + '</span>' +
          '<h1>' + esc(greeting()) + '，' + esc(bossLabel()) + '。</h1>' +
          '<p class="hero-sub">' + summary + '</p>' +
        '</div>' +
        '<div class="pulse" aria-label="工位状态汇总">' +
          '<div class="pulse-item"><div class="pulse-num">' + s.total + '</div><div class="pulse-label">在员工位</div></div>' +
          '<div class="pulse-item"><div class="pulse-num num-ok"><span class="dot working"></span>' + s.working + '</div><div class="pulse-label">工作中</div></div>' +
          '<div class="pulse-item"><div class="pulse-num"><span class="dot idle"></span>' + s.idle + '</div><div class="pulse-label">空闲</div></div>' +
          '<div class="pulse-item"><div class="pulse-num num-unknown"><span class="dot unknown"></span>' + s.unknown + '</div><div class="pulse-label">未确认</div></div>' +
        '</div>' +
      '</section>';

    // 待您拍板
    var cardPending = '' +
      '<section class="card tone-accent c-pending' + (pending.length ? '' : ' is-emptystate') + '">' +
        '<div class="card-head">' +
          '<h2 class="card-title">待您拍板 <span class="count-pill accent">' + pending.length + ' 项</span></h2>' +
          '<span class="card-note">等您定的事</span>' +
        '</div>' +
        (pending.length ? pending.map(function (x, i) {
          return '<div class="agenda-item">' +
            '<span class="agenda-idx">' + pad(i + 1) + '</span>' +
            '<div class="agenda-body"><div class="agenda-text">' + esc(x.t) + '</div>' +
            '<div class="agenda-meta"><span class="tag accent">' + esc(x.s) + '</span></div></div>' +
          '</div>';
        }).join('') : '<div class="empty-mini">' + icon('checkCircle') + '<span>眼下没有等您拍板的事。</span></div>') +
      '</section>';

    // 私聊 · 未读
    var cardPm = '' +
      '<section class="card c-pm">' +
        '<div class="card-head">' +
          '<h2 class="card-title">私聊 · 未读' + (o.unread_pm_total ? ' <span class="count-pill accent">' + o.unread_pm_total + '</span>' : '') + '</h2>' +
          '<a class="card-link" href="#/boss/inbox">收件箱' + icon('chevRight') + '</a>' +
        '</div>' +
        (pmUnread.length ? '<div class="mini-list">' + pmUnread.slice(0, 3).map(function (x) {
          return '<a class="mini-row" href="#/boss/inbox/pm/' + encodeURIComponent(x.emp.id) + '">' +
            avatar(x.emp, 'md') +
            '<div class="mini-main">' +
              '<div class="mini-top"><span class="mini-name">' + esc(x.emp.name) + '</span><span class="mini-role">' + esc(x.emp.role) + '</span></div>' +
              '<div class="mini-text">' + (x.last_from_boss ? '你：' : '') + esc(x.last_text) + '</div>' +
            '</div>' +
            '<div class="mini-side"><span class="unread-badge" aria-label="未读 ' + x.unread + ' 条">' + x.unread + '</span><span class="mini-time">' + esc(fmtListTime(x.last_at)) + '</span></div>' +
          '</a>';
        }).join('') + '</div>' +
          (pmUnread.length > 3 ? '<div class="card-foot">还有 ' + (pmUnread.length - 3) + ' 位伙伴的私聊未读，<a href="#/boss/inbox">去收件箱查看</a></div>' : '')
        : '<div class="empty-mini">' + icon('checkCircle') + '<span>暂无新的私聊。</span></div>') +
      '</section>';

    // 群汇报 · 待阅
    var cardReports = '' +
      '<section class="card c-reports">' +
        '<div class="card-head">' +
          '<h2 class="card-title">群汇报 · 待阅' + (o.unread_reports_total ? ' <span class="count-pill accent">' + o.unread_reports_total + '</span>' : '') + '</h2>' +
          '<a class="card-link" href="#/boss/inbox/reports">全部汇报' + icon('chevRight') + '</a>' +
        '</div>' +
        (repUnread.length ? '<div class="mini-list">' + repUnread.slice(0, 2).map(function (r) {
          return '<a class="mini-row" href="#/boss/inbox/reports">' +
            avatar(r.sender, 'md') +
            '<div class="mini-main">' +
              '<div class="mini-top"><span class="mini-name">' + esc(r.sender ? r.sender.name : '') + '</span><span class="mini-source-chip">' + icon('users', 'ico-sm') + esc(r.group_name) + '</span></div>' +
              '<div class="mini-quote">结论：' + esc(r.conclusion) + '</div>' +
            '</div>' +
            '<div class="mini-side"><span class="unread-dot" aria-label="未读"></span><span class="mini-time">' + esc(fmtListTime(r.created_at)) + '</span></div>' +
          '</a>';
        }).join('') + '</div>'
        : '<div class="empty-mini">' + icon('checkCircle') + '<span>暂无待阅的群汇报。</span></div>') +
      '</section>';

    // 全员工位状态
    var desks = '<section class="card c-desks">' +
      '<div class="card-head">' +
        '<h2 class="card-title">全员工位状态</h2>' +
        '<div class="legend" aria-label="状态图例">' +
          '<span class="legend-item"><span class="dot working"></span>工作中</span>' +
          '<span class="legend-item"><span class="dot idle"></span>空闲</span>' +
          '<span class="legend-item"><span class="dot unknown"></span>未确认</span>' +
          '<span class="legend-item"><span class="dot unknown is-empty"></span>未知</span>' +
        '</div>' +
      '</div>' +
      '<div class="dept-grid">' + hm.desks.map(function (d) {
        return '<div class="dept-block">' +
          '<div class="dept-head"><span class="dept-name">' + esc(d.dept) + '</span><span class="dept-count">' + d.items.length + ' 人</span><i class="dept-rule"></i></div>' +
          '<div class="desk-grid">' + d.items.map(function (it) {
            var u = it.user, w = it.work || normWork(it, false);
            var wtitle = w.workTitle ? ' · ' + w.workTitle : '';
            return '<div class="desk st-' + w.cls + '" title="' + esc(u.name + ' · ' + u.role + ' · ' + w.label + wtitle + '（' + workMetaText(w) + '）') + '">' +
              avatar(u, 'md') +
              '<div class="desk-main">' +
                '<div class="desk-top"><span class="desk-name">' + esc(u.name) + '<span class="desk-alias">' + esc(u.alias) + '</span></span>' + workPillHTML(w) + '</div>' +
                '<div class="desk-role">' + esc(u.role) + '<span class="desk-meta"> · ' + esc(workMetaText(w)) + '</span></div>' +
                workRowLine(w) +
              '</div>' +
            '</div>';
          }).join('') + '</div>' +
        '</div>';
      }).join('') + '</div>' +
    '</section>';

    // 想法墙
    var ideas = ideaSortDesc(o.ideas_wall || []);
    var ideasCard = '<section class="card c-ideas">' +
      '<div class="card-head"><h2 class="card-title">想法墙 <span class="count-pill">' + ideas.length + '</span></h2>' +
        (S.isBoss ? '<button type="button" class="btn btn-sm btn-soft idea-all-btn" data-act="idea-all-open" data-focus-key="idea-all-open">查看全部（' + ideas.length + '）</button>' : '') +
      '</div>' +
      '<p class="idea-wall-sub">' + esc(IDEA_WALL_SUB) + '</p>' +
      (ideas.length ? '<div class="idea-scroll"><div class="idea-grid">' + ideas.map(function (i) {
        var sub = ideaAuthorSub(i), raw = ideaTimeField(i);
        return '<article class="idea-note">' +
          '<div class="idea-head">' + avatar({ id: i.author_id, name: i.name, color: i.color }, 'xs') +
            '<span class="idea-author">' + esc(i.name) + '</span>' + (sub ? '<span class="idea-role">' + esc(sub) + '</span>' : '') +
            '<span class="idea-time">' + esc(ideaStamp(raw)) + '</span>' +
          '</div>' +
          '<p class="idea-text">' + esc(i.text) + '</p>' +
        '</article>';
      }).join('') + '</div></div>' : emptyBlock('spark', IDEA_EMPTY_TITLE, IDEA_EMPTY_TEXT)) +
    '</section>';

    // 项目卡点
    var risksCard = '<section class="card c-risks' + (risks.length ? '' : ' is-emptystate') + '">' +
      '<div class="card-head"><h2 class="card-title">项目卡点 <span class="count-pill warn">' + risks.length + '</span></h2><span class="card-note">需要协调或留意</span></div>' +
      '<div>' + (risks.length ? risks.map(function (x) {
        return '<div class="dash-item"><span class="dash-dot risk"></span><div class="dash-body"><div class="dash-text">' + esc(x.t) + '</div></div><span class="tag warn dash-tag">' + esc(x.s) + '</span></div>';
      }).join('') : '<div class="empty-mini">' + icon('checkCircle') + '<span>目前没有卡点。</span></div>') + '</div>' +
    '</section>';

    // 本周交付
    var deliverCard = '<section class="card c-deliver' + (deliver.length ? '' : ' is-emptystate') + '">' +
      '<div class="card-head"><h2 class="card-title">本周交付 <span class="count-pill brand">' + deliver.length + '</span></h2><span class="card-note">本周要交的东西</span></div>' +
      '<div>' + (deliver.length ? deliver.map(function (x) {
        return '<div class="dash-item"><span class="dash-dot deliver"></span><div class="dash-body"><div class="dash-text">' + esc(x.t) + '</div></div><span class="tag ok dash-tag">' + esc(x.s) + '</span></div>';
      }).join('') : '<div class="empty-mini">' + icon('checkCircle') + '<span>本周暂无交付项。</span></div>') + '</div>' +
    '</section>';

    // 群聊与私聊入口
    var entryCard = '<section class="card c-entry">' +
      '<div class="card-head"><h2 class="card-title">群聊与私聊入口</h2></div>' +
      '<div class="entry-list">' +
        '<a class="entry-btn" href="#/boss/inbox">' +
          '<span class="entry-icon accent">' + icon('inbox') + '</span>' +
          '<div class="entry-main">' +
            '<div class="entry-title">私聊收件箱' + (o.unread_pm_total ? ' <span class="unread-badge">' + o.unread_pm_total + '</span>' : '') + '</div>' +
            '<div class="entry-sub">' + (o.unread_pm_total ? '未读来自 ' + esc(unreadNames || '伙伴') : '按员工分栏，未读优先') + '</div>' +
          '</div>' + icon('chevRight', 'entry-arrow') +
        '</a>' +
        '<a class="entry-btn" href="#/boss/groups">' +
          '<span class="entry-icon">' + icon('users') + '</span>' +
          '<div class="entry-main">' +
            '<div class="entry-title">群聊' + (o.group_invites ? ' <span class="unread-badge">' + o.group_invites + '</span>' : '') + '</div>' +
            '<div class="entry-sub">' + (o.groups_total ? '平台 ' + o.groups_total + ' 个工作群 · 已加入 ' + o.groups_joined + ' 个' : '暂无群聊') + (o.group_invites ? ' · ' + o.group_invites + ' 条邀请待确认' : '') + '</div>' +
          '</div>' + icon('chevRight', 'entry-arrow') +
        '</a>' +
      '</div>' +
    '</section>';

    // 审计日志（折叠）
    var logs = (S.data.audit || []).slice(0, 20);
    var auditCard = '<details class="card audit-card c-audit">' +
      '<summary>审计日志（最近 20 条）<span class="summary-note">只记谁、何时、对哪条记录、做了什么、是否成功；不记正文</span>' + icon('chevRight', 'ico-sm summary-chev') + '</summary>' +
      '<div class="audit-list">' + (logs.length ? logs.map(auditRowHTML).join('') : '<div class="empty-mini">暂无日志</div>') + '</div>' +
    '</details>';

    // 顺序（DOM 与视觉一致）：待您拍板 → 私聊未读 → 群汇报待阅 → 项目卡点 → 工位状态 → 本周交付 → 想法墙 → 入口 → 审计
    var homeLiveBanner = (!hm.liveAvailable) ? '<div class="live-banner" role="status">' + icon('alert', 'ico-sm') + '<span>真实工作状态未接入，当前显示为未确认' + (hm.liveWarning ? '（' + esc(hm.liveWarning) + '）' : '') + '</span></div>' : '';
    return '<div class="home-page">' + hero + homeLiveBanner +
      '<div class="home-wrap">' +
        '<div class="home-col home-col-main">' + cardPending + desks + ideasCard + '</div>' +
        '<div class="home-col home-col-side">' + cardPm + cardReports + risksCard + deliverCard + entryCard + '</div>' +
        auditCard +
      '</div>' + '</div>';
  }

  function auditRowHTML(l) {
    var label = auditLabel(l.action);
    var tgt = l.target_id ? ' · ' + l.target_type + ':' + l.target_id : '';
    return '<div class="audit-row"><span class="audit-main">' + esc(fmtFull(l.ts)) + ' · ' + esc(userName(l.actor)) + ' · ' + esc(label) + esc(tgt) + '</span>' +
      '<span class="audit-res ' + (l.success ? 'ok' : 'fail') + '">' + (l.success ? '成功' : '拒绝') + '</span></div>';
  }

  // ---------- 消息气泡（私聊 / 群聊通用） ----------
  function messagesHTML(msgs, opts) {
    // opts: { viewer: 'boss'|'emp', peerUser (私聊对方), isGroup, meId }
    var out = '';
    var lastDay = null;
    msgs.forEach(function (m) {
      var d = parseIso(m.created_at);
      var dayKey = d ? d.toDateString() : '';
      if (dayKey && dayKey !== lastDay) { out += '<div class="day-sep">' + esc(fmtDayLabel(m.created_at)) + '</div>'; lastDay = dayKey; }
      if (opts.isGroup && m.kind === 'system') { out += '<div class="sys-msg">' + esc(localizeBossText(m.content)) + '</div>'; return; }
      var mine;
      if (opts.isGroup) mine = (m.sender_id === (S.isBoss ? 'boss' : S.role));
      else mine = (opts.viewer === 'boss') ? !!m.from_boss : !m.from_boss;
      var sender;
      if (opts.isGroup) {
        sender = { id: m.sender_id, name: m.sender_name, color: m.sender_color };
      } else {
        sender = mine ? (opts.viewer === 'boss' ? BOSS_USER : S.me) : (opts.peerUser || (opts.viewer === 'boss' ? S.me : BOSS_USER));
      }
      var readFlag = '';
      if (mine) {
        var isRead;
        if (opts.isGroup) { isRead = null; }
        else if (opts.viewer === 'boss') { isRead = !!m.read_by_emp; }
        else { isRead = !!m.read_by_boss; }
        if (isRead !== null) {
          readFlag = '<span class="read-flag' + (isRead ? ' read' : '') + '">' + esc(isRead ? ('已读 · ' + (d ? fmtHM(d) : '')) : '已送达 · 对方未读') + '</span>';
        }
      }
      var nameLine;
      if (mine) {
        var myLabel;
        if (opts.isGroup) myLabel = (m.sender_id === 'boss') ? bossLabel() : ((S.me && S.me.name) || m.sender_name || '我');
        else myLabel = (opts.viewer === 'boss') ? bossLabel() : ((S.me && S.me.name) || '我');
        nameLine = '<span class="msg-name">' + esc(myLabel) + '</span>';
      } else {
        nameLine = '<span class="msg-name">' + esc(opts.isGroup ? (m.sender_id === 'boss' ? bossLabel() : (m.sender_name || '')) : (opts.peerUser ? opts.peerUser.name : bossLabel())) + '</span>';
      }
      var reportFlag = '';
      var reportBtn = '';
      if (opts.isGroup) {
        if (m.reported) reportFlag = '<span class="report-flag">' + icon('flag', 'ico-sm') + '已汇报</span>';
        else if (opts.canReport && m.kind !== 'system') reportBtn = '<button class="msg-act" data-act="report-msg" data-gid="' + esc(opts.gid || '') + '" data-mid="' + esc(m.id) + '" title="把这条发言标为汇报发给' + esc(bossLabel()) + '；同一内容不重复推送">' + icon('flag', 'ico-sm') + '汇报</button>';
      }
      out += '<div class="msg ' + (mine ? 'mine' : 'them') + '">' +
        avatar(sender, 'sm') +
        '<div class="msg-col">' +
          '<div class="msg-meta">' + nameLine + '<span>' + esc(d ? fmtHM(d) : '') + '</span>' + reportFlag + reportBtn + '</div>' +
          '<div class="bubble">' + esc(m.content) + '</div>' +
          (readFlag ? '<div class="msg-foot">' + readFlag + '</div>' : '') +
        '</div>' +
      '</div>';
    });
    return out;
  }

  // ---------- 老板私聊收件箱 ----------
  function renderBossInbox() {
    var threads = S.data.threads || [];
    var unread = S.nav.pm_unread || 0;
    var reportsUnread = S.nav.reports_unread || 0;
    var filtered = S.inboxFilter === 'unread' ? threads.filter(function (t) { return t.unread > 0; }) : threads;
    var selEmp = S.data.threadEmp;
    var showThread = S.route.page === 'boss-pm';

    var head = '<div class="page-head">' +
      '<div><h1 class="page-title">收件箱</h1>' +
      '<p class="page-sub">员工发给您的私聊，以及员工之间的私聊；私聊记录对参与双方、' + esc(bossLabel()) + '和治理员可见，查看留痕。</p></div>' +
    '</div>' + inboxTabsHTML('pm');

    var side = '<aside class="chat-side">' +
      '<div class="side-head">' +
        '<div class="side-title">私聊 · 按员工分栏 <span class="count-pill">' + threads.length + ' 位</span></div>' +
        '<div class="filter-row">' +
          '<button class="filter-chip' + (S.inboxFilter === 'all' ? ' active' : '') + '" data-act="inbox-filter" data-f="all">全部 ' + threads.length + '</button>' +
          '<button class="filter-chip accent' + (S.inboxFilter === 'unread' ? ' active accent' : '') + '" data-act="inbox-filter" data-f="unread">未读 ' + threads.filter(function (t) { return t.unread > 0; }).length + '</button>' +
        '</div>' +
      '</div>' +
      '<div class="side-list">' + (filtered.length ? filtered.map(function (t) {
        var isActive = selEmp === t.emp.id;
        return '<a class="lane' + (isActive ? ' active' : '') + (t.unread ? ' unread' : '') + '" href="#/boss/inbox/pm/' + encodeURIComponent(t.emp.id) + '"' + (isActive ? ' aria-current="true"' : '') + '>' +
          avatar(t.emp, 'lg') +
          '<div class="lane-main">' +
            '<div class="lane-name">' + esc(t.emp.name) + ' <span class="lane-role">' + esc(t.emp.role) + '</span></div>' +
            '<div class="lane-preview">' + (t.has_messages ? (t.last_from_boss ? '你：' : '') + esc(t.last_text) : '暂无消息') + '</div>' +
          '</div>' +
          '<div class="lane-side">' + (t.unread ? '<span class="unread-badge" aria-label="未读 ' + t.unread + ' 条">' + t.unread + '</span>' : '') +
            '<span class="lane-time">' + (t.last_at ? esc(fmtListTime(t.last_at)) : '') + '</span></div>' +
        '</a>';
      }).join('') : (threads.length
        ? '<div class="empty"><span class="empty-mark">' + icon('checkCircle') + '</span><div class="empty-title">暂无未读私聊</div><p class="empty-text">切到「全部」可以查看与每位伙伴的对话。</p></div>'
        : '<div class="empty"><span class="empty-mark">' + icon('chat') + '</span><div class="empty-title">暂无新的私聊</div><p class="empty-text">伙伴发来的私聊会显示在这里。</p></div>')) + '</div>' +
    '</aside>';

    var thread;
    if (S.data.threadError) {
      thread = '<section class="thread"><div class="thread-head"><a class="back-btn" href="#/boss/inbox" aria-label="返回私聊列表">' + icon('arrowLeft') + '</a><div class="thread-head-main"><div class="thread-titles"><div class="thread-title">无法打开这段会话</div></div></div></div>' +
        '<div class="empty" style="flex:1"><span class="empty-mark">' + icon('lock') + '</span><div class="empty-title">' + esc(S.data.threadError) + '</div><p class="empty-text">私聊记录对参与双方、' + esc(bossLabel()) + '和治理员可见；如果是直链访问，请从收件箱左侧选择。</p><a class="btn btn-soft btn-sm" href="#/boss/inbox">返回收件箱</a></div></section>';
    } else if (S.data.thread && selEmp) {
      var tr = S.data.thread, emp = tr.emp;
      var draftKey = 'pm:b:' + emp.id;
      var msgs = tr.messages || [];
      thread = '<section class="thread">' +
        '<div class="thread-head">' +
          '<a class="back-btn" href="#/boss/inbox" aria-label="返回私聊列表">' + icon('arrowLeft') + '</a>' +
          '<div class="thread-head-main">' + avatar(emp, 'lg') +
            '<div class="thread-titles">' +
              '<div class="thread-title">' + esc(emp.name) + ' <span class="tag line">' + esc(emp.role) + '</span></div>' +
              '<div class="thread-sub">' + esc(emp.dept) + ' · 员工 → ' + esc(bossLabel()) + '的私聊</div>' +
            '</div>' +
          '</div>' +
          '<span class="privacy-pill">' + icon('lock') + '查看留痕</span>' +
        '</div>' +
        '<div class="thread-body" data-scroll-key="thread">' +
          (msgs.length ? messagesHTML(msgs, { viewer: 'boss', peerUser: emp, isGroup: false }) :
            emptyBlock('chat', '还没有消息', '给 ' + emp.name + ' 发第一条消息吧。')) +
        '</div>' +
        '<div class="composer">' +
          '<div class="composer-box">' +
            '<textarea data-draft="' + esc(draftKey) + '" data-focus-key="ta:' + esc(draftKey) + '" data-enter-send rows="1" maxlength="1000" placeholder="回复 ' + esc(emp.name) + '…" aria-label="输入私聊内容">' + esc(S.drafts[draftKey] || '') + '</textarea>' +
            '<button class="send-btn" data-act="send-pm-boss" data-emp="' + esc(emp.id) + '" data-draft="' + esc(draftKey) + '" aria-label="发送" title="发送">' + icon('send') + '</button>' +
          '</div>' +
          '<div class="composer-hint"><span>Enter 发送，Shift + Enter 换行</span><span>私聊记录对参与双方、' + esc(bossLabel()) + '和治理员可见；查看留痕</span></div>' +
        '</div>' +
      '</section>';
    } else {
      thread = '<section class="thread"><div class="empty" style="flex:1"><span class="empty-mark">' + icon('inbox') + '</span><div class="empty-title">选一位伙伴查看私聊</div><p class="empty-text">左侧按员工分栏；未读的会话排在前面。</p></div></section>';
    }

    return head + '<div class="chat-shell' + (showThread ? ' show-thread' : '') + '">' + side + thread + '</div>';
  }

  // ---------- 老板群汇报 ----------
  function renderBossReports() {
    var reports = S.data.reports || [];
    var unread = S.nav.reports_unread || 0;
    var pmUnread = S.nav.pm_unread || 0;
    var filtered = S.reportsFilter === 'unread' ? reports.filter(function (r) { return !r.read_at; }) : reports;

    var head = '<div class="page-head">' +
      '<div><h1 class="page-title">收件箱</h1>' +
      '<p class="page-sub">群成员在项目群里发出的汇报卡，写明来源群与发起人；' + esc(bossLabel()) + '不入群也能看到。</p></div>' +
    '</div>' + inboxTabsHTML('reports');

    var cards = filtered.map(function (r) {
      var isUnread = !r.read_at;
      var isMsgReport = r.kind === 'msg_report';
      var sender = r.sender || { id: '', name: '伙伴', role: '' };
      var body;
      if (isMsgReport) {
        body = '<div class="report-block"><span class="rb-label conclusion">汇报内容</span><p class="report-text">' + esc(r.conclusion) + '</p></div>' +
          (r.source_author ? '<div class="report-role" style="margin-top:2px">由 ' + esc(sender.name) + ' 把群里 ' + esc(r.source_author.name) + ' 的发言标为汇报</div>' : '');
      } else {
        body = '<div class="report-block"><span class="rb-label conclusion">结论</span><p class="report-text">' + esc(r.conclusion) + '</p></div>' +
          (r.decision ? '<div class="report-block"><span class="rb-label decision">待' + esc(bossLabel()) + '决定</span><p class="report-text">' + esc(r.decision) + '</p></div>' : '') +
          (r.next_step ? '<div class="report-block"><span class="rb-label next">下一步</span><p class="report-text">' + esc(r.next_step) + '</p></div>' : '');
      }
      return '<article class="report-card' + (isUnread ? ' unread' : '') + '">' +
        '<header class="report-head">' +
          '<div class="report-who">' + avatar(sender, 'md') +
            '<div><div><span class="report-name">' + esc(sender.name) + '</span> <span class="report-role">' + esc(sender.role) + '</span></div>' +
            '<div class="report-role">' + esc(fmtFull(r.created_at)) + '</div></div>' +
          '</div>' +
          '<div class="report-head-right">' +
            '<span class="report-source">' + icon('users', 'ico-sm') + '来自群聊「' + esc(r.group_name || '群聊') + '」' + (r.group_status === 'archived' ? ' · 已解散' : '') + '</span>' +
            (isMsgReport ? '<span class="tag brand">群内消息汇报</span>' : '') +
            (isUnread ? '<span class="tag accent">未读</span>' : '') +
          '</div>' +
        '</header>' +
        '<div class="report-body">' + body + '</div>' +
        '<footer class="report-foot">' +
          (isUnread
            ? '<button class="btn btn-sm btn-primary" data-act="report-read" data-id="' + esc(r.id) + '">' + icon('check', 'ico-sm') + '标为已阅</button>'
            : '<span class="report-read-state">' + icon('checkCircle', 'ico-sm') + '已阅 · ' + esc(fmtListTime(r.read_at)) + '</span>') +
          (sender.id ? '<a class="btn btn-sm btn-soft" href="#/boss/inbox/pm/' + encodeURIComponent(sender.id) + '">' + icon('reply', 'ico-sm') + '私聊回复 ' + esc(sender.name) + '</a>' : '') +
          (r.group_status === 'disabled' ? '<span class="tag warn">来源群已停用</span>' : '') +
        '</footer>' +
      '</article>';
    }).join('');

    var pane = '<div class="chat-shell single"><div class="reports-pane">' +
      '<div class="reports-head">' +
        '<div class="filter-row" style="margin-top:0">' +
          '<button class="filter-chip' + (S.reportsFilter === 'all' ? ' active' : '') + '" data-act="report-filter" data-f="all">全部 ' + reports.length + '</button>' +
          '<button class="filter-chip accent' + (S.reportsFilter === 'unread' ? ' active accent' : '') + '" data-act="report-filter" data-f="unread">待阅 ' + reports.filter(function (r) { return !r.read_at; }).length + '</button>' +
        '</div>' +
        '<span class="card-note" style="margin-left:auto">汇报卡来自群聊；群聊记录对群成员、' + esc(bossLabel()) + '和群治理员可见</span>' +
      '</div>' +
      '<div class="reports-list">' + (cards || emptyBlock('flag', S.reportsFilter === 'unread' ? '暂无待阅的群汇报' : '暂无群汇报', '群成员在项目群里点「汇报给' + bossLabel() + '」发出的汇报卡，会出现在这里。')) + '</div>' +
    '</div></div>';

    return head + pane;
  }

  // ---------- 老板群聊 ----------
  function renderBossGroups() {
    var groups = S.data.myGroups || [];
    var invites = S.data.invites || [];
    var detail = S.data.detail;
    var showThread = !!(S.gid && (detail || S.data.detailError));
    var reportTotal = (S.data.reportStats && typeof S.data.reportStats.total === 'number') ? S.data.reportStats.total : 0;

    var head = '<div class="page-head">' +
      '<div><h1 class="page-title">群聊</h1></div>' +
      '<div class="page-actions"><a class="btn btn-soft" href="#/boss/inbox/reports">' + icon('flag') + '群汇报 ' + (S.nav.reports_unread ? '<span class="unread-badge">' + S.nav.reports_unread + '</span>' : '') + '</a>' +
        '<button class="btn btn-primary" data-act="create-group-open">' + icon('plus') + '创建群聊</button></div>' +
    '</div>';

    var side = '<aside class="chat-side">' +
      '<div class="side-head">' +
        '<div class="side-title">平台群聊 <span class="count-pill">' + groups.length + '</span></div>' +
      '</div>' +
      '<div class="side-list">' +
        (invites.length ? '<div class="invite-box"><div class="invite-title">' + icon('mail', 'ico-sm') + '群聊邀请 <span class="unread-badge">' + invites.length + '</span></div>' + invites.map(function (inv) {
          return '<div class="invite-card">' +
            '<div class="invite-name">' + esc(inv.name) + ' <span class="chip-xs ' + (inv.purpose === '汇报' ? 'accent' : 'brand') + '">' + esc(inv.purpose) + '</span></div>' +
            '<div class="invite-meta">' + esc(inv.owner ? displayNameOf(inv.owner) : '') + '（群主）邀请您加入 · ' + inv.member_count + ' 位成员</div>' +
            '<div class="invite-meta">成员：' + esc((inv.member_names || []).slice(0, 6).join('、')) + ((inv.member_names || []).length > 6 ? '…' : '') + '</div>' +
            '<div class="invite-actions">' +
              '<button class="btn btn-sm btn-primary" data-act="group-respond" data-gid="' + esc(inv.id) + '" data-accept="1">接受邀请</button>' +
              '<button class="btn btn-sm" data-act="group-respond" data-gid="' + esc(inv.id) + '" data-accept="0">婉拒</button>' +
            '</div>' +
          '</div>';
        }).join('') + '</div>' : '') +
        groups.map(function (g) {
          return '<a class="lane' + (g.id === S.gid ? ' active' : '') + (g.unread ? ' unread' : '') + '" href="#/boss/groups/' + encodeURIComponent(g.id) + '">' +
            '<span class="gseal' + (g.purpose === '汇报' ? ' accent' : '') + '">' + esc(g.name.slice(0, 1)) + '</span>' +
            '<div class="lane-main">' +
              '<div class="lane-name">' + esc(g.name) + ' <span class="chip-xs ' + (g.purpose === '汇报' ? 'accent' : 'brand') + '">' + esc(g.purpose) + '</span>' +
                (g.is_owner ? ' <span class="chip-xs brand">群主</span>' : (g.is_member ? ' <span class="chip-xs brand">成员</span>' : ' <span class="chip-xs gray">只读</span>')) + '</div>' +
              '<div class="lane-preview">' + (g.last_kind === 'system' ? '系统消息：' : '') + esc(g.last_kind === 'system' ? localizeBossText(g.last_text || '还没有消息') : (g.last_text || '还没有消息')) + '</div>' +
            '</div>' +
            '<div class="lane-side">' + (g.unread ? '<span class="unread-badge">' + g.unread + '</span>' : '') + '<span class="lane-time">' + (g.last_at ? esc(fmtListTime(g.last_at)) : '') + '</span></div>' +
          '</a>';
        }).join('') +
        (!groups.length && !invites.length ? '<div class="empty" style="padding:26px 10px"><span class="empty-mark">' + icon('users') + '</span><div class="empty-title">还没有平台工作群</div><p class="empty-text">点右上角「创建群聊」，填写群名、用途并勾选成员，即可建立第一个项目群。</p></div>' : '') +
      '</div>' +
    '</aside>';

    var thread;
    if (S.data.detailError) {
      thread = '<section class="thread"><div class="thread-head"><a class="back-btn" href="#/boss/groups" aria-label="返回群聊列表">' + icon('arrowLeft') + '</a><div class="thread-head-main"><div class="thread-titles"><div class="thread-title">无法打开这个群聊</div></div></div></div>' +
        '<div class="empty" style="flex:1"><span class="empty-mark">' + icon('lock') + '</span><div class="empty-title">' + esc(S.data.detailError) + '</div><p class="empty-text">群聊记录对群成员、' + esc(bossLabel()) + '和群治理员可见。如果您还未被群主邀请入群，请先在左侧确认。</p><a class="btn btn-soft btn-sm" href="#/boss/groups">返回群聊</a></div></section>';
    } else if (detail) {
      thread = groupThreadHTML(detail, 'boss');
    } else {
      thread = '<section class="thread"><div class="empty" style="flex:1"><span class="empty-mark">' + icon('chat') + '</span><div class="empty-title">还没有平台工作群</div><p class="empty-text">点右上角「创建群聊」建第一个群；未加入的群只读查看，群里的汇报卡会送到「收件箱 · 群汇报」。</p>' +
        (reportTotal > 0 ? '<a class="btn btn-soft btn-sm" href="#/boss/inbox/reports">去看群汇报（' + reportTotal + '）</a>' : '') + '</div></section>';
    }

    return head + '<div class="chat-shell' + (showThread ? ' show-thread' : '') + '">' + side + thread + '</div>';
  }

  // ---------- 群聊会话（员工 / 老板共用） ----------
  function groupThreadHTML(detail, viewRole) {
    var g = detail.group, members = detail.members || [], msgs = detail.messages || [];
    var isEmp = viewRole === 'emp';
    var isOwner = detail.me_role === 'owner';
    var canSend = !!detail.can_send;
    var canReport = !!detail.can_report;
    var readonly = !!detail.readonly;
    var disabled = g.status === 'disabled';
    var backHref = isEmp ? '#/emp/groups' : '#/boss/groups';
    var draftKey = 'grp:' + S.role + ':' + g.id;
    var memberNames = members.map(function (m) { return displayNameOf(m) + (m.member_role === 'owner' ? '（群主）' : ''); }).join('、');
    var DISCLOSE = '本群为工作群，群聊记录对群成员、' + esc(bossLabel()) + '和群治理员可见。';

    var actions = '';
    if (!disabled) {
      if (isEmp) {
        actions += '<button class="btn btn-sm btn-soft" data-act="report-open" data-gid="' + esc(g.id) + '" data-name="' + esc(g.name) + '">' + icon('flag', 'ico-sm') + '汇报给' + esc(bossLabel()) + '</button>';
        if (isOwner) actions += '<button class="btn btn-sm" data-act="invite-open" data-gid="' + esc(g.id) + '">' + icon('plus', 'ico-sm') + '邀请成员</button>';
      }
      if (isOwner || isEmp) {
        var items = [];
        if (isOwner) {
          items.push('<button class="menu-item" data-act="rename-open" data-gid="' + esc(g.id) + '" data-name="' + esc(g.name) + '">' + (isEmp ? '修改群名' : '改群名') + '</button>');
          if (!isEmp) items.push('<button class="menu-item" data-act="invite-open" data-gid="' + esc(g.id) + '" data-name="' + esc(g.name) + '">' + icon('plus', 'ico-sm') + '邀请成员</button>');
          items.push('<button class="menu-item" data-act="remove-open" data-gid="' + esc(g.id) + '" data-name="' + esc(g.name) + '">移除成员</button>');
          if (isEmp) items.push('<button class="menu-item" data-act="invite-boss-open" data-gid="' + esc(g.id) + '" data-name="' + esc(g.name) + '">邀请' + esc(bossLabel()) + '加入</button>');
          items.push('<button class="menu-item danger" data-act="dissolve-open" data-gid="' + esc(g.id) + '" data-name="' + esc(g.name) + '">解散群聊</button>');
        } else {
          items.push('<button class="menu-item danger" data-act="leave-open" data-gid="' + esc(g.id) + '" data-name="' + esc(g.name) + '">退出群聊</button>');
        }
        actions += '<details class="menu"><summary class="btn btn-sm btn-ghost">' + icon('gear', 'ico-sm') + (isEmp ? '群管理 ' : '管理 ') + icon('chevRight', 'ico-sm') + '</summary><div class="menu-pop">' + items.join('') + '</div></details>';
      }
    }

    var notice = '';
    if (disabled) {
      notice = '<div class="notice-bar warn">' + icon('alert') + '<span>该群聊已被治理员停用，暂不能发言，也不能发送汇报卡。' + (g.disabled_note ? '备注：' + esc(g.disabled_note) : '') + '</span></div>';
    } else if (isEmp) {
      notice = '<div class="notice-bar">' + icon('lock') + '<span>' + DISCLOSE + '重要结论、需要' + esc(bossLabel()) + '决定的事，可用「汇报给' + esc(bossLabel()) + '」发成汇报卡，也可点群消息旁的「汇报」标记。</span></div>';
    } else if (readonly) {
      notice = '<div class="notice-bar">' + icon('lock') + '<span>' + DISCLOSE + '您尚未加入本群，当前为只读查看；群主邀请后可在左侧接受邀请，成为成员并发言。</span></div>';
    }

    var composer = '';
    if (canSend) {
      composer = '<div class="composer">' +
        '<div class="composer-box">' +
          '<textarea data-draft="' + esc(draftKey) + '" data-focus-key="ta:' + esc(draftKey) + '" data-enter-send rows="1" maxlength="1000" placeholder="在「' + esc(g.name) + '」里说点什么…" aria-label="输入群消息">' + esc(S.drafts[draftKey] || '') + '</textarea>' +
          '<button class="send-btn" data-act="send-group" data-gid="' + esc(g.id) + '" data-draft="' + esc(draftKey) + '" aria-label="发送" title="发送">' + icon('send') + '</button>' +
        '</div>' +
        '<div class="composer-hint"><span>Enter 发送 · Shift+Enter 换行</span></div>' +
      '</div>';
    }

    return '<section class="thread">' +
      '<div class="thread-head">' +
        '<a class="back-btn" href="' + backHref + '" aria-label="返回群聊列表">' + icon('arrowLeft') + '</a>' +
        '<div class="thread-head-main">' +
          '<span class="gseal lg' + (g.purpose === '汇报' ? ' accent' : '') + '">' + esc(g.name.slice(0, 1)) + '</span>' +
          '<div class="thread-titles">' +
            '<div class="thread-title">' + esc(g.name) +
              ' <span class="chip-xs ' + (g.purpose === '汇报' ? 'accent' : 'brand') + '">用途 · ' + esc(g.purpose) + '</span>' +
              (disabled ? ' <span class="status-badge disabled">已停用</span>' : '') +
              (isOwner ? ' <span class="chip-xs gray">' + (isEmp ? '我是群主' : '群主') + '</span>' : '') +
              (!isEmp && readonly ? ' <span class="chip-xs accent">只读 · 未入群</span>' : '') +
              (!isEmp && !readonly ? ' <span class="chip-xs brand">已入群 · 可发言</span>' : '') +
            '</div>' +
            '<div class="thread-sub">群主 ' + esc(displayOwnerName(g)) + ' · 成员 ' + members.length + ' 人 · 创建于 ' + esc(fmtListTime(g.created_at)) + '</div>' +
          '</div>' +
        '</div>' +
        (actions ? '<div class="thread-actions">' + actions + '</div>' : '') +
      '</div>' +
      '<div class="members-row">' +
        '<span class="member-stack">' + members.slice(0, 5).map(function (m) { return avatar(m, 'xs'); }).join('') + '</span>' +
        '<span class="members-text">' + esc(memberNames) + '</span>' +
      '</div>' +
      notice +
      '<div class="thread-body" data-scroll-key="thread">' +
        (msgs.length ? messagesHTML(msgs, { viewer: isEmp ? 'emp' : 'boss', isGroup: true, canReport: isEmp && canReport && !disabled, gid: g.id }) :
          emptyBlock('chat', '群里还没有消息', '发第一条消息，和大家讨论起来吧。')) +
      '</div>' +
      composer +
    '</section>';
  }

  // ---------- 员工：我的群组 ----------
  function renderEmpGroups() {
    var groups = S.data.myGroups || [];
    var detail = S.data.detail;
    var showThread = !!(S.gid && (detail || S.data.detailError));

    var head = '<div class="page-head">' +
      '<div><h1 class="page-title">我的群组</h1></div>' +
      '<div class="page-actions">' +
        '<button class="btn btn-soft" data-act="report-open">' + icon('flag') + '汇报给' + esc(bossLabel()) + '</button>' +
        '<button class="btn btn-primary" data-act="create-group-open">' + icon('plus') + '创建项目群</button>' +
      '</div>' +
    '</div>';

    var side = '<aside class="chat-side">' +
      '<div class="side-head">' +
        '<div class="side-title">我的群聊 <span class="count-pill">' + groups.length + '</span></div>' +
      '</div>' +
      '<div class="side-list">' + (groups.length ? groups.map(function (g) {
        return '<a class="lane' + (g.id === S.gid ? ' active' : '') + (g.unread ? ' unread' : '') + '" href="#/emp/groups/' + encodeURIComponent(g.id) + '">' +
          '<span class="gseal' + (g.purpose === '汇报' ? ' accent' : '') + '">' + esc(g.name.slice(0, 1)) + '</span>' +
          '<div class="lane-main">' +
            '<div class="lane-name">' + esc(g.name) +
              ' <span class="chip-xs ' + (g.purpose === '汇报' ? 'accent' : 'brand') + '">' + esc(g.purpose) + '</span>' +
              (g.is_owner ? ' <span class="chip-xs gray">群主</span>' : '') +
              (g.status === 'disabled' ? ' <span class="chip-xs accent">已停用</span>' : '') +
            '</div>' +
            '<div class="lane-preview">' + (g.last_kind === 'system' ? '系统消息：' : '') + esc(g.last_kind === 'system' ? localizeBossText(g.last_text || '还没有消息') : (g.last_text || '还没有消息')) + '</div>' +
          '</div>' +
          '<div class="lane-side">' + (g.unread ? '<span class="unread-badge">' + g.unread + '</span>' : '') + '<span class="lane-time">' + (g.last_at ? esc(fmtListTime(g.last_at)) : '') + '</span></div>' +
        '</a>';
      }).join('') : '<div class="empty" style="padding:26px 12px"><span class="empty-mark">' + icon('users') + '</span><div class="empty-title">还没有加入任何项目群</div><p class="empty-text">点右上角「创建项目群」，填写群名、用途并邀请同事。</p></div>') + '</div>' +
    '</aside>';

    var thread;
    if (S.data.detailError) {
      thread = '<section class="thread"><div class="thread-head"><a class="back-btn" href="#/emp/groups" aria-label="返回群聊列表">' + icon('arrowLeft') + '</a><div class="thread-head-main"><div class="thread-titles"><div class="thread-title">无法打开这个群聊</div></div></div></div>' +
        '<div class="empty" style="flex:1"><span class="empty-mark">' + icon('lock') + '</span><div class="empty-title">' + esc(S.data.detailError) + '</div><p class="empty-text">群聊记录对群成员、' + esc(bossLabel()) + '和群治理员可见；已解散的群聊不再显示。</p><a class="btn btn-soft btn-sm" href="#/emp/groups">返回我的群组</a></div></section>';
    } else if (detail) {
      thread = groupThreadHTML(detail, 'emp');
    } else {
      thread = '<section class="thread"><div class="empty" style="flex:1"><span class="empty-mark">' + icon('chat') + '</span><div class="empty-title">选一个群聊，或点右上角创建一个项目群</div><p class="empty-text">本群为工作群，群聊记录对群成员、' + esc(bossLabel()) + '和群治理员可见；重要结论可用「汇报给' + esc(bossLabel()) + '」发成汇报卡。</p></div></section>';
    }

    return head + '<div class="chat-shell' + (showThread ? ' show-thread' : '') + '">' + side + thread + '</div>';
  }

  // ---------- 员工：我的工位 ----------
  function renderEmpDesk() {
    var d = S.data.officeEmp;
    var me = d.me;
    var st = d.status || { label: '未确认', cls: 'unknown', src: '暂无真实工作数据', at: '—', value: '' };
    var manual = manualNoteValue(d.manual_status);
    var meKey = 'daily:' + me.id + ':';
    var ideaKey = 'idea:' + me.id + ':new';
    var clsMap = { '工作中': 'working', '休息': 'rest', '离开': 'leave' };
    // R-324-B BX-04：状态行只显示 Cindy 实时状态（工作中 · Cindy 当前任务 · x 分钟前 / 空闲 · Cindy 当前无运行任务）
    var liveMeta = '';
    if (st.label === '工作中') liveMeta = (st.src || 'Cindy 当前任务') + (st.at && st.at !== '—' ? ' · ' + fmtRel(st.at) : '');
    else if (st.label === '空闲') liveMeta = st.src || 'Cindy 当前无运行任务';
    else liveMeta = (d.live_available === false ? '真实工作状态未接入' : (st.src || '暂无真实工作数据'));

    var hero = '<section class="hero">' +
      '<div>' +
        '<span class="eyebrow">' + esc(fmtToday()) + '</span>' +
        '<h1>' + esc(greeting()) + '，' + esc(me.name) + '。</h1>' +
        '<p class="hero-sub">' + esc(me.role) + ' · ' + esc(me.dept) + ' · 工位 OPC-' + esc(me.id.toUpperCase()) + '</p>' +
      '</div>' +
    '</section>';

    // R-324-B BX-04：选中态只看本人备注 manual_status，不看实时状态；没有备注时四个按钮都不高亮
    var statusBtns = ['工作中', '休息', '离开'].map(function (v) {
      var on = manual === v;
      return '<button class="st-btn' + (on ? ' on-' + clsMap[v] : '') + '" data-act="status-set" data-v="' + v + '" aria-pressed="' + (on ? 'true' : 'false') + '"><span class="dot ' + clsMap[v] + '"></span>' + v + '</button>';
    }).join('') +
      '<button class="st-btn" data-act="status-set" data-v="" aria-pressed="false">清除备注</button>';

    var deskCard = '<section class="card">' +
      '<div class="card-head"><h2 class="card-title">我的工位</h2><span class="tag line">' + icon('refresh', 'ico-sm') + '实时状态</span></div>' +
      '<div class="me-card-head">' + avatar(me, 'xl') +
        '<div><div class="me-name">' + esc(me.name) + '<span class="alias">' + esc(me.alias) + '</span></div>' +
        '<div class="me-role">' + esc(me.role) + ' · ' + esc(me.dept) + '</div></div>' +
      '</div>' +
      '<div class="me-status-line">' + statusPill(st) + '<span class="me-meta">' + esc(liveMeta) + '</span></div>' +
      (manual ? '<div class="me-note-line">我的备注：' + esc(manual) + '（仅备注，不改变实时状态）</div>' : '') +
      '<div class="manual-zone" role="group" aria-label="本人备注">' +
        '<div class="manual-zone-label">本人备注</div>' +
        '<p class="manual-zone-hint">只作备注，不改变上面的实时状态，也不用于考勤或绩效。</p>' +
        '<div class="status-switch">' + statusBtns + '</div>' +
      '</div>' +
    '</section>';

    var taskText = (d.task || '').trim();
    var taskCard = '<section class="card">' +
      '<div class="card-head"><h2 class="card-title">今日任务</h2></div>' +
      (taskText ? '<p class="task-text">' + esc(taskText) + '</p>' : '<div class="empty-mini">' + icon('checkCircle') + '<span>暂无任务</span></div>') +
    '</section>';

    var dl = d.daily || { state: 'none', updated_at: '' };
    var dailySrc = dl.source ? (' · 来源：' + dl.source) : '';
    var dailyState = dl.state === 'submitted' ? ('已本人确认并提交 · ' + fmtListTime(dl.updated_at) + dailySrc) : (dl.state === 'draft' ? ('草稿已保存 · ' + fmtListTime(dl.updated_at) + dailySrc) : '尚未填写');
    // R-324-B BX-03：日报已提交后只读展示（不渲染输入框/按钮，空字段显示「未填写」，不提供二次编辑入口）
    var dailyBody;
    if (dl.state === 'submitted') {
      var roText = function (v) {
        var s = String(v == null ? '' : v).trim();
        return s ? '<div class="daily-ro-text">' + esc(s) + '</div>' : '<div class="daily-ro-text is-empty">未填写</div>';
      };
      dailyBody = '<div class="daily-ro">' +
        '<div class="field"><div class="daily-ro-label">完成了什么</div>' + roText(dl.done) + '</div>' +
        '<div class="field"><div class="daily-ro-label">卡在哪</div>' + roText(dl.block) + '</div>' +
        '<div class="field"><div class="daily-ro-label">下一步</div>' + roText(dl.next) + '</div>' +
        '<p class="daily-lock-hint" role="note">' + icon('lock', 'ico-sm') + '<span>今日日报已提交，不能再修改。</span></p>' +
      '</div>';
    } else {
      dailyBody = '<div class="field"><label for="dailyDone">完成了什么</label><textarea id="dailyDone" class="textarea" data-draft="' + esc(meKey + 'done') + '" data-focus-key="daily-done" placeholder="今天完成了什么…">' + esc(S.drafts[meKey + 'done'] || '') + '</textarea></div>' +
        '<div class="field"><label for="dailyBlock">卡在哪 <span class="hint">没有可留空</span></label><textarea id="dailyBlock" class="textarea" data-draft="' + esc(meKey + 'block') + '" data-focus-key="daily-block" placeholder="卡点、需要协调的事">' + esc(S.drafts[meKey + 'block'] || '') + '</textarea></div>' +
        '<div class="field"><label for="dailyNext">下一步</label><textarea id="dailyNext" class="textarea" data-draft="' + esc(meKey + 'next') + '" data-focus-key="daily-next" placeholder="明天的计划">' + esc(S.drafts[meKey + 'next'] || '') + '</textarea></div>' +
        '<div class="row"><button class="btn" data-act="daily-draft">保存草稿</button><button class="btn btn-primary" data-act="daily-submit">本人确认并提交</button></div>';
    }
    var dailyCard = '<section class="card">' +
      '<div class="card-head"><h2 class="card-title">日报</h2><span class="card-note">' + esc(dailyState) + '</span></div>' +
      dailyBody +
    '</section>';

    var myIdeas = d.ideas || [];
    var ideaList = myIdeas.length ? myIdeas.map(function (x) {
      var tag = x.state === 'draft' ? '<span class="tag warn">草稿 · 仅自己可见</span>' : (x.visibility === 'wang' ? '<span class="tag brand">已提交 · 仅老板可见（默认）</span>' : '<span class="tag">已提交 · 仅自己可见</span>');
      var actions = '';
      if (x.state === 'draft') {
        actions = '<button class="btn btn-sm btn-primary" data-act="idea-submit-draft" data-id="' + esc(x.id) + '" data-vis="wang">提交（仅老板可见（默认））</button>' +
          '<button class="btn btn-sm" data-act="idea-submit-draft" data-id="' + esc(x.id) + '" data-vis="self">提交（仅自己可见）</button>' +
          '<button class="btn btn-sm btn-danger" data-act="idea-del" data-id="' + esc(x.id) + '">丢弃</button>';
      } else {
        actions = (x.visibility === 'wang'
          ? '<button class="btn btn-sm" data-act="idea-vis" data-id="' + esc(x.id) + '" data-vis="self">改为仅自己可见</button>'
          : '<button class="btn btn-sm" data-act="idea-vis" data-id="' + esc(x.id) + '" data-vis="wang">改为仅老板可见（默认）</button>') +
          '<button class="btn btn-sm btn-danger" data-act="idea-withdraw" data-id="' + esc(x.id) + '">撤回分享</button>';
      }
      return '<div class="my-idea"><div class="my-idea-meta">' + esc(fmtListTime(x.updated_at)) + ' ' + tag + '</div>' +
        '<div class="my-idea-text">' + esc(x.text) + '</div>' +
        '<div class="my-idea-actions">' + actions + '</div></div>';
    }).join('') : '<div class="empty-mini">' + icon('spark') + '<span>还没有想法——生活、工作、真实感受和情绪都可以写。</span></div>';

    var ideaCard = '<section class="card">' +
      '<div class="card-head"><h2 class="card-title">我的想法</h2><span class="card-note">生活、工作、真实感受和情绪都可以写；提交默认仅' + esc(bossLabel()) + '可见（默认）</span></div>' +
      '<div class="field"><label for="ideaInput" class="sr-only">写一条想法</label><textarea id="ideaInput" class="textarea" data-draft="' + esc(ideaKey) + '" data-focus-key="idea-input" placeholder="比如：今天路上看到的晚霞、最近的一点小情绪、在公司某件事里的真实感受……想写什么都可以">' + esc(S.drafts[ideaKey] || '') + '</textarea></div>' +
      '<div class="idea-form-row">' +
        '<button class="btn" data-act="idea-draft">保存草稿（仅自己可见）</button>' +
        '<select class="select" id="ideaVis" aria-label="提交后的可见范围">' +
          '<option value="wang"' + (S.ideaVis === 'wang' ? ' selected' : '') + '>提交后：仅老板可见（默认）</option>' +
          '<option value="self"' + (S.ideaVis === 'self' ? ' selected' : '') + '>提交后：仅自己可见</option>' +
        '</select>' +
        '<button class="btn btn-primary" data-act="idea-submit">提交</button>' +
      '</div>' +
      '<div>' + ideaList + '</div>' +
    '</section>';

    var bindings = d.mcp_bindings || [];
    var bindingRows = bindings.length ? bindings.map(function (b) {
      return '<div class="mcp-binding-row">' +
        '<div class="mcp-binding-main">' +
          '<div class="mcp-binding-title"><span class="status-badge active">已绑定</span>' + (b.label ? ' <span class="tag line">' + esc(b.label) + '</span>' : '') + '</div>' +
          '<div class="me-meta">绑定：' + esc(me.name) + ' · 工位 ' + esc('OPC-' + me.id.toUpperCase()) + ' · 绑定时间 ' + esc(fmtFull(b.bound_at)) + ' · 最近使用 ' + esc(b.last_used_at ? fmtFull(b.last_used_at) : '未使用') + '</div>' +
        '</div>' +
        '<button class="btn btn-sm btn-danger" data-act="mcp-revoke" data-id="' + esc(b.token_id) + '">断开绑定</button>' +
      '</div>';
    }).join('') : '<div class="empty-mini">' + icon('lock') + '<span>未绑定（已断开）：尚未绑定个人 MCP 令牌。</span></div>';
    var mcpCard = '<section class="card">' +
      '<div class="card-head"><h2 class="card-title">MCP 绑定状态</h2><span class="tag line">只显示绑定 / 断开</span></div>' +
      '<div class="mcp-binding-list">' + bindingRows + '</div>' +
    '</section>';

    return hero + '<div class="desk-cols">' +
      '<div class="emp-col">' + deskCard + mcpCard + taskCard + '</div>' +
      '<div class="emp-col">' + dailyCard + ideaCard + '</div>' +
    '</div>';
  }

  // ---------- 治理员：治理 ----------
  function renderGov() {
    var gv = S.data.gov, groups = gv.groups || [], stats = gv.stats || {};
    var statusLabel = { active: '正常使用', archived: '已归档', disabled: '已停用' };

    var head = '<div class="page-head">' +
      '<div><h1 class="page-title">治理 <span class="tag brand">治理员</span></h1>' +
      '<p class="page-sub">按《' + esc(companyLabel()) + '群聊管理办法》管理平台项目群。平台内项目群属工作群，群聊记录对群成员、' + esc(bossLabel()) + '和群治理员可见；这里可查看全部群目录与群聊记录（用于群管理与违规处理），查看与操作均留痕。</p></div>' +
      '<div class="page-actions"><a class="btn btn-ghost" href="#/emp">' + icon('arrowLeft') + '回到我的工位</a></div>' +
    '</div>' + govTabsHTML('groups');

    var hrNotice = '<div class="notice-bar gov-hr-notice" role="note">' + icon('shield') +
      '<div class="gov-hr-notice-body"><div class="gov-hr-notice-main">人事变动请到' + esc(bossLabel()) + '端「人事」页面办理</div>' +
      '<div class="gov-hr-notice-sub">这里只读查看群聊目录与治理审计；办理离职、新增员工、增加预留工位等人事变动，请到' + esc(bossLabel()) + '端「人事」页面办理。</div></div></div>';

    var statsRow = '<div class="stat-row">' +
      '<div class="stat-tile"><div class="stat-num">' + (stats.total || 0) + '</div><div class="stat-lbl">全部群聊</div></div>' +
      '<div class="stat-tile t-ok"><div class="stat-num">' + (stats.active || 0) + '</div><div class="stat-lbl">正常使用</div></div>' +
      '<div class="stat-tile t-arch"><div class="stat-num">' + (stats.archived || 0) + '</div><div class="stat-lbl">已归档（群主解散）</div></div>' +
      '<div class="stat-tile t-dis"><div class="stat-num">' + (stats.disabled || 0) + '</div><div class="stat-lbl">已停用（违规整改）</div></div>' +
    '</div>';

    var cards = groups.map(function (g) {
      var owner = g.owner || { name: '—', role: '' };
      var ownerDisp = (owner.id === 'boss' || owner.is_boss || g.owner_id === 'boss') ? bossLabel() : (owner.name || '—');
      var bossState = g.boss_invite_state === 'invited' ? '<span class="chip-xs gray">' + esc(bossLabel()) + '：已邀请待确认</span>'
        : (g.boss_invite_state === 'active' ? '<span class="chip-xs gray">' + esc(bossLabel()) + '：已在群内</span>' : '');
      return '<article class="gov-card ' + g.status + '">' +
        '<div class="gov-head">' +
          '<span class="gseal' + (g.purpose === '汇报' ? ' accent' : '') + '">' + esc((g.name || '群').slice(0, 1)) + '</span>' +
          '<div style="min-width:0;flex:1"><div class="gov-name">' + esc(g.name) + '</div>' +
          '<div class="gov-chips" style="margin-top:4px">' +
            '<span class="chip-xs ' + (g.purpose === '汇报' ? 'accent' : 'brand') + '">用途 · ' + esc(g.purpose) + '</span>' +
            '<span class="status-badge ' + g.status + '">' + (statusLabel[g.status] || g.status) + '</span>' + bossState +
          '</div></div>' +
        '</div>' +
        '<div class="gov-meta"><span class="lbl">群主：</span>' + esc(ownerDisp) + ' · ' + esc(owner.role) + '　<span class="lbl">成员：</span>' + g.member_count + ' 人　<span class="lbl">消息：</span>' + (g.message_count || 0) + ' 条</div>' +
        '<div class="gov-members">' + (g.members || []).map(function (m) {
          return '<span class="gov-member">' + avatar(m, 'xs') + esc(displayNameOf(m)) + (m.member_role === 'owner' ? '（群主）' : '') + '</span>';
        }).join('') + '</div>' +
        (g.status === 'disabled' && g.disabled_note ? '<div class="gov-meta"><span class="lbl">停用备注：</span>' + esc(g.disabled_note) + '</div>' : '') +
        '<div class="gov-foot">' +
          '<span class="gov-time">创建于 ' + esc(fmtFull(g.created_at)) +
            (g.archived_at ? ' · 归档于 ' + esc(fmtFull(g.archived_at)) : '') +
            (g.disabled_at ? ' · 停用于 ' + esc(fmtFull(g.disabled_at)) : '') + '</span>' +
          '<span class="spacer"></span>' +
          '<button class="btn btn-sm" data-act="gov-view-open" data-gid="' + esc(g.id) + '" data-name="' + esc(g.name) + '">' + icon('chat', 'ico-sm') + '查看群聊</button>' +
          (g.status === 'active' ? '<button class="btn btn-sm btn-danger" data-act="gov-disable-open" data-gid="' + esc(g.id) + '" data-name="' + esc(g.name) + '">' + icon('lock', 'ico-sm') + '停用群聊</button>' : '') +
          (g.status === 'disabled' ? '<button class="btn btn-sm btn-soft" data-act="gov-restore" data-gid="' + esc(g.id) + '">恢复使用</button>' : '') +
        '</div>' +
      '</article>';
    }).join('');

    var logs = (S.data.govAudit || []).slice(0, 40);
    var auditCard = '<section class="card" style="margin-top:16px">' +
      '<div class="card-head"><h2 class="card-title">治理审计记录</h2><span class="card-note">只记操作元数据（谁、何时、对象、动作、结果），不记消息正文</span></div>' +
      '<div class="audit-list" style="border-top:none;padding:0;max-height:340px">' + (logs.length ? logs.slice(0, 40).map(auditRowHTML).join('') : '<div class="empty-mini">暂无治理审计记录</div>') + '</div>' +
    '</section>';

    return head + hrNotice + statsRow +
      '<section class="card">' +
        '<div class="card-head"><h2 class="card-title">平台群目录 <span class="count-pill">' + groups.length + '</span></h2><span class="card-note">可查看群聊记录、停用违规群；查看与操作均留痕</span></div>' +
        '<div class="gov-grid">' + (cards || emptyBlock('users', '暂无群聊', '还没有员工创建项目群。')) + '</div>' +
      '</section>' + auditCard;
  }

  // ================= R-331 管理端「需求」页面（只读） =================
  var REQ_CATEGORY_ORDER = ['产品', '设计', '前端', '后端', '测试', '运维', '治理', '人事', '其他'];
  var REQ_STATUS_CHIPS = [
    { v: 'all', label: '全部' }, { v: '待开始', label: '待开始' }, { v: '进行中', label: '进行中' },
    { v: '待评审/测试/验收', label: '待评审/测试/验收' }, { v: '阻塞', label: '阻塞' },
    { v: '已完成', label: '已完成' }, { v: '已取消', label: '已取消' }
  ];
  var REQ_PRIORITIES = ['P0', 'P1', 'P2', 'P3', 'P4', 'P5'];
  var REQ_PRIORITY_CHIPS = [
    { v: '', label: '全部' }, { v: 'P0', label: 'P0' }, { v: 'P1', label: 'P1' },
    { v: 'P2', label: 'P2' }, { v: 'P3', label: 'P3' }, { v: 'P4', label: 'P4' }, { v: 'P5', label: 'P5' }
  ];
  var REQ_SORTS = [
    { v: 'default', label: '默认：优先级 → 截止日期' },
    { v: 'due', label: '按截止日期（近到远）' },
    { v: 'updated', label: '按最近更新' }
  ];
  var REQ_EMPTY_DATA_TITLE = '需求池暂无需求';
  var REQ_EMPTY_DATA_TEXT = '需求池更新后，这里会自动出现。';
  var REQ_NO_RESULT_TITLE = '没有符合条件的需求';
  var REQ_NO_RESULT_TEXT = '换个关键词，或清除部分筛选条件。';
  var REQ_UNAVAILABLE_TITLE = '需求数据暂不可用';
  var REQ_UNAVAILABLE_TEXT = '需求数据暂不可用，请联系管理员更新';

  function reqPad2(n) { return n < 10 ? '0' + n : '' + n; }
  function reqTodayYMD() {
    var d = new Date();
    return d.getFullYear() + '-' + reqPad2(d.getMonth() + 1) + '-' + reqPad2(d.getDate());
  }
  function reqParseDate(iso) { if (!iso) return null; var d = new Date(iso); return isNaN(d.getTime()) ? null : d; }
  function reqFmtDT(iso, alwaysYear) {
    var d = reqParseDate(iso); if (!d) return '';
    var now = new Date();
    var date = (alwaysYear || d.getFullYear() !== now.getFullYear())
      ? (d.getFullYear() + '-' + reqPad2(d.getMonth() + 1) + '-' + reqPad2(d.getDate()))
      : (reqPad2(d.getMonth() + 1) + '-' + reqPad2(d.getDate()));
    return date + ' ' + reqPad2(d.getHours()) + ':' + reqPad2(d.getMinutes());
  }
  // R-408：统一时间展示（本地时区 new Date 格式化 YYYY-MM-DD HH:MM；只到日的原样返回；空/非法返回空串；禁止对 ISO slice）
  function reqTimeText(iso) {
    var s = String(iso == null ? '' : iso).trim();
    if (!s) return '';
    if (/^\d{4}-\d{2}-\d{2}$/.test(s)) return s;
    var d = new Date(s);
    if (isNaN(d.getTime())) return '';
    return d.getFullYear() + '-' + reqPad2(d.getMonth() + 1) + '-' + reqPad2(d.getDate()) + ' ' + reqPad2(d.getHours()) + ':' + reqPad2(d.getMinutes());
  }
  function reqDueFlagHTML(due) {
    if (!due || !due.flagText) return '';
    return ' <span class="req-due-flag' + (due.today ? ' is-today' : '') + '">' + esc(due.flagText) + '</span>';
  }
  function reqDueInfo(item) {
    var due = item && item.dueDate ? String(item.dueDate) : '';
    if (!/^\d{4}-\d{2}-\d{2}$/.test(due)) return null;
    var today = reqTodayYMD();
    var terminal = item.status === '已完成' || item.status === '已取消';
    var overdueDays = 0, isToday = false;
    if (!terminal) {
      if (due < today) {
        var t = new Date(today + 'T00:00:00'), dd = new Date(due + 'T00:00:00');
        overdueDays = Math.max(1, Math.round((t.getTime() - dd.getTime()) / 86400000));
      } else if (due === today) {
        isToday = true;
      }
    }
    var flagText = overdueDays > 0 ? ('已逾期 ' + overdueDays + ' 天') : (isToday ? '今天到期' : '');
    return { raw: due, short: due.slice(5), overdueDays: overdueDays, today: isToday, terminal: terminal, flagText: flagText };
  }
  function reqData() {
    var p = (S.req && S.req.payload) || {};
    return {
      ok: p.ok === true, stale: p.stale === true, updatedAt: typeof p.updatedAt === 'string' ? p.updatedAt : '',
      projects: Array.isArray(p.projects) ? p.projects : [],
      requirements: Array.isArray(p.requirements) ? p.requirements : [],
      warnings: Array.isArray(p.warnings) ? p.warnings : [], message: typeof p.message === 'string' ? p.message : ''
    };
  }
  function reqUnavailableNow() {
    if (!S.req.loaded) return false;
    var d = reqData();
    return !d.ok && !d.stale;
  }
  // R-356（随 R-357 合入）：projectId 为空或不在 projects 里 → 归入「待定」(tbd) 分组，不显示原始 id
  function reqNormProjectId(pid, projects) {
    var p = String(pid || '');
    if (p) { for (var i = 0; i < (projects || []).length; i++) if (projects[i] && projects[i].id === p) return p; }
    return 'tbd';
  }
  function reqNormProjectsPayload(payload) {
    var projects = Array.isArray(payload.projects) ? payload.projects.slice() : [];
    var reqs = Array.isArray(payload.requirements) ? payload.requirements : [];
    var known = {}; projects.forEach(function (p) { if (p && p.id) known[p.id] = 1; });
    var needTbd = false;
    reqs.forEach(function (r) {
      if (!r || typeof r !== 'object') return;
      var pid = String(r.projectId || '');
      if (!pid || !known[pid]) { r.projectId = 'tbd'; needTbd = true; }
    });
    if (needTbd && !known['tbd']) projects.push({ id: 'tbd', name: '待定', shortName: '待定' });
    payload.projects = projects;
    return payload;
  }
  function reqProjectName(pid, projects) {
    for (var i = 0; i < (projects || []).length; i++) if (projects[i] && projects[i].id === pid) return projects[i].name || projects[i].id || '';
    var np = reqNormProjectId(pid, projects);
    for (var j = 0; j < (projects || []).length; j++) if (projects[j] && projects[j].id === np) return projects[j].name || projects[j].id || '';
    return '待定';
  }
  function reqFindItemById(reqs, id) {
    for (var i = 0; i < (reqs || []).length; i++) if (reqs[i] && reqs[i].id === id) return reqs[i];
    return null;
  }
  function findReqCard(id) {
    var list = document.querySelectorAll('.req-card');
    for (var i = 0; i < list.length; i++) if (list[i].dataset && list[i].dataset.id === id) return list[i];
    return null;
  }
  function reqMatches(item, f, opts) {
    opts = opts || {};
    var _pid = reqNormProjectId(item.projectId, ((S.req && S.req.payload && S.req.payload.projects) || []));
    if (!opts.skipProject && f.project && _pid !== f.project) return false;
    if (!opts.skipStatus) {
      if (f.status === '待评审/测试/验收') {
        if (['待评审', '待测试', '待验收'].indexOf(item.status) < 0) return false;
      } else if (f.status && f.status !== 'all') {
        if (item.status !== f.status) return false;
      }
    }
    if (f.priority) {
      if (item.priority !== f.priority) return false;
    }
    if (f.owner && item.owner !== f.owner) return false;
    if (f.category && item.category !== f.category) return false;
    if (f.batch && item.batch !== f.batch) return false;
    var q = String(f.search == null ? '' : f.search).trim().toLowerCase();
    if (q) {
      var hay = [item.id, item.title, item.owner, item.summary, item.category, item.batch,
        (Array.isArray(item.collaborators) ? item.collaborators : []).join(' '),
        (Array.isArray(item.tags) ? item.tags : []).join(' ')].join('\n').toLowerCase();
      if (hay.indexOf(q) < 0) return false;
    }
    return true;
  }
  function reqFiltered(reqs, f, opts) {
    var out = [];
    (reqs || []).forEach(function (it) { if (reqMatches(it, f, opts)) out.push(it); });
    return out;
  }
  function reqPrioRank(p) {
    var i = REQ_PRIORITIES.indexOf(p || '');
    return i < 0 ? 6 : i;
  }
  function reqTimeVal(iso) { var d = reqParseDate(iso); return d ? d.getTime() : 0; }
  function reqSortCmp(sort) {
    return function (a, b) {
      var pr, ad, bd, ut;
      if (sort === 'due') {
        ad = a.dueDate || ''; bd = b.dueDate || '';
        if (ad || bd) { if (!ad) return 1; if (!bd) return -1; if (ad < bd) return -1; if (ad > bd) return 1; }
        pr = reqPrioRank(a.priority) - reqPrioRank(b.priority); if (pr) return pr;
        ut = reqTimeVal(b.updatedAt) - reqTimeVal(a.updatedAt); if (ut) return ut;
      } else if (sort === 'updated') {
        ut = reqTimeVal(b.updatedAt) - reqTimeVal(a.updatedAt); if (ut) return ut;
        pr = reqPrioRank(a.priority) - reqPrioRank(b.priority); if (pr) return pr;
        ad = a.dueDate || ''; bd = b.dueDate || '';
        if (ad || bd) { if (!ad) return 1; if (!bd) return -1; if (ad < bd) return -1; if (ad > bd) return 1; }
      } else {
        pr = reqPrioRank(a.priority) - reqPrioRank(b.priority); if (pr) return pr;
        ad = a.dueDate || ''; bd = b.dueDate || '';
        if (ad || bd) { if (!ad) return 1; if (!bd) return -1; if (ad < bd) return -1; if (ad > bd) return 1; }
        ut = reqTimeVal(b.updatedAt) - reqTimeVal(a.updatedAt); if (ut) return ut;
      }
      var ai = String(a.id), bi = String(b.id);
      return ai < bi ? -1 : (ai > bi ? 1 : 0);
    };
  }
  function reqUniqueStrings(arr) {
    var seen = {}, out = [];
    (arr || []).forEach(function (x) {
      var s = String(x == null ? '' : x).trim();
      if (s && !seen[s]) { seen[s] = 1; out.push(s); }
    });
    return out;
  }
  function reqOwnerOptions(d) {
    var present = {};
    d.requirements.forEach(function (it) { var o = String(it.owner || '').trim(); if (o) present[o] = 1; });
    var ordered = [], seen = {};
    (CONFIG.cur.users || []).forEach(function (u) {
      var n = u && u.name ? String(u.name).trim() : '';
      if (n && present[n] && !seen[n]) { seen[n] = 1; ordered.push(n); }
    });
    d.requirements.forEach(function (it) {
      var o = String(it.owner || '').trim();
      if (o && present[o] && !seen[o]) { seen[o] = 1; ordered.push(o); }
    });
    return ordered;
  }
  function reqCategoryOptions(d) {
    var present = {};
    d.requirements.forEach(function (it) { if (it.category) present[it.category] = 1; });
    var ordered = REQ_CATEGORY_ORDER.filter(function (c) { return present[c]; });
    Object.keys(present).forEach(function (c) { if (ordered.indexOf(c) < 0) ordered.push(c); });
    return ordered;
  }
  function reqBatchOptions(d) {
    var list = reqUniqueStrings(d.requirements.map(function (it) { return it.batch; }));
    list.sort(function (a, b) { return a < b ? 1 : (a > b ? -1 : 0); });
    return list;
  }
  function reqSelectOptionsHTML(list, selected) {
    var out = '<option value="">全部</option>';
    (list || []).forEach(function (v) {
      out += '<option value="' + esc(v) + '"' + (selected === v ? ' selected' : '') + '>' + esc(v) + '</option>';
    });
    return out;
  }
  function reqSortOptionsHTML(selected) {
    return REQ_SORTS.map(function (s) {
      return '<option value="' + esc(s.v) + '"' + (selected === s.v ? ' selected' : '') + '>' + esc(s.label) + '</option>';
    }).join('');
  }
  function reqPriorityChip(p) {
    var v = String(p == null ? '' : p).trim();
    var cls = 'req-prio';
    if (!v) { cls += ' req-prio-none'; v = '未定'; }
    else if (v === 'P0') cls += ' req-prio-p0';
    else if (v === 'P1') cls += ' req-prio-p1';
    else if (v === 'P2') cls += ' req-prio-p2';
    else if (v === 'P3') cls += ' req-prio-p3';
    else if (v === 'P4') cls += ' req-prio-p4';
    else if (v === 'P5') cls += ' req-prio-p5';
    else cls += ' req-prio-custom';
    return '<span class="chip-xs ' + cls + '">' + esc(v) + '</span>';
  }
  function reqStatusChip(s) {
    var v = s || '待开始';
    var cls = 'req-st';
    if (v === '进行中') cls += ' req-st-doing';
    else if (v === '待评审' || v === '待测试' || v === '待验收') cls += ' req-st-review';
    else if (v === '阻塞') cls += ' req-st-blocked';
    else if (v === '已完成') cls += ' req-st-done';
    else if (v === '已取消') cls += ' req-st-cancelled';
    else cls += ' req-st-todo';
    return '<span class="chip-xs ' + cls + '">' + esc(v) + '</span>';
  }
  function reqPriorityChipsHTML(selected, actName, focusPrefix, disabled) {
    var sel = String(selected || '');
    return REQ_PRIORITY_CHIPS.map(function (opt, idx) {
      var active = sel === opt.v;
      return '<button type="button" class="req-chip' + (active ? ' active' : '') + '" data-act="' + actName + '" data-v="' + esc(opt.v) + '" data-focus-key="' + focusPrefix + idx + '" aria-pressed="' + (active ? 'true' : 'false') + '"' + (disabled ? ' disabled' : '') + '>' + esc(opt.label) + '</button>';
    }).join('');
  }
  function reqHasAnyFilter(f) {
    return !!(f.project || (f.status && f.status !== 'all') || f.priority || f.owner || f.category || f.batch || String(f.search || '').trim() || (f.sort && f.sort !== 'default'));
  }
  function reqAdvFilterCount(f) {
    var n = 0;
    if (f.priority) n++; if (f.owner) n++; if (f.category) n++; if (f.batch) n++;
    return n;
  }
  function reqResetFiltersState() {
    S.req.filters = { project: '', status: 'all', priority: '', owner: '', category: '', batch: '', search: '', sort: 'default' };
    S.req.folds = { completed: false, cancelled: false };
  }

  // ---------- 数据获取与刷新 ----------
  function reqClearBusy() {
    S.req.inFlight = false; S.req.loading = false; S.req.manualRefreshing = false; S.req.retryLoading = false;
  }
  async function reqLoad(mode) {
    if (S.req.inFlight) return false;
    S.req.inFlight = true;
    if (mode === 'route' || mode === 'initial') S.req.loading = true;
    if (mode === 'manual') S.req.manualRefreshing = true;
    if (mode === 'retry') S.req.retryLoading = true;
    var before = JSON.stringify(S.req.payload);
    var res = null;
    try {
      try { res = await api('/api/requirements'); }
      catch (e) {
        if (e && e.status === 401) { await reLogin(); res = await api('/api/requirements'); }
        else throw e;
      }
    } catch (e) {
      if (e && e.status === 401) { reqClearBusy(); throw e; }
      var lg = S.req.lastGood;
      if (lg) {
        res = { ok: false, stale: true, schemaVersion: lg.schemaVersion || 1, updatedAt: lg.updatedAt || '',
          projects: lg.projects || [], requirements: lg.requirements || [],
          warnings: ['需求数据读取失败，已显示上次成功加载的数据'], message: REQ_UNAVAILABLE_TEXT };
      } else {
        res = { ok: false, stale: false, schemaVersion: 0, updatedAt: '', projects: [], requirements: [], warnings: [], message: REQ_UNAVAILABLE_TEXT };
      }
    }
    var next = {
      ok: !!(res && res.ok === true), stale: !!(res && res.stale === true),
      schemaVersion: (res && res.schemaVersion) || 0,
      updatedAt: (res && typeof res.updatedAt === 'string') ? res.updatedAt : '',
      projects: (res && Array.isArray(res.projects)) ? res.projects : [],
      requirements: (res && Array.isArray(res.requirements)) ? res.requirements : [],
      warnings: (res && Array.isArray(res.warnings)) ? res.warnings : [],
      message: (res && typeof res.message === 'string') ? res.message : ''
    };
    reqNormProjectsPayload(next);
    if (next.ok) {
      S.req.lastGood = { schemaVersion: next.schemaVersion || 1, updatedAt: next.updatedAt, projects: next.projects, requirements: next.requirements };
    } else if (next.stale && !S.req.lastGood) {
      S.req.lastGood = { schemaVersion: next.schemaVersion || 1, updatedAt: next.updatedAt, projects: next.projects, requirements: next.requirements };
    }
    S.req.payload = next;
    S.req.loaded = true;
    if (next.projects.length || next.requirements.length) {
      var f = S.req.filters;
      if (f.project && !next.projects.some(function (p) { return p && p.id === f.project; })) f.project = '';
      // R-338：刷新后失效的负责人/分类/批次筛选自动清理，避免剩余筛选把列表卡成无结果
      var rq = next.requirements;
      if (f.owner && !rq.some(function (r) { return r && String(r.owner || '').trim() === f.owner; })) f.owner = '';
      if (f.category && !rq.some(function (r) { return r && String(r.category || '').trim() === f.category; })) f.category = '';
      if (f.batch && !rq.some(function (r) { return r && String(r.batch || '').trim() === f.batch; })) f.batch = '';
    } else {
      var f2 = S.req.filters;
      if (f2.owner) f2.owner = '';
      if (f2.category) f2.category = '';
      if (f2.batch) f2.batch = '';
    }
    var changed = before !== JSON.stringify(next);
    reqClearBusy();
    if (S.req.detailId) reqSyncDetailSnapshot();
    return changed;
  }
  async function reqManualRefresh() {
    if (S.req.inFlight) return;
    S.req.manualRefreshing = true;
    render();
    try { await reqLoad('manual'); } catch (e) { reqClearBusy(); render(); return; }
    render();
  }
  async function reqRetryNow() {
    if (S.req.inFlight) return;
    S.req.retryLoading = true;
    render();
    try { await reqLoad('retry'); } catch (e) { reqClearBusy(); render(); return; }
    render();
  }
  async function reqAutoRefresh() {
    if (!S.ready || document.hidden || S.req.inFlight) return;
    if (!autoRefreshOn()) return;
    var r = parseHash();
    if (r.page !== 'boss-requirements' || guardRoute(r)) return;
    try {
      // R-338：需求页停留期间 5s 轮询跳过本页，随 30s 刷新同步重读 /api/me 更新导航未读角标
      var pr = [reqLoad('auto'), api('/api/me').then(function (me) { applyMe(me); }).catch(function () { return null; })];
      var rr = await Promise.all(pr);
      var changed = rr[0];
      if (S.route.page !== 'boss-requirements') return;
      renderChrome();
      if (!changed) return;
      // R-406：交互中（输入/下拉聚焦/滚动 1.5s 内/刚点击）或新建/编辑/删除确认弹窗打开时只更新数据（详情弹窗由 reqSyncDetailSnapshot 原地更新），整页重绘推迟到交互结束
      var editOpen = !!(S.req.editing || S.req.newProject || S.req.newReq || S.req.deleteConfirm);
      if (rfInteracting() || S.req.composing || editOpen) { S.rfDirty = true; return; }
      // R-406：有变化只增量更新 #reqBodyRegion（统计/筛选计数/卡片列表）与更新时间文本，不整页重绘
      var upEl = document.getElementById('reqUpdated'); if (upEl) upEl.textContent = '数据更新于 ' + (reqFmtDT(reqData().updatedAt, false) || '—');
      if (!reqPatchListRegion()) render();
    } catch (e) { /* 静默：保留现有数据与页面状态 */ }
  }
  var reqAutoTimer = null;
  function reqAutoTick() {
    if (!S.ready || document.hidden) return;
    var r = parseHash();
    if (r.page === 'boss-requirements' && !guardRoute(r)) reqAutoRefresh();
  }
  function reqResetAutoTimer() {
    if (reqAutoTimer) clearInterval(reqAutoTimer);
    reqAutoTimer = setInterval(reqAutoTick, 30000);
  }

  // ---------- R-357 需求页可操作（新建项目 / 新建需求 / 状态操作条 / 全字段编辑 / 删除） ----------
  function reqParseTags(s) {
    var out = [], seen = {};
    String(s || '').split(/[、,，;；\n]/).forEach(function (x) { var t = x.trim(); if (t && !seen[t]) { seen[t] = 1; out.push(t); } });
    return out;
  }
  // R-408：等级 P0–P5 六档点选（原生 radio，role=radiogroup/radio；默认 P3；旧空白/旧自定义值不预选）
  function reqPrioRadioHTML(selected, name, focusPrefix, disabled, labelId) {
    var sel = String(selected == null ? '' : selected);
    if (REQ_PRIORITIES.indexOf(sel) < 0) sel = '';
    return '<div class="req-prio-radios" role="radiogroup" aria-label="等级">' + REQ_PRIORITIES.map(function (p, idx) {
      return '<label class="req-prio-radio"><input type="radio" role="radio" aria-checked="' + (sel === p ? 'true' : 'false') + '" name="' + esc(name) + '" value="' + p + '" data-req-prio="1" data-focus-key="' + focusPrefix + idx + '"' + (sel === p ? ' checked' : '') + (disabled ? ' disabled' : '') + '><span>' + p + '</span></label>';
    }).join('') + '</div>';
  }
  function reqCategoryDatalistHTML(id) {
    return '<datalist id="' + id + '">' + REQ_CATEGORY_ORDER.map(function (x) { return '<option value="' + esc(x) + '"></option>'; }).join('') + '</datalist>';
  }
  function reqOwnerOptsHTML(sel, qraw) {
    var q = String(qraw || '').trim().toLowerCase();
    var users = reqRosterUsers();
    return users.map(function (u) {
      var isSel = sel.indexOf(u.name) >= 0;
      var hit = !q || reqOwnerSearchTxt(u).indexOf(q) >= 0;
      return '<button type="button" class="req-owner-opt' + (isSel ? ' is-sel' : '') + (hit ? '' : ' is-hidden') + '" role="option" aria-selected="' + (isSel ? 'true' : 'false') + '" data-act="req-owner-toggle" data-name="' + esc(u.name) + '" data-search="' + esc(reqOwnerSearchTxt(u)) + '">' +
        '<span class="req-owner-check" aria-hidden="true">' + (isSel ? '✓' : '') + '</span>' +
        '<span class="req-owner-opt-main"><b>' + esc(u.name) + '</b>' + (reqOwnerSubTxt(u) ? '<em>' + esc(reqOwnerSubTxt(u)) + '</em>' : '') + '</span></button>';
    }).join('');
  }
  // 名册外可自定义添加：搜索词非空、与名册无同名、且尚未选中时，给出「添加自定义负责人」入口
  function reqOwnerCustomName(qraw) {
    var nm = String(qraw || '').trim();
    if (!nm) return '';
    var low = nm.toLowerCase();
    var sel = S.req.editOwners || [];
    var users = reqRosterUsers();
    if (users.some(function (u) { return String(u.name || '').toLowerCase() === low; })) return '';
    if (sel.some(function (x) { return String(x || '').toLowerCase() === low; })) return '';
    return nm;
  }
  // 当前是否有可写负责人选择器的弹窗（编辑需求 / 新建需求），并先把当前输入同步进 draft
  function reqOwnerSyncDraft() {
    if (S.req.editing && !S.req.editBusy) { reqEditReadDraft(); return true; }
    if (S.req.newReq && !S.req.newReq.busy) { reqCreateReadDraft(); return true; }
    return false;
  }
  function reqReplaceLocalReq(id, updated) {
    var arr = (S.req.payload && S.req.payload.requirements) || [];
    for (var i = 0; i < arr.length; i++) if (arr[i] && arr[i].id === id) { arr[i] = updated; break; }
    if (S.req.lastGood && Array.isArray(S.req.lastGood.requirements)) {
      var la = S.req.lastGood.requirements;
      for (var j = 0; j < la.length; j++) if (la[j] && la[j].id === id) { la[j] = updated; break; }
    }
  }
  // ---------- 状态操作条：快捷 select / 推进 / 标记已完成 / 取消 / 重新打开 ----------
  async function reqStatusApply(ns) {
    if (!S.isBoss || S.req.statusBusy) return;
    var id = S.req.detailId, base = S.req.detailSnapshot;
    if (!id || !base) return;
    ns = String(ns || '');
    if (REQ_EDIT_STATUSES.indexOf(ns) < 0) return;
    var prev = String(base.status || '');
    if (ns === prev) return;
    S.req.statusBusy = true; S.req.statusErr = ''; S.modalBusy = true;
    reqPaintDetailModal(true);
    try {
      var res = await api('/api/requirements/' + encodeURIComponent(id), { method: 'PUT', body: { status: ns } });
      var updated = (res && res.requirement) ? res.requirement : null;
      if (!updated) {
        updated = JSON.parse(JSON.stringify(base));
        updated.status = ns; updated.updatedAt = new Date().toISOString();
        if (ns === '已完成') updated.completedAt = updated.updatedAt;
        else if (prev === '已完成') delete updated.completedAt;
      }
      reqReplaceLocalReq(id, updated);
      S.req.detailSnapshot = JSON.parse(JSON.stringify(updated));
      S.req.statusBusy = false; S.modalBusy = false;
      if (S.route && S.route.page === 'boss-requirements') render();
      reqPaintDetailModal(true);
      if (ns === '已完成') notify('已标记为已完成');
      else if (ns === '已取消') notify('已取消需求');
      else if (prev === '已完成' || prev === '已取消') notify('已重新打开');
      else if (reqStatusNext(prev) === ns) notify('已推进到「' + ns + '」');
      else notify('状态已更新为「' + ns + '」');
    } catch (e) {
      S.req.statusBusy = false; S.modalBusy = false;
      S.req.statusErr = '操作失败，请刷新后重试';
      reqPaintDetailModal(true);
    }
  }
  function reqStatusNext(st) { return REQ_STATUS_NEXT[String(st || '')] || ''; }
  // ---------- 新建项目（弹窗 480） ----------
  function reqNewProjectOpen() {
    if (!S.isBoss || !S.req.loaded) return;
    if (reqUnavailableNow()) return;
    S.req.newProject = { name: '', description: '', busy: false, err: null, errs: {} };
    S.req.newReq = null; S.req.deleteConfirm = null; S.req.editing = false;
    S.modalKind = 'req-detail';
    S.modalBusy = false;
    var trig = document.activeElement;
    S.modalTrigger = (trig && trig !== document.body && typeof trig.focus === 'function') ? trig : null;
    document.body.style.overflow = 'hidden';
    var root = document.getElementById('modalRoot');
    if (!root) return;
    root.innerHTML = reqNewProjectModalHTML();
    var first = root.querySelector('#npName') || root.querySelector('.req-modal');
    setTimeout(function () { try { (first || root.querySelector('.req-modal')).focus({ preventScroll: true }); } catch (e) { /* noop */ } }, 40);
  }
  function reqNewProjectModalHTML() {
    var np = S.req.newProject || { name: '', description: '', busy: false, err: null, errs: {} };
    var errs = np.errs || {};
    var busy = !!np.busy;
    var dis = busy ? ' disabled' : '';
    function ferr(k) { return errs[k] ? '<div class="req-edit-ferr" role="alert">' + esc(errs[k]) + '</div>' : ''; }
    var topErr = np.err ? '<div class="req-edit-alert form-error show" role="alert">' + esc(np.err) + '</div>' : '';
    return '<div class="modal-backdrop req-detail-backdrop"><div class="modal req-modal req-np-modal" role="dialog" aria-modal="true" aria-labelledby="reqNpTitle" tabindex="-1">' +
      '<div class="modal-head req-detail-head"><div class="req-detail-head-main">' +
        '<h2 class="modal-title req-detail-title" id="reqNpTitle">新建项目</h2>' +
        '<div class="req-detail-sub">新项目会出现在需求页的项目筛选与分组中</div>' +
      '</div><button type="button" class="modal-x" data-act="req-np-cancel" data-focus-key="req-np-x" aria-label="关闭"' + dis + '>' + icon('x') + '</button></div>' +
      '<div class="modal-body req-detail-body req-edit-body">' + topErr +
        '<div class="req-edit-grid req-edit-grid-1">' +
          '<div class="req-edit-field"><label for="npName">项目名称 <span class="req-req-mark">*</span></label><input class="input" id="npName" type="text" value="' + esc(np.name || '') + '" placeholder="如：办公平台" autocomplete="off" data-focus-key="req-np-name"' + dis + '>' + ferr('name') + '</div>' +
          '<div class="req-edit-field"><label for="npDesc">项目简介（选填）</label><textarea class="textarea req-edit-ta" id="npDesc" rows="3" placeholder="一句话说明这个项目做什么"' + dis + '>' + esc(np.description || '') + '</textarea>' + ferr('description') + '</div>' +
        '</div>' +
      '</div>' +
      '<div class="modal-foot req-modal-foot"><button type="button" class="btn" data-act="req-np-cancel" data-focus-key="req-np-cancel"' + dis + '>取消</button>' +
        '<button type="button" class="btn btn-primary" data-act="req-np-save" data-focus-key="req-np-save"' + (busy ? ' disabled aria-busy="true"' : '') + '>' + (busy ? '创建中…' : '创建项目') + '</button></div>' +
      '</div></div>';
  }
  function reqPaintNewProject() {
    var root = document.getElementById('modalRoot'); var np = S.req.newProject;
    if (!root || !np) return;
    root.innerHTML = reqNewProjectModalHTML();
    var errs = np.errs || {};
    var sel = errs.name ? '#npName' : (errs.description ? '#npDesc' : '#npName');
    var f = root.querySelector(sel) || root.querySelector('#npName') || root.querySelector('.req-modal');
    try { if (f) f.focus({ preventScroll: true }); } catch (e) { /* noop */ }
  }
  async function reqNewProjectSubmit() {
    var np = S.req.newProject;
    if (!np || np.busy || !S.isBoss) return;
    var root = document.getElementById('modalRoot');
    var nameEl = root ? root.querySelector('#npName') : null;
    var descEl = root ? root.querySelector('#npDesc') : null;
    if (nameEl) np.name = nameEl.value;
    if (descEl) np.description = descEl.value;
    var nm = String(np.name || '').trim();
    var desc = String(np.description || '').trim();
    var errs = {};
    if (!nm) errs.name = '请填写项目名称';
    else if (nm.length > 60) errs.name = '项目名称不超过 60 字';
    else if ((reqData().projects || []).some(function (p) { return p && String(p.name || '').trim() === nm; })) errs.name = '已有同名项目';
    if (desc.length > 500) errs.description = '简介不超过 500 字';
    if (Object.keys(errs).length) { np.errs = errs; np.err = null; reqPaintNewProject(); return; }
    np.busy = true; np.err = null; np.errs = {}; S.modalBusy = true;
    reqPaintNewProject();
    try {
      await api('/api/projects', { method: 'POST', body: { name: nm, description: desc } });
      np.busy = false; S.modalBusy = false; S.req.newProject = null;
      closeModal();
      try { await reqLoad('manual'); } catch (e2) { /* noop */ }
      if (S.route && S.route.page === 'boss-requirements') render();
      notify('已创建项目');
    } catch (e) {
      np.busy = false; S.modalBusy = false;
      var fmap = {};
      var code = (e && e.code) || (e && e.data && e.data.code) || '';
      var flds = (e && e.data && Array.isArray(e.data.fields)) ? e.data.fields : [];
      flds.forEach(function (f) { if (f && f.field) fmap[f.field] = f.message || '校验未通过'; });
      if (code === 'duplicate_project') fmap.name = '已有同名项目';
      if (!Object.keys(fmap).length && (code === 'invalid_field' || code === 'missing_field')) fmap.name = (e && e.message) || '请检查填写内容';
      np.errs = fmap;
      np.err = Object.keys(fmap).length ? null : ((e && e.message) || '创建失败，请重试');
      reqPaintNewProject();
    }
  }
  // ---------- 新建需求（弹窗 640 两列 / 390 单列） ----------
  function reqNewReqOpen() {
    if (!S.isBoss || !S.req.loaded || reqUnavailableNow()) return;
    var d = reqData();
    var projects = (d.projects || []).filter(function (p) { return p && p.id; });
    if (!projects.length) return;
    var f = S.req.filters || {};
    var defPid = '';
    if (f.project && projects.some(function (p) { return p.id === f.project; })) defPid = f.project;
    if (!defPid) defPid = projects[0].id;
    S.req.newReq = { draft: { title: '', summary: '', projectId: defPid, priority: 'P3', category: '其他', batch: '', dueDate: '' }, err: null, errs: {}, busy: false };
    S.req.editOwners = []; S.req.editOwnerQuery = '';
    S.req.newProject = null; S.req.deleteConfirm = null; S.req.editing = false;
    S.modalKind = 'req-detail';
    S.modalBusy = false;
    var trig = document.activeElement;
    S.modalTrigger = (trig && trig !== document.body && typeof trig.focus === 'function') ? trig : null;
    document.body.style.overflow = 'hidden';
    var root = document.getElementById('modalRoot');
    if (!root) return;
    root.innerHTML = reqNewReqModalHTML();
    var first = root.querySelector('#nreqTitle') || root.querySelector('.req-modal');
    setTimeout(function () { try { (first || root.querySelector('.req-modal')).focus({ preventScroll: true }); } catch (e) { /* noop */ } }, 40);
  }
  function reqNewReqModalHTML() {
    var nr = S.req.newReq || { draft: {}, err: null, errs: {}, busy: false };
    var dr = nr.draft || {};
    var errs = nr.errs || {};
    var busy = !!nr.busy;
    var dis = busy ? ' disabled' : '';
    var d = reqData();
    var projects = (d.projects || []).filter(function (p) { return p && p.id; });
    var batches = reqBatchOptions(d);
    function ferr(k) { return errs[k] ? '<div class="req-edit-ferr" role="alert">' + esc(errs[k]) + '</div>' : ''; }
    var topErr = nr.err ? '<div class="req-edit-alert form-error show" role="alert">' + esc(nr.err) + '</div>' : '';
    var pid = String(dr.projectId || '');
    var projOpts = projects.map(function (p) { return '<option value="' + esc(p.id) + '"' + (p.id === pid ? ' selected' : '') + '>' + esc(reqProjectName(p.id, projects)) + '</option>'; }).join('');
    var body = topErr +
      '<div class="req-edit-grid">' +
        '<div class="req-edit-field req-edit-span"><label for="nreqTitle">标题 <span class="req-req-mark">*</span></label><input class="input" id="nreqTitle" type="text" value="' + esc(dr.title || '') + '" placeholder="一句话说清需求" autocomplete="off" data-focus-key="nreq-title"' + dis + '>' + ferr('title') + '</div>' +
        '<div class="req-edit-field"><label for="nreqProject">所属项目 <span class="req-req-mark">*</span></label><select class="select" id="nreqProject" data-focus-key="nreq-project"' + dis + '>' + projOpts + '</select>' + ferr('projectId') + '</div>' +
        '<div class="req-edit-field"><label id="nreqPriorityLbl">优先级</label>' + reqPrioRadioHTML(dr.priority, 'nreqPriority', 'nreq-prio-', busy, 'nreqPriorityLbl') + ferr('priority') + '</div>' +
        '<div class="req-edit-field"><label for="nreqCategory">分类</label><input class="input" id="nreqCategory" type="text" list="nreqCategoryList" value="' + esc(dr.category || '') + '" placeholder="其他" autocomplete="off" data-focus-key="nreq-category"' + dis + '>' + reqCategoryDatalistHTML('nreqCategoryList') + ferr('category') + '</div>' +
        '<div class="req-edit-field"><label for="nreqBatch">批次（选填）</label><input class="input" id="nreqBatch" type="text" list="nreqBatchList" value="' + esc(dr.batch || '') + '" placeholder="如：12-18 批次" autocomplete="off"' + dis + '><datalist id="nreqBatchList">' + batches.map(function (b) { return '<option value="' + esc(b) + '"></option>'; }).join('') + '</datalist>' + ferr('batch') + '</div>' +
        '<div class="req-edit-field"><label for="nreqDue">截止日期（选填）</label><input class="input" id="nreqDue" type="date" value="' + esc(dr.dueDate || '') + '"' + dis + '>' + ferr('dueDate') + '</div>' +
        '<div class="req-edit-field req-edit-span"><label for="reqEditOwnerSearch">负责人（可多选，可搜索；名册外可自定义添加）</label>' + reqOwnerMultiHTML() + ferr('owner') + '</div>' +
        '<div class="req-edit-field req-edit-span"><label for="nreqSummary">需求摘要（选填）</label><textarea class="textarea req-edit-ta" id="nreqSummary" rows="3" placeholder="写清需求背景与目标"' + dis + '>' + esc(dr.summary || '') + '</textarea>' + ferr('summary') + '</div>' +
      '</div>';
    return '<div class="modal-backdrop req-detail-backdrop"><div class="modal req-modal req-nr-modal" role="dialog" aria-modal="true" aria-labelledby="reqNrTitle" tabindex="-1">' +
      '<div class="modal-head req-detail-head"><div class="req-detail-head-main">' +
        '<h2 class="modal-title req-detail-title" id="reqNrTitle">新建需求</h2>' +
        '<div class="req-detail-sub">新建后状态为「待开始」，可在详情里编辑全部字段与推进状态</div>' +
      '</div><button type="button" class="modal-x" data-act="req-nr-cancel" data-focus-key="req-nr-x" aria-label="关闭"' + dis + '>' + icon('x') + '</button></div>' +
      '<div class="modal-body req-detail-body req-edit-body">' + body + '</div>' +
      '<div class="modal-foot req-modal-foot"><button type="button" class="btn" data-act="req-nr-cancel" data-focus-key="req-nr-cancel"' + dis + '>取消</button>' +
        '<button type="button" class="btn btn-primary" data-act="req-nr-save" data-focus-key="req-nr-save"' + (busy ? ' disabled aria-busy="true"' : '') + '>' + (busy ? '创建中…' : '创建需求') + '</button></div>' +
      '</div></div>';
  }
  function reqCreateReadDraft() {
    var nr = S.req.newReq; if (!nr) return null;
    var root = document.getElementById('modalRoot');
    var v = function (id) { var el = root ? root.querySelector('#' + id) : null; return el ? el.value : ''; };
    var pe = root ? root.querySelector('input[name="nreqPriority"]:checked') : null;
    var q = root ? root.querySelector('#reqEditOwnerSearch') : null;
    if (q) S.req.editOwnerQuery = q.value;
    nr.draft = {
      title: v('nreqTitle'), summary: v('nreqSummary'), projectId: v('nreqProject'),
      priority: pe ? pe.value : '', category: String(v('nreqCategory') || '').trim(),
      batch: v('nreqBatch'), dueDate: v('nreqDue')
    };
    return nr.draft;
  }
  function reqPaintNewReq() {
    var root = document.getElementById('modalRoot'); var nr = S.req.newReq;
    if (!root || !nr) return;
    root.innerHTML = reqNewReqModalHTML();
    var errKeys = Object.keys(nr.errs || {});
    var kmap = { title: 'title', projectId: 'project', priority: 'prio-0', category: 'category', dueDate: 'due', batch: 'batch', summary: 'summary' };
    var sel = errKeys.length && kmap[errKeys[0]] ? '[data-focus-key="nreq-' + kmap[errKeys[0]] + '"]' : '#nreqTitle';
    var f = root.querySelector(sel) || root.querySelector('#nreqTitle') || root.querySelector('.req-modal');
    try { if (f) f.focus({ preventScroll: true }); } catch (e) { /* noop */ }
  }
  async function reqNewReqSubmit() {
    var nr = S.req.newReq;
    if (!nr || nr.busy || !S.isBoss) return;
    var dr = reqCreateReadDraft();
    var errs = {};
    var title = String(dr.title || '').trim();
    if (!title) errs.title = '请填写需求标题';
    else if (title.length > 10000) errs.title = '标题过长（不超过 10000 字）';
    var projs = (reqData().projects || []).filter(function (p) { return p && p.id; });
    if (!dr.projectId || !projs.some(function (p) { return p.id === dr.projectId; })) errs.projectId = '请选择所属项目';
    var prio = String(dr.priority || '').trim();
    if (REQ_PRIORITIES.indexOf(prio) < 0) errs.priority = '请选择等级 P0–P5';
    var cat = String(dr.category || '').trim();
    if (!cat) errs.category = '请选择或填写分类';
    else if (cat.length > 30) errs.category = '分类不超过 30 字';
    var owners = (S.req.editOwners || []).slice();
    var owner = owners.join('、');
    if (owner.length > 200) errs.owner = '负责人合计不超过 200 字（请减少人数或缩短名称）';
    var batch = String(dr.batch || '').trim();
    if (batch.length > 60) errs.batch = '批次 / 里程碑不超过 60 字';
    var dueDate = String(dr.dueDate || '').trim();
    if (dueDate && !/^\d{4}-\d{2}-\d{2}$/.test(dueDate)) errs.dueDate = '日期格式应为 YYYY-MM-DD';
    var summary = String(dr.summary || '');
    if (summary.length > 10000) errs.summary = '需求摘要不超过 10000 字';
    if (Object.keys(errs).length) { nr.errs = errs; nr.err = null; reqPaintNewReq(); return; }
    var body = { title: title, projectId: dr.projectId, summary: summary, category: cat, priority: prio, owners: owners, batch: batch, dueDate: dueDate };
    nr.busy = true; nr.err = null; nr.errs = {}; S.modalBusy = true;
    reqPaintNewReq();
    try {
      await api('/api/requirements', { method: 'POST', body: body });
      nr.busy = false; S.modalBusy = false; S.req.newReq = null; S.req.editOwners = []; S.req.editOwnerQuery = '';
      closeModal();
      try { await reqLoad('manual'); } catch (e2) { /* noop */ }
      if (S.route && S.route.page === 'boss-requirements') render();
      notify('已创建需求');
    } catch (e) {
      nr.busy = false; S.modalBusy = false;
      var fmap = {};
      var code = (e && e.code) || (e && e.data && e.data.code) || '';
      var flds = (e && e.data && Array.isArray(e.data.fields)) ? e.data.fields : [];
      flds.forEach(function (f) { if (f && f.field) fmap[f.field] = f.message || '校验未通过'; });
      if (!fmap.priority && (code === 'invalid_priority' || (e && /等级须为 P0–P5/.test(e.message || '')))) fmap.priority = (e && e.message) || '等级须为 P0–P5';
      if (!Object.keys(fmap).length) {
        if (code === 'invalid_title') fmap.title = (e && e.message) || '标题不合法';
        else if (code === 'invalid_project') fmap.projectId = (e && e.message) || '所属项目不存在';
        else if (code === 'invalid_priority') fmap.priority = (e && e.message) || '等级须为 P0–P5';
        else if (code === 'invalid_category') fmap.category = (e && e.message) || '分类不合法';
        else if (code === 'invalid_owner') fmap.owner = (e && e.message) || '负责人不合法';
        else if (code === 'invalid_date') fmap.dueDate = (e && e.message) || '日期不合法';
      }
      nr.errs = fmap;
      nr.err = Object.keys(fmap).length ? null : ((e && e.message) || '创建失败，请重试');
      reqPaintNewReq();
    }
  }
  // ---------- 删除需求（一次轻确认；内部走 archive 软删除端点） ----------
  function reqDelOpen() {
    if (!S.isBoss || !S.req.detailSnapshot || S.req.detailMissing) return;
    S.req.deleteConfirm = { busy: false, err: '' };
    S.req.statusErr = '';
    var root = document.getElementById('modalRoot');
    if (!root) return;
    root.innerHTML = reqDeleteModalHTML();
    var b = root.querySelector('.req-del-cancel') || root.querySelector('.req-modal');
    setTimeout(function () { try { if (b) b.focus({ preventScroll: true }); } catch (e) { /* noop */ } }, 40);
  }
  function reqDeleteModalHTML() {
    var dc = S.req.deleteConfirm || { busy: false, err: '' };
    var item = S.req.detailSnapshot || {};
    var busy = !!dc.busy;
    var dis = busy ? ' disabled' : '';
    var err = dc.err ? '<div class="req-edit-alert form-error show" role="alert">' + esc(dc.err) + '</div>' : '';
    return '<div class="modal-backdrop req-detail-backdrop"><div class="modal req-modal req-del-modal" role="alertdialog" aria-modal="true" aria-labelledby="reqDelTitle" aria-describedby="reqDelText" tabindex="-1">' +
      '<div class="modal-head req-detail-head"><div class="req-detail-head-main">' +
        '<h2 class="modal-title req-detail-title" id="reqDelTitle">删除需求？</h2>' +
        '<div class="req-detail-sub">' + esc(String(item.id || '')) + (item.title ? ' · ' + esc(String(item.title)) : '') + '</div>' +
      '</div><button type="button" class="modal-x" data-act="req-del-cancel" data-focus-key="req-del-x" aria-label="关闭"' + dis + '>' + icon('x') + '</button></div>' +
      '<div class="modal-body req-detail-body"><div class="req-del-body">' + err +
        '<p class="req-del-text" id="reqDelText">删除后该需求将从需求列表中移出；历史数据保留。</p>' +
      '</div></div>' +
      '<div class="modal-foot req-modal-foot"><button type="button" class="btn req-del-cancel" data-act="req-del-cancel" data-focus-key="req-del-cancel"' + dis + '>取消</button>' +
        '<button type="button" class="btn btn-danger-solid req-del-confirm" data-act="req-del-confirm" data-focus-key="req-del-confirm"' + (busy ? ' disabled aria-busy="true"' : '') + '>' + (busy ? '删除中…' : '确认删除') + '</button></div>' +
      '</div></div>';
  }
  function reqPaintDeleteModal() {
    var root = document.getElementById('modalRoot');
    if (!root || !S.req.deleteConfirm) return;
    root.innerHTML = reqDeleteModalHTML();
    var f = root.querySelector('.req-del-cancel') || root.querySelector('.req-modal');
    try { if (f) f.focus({ preventScroll: true }); } catch (e) { /* noop */ }
  }
  async function reqDeleteConfirmDo() {
    var dc = S.req.deleteConfirm, id = S.req.detailId;
    if (!dc || dc.busy || !id || !S.isBoss) return;
    dc.busy = true; dc.err = ''; S.modalBusy = true;
    reqPaintDeleteModal();
    var root = document.getElementById('modalRoot');
    var cbtn = root ? root.querySelector('.req-del-confirm') : null;
    if (cbtn) { cbtn.disabled = true; cbtn.textContent = '删除中…'; }
    try {
      await api('/api/requirements/' + encodeURIComponent(id) + '/archive', { method: 'POST', body: { confirm: true } });
      dc.busy = false; S.modalBusy = false; S.req.deleteConfirm = null;
      closeModal();
      if (S.req.payload && Array.isArray(S.req.payload.requirements)) S.req.payload.requirements = S.req.payload.requirements.filter(function (x) { return x && x.id !== id; });
      if (S.req.lastGood && Array.isArray(S.req.lastGood.requirements)) S.req.lastGood.requirements = S.req.lastGood.requirements.filter(function (x) { return x && x.id !== id; });
      if (S.route && S.route.page === 'boss-requirements') render();
      try { var changed = await reqLoad('manual'); if (changed && S.route && S.route.page === 'boss-requirements') render(); } catch (e2) { try { reqClearBusy(); } catch (e3) { /* noop */ } }
      notify('已删除');
    } catch (e) {
      dc.busy = false; S.modalBusy = false;
      if (e && e.status === 404) {
        S.req.deleteConfirm = null;
        closeModal();
        try { await reqLoad('manual'); } catch (e2) { try { reqClearBusy(); } catch (e3) { /* noop */ } }
        if (S.route && S.route.page === 'boss-requirements') render();
        notify('该需求已不存在，列表已刷新');
        return;
      }
      dc.err = '操作失败，请刷新后重试';
      reqPaintDeleteModal();
    }
  }

  // ---------- 页面渲染 ----------
  function reqHeadHTML(skeleton, unavailable, d) {
    var updated = (skeleton || unavailable) ? '—' : (reqFmtDT(d.updatedAt, false) || '—');
    var spin = !!S.req.manualRefreshing;
    var dis = !!S.req.manualRefreshing || !!S.req.loading || !!S.req.retryLoading;
    var writeDis = (skeleton || unavailable || dis) ? ' disabled' : '';
    var newActs = S.isBoss ? ('<div class="req-new-acts">' +
      '<button type="button" class="btn btn-sm btn-soft req-new-btn req-new-proj-btn" data-act="req-np-open" data-focus-key="req-np-open"' + writeDis + '><span>＋ 新建项目</span></button>' +
      '<button type="button" class="btn btn-sm btn-primary req-new-btn req-new-req-btn" data-act="req-nr-open" data-focus-key="req-nr-open"' + writeDis + '><span>＋ 新建需求</span></button>' +
      '</div>') : '';
    return '<div class="page-head req-head"><div class="req-head-main"><div class="req-head-top">' +
      '<h1 class="page-title">需求</h1>' +
      '<div class="req-head-actions"><span class="req-updated" id="reqUpdated">数据更新于 ' + esc(updated) + '</span>' + newActs +
      '<button type="button" class="btn btn-sm req-refresh-btn' + (spin ? ' is-spinning' : '') + '" data-act="req-refresh" data-focus-key="req-refresh"' + (dis ? ' disabled' : '') + '>' + icon('refresh') + '<span>刷新</span></button></div>' +
      '</div><p class="page-sub">需求池持续更新' + (S.isBoss ? '；' + esc(bossLabel()) + '可直接新建、编辑、推进与删除。' : '') + '</p></div></div>';
  }

  function reqStatsHTML(stats, blank, disabled) {
    var vals = blank ? { total: '—', doing: '—', accept: '—', done: '—', blocked: '—' } : stats;
    var active = S.req.filters.status;
    function card(key, label, statVal, dotCls, pressed, extraCls) {
      return '<button type="button" class="card req-stat ' + (extraCls || '') + (pressed ? ' is-active' : '') + '" data-act="req-stat" data-stat="' + esc(statVal) + '" data-focus-key="req-stat-' + esc(key) + '" aria-pressed="' + (pressed ? 'true' : 'false') + '"' + (disabled ? ' disabled' : '') + '>' +
        '<span class="req-stat-lbl">' + (dotCls ? '<span class="req-stat-dot ' + dotCls + '" aria-hidden="true"></span>' : '') + esc(label) + '</span>' +
        '<span class="req-stat-num">' + esc(vals[key]) + '</span></button>';
    }
    return '<div class="req-stats" aria-label="需求统计">' +
      card('total', '总需求', 'all', '', active === 'all', 'req-stat-total') +
      card('doing', '进行中', '进行中', 'brand', active === '进行中', 'req-stat-doing') +
      card('accept', '待验收', '待验收', 'rest', active === '待验收', 'req-stat-accept') +
      card('done', '已完成', '已完成', 'ok', active === '已完成', 'req-stat-done') +
      card('blocked', '阻塞', '阻塞', 'accent', active === '阻塞', 'req-stat-blocked') +
      '</div>';
  }
  function reqStatusChipActive(val, current) {
    if (val === 'all') return current === 'all';
    if (val === '待评审/测试/验收') return current === '待评审/测试/验收' || current === '待验收';
    return current === val;
  }
  function reqFilterCardHTML(d, disabled, counts) {
    var f = S.req.filters;
    var projects = d.projects || [];
    var projectChips = '<button type="button" class="req-chip' + (f.project === '' ? ' active' : '') + '" data-act="req-project" data-v="" data-focus-key="req-proj-all" aria-pressed="' + (f.project === '' ? 'true' : 'false') + '"' + (disabled ? ' disabled' : '') + '>全部项目 <span class="req-chip-n">' + esc(counts.all) + '</span></button>' +
      projects.map(function (p, idx) {
        var active = f.project === p.id;
        return '<button type="button" class="req-chip' + (active ? ' active' : '') + '" data-act="req-project" data-v="' + esc(p.id) + '" data-focus-key="req-proj-' + idx + '" aria-pressed="' + (active ? 'true' : 'false') + '"' + (disabled ? ' disabled' : '') + '>' + esc(p.name || p.id) + ' <span class="req-chip-n">' + esc(counts.byProject[p.id] || 0) + '</span></button>';
      }).join('');
    var statusChips = REQ_STATUS_CHIPS.map(function (opt, idx) {
      var active = reqStatusChipActive(opt.v, f.status);
      return '<button type="button" class="req-chip' + (active ? ' active' : '') + '" data-act="req-status" data-v="' + esc(opt.v) + '" data-focus-key="req-status-' + idx + '" aria-pressed="' + (active ? 'true' : 'false') + '"' + (disabled ? ' disabled' : '') + '>' + esc(opt.label) + '</button>';
    }).join('');
    var prioChips = reqPriorityChipsHTML(f.priority, 'req-priority', 'req-prio-', disabled);
    var ownerOpts = reqOwnerOptions(d), catOpts = reqCategoryOptions(d), batchOpts = reqBatchOptions(d);
    var selects = '<label class="req-select-field"><span class="req-select-cap">负责人</span><select class="select req-select" id="reqOwner" data-req-select="owner"' + (disabled ? ' disabled' : '') + '>' + reqSelectOptionsHTML(ownerOpts, f.owner) + '</select></label>' +
      '<label class="req-select-field"><span class="req-select-cap">分类</span><select class="select req-select" id="reqCategory" data-req-select="category"' + (disabled ? ' disabled' : '') + '>' + reqSelectOptionsHTML(catOpts, f.category) + '</select></label>' +
      '<label class="req-select-field"><span class="req-select-cap">批次</span><select class="select req-select" id="reqBatch" data-req-select="batch"' + (disabled ? ' disabled' : '') + '>' + reqSelectOptionsHTML(batchOpts, f.batch) + '</select></label>';
    var rawSearch = f.search || '';
    var hasFilter = reqHasAnyFilter(f);
    var adv = reqAdvFilterCount(f);
    return '<section class="card req-filters" aria-label="筛选条件">' +
      '<div class="req-filter-row"><span class="req-filter-lbl">项目</span><div class="req-chip-scroll req-chips req-chips-project">' + projectChips + '</div></div>' +
      '<div class="req-filter-row"><span class="req-filter-lbl">状态</span><div class="req-chip-scroll req-chips req-chips-status">' + statusChips + '</div></div>' +
      '<div class="req-filter-row req-row-main">' +
        '<span class="req-filter-lbl req-priority-lbl">优先级</span>' +
        '<div class="req-chip-scroll req-chips req-chips-priority req-desktop-only">' + prioChips + '</div>' +
        '<div class="req-selects req-desktop-only">' + selects + '</div>' +
        '<div class="req-search-wrap">' +
          '<span class="req-search-ico" aria-hidden="true">' + icon('search') + '</span>' +
          '<input class="input req-search-input" id="reqSearch" type="text" value="' + esc(rawSearch) + '" placeholder="搜索编号、标题、负责人、关键词…" aria-label="搜索需求" autocomplete="off" enterkeyhint="search"' + (disabled ? ' disabled' : '') + '>' +
          '<button type="button" class="req-search-clear' + (rawSearch ? '' : ' hidden') + '" data-act="req-clear-search" aria-label="清空搜索"' + (disabled ? ' disabled' : '') + '>' + icon('x') + '</button>' +
        '</div>' +
        '<button type="button" class="btn btn-sm req-reset-desktop" data-act="req-reset" data-focus-key="req-reset"' + (disabled || !hasFilter ? ' disabled' : '') + '>重置</button>' +
        '<div class="req-mobile-actions">' +
          '<button type="button" class="btn btn-sm req-sheet-btn" data-act="req-sheet-open" data-focus-key="req-sheet-open" aria-haspopup="dialog"' + (disabled ? ' disabled' : '') + '><span>筛选' + (adv > 0 ? ' · ' + adv : '') + '</span>' + icon('chevDown') + '</button>' +
        '</div>' +
      '</div>' +
    '</section>';
  }
  function reqSkeletonHTML() {
    var one = '<div class="card req-sk-card" aria-hidden="true"><span class="req-sk-line w40"></span><span class="req-sk-line w70"></span><span class="req-sk-line w55"></span></div>';
    return '<div class="req-skeleton" aria-busy="true" aria-label="正在加载需求数据">' + one + one + one + '</div>';
  }
  function reqCardHTML(item, projects) {
    var due = reqDueInfo(item);
    var dueCls = 'req-meta-due', dueFlag = '';
    if (due) {
      if (due.overdueDays > 0) { dueCls += ' is-overdue'; dueFlag = reqDueFlagHTML(due); }
      else if (due.today) { dueCls += ' is-today'; dueFlag = reqDueFlagHTML(due); }
    }
    var dueHtml = due ? '<span class="' + dueCls + '">截止 ' + esc(due.short) + dueFlag + '</span>' : '';
    var dueHtmlMobile = due ? '<span class="' + dueCls + '">截止 ' + esc(due.short) + dueFlag + '</span>' : '';
    var owner = String(item.owner || '').trim();
    var ownerHtml = '<span class="req-meta-owner' + (owner ? '' : ' is-unassigned') + '">· 负责人 ' + esc(owner || '未分配') + '</span>';
    var tags = Array.isArray(item.tags) ? item.tags.filter(function (x) { return x && String(x).trim(); }) : [];
    var tagsHtml = '';
    if (tags.length) {
      var more = tags.length > 2 ? ' +' + (tags.length - 2) : '';
      tagsHtml = '<span class="req-meta-item">标签 ' + esc(tags.slice(0, 2).join('/') + more) + '</span>';
    }
    var summary = String(item.summary || '').trim();
    var blockers = String(item.blockers || '').trim();
    var createdStr = reqTimeText(item.createdAt);
    var startedStr = reqTimeText(item.startedAt);
    var doneStr = item.status === '已完成' ? reqTimeText(item.completedAt) : '';
    var closedStr = item.status === '已取消' ? reqTimeText(item.closedAt) : '';
    var updatedStr = reqTimeText(item.updatedAt);
    var timeHtml = '';
    if (createdStr) timeHtml += '<span class="req-time-item">创建 ' + esc(createdStr) + '</span>';
    if (startedStr) timeHtml += '<span class="req-time-item">开始 ' + esc(startedStr) + '</span>';
    if (doneStr) timeHtml += '<span class="req-time-item">完成 ' + esc(doneStr) + '</span>';
    if (closedStr) timeHtml += '<span class="req-time-item">结束 ' + esc(closedStr) + '</span>';
    if (updatedStr) timeHtml += '<span class="req-time-item req-updated-at">更新 ' + esc(updatedStr) + '</span>';
    var mobileMeta = '<span class="req-mobile-meta"><span>负责人 ' + esc(owner || '未分配') + '</span>' +
      (dueHtmlMobile ? '<span>·</span>' + dueHtmlMobile : '') +
      (item.category ? '<span>· ' + esc(item.category) + '</span>' : '') + '</span>';
    var title = String(item.title || '');
    return '<button type="button" class="card req-card" data-act="req-open" data-id="' + esc(item.id) + '" data-focus-key="req-card-' + esc(item.id) + '">' +
      '<span class="req-card-r1">' +
        '<span class="req-id">' + esc(item.id) + '</span>' +
        reqPriorityChip(item.priority) + reqStatusChip(item.status) +
        '<span class="req-title req-title-desktop" title="' + esc(title) + '">' + esc(title) + '</span>' +
        (item.isMajor ? '<span class="chip-xs req-major">重点</span>' : '') +
        '<span class="req-meta req-meta-desktop">' + dueHtml + ownerHtml + '</span>' +
      '</span>' +
      '<span class="req-title-mobile" title="' + esc(title) + '">' + esc(title) + '</span>' +
      (summary || blockers ? '<span class="req-card-r2">' +
        (summary ? '<span class="req-sum-wrap"><span class="req-sum-prefix">摘要：</span><span class="req-sum" title="' + esc(summary) + '">' + esc(summary) + '</span></span>' : '') +
        (blockers ? '<span class="req-blocker-line"><span class="chip-xs accent">卡点</span><span class="req-blocker-text" title="' + esc(blockers) + '">' + esc(blockers) + '</span></span>' : '') +
      '</span>' : '') +
      '<span class="req-card-r3">' +
        '<span class="req-meta-left">' +
          (item.category ? '<span class="req-meta-item">分类 ' + esc(item.category) + '</span>' : '') +
          tagsHtml +
          (item.batch ? '<span class="req-meta-item">批次 ' + esc(item.batch) + '</span>' : '') +
        '</span>' +
        mobileMeta +
        '<span class="req-meta-right req-time-group">' +
          timeHtml +
          '<span class="req-card-arrow" aria-hidden="true">→</span>' +
        '</span>' +
      '</span>' +
    '</button>';
  }
  function reqGroupHTML(title, items, projects) {
    return '<section class="req-group"><div class="req-group-head"><h2 class="req-group-title">' + esc(title) + '<span class="req-group-n">（' + items.length + '）</span></h2></div>' +
      '<div class="req-cards">' + items.map(function (it) { return reqCardHTML(it, projects); }).join('') + '</div></section>';
  }
  function reqFoldHTML(foldKey, label, items, projects) {
    if (!items.length) return '';
    var open = !!S.req.folds[foldKey];
    return '<div class="req-fold-block">' +
      '<button type="button" class="req-fold" data-act="req-fold" data-fold="' + foldKey + '" data-focus-key="req-fold-' + foldKey + '" aria-expanded="' + (open ? 'true' : 'false') + '"><span>' + esc(label) + '（' + items.length + '）</span>' + icon('chevRight', 'req-fold-chev') + '</button>' +
      (open ? '<div class="req-fold-list">' + items.map(function (it) { return reqCardHTML(it, projects); }).join('') + '</div>' : '') +
      '</div>';
  }
  function reqStaleBarHTML(d) {
    return '<div class="req-notice-bar warn" role="status">' + icon('alert') +
      '<span class="req-notice-text">当前显示上次成功读取的数据（更新于 ' + esc(reqFmtDT(d.updatedAt, false) || '—') + '），最新数据暂时读不到。</span>' +
      '<button type="button" class="btn btn-sm req-notice-btn" data-act="req-retry" data-focus-key="req-retry-stale"' + (S.req.retryLoading ? ' disabled' : '') + '>' + (S.req.retryLoading ? '加载中…' : '重试') + '</button>' +
      '</div>';
  }
  function reqWarningsBarHTML(d) {
    if (!d.warnings.length) return '';
    var open = !!S.req.warningsOpen;
    return '<div class="req-notice-bar req-warn-bar" role="status">' + icon('alert') +
      '<span class="req-notice-text">有 ' + d.warnings.length + ' 条需求数据格式有误，已跳过</span>' +
      '<button type="button" class="btn btn-sm req-notice-btn" data-act="req-warnings-toggle" data-focus-key="req-warn-toggle" aria-expanded="' + (open ? 'true' : 'false') + '">查看</button>' +
      (open ? '<ul class="req-warn-detail">' + d.warnings.map(function (w) { return '<li>' + esc(w) + '</li>'; }).join('') + '</ul>' : '') +
      '</div>';
  }
  // R-406：需求页正文区域（统计/筛选/计数/卡片列表）拆出，30s 自动刷新可只替换 #reqBodyRegion 做增量更新
  function reqBodyRegionHTML(d, unavailable, skeleton) {
    var disabled = skeleton || unavailable;
    var f = S.req.filters;
    var reqs = d.requirements;
    var stats = { total: 0, doing: 0, accept: 0, done: 0, blocked: 0 };
    var counts = { all: 0, byProject: {} };
    if (!disabled) {
      var baseNoStatus = reqFiltered(reqs, f, { skipStatus: true });
      stats.total = baseNoStatus.length;
      stats.doing = baseNoStatus.filter(function (it) { return it.status === '进行中'; }).length;
      stats.accept = baseNoStatus.filter(function (it) { return it.status === '待验收'; }).length;
      stats.done = baseNoStatus.filter(function (it) { return it.status === '已完成'; }).length;
      stats.blocked = baseNoStatus.filter(function (it) { return it.status === '阻塞'; }).length;
      var baseNoProject = reqFiltered(reqs, f, { skipProject: true });
      counts.all = baseNoProject.length;
      (d.projects || []).forEach(function (p) { counts.byProject[p.id] = baseNoProject.filter(function (it) { return it.projectId === p.id; }).length; });
    }
    if (skeleton) return reqStatsHTML(stats, true, true) + reqSkeletonHTML();
    var html = '';
    if (!unavailable && d.stale) html += reqStaleBarHTML(d);
    if (!unavailable && d.ok) html += reqWarningsBarHTML(d);
    html += reqStatsHTML(stats, unavailable, unavailable);
    html += reqFilterCardHTML(d, disabled, counts);
    if (unavailable) {
      html += '<section class="card req-list-card"><div class="empty"><span class="empty-mark">' + icon('alert') + '</span><div class="empty-title">' + esc(REQ_UNAVAILABLE_TITLE) + '</div><p class="empty-text">' + esc(REQ_UNAVAILABLE_TEXT) + '</p>' +
        '<button type="button" class="btn btn-sm" data-act="req-retry" data-focus-key="req-retry-empty"' + (S.req.retryLoading ? ' disabled' : '') + '>' + (S.req.retryLoading ? '加载中…' : '重试') + '</button></div></section>';
      return html;
    }
    var hasFilter = reqHasAnyFilter(f);
    var matched = reqFiltered(reqs, f, {});
    var hasData = reqs.length > 0;
    var foldMode = false, foldVisible = false, active = [], completed = [], cancelled = [];
    var visibleCount = matched.length;
    if (hasData && matched.length) {
      foldMode = f.status === 'all' && !String(f.search || '').trim();
      if (foldMode) {
        active = matched.filter(function (it) { return it.status !== '已完成' && it.status !== '已取消'; });
        completed = matched.filter(function (it) { return it.status === '已完成'; });
        cancelled = matched.filter(function (it) { return it.status === '已取消'; });
        if (!active.length) { foldMode = false; }
        else {
          foldVisible = completed.length > 0 || cancelled.length > 0;
          visibleCount = active.length + (S.req.folds.completed ? completed.length : 0) + (S.req.folds.cancelled ? cancelled.length : 0);
        }
      }
    }
    var countText = foldVisible
      ? ('共 ' + matched.length + ' 条 · 显示 ' + visibleCount + ' 条')
      : ('共 ' + matched.length + ' 条');
    html += '<div class="req-result-row">' +
      '<div class="req-count" id="reqCount" aria-live="polite" aria-atomic="true">' + esc(countText) + '</div>' +
      '<div class="req-result-right">' +
        '<label class="req-sort-field req-desktop-only"><span class="req-select-cap">排序：</span><select class="select req-select req-sort-select" id="reqSort" data-req-select="sort" aria-label="排序">' + reqSortOptionsHTML(f.sort || 'default') + '</select></label>' +
        (hasFilter ? '<button type="button" class="btn btn-ghost btn-sm req-reset-mobile" data-act="req-reset" data-focus-key="req-reset-mobile">重置</button>' : '') +
      '</div>' +
    '</div>';
    if (!hasData) {
      html += '<section class="card req-list-card"><div class="empty"><span class="empty-mark">' + icon('req') + '</span><div class="empty-title">' + esc(REQ_EMPTY_DATA_TITLE) + '</div><p class="empty-text">' + esc(REQ_EMPTY_DATA_TEXT) + '</p></div></section>';
      return html;
    }
    if (!matched.length) {
      html += '<section class="card req-list-card"><div class="empty"><span class="empty-mark">' + icon('search') + '</span><div class="empty-title">' + esc(REQ_NO_RESULT_TITLE) + '</div><p class="empty-text">' + esc(REQ_NO_RESULT_TEXT) + '</p>' +
        '<button type="button" class="btn btn-sm" data-act="req-reset" data-focus-key="req-empty-reset">清除筛选</button></div></section>';
      return html;
    }
    var cmp = reqSortCmp(f.sort || 'default');
    var listHtml = '';
    if (foldMode) {
      var activeSorted = active.slice().sort(cmp);
      var projOrder = (d.projects || []).map(function (p) { return p.id; });
      (activeSorted || []).forEach(function (it) { if (projOrder.indexOf(it.projectId) < 0) projOrder.push(it.projectId); });
      projOrder.forEach(function (pid) {
        var arr = activeSorted.filter(function (it) { return it.projectId === pid; });
        if (arr.length) listHtml += reqGroupHTML(reqProjectName(pid, d.projects), arr, d.projects);
      });
      if (foldVisible) {
        listHtml += '<div class="req-folds">' +
          reqFoldHTML('completed', '已完成', completed.slice().sort(cmp), d.projects) +
          reqFoldHTML('cancelled', '已取消', cancelled.slice().sort(cmp), d.projects) +
          '</div>';
      }
    } else {
      var sorted = matched.slice().sort(cmp);
      var projOrder2 = (d.projects || []).map(function (p) { return p.id; });
      sorted.forEach(function (it) { if (projOrder2.indexOf(it.projectId) < 0) projOrder2.push(it.projectId); });
      projOrder2.forEach(function (pid) {
        var arr = sorted.filter(function (it) { return it.projectId === pid; });
        if (arr.length) listHtml += reqGroupHTML(reqProjectName(pid, d.projects), arr, d.projects);
      });
    }
    html += '<div class="req-list">' + listHtml + '</div>';
    return html;
  }
  function renderRequirementsPage() {
    var d = reqData();
    var skeleton = !S.req.loaded;
    var unavailable = !skeleton && !d.ok && !d.stale;
    return '<div class="req-page">' + reqHeadHTML(skeleton, unavailable, d) + '<div id="reqBodyRegion">' + reqBodyRegionHTML(d, unavailable, skeleton) + '</div></div>';
  }
  // R-406：需求页 30s 自动刷新增量——只替换 #reqBodyRegion（统计/筛选计数/卡片列表）并更新更新时间文本，不整页重绘；滚动/头部/焦点保持
  function reqPatchListRegion() {
    if (S.route && S.route.page !== 'boss-requirements') return false;
    var region = document.getElementById('reqBodyRegion');
    if (!region) return false;
    var d = reqData();
    var skeleton = !S.req.loaded;
    var unavailable = !skeleton && !d.ok && !d.stale;
    var active = document.activeElement;
    var fk = (active && region.contains(active) && active.getAttribute) ? active.getAttribute('data-focus-key') : null;
    var chipScrolls = [];
    region.querySelectorAll('.req-chips').forEach(function (el) { chipScrolls.push(el.scrollLeft); });
    region.innerHTML = reqBodyRegionHTML(d, unavailable, skeleton);
    region.querySelectorAll('.req-chips').forEach(function (el, i) { if (chipScrolls[i]) el.scrollLeft = chipScrolls[i]; });
    if (fk) { var el2 = region.querySelector('[data-focus-key="' + fk + '"]'); if (el2) { try { el2.focus({ preventScroll: true }); } catch (e) { /* noop */ } } }
    return true;
  }
  // ================= R-336 Phase 1 伙伴名册（直读 Cindy）＋只读工作内容＋显示名直改（#/boss/roster） =================
  var HR_C02_TITLE = '确认修改伙伴显示名？';
  var HR_C02_NOTE1 = '保存后，这位伙伴会在 Cindy 的伙伴列表里排到最前（Cindy 按最近更新排序）；改名还会让 TA 的专属会话排到最前，属正常现象。群聊标题与历史消息里的旧称呼保持原样，不会被改写。';
  var HR_C02_NOTE2 = '确认保存后，Cindy 中已打开的窗口可能需要切回/刷新或重启后才显示新内容；运行中的会话可能需要新开会话或重启 Cindy 后生效。';
  var HR_C03_TEXT = '已保存到 Cindy。伙伴列表中该伙伴已按最近更新排到最前；群聊标题与历史消息里的旧称呼保持原样。Cindy 中已打开的窗口可能需要切回/刷新或重启后才显示新内容；运行中的会话可能需要新开会话或重启 Cindy 后生效。';
  var HR_ROLE_RE = /^[\u4e00-\u9fffA-Za-z0-9 +\-/]+$/;
  var HR_ALIAS_RE = /^[A-Za-z]{1,16}$/;
  var HR_COLOR_HEX = { violet: '#8b7bd8', blue: '#5b8fd9', green: '#5aa878', teal: '#4aa8a2', amber: '#d9a441', orange: '#d9824a', red: '#cf5f5f', pink: '#d07fa8', gray: '#9a9a9a', slate: '#7c8798' };

  function hrHasCtrl(s) {
    s = String(s == null ? '' : s);
    for (var i = 0; i < s.length; i++) {
      var c = s.charCodeAt(i);
      if (c < 32 || c === 127 || c === 0x2028 || c === 0x2029) return true;
    }
    return false;
  }
  function hrNormName(s) {
    s = String(s == null ? '' : s);
    try { if (typeof s.normalize === 'function') s = s.normalize('NFKC'); } catch (e) { /* noop */ }
    return s.trim().toLowerCase();
  }
  function hrParseDisplayName(dn) {
    if (typeof dn !== 'string') return null;
    var s = dn.trim();
    if (!s || hrHasCtrl(s)) return null;
    var m = /^([^（）()·\s]+)（([^（）()]+)）$/.exec(s);
    if (!m) return null;
    var parts = m[2].split('·');
    if (parts.length !== 2) return null;
    var role = parts[0].trim(), alias = parts[1].trim();
    if (!role || role.length > 40 || hrHasCtrl(role) || !HR_ROLE_RE.test(role)) return null;
    if (!HR_ALIAS_RE.test(alias)) return null;
    return { name: m[1], role: role, alias: alias };
  }
  function hrStatusObj() { return (S.hr && S.hr.status && typeof S.hr.status === 'object') ? S.hr.status : null; }
  function hrWriteEnabled() { var st = hrStatusObj(); return !!(st && st.write_enabled === true && st.schema_ok !== false && st.cindy_available !== false && !S.hr.statusError); }
  function hrSchemaOk() { var st = hrStatusObj(); return !st || st.schema_ok !== false; }
  function hrRosterData() {
    return (S.hr && S.hr.roster) ? S.hr.roster : { ok: false, source: 'unavailable', stale: false, live_available: false, warning: '', synced_at: '', items: [] };
  }
  function hrNormStatus(res) {
    res = res || {};
    return {
      ok: res.ok !== false,
      write_enabled: res.write_enabled === true,
      write_state: res.write_state || (res.write_enabled === true ? 'enabled' : 'disabled'),
      schema_ok: res.schema_ok !== false,
      schema_reason: typeof res.schema_reason === 'string' ? res.schema_reason : '',
      cindy_available: res.cindy_available !== false,
      roster_source: res.roster_source || '',
      roster_synced_at: res.roster_synced_at || '',
      workitems_synced_at: res.workitems_synced_at || '',
      workitems_stale: res.workitems_stale === true,
      live_available: res.live_available !== false,
      warning: typeof res.warning === 'string' ? res.warning : ''
    };
  }
  function hrNormRoster(res) {
    res = res || {};
    var raw = Array.isArray(res.items) ? res.items : (Array.isArray(res.roster) ? res.roster : (Array.isArray(res.users) ? res.users : []));
    var items = [];
    raw.forEach(function (it) {
      if (!it || typeof it !== 'object') return;
      var uid = String(it.uid || it.id || it.user_id || it.userId || '');
      if (!uid) return;
      var dn = typeof it.display_name === 'string' ? it.display_name : (typeof it.displayName === 'string' ? it.displayName : '');
      var parsed = hrParseDisplayName(dn);
      var pu = null;
      (CONFIG.cur.users || []).forEach(function (x) { if (x && x.id === uid && !pu) pu = x; });
      if (!pu) pu = S.users[uid] || null;
      var name = (typeof it.name === 'string' && it.name) || (parsed && parsed.name) || (pu && pu.name) || dn || uid;
      var role = (typeof it.role === 'string' && it.role) || (parsed && parsed.role) || (pu && pu.role) || '';
      var alias = (typeof it.alias === 'string' && it.alias) || (parsed && parsed.alias) || (pu && pu.alias) || '';
      var statusStr = '';
      if (typeof it.status === 'string') statusStr = it.status;
      else if (typeof it.bot_status === 'string') statusStr = it.bot_status;
      var ver = (it.current_version !== undefined && it.current_version !== null) ? it.current_version : (it.currentVersion !== undefined ? it.currentVersion : it.version);
      items.push({
        uid: uid, bot_id: typeof it.bot_id === 'string' ? it.bot_id : '',
        name: name, alias: alias, role: role,
        dept: (typeof it.dept === 'string' && it.dept) ? it.dept : ((pu && pu.dept) || '—'),
        color: (typeof it.color === 'string' && it.color) ? it.color : ((pu && pu.color) || ''),
        display_name: dn, description: typeof it.description === 'string' ? it.description : '',
        avatar: typeof it.avatar === 'string' ? it.avatar : '',
        avatar_color: typeof it.avatar_color === 'string' ? it.avatar_color : '',
        status: statusStr, current_version: ver,
        perm: typeof it.perm === 'string' ? it.perm : '',
        joinedAt: typeof it.joinedAt === 'string' ? it.joinedAt : (typeof it.joined_at === 'string' ? it.joined_at : ''),
        seatId: String(it.seat || (it.slot && it.slot.slot_id) || ''),
        avatarUrl: (typeof it.avatarUrl === 'string') ? it.avatarUrl : ((typeof it.avatar_url === 'string') ? it.avatar_url : undefined),
        cindyLinked: (typeof it.cindyLinked === 'boolean') ? it.cindyLinked : undefined,
        protection_level: typeof it.protection_level === 'string' ? it.protection_level : '',
        protected_reason: typeof it.protected_reason === 'string' ? it.protected_reason : '',
        is_boss: it.is_boss === true || it.id === 'boss' || it.uid === 'boss',
        live: (it.live && typeof it.live === 'object') ? it.live : null
      });
    });
    return {
      ok: res.ok !== false,
      source: res.source || (res.ok === false ? 'unavailable' : 'cindy'),
      stale: res.stale === true,
      live_available: res.live_available !== false,
      warning: typeof res.warning === 'string' ? res.warning : '',
      synced_at: res.synced_at || '',
      items: items
    };
  }
  function hrNormWork(res) {
    res = res || {};
    var items = [];
    if (Array.isArray(res.items)) {
      res.items.forEach(function (it) { if (it && typeof it === 'object') items.push(it); });
    }
    return {
      ok: res.ok !== false,
      stale: res.stale === true,
      warning: typeof res.warning === 'string' ? res.warning : '',
      synced_at: res.synced_at || '',
      summary: (res.summary && typeof res.summary === 'object') ? res.summary : null,
      items: items,
      next_cursor: res.next_cursor || '',
      has_more: res.has_more === true,
      total: (typeof res.total === 'number') ? res.total : null
    };
  }
  function hrWorkOf(item, liveAvailable) {
    var lv = (item && item.live && typeof item.live === 'object') ? item.live : null;
    if (lv) {
      return normWork({
        status: { label: lv.label || '', cls: lv.cls || '', src: lv.source || lv.src || '', at: lv.at || '' },
        live: lv.live === true, current_work: lv.current_work || null, last_work: lv.last_work || null
      }, liveAvailable);
    }
    if (item && item.status && typeof item.status === 'object') {
      return normWork({
        status: item.status, live: item.live === true || item.status.label === '工作中' || item.status.label === '空闲',
        current_work: item.current_work || null, last_work: item.last_work || null
      }, liveAvailable);
    }
    return normWork({ live: false }, liveAvailable);
  }
  function hrWorkMetaLine(w) {
    if (w.cls === 'working') return workMetaText(w);
    if (w.label === '空闲') return w.src || 'Cindy 当前无运行任务';
    if (w.liveAvailable === false) return '真实工作状态未接入';
    return w.src || '暂无真实工作数据';
  }
  function hrApi(path) {
    return api(path).catch(function (e) {
      if (e && e.status === 401) { return reLogin().then(function () { return api(path); }); }
      throw e;
    });
  }
  function hrRerenderIfHr() { if (S.route && S.route.page === 'boss-roster') render(); }
  function hrFocusRow(uid) {
    if (!uid) return;
    setTimeout(function () {
      try {
        var rows = document.querySelectorAll('.hr-row[data-uid]'); var el = null;
        for (var i = 0; i < rows.length; i++) if (rows[i].getAttribute('data-uid') === String(uid)) { el = rows[i]; break; }
        if (el && el.scrollIntoView) el.scrollIntoView({ block: 'center' });
      } catch (e) { /* noop */ }
    }, 180);
  }
  function hrmFocusRow(uid) {
    if (!uid) return;
    setTimeout(function () {
      try {
        var s = String(uid).replace(/"/g, '\\"');
        var el = document.querySelector('.hrm-page .is-focus[data-uid="' + s + '"]') || document.querySelector('.hrm-page [data-uid="' + s + '"]');
        if (el && el.scrollIntoView) el.scrollIntoView({ block: 'center' });
      } catch (e) { /* noop */ }
    }, 220);
  }

  async function hrLoad(mode) {
    if (S.hr.inFlight) return;
    S.hr.inFlight = true;
    var silent = (mode === 'route' && S.polling);
    if (mode === 'route' || mode === 'initial') { if (!S.hr.loaded) S.hr.loading = true; }
    if (mode === 'manual') S.hr.refreshing = true;
    if (mode === 'retry') S.hr.retrying = true;
    if (!silent) hrRerenderIfHr();
    var stErr = null, roErr = null;
    try {
      var arr = await Promise.all([
        hrApi('/api/cindy/status').catch(function (e) { stErr = e; return null; }),
        hrApi('/api/cindy/roster').catch(function (e) { roErr = e; return null; }),
        api('/api/hr/members?filter=active').catch(function () { return null; })
      ]);
      var _ex = {};
      ((arr[2] && arr[2].members) || []).forEach(function (m) { if (m && (m.id || m.uid)) _ex[m.id || m.uid] = m; });
      S.hr.memberExtras = _ex;
      if (!stErr && arr[0]) { S.hr.status = hrNormStatus(arr[0]); S.hr.statusError = ''; }
      else { S.hr.statusError = (stErr && stErr.message) ? stErr.message : 'Cindy 状态读取失败'; }
      if (!roErr && arr[1]) {
        var nr = hrApplyMemberExtras(_ex, hrNormRoster(arr[1]));
        if (arr[2] && Array.isArray(arr[2].members)) {
          nr.items = (nr.items || []).filter(function (it) { var e = _ex[it.uid]; return !!e && e.active !== false; });
        }
        S.hr.roster = nr;
        if (nr.ok) S.hr.lastGoodRoster = nr;
        S.hr.rosterError = '';
      } else {
        var lg = S.hr.lastGoodRoster;
        S.hr.roster = lg ? {
          ok: false, source: 'cache', stale: true, live_available: lg.live_available,
          warning: '名册读取失败，已显示上次成功读取的数据', synced_at: lg.synced_at, items: lg.items
        } : { ok: false, source: 'unavailable', stale: true, live_available: false, warning: '', synced_at: '', items: [] };
        S.hr.rosterError = (roErr && roErr.message) ? roErr.message : '名册读取失败';
      }
      S.hr.loaded = true;
    } finally {
      S.hr.inFlight = false; S.hr.loading = false; S.hr.refreshing = false; S.hr.retrying = false;
      if (!silent) hrRerenderIfHr();
    }
  }
  async function hrRefresh() {
    await hrLoad(S.hr.loaded ? 'manual' : 'initial');
    if (S.hr.tab === 'work') await hrLoadWork('refresh');
  }
  async function hrLoadWork(mode) {
    if (S.hr.workInFlight) return;
    S.hr.workInFlight = true;
    var isMore = mode === 'more';
    if (!isMore) { S.hr.workLoading = true; S.hr.workError = ''; }
    hrRerenderIfHr();
    try {
      var q = '/api/cindy/workitems?limit=20';
      if (S.hr.workUid) q += '&uid=' + encodeURIComponent(S.hr.workUid);
      if (isMore && S.hr.work && S.hr.work.next_cursor) q += '&cursor=' + encodeURIComponent(S.hr.work.next_cursor);
      var pr = [hrApi(q)];
      if (!isMore) pr.push(hrApi('/api/cindy/status').catch(function () { return null; }));
      var rr = await Promise.all(pr);
      var res = rr[0];
      if (!isMore && rr[1]) { S.hr.status = hrNormStatus(rr[1]); S.hr.statusError = ''; }
      var nw = hrNormWork(res);
      if (isMore && S.hr.work) {
        var seen = {};
        S.hr.work.items.forEach(function (x) { if (x && x.id) seen[x.id] = 1; });
        var merged = S.hr.work.items.slice();
        nw.items.forEach(function (x) { if (!x || !x.id || !seen[x.id]) { if (x && x.id) seen[x.id] = 1; merged.push(x); } });
        nw.items = merged;
        if (!nw.summary) nw.summary = S.hr.work.summary;
      }
      S.hr.work = nw; S.hr.workLoaded = true; S.hr.workError = '';
    } catch (e) {
      S.hr.workError = '工作内容加载失败，请重试';
    } finally {
      S.hr.workInFlight = false; S.hr.workLoading = false;
      hrRerenderIfHr();
    }
  }

  // ---------- 弹窗与编辑交互 ----------
  function hrShowModal(html, kind, focusKey) {
    var root = document.getElementById('modalRoot');
    if (!root) return;
    if (!root.children.length) {
      var trig = document.activeElement;
      if (!trig || trig === document.body) trig = S.modalTrigger;
      S.modalTrigger = (trig && trig !== document.body && typeof trig.focus === 'function') ? trig : null;
      S.modalTriggerKey = (trig && trig.getAttribute && trig.getAttribute('data-focus-key')) || S.modalTriggerKey || '';
    }
    S.modalKind = kind;
    root.innerHTML = html;
    document.body.style.overflow = 'hidden';
    setTimeout(function () {
      var root2 = document.getElementById('modalRoot');
      if (!root2) return;
      var el = null;
      if (focusKey) {
        var list = root2.querySelectorAll('[data-focus-key]');
        for (var i = 0; i < list.length; i++) if (list[i].getAttribute('data-focus-key') === focusKey) { el = list[i]; break; }
      }
      if (!el) el = root2.querySelector('[data-autofocus]') || root2.querySelector('.modal');
      if (el) { try { el.focus({ preventScroll: true }); } catch (e) { /* noop */ } }
    }, 40);
  }
  function hrValidateDisplayName(e) {
    var raw = String(e.value == null ? '' : e.value);
    var val = raw.trim();
    if (!val) return { ok: false, error: '显示名不能为空', value: val };
    if (hrHasCtrl(raw)) return { ok: false, error: '显示名不能包含控制字符或换行', value: val };
    if (val.length > 200) return { ok: false, error: '显示名不能超过 200 字，当前 ' + val.length + ' 字', value: val };
    if (!hrParseDisplayName(val)) return { ok: false, error: '请按「中文名（职位·英文花名）」格式填写', value: val };
    var norm = hrNormName(val);
    var roster = hrRosterData().items || [];
    for (var i = 0; i < roster.length; i++) {
      var u = roster[i];
      if (!u || u.uid === e.uid) continue;
      if (hrNormName(u.display_name) === norm) return { ok: false, error: '与在册伙伴重名，请修改', value: val };
    }
    return { ok: true, error: '', value: val };
  }
  function hrEditModalHTML() {
    var e = S.hr.edit; if (!e) return '';
    var val = hrValidateDisplayName(e);
    var items = hrRosterData().items || [];
    var u = null;
    for (var i = 0; i < items.length; i++) if (items[i] && items[i].uid === e.uid) { u = items[i]; break; }
    var shownErr = e.serverError || (e.touched ? val.error : '');
    var count = String(e.value == null ? '' : e.value).length;
    return '<div class="modal-backdrop hr-sheet-backdrop"><div class="modal hr-modal hr-edit-modal" role="dialog" aria-modal="true" aria-labelledby="hrEditTitle" tabindex="-1">' +
      '<div class="modal-head hr-modal-head"><div><div class="modal-title" id="hrEditTitle">编辑显示名</div><div class="modal-sub">仅修改该伙伴在 Cindy 名册中的显示名；其余字段只读。</div></div>' +
      '<button type="button" class="modal-x" data-act="hr-edit-cancel" data-focus-key="hr-edit-x" aria-label="关闭">' + icon('x') + '</button></div>' +
      '<div class="modal-body hr-edit-body">' +
        '<div class="hr-edit-obj">' + (u ? hrAvatarHTML(u, true) : '') + '<span class="hr-edit-obj-name">' + esc(e.original) + '</span></div>' +
        '<div class="field hr-field' + (shownErr ? ' has-error' : '') + '"><div class="hr-field-top"><label for="hrFieldDisplayName">显示名 <span class="hr-req">*</span></label><span class="hr-count" id="hrNameCount">' + count + '/200</span></div>' +
          '<input class="input" id="hrFieldDisplayName" data-hr-field="display" data-focus-key="hr-display-name" type="text" value="' + esc(e.value) + '" maxlength="200" autocomplete="off" spellcheck="false">' +
          '<div class="hr-hint">按「中文名（职位·英文花名）」填写，如：成员甲（产品经理·Alex）</div>' +
          '<div class="hr-err' + (shownErr ? ' show' : '') + '" id="hrErrDisplay" role="alert"><span class="hr-err-ico" aria-hidden="true">!</span><span id="hrErrDisplayTxt">' + esc(shownErr) + '</span></div>' +
        '</div>' +
        '<div class="hr-preview" aria-live="polite"><div class="hr-preview-row"><span class="hr-edit-cap">修改前</span><span class="hr-preview-old" id="hrPreviewOld">' + esc(e.original) + '</span></div><div class="hr-preview-row"><span class="hr-edit-cap">修改后</span><span class="hr-preview-new" id="hrPreviewNew">' + esc(val.value || '—') + '</span></div></div>' +
      '</div>' +
      '<div class="modal-foot hr-modal-foot"><button type="button" class="btn" data-act="hr-edit-cancel" data-focus-key="hr-edit-cancel" data-autofocus="1">取消</button><button type="button" class="btn btn-primary" id="hrEditNextBtn" data-act="hr-edit-next" data-focus-key="hr-edit-next"' + (val.ok && !e.serverError ? '' : ' disabled') + '>下一步：确认</button></div>' +
    '</div></div>';
  }
  function hrConfirmModalHTML() {
    var c = S.hr.confirm; if (!c) return '';
    var isConflict = c.errorCode === 'roster_version_conflict';
    return '<div class="modal-backdrop hr-sheet-backdrop"><div class="modal hr-modal hr-confirm-modal" role="dialog" aria-modal="true" aria-labelledby="hrConfirmTitle" tabindex="-1">' +
      '<div class="modal-head hr-modal-head"><div><div class="modal-title" id="hrConfirmTitle">' + esc(HR_C02_TITLE) + '</div></div>' +
      '<button type="button" class="modal-x" data-act="hr-confirm-cancel" data-focus-key="hr-confirm-x" aria-label="关闭"' + (c.busy ? ' disabled' : '') + '>' + icon('x') + '</button></div>' +
      '<div class="modal-body hr-confirm-body">' +
        '<div class="hr-confirm-change">将「' + esc(c.oldName) + '」改为「' + esc(c.newName) + '」（写入 Cindy 名册）</div>' +
        '<div class="hr-confirm-note"><p class="hr-note-one">' + esc(HR_C02_NOTE1) + '</p><p class="hr-note-two">' + esc(HR_C02_NOTE2) + '</p></div>' +
        (c.error ? '<div class="hr-confirm-err" role="alert"><div class="hr-confirm-err-txt">' + esc(c.error) + '</div>' + (isConflict ? '<button type="button" class="btn btn-sm" data-act="hr-confirm-refresh" data-focus-key="hr-confirm-refresh">刷新名册</button>' : '') + '</div>' : '') +
      '</div>' +
      '<div class="modal-foot hr-modal-foot"><button type="button" class="btn" data-act="hr-confirm-cancel" data-focus-key="hr-confirm-cancel" data-autofocus="1"' + (c.busy ? ' disabled' : '') + '>取消</button>' +
      '<button type="button" class="btn btn-primary" data-act="hr-confirm-save" data-focus-key="hr-confirm-save"' + (c.busy || isConflict ? ' disabled' : '') + (c.busy ? ' aria-busy="true"' : '') + '>' + (c.busy ? '正在保存…' : '确认保存') + '</button></div>' +
    '</div></div>';
  }
  function hrUpdateEditUI() {
    var e = S.hr.edit; if (!e) return;
    var val = hrValidateDisplayName(e);
    var shownErr = e.serverError || (e.touched ? val.error : '');
    var errBox = document.getElementById('hrErrDisplay');
    if (errBox) errBox.classList.toggle('show', !!shownErr);
    var errTxt = document.getElementById('hrErrDisplayTxt'); if (errTxt) errTxt.textContent = shownErr || '';
    var inp = document.getElementById('hrFieldDisplayName');
    if (inp && inp.parentNode) inp.parentNode.classList.toggle('has-error', !!shownErr);
    var cnt = document.getElementById('hrNameCount'); if (cnt) cnt.textContent = String(e.value == null ? '' : e.value).length + '/200';
    var pv = document.getElementById('hrPreviewNew'); if (pv) pv.textContent = val.value || '—';
    var btn = document.getElementById('hrEditNextBtn'); if (btn) btn.disabled = !val.ok || !!e.serverError;
  }
  function hrOnEditInput(val) {
    var e = S.hr.edit; if (!e) return;
    e.value = val; e.serverError = '';
    clearTimeout(e.timer);
    if (!e.touched) {
      e.timer = setTimeout(function () { if (S.hr.edit) { S.hr.edit.touched = true; hrUpdateEditUI(); } }, 300);
    }
    hrUpdateEditUI();
  }
  function hrOnEditBlur() {
    var e = S.hr.edit; if (!e) return;
    clearTimeout(e.timer);
    e.touched = true;
    hrUpdateEditUI();
  }
  function hrOpenEdit(uid) {
    if (!hrWriteEnabled()) { notifyWarn('Cindy 写入暂未开放（当前仅只读展示）'); return; }
    var items = hrRosterData().items || [];
    var u = null;
    for (var i = 0; i < items.length; i++) if (items[i] && items[i].uid === uid) { u = items[i]; break; }
    if (!u) { notifyWarn('未找到该伙伴，请刷新名册后重试'); return; }
    if (u.current_version === undefined || u.current_version === null || u.current_version === '') { notifyWarn('缺少名册版本，暂时无法修改，请刷新名册后重试'); return; }
    S.hr.edit = { uid: u.uid, original: u.display_name || '', value: u.display_name || '', version: u.current_version, touched: false, timer: null, serverError: '' };
    S.hr.confirm = null;
    hrShowModal(hrEditModalHTML(), 'hr-edit', 'hr-edit-cancel');
  }
  function hrEditNext() {
    var e = S.hr.edit; if (!e) return;
    var val = hrValidateDisplayName(e);
    if (!val.ok || e.serverError) {
      e.touched = true;
      hrUpdateEditUI();
      var inp = document.getElementById('hrFieldDisplayName');
      if (inp) { try { inp.focus(); } catch (err) { /* noop */ } }
      return;
    }
    S.hr.confirm = { uid: e.uid, oldName: e.original, newName: val.value, version: e.version, busy: false, error: '', errorCode: '' };
    hrShowModal(hrConfirmModalHTML(), 'hr-confirm', 'hr-confirm-cancel');
  }
  function hrApplyDisplayNameLocal(uid, newName, version) {
    var p = hrParseDisplayName(newName);
    function patch(list) {
      (list || []).forEach(function (u) {
        if (!u || u.uid !== uid) return;
        u.display_name = newName;
        if (version !== undefined && version !== null) u.current_version = version;
        if (p) { u.name = p.name; u.role = p.role; u.alias = p.alias; }
      });
    }
    if (S.hr.roster) patch(S.hr.roster.items);
    if (S.hr.lastGoodRoster) patch(S.hr.lastGoodRoster.items);
  }
  async function hrConfirmSave() {
    var c = S.hr.confirm; if (!c || c.busy) return;
    c.busy = true; c.error = ''; c.errorCode = '';
    S.modalBusy = true;
    hrShowModal(hrConfirmModalHTML(), 'hr-confirm', 'hr-confirm-save');
    try {
      var r = await api('/api/cindy/roster/' + encodeURIComponent(c.uid) + '/display_name', {
        method: 'POST', body: { displayName: c.newName, expectedVersion: c.version, confirm: true }
      });
      var savedName = (r && typeof r.displayName === 'string' && r.displayName) ? r.displayName : c.newName;
      var savedVer = (r && r.version !== undefined) ? r.version : undefined;
      hrApplyDisplayNameLocal(c.uid, savedName, savedVer);
      S.hr.savedNotice = { uid: c.uid, displayName: savedName, at: Date.now() };
      S.hr.edit = null; S.hr.confirm = null;
      S.modalBusy = false;
      closeModal();
      notify(HR_C03_TEXT, 6000);
      S.hr.tab = 'roster';
      render();
      hrLoad('post-save');
    } catch (e) {
      c.busy = false; S.modalBusy = false;
      var data = (e && e.data) || {};
      c.errorCode = (e && e.code) || data.code || '';
      var status = (e && e.status) || 0;
      if (status === 400) {
        var fields = Array.isArray(data.fields) ? data.fields : [];
        var msg = '';
        fields.forEach(function (x) { if (x && x.message) msg += (msg ? '；' : '') + String(x.message); });
        if (!msg) msg = (e && e.message) ? e.message : '显示名校验未通过，请修改后重试';
        if (c.errorCode === 'display_name_invalid_format') msg = '请按「中文名（职位·英文花名）」格式填写';
        if (c.errorCode === 'display_name_duplicate') msg = '与在册伙伴重名，请修改';
        if (c.errorCode === 'display_name_empty') msg = '显示名不能为空';
        if (c.errorCode === 'display_name_too_long') msg = '显示名不能超过 200 字';
        c.error = '';
        var ed = S.hr.edit;
        if (ed) {
          ed.serverError = msg; ed.touched = true; ed.value = c.newName;
        }
        S.hr.confirm = null;
        hrShowModal(hrEditModalHTML(), 'hr-edit', 'hr-display-name');
        notifyWarn(msg);
        return;
      }
      var msg2 = '';
      if (c.errorCode === 'roster_version_conflict' || status === 409) {
        c.errorCode = 'roster_version_conflict';
        msg2 = '名册已被更新，请刷新后重试';
      } else if (c.errorCode === 'cindy_write_disabled') {
        msg2 = 'Cindy 写入暂未开放（仅只读展示），本次未写入。';
        hrLoad('manual');
      } else if (c.errorCode === 'forbidden' || status === 403) {
        msg2 = '无权限修改名册。';
      } else if (c.errorCode === 'cindy_busy') {
        msg2 = 'Cindy 正在忙，请稍后再试';
      } else if (c.errorCode === 'cindy_schema_mismatch') {
        msg2 = 'Cindy 数据暂不可用，已暂停写入；请联系管理员';
        hrLoad('manual');
      } else if (c.errorCode === 'cindy_unavailable') {
        msg2 = 'Cindy 数据暂不可用，请稍后重试或联系管理员';
      } else if (c.errorCode === 'roster_not_found') {
        msg2 = '伙伴不存在或未同步到名册，请刷新名册后重试';
      } else {
        msg2 = '保存失败，请重试';
      }
      c.error = msg2;
      hrShowModal(hrConfirmModalHTML(), 'hr-confirm', c.errorCode === 'roster_version_conflict' ? 'hr-confirm-refresh' : 'hr-confirm-save');
      notifyWarn(msg2);
    }
  }
  async function hrConfirmRefresh() {
    S.hr.confirm = null; S.hr.edit = null;
    closeModal();
    notify('已刷新名册，请确认最新显示名后重试');
    await hrLoad('manual');
    render();
  }
  function hrWorkOpenDetail(idx) {
    var items = (S.hr.work && S.hr.work.items) || [];
    var item = items[idx];
    if (!item) return;
    S.hr.workDetail = item;
    hrShowModal(hrWorkDetailHTML(item), 'hr-work-detail', 'hr-work-detail-close');
  }
  function hrSwitchTab(tab) {
    var t = tab === 'work' ? 'work' : 'roster';
    if (S.hr.tab === t) return;
    S.hr.tab = t;
    render();
    if (t === 'work' && !S.hr.workLoaded && !S.hr.workInFlight) hrLoadWork('initial');
  }
  function hrChangeWorkUid(val) {
    S.hr.workUid = val || '';
    S.hr.work = null; S.hr.workLoaded = false; S.hr.workError = '';
    render();
    hrLoadWork('initial');
  }

  // ---------- 渲染 ----------
  function hrAvatarHTML(u, sm) {
    var uid = String((u && (u.uid || u.id)) || '');
    var _hasAv2 = !!(u && ((typeof u.avatarUrl === 'string') || (typeof u.avatar_url === 'string')));
    var _avUrl2 = String((u && (u.avatarUrl || u.avatar_url)) || '');
    if (uid && uid !== 'boss' && !(u && u.is_boss) && !(_hasAv2 && !_avUrl2)) {
      var _src2 = _avUrl2 || ('/assets/avatars/' + encodeURIComponent(uid) + '.jpg');
      return '<span class="hr-av hr-av-photo' + (sm ? ' hr-av-sm' : '') + '" aria-hidden="true"><span class="av-sil">' + SILHOUETTE_SVG + '</span>' +
        '<img src="' + esc(_src2) + '" alt="" loading="lazy" onerror="this.parentNode.classList.add(\'av-fallback\'); this.remove()"></span>';
    }
    var av = String((u && u.avatar) || '');
    var glyph = '';
    if (av && av.length <= 4 && av.indexOf(':') < 0 && av.indexOf('/') < 0) glyph = av;
    else glyph = String((u && (u.name || u.display_name)) || '?').trim().charAt(0) || '?';
    var bg = '';
    var tok = String((u && u.avatar_color) || '').toLowerCase();
    if (HR_COLOR_HEX[tok]) bg = ' style="background:' + HR_COLOR_HEX[tok] + '"';
    else if (u && /^#[0-9a-fA-F]{3,8}$/.test(String(u.color || ''))) bg = ' style="background:' + esc(u.color) + '"';
    return '<span class="hr-av' + (sm ? ' hr-av-sm' : '') + '"' + bg + ' aria-hidden="true">' + esc(glyph) + '</span>';
  }
  // ================= R-354 成员管理（F1 新增/编辑/停用 + F4 头像上传 + F3 刷新同步） 2026-12-17 =================
  function hrApplyMemberExtras(ex, ro) {
    ex = ex || {};
    (ro.items || []).forEach(function (it) {
      var e = ex[it.uid]; if (!e) return;
      if (e.perm) it.perm = e.perm;
      if (e.joinedAt) it.joinedAt = e.joinedAt;
      if (e.seat !== undefined && e.seat !== null) it.seatId = String(e.seat || '');
      else if (e.slot && e.slot.slot_id) it.seatId = it.seatId || String(e.slot.slot_id);
      if (typeof e.avatarUrl === 'string' || typeof e.avatar_url === 'string') it.avatarUrl = String(e.avatarUrl || e.avatar_url || '');
      if (typeof e.cindyLinked === 'boolean') it.cindyLinked = e.cindyLinked;
      if (e.protection_level) it.protection_level = e.protection_level;
      if (e.protected_reason) it.protected_reason = e.protected_reason;
      if (e.is_boss) it.is_boss = true;
    });
    var have = {}; (ro.items || []).forEach(function (it) { have[it.uid] = 1; });
    Object.keys(ex).forEach(function (uid) {
      var e = ex[uid]; if (!e || have[uid] || e.active === false) return;
      ro.items.push({
        uid: uid, bot_id: '', name: e.name || uid, alias: e.alias || '', role: e.role || '',
        dept: e.dept || '未分配', color: e.color || '', display_name: e.name || uid, description: e.description || '',
        avatar: '', avatar_color: '', status: '', current_version: (e.current_version !== undefined && e.current_version !== null) ? e.current_version : '',
        perm: e.perm || '', joinedAt: e.joinedAt || '', seatId: String(e.seat || (e.slot && e.slot.slot_id) || ''),
        avatarUrl: String(e.avatarUrl || e.avatar_url || ''), cindyLinked: (typeof e.cindyLinked === 'boolean') ? e.cindyLinked : false,
        protection_level: e.protection_level || '', protected_reason: e.protected_reason || '', is_boss: !!e.is_boss, live: null
      });
    });
    return ro;
  }
  function hrMb() { if (!S.hr.mb) S.hr.mb = { detail: '', form: null, deact: null, err: '' }; return S.hr.mb; }
  function hrFindRosterItem(uid) { var items = hrRosterData().items || []; for (var i = 0; i < items.length; i++) if (items[i] && items[i].uid === uid) return items[i]; return null; }
  function hrMbIsBoss(u) { return !!(u && (u.is_boss || u.uid === 'boss')); }
  function hrPermLabel(u) {
    if (hrMbIsBoss(u)) return '负责人';
    var p = String((u && u.perm) || '') || 'partner';
    var map = hrRoleLabelMap();
    if (map && map[p]) return map[p];
    return p === 'hrbp' ? 'HRBP' : (p === 'governor' ? '治理员' : (p === 'partner' ? '伙伴' : p));
  }
  function hrPermValue(u) { if (hrMbIsBoss(u)) return 'boss'; var p = String((u && u.perm) || ''); return p || 'partner'; }
  function hrMbProtLevel(u) { if (!u) return ''; if (u.protection_level === 'hard') return '硬锁'; if (u.protection_level === 'secondary') return '二级保护'; return ''; }
  function hrMbProtected(u) { if (!u) return ''; if (hrMbIsBoss(u)) return '负责人不可停用'; return ''; }
  function hrMbDeptOptions(cur) {
    var dm = hrDictModel(); var dl = hrDictLists();
    if (dm && dl.loaded) { try { return dm.memberDeptOptions(dl.depts, cur); } catch (e) { /* fallback */ } }
    var list = ['未分配'];
    ((CONFIG.cur && CONFIG.cur.depts) || []).forEach(function (d) { var n = (d && (d.name || d)) ? String(d.name || d) : ''; if (n && list.indexOf(n) < 0) list.push(n); });
    var c = String(cur || '').trim(); if (c && list.indexOf(c) < 0) list.push(c);
    return list;
  }
  function hrMbDetailModalHTML(u) {
    var p = hrMbProtected(u);
    var w = hrWorkOf(u, hrRosterData().live_available !== false);
    var canOp = S.isBoss;
    function kv(k, v) { return '<div class="mb-kv"><span class="mb-k">' + esc(k) + '</span><span class="mb-v">' + v + '</span></div>'; }
    var rows =
      kv('姓名', esc(u.name || '—')) + kv('显示名', esc(u.display_name || u.name || '—')) +
      kv('职位', esc(u.role || '—')) + kv('花名', esc(u.alias || '—')) +
      kv('部门', esc(u.dept || '未分配')) + kv('工位号', esc(u.seatId || '自动分配')) +
      kv('角色', esc(hrPermLabel(u))) + kv('入职日期', esc(u.joinedAt || '—')) +
      kv('状态', '<span class="chip-xs hrm-chip-ok">在岗</span>') +
      kv('实时状态', workPillHTML(w)) +
      kv('Cindy 绑定', u.cindyLinked === false ? '<span class="chip-xs">未绑定（本地成员）</span>' : ((u.uid && u.uid !== 'boss') ? '<span class="chip-xs brand">已绑定</span>' : '—')) +
      ((u.current_version !== undefined && u.current_version !== null && u.current_version !== '') ? kv('名册版本', 'v' + esc(String(u.current_version))) : '');
    return '<div class="modal-backdrop hr-sheet-backdrop"><div class="modal hr-modal mb-modal mb-detail-modal" role="dialog" aria-modal="true" aria-labelledby="mbDetailTitle" tabindex="-1">' +
      '<div class="modal-head hr-modal-head"><div class="mb-head-main">' + hrAvatarHTML(u, false) +
        '<div class="mb-head-txt"><div class="modal-title" id="mbDetailTitle">' + esc(u.display_name || u.name || '成员详情') + '</div>' +
        '<div class="modal-sub">' + esc(hrPermLabel(u) + ' · ' + (u.dept || '未分配')) + '</div></div></div>' +
      '<button type="button" class="modal-x" data-act="mb-close" data-focus-key="mb-close" aria-label="关闭">' + icon('x') + '</button></div>' +
      '<div class="modal-body mb-body"><div class="mb-kv-grid">' + rows + '</div>' + (p ? '<div class="mb-prot-note">' + icon('lock', 'ico-sm') + '<span>' + esc(p) + '</span></div>' : '') + '</div>' +
      '<div class="modal-foot hr-modal-foot mb-foot">' +
        '<button type="button" class="btn" data-act="mb-close" data-focus-key="mb-close-foot">关闭</button>' +
      '</div></div></div>';
  }
  async function hrOpenDetail(uid) {
    var u = hrFindRosterItem(uid);
    if (!u) { notifyWarn('未找到该成员，请刷新名册后重试'); return; }
    if (S.isBoss) { try { await hrDictLoad(false); } catch (e0) { /* optional */ } u = hrFindRosterItem(uid) || u; }
    hrMb().detail = uid; hrMb().form = null; hrMb().deact = null; hrMb().err = '';
    hrShowModal(hrMbDetailModalHTML(u), 'mb-detail', 'mb-close');
  }
  function hrMbCloseAll() { S.hr.mb = { detail: '', form: null, deact: null, err: '' }; closeModal(); }
  function hrFormModalHTML() {
    var f = hrMb().form; if (!f) return '';
    var errs = f.errFields || {};
    var busy = !!f.busy;
    var dis = busy ? ' disabled' : '';
    function ferr(k) { return '<div class="mb-ferr" id="mbErr-' + k + '" role="alert">' + (errs[k] ? esc(errs[k]) : '') + '</div>'; }
    var depts = hrMbDeptOptions(f.dept);
    var deptOpts = depts.map(function (d) { return '<option value="' + esc(d) + '"' + (d === (f.dept || '未分配') ? ' selected' : '') + '>' + esc(d) + '</option>'; }).join('');
    var seatOpts = '<option value=""' + (!f.seat ? ' selected' : '') + '>自动分配（按部门占空位）</option>' + (f.seat ? '<option value="' + esc(f.seat) + '" selected>' + esc(f.seat) + '（当前）</option>' : '');
    var permControl;
    if (f.mode === 'edit' && f.isBossRow) {
      permControl = '<input class="input mb-readonly" id="mbFPerm" type="text" value="负责人 · 不可修改" readonly aria-readonly="true" title="负责人不可修改角色">';
    } else {
      var _dm = hrDictModel(); var _dl = hrDictLists();
      var _ropts = _dm ? _dm.memberRoleOptions(_dl.roles, f.perm || 'partner', f.permLabel || '') : [{ code: 'partner', label: '伙伴' }, { code: 'hrbp', label: 'HRBP' }, { code: 'governor', label: '治理员' }];
      var _curPerm = f.perm || 'partner'; var _hasCur = false;
      for (var _ri = 0; _ri < _ropts.length; _ri++) if (_ropts[_ri].code === _curPerm) _hasCur = true;
      if (!_hasCur) _ropts.push({ code: _curPerm, label: f.permLabel || _curPerm, custom: true });
      permControl = '<select class="select" id="mbFPerm" data-mb-field="perm"' + dis + '>' +
        _ropts.map(function (o) { return '<option value="' + esc(o.code) + '"' + (o.code === _curPerm ? ' selected' : '') + '>' + esc(o.label) + '</option>'; }).join('') + '</select>';
    }
    var avPreview = hrAvatarHTML({ uid: f.uid, name: f.name || '', is_boss: f.isBossRow, avatarUrl: f.avatarUrl || '' }, false);
    var avActions = '';
    if (f.mode === 'edit' && f.uid) {
      avActions = '<div class="mb-avatar-acts">' +
        '<input type="file" id="mbAvatarFile" accept="image/png,image/jpeg,image/webp" hidden>' +
        '<button type="button" class="btn btn-soft btn-sm" data-act="mb-avatar-pick" data-focus-key="mb-avatar-pick"' + dis + '>' + (f.avatarBusy ? '上传中…' : '上传头像') + '</button>' +
        (f.avatarUrl ? '<button type="button" class="btn btn-ghost btn-sm" data-act="mb-avatar-clear" data-focus-key="mb-avatar-clear" title="恢复占位（仅本地显示，不改 Cindy 头像；Cindy 之后更新头像会同步回来）"' + dis + '>恢复占位</button>' : '') +
        '</div>' + (f.avatarUrl ? '<div class="mb-hint" id="mbAvatarNote">恢复占位（仅本地显示，不改 Cindy 头像；Cindy 之后更新头像会同步回来）</div>' : '');
    }
    var avHint = f.mode === 'edit' ? 'JPG / PNG / WebP，≤2MB；上传即保存并尝试写回 Cindy。' : '保存成员后可上传头像；未上传时显示占位头像。';
    var topErr = hrMb().err ? '<div class="mb-alert form-error show" role="alert">' + esc(hrMb().err) + '</div>' : '';
    var title = f.mode === 'new' ? '新增成员' : '编辑成员';
    var sub = f.mode === 'new' ? '新成员保存在本地配置（未绑定 Cindy bot）' : '保存后尝试写回 Cindy 名册（Cindy 未同步时本地已保存）';
    var body = topErr +
      '<div class="mb-form">' +
        '<div class="mb-field"><label for="mbFName">姓名 <span class="mb-req">*</span></label><input class="input" id="mbFName" data-mb-field="name" type="text" maxlength="20" value="' + esc(f.name || '') + '" autocomplete="off"' + dis + '>' + ferr('name') + '</div>' +
        '<div class="mb-field"><label for="mbFRole">职位 <span class="mb-req">*</span></label><input class="input" id="mbFRole" data-mb-field="role" type="text" maxlength="40" value="' + esc(f.role || '') + '" placeholder="如：产品经理" autocomplete="off"' + dis + '>' + ferr('role') + '</div>' +
        '<div class="mb-field"><label for="mbFAlias">花名（选填）</label><input class="input" id="mbFAlias" data-mb-field="alias" type="text" maxlength="20" value="' + esc(f.alias || '') + '" placeholder="如 Alex" autocomplete="off"' + dis + '>' + '<div class="mb-hint" id="mbFAliasHint">英文 1–16 位可同步 Cindy；其他仅本地</div>' + ferr('alias') + '</div>' +
        '<div class="mb-field"><label for="mbFDept">部门</label><input class="input" id="mbFDept" data-mb-field="dept" type="text" maxlength="20" list="mbFDeptList" value="' + esc(f.dept || '未分配') + '" placeholder="选择或输入部门" autocomplete="off"' + dis + '><datalist id="mbFDeptList">' + depts.map(function (d) { return '<option value="' + esc(d) + '"></option>'; }).join('') + '</datalist>' + ferr('dept') + '</div>' +
        '<div class="mb-field"><label for="mbFSeat">工位号</label><select class="select" id="mbFSeat" data-mb-field="seat"' + dis + '>' + seatOpts + '</select>' + ferr('seat') + '</div>' +
        '<div class="mb-field"><label for="mbFPerm">角色</label>' + permControl + ferr('perm') + '</div>' +
        '<div class="mb-field"><label for="mbFJoined">入职日期</label><input class="input" id="mbFJoined" data-mb-field="joinedAt" type="date" value="' + esc(f.joinedAt || '') + '"' + dis + '>' + ferr('joinedAt') + '</div>' +
        '<div class="mb-field mb-span"><label>头像</label><div class="mb-avatar-row">' + avPreview + '<div class="mb-avatar-main">' + avActions + '<div class="mb-hint">' + avHint + '</div></div></div>' + ferr('avatar') + '</div>' +
      '</div>';
    return '<div class="modal-backdrop hr-sheet-backdrop"><div class="modal hr-modal mb-modal mb-form-modal" role="dialog" aria-modal="true" aria-labelledby="mbFormTitle" tabindex="-1">' +
      '<div class="modal-head hr-modal-head"><div><div class="modal-title" id="mbFormTitle">' + esc(title) + '</div><div class="modal-sub">' + esc(sub) + '</div></div>' +
      '<button type="button" class="modal-x" data-act="mb-form-cancel" data-focus-key="mb-form-x" aria-label="关闭"' + dis + '>' + icon('x') + '</button></div>' +
      '<div class="modal-body mb-body mb-form-body">' + body + '</div>' +
      '<div class="modal-foot hr-modal-foot mb-foot"><button type="button" class="btn" data-act="mb-form-cancel" data-focus-key="mb-form-cancel"' + dis + '>取消</button>' +
        '<button type="button" class="btn btn-primary" data-act="mb-form-save" data-focus-key="mb-form-save"' + (busy ? ' disabled aria-busy="true"' : '') + '>' + (busy ? '保存中…' : (f.mode === 'new' ? '创建成员' : '保存修改')) + '</button></div>' +
      '</div></div>';
  }
  function hrMbPaintForm() {
    var root = document.getElementById('modalRoot');
    if (!root || !root.querySelector('.mb-form-modal')) return;
    root.innerHTML = hrFormModalHTML();
  }
  async function hrOpenForm(mode, uid) {
    if (!S.isBoss) return;
    try { await hrDictLoad(false); } catch (e0) { /* optional */ }
    var f;
    if (mode === 'new') {
      f = { mode: 'new', uid: '', name: '', role: '', alias: '', dept: '未分配', seat: '', perm: 'partner', permLabel: '', joinedAt: '', avatarUrl: '', isBossRow: false, busy: false, avatarBusy: false, errFields: {} };
    } else {
      var u = hrFindRosterItem(uid);
      if (!u) { notifyWarn('未找到该成员，请刷新名册后重试'); return; }
      f = { mode: 'edit', uid: u.uid, name: u.name || '', role: u.role || '', alias: u.alias || '', dept: (u.dept && u.dept !== '—') ? u.dept : '未分配', seat: u.seatId || '', perm: hrPermValue(u), permLabel: hrPermLabel(u), joinedAt: u.joinedAt || '', avatarUrl: u.avatarUrl || '', isBossRow: hrMbIsBoss(u), busy: false, avatarBusy: false, errFields: {} };
    }
    S.hr.mb = { detail: '', form: f, deact: null, err: '' };
    hrShowModal(hrFormModalHTML(), 'mb-form', 'mbFName');
  }
  function hrMbReadForm() {
    var f = hrMb().form; if (!f) return null;
    function v(id) { var el = document.getElementById(id); return el ? el.value : undefined; }
    var n = v('mbFName'); if (n !== undefined) f.name = n;
    var r = v('mbFRole'); if (r !== undefined) f.role = r;
    var a = v('mbFAlias'); if (a !== undefined) f.alias = a;
    var d = v('mbFDept'); if (d !== undefined) f.dept = d;
    var s = v('mbFSeat'); if (s !== undefined) f.seat = s;
    var p = v('mbFPerm'); if (p !== undefined && !(f.mode === 'edit' && f.isBossRow)) f.perm = p;
    var j = v('mbFJoined'); if (j !== undefined) f.joinedAt = j;
    return f;
  }
  function hrMbValidate(f) {
    var errs = {};
    var name = String(f.name || '').trim(), role = String(f.role || '').trim(), alias = String(f.alias || '').trim(), dept = String(f.dept || '').trim() || '未分配', joined = String(f.joinedAt || '').trim();
    if (!name) errs.name = '请填写姓名'; else if (name.length > 20) errs.name = '姓名不超过 20 字';
    if (!role) errs.role = '请填写职位'; else if (role.length > 40) errs.role = '职位不超过 40 字';
    else if (!/^[一-鿿A-Za-z0-9 +\-/]+$/.test(role)) errs.role = '职位仅支持中文、英文、数字及空格 + - /';
    if (alias.length > 20) errs.alias = '花名不超过 20 字';
    if (dept.length > 20) errs.dept = '部门不超过 20 字';
    if (joined && !/^\d{4}-\d{2}-\d{2}$/.test(joined)) errs.joinedAt = '日期格式 YYYY-MM-DD';
    if (!errs.name) {
      var items = hrRosterData().items || [];
      for (var i = 0; i < items.length; i++) {
        var it = items[i]; if (!it || (f.mode === 'edit' && it.uid === f.uid)) continue;
        if (String(it.name || '').trim() && String(it.name || '').trim() === name) { errs.name = '与在册成员重名，请修改'; break; }
      }
    }
    return errs;
  }
  function hrMbOnField(t) {
    var f = hrMb().form; if (!f) return;
    var k = t.getAttribute('data-mb-field'); if (!k) return;
    f[k] = t.value;
    if (f.errFields && f.errFields[k]) {
      delete f.errFields[k];
      var el = document.getElementById('mbErr-' + k); if (el) { el.textContent = ''; }
      var fld = t.closest ? t.closest('.mb-field') : null; if (fld) fld.classList.remove('has-error');
    }
  }
  function hrCindySkipText(reason) { var m = { cindy_not_linked: '成员未绑定 Cindy，未同步', alias_not_latin: '花名非英文，Cindy 未同步', alias_empty: '花名为空，Cindy 未同步', cindy_write_disabled: 'Cindy 写入未开启，未同步', png_too_large: '转 PNG 后超过 5MB，未写回 Cindy' }; return m[reason] || '未同步 Cindy'; }
  async function hrMbSubmit() {
    var m = hrMb(); var f = hrMbReadForm(); if (!f || f.busy) return;
    var errs = hrMbValidate(f);
    f.errFields = errs;
    if (Object.keys(errs).length) { m.err = '请检查标红的字段后再保存'; hrMbPaintForm(); return; }
    f.busy = true; m.err = '';
    hrMbPaintForm();
    var payload = { name: f.name.trim(), role: f.role.trim(), alias: f.alias.trim(), dept: f.dept.trim() || '未分配', seat: f.seat || '', joinedAt: f.joinedAt.trim() };
    if (!(f.mode === 'edit' && f.isBossRow)) payload.perm = f.perm || 'partner';
    try {
      var res;
      if (f.mode === 'new') res = await api('/api/hr/members', { method: 'POST', body: payload });
      else res = await api('/api/hr/members/' + encodeURIComponent(f.uid), { method: 'PATCH', body: payload });
      f.busy = false;
      hrMbCloseAll();
      await hrLoad('manual');
      if (S.route && S.route.page === 'boss-hr' && S.hrm) { try { await hrmLoadAll(); } catch (eH) { /* optional */ } }
      try { await loadConfig(); } catch (e0) { /* optional */ }
      render();
      if (f.mode === 'new') { notify('成员已创建'); return; }
      var c = res && res.cindy;
      if (c && c.ok === false && c.skipped === true) {
        notifyWarn('已保存本地；' + hrCindySkipText(c.reason));
      } else if (c && c.ok === false) {
        var emsg = (c.error && (c.error.message || c.error.code)) || '原因未知';
        if (c.error && c.error.code === 'roster_version_conflict' && !/刷新/.test(emsg)) emsg = (c.error.message || '名册版本冲突') + '；请刷新名册后重试';
        notifyWarn('已保存本地；Cindy 未同步：' + emsg + (/重试/.test(emsg) ? '' : '，可稍后重试'));
      } else if (c && c.ok === true && !c.skipped) {
        notify('已保存，已同步 Cindy');
      } else { notify('已保存修改'); }
    } catch (e) {
      f.busy = false;
      var fm = {};
      if (e && e.data && Array.isArray(e.data.fields)) e.data.fields.forEach(function (x) { if (x && x.field) fm[x.field] = x.message || '校验未通过'; });
      if (!Object.keys(fm).length && e && e.data && e.data.code) {
        var cd = e.data.code;
        if (cd === 'duplicate_name') fm.name = e.message || '与在册成员重名';
        else if (cd === 'invalid_alias') fm.alias = e.message || '花名格式不正确';
        else if (cd === 'invalid_role') fm.role = e.message || '职位格式不正确';
        else if (cd === 'invalid_perm' || (cd === 'invalid_field' && /角色不存在/.test((e && e.message) || ''))) fm.perm = e.message || '角色不存在（请先在角色字典创建）';
        else if (e.data.field) fm[e.data.field] = e.message || '校验未通过';
      }
      f.errFields = fm;
      m.err = (e && e.message) || '保存失败，请重试';
      hrMbPaintForm();
    }
  }
  function hrMbDeactModalHTML() {
    var d = hrMb().deact; if (!d) return '';
    var u = hrFindRosterItem(d.uid) || { uid: d.uid, name: d.name };
    var busy = !!d.busy; var dis = busy ? ' disabled' : '';
    return '<div class="modal-backdrop hr-sheet-backdrop"><div class="modal hr-modal mb-modal mb-deact-modal" role="dialog" aria-modal="true" aria-labelledby="mbDeactTitle" tabindex="-1">' +
      '<div class="modal-head hr-modal-head"><div><div class="modal-title" id="mbDeactTitle">停用成员</div><div class="modal-sub">停用＝移出在岗名册（soft 停用，历史数据保留，不物理删除）</div></div>' +
      '<button type="button" class="modal-x" data-act="mb-deact-cancel" data-focus-key="mb-deact-x" aria-label="关闭"' + dis + '>' + icon('x') + '</button></div>' +
      '<div class="modal-body mb-body">' +
        '<div class="hr-objcard">' + hrAvatarHTML(u, true) + '<div class="hr-objcard-main"><b>' + esc(u.display_name || u.name || d.uid) + '</b></div></div>' +
        '<p class="mb-deact-text">' + (hrMbProtLevel(u) ? ('该成员属' + hrMbProtLevel(u) + '角色，确认停用？') : ('确认停用「' + esc(u.display_name || u.name || d.uid) + '」？')) + '停用后释放工位、移出在岗名册并记入离职记录，历史数据保留。</p>' +
        (d.error ? '<div class="mb-alert form-error show" role="alert">' + esc(d.error) + '</div>' : '') +
      '</div>' +
      '<div class="modal-foot hr-modal-foot mb-foot"><button type="button" class="btn" data-act="mb-deact-cancel" data-focus-key="mb-deact-cancel"' + dis + '>取消</button>' +
        '<button type="button" class="btn btn-danger" data-act="mb-deact-confirm" data-focus-key="mb-deact-confirm"' + (busy ? ' disabled aria-busy="true"' : '') + '>' + (busy ? '停用中…' : '确认停用') + '</button></div>' +
      '</div></div>';
  }
  function hrMbOpenDeact(uid) {
    if (!S.isBoss) return;
    var u = hrFindRosterItem(uid); if (!u) { notifyWarn('未找到该成员，请刷新名册后重试'); return; }
    var p = hrMbProtected(u);
    if (p) { notifyWarn(p); return; }
    S.hr.mb = { detail: '', form: null, deact: { uid: uid, name: u.display_name || u.name || '', busy: false, error: '' }, err: '' };
    hrShowModal(hrMbDeactModalHTML(), 'mb-deact', 'mb-deact-cancel');
  }
  function hrMbPaintDeact() {
    var root = document.getElementById('modalRoot');
    if (root && root.querySelector('.mb-deact-modal')) root.innerHTML = hrMbDeactModalHTML();
  }
  async function hrMbConfirmDeact() {
    var d = hrMb().deact; if (!d || d.busy) return;
    d.busy = true; d.error = '';
    hrMbPaintDeact();
    try {
      await api('/api/hr/members/' + encodeURIComponent(d.uid) + '/deactivate', { method: 'POST', body: {} });
      hrMbCloseAll();
      await hrLoad('manual');
      try { await loadConfig(); } catch (e0) { /* optional */ }
      render();
      notify('已停用并移出在岗名册');
    } catch (e) {
      d.busy = false;
      d.error = (e && e.message) || '停用失败，请重试';
      hrMbPaintDeact();
    }
  }
  function hrMbFileDataUrl(file) {
    return new Promise(function (res, rej) {
      var fr = new FileReader();
      fr.onload = function () { res(String(fr.result || '')); };
      fr.onerror = function () { rej(new Error('读取图片失败')); };
      fr.readAsDataURL(file);
    });
  }
  async function hrMbPrepareAvatar(file) {
    if (file.size <= 512 * 1024) return await hrMbFileDataUrl(file);
    var src = await hrMbFileDataUrl(file);
    return await new Promise(function (res, rej) {
      var img = new Image();
      img.onload = function () {
        try {
          var max = 512, w = img.width || max, h = img.height || max;
          var sc = Math.min(1, max / Math.max(w, h));
          var c = document.createElement('canvas'); c.width = Math.max(1, Math.round(w * sc)); c.height = Math.max(1, Math.round(h * sc));
          c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
          var out = c.toDataURL('image/jpeg', 0.85);
          try { if (Math.ceil((out.split(',')[1] || '').length * 3 / 4) > 512 * 1024) out = c.toDataURL('image/jpeg', 0.7); } catch (e1) { /* noop */ }
          res(out);
        } catch (e2) { rej(new Error('图片处理失败')); }
      };
      img.onerror = function () { rej(new Error('图片无法解析')); };
      img.src = src;
    });
  }
  async function hrMbAvatarPick(input) {
    var m = hrMb(); var f = m.form; if (!f || f.mode !== 'edit' || !f.uid || f.busy || f.avatarBusy) return;
    var file = input && input.files && input.files[0];
    if (input) { try { input.value = ''; } catch (e0) { /* noop */ } }
    if (!file) return;
    if (!/^image\/(png|jpeg|webp)$/.test(String(file.type || ''))) { f.errFields = f.errFields || {}; f.errFields.avatar = '仅支持 PNG / JPG / WebP 图片'; hrMbPaintForm(); return; }
    if (file.size > 2 * 1024 * 1024) { f.errFields = f.errFields || {}; f.errFields.avatar = '图片不超过 2MB'; hrMbPaintForm(); return; }
    hrMbReadForm();
    f.avatarBusy = true; if (f.errFields) delete f.errFields.avatar;
    hrMbPaintForm();
    try {
      var dataUrl = await hrMbPrepareAvatar(file);
      var res = await api('/api/hr/members/' + encodeURIComponent(f.uid) + '/avatar', { method: 'POST', body: { dataUrl: dataUrl } });
      f.avatarBusy = false;
      f.avatarUrl = String((res && res.avatarUrl) || '');
      var it = hrFindRosterItem(f.uid); if (it && res && res.avatarUrl) it.avatarUrl = res.avatarUrl;
      hrMbPaintForm();
      var c = res && res.cindy;
      if (c && c.ok === false && c.skipped === true) {
        notifyWarn('头像已保存本地；' + hrCindySkipText(c.reason));
      } else if (c && c.ok === false) {
        var aemsg = (c.error && (c.error.message || c.error.code)) || '原因未知';
        notifyWarn('头像已保存本地；Cindy 未同步：' + aemsg + (/重试/.test(aemsg) ? '' : '，可稍后重试'));
      } else if (c && c.ok === true && !c.skipped) notify('头像已上传，已同步 Cindy');
      else notify('头像已上传');
    } catch (e) {
      f.avatarBusy = false;
      f.errFields = f.errFields || {}; f.errFields.avatar = (e && e.message) || '头像上传失败，请重试';
      hrMbPaintForm();
    }
  }
  async function hrMbAvatarClear() {
    var m = hrMb(); var f = m.form; if (!f || f.mode !== 'edit' || !f.uid || f.busy || f.avatarBusy) return;
    if (!f.avatarUrl) return;
    hrMbReadForm(); f.avatarBusy = true; hrMbPaintForm();
    try {
      await api('/api/hr/members/' + encodeURIComponent(f.uid) + '/avatar', { method: 'DELETE', body: {} });
      f.avatarBusy = false; f.avatarUrl = '';
      var it = hrFindRosterItem(f.uid); if (it) it.avatarUrl = '';
      hrMbPaintForm();
      notify('已恢复占位（仅本地显示，不改 Cindy 头像；Cindy 之后更新头像会同步回来）', 3600);
    } catch (e) {
      f.avatarBusy = false;
      f.errFields = f.errFields || {}; f.errFields.avatar = (e && e.message) || '恢复占位失败，请重试';
      hrMbPaintForm();
    }
  }
  async function hrMbSync() {
    if (S.hr.syncing) return;
    S.hr.syncing = true; hrRerenderIfHr();
    try {
      var r = await api('/api/cindy/roster/refresh', { method: 'POST', body: {} });
      if (r && r.ok !== false) {
        await hrLoad('manual');
        try { await loadConfig(); } catch (e0) { /* optional */ }
        S.hr.syncing = false; render();
        var n = (r.updated && r.updated.length) || 0;
        var cf = (r.conflicts) ? r.conflicts.length : 0;
        notify('已同步 ' + n + ' 位' + (cf ? '（' + cf + ' 位冲突以较新为准）' : ''));
      } else {
        S.hr.syncing = false; hrRerenderIfHr();
        notifyWarn('Cindy 暂不可用，请稍后重试');
      }
    } catch (e) {
      S.hr.syncing = false; hrRerenderIfHr();
      if (e && (e.status === 503 || e.status === 502 || e.status === 504)) notifyWarn('Cindy 暂不可用，请稍后重试');
      else notifyWarn('同步失败：' + ((e && e.message) || '请稍后重试'));
    }
  }

  // ================= R-404 成员管理「部门 / 角色」字典（仅老板（boss）；纯函数模型 hr_dict_model.js） =================
  function hrDictModel() { try { return (typeof window !== 'undefined' && window.HrDictModel) ? window.HrDictModel : null; } catch (e) { return null; } }
  function hrDict() {
    if (!S.hr.dict) S.hr.dict = {
      open: false, loading: false, error: '',
      depts: [], roles: [],
      addDept: { val: '', err: '', busy: false },
      addRole: { val: '', err: '', busy: false },
      ren: null, overlay: null
    };
    return S.hr.dict;
  }
  async function hrDictLoad(force) {
    var dm = hrDictModel();
    if (!dm || !S.isBoss) return false;
    if (S.hr._dictInFlight) return false;
    if (S.hr._dictLoaded && !force) return true;
    S.hr._dictInFlight = true;
    try {
      var res = await api('/api/member-dicts');
      var nd = dm.normalizeDicts(res || {});
      S.hr._dictDepts = nd.depts; S.hr._dictRoles = nd.roles; S.hr._dictLoaded = true; S.hr._dictError = '';
      return true;
    } catch (e) {
      S.hr._dictError = (e && e.message) || '字典加载失败';
      return false;
    } finally { S.hr._dictInFlight = false; }
  }
  function hrDictLists() {
    return { depts: (S.hr && S.hr._dictDepts) || [], roles: (S.hr && S.hr._dictRoles) || [], loaded: !!(S.hr && S.hr._dictLoaded) };
  }
  function hrRoleLabelMap() {
    var dm = hrDictModel(); var dl = hrDictLists();
    if (dm && dl.loaded) { try { return dm.roleLabelMap(dl.roles); } catch (e) { /* noop */ } }
    return null;
  }
  async function hrDictOpen() {
    if (!S.isBoss) return;
    var dm = hrDictModel();
    if (!dm) { notifyWarn('字典组件未加载，请刷新页面后重试'); return; }
    var d = hrDict(); d.open = true; d.loading = true; d.error = ''; d.ren = null; d.overlay = null;
    d.addDept = { val: '', err: '', busy: false }; d.addRole = { val: '', err: '', busy: false };
    var cur = hrDictLists(); d.depts = cur.depts; d.roles = cur.roles;
    var openBtn = document.querySelector('[data-act="mb-dict-open"]');
    if (openBtn) { S.modalTrigger = openBtn; S.modalTriggerKey = 'mb-dict-open'; }
    hrShowModal(hrDictModalHTML(), 'mb-dict', 'mb-dict-x');
    var ok = await hrDictLoad(true);
    if (!d.open) return;
    d.loading = false;
    if (ok) { var dl = hrDictLists(); d.depts = dl.depts; d.roles = dl.roles; d.error = ''; }
    else d.error = S.hr._dictError || '字典加载失败，请重试';
    hrDictPaint();
  }
  function hrDictClose() { if (S.hr) S.hr.dict = null; closeModal(); }
  function hrDictPaint(focusSel) {
    var d = S.hr && S.hr.dict; if (!d || !d.open) return;
    var root = document.getElementById('modalRoot'); if (!root) return;
    var oldBody = root.querySelector('.mb-dict-body'); var st = oldBody ? oldBody.scrollTop : 0;
    root.innerHTML = hrDictModalHTML();
    var nb = root.querySelector('.mb-dict-body'); if (nb) nb.scrollTop = st;
    if (focusSel) { var f = root.querySelector(focusSel); if (f) { try { f.focus(); } catch (e) { /* noop */ } } }
  }
  async function hrDictAfterMutation() {
    await hrDictLoad(true);
    var d = S.hr && S.hr.dict; var dl = hrDictLists();
    if (d) { d.depts = dl.depts; d.roles = dl.roles; }
    try { await hrLoad('post-dict'); } catch (e) { /* optional */ }
    if (S.route && S.route.page === 'boss-hr' && S.hrm) { try { await hrmLoadAll(); } catch (eH) { /* optional */ } }
    if (d && d.open) hrDictPaint();
  }
  function hrDictErrObj(e) {
    return { code: (e && (e.code || (e.data && e.data.code))) || '', error: (e && e.message) || '', count: (e && e.data && e.data.count) || 0 };
  }
  function hrDictFindItem(d, kind, key) {
    var list = kind === 'dept' ? d.depts : d.roles;
    for (var i = 0; i < list.length; i++) { if (kind === 'dept' ? list[i].name === key : list[i].code === key) return list[i]; }
    return null;
  }
  async function hrDictAdd(kind) {
    var d = S.hr && S.hr.dict; if (!d || !d.open) return;
    var dm = hrDictModel(); if (!dm) return;
    var st = kind === 'dept' ? d.addDept : d.addRole;
    if (st.busy) return;
    var list = kind === 'dept' ? d.depts : d.roles;
    var v = dm[kind === 'dept' ? 'validateDeptName' : 'validateRoleLabel'](st.val, list);
    if (!v.ok) { st.err = v.error || '校验未通过'; hrDictPaint('#' + (kind === 'dept' ? 'mbDictAddDept' : 'mbDictAddRole')); return; }
    st.busy = true; st.err = '';
    hrDictPaint();
    try {
      await api(dm.dictEndpoint(kind, ''), { method: 'POST', body: dm.dictPayload(kind, st.val) });
      st.busy = false; st.val = ''; st.err = '';
      notify('已添加');
      await hrDictAfterMutation();
    } catch (e) {
      st.busy = false;
      var m = dm.mapError(kind, hrDictErrObj(e));
      if (m.mode === 'blocked') { d.overlay = { type: 'block', kind: kind, key: '', title: m.title, message: m.message, button: m.button || '知道了', busy: false, err: '' }; hrDictPaint(); }
      else { st.err = m.message; hrDictPaint('#' + (kind === 'dept' ? 'mbDictAddDept' : 'mbDictAddRole')); }
    }
  }
  function hrDictRenameStart(kind, key) {
    var d = S.hr && S.hr.dict; if (!d) return;
    var item = hrDictFindItem(d, kind, key); if (!item) return;
    d.ren = { kind: kind, key: key, val: kind === 'dept' ? item.name : item.label, err: '', busy: false };
    d.overlay = null;
    hrDictPaint('#mbDictRenameInput');
    setTimeout(function () { var el = document.getElementById('mbDictRenameInput'); if (el && el.select) { try { el.select(); } catch (e) { /* noop */ } } }, 30);
  }
  async function hrDictRenameSave() {
    var d = S.hr && S.hr.dict; if (!d || !d.ren) return;
    var dm = hrDictModel(); if (!dm) return;
    var ren = d.ren; if (ren.busy) return;
    var kind = ren.kind; var list = kind === 'dept' ? d.depts : d.roles;
    var v = kind === 'dept' ? dm.validateDeptName(ren.val, list, { oldName: ren.key }) : dm.validateRoleLabel(ren.val, list, { oldCode: ren.key });
    if (!v.ok) { ren.err = v.error || '校验未通过'; hrDictPaint('#mbDictRenameInput'); return; }
    if (v.unchanged) { d.ren = null; hrDictPaint(); return; }
    ren.busy = true; ren.err = '';
    hrDictPaint();
    try {
      await api(dm.dictEndpoint(kind, ren.key), { method: 'PATCH', body: dm.dictPayload(kind, ren.val) });
      d.ren = null;
      notify('已保存');
      await hrDictAfterMutation();
    } catch (e) {
      ren.busy = false;
      var m = dm.mapError(kind, hrDictErrObj(e));
      if (m.mode === 'blocked') { d.ren = null; d.overlay = { type: 'block', kind: kind, key: ren.key, title: m.title, message: m.message, button: m.button || '知道了', busy: false, err: '' }; hrDictPaint(); }
      else { ren.err = m.message; hrDictPaint('#mbDictRenameInput'); }
    }
  }
  function hrDictDelAsk(kind, key) {
    var d = S.hr && S.hr.dict; if (!d) return;
    var dm = hrDictModel(); if (!dm) return;
    var item = hrDictFindItem(d, kind, key); if (!item) return;
    var dec = dm.deleteDecision(kind, item);
    if (dec.action === 'blocked') d.overlay = { type: 'block', kind: kind, key: key, title: dec.title, message: dec.message, button: dec.button || '知道了', busy: false, err: '' };
    else d.overlay = { type: 'confirm', kind: kind, key: key, title: dec.title, message: dec.message, cancel: dec.cancel || '取消', confirm: dec.confirm || '确认删除', busy: false, err: '' };
    hrDictPaint(dec.action === 'confirm' ? '[data-focus-key="mb-dict-ov-confirm"]' : '[data-focus-key="mb-dict-ov-cancel"]');
  }
  function hrDictOverlayCancel() {
    var d = S.hr && S.hr.dict; if (!d || !d.overlay) return;
    if (d.overlay.busy) return;
    d.overlay = null;
    hrDictPaint();
  }
  async function hrDictDeleteConfirm() {
    var d = S.hr && S.hr.dict; var ov = d && d.overlay; if (!ov || ov.type !== 'confirm' || ov.busy) return;
    var dm = hrDictModel(); if (!dm) return;
    ov.busy = true; ov.err = '';
    hrDictPaint();
    try {
      await api(dm.dictEndpoint(ov.kind, ov.key), { method: 'DELETE' });
      d.overlay = null;
      notify('已删除');
      await hrDictAfterMutation();
    } catch (e) {
      ov.busy = false;
      var m = dm.mapError(ov.kind, hrDictErrObj(e));
      if (m.mode === 'blocked') d.overlay = { type: 'block', kind: ov.kind, key: ov.key, title: m.title, message: m.message, button: m.button || '知道了', busy: false, err: '' };
      else ov.err = m.message || '操作失败，请重试';
      hrDictPaint();
    }
  }
  function hrDictOverlayHTML(d) {
    var ov = d.overlay;
    var isConfirm = ov.type === 'confirm';
    var busy = !!ov.busy; var dis = busy ? ' disabled' : '';
    return '<div class="modal-backdrop hr-sheet-backdrop"><div class="modal hr-modal mb-modal mb-dict-overlay" role="alertdialog" aria-modal="true" aria-labelledby="mbDictOvTitle" aria-describedby="mbDictOvText" tabindex="-1">' +
      '<div class="modal-head hr-modal-head"><div><div class="modal-title" id="mbDictOvTitle">' + esc(ov.title) + '</div></div>' +
      '<button type="button" class="modal-x" data-act="mb-dict-ov-cancel" data-focus-key="mb-dict-ov-x" aria-label="关闭"' + dis + '>' + icon('x') + '</button></div>' +
      '<div class="modal-body mb-body"><p class="mb-dict-ov-text" id="mbDictOvText">' + esc(ov.message) + '</p>' + (ov.err ? '<div class="mb-alert form-error show" role="alert">' + esc(ov.err) + '</div>' : '') + '</div>' +
      '<div class="modal-foot hr-modal-foot mb-foot">' +
        (isConfirm ? '<button type="button" class="btn" data-act="mb-dict-ov-cancel" data-focus-key="mb-dict-ov-cancel"' + dis + '>' + esc(ov.cancel || '取消') + '</button>' +
          '<button type="button" class="btn btn-danger-solid" data-act="mb-dict-ov-confirm" data-focus-key="mb-dict-ov-confirm"' + (busy ? ' disabled aria-busy="true"' : '') + '>' + (busy ? '删除中…' : esc(ov.confirm || '确认删除')) + '</button>'
          : '<button type="button" class="btn btn-primary" data-act="mb-dict-ov-cancel" data-focus-key="mb-dict-ov-cancel"' + dis + '>' + esc(ov.button || '知道了') + '</button>') +
      '</div>' +
      '</div></div>';
  }
  function hrDictRowHTML(kind, item, d) {
    var dm = hrDictModel(); var st = dm.rowState(kind, item);
    var name = kind === 'dept' ? item.name : item.label;
    var key = kind === 'dept' ? item.name : item.code;
    var ren = d.ren && d.ren.kind === kind && d.ren.key === key;
    if (ren) {
      return '<div class="dict-row is-renaming" data-kind="' + kind + '" data-key="' + esc(key) + '">' +
        '<div class="dict-row-main"><input class="input dict-inline-input" id="mbDictRenameInput" type="text" maxlength="20" value="' + esc(d.ren.val || '') + '" placeholder="' + (kind === 'dept' ? '部门名称' : '角色名称') + '" autocomplete="off" aria-label="重命名' + (kind === 'dept' ? '部门' : '角色') + '">' +
          '<div class="dict-row-err" id="mbDictRenameErr" role="alert">' + (d.ren.err ? esc(d.ren.err) : '') + '</div></div>' +
        '<div class="dict-row-acts"><button type="button" class="btn btn-primary btn-sm" data-act="mb-dict-rename-save" data-focus-key="mb-dict-ren-save"' + (d.ren.busy ? ' disabled' : '') + '>' + (d.ren.busy ? '保存中…' : '保存') + '</button>' +
          '<button type="button" class="btn btn-ghost btn-sm" data-act="mb-dict-rename-cancel" data-focus-key="mb-dict-ren-cancel"' + (d.ren.busy ? ' disabled' : '') + '>取消</button></div>' +
      '</div>';
    }
    var usage = st.fixed ? '<span class="dict-note">' + esc(st.note) + '</span>' : '<span class="dict-usage">' + esc(dm.usageLabel(item.count)) + '</span>';
    var acts = '';
    if (st.canRename) acts += '<button type="button" class="btn btn-ghost btn-sm dict-act" data-act="mb-dict-rename-start" data-kind="' + kind + '" data-key="' + esc(key) + '" data-focus-key="mb-dict-ren-' + esc(key) + '">重命名</button>';
    if (st.deleteMode === 'enabled') acts += '<button type="button" class="btn btn-ghost btn-sm dict-act dict-act-del" data-act="mb-dict-del" data-kind="' + kind + '" data-key="' + esc(key) + '" data-focus-key="mb-dict-del-' + esc(key) + '">删除</button>';
    else if (st.deleteMode === 'disabled') acts += '<button type="button" class="btn btn-ghost btn-sm dict-act dict-act-del" disabled title="' + esc(st.deleteDisabledTitle || '系统角色不可删除') + '" aria-label="' + esc((st.deleteDisabledTitle || '系统角色不可删除') + '：' + name) + '">删除</button>';
    return '<div class="dict-row" data-kind="' + kind + '" data-key="' + esc(key) + '">' +
      '<div class="dict-row-main"><span class="dict-name">' + esc(name) + '</span>' + usage + '</div>' +
      '<div class="dict-row-acts">' + acts + '</div>' +
    '</div>';
  }
  function hrDictSectionHTML(kind, title, placeholder, items, d) {
    var add = kind === 'dept' ? d.addDept : d.addRole;
    var addAct = kind === 'dept' ? 'mb-dict-add-dept' : 'mb-dict-add-role';
    var inputId = kind === 'dept' ? 'mbDictAddDept' : 'mbDictAddRole';
    var customN = items.filter(function (x) { return !x.fixed; }).length;
    var rows = items.length ? items.map(function (it) { return hrDictRowHTML(kind, it, d); }).join('') : '<div class="empty-mini">暂无' + (kind === 'dept' ? '部门' : '角色') + '</div>';
    return '<section class="dict-sec" data-kind="' + kind + '">' +
      '<div class="dict-sec-head"><h3 class="dict-sec-title">' + esc(title) + '</h3><span class="count-pill">' + customN + ' 个</span></div>' +
      '<div class="dict-list" role="list">' + rows + '</div>' +
      '<div class="dict-add-row">' +
        '<input class="input dict-add-input" id="' + inputId + '" type="text" maxlength="20" value="' + esc(add.val || '') + '" placeholder="' + esc(placeholder) + '" autocomplete="off" aria-label="' + esc(placeholder) + '">' +
        '<button type="button" class="btn btn-soft btn-sm dict-add-btn" data-act="' + addAct + '" data-focus-key="' + inputId + '-btn"' + (add.busy ? ' disabled aria-busy="true"' : '') + '>' + (add.busy ? '添加中…' : '＋ 添加') + '</button>' +
      '</div>' +
      '<div class="dict-add-err" id="' + inputId + 'Err" role="alert">' + (add.err ? esc(add.err) : '') + '</div>' +
    '</section>';
  }
  function hrDictModalHTML() {
    var d = S.hr && S.hr.dict;
    if (!d) return '';
    if (d.overlay) return hrDictOverlayHTML(d);
    var body;
    if (d.loading) body = '<div class="mb-hint">正在加载…</div>';
    else if (d.error) body = '<div class="mb-alert form-error show" role="alert">' + esc(d.error) + '</div><button type="button" class="btn btn-sm" data-act="mb-dict-retry" data-focus-key="mb-dict-retry">重试</button>';
    else body = hrDictSectionHTML('dept', '部门', '新增部门名称', d.depts, d) + hrDictSectionHTML('role', '角色', '新增角色名称', d.roles, d);
    return '<div class="modal-backdrop hr-sheet-backdrop"><div class="modal hr-modal mb-modal mb-form-modal mb-dict-modal" role="dialog" aria-modal="true" aria-labelledby="mbDictTitle" tabindex="-1">' +
      '<div class="modal-head hr-modal-head"><div><div class="modal-title" id="mbDictTitle">部门与角色</div><div class="modal-sub">维护成员表单里的部门与角色字典；改名会同步已引用成员。</div></div>' +
      '<button type="button" class="modal-x" data-act="mb-dict-close" data-focus-key="mb-dict-x" aria-label="关闭">' + icon('x') + '</button></div>' +
      '<div class="modal-body mb-body mb-dict-body">' + body + '</div>' +
      '<div class="modal-foot hr-modal-foot mb-foot"><button type="button" class="btn" data-act="mb-dict-close" data-focus-key="mb-dict-close-foot">关闭</button></div>' +
      '</div></div>';
  }
  function hrHeadHTML() {
    var d = hrRosterData(); var st = hrStatusObj();
    var updated = reqFmtDT(d.synced_at || (st && st.roster_synced_at) || '', false) || '—';
    var srcLabel = d.source === 'cindy' ? 'Cindy' : (d.source === 'cache' ? '缓存' : '网页');
    var spin = !!S.hr.refreshing;
    var dis = !!S.hr.refreshing || !!S.hr.loading;
    return '<div class="page-head hr-head"><div class="hr-head-main"><div class="hr-head-top">' +
      '<h1 class="page-title">伙伴名册</h1>' +
      '<div class="hr-head-actions">' + (S.isBoss ? '<a class="btn btn-soft btn-sm hr-goto-hr" href="#/boss/hr" data-focus-key="hr-goto-hr">去人事办理 →</a>' + '<button type="button" class="btn btn-sm mb-sync-btn" data-act="mb-sync" data-focus-key="mb-sync"' + (S.hr.syncing ? ' disabled' : '') + '>' + icon('refresh') + '<span>' + (S.hr.syncing ? '同步中…' : '刷新同步') + '</span></button>' : '') + '<span class="hr-updated" id="hrUpdated">同步：' + esc(updated) + ' · 来源：' + esc(srcLabel) + '</span>' +
      '<button type="button" class="btn btn-sm hr-refresh-btn' + (spin ? ' is-spinning' : '') + '" data-act="hr-refresh" data-focus-key="hr-refresh"' + (dis ? ' disabled' : '') + '>' + icon('refresh') + '<span>' + (spin ? '刷新中…' : '刷新') + '</span></button></div>' +
      '</div><p class="page-sub">伙伴实时状态与工作内容（只读）；新增/编辑成员、招员工、办理离职、部门与角色请到『人事』。仅' + esc(bossLabel()) + '可见。</p></div></div>';
  }
  function hrBannerHTML(kind, iconName, title, textHtml, extraHTML) {
    return '<div class="hr-banner ' + kind + '" role="status"><span class="hr-banner-ico">' + icon(iconName) + '</span><div class="hr-banner-body">' +
      (title ? '<strong>' + esc(title) + '</strong>' : '') + '<p>' + (textHtml || '') + '</p></div>' + (extraHTML || '') + '</div>';
  }
  function hrRetryBtnHTML(focusKey) {
    return '<button type="button" class="btn btn-sm hr-banner-btn" data-act="hr-retry" data-focus-key="' + esc(focusKey) + '"' + (S.hr.retrying ? ' disabled' : '') + '>' + (S.hr.retrying ? '重试中…' : '重试') + '</button>';
  }
  function hrBannersHTML() {
    var st = hrStatusObj(); var d = hrRosterData(); var out = '';
    if (S.hr.savedNotice) {
      out += '<div class="hr-banner ok" role="status"><span class="hr-banner-ico">' + icon('checkCircle') + '</span><div class="hr-banner-body"><p>' + esc(HR_C03_TEXT) + '</p></div><button type="button" class="hr-banner-x" data-act="hr-notice-close" data-focus-key="hr-notice-close" aria-label="关闭提示">' + icon('x') + '</button></div>';
    }
    if (!hrSchemaOk()) {
      out += hrBannerHTML('warn', 'alert', '', 'Cindy 数据暂不可用，已暂停写入；当前可查看上次同步数据或暂无数据，请稍后重试或联系管理员。', hrRetryBtnHTML('hr-retry-schema'));
    } else if (st && st.cindy_available === false) {
      out += hrBannerHTML('warn', 'alert', '', 'Cindy 数据暂不可用，当前可查看上次同步数据或暂无数据，请稍后重试或联系管理员。', hrRetryBtnHTML('hr-retry-unavail'));
    } else if (st && st.write_enabled !== true) {
      out += hrBannerHTML('info', 'lock', '', 'Cindy 写入暂未开放（当前仅只读展示）；如需修改显示名请联系管理员开启。');
    }
    if (S.hr.statusError) {
      out += hrBannerHTML('warn', 'alert', 'Cindy 状态读取失败', esc(S.hr.statusError) + '；写入按钮已禁用，请重试。', hrRetryBtnHTML('hr-retry-status'));
    }
    if (st && st.warning) {
      out += hrBannerHTML('warn', 'alert', '', esc(st.warning));
    }
    if (d.source === 'unavailable' && !d.items.length) {
      // 空态卡片里提供重试，不重复提示条
    } else if (d.stale || d.source === 'cache') {
      var when = d.synced_at ? '（更新于 ' + esc(reqFmtDT(d.synced_at, false)) + '）' : '';
      out += hrBannerHTML('warn', 'alert', '', '当前显示上次成功同步的数据' + when + '，最新数据暂时读不到。', hrRetryBtnHTML('hr-retry-stale'));
    } else if (d.warning) {
      out += hrBannerHTML('info', 'alert', '', esc(d.warning));
    }
    return out ? '<div class="hr-banners">' + out + '</div>' : '';
  }
  function hrTabsHTML() {
    var r = S.hr.tab === 'roster', w = S.hr.tab === 'work';
    return '<div class="seg hr-seg" role="tablist" aria-label="伙伴名册视图">' +
      '<button type="button" role="tab" id="hrTabRoster" class="seg-btn' + (r ? ' active' : '') + '" aria-selected="' + (r ? 'true' : 'false') + '" data-act="hr-tab" data-tab="roster" data-focus-key="hr-tab-roster">' + icon('users') + '伙伴名册</button>' +
      '<button type="button" role="tab" id="hrTabWork" class="seg-btn' + (w ? ' active' : '') + '" aria-selected="' + (w ? 'true' : 'false') + '" data-act="hr-tab" data-tab="work" data-focus-key="hr-tab-work">' + icon('req') + '工作内容（只读）</button>' +
    '</div>';
  }
  function hrRowHTML(u) {
    var w = hrWorkOf(u, hrRosterData().live_available !== false);
    var verTxt = (u.current_version !== undefined && u.current_version !== null && u.current_version !== '') ? ('v' + u.current_version) : '—';
    var desc = String(u.description || '').trim();
    var actBtn = '<button type="button" class="btn btn-ghost btn-sm hr-row-view-btn" data-act="mb-open" data-uid="' + esc(u.uid) + '" data-focus-key="hr-row-' + esc(u.uid) + '" aria-label="查看 ' + esc(u.name || '') + ' 详情">查看</button>';
    return '<div class="hr-row' + (S.isBoss ? ' is-clickable' : '') + (S.hr && S.hr.focusUid && S.hr.focusUid === u.uid ? ' is-focus' : '') + '" role="row" data-uid="' + esc(u.uid) + '"' + (S.isBoss ? ' data-act="mb-open" tabindex="0"' : '') + '>' +
      '<div class="hr-col-partner">' + hrAvatarHTML(u) + '<div class="hr-p-main"><div class="hr-p-name" title="' + esc(u.display_name || u.name) + '">' + esc(u.display_name || u.name) + '</div>' +
        (desc ? '<div class="hr-p-desc" title="' + esc(desc) + '">' + esc(desc) + '</div>' : '') + '</div></div>' +
      '<div class="hr-col-live"><div class="hr-live-row">' + workPillHTML(w) + '<span class="hr-live-meta">' + esc(hrWorkMetaLine(w)) + '</span></div></div>' +
      '<div class="hr-col-ver"><span class="hr-ver" title="Cindy 名册版本（只读）">' + esc(verTxt) + '</span></div>' +
      '<div class="hr-col-act">' + actBtn + '</div>' +
    '</div>';
  }
  function hrRosterHTML() {
    var d = hrRosterData();
    if (S.hr.loading && !S.hr.loaded) {
      var sk = '';
      for (var i = 0; i < 5; i++) sk += '<div class="hr-row hr-row-sk" aria-hidden="true"><span class="req-sk-line w40"></span><span class="req-sk-line w55"></span></div>';
      return '<div class="card hr-table" aria-busy="true" aria-label="正在加载伙伴名册">' + sk + '</div>';
    }
    if (!d.items.length) {
      return '<section class="card hr-empty-card"><div class="empty"><span class="empty-mark">' + icon('idcard') + '</span><div class="empty-title">Cindy 名册暂不可用</div><p class="empty-text">请稍后重试或联系管理员。</p>' +
        hrRetryBtnHTML('hr-retry-empty') + '</div></section>';
    }
    return '<div class="card hr-table" role="table" aria-label="伙伴名册">' +
      '<div class="hr-thead" role="row"><span class="hr-th-partner" role="columnheader">伙伴</span><span role="columnheader">实时状态</span><span role="columnheader">版本</span><span class="hr-th-act" role="columnheader">操作</span></div>' +
      d.items.map(hrRowHTML).join('') +
    '</div>';
  }
  function hrRoleLabel(role) {
    if (role === 'assistant') return '助理';
    if (role === 'user') return '用户';
    return String(role || '—');
  }
  function hrFmtCost(v) {
    var n = Number(v);
    if (!isFinite(n)) return '—';
    return '$' + n.toFixed(2);
  }
  function hrFmtInt(v) {
    var n = Number(v);
    if (!isFinite(n)) return '—';
    try { return n.toLocaleString('en-US'); } catch (e) { return String(n); }
  }
  function hrWorkSummaryHTML(w) {
    if (!w || !w.summary) return '';
    var sm = w.summary;
    var ut = (sm.usage_today && typeof sm.usage_today === 'object') ? sm.usage_today : {};
    var role = (sm.by_role && typeof sm.by_role === 'object') ? sm.by_role : {};
    function tile(label, val, extra) {
      return '<div class="card hr-stat"><span class="hr-stat-lbl">' + esc(label) + '</span><span class="hr-stat-num">' + esc(val) + '</span>' + (extra ? '<span class="hr-stat-sub">' + esc(extra) + '</span>' : '') + '</div>';
    }
    return '<div class="hr-stats">' +
      tile('会话数', hrFmtInt(sm.sessions !== undefined ? sm.sessions : 0), '摘要') +
      tile('只读消息', hrFmtInt(sm.messages !== undefined ? sm.messages : 0), '用户 ' + hrFmtInt(role.user !== undefined ? role.user : 0) + ' · 助理 ' + hrFmtInt(role.assistant !== undefined ? role.assistant : 0)) +
      tile('今日 Token', hrFmtInt(ut.tokens !== undefined ? ut.tokens : 0), '用量' + (ut.day ? ' · ' + ut.day : '')) +
      tile('今日花费', hrFmtCost(ut.cost_usd !== undefined ? ut.cost_usd : 0), 'USD') +
      '</div>';
  }
  function hrPartnerByUid(uid) {
    var items = hrRosterData().items || [];
    for (var i = 0; i < items.length; i++) if (items[i] && items[i].uid === uid) return items[i];
    return null;
  }
  function hrWorkItemHTML(it, idx) {
    var uid = String(it.uid || '');
    var pname = it.partner_name || (hrPartnerByUid(uid) && hrPartnerByUid(uid).name) || uid || '—';
    var ru = hrPartnerByUid(uid);
    var roleCls = it.role === 'assistant' ? 'hr-role-assistant' : 'hr-role-user';
    var title = String(it.session_title || '').trim();
    var text = String(it.text || '').trim();
    var tm = reqFmtDT(it.created_at, false) || '—';
    return '<button type="button" class="hr-work-item" data-act="hr-work-detail" data-idx="' + idx + '" data-focus-key="hr-work-item-' + idx + '">' +
      '<span class="hr-w-time">' + esc(tm) + '</span>' +
      '<span class="hr-w-partner">' + hrAvatarHTML(ru || { name: pname }, true) + '<span class="hr-work-who">' + esc(pname) + '</span></span>' +
      '<span class="hr-w-role"><span class="chip-xs ' + roleCls + '">' + esc(hrRoleLabel(it.role)) + '</span></span>' +
      '<span class="hr-w-text">' + esc(text || '（无文本内容）') + '</span>' +
      '<span class="hr-w-sess" title="' + esc(title) + '">' + esc(title || '—') + '</span>' +
    '</button>';
  }
  function hrWorkDetailHTML(it) {
    var uid = String(it.uid || '');
    var ru = hrPartnerByUid(uid);
    var pname = it.partner_name || (ru && ru.name) || uid || '—';
    var roleCls = it.role === 'assistant' ? 'hr-role-assistant' : 'hr-role-user';
    var tm = reqFmtDT(it.created_at, false) || '—';
    return '<div class="modal-backdrop hr-work-backdrop"><div class="modal hr-work-modal" role="dialog" aria-modal="true" aria-labelledby="hrWorkDetailTitle" tabindex="-1">' +
      '<div class="modal-head hr-modal-head"><div class="hr-work-detail-head"><div class="modal-title" id="hrWorkDetailTitle">工作内容（只读）</div>' +
        '<div class="hr-work-meta-line"><span class="hr-w-time">' + esc(tm) + '</span>' + hrAvatarHTML(ru || { name: pname }, true) + '<span class="hr-work-who">' + esc(pname) + '</span><span class="chip-xs ' + roleCls + '">' + esc(hrRoleLabel(it.role)) + '</span></div></div>' +
      '<button type="button" class="modal-x" data-act="modal-close" data-focus-key="hr-work-detail-x" aria-label="关闭">' + icon('x') + '</button></div>' +
      '<div class="modal-body hr-work-detail-body"><div class="hr-work-full">' + esc(String(it.text || '（无文本内容）')) + '</div></div>' +
      '<div class="modal-foot hr-modal-foot"><button type="button" class="btn" data-act="modal-close" data-focus-key="hr-work-detail-close" data-autofocus="1">关闭</button></div>' +
    '</div></div>';
  }
  function hrWorkHTML() {
    var w = S.hr.work;
    var roster = hrRosterData().items || [];
    var selOpts = '<option value="">全部伙伴</option>' + roster.map(function (u) {
      return '<option value="' + esc(u.uid) + '"' + (S.hr.workUid === u.uid ? ' selected' : '') + '>' + esc(u.name || u.display_name) + (u.alias ? '（' + esc(u.alias) + '）' : '') + '</option>';
    }).join('');
    var desc = '<p class="hr-work-desc">只读展示 Cindy 中用户与助理的工作对话（不含工具调用与思考过程）；仅' + esc(bossLabel()) + '可见，不对外、不导出。</p>';
    var filter = '<div class="card hr-work-filter"><label class="hr-select-field"><span class="hr-select-cap">伙伴</span><select class="select hr-select" id="hrWorkUid" data-hr-work-uid>' + selOpts + '</select></label>' +
      '<button type="button" class="btn btn-sm hr-work-refresh" data-act="hr-work-refresh" data-focus-key="hr-work-refresh"' + (S.hr.workLoading ? ' disabled' : '') + '>' + icon('refresh') + '<span>刷新</span></button></div>';
    var html = desc + filter;
    if (S.hr.workLoading && !w) {
      html += '<div class="hr-work-list" aria-busy="true"><div class="card hr-row-sk" aria-hidden="true"><span class="req-sk-line w40"></span><span class="req-sk-line w70"></span></div><div class="card hr-row-sk" aria-hidden="true"><span class="req-sk-line w40"></span><span class="req-sk-line w70"></span></div></div>';
      return html;
    }
    if (S.hr.workError && !w) {
      html += '<section class="card hr-empty-card"><div class="empty"><span class="empty-mark">' + icon('alert') + '</span><div class="empty-title">工作内容加载失败，请重试</div><p class="empty-text">' + esc(S.hr.workError) + '</p><button type="button" class="btn btn-sm" data-act="hr-work-retry" data-focus-key="hr-work-retry">重试</button></div></section>';
      return html;
    }
    if (!w) {
      html += '<section class="card hr-empty-card"><div class="empty"><span class="empty-mark">' + icon('req') + '</span><div class="empty-title">工作内容加载失败，请重试</div><p class="empty-text">请稍候…</p></div></section>';
      return html;
    }
    html += hrWorkSummaryHTML(w);
    if (S.hr.workError) {
      html += hrBannerHTML('warn', 'alert', '工作内容加载失败，请重试', esc(S.hr.workError), '<button type="button" class="btn btn-sm hr-banner-btn" data-act="hr-work-retry" data-focus-key="hr-work-retry-err"' + (S.hr.workLoading ? ' disabled' : '') + '>重试</button>');
    }
    var stW = hrStatusObj();
    var workIsStale = !!(w.stale || w.ok === false || (stW && stW.workitems_stale === true));
    if (workIsStale) {
      var when = w.synced_at ? '（更新于 ' + esc(reqFmtDT(w.synced_at, false)) + '）' : '';
      html += hrBannerHTML('warn', 'alert', '', '当前显示上次成功同步的数据' + when + '，最新数据暂时读不到。', '<button type="button" class="btn btn-sm hr-banner-btn" data-act="hr-work-retry" data-focus-key="hr-work-retry-banner"' + (S.hr.workLoading ? ' disabled' : '') + '>重试</button>');
    } else if (w.warning) {
      html += hrBannerHTML('info', 'alert', '', esc(w.warning));
    }
    if (!w.items.length) {
      html += '<section class="card hr-empty-card"><div class="empty"><span class="empty-mark">' + icon(S.hr.workError ? 'alert' : 'req') + '</span><div class="empty-title">' + (S.hr.workError ? '工作内容加载失败，请重试' : '暂无工作内容记录') + '</div><p class="empty-text">' + (S.hr.workError ? '请稍后重试。' : (S.hr.workUid ? '该伙伴在当前筛选下暂无已同步的只读工作内容。' : '同步完成后会在这里显示只读工作内容。')) + '</p>' + (S.hr.workError ? '<button type="button" class="btn btn-sm" data-act="hr-work-retry" data-focus-key="hr-work-retry-empty">重试</button>' : '') + '</div></section>';
      return html;
    }
    html += '<div class="hr-work-count">共 ' + esc(w.total !== null ? hrFmtInt(w.total) : w.items.length) + ' 条 · 按时间倒序' + (w.synced_at ? ' · 同步于 ' + esc(reqFmtDT(w.synced_at, false)) : '') + '</div>';
    html += '<div class="hr-work-list">' + w.items.map(function (it, idx) { return hrWorkItemHTML(it, idx); }).join('') + '</div>';
    if (w.has_more) {
      html += '<div class="hr-work-more-row"><button type="button" class="btn btn-ghost btn-sm" id="hrWorkMoreBtn" data-act="hr-work-more" data-focus-key="hr-work-more"' + (S.hr.workLoading ? ' disabled' : '') + '>' + (S.hr.workLoading ? '加载中…' : '显示更多') + '</button></div>';
    }
    return html;
  }
  function renderHrPage() {
    var html = '<div class="hr-page">' + hrHeadHTML();
    if (S.hr.loading && !S.hr.loaded) {
      return html + hrTabsHTML() + '<div class="card hr-table" aria-busy="true" aria-label="正在加载伙伴名册">' + (function () { var s = ''; for (var i = 0; i < 5; i++) s += '<div class="hr-row hr-row-sk" aria-hidden="true"><span class="req-sk-line w40"></span><span class="req-sk-line w55"></span></div>'; return s; })() + '</div></div>';
    }
    html += hrBannersHTML() + hrTabsHTML();
    if (S.hr.tab === 'work') html += hrWorkHTML();
    else html += hrRosterHTML();
    return html + '</div>';
  }
  // ================= R-329 M1 人事页面（#/boss/hr：在岗名册/招员工/已离职/变动记录/办理离职/Cindy 回执） =================
  var HRM_TABS = [
    { key: 'active', label: '在岗名册', href: '#/boss/hr' },
    { key: 'recruit', label: '招员工', href: '#/boss/hr/recruit' },
    { key: 'offboarded', label: '已离职', href: '#/boss/hr/offboarded' },
    { key: 'logs', label: '变动记录', href: '#/boss/hr/logs' }
  ];
  var HRM_CORE_ROLES = ['产品经理', '项目经理', 'AI应用开发工程师', 'AI应用测试工程师', '技术负责人', '美术总监', '游戏制作人'];
  var HRM_ACTION_LABELS = { stopped_session: '已停止活跃会话', stopped_running_tasks: '已停止在途任务' };
  var HRM_MODE_LABELS = { pending: '待宿主接口', client_manual: '客户端手动停用', host_api: '宿主接口停用' };
  function hrmEnsure() {
    if (!S.hrm) S.hrm = { loaded: false, loading: false, inflight: false, error: '', tab: 'active', search: '', changesLimit: 20, active: [], offboarded: [], changes: [], changesTotal: 0, modal: null };
    return S.hrm;
  }
  function hrmPad(n) { return String(n).padStart(2, '0'); }
  function hrmFmtDT(v, noYear) {
    if (v === undefined || v === null || v === '') return '—';
    var s = String(v).trim();
    if (!s) return '—';
    var d = parseIso(s);
    if (!d) return s;
    return (noYear ? '' : d.getFullYear() + '-') + hrmPad(d.getMonth() + 1) + '-' + hrmPad(d.getDate()) + ' ' + hrmPad(d.getHours()) + ':' + hrmPad(d.getMinutes());
  }
  function hrmFmtDate(v) { if (!v) return '—'; var d = parseIso(v); if (!d) return String(v); return d.getFullYear() + '-' + hrmPad(d.getMonth() + 1) + '-' + hrmPad(d.getDate()); }
  function hrmFmtMD(v) { var d = parseIso(v); if (!d) return String(v || '—'); return hrmPad(d.getMonth() + 1) + '-' + hrmPad(d.getDate()) + ' ' + hrmPad(d.getHours()) + ':' + hrmPad(d.getMinutes()); }
  function hrmNowLocalInput() { var d = new Date(); return d.getFullYear() + '-' + hrmPad(d.getMonth() + 1) + '-' + hrmPad(d.getDate()) + 'T' + hrmPad(d.getHours()) + ':' + hrmPad(d.getMinutes()); }
  function hrmIsoNow() { var d = new Date(); return d.toISOString().replace(/\.\d{3}Z$/, 'Z'); }
  function hrmLocalToIso(v) { if (!v) return ''; var d = parseIso(v); return d ? d.toISOString().replace(/\.\d{3}Z$/, 'Z') : String(v); }
  function hrmFindMember(uid) {
    var h = hrmEnsure(), i;
    for (i = 0; i < h.active.length; i++) if (h.active[i].id === uid) return { m: h.active[i], list: 'active' };
    for (i = 0; i < h.offboarded.length; i++) if (h.offboarded[i].id === uid) return { m: h.offboarded[i], list: 'offboarded' };
    return null;
  }
  function hrmTempBadge(m, offboarded) {
    if (!m || !m.temp) return '';
    var dl = String(m.temp.deadline || '').trim();
    var mmdd = dl.length >= 10 ? dl.slice(5, 10) : (dl || '—');
    return '<span class="tag line">临时员工</span><span class="hrm-temp-date">' + (offboarded ? '到期 ' : '至 ') + esc(mmdd) + '</span>';
  }
  function hrmProtChip(level) {
    if (level === 'secondary') return '<span class="chip-xs hrm-chip-rest">' + icon('shield', 'hrm-ico-12') + '二级保护</span>';
    if (level === 'hard') return '<span class="chip-xs hrm-chip-hard">' + icon('lock', 'hrm-ico-12') + '关键角色</span>';
    return '<span class="chip-xs hrm-chip-neutral">常规</span>';
  }
  function hrmIsSingleHolder(m) {
    if (!m || m.is_boss || m.employee_type === 'temp') return false;
    if (HRM_CORE_ROLES.indexOf(m.role) < 0) return false;
    var h = hrmEnsure(), cnt = 0;
    h.active.forEach(function (x) { if (x && !x.is_boss && x.employee_type !== 'temp' && x.role === m.role && x.status !== 'left') cnt++; });
    return cnt === 1;
  }
  async function hrmLoadAll() {
    var h = hrmEnsure();
    if (h.inflight) return;
    h.inflight = true; h.loading = !h.loaded; h.error = '';
    try {
      var r = await Promise.all([api('/api/hr/members?filter=active'), api('/api/hr/members?filter=offboarded')]);
      h.active = (r[0] && r[0].members) || [];
      h.offboarded = (r[1] && r[1].members) || [];
      h.changes = (r[0] && r[0].changes) || [];
      h.changesTotal = (r[0] && r[0].changes_total) || h.changes.length;
      h.loaded = true; h.error = '';
    } catch (e) {
      h.error = (e && e.message) ? e.message : '名册加载失败，请重试';
    } finally { h.inflight = false; h.loading = false; }
  }
  function hrmFilteredActive() {
    var h = hrmEnsure();
    var q = String(h.search || '').trim().toLowerCase();
    if (!q) return h.active || [];
    return (h.active || []).filter(function (m) {
      return [m.name, m.alias, m.role].some(function (x) { return String(x || '').toLowerCase().indexOf(q) >= 0; });
    });
  }
  function hrmActiveActHTML(m) {
    if (m.is_boss) return '<span class="hrm-dash">—</span>';
    var uidE = esc(m.id);
    return '<span class="hrm-act-btns">' +
      '<a class="btn btn-ghost btn-sm hrm-profbtn" href="#/boss/roster?uid=' + encodeURIComponent(m.id) + '" data-act="hrm-goto-roster" data-uid="' + uidE + '" data-focus-key="hrm-prof-' + uidE + '">查看档案</a>' +
      '<button type="button" class="btn btn-soft btn-sm hrm-editbtn" data-act="mb-edit" data-uid="' + uidE + '" data-focus-key="hrm-edit-' + uidE + '">编辑</button>' +
      '<button type="button" class="btn btn-danger btn-sm hrm-offbtn" data-act="hrm-offboard-open" data-uid="' + uidE + '" data-focus-key="hrm-off-' + uidE + '">办理离职</button>' +
    '</span>';
  }
  function hrmActiveRowHTML(m) {
    var isBoss = !!m.is_boss, lvl = m.protection_level || (isBoss ? 'none' : 'normal');
    var slotTxt = isBoss ? '主位' : ((m.slot && m.slot.slot_id) ? m.slot.slot_id : '—');
    var roleHtml = esc(m.role || '—') + (lvl === 'secondary' ? ' ' + hrmProtChip('secondary') : (lvl === 'hard' ? ' ' + hrmProtChip('hard') : ''));
    var _hf = !!(hrmEnsure().focusUid && hrmEnsure().focusUid === m.id);
    return '<div class="hrm-tr hrm-row' + (isBoss ? ' hrm-row-boss' : '') + (_hf ? ' is-focus' : '') + '" role="row" data-uid="' + esc(m.id) + '">' +
      '<div class="hrm-td hrm-col-av" role="cell">' + avatar(m, 'md') + '</div>' +
      '<div class="hrm-td hrm-col-name" role="cell"><div class="hrm-name">' + esc(m.name) + (m.alias ? ' <span class="hrm-alias">' + esc(m.alias) + '</span>' : '') + '</div>' + (m.temp ? '<div class="hrm-sub">' + hrmTempBadge(m, false) + '</div>' : '') + '</div>' +
      '<div class="hrm-td hrm-col-role" role="cell">' + roleHtml + '</div>' +
      '<div class="hrm-td hrm-col-dept" role="cell">' + esc(isBoss ? '—' : (m.dept || '—')) + '</div>' +
      '<div class="hrm-td hrm-col-slot" role="cell"><span class="hrm-tabnum">' + esc(slotTxt) + '</span></div>' +
      '<div class="hrm-td hrm-col-status" role="cell"><span class="chip-xs hrm-chip-neutral">在岗</span></div>' +
      '<div class="hrm-td hrm-col-act" role="cell">' + hrmActiveActHTML(m) + '</div>' +
    '</div>';
  }
  function hrmActiveCardsHTML(rows) {
    return rows.map(function (m) {
      var isBoss = !!m.is_boss, lvl = m.protection_level || (isBoss ? 'none' : 'normal');
      var slotTxt = isBoss ? '主位' : ((m.slot && m.slot.slot_id) ? m.slot.slot_id : '—');
      var topChip = lvl === 'hard' ? hrmProtChip('hard') : (lvl === 'secondary' ? hrmProtChip('secondary') : '');
      var _hf2 = !!(hrmEnsure().focusUid && hrmEnsure().focusUid === m.id);
      return '<article class="hrm-mcard' + (isBoss ? ' hrm-row-boss' : '') + (_hf2 ? ' is-focus' : '') + '" data-uid="' + esc(m.id) + '">' +
        '<div class="hrm-mcard-top">' + avatar(m, 'md') +
          '<div class="hrm-mcard-main"><div class="hrm-mcard-line1"><span class="hrm-name">' + esc(m.name) + (m.alias ? ' <span class="hrm-alias">' + esc(m.alias) + '</span>' : '') + '</span>' + topChip + '</div>' +
          '<div class="hrm-mcard-line2">' + esc(m.role || '—') + (isBoss ? '' : ' · ' + esc(m.dept || '—')) + '</div>' +
          '<div class="hrm-mcard-line3"><span class="hrm-tabnum">' + esc(slotTxt) + '</span> · <span class="chip-xs hrm-chip-neutral">在岗</span>' + (m.temp ? ' ' + hrmTempBadge(m, false) : '') + '</div></div>' +
        '</div>' +
        '<div class="hrm-mcard-act">' + hrmActiveActHTML(m) + '</div>' +
      '</article>';
    }).join('');
  }
  function hrmActiveTableHTML(rows) {
    return '<div class="hrm-table" role="table" aria-label="在岗名册">' +
      '<div class="hrm-tr hrm-thead" role="row"><span class="hrm-td hrm-col-av" role="columnheader"></span><span class="hrm-td hrm-col-name" role="columnheader">伙伴</span><span class="hrm-td hrm-col-role" role="columnheader">职位</span><span class="hrm-td hrm-col-dept" role="columnheader">部门</span><span class="hrm-td hrm-col-slot" role="columnheader">工位</span><span class="hrm-td hrm-col-status" role="columnheader">状态</span><span class="hrm-td hrm-col-act" role="columnheader">操作</span></div>' +
      rows.map(hrmActiveRowHTML).join('') + '</div>';
  }
  function hrmActiveHTML() {
    var h = hrmEnsure();
    if (h.error && !h.loaded) return '<section class="card hrm-card"><div class="form-error show" role="alert">名册加载失败，请重试</div><div class="hrm-load-act"><button type="button" class="btn btn-sm" data-act="hrm-retry">重试</button></div></section>';
    var all = h.active || [], filtered = hrmFilteredActive();
    var partners = all.filter(function (x) { return !x.is_boss; }).length;
    var bossN = all.filter(function (x) { return x.is_boss; }).length;
    var countTxt = partners + ' 位伙伴 · ' + bossN + ' 位主位';
    var q = h.search || '';
    var head = '<section class="card hrm-card">' +
      '<div class="card-head hrm-card-head"><div class="card-title">在岗名册 <span class="count-pill">' + esc(countTxt) + '</span></div>' +
        '<div class="hrm-head-acts">' + (S.isBoss ? '<button type="button" class="btn btn-primary btn-sm hrm-new-btn" data-act="mb-new" data-focus-key="hrm-mb-new">' + icon('plus', 'ico-sm') + '<span>新增成员</span></button>' + '<button type="button" class="btn btn-sm hrm-dict-btn" data-act="mb-dict-open" data-focus-key="hrm-mb-dict-open"><span>部门与角色</span></button>' : '') + '</div>' +
        '<div class="hrm-search-wrap"><span class="hrm-search-ico" aria-hidden="true">' + icon('search') + '</span>' +
          '<input class="input hrm-search-input" id="hrmSearch" type="search" placeholder="搜索姓名、花名或职位" aria-label="搜索姓名、花名或职位" value="' + esc(q) + '" autocomplete="off">' +
          (q ? '<button type="button" class="hrm-search-clear" data-act="hrm-search-clear" aria-label="清空搜索">' + icon('x', 'ico-sm') + '</button>' : '') +
        '</div></div>' +
      '<div class="hrm-legend">保护级别说明：关键角色 / 二级保护为岗位信息标识；办理离职统一走常规确认（勾选确认＋交接备注选填）。</div>';
    var inner;
    if (h.loading && !h.loaded) {
      inner = '<div class="hrm-skeleton" aria-hidden="true">' + [1, 2, 3, 4, 5].map(function () { return '<div class="hrm-sk-row"><span class="hrm-sk-av"></span><span class="hrm-sk-lines"><span class="req-sk-line w40"></span><span class="req-sk-line w55"></span></span></div>'; }).join('') + '</div>';
    } else if (h.error) {
      inner = '<div class="form-error show" role="alert">名册加载失败，请重试</div><div class="hrm-load-act"><button type="button" class="btn btn-sm" data-act="hrm-retry">重试</button></div>';
    } else if (!filtered.length) {
      inner = '<div class="empty hrm-search-empty"><span class="empty-mark">' + icon('search') + '</span><div class="empty-title">没有找到匹配的成员</div><p class="empty-text">试试姓名、花名或职位，或清空搜索。</p><button type="button" class="btn btn-sm" data-act="hrm-search-clear">清空搜索</button></div>';
    } else {
      inner = '<div class="hrm-table-wrap">' + hrmActiveTableHTML(filtered) + '</div><div class="hrm-cards hrm-active-cards">' + hrmActiveCardsHTML(filtered) + '</div>';
    }
    return head + inner + '</section>';
  }
  function hrmRecruitHTML() {
    return m23RenderPage();
  }
  function hrmCindyView(m) {
    var rs = m.receipts || [], latest = rs.length ? rs[rs.length - 1] : null;
    var off = m.offboard || {};
    var c = (latest && latest.cindy) || {};
    var abnormal = String(c.abnormal_reason || '').trim();
    var statusText, statusCls;
    if (!latest) { statusText = '待 HRBP 回执'; statusCls = 'hrm-chip-neutral'; }
    else if (abnormal || latest.cindy_status === '异常') { statusText = '异常'; statusCls = 'hrm-chip-accent'; }
    else if (latest.result === '已处理' || latest.cindy_status === '伙伴已停用') { statusText = '已处理'; statusCls = 'hrm-chip-ok'; }
    else if (latest.result === '部分完成' || latest.cindy_status === '部分完成·待宿主处理') { statusText = '部分完成 · 待宿主处理'; statusCls = 'hrm-chip-rest'; }
    else { statusText = '待' + bossLabel(); statusCls = 'hrm-chip-wait'; }
    var sessionStopped = !!(latest && c.session_stopped === true);
    var partnerDisabled = !!(latest && c.partner_disabled === true);
    var t1 = off.left_at || m.left_at || '';
    var t2 = sessionStopped ? (c.session_stop_at || (latest && latest.receipt_at) || '') : '';
    var t3 = partnerDisabled ? (c.partner_disabled_at || m.cindy_disabled_at || '') : '';
    return {
      rs: rs, latest: latest, off: off, c: c, abnormal: abnormal, statusText: statusText, statusCls: statusCls,
      sessionStopped: sessionStopped, partnerDisabled: partnerDisabled, t1: t1, t2: t2, t3: t3,
      hint: statusText === ('待' + bossLabel()) ? '请在 Cindy 客户端伙伴管理中停用后，由 HRBP 回执确认。' : ''
    };
  }
  function hrmTimelineHTML(v) {
    function item(no, label, ok, time) {
      return '<span class="hrm-tl-item ' + (ok ? 'done' : 'todo') + '"><span class="hrm-tl-dot" aria-hidden="true">' + (ok ? '✓' : '○') + '</span>' + no + ' ' + label + ' ' + (ok ? esc(hrmFmtMD(time)) : time) + '</span>';
    }
    return '<div class="hrm-timeline">' +
      item('①', '平台已离职', !!v.t1, v.t1) +
      item('②', 'Cindy 活跃已停止', v.sessionStopped, v.sessionStopped ? v.t2 : '· 待回执') +
      item('③', 'Cindy 伙伴已停用', v.partnerDisabled, v.partnerDisabled ? v.t3 : '· 待' + bossLabel()) +
    '</div>';
  }
  function hrmCindyCellHTML(v) {
    return '<div class="hrm-cindy-cell"><span class="chip-xs ' + v.statusCls + '">' + esc(v.statusText) + '</span>' +
      (v.abnormal ? '<span class="hrm-abnormal-txt">' + esc(v.abnormal) + '</span>' : '') +
      hrmTimelineHTML(v) +
      (v.hint ? '<div class="hrm-cindy-hint">' + esc(v.hint) + '</div>' : '') + '</div>';
  }
  function hrmOffboardedRowHTML(m) {
    var v = hrmCindyView(m);
    var off = v.off;
    var slotId = (off.slot && off.slot.slot_id) || (m.slot && m.slot.slot_id) || '—';
    var orig = [m.role || '—', m.dept || '—', slotId].join(' · ');
    return '<div class="hrm-tr hrm-orow" role="row" data-uid="' + esc(m.id) + '">' +
      '<div class="hrm-td hrm-col-av" role="cell"><span class="hrm-off-av">' + avatar(m, 'md') + '</span></div>' +
      '<div class="hrm-td hrm-col-name" role="cell"><div class="hrm-name">' + esc(m.name) + (m.alias ? ' <span class="hrm-alias">' + esc(m.alias) + '</span>' : '') + '</div>' + (m.temp ? '<div class="hrm-sub">' + hrmTempBadge(m, true) + '</div>' : '') + '</div>' +
      '<div class="hrm-td hrm-col-orig" role="cell">' + esc(orig) + '</div>' +
      '<div class="hrm-td hrm-col-left" role="cell"><span class="hrm-tabnum">' + esc(hrmFmtDate(off.left_at || m.left_at)) + '</span></div>' +
      '<div class="hrm-td hrm-col-cindy" role="cell">' + hrmCindyCellHTML(v) + '</div>' +
      '<div class="hrm-td hrm-col-act" role="cell"><button type="button" class="btn btn-ghost btn-sm" data-act="hrm-archive-open" data-uid="' + esc(m.id) + '" data-focus-key="hrm-archive-' + esc(m.id) + '">查看</button></div>' +
    '</div>';
  }
  function hrmOffboardedCardsHTML(rows) {
    return rows.map(function (m) {
      var v = hrmCindyView(m);
      var off = v.off;
      var slotId = (off.slot && off.slot.slot_id) || (m.slot && m.slot.slot_id) || '—';
      var orig = [m.role || '—', m.dept || '—', slotId].join(' · ');
      return '<article class="hrm-mcard hrm-omcard" data-uid="' + esc(m.id) + '">' +
        '<div class="hrm-mcard-top"><span class="hrm-off-av">' + avatar(m, 'md') + '</span>' +
          '<div class="hrm-mcard-main"><div class="hrm-mcard-line1"><span class="hrm-name">' + esc(m.name) + (m.alias ? ' <span class="hrm-alias">' + esc(m.alias) + '</span>' : '') + '</span></div>' +
          (m.temp ? '<div class="hrm-mcard-line3">' + hrmTempBadge(m, true) + '</div>' : '') +
          '<div class="hrm-mcard-line2">' + esc(orig) + '</div>' +
          '<div class="hrm-mcard-line3">离职日期 <span class="hrm-tabnum">' + esc(hrmFmtDate(off.left_at || m.left_at)) + '</span></div></div></div>' +
        '<div class="hrm-omcard-cindy">' + hrmCindyCellHTML(v) + '</div>' +
        '<div class="hrm-mcard-act"><button type="button" class="btn btn-ghost btn-sm" data-act="hrm-archive-open" data-uid="' + esc(m.id) + '" data-focus-key="hrm-archive-' + esc(m.id) + '">查看</button></div>' +
      '</article>';
    }).join('');
  }
  function hrmOffboardedHTML() {
    var h = hrmEnsure();
    if (h.error && !h.loaded) return '<section class="card hrm-card"><div class="form-error show" role="alert">名册加载失败，请重试</div><div class="hrm-load-act"><button type="button" class="btn btn-sm" data-act="hrm-retry">重试</button></div></section>';
    var rows = h.offboarded || [];
    var head = '<section class="card hrm-card"><div class="card-head hrm-card-head"><div class="card-title">已离职 <span class="count-pill">' + rows.length + ' 人</span></div></div>';
    var inner;
    if (h.loading && !h.loaded) inner = '<div class="hrm-skeleton" aria-hidden="true">' + [1, 2, 3].map(function () { return '<div class="hrm-sk-row"><span class="hrm-sk-av"></span><span class="hrm-sk-lines"><span class="req-sk-line w40"></span><span class="req-sk-line w55"></span></span></div>'; }).join('') + '</div>';
    else if (h.error) inner = '<div class="form-error show" role="alert">名册加载失败，请重试</div><div class="hrm-load-act"><button type="button" class="btn btn-sm" data-act="hrm-retry">重试</button></div>';
    else if (!rows.length) inner = '<div class="empty"><span class="empty-mark">' + icon('idcard') + '</span><div class="empty-title">还没有已离职员工</div><p class="empty-text">办理离职后的成员会出现在这里，仅只读展示。</p></div>';
    else inner = '<div class="hrm-table-wrap"><div class="hrm-table hrm-otable" role="table" aria-label="已离职名单">' +
      '<div class="hrm-tr hrm-thead" role="row"><span class="hrm-td hrm-col-av" role="columnheader"></span><span class="hrm-td hrm-col-name" role="columnheader">伙伴</span><span class="hrm-td hrm-col-orig" role="columnheader">原职位 / 部门 / 原工位</span><span class="hrm-td hrm-col-left" role="columnheader">离职日期</span><span class="hrm-td hrm-col-cindy" role="columnheader">Cindy 三档状态</span><span class="hrm-td hrm-col-act" role="columnheader">操作</span></div>' +
      rows.map(hrmOffboardedRowHTML).join('') + '</div></div><div class="hrm-cards hrm-offboarded-cards">' + hrmOffboardedCardsHTML(rows) + '</div>';
    return head + inner + '</section>';
  }
  function hrmLogActionLabel(r) {
    if (r.action === 'offboard') { var lt = r.meta && r.meta.left_type; return (lt && lt !== '正式') ? lt : (r.action_label || '办理离职'); }
    return r.action_label || r.action || '—';
  }
  function hrmLogActionChip(r) {
    var cls = r.action === 'cindy_receipt' ? 'brand' : 'gray';
    return '<span class="chip-xs ' + cls + '">' + esc(hrmLogActionLabel(r)) + '</span>';
  }
  function hrmLogResultChip(r) {
    var res = String((r.meta && r.meta.result) || r.result || '').trim();
    if (res === 'ok' || res === '成功') return '<span class="chip-xs ok">成功</span>';
    if (/fail|denied|error/i.test(res)) return '<span class="chip-xs accent">失败</span>';
    if (r.action === 'cindy_receipt') {
      if (r.meta && r.meta.abnormal) return '<span class="chip-xs hrm-chip-rest">部分完成</span>';
      if (res === '已处理') return '<span class="chip-xs ok">成功</span>';
      return '<span class="chip-xs hrm-chip-rest">部分完成</span>';
    }
    if (res === '部分完成' || res === 'partial') return '<span class="chip-xs hrm-chip-rest">部分完成</span>';
    if (res) return '<span class="chip-xs hrm-chip-rest">' + esc(res) + '</span>';
    return '<span class="chip-xs hrm-chip-neutral">—</span>';
  }
  function hrmLogsHTML() {
    var h = hrmEnsure();
    if (h.error && !h.loaded) return '<section class="card hrm-card"><div class="form-error show" role="alert">名册加载失败，请重试</div><div class="hrm-load-act"><button type="button" class="btn btn-sm" data-act="hrm-retry">重试</button></div></section>';
    var all = h.changes || [];
    var rows = all.slice(0, h.changesLimit || 20);
    var head = '<section class="card hrm-card"><div class="card-head hrm-card-head"><div class="card-title">变动记录</div><span class="hrm-card-note">仅展示元数据，按时间倒序</span></div>';
    var inner;
    if (h.loading && !h.loaded) inner = '<div class="hrm-skeleton" aria-hidden="true">' + [1, 2, 3, 4, 5].map(function () { return '<div class="hrm-sk-row"><span class="hrm-sk-lines"><span class="req-sk-line w40"></span><span class="req-sk-line w55"></span></span></div>'; }).join('') + '</div>';
    else if (h.error) inner = '<div class="form-error show" role="alert">名册加载失败，请重试</div><div class="hrm-load-act"><button type="button" class="btn btn-sm" data-act="hrm-retry">重试</button></div>';
    else if (!rows.length) inner = '<div class="empty"><span class="empty-mark">' + icon('file') + '</span><div class="empty-title">暂无变动记录</div><p class="empty-text">办理离职与录入回执后，这里会记录变动元数据。</p></div>';
    else {
      inner = '<div class="hrm-table-wrap"><div class="hrm-table hrm-ltable" role="table" aria-label="变动记录">' +
        '<div class="hrm-tr hrm-thead" role="row"><span class="hrm-td hrm-l-time" role="columnheader">时间</span><span class="hrm-td hrm-l-actor" role="columnheader">操作人</span><span class="hrm-td hrm-l-act" role="columnheader">动作</span><span class="hrm-td hrm-l-obj" role="columnheader">对象</span><span class="hrm-td hrm-l-dept" role="columnheader">部门</span><span class="hrm-td hrm-l-slot" role="columnheader">工位</span><span class="hrm-td hrm-l-res" role="columnheader">结果</span></div>' +
        rows.map(function (r) {
          return '<div class="hrm-tr hrm-lrow" role="row"><span class="hrm-td hrm-l-time hrm-tabnum">' + esc(hrmFmtDT(r.time || r.created_at)) + '</span><span class="hrm-td hrm-l-actor">' + esc(r.actor_name || r.actor || '—') + '</span><span class="hrm-td hrm-l-act">' + hrmLogActionChip(r) + '</span><span class="hrm-td hrm-l-obj">' + esc(r.employee_name || r.employee_id || '—') + '</span><span class="hrm-td hrm-l-dept">' + esc(r.dept || '—') + '</span><span class="hrm-td hrm-l-slot hrm-tabnum">' + esc(r.slot_id || '—') + '</span><span class="hrm-td hrm-l-res">' + hrmLogResultChip(r) + '</span></div>';
        }).join('') + '</div></div>' +
        '<div class="hrm-logs-cards">' + rows.map(function (r) {
          return '<article class="hrm-lcard"><div class="hrm-lcard-line1">' + hrmLogActionChip(r) + ' <span class="hrm-lcard-obj">' + esc(r.employee_name || r.employee_id || '—') + '</span> · ' + hrmLogResultChip(r) + '</div>' +
            '<div class="hrm-lcard-line2">' + esc(hrmFmtDT(r.time || r.created_at)) + ' · ' + esc(r.actor_name || r.actor || '—') + ' · ' + esc(r.dept || '—') + ' · ' + esc(r.slot_id || '—') + '</div></article>';
        }).join('') + '</div>';
      if (all.length > rows.length) inner += '<div class="hrm-more-row"><button type="button" class="btn btn-ghost btn-sm" data-act="hrm-more-logs">显示更多</button></div>';
    }
    return head + inner + '</section>';
  }
  function renderHrmPage() {
    var h = hrmEnsure(); var tab = h.tab || 'active';
    var body = tab === 'recruit' ? hrmRecruitHTML() : (tab === 'offboarded' ? hrmOffboardedHTML() : (tab === 'logs' ? hrmLogsHTML() : hrmActiveHTML()));
    return '<div class="hrm-page"><div class="page-head hrm-head"><div><h1 class="page-title">人事</h1>' +
      '<p class="page-sub">管理在岗名册、办理离职与查看人事变动记录；伙伴实时状态与工作内容见『伙伴名册』。仅' + esc(bossLabel()) + '可见。</p></div></div>' +
      '<div class="seg hrm-tabs" role="tablist" aria-label="人事页签">' + HRM_TABS.map(function (t) {
        return '<a class="seg-btn' + (t.key === tab ? ' active' : '') + '" role="tab" aria-selected="' + (t.key === tab ? 'true' : 'false') + '" href="' + t.href + '">' + esc(t.label) + '</a>';
      }).join('') + '</div>' + body + '</div>';
  }

  // ---- 办理离职弹窗（三档共用骨架） ----
  function hrmShowModal(inner, kind, focusKey) {
    var html = '<div class="modal-backdrop hrm-backdrop"><div class="modal modal-wide hrm-modal" role="dialog" aria-modal="true" aria-labelledby="hrmModalTitle" tabindex="-1">' + inner + '</div></div>';
    hrShowModal(html, kind, focusKey || 'hrm-cancel');
  }
  function hrmCloseModal() {
    if (S.modalBusy) return;
    var h = hrmEnsure(); h.modal = null;
    closeModal();
  }
  function hrmOpenOffboardModal(uid) {
    var r = hrmFindMember(uid); if (!r || r.list !== 'active') return;
    var m = r.m;
    if (m.is_boss) return;
    var h = hrmEnsure();
    h.modal = { kind: 'offboard', uid: uid, touchedName: false, touchedReason: false };
    hrmRenderOffboardModal();
  }
  function hrmObjectCardHTML(m, chipHtml) {
    var slotTxt = (m.slot && m.slot.slot_id) ? m.slot.slot_id : '—';
    return '<div class="hrm-objcard">' + avatar(m, 'md') +
      '<div class="hrm-objcard-main"><div class="hrm-objcard-name">' + esc(m.name) + (m.alias ? ' <span class="hrm-alias">' + esc(m.alias) + '</span>' : '') + '</div>' +
      '<div class="hrm-objcard-sub">' + esc(m.role || '—') + ' · ' + esc(m.dept || '—') + ' · ' + esc(slotTxt) + '</div></div>' + (chipHtml || '') + '</div>';
  }
  function hrmConsequencesHTML(m) {
    var slotTxt = (m.slot && m.slot.slot_id) ? m.slot.slot_id : '—';
    return '<div class="hrm-conseq"><div class="hrm-conseq-title">办理后立即生效，且不能在本页撤回：</div>' +
      '<div class="hrm-conseq-group"><div class="hrm-conseq-gt">账号与工位</div><ul class="hrm-conseq-list">' +
        '<li>工位 ' + esc(slotTxt) + ' 立即释放，回到 ' + esc(m.dept || '—') + ' 预留工位池，2D 地图恢复虚线预留；登录与全部 MCP 令牌立即失效。</li>' +
        '<li>自动退出所有平台群（群里留系统消息「' + esc(m.name) + ' 已离职，已退出群聊」）；从邀请候选、私聊新会话移除；' + esc(bossLabel()) + '历史会话标「已离职」只读保留。</li>' +
        '<li>历史日报 / 想法 / 汇报 / 群聊 / 审计保留署名；写入离职档案与交接留痕；Cindy 侧由 HRBP 按流程处理并回执（先显示「平台已离职」「Cindy 伙伴待停用」）。</li>' +
      '</ul></div></div>';
  }
  function hrmRenderOffboardModal() {
    var h = hrmEnsure(); var md = h.modal; if (!md || md.kind !== 'offboard') return;
    var r = hrmFindMember(md.uid); if (!r || r.list !== 'active') return;
    var m = r.m; var lvl = m.protection_level || 'normal';
    var subtitle = '办理后将立即生效，请确认已知晓以下后果。';
    var objChip = lvl === 'secondary' ? hrmProtChip('secondary') : (lvl === 'hard' ? hrmProtChip('hard') : '<span class="chip-xs hrm-chip-neutral">常规</span>');
    var vacancy = hrmIsSingleHolder(m) ? '<div class="notice-bar warn hrm-vacancy"><span class="hrm-vacancy-ico" aria-hidden="true">' + icon('alert') + '</span><span>该岗位目前只有 1 人在岗，离职后岗位空缺，HRBP 将按《核心岗位保障》启动接任与交接安排。</span></div>' : '';
    var confirmHtml = '<label class="hrm-check-row"><input type="checkbox" id="hrmOffConfirm" name="confirm" value="1"><span class="hrm-check-box" aria-hidden="true">' + icon('check', 'ico-sm') + '</span><span>我已知晓以上后果，确认办理离职</span></label>' +
      '<div class="hrm-field"><div class="hrm-field-top"><label for="hrmHandover">交接备注（选填）</label><span class="hrm-count" id="hrmHandoverCount">0/200</span></div>' +
      '<textarea class="textarea" id="hrmHandover" name="handover_note" rows="2" maxlength="200" placeholder="交接事项、待跟进说明等（选填，200 字以内）"></textarea></div>';
    var inner = '<div class="modal-head hrm-modal-head"><div><div class="modal-title" id="hrmModalTitle">为 ' + esc(m.name) + ' 办理离职？</div><div class="modal-sub">' + esc(subtitle) + '</div></div>' +
      '<button type="button" class="modal-x" data-act="hrm-modal-close" aria-label="关闭">' + icon('x') + '</button></div>' +
      '<form data-form="hrm-offboard" data-uid="' + esc(m.id) + '" novalidate>' +
      '<div class="modal-body hrm-modal-body">' +
        '<div class="form-error" id="hrmModalErr" role="alert"></div>' +
        hrmObjectCardHTML(m, objChip) + hrmConsequencesHTML(m) + vacancy +
        '<div class="hrm-confirm-zone">' + confirmHtml + '</div>' +
        '<div class="hrm-need" id="hrmNeed" aria-live="polite"></div>' +
      '</div>' +
      '<div class="modal-foot hrm-modal-foot"><button type="button" class="btn" data-act="hrm-modal-close" data-focus-key="hrm-cancel">取消</button>' +
        '<button type="submit" class="btn btn-danger-solid hrm-offsubmit" id="hrmOffSubmit">确认办理离职</button></div></form>';
    hrmShowModal(inner, 'hrm-offboard', 'hrm-cancel');
    hrmOffUpdate();
  }
  function hrmOffUpdate() {
    var h = hrmEnsure(); var md = h.modal; if (!md || md.kind !== 'offboard') return;
    var btn = document.getElementById('hrmOffSubmit'); var need = document.getElementById('hrmNeed');
    if (!btn) return;
    var cb = document.getElementById('hrmOffConfirm'); var hn = document.getElementById('hrmHandover');
    if (!cb) return;
    var hcnt = document.getElementById('hrmHandoverCount'); if (hcnt && hn) hcnt.textContent = hn.value.length + '/200';
    btn.disabled = !cb.checked;
    if (need) need.textContent = cb.checked ? '' : '还需：勾选「我已知晓以上后果」';
  }
  async function hrmSubmitOffboard(f, submitBtn) {
    var h = hrmEnsure(); var md = h.modal; if (!md || md.kind !== 'offboard') return;
    var r = hrmFindMember(md.uid); if (!r || r.list !== 'active') return;
    var m = r.m; var lvl = m.protection_level || 'normal';
    var errBox = document.getElementById('hrmModalErr');
    function showError(msg) { if (errBox) { errBox.textContent = msg; errBox.classList.add('show'); } }
    var cb = document.getElementById('hrmOffConfirm'); var hn = document.getElementById('hrmHandover');
    if (!cb || !cb.checked) { hrmOffUpdate(); setTimeout(hrmOffUpdate, 0); return; }
    var body = { confirm: true, handover_note: hn ? hn.value.trim() : '' };
    if (submitBtn) { submitBtn.dataset.label = submitBtn.innerHTML; submitBtn.textContent = '正在办理…'; submitBtn.setAttribute('aria-busy', 'true'); }
    try {
      await api('/api/hr/members/' + encodeURIComponent(m.id) + '/offboard', { method: 'POST', body: body });
      var name = m.name;
      h.modal = null;
      closeModal();
      notify('已为 ' + name + ' 办理离职');
      await hrmLoadAll();
      render();
    } catch (e) {
      var code = (e && e.code) || (e && e.data && e.data.code) || '';
      var status = (e && e.status) || 0;
      if (code === 'protected_role') { h.modal = null; closeModal(); notifyWarn('该成员是关键角色，不可开除'); await hrmLoadAll(); render(); return; }
      var msg = '办理失败，请重试';
      if (code === 'confirm_required') msg = '请先勾选「我已知晓以上后果」再提交';
      else if (code === 'secondary_confirm_required') msg = '确认信息不完整：请核对姓名并填写 2–100 字原因';
      else if (code === 'already_offboarded' || status === 409) msg = '该员工已离职，请刷新列表';
      else if (e && e.message) msg = e.message;
      showError(msg); notifyWarn(msg);
      if (code === 'already_offboarded' || status === 409) { try { await hrmLoadAll(); } catch (e2) { /* noop */ } }
      if (submitBtn) { submitBtn.disabled = false; submitBtn.removeAttribute('aria-busy'); }
    }
  }

  // ---- 离职档案（只读弹层）与 Cindy 三档回执录入 ----
  function hrmActionLabels(actions) {
    return (actions || []).map(function (a) { return HRM_ACTION_LABELS[a] || String(a); });
  }
  function hrmOpenArchiveModal(uid) {
    var r = hrmFindMember(uid); if (!r || r.list !== 'offboarded') {
      var r2 = hrmFindMember(uid); if (r2) r = r2; else return;
    }
    var m = r.m; var v = hrmCindyView(m); var off = v.off;
    var h = hrmEnsure();
    var slotId = (off.slot && off.slot.slot_id) || (m.slot && m.slot.slot_id) || '—';
    var lvl = off.protection_level || m.protection_level || 'normal';
    var lvlChip = lvl === 'secondary' ? hrmProtChip('secondary') : (lvl === 'hard' ? hrmProtChip('hard') : '<span class="chip-xs hrm-chip-neutral">常规</span>');
    var isTemp = m.employee_type === 'temp' || !!m.temp;
    var leftType = isTemp ? (off.left_type || '临时员工办理离职') : '办理离职';
    var actorName = off.actor === 'boss' ? bossLabel() : (off.actor || bossLabel());
    var latest = v.latest;
    var actionsTxt = latest && latest.actions && latest.actions.length ? hrmActionLabels(latest.actions).join(' / ') : '—';
    var receiptsHtml = '';
    if (v.rs.length) {
      receiptsHtml = '<div class="hrm-receipts"><div class="hrm-sec-title">回执版本记录</div>' + v.rs.map(function (rc) {
        var abn = rc.cindy && rc.cindy.abnormal_reason ? String(rc.cindy.abnormal_reason).trim() : '';
        return '<div class="hrm-receipt-row"><div class="hrm-receipt-head"><span class="chip-xs brand">v' + esc(rc.version) + '</span> <span class="hrm-receipt-meta">' + esc(rc.receipt_by || bossLabel()) + ' · ' + esc(hrmFmtDT(rc.receipt_at)) + '</span> <span class="chip-xs ' + (abn ? 'hrm-chip-accent' : (rc.result === '已处理' ? 'hrm-chip-ok' : (rc.result === '部分完成' ? 'hrm-chip-rest' : 'hrm-chip-wait'))) + '">' + esc(abn ? '异常' : (rc.result || '—')) + '</span></div>' +
          '<div class="hrm-receipt-line">Cindy 状态：' + esc(rc.cindy_status || '—') + (rc.receipt_no ? ' · 回执编号：' + esc(rc.receipt_no) : '') + '</div>' +
          '<div class="hrm-receipt-line">动作：' + esc(rc.actions && rc.actions.length ? hrmActionLabels(rc.actions).join(' / ') : '—') + '</div>' +
          (abn ? '<div class="hrm-receipt-line hrm-abnormal-txt">异常原因：' + esc(abn) + '</div>' : '') +
          (rc.cindy && rc.cindy.note ? '<div class="hrm-receipt-line">备注：' + esc(rc.cindy.note) + '</div>' : '') +
        '</div>';
      }).join('') + '</div>';
    }
    var hintHtml = v.hint ? '<div class="hrm-cindy-hint hrm-archive-hint">' + esc(v.hint) + '</div>' : '';
    var resultTxt = latest ? (v.abnormal ? '异常' : (latest.result || '—')) : '—';
    var content =
      '<div class="modal-head hrm-modal-head"><div><div class="modal-title" id="hrmModalTitle">' + esc(m.name) + ' · 离职档案 <span class="chip-xs hrm-chip-neutral">只读</span></div></div>' +
      '<button type="button" class="modal-x" data-act="hrm-modal-close" aria-label="关闭">' + icon('x') + '</button></div>' +
      '<div class="modal-body hrm-modal-body hrm-archive-body">' +
        '<div class="hrm-objcard hrm-archive-id"><span class="hrm-off-av">' + avatar(m, 'md') + '</span>' +
          '<div class="hrm-objcard-main"><div class="hrm-objcard-name">' + esc(m.name) + (m.alias ? ' <span class="hrm-alias">' + esc(m.alias) + '</span>' : '') + (m.temp ? ' ' + hrmTempBadge(m, true) : '') + '</div>' +
          '<div class="hrm-objcard-sub">原' + esc(m.role || '—') + ' · ' + esc(m.dept || '—') + ' · ' + esc(slotId) + '</div>' +
          '<div class="hrm-objcard-sub">离职日期：' + esc(hrmFmtDate(off.left_at || m.left_at)) + '</div></div>' + lvlChip + '</div>' +
        '<div class="hrm-sec-title">离职信息</div><div class="hrm-kv">' +
          '<div class="hrm-kv-row"><span class="hrm-kv-k">办理人</span><span class="hrm-kv-v">' + esc(actorName) + '</span></div>' +
          '<div class="hrm-kv-row"><span class="hrm-kv-k">办理时间</span><span class="hrm-kv-v">' + esc(hrmFmtDT(off.left_at || m.left_at)) + '</span></div>' +
          '<div class="hrm-kv-row"><span class="hrm-kv-k">离职类型</span><span class="hrm-kv-v">' + esc(leftType) + '</span></div>' +
          '<div class="hrm-kv-row"><span class="hrm-kv-k">离职原因</span><span class="hrm-kv-v">' + esc(off.reason || '—') + '</span></div>' +
          '<div class="hrm-kv-row"><span class="hrm-kv-k">交接备注</span><span class="hrm-kv-v">' + esc(off.handover_note || '—') + '</span></div>' +
          (isTemp ? '<div class="hrm-kv-row"><span class="hrm-kv-k">离岗评价归档状态</span><span class="hrm-kv-v">' + esc((m.temp && m.temp.exit_eval_status) || '—') + '</span></div>' : '') +
        '</div>' +
        '<div class="hrm-sec-title">Cindy 三档回执</div>' +
        '<div class="hrm-cindy-cell hrm-archive-cindy"><span class="chip-xs ' + v.statusCls + '">' + esc(v.statusText) + '</span>' + (v.abnormal ? ' <span class="hrm-abnormal-txt">' + esc(v.abnormal) + '</span>' : '') + hrmTimelineHTML(v) + hintHtml +
          '<div class="hrm-archive-result">回执结论：' + esc(resultTxt) + (latest ? (' · 操作摘要：' + esc(actionsTxt)) : '') + '</div>' +
          (latest && latest.receipt_no ? '<div class="hrm-archive-result">回执编号：' + esc(latest.receipt_no) + '</div>' : '') +
        '</div>' + receiptsHtml +
      '</div>' +
      '<div class="modal-foot hrm-modal-foot">' +
        ((!latest || latest.result !== '已处理') ? '<button type="button" class="btn btn-soft btn-sm" data-act="hrm-receipt-open" data-uid="' + esc(m.id) + '" data-focus-key="hrm-receipt-open">录入回执</button>' : '') +
        '<button type="button" class="btn" data-act="hrm-modal-close" data-focus-key="hrm-cancel">关闭</button>' +
      '</div>';
    h.modal = { kind: 'archive', uid: uid };
    hrmShowModal(content, 'hrm-archive', 'hrm-cancel');
  }
  function hrmOpenReceiptModal(uid) {
    var r = hrmFindMember(uid); if (!r) return;
    var m = r.m; if (!m.offboard) return;
    var h = hrmEnsure();
    h.modal = { kind: 'receipt', uid: uid, touched: false };
    var nowLocal = hrmNowLocalInput();
    var modeOpts = '<option value="pending">待宿主接口（pending）</option><option value="client_manual" selected>客户端手动停用（client_manual）</option><option value="host_api">宿主接口停用（host_api）</option>';
    var inner = '<div class="modal-head hrm-modal-head"><div><div class="modal-title" id="hrmModalTitle">Cindy 回执录入 · ' + esc(m.name) + '</div>' +
      '<div class="modal-sub">只勾选实际发生的事实；回执结论与 Cindy 状态由系统自动计算。</div></div>' +
      '<button type="button" class="modal-x" data-act="hrm-modal-close" aria-label="关闭">' + icon('x') + '</button></div>' +
      '<form data-form="hrm-receipt" data-uid="' + esc(m.id) + '" novalidate>' +
      '<div class="modal-body hrm-modal-body hrm-receipt-body">' +
        '<div class="form-error" id="hrmRcErrBox" role="alert"></div>' +
        '<div class="hrm-sec-title">事实勾选</div>' +
        '<label class="hrm-check-row"><input type="checkbox" id="hrmRcSession" name="session_stopped" value="1"><span class="hrm-check-box" aria-hidden="true">' + icon('check', 'ico-sm') + '</span><span>Cindy 活跃已停止</span></label>' +
        '<div class="hrm-subfields" id="hrmRcSessionBox" hidden><div class="hrm-field"><label for="hrmRcSessionAt">停止时间</label><input class="input" id="hrmRcSessionAt" name="session_stop_at" type="datetime-local" value="' + esc(nowLocal) + '"></div></div>' +
        '<label class="hrm-check-row"><input type="checkbox" id="hrmRcPartner" name="partner_disabled" value="1"><span class="hrm-check-box" aria-hidden="true">' + icon('check', 'ico-sm') + '</span><span>Cindy 伙伴已停用</span></label>' +
        '<div class="hrm-subfields" id="hrmRcPartnerBox" hidden>' +
          '<div class="hrm-field"><label for="hrmRcPartnerBy">操作人</label><input class="input" id="hrmRcPartnerBy" name="partner_disabled_by" type="text" value="HRBP" placeholder="请输入操作人" autocomplete="off"></div>' +
          '<div class="hrm-field"><label for="hrmRcPartnerAt">停用时间</label><input class="input" id="hrmRcPartnerAt" name="partner_disabled_at" type="datetime-local" value="' + esc(nowLocal) + '"></div>' +
          '<div class="hrm-field"><label for="hrmRcPartnerMode">停用方式</label><select class="select hrm-select" id="hrmRcPartnerMode" name="partner_disable_mode">' + modeOpts + '</select></div>' +
        '</div>' +
        '<div class="hrm-hint">未勾选时不显示已停用；系统不会默认完成任何一项。</div>' +
        '<div class="hrm-sec-title">已执行动作（多选，选填）</div>' +
        '<div class="hrm-actions-checks">' +
          '<label class="hrm-check-row hrm-check-inline"><input type="checkbox" id="hrmRcActionSession" name="actions" value="stopped_session"><span class="hrm-check-box" aria-hidden="true">' + icon('check', 'ico-sm') + '</span><span>已停止活跃会话</span></label>' +
          '<label class="hrm-check-row hrm-check-inline"><input type="checkbox" id="hrmRcActionTasks" name="actions" value="stopped_running_tasks"><span class="hrm-check-box" aria-hidden="true">' + icon('check', 'ico-sm') + '</span><span>已停止在途任务</span></label>' +
        '</div>' +
        '<div class="hrm-field"><label for="hrmRcAbnormal">异常原因（选填）</label><input class="input" id="hrmRcAbnormal" name="abnormal_reason" type="text" maxlength="200" placeholder="如：宿主接口待建 / 伙伴停用失败（选填）" autocomplete="off"></div>' +
        '<div class="hrm-field"><label for="hrmRcNote">备注（选填）</label><textarea class="textarea" id="hrmRcNote" name="note" rows="2" maxlength="200" placeholder="备注（选填）"></textarea></div>' +
        '<div class="hrm-field"><label for="hrmRcNo">回执编号（选填）</label><input class="input" id="hrmRcNo" name="receipt_no" type="text" maxlength="80" placeholder="回执编号（选填）" autocomplete="off"></div>' +
        '<div class="hrm-derived" aria-live="polite"><div class="hrm-derived-head"><span class="chip-xs hrm-chip-neutral">系统自动</span><span>只读展示服务端派生结果；不可手改</span><span class="hrm-derived-tag">预览 · 以服务端回写为准</span></div>' +
          '<div class="hrm-kv"><div class="hrm-kv-row"><span class="hrm-kv-k">回执结论 result</span><span class="hrm-kv-v" id="hrmPvResult">—</span></div>' +
          '<div class="hrm-kv-row"><span class="hrm-kv-k">Cindy 状态 cindy_status</span><span class="hrm-kv-v" id="hrmPvStatus">—</span></div>' +
          '<div class="hrm-kv-row"><span class="hrm-kv-k">伙伴停用时间 cindy_disabled_at</span><span class="hrm-kv-v" id="hrmPvDisabled">—</span></div></div></div>' +
        '<div class="hrm-err" id="hrmRcErr" role="alert"></div>' +
        '<div class="hrm-need" id="hrmRcNeed" aria-live="polite"></div>' +
      '</div>' +
      '<div class="modal-foot hrm-modal-foot"><button type="button" class="btn" data-act="hrm-modal-close" data-focus-key="hrm-receipt-cancel">取消</button>' +
        '<button type="submit" class="btn btn-primary hrm-rcsubmit" id="hrmRcSubmit">提交回执</button></div></form>';
    hrmShowModal(inner, 'hrm-receipt', 'hrm-receipt-cancel');
    hrmReceiptUpdate();
  }
  function hrmReceiptUpdate() {
    var h = hrmEnsure(); var md = h.modal; if (!md || md.kind !== 'receipt') return;
    var r = hrmFindMember(md.uid); if (!r) return;
    var m = r.m;
    var sEl = document.getElementById('hrmRcSession'), pEl = document.getElementById('hrmRcPartner');
    var sBox = document.getElementById('hrmRcSessionBox'), pBox = document.getElementById('hrmRcPartnerBox');
    var sAt = document.getElementById('hrmRcSessionAt'), pBy = document.getElementById('hrmRcPartnerBy'), pAt = document.getElementById('hrmRcPartnerAt'), pMode = document.getElementById('hrmRcPartnerMode');
    var abEl = document.getElementById('hrmRcAbnormal');
    var btn = document.getElementById('hrmRcSubmit'), need = document.getElementById('hrmRcNeed'), err = document.getElementById('hrmRcErr');
    if (!sEl || !pEl || !btn) return;
    var sOn = !!sEl.checked, pOn = !!pEl.checked;
    if (sBox) sBox.hidden = !sOn;
    if (pBox) pBox.hidden = !pOn;
    var abText = abEl ? abEl.value.trim() : '';
    var sTime = sAt ? sAt.value : '';
    var pByVal = pBy ? pBy.value.trim() : '';
    var pTime = pAt ? pAt.value : '';
    var pModeVal = pMode ? pMode.value : '';
    var inconsistent = pOn && !sOn;
    var missingItem = (sOn && !sTime) || (pOn && (!pByVal || !pTime || !pModeVal));
    var derivedResult = pOn ? '已处理' : (sOn ? '部分完成' : '待宿主/待' + bossLabel());
    var derivedStatus = abText ? '异常' : (pOn ? '伙伴已停用' : (sOn ? '部分完成·待宿主处理' : '待宿主/待' + bossLabel()));
    var pvResult = document.getElementById('hrmPvResult'), pvStatus = document.getElementById('hrmPvStatus'), pvDisabled = document.getElementById('hrmPvDisabled');
    if (pvResult) pvResult.textContent = derivedResult;
    if (pvStatus) pvStatus.textContent = derivedStatus + (abText ? '（' + abText + '）' : '');
    if (pvDisabled) pvDisabled.textContent = pOn ? (pTime ? hrmFmtDT(pTime) : '—') : '—';
    var canSubmit = !inconsistent && !missingItem;
    btn.disabled = !canSubmit;
    if (inconsistent) {
      btn.disabled = true;
      if (need) need.textContent = '勾选「Cindy 伙伴已停用」前，请先勾选「Cindy 活跃已停止」';
      if (err) { err.textContent = ''; err.classList.remove('show'); }
    } else if (missingItem) {
      btn.disabled = true;
      if (need) need.textContent = '';
      if (err) { err.textContent = '请补齐该项的时间、操作人与方式'; err.classList.add('show'); }
    } else if (!sOn && !pOn && !abText) {
      if (err) { err.textContent = ''; err.classList.remove('show'); }
      if (need) need.textContent = '未勾选任何完成项，将按「待宿主/待' + bossLabel() + '」记录';
    } else {
      if (err) { err.textContent = ''; err.classList.remove('show'); }
      if (need) need.textContent = '';
    }
  }
  async function hrmSubmitReceipt(f, submitBtn) {
    var h = hrmEnsure(); var md = h.modal; if (!md || md.kind !== 'receipt') return;
    var r = hrmFindMember(md.uid); if (!r) return;
    var m = r.m; if (!m.offboard) return;
    var sEl = document.getElementById('hrmRcSession'), pEl = document.getElementById('hrmRcPartner');
    var sAt = document.getElementById('hrmRcSessionAt'), pBy = document.getElementById('hrmRcPartnerBy'), pAt = document.getElementById('hrmRcPartnerAt'), pMode = document.getElementById('hrmRcPartnerMode');
    var abEl = document.getElementById('hrmRcAbnormal'), noteEl = document.getElementById('hrmRcNote'), noEl = document.getElementById('hrmRcNo');
    var sOn = !!(sEl && sEl.checked), pOn = !!(pEl && pEl.checked);
    var abText = abEl ? abEl.value.trim() : '';
    var sTime = sAt ? sAt.value : '', pByVal = pBy ? pBy.value.trim() : '', pTime = pAt ? pAt.value : '', pModeVal = pMode ? pMode.value : '';
    if ((pOn && !sOn) || (sOn && !sTime) || (pOn && (!pByVal || !pTime || !pModeVal))) { md.touched = true; hrmReceiptUpdate(); setTimeout(hrmReceiptUpdate, 0); return; }
    var actions = [];
    ['hrmRcActionSession', 'hrmRcActionTasks'].forEach(function (id) { var el = document.getElementById(id); if (el && el.checked) actions.push(el.value); });
    var cindy = {
      session_stopped: sOn,
      session_stop_at: sOn ? hrmLocalToIso(sTime) : '',
      partner_disabled: pOn,
      partner_disable_mode: pOn ? pModeVal : '',
      partner_disabled_by: pOn ? pByVal : '',
      partner_disabled_at: pOn ? hrmLocalToIso(pTime) : '',
      abnormal_reason: abText,
      note: noteEl ? noteEl.value.trim() : ''
    };
    var body = { offboard_id: m.offboard.offboard_id || m.offboard.id || '', receipt_at: hrmIsoNow(), actions: actions, cindy: cindy };
    var noVal = noEl ? noEl.value.trim() : ''; if (noVal) body.receipt_no = noVal;
    if (submitBtn) { submitBtn.dataset.label = submitBtn.innerHTML; submitBtn.textContent = '正在提交…'; submitBtn.setAttribute('aria-busy', 'true'); }
    try {
      await api('/api/hr/members/' + encodeURIComponent(m.id) + '/cindy-offboard-confirm', { method: 'POST', body: body });
      h.modal = null;
      closeModal();
      notify('回执已录入');
      await hrmLoadAll();
      render();
    } catch (e) {
      var code = (e && e.code) || (e && e.data && e.data.code) || '';
      var msg = '提交回执失败，请重试';
      if (code === 'receipt_inconsistent') msg = (e && e.data && e.data.error) || '事实组合矛盾，请核对后重试';
      else if (code === 'self_reported_field') msg = '状态由系统自动计算，请勿提交自报字段';
      else if (e && e.message) msg = e.message;
      var errBox = document.getElementById('hrmRcErrBox');
      if (errBox) { errBox.textContent = msg; errBox.classList.add('show'); }
      notifyWarn(msg);
      if (submitBtn) { submitBtn.disabled = false; submitBtn.removeAttribute('aria-busy'); }
    }
  }
  function hrmModalInput(t) {
    var h = hrmEnsure(); if (!h.modal) return;
    var modalEl = t && t.closest ? t.closest('.hrm-modal') : null; if (!modalEl) return;
    if (h.modal.kind === 'offboard') hrmOffUpdate();
    else if (h.modal.kind === 'receipt') hrmReceiptUpdate();
  }
  async function hrmRetry() {
    var h = hrmEnsure(); h.loading = !h.loaded; h.error = '';
    render();
    await hrmLoadAll();
    render();
  }

  // ---------- 详情弹窗 ----------
  function reqKV(label, valHtml) {
    return '<div class="req-kv-row"><dt class="req-kv-k">' + esc(label) + '</dt><dd class="req-kv-v">' + (valHtml === '' || valHtml == null ? '—' : valHtml) + '</dd></div>';
  }
  // R-406：详情弹窗内容拆成可局部更新的 parts；只读详情刷新时原地 patch，不重建弹窗 DOM、不重置弹窗内滚动
  function reqDetailParts(item, missing, projects) {
    var proj = reqProjectName(item.projectId, projects);
    var owner = String(item.owner || '').trim();
    var collab = (Array.isArray(item.collaborators) ? item.collaborators : []).filter(function (x) { return x && String(x).trim(); }).map(function (x) { return String(x); });
    var st = String(item.status || '待开始');
    var due = reqDueInfo(item);
    var dueHtml = '未设';
    if (item.dueDate) {
      dueHtml = esc(item.dueDate) + reqDueFlagHTML(due);
    }
    var kv = reqKV('所属项目', esc(proj)) +
      reqKV('分类', item.category ? esc(item.category) : '—') +
      reqKV('负责人', owner ? esc(owner) : '未分配') +
      reqKV('协作人', collab.length ? esc(collab.join('、')) : '—') +
      reqKV('提出人', item.proposer ? esc(item.proposer) : '—') +
      reqKV('截止日期', dueHtml) +
      reqKV('批次 / 里程碑', item.batch ? esc(item.batch) : '—') +
      reqKV('创建时间', esc(reqTimeText(item.createdAt) || '—')) +
      reqKV('开始时间', esc(reqTimeText(item.startedAt) || '—')) +
      reqKV('更新时间', esc(reqTimeText(item.updatedAt) || '—'));
    if (st === '已完成') kv += reqKV('完成时间', esc(reqTimeText(item.completedAt) || '—'));
    if (st === '已取消') kv += reqKV('结束时间', esc(reqTimeText(item.closedAt) || '—'));
    if (item.progress !== undefined && item.progress !== null && item.progress !== '') {
      var pv = Number(item.progress);
      kv += reqKV('进度', isFinite(pv) ? esc(pv + '%') : esc(String(item.progress)));
    }
    var summary = String(item.summary || '').trim();
    var acceptance = String(item.acceptance || '').trim();
    var blockers = String(item.blockers || '').trim();
    var latest = String(item.latestUpdate || '').trim();
    var tags = Array.isArray(item.tags) ? item.tags.filter(function (x) { return x && String(x).trim(); }) : [];
    var docs = Array.isArray(item.docs) ? item.docs.filter(function (x) { return x && String(x).trim(); }) : [];
    // R-357 状态操作条（仅 boss / 未丢失；快捷 select 任何状态可用 + 推进 / 完成 / 取消 / 重新打开）
    var st = String(item.status || '待开始');
    var isTerminal = (st === '已完成' || st === '已取消');
    var nextSt = reqStatusNext(st);
    var sbDis = S.req.statusBusy ? ' disabled' : '';
    var statusBar = '';
    if (S.isBoss && !missing) {
      var stOpts = REQ_EDIT_STATUSES.slice();
      if (stOpts.indexOf(st) < 0) stOpts.unshift(st);
      var stActs = '';
      if (!isTerminal && nextSt) stActs += '<button type="button" class="btn btn-primary btn-sm req-status-btn" data-act="req-status-apply" data-to="' + esc(nextSt) + '" data-focus-key="req-status-advance"' + sbDis + '>推进到「' + esc(nextSt) + '」</button>';
      if (!isTerminal) stActs += '<button type="button" class="btn btn-soft btn-sm req-status-btn" data-act="req-status-apply" data-to="已完成" data-focus-key="req-status-done"' + sbDis + '>标记已完成</button>' +
        '<button type="button" class="btn btn-ghost btn-sm req-status-btn req-status-cancel-btn" data-act="req-status-apply" data-to="已取消" data-focus-key="req-status-cancel"' + sbDis + '>取消需求</button>';
      if (isTerminal) stActs += '<button type="button" class="btn btn-soft btn-sm req-status-btn" data-act="req-status-apply" data-to="' + (st === '已完成' ? '进行中' : '待开始') + '" data-focus-key="req-status-reopen"' + sbDis + '>重新打开</button>';
      statusBar = '<div class="req-status-bar" role="group" aria-label="状态操作">' +
        '<div class="req-status-now"><span class="req-status-lbl">当前状态</span>' + reqStatusChip(st) +
          '<select class="select req-status-select" id="reqStatusSelect" aria-label="快捷修改状态" data-focus-key="req-status-select"' + sbDis + '>' +
          stOpts.map(function (x) { return '<option value="' + esc(x) + '"' + (x === st ? ' selected' : '') + '>' + esc(x) + '</option>'; }).join('') +
          '</select></div>' +
        '<div class="req-status-acts">' + stActs + '</div>' +
        (S.req.statusErr ? '<div class="req-status-err form-error show" role="alert">' + esc(S.req.statusErr) + '</div>' : '') +
      '</div>';
    }
    var body = (missing ? '<div class="req-missing-note" role="status">此需求已不在最新数据中</div>' : '') + statusBar +
      '<dl class="req-kv-grid">' + kv + '</dl>' +
      '<section class="req-sec"><h3 class="req-sec-title">需求摘要</h3><p class="req-sec-text' + (summary ? '' : ' is-empty') + '">' + (summary ? esc(summary) : '—') + '</p></section>' +
      '<section class="req-sec"><h3 class="req-sec-title">验收标准摘要</h3><p class="req-sec-text' + (acceptance ? '' : ' is-empty') + '">' + (acceptance ? esc(acceptance) : '—') + '</p></section>' +
      (blockers ? '<section class="req-blocker-box"><div class="req-blocker-title">卡点 / 依赖</div><div class="req-blocker-body">' + esc(blockers) + '</div></section>' : '') +
      '<section class="req-update-box"><div class="req-update-title">最近进展</div><div class="req-update-text' + (latest ? '' : ' is-empty') + '">' + (latest ? esc(latest) : '—') + '</div></section>' +
      (tags.length ? '<section class="req-sec"><h3 class="req-sec-title">标签</h3><div class="req-tags">' + tags.map(function (t) { return '<span class="tag line">' + esc(t) + '</span>'; }).join('') + '</div></section>' : '') +
      (docs.length ? '<section class="req-sec"><h3 class="req-sec-title">关联文档</h3>' + docs.map(function (p, idx) {
        return '<div class="req-doc-row"><span class="req-doc-path">' + esc(p) + '</span><button type="button" class="btn btn-ghost btn-sm req-copy-btn" data-act="req-copy-doc" data-path="' + esc(p) + '" data-focus-key="req-doc-copy-' + idx + '">复制</button></div>';
      }).join('') + '</section>' : '');
    var foot = (S.isBoss && !missing ? '<button type="button" class="btn btn-ghost req-del-btn" data-act="req-del-open" data-focus-key="req-detail-delete">删除需求</button>' : '') +
      '<button type="button" class="btn" data-act="modal-close" data-focus-key="req-detail-foot-close">关闭</button>' +
      (S.isBoss && !missing ? '<button type="button" class="btn btn-soft req-edit-entry" data-act="req-edit" data-id="' + esc(item.id) + '" data-focus-key="req-detail-edit">编辑</button>' : '');
    var chips = '<span class="req-id">' + esc(item.id) + '</span>' + reqPriorityChip(item.priority) + reqStatusChip(item.status) + (item.isMajor ? '<span class="chip-xs req-major">重点</span>' : '');
    var sub = esc(proj) + ' · ' + esc(item.category || '—');
    return { chips: chips, title: String(item.title || ''), sub: sub, body: body, foot: foot };
  }
  function reqDetailModalHTML(item, missing, projects) {
    if (S.req.editing) return reqEditModalHTML(item, projects);
    var p = reqDetailParts(item, missing, projects);
    return '<div class="modal-backdrop req-detail-backdrop"><div class="modal req-modal req-detail-modal" data-req-missing="' + (missing ? '1' : '0') + '" role="dialog" aria-modal="true" aria-labelledby="reqDetailTitle" tabindex="-1">' +
      '<div class="modal-head req-detail-head">' +
        '<div class="req-detail-head-main">' +
          '<div class="req-detail-chips">' + p.chips + '</div>' +
          '<h2 class="modal-title req-detail-title" id="reqDetailTitle">' + esc(p.title) + '</h2>' +
          '<div class="req-detail-sub">' + p.sub + '</div>' +
        '</div>' +
        '<button type="button" class="modal-x" data-act="modal-close" data-focus-key="req-detail-x" aria-label="关闭" data-autofocus="1">' + icon('x') + '</button>' +
      '</div>' +
      '<div class="modal-body req-detail-body"><div class="req-detail-dyn">' + p.body + '</div></div>' +
      '<div class="modal-foot req-modal-foot">' + p.foot + '</div>' +
      '</div></div>';
  }

  function openReqDetail(id) {
    var d = reqData();
    var item = reqFindItemById(d.requirements, id);
    if (!item) return;
    S.req.detailId = id;
    S.req.detailSnapshot = JSON.parse(JSON.stringify(item));
    S.req.detailMissing = false;
    S.req.detailTriggerId = id;
    S.modalKind = 'req-detail';
    S.modalBusy = false;
    var root = document.getElementById('modalRoot');
    var trig = document.activeElement;
    S.modalTrigger = (trig && trig !== document.body && typeof trig.focus === 'function') ? trig : null;
    root.innerHTML = reqDetailModalHTML(S.req.detailSnapshot, false, d.projects);
    document.body.style.overflow = 'hidden';
    var first = root.querySelector('.req-modal [data-autofocus]') || root.querySelector('.req-modal .modal-x') || root.querySelector('.req-modal');
    setTimeout(function () { try { (first || root.querySelector('.req-modal')).focus({ preventScroll: true }); } catch (e) { /* noop */ } }, 40);
  }
  function reqSyncDetailSnapshot() {
    if (!S.req.detailId || S.modalKind !== 'req-detail') return;
    if (S.req.editing || S.req.newProject || S.req.newReq || S.req.deleteConfirm) return;
    var d = reqData();
    var found = reqFindItemById(d.requirements, S.req.detailId);
    if (!found && !S.req.detailSnapshot) return;
    var nextMissing = !found;
    var changed = (nextMissing !== !!S.req.detailMissing) || (!!found && JSON.stringify(found) !== JSON.stringify(S.req.detailSnapshot));
    if (!changed) { S.req.detailPending = false; return; }
    // R-406：弹窗内有输入/下拉聚焦或刚点击时暂缓弹窗数据更新，交互结束后补（不重建 DOM、不重置弹窗内滚动）
    var ae = document.activeElement;
    var modalEl = document.querySelector('#modalRoot .req-modal');
    var editingInside = !!(ae && modalEl && modalEl.contains(ae) && (ae.tagName === 'SELECT' || ae.tagName === 'INPUT' || ae.tagName === 'TEXTAREA'));
    if (editingInside || (Date.now() - __rfPointerAt < 700)) { S.req.detailPending = true; return; }
    if (found) { S.req.detailSnapshot = JSON.parse(JSON.stringify(found)); S.req.detailMissing = false; }
    else { S.req.detailMissing = true; }
    S.req.detailPending = false;
    reqPaintDetailModal();
  }
  function reqPaintDetailModal(force) {
    if (S.modalKind !== 'req-detail' || !S.req.detailSnapshot) return;
    if (!force && (S.req.editing || S.req.newProject || S.req.newReq || S.req.deleteConfirm)) return;
    var root = document.getElementById('modalRoot');
    if (!root || !root.querySelector('.req-modal')) return;
    var d = reqData();
    var modal = root.querySelector('.req-modal');
    var active = document.activeElement;
    var inside = !!(active && root.contains(active));
    var focusKey = inside && active.getAttribute ? active.getAttribute('data-focus-key') : null;
    // R-406：只读详情弹窗原地局部更新（弹窗节点不重建、弹窗内滚动不变）；编辑态/缺失态切换走完整重建
    if (!S.req.editing && modal && modal.classList.contains('req-detail-modal') && !S.req.detailMissing && modal.getAttribute('data-req-missing') === '0') {
      var parts = reqDetailParts(S.req.detailSnapshot, false, d.projects);
      var setHtml = function (sel, html) { var el = modal.querySelector(sel); if (el && el.innerHTML !== html) el.innerHTML = html; };
      setHtml('.req-detail-chips', parts.chips);
      var titleEl = modal.querySelector('.req-detail-title'); if (titleEl && titleEl.textContent !== parts.title) titleEl.textContent = parts.title;
      setHtml('.req-detail-sub', parts.sub);
      setHtml('.req-detail-dyn', parts.body);
      if (inside && focusKey) {
        var list = root.querySelectorAll('[data-focus-key]');
        var restore = null;
        for (var i = 0; i < list.length; i++) if (list[i].getAttribute('data-focus-key') === focusKey) { restore = list[i]; break; }
        if (restore && restore !== active) { try { restore.focus({ preventScroll: true }); } catch (e) { /* noop */ } }
      }
      return;
    }
    var body = root.querySelector('.req-detail-body');
    var scrollTop = body ? body.scrollTop : 0;
    root.innerHTML = reqDetailModalHTML(S.req.detailSnapshot, S.req.detailMissing, d.projects);
    var nb = root.querySelector('.req-detail-body'); if (nb) nb.scrollTop = scrollTop;
    if (inside) {
      var restore2 = null;
      if (focusKey) {
        var list2 = root.querySelectorAll('[data-focus-key]');
        for (var j = 0; j < list2.length; j++) if (list2[j].getAttribute('data-focus-key') === focusKey) { restore2 = list2[j]; break; }
      }
      if (!restore2) restore2 = root.querySelector('.req-modal .modal-x');
      if (restore2) { try { restore2.focus({ preventScroll: true }); } catch (e2) { /* noop */ } }
    }
  }
  // R-348 负责人端需求内容编辑（PUT /api/requirements/<id>，只传改动字段）；R-357 扩为全字段编辑 + 状态操作条
  var REQ_EDIT_STATUSES = ['待开始', '进行中', '待评审', '待测试', '待验收', '阻塞', '已完成', '已取消'];
  var REQ_EDIT_PRIORITIES = REQ_PRIORITIES.slice();
  var REQ_STATUS_NEXT = { '待开始': '进行中', '进行中': '待评审', '待评审': '待测试', '待测试': '待验收', '待验收': '已完成', '阻塞': '进行中' };
  function reqEditDraftFrom(item) {
    var tags = Array.isArray(item.tags) ? item.tags.filter(function (x) { return x && String(x).trim(); }).map(function (x) { return String(x).trim(); }).join('、') : '';
    return {
      title: String(item.title || ''), summary: String(item.summary || ''), category: String(item.category || ''),
      priority: String(item.priority || ''), owner: String(item.owner || ''), batch: String(item.batch || ''),
      dueDate: String(item.dueDate || ''), latestUpdate: String(item.latestUpdate || ''), blockers: String(item.blockers || ''), tags: tags,
      status: String(item.status || '待开始')
    };
  }
  // R-355 负责人＝可搜索多选（选项仅来自伙伴名册；已选标签可移除；禁止自由输入）
  function reqRosterUsers() {
    var ms = (CONFIG.cur && Array.isArray(CONFIG.cur.users)) ? CONFIG.cur.users : [];
    var out = [], seen = {};
    ms.forEach(function (u) {
      if (!u) return;
      var nm = (u.is_boss || u.id === 'boss') ? bossLabel() : String(u.name || '').trim();
      if (!nm || seen[nm]) return;
      seen[nm] = 1;
      out.push({ name: nm, alias: String(u.alias || '').trim(), role: String(u.role || '').trim(), isBoss: !!(u.is_boss || u.id === 'boss') });
    });
    return out;
  }
  function reqParseOwners(s) {
    var out = [], seen = {};
    String(s || '').split(/[、,，]/).forEach(function (x) { var n = x.trim(); if (n && !seen[n]) { seen[n] = 1; out.push(n); } });
    return out;
  }
  function reqOwnerTagsHTML(owners) {
    if (!owners.length) return '<span class="req-owner-ph">未选择（未分配）</span>';
    return owners.map(function (n) { return '<span class="req-owner-tag">' + esc(n) + '<button type="button" class="req-owner-tag-x" data-act="req-owner-remove" data-name="' + esc(n) + '" aria-label="移除 ' + esc(n) + '">×</button></span>'; }).join('');
  }
  function reqOwnerSubTxt(u) { return [u.alias, u.role].filter(Boolean).join(' · ') || (u.isBoss ? '负责人' : ''); }
  function reqOwnerSearchTxt(u) { return (u.name + ' ' + u.alias + ' ' + u.role).toLowerCase(); }
  function reqOwnerMultiHTML() {
    var sel = S.req.editOwners || [];
    var qraw = String(S.req.editOwnerQuery || '');
    var q = qraw.trim().toLowerCase();
    var opts = reqOwnerOptsHTML(sel, qraw);
    var users = reqRosterUsers();
    var rosterShown = !q || users.some(function (u) { return reqOwnerSearchTxt(u).indexOf(q) >= 0; });
    var cname = reqOwnerCustomName(qraw);
    return '<div class="req-owner-multi" id="reqOwnerMulti">' +
      '<div class="req-owner-tags" id="reqOwnerTags">' + reqOwnerTagsHTML(sel) + '</div>' +
      '<input class="input req-owner-search" id="reqEditOwnerSearch" type="text" placeholder="搜索姓名 / 花名 / 职位…" autocomplete="off" aria-label="搜索负责人" value="' + esc(qraw) + '">' +
      '<div class="req-owner-list" id="reqOwnerList" role="listbox" aria-multiselectable="true" aria-label="伙伴名册">' + opts + '</div>' +
      '<div class="req-owner-empty" id="reqOwnerEmpty"' + (rosterShown ? ' hidden' : '') + '>没有匹配的成员</div>' +
      '<button type="button" class="req-owner-add req-owner-add-custom" id="reqOwnerCustomBtn" role="option" data-act="req-owner-add-custom" data-name="' + esc(cname) + '"' + (cname ? '' : ' hidden') + '><span>＋ 添加「<b id="reqOwnerCustomName">' + esc(cname) + '</b>」</span></button>' +
      '<div class="req-edit-hint">可多选；不选＝未分配。可从名册选，也可直接输入名字添加。</div>' +
    '</div>';
  }
  function reqOwnerPaint() {
    var root = document.getElementById('modalRoot'); if (!root) return;
    var owners = S.req.editOwners || [];
    var tags = root.querySelector('#reqOwnerTags');
    if (tags) tags.innerHTML = reqOwnerTagsHTML(owners);
    var qraw = String(S.req.editOwnerQuery || '');
    var list = root.querySelector('#reqOwnerList');
    if (list) {
      list.innerHTML = reqOwnerOptsHTML(owners, qraw);
      var em = root.querySelector('#reqOwnerEmpty');
      if (em) em.hidden = list.querySelectorAll('.req-owner-opt:not(.is-hidden)').length > 0;
    }
    var cb = root.querySelector('#reqOwnerCustomBtn');
    if (cb) {
      var cname = reqOwnerCustomName(qraw);
      cb.hidden = !cname;
      cb.setAttribute('data-name', cname);
      var cn = root.querySelector('#reqOwnerCustomName'); if (cn) cn.textContent = cname;
    }
  }
  function reqEditModalHTML(item, projects) {
    var dr = S.req.editDraft || reqEditDraftFrom(item);
    var errs = (S.req.editErr && S.req.editErr.fields) || {};
    var proj = reqProjectName(item.projectId, projects);
    var batches = reqBatchOptions(reqData());
    function ferr(k) { return errs[k] ? '<div class="req-edit-ferr" role="alert">' + esc(errs[k]) + '</div>' : ''; }
    var busy = !!S.req.editBusy;
    var dis = busy ? ' disabled' : '';
    var topErr = (S.req.editErr && S.req.editErr.message) ? '<div class="req-edit-alert form-error show" role="alert">' + esc(S.req.editErr.message) + '</div>' : '';
    var stList = REQ_EDIT_STATUSES.slice();
    if (dr.status && stList.indexOf(dr.status) < 0) stList.unshift(dr.status);
    var body = topErr +
      '<div class="req-edit-readonly"><span>编号 <b>' + esc(item.id) + '</b></span>' +
        (item.proposer ? '<span>提出人 <b>' + esc(item.proposer) + '</b></span>' : '') +
        '<span>创建时间 <b>' + esc(reqTimeText(item.createdAt) || '—') + '</b></span>' +
        '<span>开始时间 <b>' + esc(reqTimeText(item.startedAt) || '—') + '</b></span>' +
        '<span>更新时间 <b>' + esc(reqTimeText(item.updatedAt) || '—') + '</b></span>' +
        (item.status === '已完成' ? '<span>完成时间 <b>' + esc(reqTimeText(item.completedAt) || '—') + '</b></span>' : '') +
        (item.status === '已取消' ? '<span>结束时间 <b>' + esc(reqTimeText(item.closedAt) || '—') + '</b></span>' : '') +
        '</div>' +
      '<div class="req-edit-grid">' +
        '<div class="req-edit-field req-edit-span"><label for="reqEditTitleInput">标题 <span class="req-req-mark">*</span></label><input class="input" id="reqEditTitleInput" type="text" value="' + esc(dr.title) + '" placeholder="一句话说清需求" autocomplete="off" data-focus-key="req-edit-title"' + dis + '>' + ferr('title') + '</div>' +
        '<div class="req-edit-field"><label for="reqEditStatus">状态</label><select class="select" id="reqEditStatus" data-focus-key="req-edit-status"' + dis + '>' + stList.map(function (x) { return '<option value="' + esc(x) + '"' + (x === dr.status ? ' selected' : '') + '>' + esc(x) + '</option>'; }).join('') + '</select>' + ferr('status') + '</div>' +
        '<div class="req-edit-field"><label for="reqEditCategory">分类</label><input class="input" id="reqEditCategory" type="text" list="reqEditCategoryList" value="' + esc(dr.category) + '" placeholder="如：前端" autocomplete="off" data-focus-key="req-edit-category"' + dis + '>' + reqCategoryDatalistHTML('reqEditCategoryList') + ferr('category') + '</div>' +
        '<div class="req-edit-field"><label id="reqEditPriorityLbl">优先级</label>' + reqPrioRadioHTML(dr.priority, 'reqEditPriority', 'req-edit-prio-', busy, 'reqEditPriorityLbl') + ferr('priority') + '</div>' +
        '<div class="req-edit-field"><label for="reqEditBatch">批次 / 里程碑（选填）</label><input class="input" id="reqEditBatch" type="text" list="reqEditBatchList" value="' + esc(dr.batch) + '" placeholder="如：12-18 批次" autocomplete="off"' + dis + '><datalist id="reqEditBatchList">' + batches.map(function (b) { return '<option value="' + esc(b) + '"></option>'; }).join('') + '</datalist>' + ferr('batch') + '</div>' +
        '<div class="req-edit-field"><label for="reqEditDue">截止日期（选填）</label><input class="input" id="reqEditDue" type="date" value="' + esc(dr.dueDate) + '"' + dis + '>' + ferr('dueDate') + '</div>' +
        '<div class="req-edit-field"><label for="reqEditTags">标签（选填，顿号或逗号分隔）</label><input class="input" id="reqEditTags" type="text" value="' + esc(dr.tags) + '" placeholder="如：前端、体验" autocomplete="off"' + dis + '>' + ferr('tags') + '</div>' +
        '<div class="req-edit-field req-edit-span"><label for="reqEditOwnerSearch">负责人（可多选，可搜索；名册外可自定义添加）</label>' + reqOwnerMultiHTML() + ferr('owner') + '</div>' +
        '<div class="req-edit-field req-edit-span"><label for="reqEditSummary">需求摘要（选填）</label><textarea class="textarea req-edit-ta" id="reqEditSummary" rows="3" placeholder="写清需求背景与目标"' + dis + '>' + esc(dr.summary) + '</textarea>' + ferr('summary') + '</div>' +
        '<div class="req-edit-field req-edit-span"><label for="reqEditLatest">最近进展（选填）</label><textarea class="textarea req-edit-ta" id="reqEditLatest" rows="4" placeholder="写清最近进展"' + dis + '>' + esc(dr.latestUpdate) + '</textarea>' + ferr('latestUpdate') + '</div>' +
        '<div class="req-edit-field req-edit-span"><label for="reqEditBlockers">卡点 / 依赖（选填）</label><textarea class="textarea req-edit-ta" id="reqEditBlockers" rows="3" placeholder="有卡点或依赖时填写"' + dis + '>' + esc(dr.blockers) + '</textarea>' + ferr('blockers') + '</div>' +
      '</div>';
    return '<div class="modal-backdrop req-detail-backdrop"><div class="modal req-modal req-edit-modal" role="dialog" aria-modal="true" aria-labelledby="reqEditTitle" tabindex="-1">' +
      '<div class="modal-head req-detail-head"><div class="req-detail-head-main">' +
        '<div class="req-detail-chips"><span class="req-id">' + esc(item.id) + '</span>' + reqPriorityChip(item.priority) + reqStatusChip(item.status) + '</div>' +
        '<h2 class="modal-title req-detail-title" id="reqEditTitle">编辑需求 · ' + esc(item.id) + '</h2>' +
        '<div class="req-detail-sub">' + esc(proj) + ' · ' + esc(item.category || '—') + '</div>' +
      '</div><button type="button" class="modal-x" data-act="modal-close" data-focus-key="req-detail-x" aria-label="关闭"' + dis + '>' + icon('x') + '</button></div>' +
      '<div class="modal-body req-detail-body req-edit-body">' + body + '</div>' +
      '<div class="modal-foot req-modal-foot"><button type="button" class="btn" data-act="req-edit-cancel" data-focus-key="req-edit-cancel"' + dis + '>取消</button>' +
        '<button type="button" class="btn btn-primary" data-act="req-edit-save" data-focus-key="req-edit-save"' + (busy ? ' disabled aria-busy="true"' : '') + '>' + (busy ? '保存中…' : '保存修改') + '</button></div>' +
      '</div></div>';
  }
  function reqEditOpen(id) {
    if (!S.isBoss) return;
    var d = reqData();
    var item = reqFindItemById(d.requirements, id);
    if (!item) return;
    if (S.modalKind !== 'req-detail') {
      var trig = document.activeElement;
      S.modalTrigger = (trig && trig !== document.body && typeof trig.focus === 'function') ? trig : null;
      S.modalKind = 'req-detail';
      S.modalBusy = false;
      S.req.detailTriggerId = id;
      document.body.style.overflow = 'hidden';
    }
    S.req.detailId = id;
    S.req.detailMissing = false;
    S.req.detailSnapshot = JSON.parse(JSON.stringify(item));
    S.req.editing = true; S.req.editDraft = reqEditDraftFrom(item); S.req.editErr = null; S.req.editBusy = false;
    S.req.editOwners = reqParseOwners(item.owner); S.req.editOwnerQuery = '';
    S.req.statusErr = '';
    var root = document.getElementById('modalRoot');
    root.innerHTML = reqEditModalHTML(S.req.detailSnapshot, d.projects);
    var first = root.querySelector('#reqEditTitleInput') || root.querySelector('.req-edit-body input, .req-edit-body select, .req-edit-body textarea') || root.querySelector('.req-modal');
    setTimeout(function () { try { (first || root.querySelector('.req-modal')).focus({ preventScroll: true }); } catch (e) { /* noop */ } }, 40);
  }
  function reqEditCancel() {
    if (S.req.editBusy) return;
    S.req.editing = false; S.req.editDraft = null; S.req.editErr = null; S.req.editOwners = []; S.req.editOwnerQuery = '';
    reqPaintDetailModal();
  }
  function reqEditReadDraft() {
    var root = document.getElementById('modalRoot');
    var v = function (id) { var el = root ? root.querySelector('#' + id) : null; return el ? el.value : ''; };
    var q = root ? root.querySelector('#reqEditOwnerSearch') : null;
    if (q) S.req.editOwnerQuery = q.value;
    var pe = root ? root.querySelector('input[name="reqEditPriority"]:checked') : null;
    S.req.editDraft = {
      title: v('reqEditTitleInput'), summary: v('reqEditSummary'),
      category: String(v('reqEditCategory') || '').trim(),
      priority: pe ? pe.value : '',
      status: v('reqEditStatus'),
      owner: (S.req.editOwners || []).join('、'), batch: v('reqEditBatch'), dueDate: v('reqEditDue'),
      latestUpdate: v('reqEditLatest').trim(), blockers: v('reqEditBlockers').trim(), tags: v('reqEditTags')
    };
    return S.req.editDraft;
  }
  async function reqEditSave() {
    if (S.req.editBusy || !S.isBoss) return;
    var draft = reqEditReadDraft();
    var id = S.req.detailId;
    var base = S.req.detailSnapshot;
    if (!id || !base) return;
    var errs = {};
    var title = String(draft.title || '').trim();
    if (!title) errs.title = '请填写需求标题';
    else if (title.length > 10000) errs.title = '标题过长（不超过 10000 字）';
    if (REQ_EDIT_STATUSES.indexOf(draft.status) < 0) errs.status = '状态不在允许范围';
    if (String(draft.summary || '').length > 10000) errs.summary = '需求摘要不超过 10000 字';
    var cat = String(draft.category || '').trim();
    if (!cat) errs.category = '请选择或填写分类';
    else if (cat.length > 30) errs.category = '分类不超过 30 字';
    var prio = String(draft.priority || '').trim();
    if (REQ_PRIORITIES.indexOf(prio) < 0) errs.priority = '请选择等级 P0–P5';
    var owner = (S.req.editOwners || []).join('、');
    if (owner.length > 200) errs.owner = '负责人合计不超过 200 字（请减少人数或缩短名称）';
    var batch = String(draft.batch || '').trim();
    if (batch.length > 60) errs.batch = '批次 / 里程碑不超过 60 字';
    var dueDate = String(draft.dueDate || '').trim();
    if (dueDate && !/^\d{4}-\d{2}-\d{2}$/.test(dueDate)) errs.dueDate = '日期格式应为 YYYY-MM-DD';
    if (String(draft.latestUpdate || '').length > 10000) errs.latestUpdate = '最近进展不超过 10000 字';
    if (String(draft.blockers || '').length > 10000) errs.blockers = '卡点 / 依赖不超过 10000 字';
    var tagsArr = reqParseTags(draft.tags);
    if (tagsArr.length > 20) errs.tags = '标签最多 20 个';
    else if (tagsArr.some(function (t) { return t.length > 30; })) errs.tags = '单个标签不超过 30 字';
    if (Object.keys(errs).length) {
      S.req.editErr = { message: '请检查标红的字段后再保存', fields: errs };
      reqPaintDetailModal(true);
      return;
    }
    var nextVals = { status: String(draft.status || ''), title: title, summary: String(draft.summary || ''), category: cat, priority: prio, owner: owner, batch: batch, dueDate: dueDate, latestUpdate: String(draft.latestUpdate || ''), blockers: String(draft.blockers || ''), tags: tagsArr };
    var baseTags = Array.isArray(base.tags) ? base.tags.filter(function (x) { return x && String(x).trim(); }).map(function (x) { return String(x).trim(); }) : [];
    var changed = {};
    ['status', 'title', 'summary', 'category', 'priority', 'owner', 'batch', 'dueDate', 'latestUpdate', 'blockers'].forEach(function (k) {
      var old = String(base[k] == null ? '' : base[k]);
      if (String(nextVals[k]) !== old) changed[k] = nextVals[k];
    });
    if (JSON.stringify(tagsArr) !== JSON.stringify(baseTags)) changed.tags = tagsArr;
    if (!Object.keys(changed).length) {
      S.req.editing = false; S.req.editDraft = null; S.req.editErr = null; S.req.editOwners = []; S.req.editOwnerQuery = '';
      notify('未做修改');
      reqPaintDetailModal();
      return;
    }
    S.req.editBusy = true; S.req.editErr = null;
    reqPaintDetailModal(true);
    try {
      var res = await api('/api/requirements/' + encodeURIComponent(id), { method: 'PUT', body: changed });
      var updated = (res && res.requirement) ? res.requirement : null;
      if (updated) {
        reqReplaceLocalReq(id, updated);
        S.req.detailSnapshot = JSON.parse(JSON.stringify(updated));
      } else {
        var merged = JSON.parse(JSON.stringify(base));
        Object.keys(changed).forEach(function (k) { merged[k] = changed[k]; });
        reqReplaceLocalReq(id, merged);
        S.req.detailSnapshot = merged;
      }
      S.req.editing = false; S.req.editDraft = null; S.req.editErr = null; S.req.editBusy = false; S.req.editOwners = []; S.req.editOwnerQuery = '';
      if (S.route && S.route.page === 'boss-requirements') render();
      reqPaintDetailModal();
      notify('已保存修改');
    } catch (e) {
      S.req.editBusy = false;
      var fmap = {};
      var flds = (e && e.data && Array.isArray(e.data.fields)) ? e.data.fields : [];
      flds.forEach(function (f) { if (f && f.field) fmap[f.field] = f.message || '校验未通过'; });
      if (!fmap.priority && e && /等级须为 P0–P5/.test(e.message || '')) fmap.priority = e.message;
      S.req.editErr = { message: (e && e.message) || '保存失败，请重试', fields: fmap };
      reqPaintDetailModal(true);
    }
  }
  async function reqCopyDoc(path, btn) {
    var ok = false;
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) { await navigator.clipboard.writeText(path); ok = true; }
    } catch (e) { ok = false; }
    if (!ok) {
      try {
        var ta = document.createElement('textarea');
        ta.value = path; ta.setAttribute('readonly', ''); ta.style.position = 'fixed'; ta.style.left = '-9999px';
        document.body.appendChild(ta); ta.select(); ok = document.execCommand('copy'); document.body.removeChild(ta);
      } catch (e2) { ok = false; }
    }
    if (ok) {
      if (btn) { btn.textContent = '已复制'; btn.classList.add('is-copied'); }
      setTimeout(function () { if (btn && document.contains(btn)) { btn.textContent = '复制'; btn.classList.remove('is-copied'); } }, 1500);
    } else { notify('复制失败，请手动选择路径复制'); }
  }

  // ---------- 手机筛选底部 sheet ----------
  function reqSheetInnerHTML() {
    var d = reqData();
    var dr = S.req.draft || {};
    var prioChips = reqPriorityChipsHTML(dr.priority || '', 'req-sheet-priority', 'req-sheet-prio-', false);
    var ownerOpts = reqOwnerOptions(d), catOpts = reqCategoryOptions(d), batchOpts = reqBatchOptions(d);
    return '<div class="req-sheet-head"><h2 class="req-sheet-title" id="reqSheetTitle">筛选</h2><button type="button" class="modal-x" data-act="req-sheet-close" data-focus-key="req-sheet-x" aria-label="关闭" data-autofocus="1">' + icon('x') + '</button></div>' +
      '<div class="req-sheet-body">' +
        '<div class="req-sheet-block"><div class="req-sheet-lbl">优先级</div><div class="req-sheet-chips">' + prioChips + '</div></div>' +
        '<label class="req-sheet-field"><span class="req-sheet-lbl">负责人</span><select class="select" id="reqSheetOwner" data-req-draft="owner">' + reqSelectOptionsHTML(ownerOpts, dr.owner || '') + '</select></label>' +
        '<label class="req-sheet-field"><span class="req-sheet-lbl">分类</span><select class="select" id="reqSheetCategory" data-req-draft="category">' + reqSelectOptionsHTML(catOpts, dr.category || '') + '</select></label>' +
        '<label class="req-sheet-field"><span class="req-sheet-lbl">批次</span><select class="select" id="reqSheetBatch" data-req-draft="batch">' + reqSelectOptionsHTML(batchOpts, dr.batch || '') + '</select></label>' +
        '<label class="req-sheet-field"><span class="req-sheet-lbl">排序</span><select class="select" id="reqSheetSort" data-req-draft="sort">' + reqSortOptionsHTML(dr.sort || 'default') + '</select></label>' +
      '</div>' +
      '<div class="req-sheet-foot"><button type="button" class="btn" data-act="req-sheet-reset" data-focus-key="req-sheet-reset">重置</button><button type="button" class="btn btn-primary" data-act="req-sheet-apply" data-focus-key="req-sheet-apply">应用</button></div>';
  }
  function paintReqSheet() {
    var root = document.getElementById('modalRoot');
    if (!root) return;
    var prev = document.activeElement;
    var fk = null, aid = null;
    if (prev && root.contains(prev)) {
      if (prev.id) aid = prev.id;
      else if (prev.getAttribute) fk = prev.getAttribute('data-focus-key');
    }
    var oldBody = root.querySelector('.req-sheet-body');
    var st = oldBody ? oldBody.scrollTop : 0;
    root.innerHTML = '<div class="modal-backdrop req-sheet-backdrop"><div class="req-sheet" role="dialog" aria-modal="true" aria-labelledby="reqSheetTitle" tabindex="-1">' + reqSheetInnerHTML() + '</div></div>';
    var nb = root.querySelector('.req-sheet-body'); if (nb) nb.scrollTop = st;
    if (aid) { var a = document.getElementById(aid); if (a && root.contains(a)) { try { a.focus({ preventScroll: true }); } catch (e) { /* noop */ } } }
    else if (fk) {
      var list = root.querySelectorAll('[data-focus-key]');
      for (var i = 0; i < list.length; i++) if (list[i].getAttribute('data-focus-key') === fk) { try { list[i].focus({ preventScroll: true }); } catch (e2) { /* noop */ } break; }
    }
  }
  function openReqSheet() {
    if (reqUnavailableNow() || !S.req.loaded) return;
    var f = S.req.filters;
    S.req.draft = { priority: f.priority || '', owner: f.owner || '', category: f.category || '', batch: f.batch || '', sort: f.sort || 'default' };
    S.req.sheetOpen = true;
    S.modalKind = 'req-sheet';
    S.modalBusy = false;
    var trig = document.activeElement;
    S.modalTrigger = (trig && trig !== document.body && typeof trig.focus === 'function') ? trig : null;
    paintReqSheet();
    document.body.style.overflow = 'hidden';
    setTimeout(function () {
      var root = document.getElementById('modalRoot');
      var el = root && (root.querySelector('.req-sheet [data-autofocus]') || root.querySelector('.req-sheet'));
      if (el) { try { el.focus({ preventScroll: true }); } catch (e) { /* noop */ } }
    }, 40);
  }
  function reqApplySheet() {
    var dr = S.req.draft || {};
    var f = S.req.filters;
    f.priority = dr.priority || '';
    f.owner = dr.owner || '';
    f.category = dr.category || '';
    f.batch = dr.batch || '';
    f.sort = dr.sort || 'default';
    var root = document.getElementById('modalRoot');
    if (root) root.innerHTML = '';
    document.body.style.overflow = '';
    S.req.sheetOpen = false; S.req.draft = null; S.modalKind = ''; S.modalBusy = false; S.modalTrigger = null;
    render();
    var fb = document.querySelector('[data-act="req-sheet-open"]');
    if (fb) { try { fb.focus({ preventScroll: true }); } catch (e) { /* noop */ } }
  }

  // ---------- 弹窗 ----------
  function openModal(html, wide) {
    S.modalBusy = false;
    var root = document.getElementById('modalRoot');
    var trig = document.activeElement;
    S.modalTrigger = (trig && trig !== document.body && typeof trig.focus === 'function') ? trig : null;
    root.innerHTML = '<div class="modal-backdrop"><div class="modal' + (wide ? ' modal-wide' : '') + '" role="dialog" aria-modal="true" aria-labelledby="modalTitle" tabindex="-1">' + html + '</div></div>';
    document.body.style.overflow = 'hidden';
    var modal = root.querySelector('.modal');
    var first = root.querySelector('.modal [data-autofocus]') || root.querySelector('.modal input:not([type=hidden]):not([type=checkbox]):not([type=radio]), .modal textarea, .modal select');
    setTimeout(function () { try { (first || modal).focus({ preventScroll: true }); } catch (e) { /* noop */ } }, 40);
  }
  function closeModal() {
    S.modalBusy = false;
    var root = document.getElementById('modalRoot');
    if (root) root.innerHTML = '';
    document.body.style.overflow = '';
    S.openDeskUid = null; S.modalKind = '';
    var trigId = '';
    if (S.req) {
      S.req.sheetOpen = false; S.req.draft = null;
      S.req.editing = false; S.req.editDraft = null; S.req.editErr = null; S.req.editBusy = false; S.req.editOwners = []; S.req.editOwnerQuery = '';
      S.req.newProject = null; S.req.newReq = null; S.req.deleteConfirm = null; S.req.statusBusy = false; S.req.statusErr = '';
      if (S.req.detailId) trigId = S.req.detailTriggerId || S.req.detailId;
      S.req.detailId = ''; S.req.detailSnapshot = null; S.req.detailMissing = false; S.req.detailTriggerId = '';
    }
    if (S.hr) { S.hr.edit = null; S.hr.confirm = null; S.hr.workDetail = null; S.hr.mb = { detail: '', form: null, deact: null, err: '' }; S.hr.dict = null; }
    if (S.hrm) S.hrm.modal = null;
    var trig = S.modalTrigger; S.modalTrigger = null;
    var trigKey = S.modalTriggerKey || ''; S.modalTriggerKey = '';
    if (trig && document.contains && document.contains(trig) && typeof trig.focus === 'function') { try { trig.focus({ preventScroll: true }); } catch (e) { /* noop */ } return; }
    if (trigKey) {
      var byKey = document.querySelector('[data-focus-key="' + String(trigKey).replace(/"/g, '\\"') + '"]');
      if (byKey && typeof byKey.focus === 'function') { try { byKey.focus({ preventScroll: true }); } catch (e3) { /* noop */ } return; }
    }
    if (trigId) { var card = findReqCard(trigId); if (card) { try { card.focus({ preventScroll: true }); } catch (e2) { /* noop */ } } }
  }
  function modalHead(title, sub) {
    return '<div class="modal-head"><div><div class="modal-title" id="modalTitle">' + esc(title) + '</div>' + (sub ? '<div class="modal-sub">' + sub + '</div>' : '') + '</div>' +
      '<button class="modal-x" data-act="modal-close" aria-label="关闭">' + icon('x') + '</button></div>';
  }
  function pickItem(p) {
    var hay = [p.name, p.alias, p.role, p.dept, p.id].filter(Boolean).join(' ').toLowerCase();
    return '<label class="pick-item" data-search="' + esc(hay) + '"><input type="checkbox" name="members" value="' + esc(p.id) + '">' +
      avatar(p, 'sm') + '<span class="pick-main"><span class="pick-name">' + esc(p.name) + (p.alias ? ' <em>' + esc(p.alias) + '</em>' : '') + '</span><span class="pick-role">' + esc(p.role || '') + (p.dept ? ' · ' + esc(p.dept) : '') + '</span></span><span class="pick-check">' + icon('check') + '</span></label>';
  }
  function updatePickCount(f) {
    if (!f) return;
    var n = f.querySelectorAll('input[name="members"]:checked').length;
    var c = f.querySelector('#pickCount');
    if (c) { c.textContent = String(n); var host = f.querySelector('.pick-count-wrap'); if (host) host.classList.toggle('has-pick', n > 0); }
  }
  function myGroupsForModal() {
    return (S.data.myGroups || []).filter(function (g) { return g.status === 'active'; });
  }

  function openCreateGroupModal() {
    var boss = !!S.isBoss;
    var people = (S.data.people || (S.data.officeEmp && S.data.officeEmp.people) || CONFIG.cur.users || []).filter(function (p) { return p && p.id !== S.role && p.id !== 'boss' && !p.is_boss; });
    if (!people.length && S.data.office) {
      S.data.office.desks.forEach(function (d) { (d.items || []).forEach(function (it) { if (it && it.user && !it.user.is_boss) people.push(it.user); }); });
    }
    var title = boss ? '创建群聊' : '创建项目群';
    openModal(
      modalHead(title) +
      '<form data-form="create-group" novalidate>' +
        '<div class="modal-body">' +
          '<div class="form-error" role="alert"></div>' +
          '<div class="field"><label for="cgName" style="display:flex;align-items:center;justify-content:space-between;gap:8px"><span>群名 <span class="hint">必填，1–30 字</span></span><span class="hint" id="cgNameCount">0/30</span></label><input class="input" id="cgName" name="name" maxlength="30" placeholder="例如：办公平台优化小组" autocomplete="off"></div>' +
          '<div class="field"><label>用途</label><div class="seg seg-radio" role="radiogroup" aria-label="用途">' +
            '<label class="seg-btn"><input type="radio" name="purpose" value="讨论" checked><span>讨论</span></label>' +
            '<label class="seg-btn"><input type="radio" name="purpose" value="汇报"><span>汇报</span></label>' +
          '</div></div>' +
          '<div class="field"><label style="display:flex;align-items:center;justify-content:space-between;gap:8px"><span class="pick-count-wrap">成员（已选 <b id="pickCount" class="pick-count">0</b> 人）</span><span class="pick-actions"><button type="button" class="link-btn" data-act="pick-all">全选</button><span class="pick-sep">/</span><button type="button" class="link-btn" data-act="pick-clear">清空</button></span></label>' +
            '<input class="input pick-search" id="pickSearch" type="search" placeholder="搜索姓名 / 花名 / 岗位 / 部门" autocomplete="off" aria-label="搜索成员">' +
            '<div class="pick-grid pick-grid-scroll">' + people.map(pickItem).join('') + '</div>' +
            '<div class="card-note" id="pickEmpty" hidden>没有匹配的成员</div>' +
          '</div>' +
        '</div>' +
        '<div class="modal-foot"><button type="button" class="btn btn-ghost" data-act="modal-close">取消</button><button type="submit" class="btn btn-primary">' + icon('plus', 'ico-sm') + title + '</button></div>' +
      '</form>', true
    );
  }

  function openRemoveModal(gid, name) {
    var detail = S.data.detail;
    var members = (detail && detail.group && detail.group.id === gid) ? (detail.members || []) : [];
    var ownerId = (detail && detail.group && detail.group.owner_id) || '';
    var targets = members.filter(function (m) { return m.id !== ownerId && m.member_role !== 'owner' && m.id !== 'boss'; });
    openModal(
      modalHead('移除成员' + (name ? ' · 「' + name + '」' : ''), '被移除的成员将不能再查看群聊或发言；群主不能移除自己。') +
      '<form data-form="remove" data-gid="' + esc(gid) + '" novalidate>' +
        '<div class="modal-body"><div class="form-error" role="alert"></div>' +
          (targets.length ? '<div class="field"><label>选择要移除的成员</label><div class="pick-grid">' + targets.map(function (m) {
            return '<label class="pick-item"><input type="radio" name="user_id" value="' + esc(m.id) + '">' + avatar(m, 'sm') +
              '<span class="pick-main"><span class="pick-name">' + esc(m.name) + '</span><span class="pick-role">' + esc(m.role || '') + '</span></span><span class="pick-check">' + icon('check') + '</span></label>';
          }).join('') + '</div></div>' : '<div class="empty" style="padding:10px 0 16px"><span class="empty-mark">' + icon('users') + '</span><div class="empty-title">群里没有可移除的成员</div><p class="empty-text">当前只有群主一人。</p></div>') +
        '</div>' +
        '<div class="modal-foot"><button type="button" class="btn" data-act="modal-close">取消</button>' + (targets.length ? '<button type="submit" class="btn btn-danger-solid">移除成员</button>' : '') + '</div>' +
      '</form>'
    );
  }

  function openInviteModal(gid) {
    var detail = S.data.detail;
    var existing = {};
    if (detail && detail.group && detail.group.id === gid) (detail.members || []).forEach(function (m) { existing[m.id] = 1; });
    var people = (S.data.people || []).filter(function (p) { return p.id !== S.role && !existing[p.id]; });
    openModal(
      modalHead('邀请成员加入' + ((detail && detail.group) ? '「' + detail.group.name + '」' : '群聊'), '被邀请的同事会直接加入群聊，可以看到群内消息并发言（本群为工作群，群聊记录对群成员、' + esc(bossLabel()) + '和群治理员可见）。' + esc(bossLabel()) + '不会自动入群，如需请用「群管理 → 邀请' + esc(bossLabel()) + '加入」。') +
      '<form data-form="invite" data-gid="' + esc(gid) + '" novalidate>' +
        '<div class="modal-body">' +
          '<div class="form-error" role="alert"></div>' +
          (people.length ? '<div class="field"><label style="display:flex;justify-content:space-between"><span>选择要邀请的伙伴</span><span class="hint pick-count-wrap">已选 <b id="pickCount" class="pick-count">0</b> 人</span></label><div class="pick-grid">' + people.map(pickItem).join('') + '</div></div>'
            : '<div class="empty"><span class="empty-mark">' + icon('checkCircle') + '</span><div class="empty-title">所有伙伴都在群里了</div></div>') +
        '</div>' +
        '<div class="modal-foot"><button type="button" class="btn" data-act="modal-close">取消</button>' + (people.length ? '<button type="submit" class="btn btn-primary">' + icon('plus', 'ico-sm') + '邀请加入</button>' : '') + '</div>' +
      '</form>'
    );
  }

  function openRenameModal(gid, name) {
    openModal(
      modalHead('修改群名') +
      '<form data-form="rename" data-gid="' + esc(gid) + '" novalidate>' +
        '<div class="modal-body"><div class="form-error" role="alert"></div>' +
          '<div class="field"><label for="rgName" style="display:flex;justify-content:space-between;gap:8px"><span>新群名 <span class="hint">1–30 字</span></span></label><input class="input" id="rgName" name="name" maxlength="30" value="' + esc(name || '') + '" autocomplete="off"></div>' +
        '</div>' +
        '<div class="modal-foot"><button type="button" class="btn" data-act="modal-close">取消</button><button type="submit" class="btn btn-primary">保存新群名</button></div>' +
      '</form>'
    );
  }

  function openInviteBossModal(gid, name) {
    openModal(
      modalHead('邀请' + bossLabel() + '加入「' + (name || '群聊') + '」？', esc(bossLabel()) + '不默认入群，需要群主单独邀请，' + esc(bossLabel()) + '可以接受或婉拒。发出邀请后，群里会出现一条系统消息。') +
      '<form data-form="invite-boss" data-gid="' + esc(gid) + '">' +
        '<div class="modal-body"><div class="form-error" role="alert"></div></div>' +
        '<div class="modal-foot"><button type="button" class="btn" data-act="modal-close">取消</button><button type="submit" class="btn btn-primary">' + icon('mail', 'ico-sm') + '发送邀请</button></div>' +
      '</form>'
    );
  }

  function openDissolveModal(gid, name) {
    openModal(
      modalHead('解散「' + (name || '群聊') + '」？', '解散后群聊会归档，不再出现在成员的群组列表里，成员也不能再进入。该操作不可恢复。') +
      '<form data-form="dissolve" data-gid="' + esc(gid) + '">' +
        '<div class="modal-body"><div class="form-error" role="alert"></div></div>' +
        '<div class="modal-foot"><button type="button" class="btn" data-act="modal-close">先不解散</button><button type="submit" class="btn btn-danger-solid">确认解散群聊</button></div>' +
      '</form>'
    );
  }

  function openLeaveModal(gid, name) {
    openModal(
      modalHead('退出「' + (name || '群聊') + '」？', '退出后你将看不到这个群的聊天，需要群主重新邀请才能回来。') +
      '<form data-form="leave" data-gid="' + esc(gid) + '">' +
        '<div class="modal-body"><div class="form-error" role="alert"></div></div>' +
        '<div class="modal-foot"><button type="button" class="btn" data-act="modal-close">取消</button><button type="submit" class="btn btn-danger-solid">退出群聊</button></div>' +
      '</form>'
    );
  }

  function openReportModal(gid, gname) {
    var groups = myGroupsForModal();
    if (!groups.length) {
      openModal(
        modalHead('汇报给' + bossLabel(), '群成员可以把群里的「结论、需要' + esc(bossLabel()) + '决定的事、下一步」整理成汇报卡发给' + esc(bossLabel()) + '。') +
        '<div class="modal-body"><div class="empty" style="padding:10px 0 16px"><span class="empty-mark">' + icon('users') + '</span><div class="empty-title">先加入或创建一个项目群</div><p class="empty-text">汇报卡需要写明来源群聊。创建项目群后就能在群里「汇报给' + esc(bossLabel()) + '」。</p></div></div>' +
        '<div class="modal-foot"><button type="button" class="btn" data-act="modal-close">关闭</button><button type="button" class="btn btn-primary" data-act="create-group-open">' + icon('plus', 'ico-sm') + '创建项目群</button></div>'
      );
      return;
    }
    var selected = gid || (groups.length === 1 ? groups[0].id : '');
    var options = groups.map(function (g) {
      return '<option value="' + esc(g.id) + '"' + (g.id === selected ? ' selected' : '') + '>' + esc(g.name) + '（' + esc(g.purpose) + '）</option>';
    }).join('');
    openModal(
      modalHead('汇报给' + bossLabel(), '把群里的结论、需要' + esc(bossLabel()) + '决定的事、下一步整理成汇报卡。' + esc(bossLabel()) + '不用入群也能看到，会标明来源群「' + esc(gname || '所选群聊') + '」和你。') +
      '<form data-form="report" novalidate>' +
        '<div class="modal-body">' +
          '<div class="form-error" role="alert"></div>' +
          '<div class="field"><label for="rpGroup">来源群聊</label><select class="select" id="rpGroup" name="group_id">' + options + '</select></div>' +
          '<div class="field"><label for="rpConclusion">结论 <span class="hint">必填</span></label><textarea class="textarea" id="rpConclusion" name="conclusion" maxlength="600" placeholder="群里讨论得出了什么结论"></textarea></div>' +
          '<div class="field"><label for="rpDecision">需要' + esc(bossLabel()) + '决定的事 <span class="hint">选填</span></label><textarea class="textarea" id="rpDecision" name="decision" maxlength="600" placeholder="需要' + esc(bossLabel()) + '拍板或回复的问题"></textarea></div>' +
          '<div class="field"><label for="rpNext">下一步 <span class="hint">选填</span></label><textarea class="textarea" id="rpNext" name="next_step" maxlength="600" placeholder="接下来准备怎么做"></textarea></div>' +
        '</div>' +
        '<div class="modal-foot"><button type="button" class="btn" data-act="modal-close">取消</button><button type="submit" class="btn btn-primary">' + icon('flag', 'ico-sm') + '发送汇报卡</button></div>' +
      '</form>'
    );
  }

  function openGovDisableModal(gid, name) {
    openModal(
      modalHead('停用「' + (name || '群聊') + '」？', '停用后群内成员只能查看，不能发言，也不能向' + esc(bossLabel()) + '发送汇报卡；处理完成可随时恢复。') +
      '<form data-form="gov-disable" data-gid="' + esc(gid) + '" novalidate>' +
        '<div class="modal-body"><div class="form-error" role="alert"></div>' +
          '<div class="field"><label for="gdNote">停用备注 <span class="hint">选填，不超过 100 字</span></label><input class="input" id="gdNote" name="note" maxlength="100" placeholder="例如：待整改原因" autocomplete="off"></div>' +
        '</div>' +
        '<div class="modal-foot"><button type="button" class="btn" data-act="modal-close">取消</button><button type="submit" class="btn btn-danger-solid">确认停用</button></div>' +
      '</form>'
    );
  }

  // 治理员群治理：只读查看某个群的群聊记录（查看会留痕）
  async function openGovGroupView(gid, name) {
    try {
      var d = await api('/api/governance/groups/' + encodeURIComponent(gid) + '/messages');
      var msgs = d.messages || [];
      var membersLine = (d.members || []).map(function (m) { return displayNameOf(m) + (m.member_role === 'owner' ? '（群主）' : ''); }).join('、');
      var stLabel = ({ active: '正常使用', archived: '已归档', disabled: '已停用' })[d.group.status] || d.group.status;
      var sub = '治理员群治理视角 · 只读查看（本次查看已记入治理审计）。用途：' + esc(d.group.purpose) + ' · 状态：' + esc(stLabel) +
        (d.group.disabled_note ? '（备注：' + esc(d.group.disabled_note) + '）' : '') +
        '<br>群主 ' + esc(displayOwnerName(d.group)) + ' · 成员：' + esc(membersLine || '—');
      openModal(
        modalHead('群聊记录 · ' + (d.group.name || name || '群聊'), sub) +
        '<div class="modal-body">' +
          '<div class="gov-chat-body">' + (msgs.length ? messagesHTML(msgs, { viewer: 'emp', isGroup: true, canReport: false }) : '<div class="empty-mini">这个群还没有消息。</div>') + '</div>' +
          '<p class="card-foot" style="margin-top:9px">群聊记录对群成员、' + esc(bossLabel()) + '和群治理员可见；此处只读，不提供发言与操作。</p>' +
        '</div>' +
        '<div class="modal-foot"><button type="button" class="btn" data-act="modal-close">关闭</button></div>',
        true
      );
      var box = document.querySelector('.gov-chat-body');
      if (box) box.scrollTop = box.scrollHeight;
    } catch (e) { notify(e.message); }
  }

  async function markMessageReport(gid, mid, el) {
    try {
      if (el) el.disabled = true;
      await api('/api/groups/' + encodeURIComponent(gid) + '/messages/' + encodeURIComponent(mid) + '/report', { method: 'POST' });
      notify('已标为汇报发给' + bossLabel() + '；同一内容不重复推送');
      await reloadCurrent();
    } catch (e) { notify(e.message); if (el) el.disabled = false; }
  }

  // ---------- 动作 ----------
  async function sendPm(empId, draftKey) {
    var text = (S.drafts[draftKey] || '').trim();
    if (!text) { notify('先写点内容再发送'); return; }
    if (S.sending) return;
    S.sending = true;
    try {
      await api('/api/pm/' + encodeURIComponent(empId), { method: 'POST', body: { content: text } });
      delete S.drafts[draftKey];
      var _pt = (S.data.threads || []).filter(function (x) { return x.emp && x.emp.id === empId; })[0];
      notify('已发送给 ' + ((_pt && _pt.emp && _pt.emp.name) || '对方') + '，对方尚未查看');
      S.pendingScroll = 'thread';
      await reloadCurrent();
    } catch (e) { notify('发送失败：' + (e.message || '请重试')); }
    finally { S.sending = false; }
  }

  async function sendGroup(gid, draftKey) {
    var text = (S.drafts[draftKey] || '').trim();
    if (!text) { notify('先写点内容再发送'); return; }
    if (S.sending) return;
    S.sending = true;
    try {
      await api('/api/groups/' + encodeURIComponent(gid) + '/messages', { method: 'POST', body: { content: text } });
      delete S.drafts[draftKey];
      S.pendingScroll = 'thread';
      await reloadCurrent();
    } catch (e) { notify('发送失败：' + (e.message || '请重试')); }
    finally { S.sending = false; }
  }

  async function setStatus(v) {
    try {
      await api('/api/status', { method: 'POST', body: { value: v } });
      // R-324-B BX-04：POST 返回的 status 是本人备注，不是实时状态；重新拉 /api/office 以 manual_status 更新高亮并刷新实时状态
      try {
        var fresh = await api('/api/office');
        if (fresh && !fresh.is_boss && S.data.officeEmp) S.data.officeEmp = fresh;
      } catch (e2) {
        // 刷新失败时只更新本人备注，绝不用提交返回值覆盖上方实时状态
        if (S.data.officeEmp) {
          S.data.officeEmp.manual_status = v
            ? { label: v, value: v, cls: ({ '工作中': 'working', '休息': 'rest', '离开': 'leave' })[v] || 'leave', src: '手动设置', at: new Date().toISOString().replace(/\.\d{3}Z$/, 'Z') }
            : { label: '未知', cls: 'unknown', src: '尚未设置', at: '—', value: '' };
        }
      }
      render();
      notify(v ? '备注已更新为「' + v + '」；实时状态仍以上方 Cindy 活动为准' : '备注已清除', 2000);
    } catch (e) { notify(e.message); }
  }

  async function saveDaily(submit) {
    var uid = S.role;
    var done = (S.drafts['daily:' + uid + ':done'] || '').trim();
    var block = (S.drafts['daily:' + uid + ':block'] || '').trim();
    var nxt = (S.drafts['daily:' + uid + ':next'] || '').trim();
    if (!done) { notify('请先填写「完成了什么」'); return; }
    try {
      await api('/api/daily', { method: 'POST', body: { done: done, block: block, next: nxt, submit: submit } });
      notify(submit ? '日报已本人确认并提交' : '日报草稿已保存');
      await reloadCurrent();
    } catch (e) {
      // 409 already_submitted：后端判定今日日报已提交 → 提示定稿文案并刷新为只读展示态
      if (e && (e.status === 409 || e.code === 'already_submitted')) {
        if (S.data.officeEmp && S.data.officeEmp.daily) S.data.officeEmp.daily.state = 'submitted';
        notify('今日日报已提交，不能再修改。', 4000);
        try { await reloadCurrent(); } catch (e2) { render(); }
        return;
      }
      notify(e.message);
    }
  }

  async function saveIdea(submit) {
    var uid = S.role;
    var key = 'idea:' + uid + ':new';
    var text = (S.drafts[key] || '').trim();
    if (!text) { notify('请先写点内容'); return; }
    var vis = submit ? S.ideaVis : 'self';
    try {
      await api('/api/ideas', { method: 'POST', body: { text: text, submit: submit, visibility: vis } });
      S.drafts[key] = '';
      notify(submit ? (vis === 'wang' ? '已提交，仅老板可见（默认）；可随时改范围或撤回' : '已提交，当前仅自己可见') : '草稿已保存（仅自己可见）');
      await reloadCurrent();
    } catch (e) { notify(e.message); }
  }

  async function ideaAct(op, id, body) {
    try {
      if (op === 'withdraw') await api('/api/ideas/' + encodeURIComponent(id) + '/withdraw', { method: 'POST' });
      else if (op === 'delete') await api('/api/ideas/' + encodeURIComponent(id), { method: 'DELETE' });
      else await api('/api/ideas/' + encodeURIComponent(id), { method: 'PATCH', body: body });
      notify(op === 'withdraw' ? '已撤回分享，返回草稿状态，仅自己可见' : (op === 'delete' ? '草稿已丢弃' : (body.submit ? (body.visibility === 'wang' ? '已提交，仅老板可见（默认）' : '已提交，仅自己可见') : (body.visibility === 'wang' ? '已改为仅老板可见（默认）' : '已改为仅自己可见'))));
      await reloadCurrent();
    } catch (e) { notify(e.message); }
  }

  async function handleAct(act, ds, el) {
    switch (act) {
      case 'retry': await renderRoute(); break;
      case 'modal-close': if (S.modalBusy) break; closeModal(); break;
      case 'avatar-lightbox-open': {
        var avi = el && el.querySelector ? el.querySelector('img') : null;
        if (!avi || (avi.complete && avi.naturalWidth === 0)) { notify('头像图片暂不可用'); break; }
        openAvatarLightbox(avi.getAttribute('src') || '', ds.avatarName || '成员', el);
        break;
      }
      case 'avatar-lightbox-close': closeAvatarLightbox(true); break;
      case 'idea-all-open': openIdeaAllModal(el); break;
      case 'idea-all-retry': await ideaAllFetch(); break;
      case 'hrm-modal-close': hrmCloseModal(); break;
      case 'hrm-search-clear': { var hh0 = hrmEnsure(); hh0.search = ''; render(); var si = document.getElementById('hrmSearch'); if (si) { try { si.focus(); } catch (e0) { /* noop */ } } break; }
      case 'hrm-retry': await hrmRetry(); break;
      case 'hrm-offboard-open': hrmOpenOffboardModal(ds.uid || ''); break;
      case 'hrm-archive-open': hrmOpenArchiveModal(ds.uid || ''); break;
      case 'hrm-receipt-open': hrmOpenReceiptModal(ds.uid || ''); break;
      case 'hrm-more-logs': { var hh1 = hrmEnsure(); hh1.changesLimit = (hh1.changesLimit || 20) + 20; render(); break; }
      case 'm23-new': location.hash = '#/boss/hr/recruit/new'; break;
      case 'm23-open': location.hash = '#/boss/hr/recruit/' + encodeURIComponent(ds.id || ''); break;
      case 'm23-edit': location.hash = '#/boss/hr/recruit/new/' + encodeURIComponent(ds.id || ''); break;
      case 'm23-list-retry': await m23LoadList(); render(); break;
      case 'm23-detail-retry': await reloadCurrent(); break;
      case 'm23-generate': await m23Generate(); break;
      case 'm23-add-person': m23AddPerson(); break;
      case 'm23-del-person': m23DelPerson(Number(ds.pi || 0)); break;
      case 'm23-regen-open': m23OpenRegenModal(); break;
      case 'm23-regen-confirm': await m23RegenConfirm(); break;
      case 'm23-draft-save': await m23OnDraftSave(); break;
      case 'm23-submit-open': await m23OpenSubmitModal(); break;
      case 'm23-confirm-submit': await m23ConfirmSubmit(); break;
      case 'm23-modal-close': m23CloseModal(); break;
      case 'm23-cancel-open': m23OpenCancelModal(); break;
      case 'm23-cancel-confirm': await m23CancelConfirm(); break;
      case 'auto-refresh-toggle': setAutoRefresh(!autoRefreshOn()); break;
      case 'req-refresh': await reqManualRefresh(); break;
      case 'req-retry': await reqRetryNow(); break;
      case 'req-stat': {
        if (reqUnavailableNow() || !S.req.loaded) break;
        var stv = ds.stat || 'all';
        if (S.req.filters.status !== stv) { S.req.filters.status = stv; render(); }
        break;
      }
      case 'req-project': {
        if (reqUnavailableNow() || !S.req.loaded) break;
        var pv = ds.v || '';
        if (S.req.filters.project !== pv) { S.req.filters.project = pv; render(); }
        break;
      }
      case 'req-status': {
        if (reqUnavailableNow() || !S.req.loaded) break;
        var sv = ds.v || 'all';
        if (S.req.filters.status !== sv) { S.req.filters.status = sv; render(); }
        break;
      }
      case 'req-priority': {
        if (reqUnavailableNow() || !S.req.loaded) break;
        var prv = ds.v || '';
        if (S.req.filters.priority !== prv) { S.req.filters.priority = prv; render(); }
        break;
      }
      case 'req-clear-search': {
        clearTimeout(S.req.searchTimer); S.req.searchTimer = null;
        S.req.filters.search = '';
        if (S.route.page === 'boss-requirements') {
          render();
          var si0 = document.getElementById('reqSearch');
          if (si0) { try { si0.focus({ preventScroll: true }); } catch (e) { /* noop */ } }
        }
        break;
      }
      case 'req-reset': {
        clearTimeout(S.req.searchTimer); S.req.searchTimer = null;
        reqResetFiltersState();
        if (S.route.page === 'boss-requirements') {
          render();
          var si1 = document.getElementById('reqSearch');
          if (si1) { try { si1.focus({ preventScroll: true }); } catch (e2) { /* noop */ } }
        }
        break;
      }
      case 'req-fold': {
        var fk = ds.fold === 'cancelled' ? 'cancelled' : 'completed';
        S.req.folds[fk] = !S.req.folds[fk];
        render();
        break;
      }
      case 'req-warnings-toggle':
        S.req.warningsOpen = !S.req.warningsOpen;
        render();
        break;
      case 'req-open': openReqDetail(ds.id); break;
      case 'req-edit': reqEditOpen(ds.id); break;
      case 'req-edit-cancel': reqEditCancel(); break;
      case 'req-edit-save': await reqEditSave(); break;
      case 'req-np-open': reqNewProjectOpen(); break;
      case 'req-np-cancel': if (!(S.req.newProject && S.req.newProject.busy)) { S.req.newProject = null; closeModal(); } break;
      case 'req-np-save': await reqNewProjectSubmit(); break;
      case 'req-nr-open': reqNewReqOpen(); break;
      case 'req-nr-cancel': if (!(S.req.newReq && S.req.newReq.busy)) { S.req.newReq = null; S.req.editOwners = []; S.req.editOwnerQuery = ''; closeModal(); } break;
      case 'req-nr-save': await reqNewReqSubmit(); break;
      case 'req-status-apply': await reqStatusApply(ds.to || ''); break;
      case 'req-del-open': reqDelOpen(); break;
      case 'req-del-cancel': if (!(S.req.deleteConfirm && S.req.deleteConfirm.busy)) { S.req.deleteConfirm = null; reqPaintDetailModal(true); } break;
      case 'req-del-confirm': await reqDeleteConfirmDo(); break;
      case 'req-owner-toggle': {
        if (!reqOwnerSyncDraft()) break;
        var _on = ds.name || ''; var _ois = S.req.editOwners || (S.req.editOwners = []);
        var _idx = _ois.indexOf(_on);
        if (_idx >= 0) _ois.splice(_idx, 1);
        else { var _rn = reqRosterUsers().map(function (u) { return u.name; }); if (_rn.indexOf(_on) >= 0 && _ois.indexOf(_on) < 0) _ois.push(_on); }
        reqOwnerPaint();
        break;
      }
      case 'req-owner-add-custom': {
        if (!reqOwnerSyncDraft()) break;
        var _cn = String(ds.name || '').trim();
        var _cos = S.req.editOwners || (S.req.editOwners = []);
        if (_cn && _cos.indexOf(_cn) < 0) _cos.push(_cn);
        S.req.editOwnerQuery = '';
        var _si = document.getElementById('reqEditOwnerSearch');
        if (_si) { _si.value = ''; try { _si.focus(); } catch (e1) { /* noop */ } }
        reqOwnerPaint();
        break;
      }
      case 'req-owner-remove': {
        if (!reqOwnerSyncDraft()) break;
        var _rm = ds.name || '';
        S.req.editOwners = (S.req.editOwners || []).filter(function (n) { return n !== _rm; });
        reqOwnerPaint();
        break;
      }
      case 'req-copy-doc': await reqCopyDoc(ds.path || '', el); break;
      case 'req-sheet-open': openReqSheet(); break;
      case 'req-sheet-close': if (!S.modalBusy) closeModal(); break;
      case 'req-sheet-apply': reqApplySheet(); break;
      case 'req-sheet-reset':
        if (S.req.draft) {
          S.req.draft.priority = ''; S.req.draft.owner = ''; S.req.draft.category = ''; S.req.draft.batch = ''; S.req.draft.sort = 'default';
          paintReqSheet();
        }
        break;
      case 'req-sheet-priority':
        if (S.req.draft) { S.req.draft.priority = ds.v || ''; paintReqSheet(); }
        break;
      case 'hr-refresh': await hrRefresh(); break;
      case 'hr-retry': await hrRefresh(); break;
      case 'hr-tab': hrSwitchTab(ds.tab || 'roster'); break;
      case 'hr-notice-close': S.hr.savedNotice = null; render(); break;
      case 'hr-edit-open': hrOpenEdit(ds.uid || ''); break;
      case 'mb-open': hrOpenDetail(ds.uid || ''); break;
      case 'mb-close': closeModal(); break;
      case 'mb-new': {
        if (S.route && S.route.page === 'boss-hr' && !(S.hr && S.hr.loaded)) { try { await hrLoad('route'); } catch (eN) { /* optional */ } }
        await hrOpenForm('new', ''); break;
      }
      case 'mb-edit': {
        if (S.route && S.route.page === 'boss-hr' && !(S.hr && S.hr.loaded)) { try { await hrLoad('route'); } catch (eE) { /* optional */ } }
        await hrOpenForm('edit', ds.uid || ''); break;
      }
      case 'hrm-goto-roster': {
        var _gru = ds.uid || '';
        if (S.hrm) S.hrm.focusUid = '';
        var _grh = '#/boss/roster' + (_gru ? '?uid=' + encodeURIComponent(_gru) : '');
        if (location.hash === _grh) render(); else location.hash = _grh;
        break;
      }
      case 'mb-form-cancel': if (!hrMb().form || !hrMb().form.busy) hrMbCloseAll(); break;
      case 'mb-form-save': await hrMbSubmit(); break;
      case 'mb-deact-open': hrMbOpenDeact(ds.uid || ''); break;
      case 'mb-deact-cancel': if (!hrMb().deact || !hrMb().deact.busy) hrMbCloseAll(); break;
      case 'mb-deact-confirm': await hrMbConfirmDeact(); break;
      case 'mb-avatar-pick': { var _afi = document.getElementById('mbAvatarFile'); if (_afi) _afi.click(); break; }
      case 'mb-avatar-clear': await hrMbAvatarClear(); break;
      case 'mb-sync': await hrMbSync(); break;
      case 'mb-dict-open': await hrDictOpen(); break;
      case 'mb-dict-close': hrDictClose(); break;
      case 'mb-dict-retry': { var _dd = hrDict(); _dd.loading = true; _dd.error = ''; hrDictPaint(); var _dok = await hrDictLoad(true); _dd.loading = false; if (_dok) { var _dl2 = hrDictLists(); _dd.depts = _dl2.depts; _dd.roles = _dl2.roles; } else { _dd.error = S.hr._dictError || '字典加载失败，请重试'; } hrDictPaint(); break; }
      case 'mb-dict-add-dept': await hrDictAdd('dept'); break;
      case 'mb-dict-add-role': await hrDictAdd('role'); break;
      case 'mb-dict-rename-start': hrDictRenameStart(ds.kind || 'dept', ds.key || ''); break;
      case 'mb-dict-rename-save': await hrDictRenameSave(); break;
      case 'mb-dict-rename-cancel': { var _dren = S.hr && S.hr.dict && S.hr.dict.ren; if (_dren && _dren.busy) break; if (S.hr && S.hr.dict) S.hr.dict.ren = null; hrDictPaint(); break; }
      case 'mb-dict-del': hrDictDelAsk(ds.kind || 'dept', ds.key || ''); break;
      case 'mb-dict-ov-cancel': hrDictOverlayCancel(); break;
      case 'mb-dict-ov-confirm': await hrDictDeleteConfirm(); break;
      case 'hr-edit-cancel': if (!S.modalBusy) closeModal(); break;
      case 'hr-edit-next': hrEditNext(); break;
      case 'hr-confirm-cancel': if (!S.modalBusy) closeModal(); break;
      case 'hr-confirm-save': await hrConfirmSave(); break;
      case 'hr-confirm-refresh': await hrConfirmRefresh(); break;
      case 'hr-work-refresh': await hrLoadWork('refresh'); break;
      case 'hr-work-retry': await hrLoadWork('refresh'); break;
      case 'hr-work-more': await hrLoadWork('more'); break;
      case 'hr-work-detail': hrWorkOpenDetail(parseInt(ds.idx, 10)); break;
      case 'inbox-filter': S.inboxFilter = ds.f; render(); break;
      case 'report-filter': S.reportsFilter = ds.f; render(); break;
      case 'send-pm-boss': await sendPm(ds.emp, ds.draft); break;
      case 'send-pm-emp': await sendPm(ds.emp, ds.draft); break;
      case 'send-group': await sendGroup(ds.gid, ds.draft); break;
      case 'report-read': {
        try {
          el.disabled = true;
          await api('/api/reports/' + encodeURIComponent(ds.id) + '/read', { method: 'POST' });
          notify('已标为已阅');
          await reloadCurrent();
        } catch (e) { notify(e.message); el.disabled = false; }
        break;
      }
      case 'group-respond': {
        var accept = ds.accept === '1';
        try {
          el.disabled = true;
          await api('/api/groups/' + encodeURIComponent(ds.gid) + '/respond', { method: 'POST', body: { accept: accept } });
          notify(accept ? '已加入群聊，可以在群聊里查看与发言' : '已婉拒邀请');
          await reloadCurrent();
        } catch (e) { notify(e.message); el.disabled = false; }
        break;
      }
      case 'settings-open':
        if (!S.isBoss) break;
        if (S.route && S.route.page === 'boss-settings') break;
        location.hash = '#/boss/settings';
        break;
      case 'cfg-preview-toggle':
        S.cfgPreviewOpen = !S.cfgPreviewOpen;
        render();
        break;
      case 'cfg-restore-open':
        if (cfgIsDefault()) break;
        openCfgRestoreModal(); break;
      case 'cfg-restore-confirm': await submitConfigReset(el); break;
      case 'sysbk-open': openSysbkModal(); break;
      case 'sysbk-confirm': await submitSysbkBackup(el); break;
      case 'sysbk-retry': await sysbkReloadAndRender(); break;
      case 'cfg-cancel':
        if (S.cfgDirty) { S.cfgPendingHash = '#/boss'; openCfgLeaveModal(); }
        else { S.cfgPendingHash = ''; location.hash = '#/boss'; }
        break;
      case 'cfg-leave-confirm': {
        closeModal();
        S.cfgDirty = false;
        var cfgTarget = S.cfgPendingHash || '#/boss';
        S.cfgPendingHash = '';
        if (location.hash === cfgTarget) { renderRoute(); } else { location.hash = cfgTarget; }
        break;
      }
      case 'cfg-leave-cancel': closeModal(); S.cfgPendingHash = ''; break;
      case 'cfg-prot-add': openCfgProtModal(ds.group === 'second' ? 'second' : 'hard'); break;
      case 'cfg-prot-pick': {
        var pg = ds.group === 'second' ? 'second' : 'hard';
        var pkey = pg === 'hard' ? 'hard_uids' : 'second_uids';
        var okey = pg === 'hard' ? 'second_uids' : 'hard_uids';
        if (!S.cfgDraft) S.cfgDraft = cfgEmptyDraft();
        var arr = (S.cfgDraft[pkey] || []).filter(function (x) { return x !== ds.uid; });
        var otherArr = (S.cfgDraft[okey] || []).filter(function (x) { return x !== ds.uid; });
        arr.push(ds.uid);
        S.cfgDraft[pkey] = arr;
        S.cfgDraft[okey] = otherArr;
        if (S.cfgProtShown) { delete S.cfgProtShown[pg]; delete S.cfgProtShown[okey === 'hard_uids' ? 'hard' : 'second']; delete S.cfgProtShown.global; }
        S.cfgDirty = cfgDirtyNow();
        render();
        openCfgProtModal(pg);
        break;
      }
      case 'cfg-prot-remove': {
        var rg = ds.group === 'second' ? 'second' : 'hard';
        var rkey = rg === 'hard' ? 'hard_uids' : 'second_uids';
        if (S.cfgDraft && S.cfgDraft[rkey]) S.cfgDraft[rkey] = S.cfgDraft[rkey].filter(function (x) { return x !== ds.uid; });
        if (S.cfgProtShown) { delete S.cfgProtShown[rg]; delete S.cfgProtShown.global; }
        S.cfgDirty = cfgDirtyNow();
        render();
        break;
      }
      case 'toast-close': { var tt = document.getElementById('toast'); if (tt) { tt.classList.remove('show'); } break; }
      case 'create-group-open': openCreateGroupModal(); break;
      case 'pick-all': {
        var pf = el.closest ? el.closest('form') : null;
        if (pf) { pf.querySelectorAll('.pick-item').forEach(function (it) { if (it.style.display !== 'none') { var cb = it.querySelector('input[name="members"]'); if (cb) cb.checked = true; } }); updatePickCount(pf); }
        break;
      }
      case 'pick-clear': {
        var pf2 = el.closest ? el.closest('form') : null;
        if (pf2) { pf2.querySelectorAll('input[name="members"]').forEach(function (cb) { cb.checked = false; }); updatePickCount(pf2); }
        break;
      }
      case 'invite-open': openInviteModal(ds.gid); break;
      case 'remove-open': openRemoveModal(ds.gid, ds.name); break;
      case 'rename-open': openRenameModal(ds.gid, ds.name); break;
      case 'invite-boss-open': openInviteBossModal(ds.gid, ds.name); break;
      case 'dissolve-open': openDissolveModal(ds.gid, ds.name); break;
      case 'leave-open': openLeaveModal(ds.gid, ds.name); break;
      case 'report-open': openReportModal(ds.gid || '', ds.name || ''); break;
      case 'report-msg': await markMessageReport(ds.gid, ds.mid, el); break;
      case 'gov-disable-open': openGovDisableModal(ds.gid, ds.name); break;
      case 'office-view': S.officeView = ds.v === 'list' ? 'list' : 'map'; try { sessionStorage.setItem('opc3_office_view', S.officeView); } catch (e) { /* noop */ } render(); break;
      case 'office-zoom-in': setOfficeZoom((S.officeZoom || 1) + OFFICE_ZOOM_STEP); break;
      case 'office-zoom-out': setOfficeZoom((S.officeZoom || 1) - OFFICE_ZOOM_STEP); break;
      case 'office-zoom-reset': setOfficeZoom(1); break;
      case 'desk-open': {
        var uid = ds.uid;
        var onOffice = S.route.page === 'boss-home' || S.route.page === 'boss-office';
        if (onOffice && ds.from === 'list') {
          // 清单视图点行：保持清单便于连续找人，高亮该行并打开同一详情（切回地图时该工位带定位高亮）
          S.officeFocus = uid;
          var rows = document.querySelectorAll('.office-row.is-focus');
          rows.forEach(function (r) { r.classList.remove('is-focus'); });
          var rowEl = document.querySelector('.office-row[data-uid="' + String(uid).replace(/"/g, '') + '"]');
          if (rowEl) rowEl.classList.add('is-focus');
        } else if (onOffice) {
          focusOfficeSeat(uid);
        } else {
          S.officeFocus = uid;
        }
        await openDeskModal(uid);
        break;
      }
      case 'reserved-open': openReservedModal(ds.slot, ds.dept); break;
      case 'ops-login': await opsLogin(ds.uid, ds.target || ''); break;
      case 'office-refresh': await refreshOfficeNow(); break;
      case 'gov-view-open': await openGovGroupView(ds.gid, ds.name); break;
      case 'gov-restore': {
        try {
          el.disabled = true;
          await api('/api/governance/groups/' + encodeURIComponent(ds.gid) + '/restore', { method: 'POST' });
          notify('已恢复正常使用');
          await reloadCurrent();
        } catch (e) { notify(e.message); el.disabled = false; }
        break;
      }
      case 'status-set': await setStatus(ds.v || ''); break;
      case 'mcp-revoke': {
        if (!window.confirm('撤销后该 MCP 令牌立即失效，需要重新签发并绑定。确认撤销？')) break;
        try {
          el.disabled = true;
          await api('/api/mcp/bindings/' + encodeURIComponent(ds.id) + '/revoke', { method: 'POST' });
          notify('MCP 令牌已撤销');
          await reloadCurrent();
        } catch (e) { notify(e.message || '撤销失败'); el.disabled = false; }
        break;
      }
      case 'daily-draft': await saveDaily(false); break;
      case 'daily-submit': await saveDaily(true); break;
      case 'idea-draft': await saveIdea(false); break;
      case 'idea-submit': await saveIdea(true); break;
      case 'idea-withdraw': await ideaAct('withdraw', ds.id, null); break;
      case 'idea-del': await ideaAct('delete', ds.id, null); break;
      case 'idea-vis': await ideaAct('patch', ds.id, { visibility: ds.vis }); break;
      case 'idea-submit-draft': await ideaAct('patch', ds.id, { visibility: ds.vis, submit: true }); break;
      default: await actV11(act, ds, el); break;
    }
  }

  // R-405 lightbox：点遮罩关、Esc 关、Tab 留在关闭按钮；打开时先在捕获阶段拦截 Esc，避免关掉下层工位详情
  document.addEventListener('click', function (e) {
    var lbMask = document.getElementById('avatarLightbox');
    if (lbMask && e.target === lbMask) closeAvatarLightbox(true);
  });
  document.addEventListener('keydown', function (e) {
    var lbKey = document.getElementById('avatarLightbox');
    if (!lbKey) return;
    if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); closeAvatarLightbox(true); return; }
    if (e.key === 'Tab') {
      var lbFocus = lbKey.querySelector('.avatar-lightbox-close');
      e.preventDefault();
      if (lbFocus && typeof lbFocus.focus === 'function') { try { lbFocus.focus({ preventScroll: true }); } catch (e0) { /* noop */ } }
    }
  }, true);
  window.addEventListener('hashchange', function () { if (document.getElementById('avatarLightbox')) closeAvatarLightbox(false); });

  document.addEventListener('click', function (e) {
    if (e.target && e.target.classList && e.target.classList.contains('modal-backdrop')) { if (S.modalBusy) return; closeModal(); return; }
    var el = e.target.closest ? e.target.closest('[data-act]') : null;
    if (!el) return;
    // 让 <details class="menu"> 里的菜单项点击后自动收起
    var hostMenu = el.closest('details.menu');
    if (hostMenu) hostMenu.removeAttribute('open');
    handleAct(el.dataset.act, el.dataset, el, e).catch(function (err) { notify(err.message || '操作失败'); });
  });

  document.addEventListener('focusout', function (e) {
    var t = e.target;
    if (t && t.closest && t.closest('.hrm-modal')) {
      var hmf = hrmEnsure();
      if (hmf.modal && hmf.modal.kind === 'offboard') {
        if (t.id === 'hrmConfirmName') hmf.modal.touchedName = true;
        if (t.id === 'hrmReason') hmf.modal.touchedReason = true;
      }
      hrmModalInput(t); return;
    }
    if (t && t.matches && t.matches('input[data-hr-field="display"]')) { hrOnEditBlur(); return; }
    if (t && t.matches && t.matches('input[data-cfg-field]')) {
      var k = t.dataset.cfgField;
      if (!S.cfgTouched) S.cfgTouched = {};
      S.cfgTouched[k] = true;
      var f = cfgFieldByKey(k);
      if (f) cfgSetErrorUI(k, cfgValidateField(f, t.value));
    }
  });
  window.addEventListener('beforeunload', function (e) {
    if (S.cfgDirty && S.route && S.route.page === 'boss-settings') { e.preventDefault(); e.returnValue = ''; return ''; }
  });

  document.addEventListener('submit', async function (e) {
    var f = e.target.closest('form[data-form]');
    if (!f) return;
    e.preventDefault();
    var kind = f.dataset.form;
    if (S.modalBusy) return;
    var fd = new FormData(f);
    var submitBtn = f.querySelector('button[type="submit"]');
    var errBox = f.querySelector('.form-error');
    function showErr(msg) { if (errBox) { errBox.textContent = msg; errBox.classList.add('show'); } }
    S.modalBusy = true;
    if (submitBtn) submitBtn.disabled = true;
    try {
      if (kind === 'config-page') {
        if (submitBtn) submitBtn.disabled = false;
        S.modalBusy = false;
        await submitConfigPage(f, submitBtn);
        return;
      } else if (kind === 'create-group') {
        var name = String(fd.get('name') || '').trim();
        var purpose = String(fd.get('purpose') || '');
        var members = fd.getAll('members');
        if (!name) throw new Error('请填写群名（1–30 字）');
        if (name.length > 30) throw new Error('群名不超过 30 字');
        if (!purpose) throw new Error('请选择用途');
        if (submitBtn) { submitBtn.dataset.label = submitBtn.innerHTML; submitBtn.textContent = '创建中…'; }
        var r = await api('/api/groups', { method: 'POST', body: { name: name, purpose: purpose, member_ids: members } });
        closeModal(); notify(S.isBoss ? '群聊已创建，你是群主，可以发消息或继续邀请成员' : '项目群已创建');
        S.gid = r.id; S.pendingScroll = 'thread';
        var target = (S.isBoss ? '#/boss/groups/' : '#/emp/groups/') + encodeURIComponent(r.id);
        if (location.hash === target) { await renderRoute(); } else { location.hash = target; }
      } else if (kind === 'remove') {
        var rmUid = String(fd.get('user_id') || '');
        if (!rmUid) throw new Error('请选择要移除的成员');
        await api('/api/groups/' + encodeURIComponent(f.dataset.gid) + '/remove', { method: 'POST', body: { user_id: rmUid } });
        closeModal(); notify('已移除成员');
        await reloadCurrent();
      } else if (kind === 'invite') {
        var gid = f.dataset.gid;
        var mem = fd.getAll('members');
        if (!mem.length) throw new Error('请选择要邀请的伙伴');
        var r2 = await api('/api/groups/' + encodeURIComponent(gid) + '/invite', { method: 'POST', body: { member_ids: mem } });
        closeModal(); notify('已邀请 ' + (r2.invited || []).join('、') + ' 加入群聊');
        await reloadCurrent();
      } else if (kind === 'rename') {
        var newName = String(fd.get('name') || '').trim();
        if (!newName) throw new Error('请填写群名（1–30 字）');
        if (newName.length > 30) throw new Error('群名不超过 30 字');
        await api('/api/groups/' + encodeURIComponent(f.dataset.gid) + '/rename', { method: 'POST', body: { name: newName } });
        closeModal(); notify('群名已更新');
        await reloadCurrent();
      } else if (kind === 'invite-boss') {
        await api('/api/groups/' + encodeURIComponent(f.dataset.gid) + '/invite-boss', { method: 'POST' });
        closeModal(); notify('已邀请' + bossLabel() + '，等待' + bossLabel() + '确认');
        await reloadCurrent();
      } else if (kind === 'dissolve') {
        await api('/api/groups/' + encodeURIComponent(f.dataset.gid) + '/dissolve', { method: 'POST' });
        closeModal(); notify('群聊已解散并归档');
        S.gid = null; S.pendingScroll = null;
        var dTarget = S.isBoss ? '#/boss/groups' : '#/emp/groups';
        if (location.hash === dTarget) { await renderRoute(); } else { location.hash = dTarget; }
      } else if (kind === 'leave') {
        await api('/api/groups/' + encodeURIComponent(f.dataset.gid) + '/leave', { method: 'POST' });
        closeModal(); notify('已退出群聊');
        S.gid = null; S.pendingScroll = null;
        var lTarget = S.isBoss ? '#/boss/groups' : '#/emp/groups';
        if (location.hash === lTarget) { await renderRoute(); } else { location.hash = lTarget; }
      } else if (kind === 'report') {
        var groupId = String(fd.get('group_id') || '');
        var conclusion = String(fd.get('conclusion') || '').trim();
        var decision = String(fd.get('decision') || '').trim();
        var nextStep = String(fd.get('next_step') || '').trim();
        if (!groupId) throw new Error('请选择来源群聊');
        if (!conclusion) throw new Error('请先写清结论');
        await api('/api/reports', { method: 'POST', body: { group_id: groupId, conclusion: conclusion, decision: decision, next_step: nextStep } });
        closeModal(); notify('汇报卡已发给' + bossLabel() + '（来源群与发起人已标明）');
        await reloadCurrent();
      } else if (kind === 'hrm-offboard') {
        await hrmSubmitOffboard(f, submitBtn);
      } else if (kind === 'hrm-receipt') {
        await hrmSubmitReceipt(f, submitBtn);
      } else if (kind === 'gov-disable') {
        var note = String(fd.get('note') || '').trim();
        await api('/api/governance/groups/' + encodeURIComponent(f.dataset.gid) + '/disable', { method: 'POST', body: { note: note } });
        closeModal(); notify('已停用该群聊，成员暂不能发言');
        await reloadCurrent();
      } else if (kind === 'perf-review') {
        await savePerfDraftForm(f);
      }
    } catch (err) {
      showErr(err.message || '操作失败');
      notify(err.message || '操作失败', 3600);
    } finally {
      S.modalBusy = false;
      if (submitBtn) { submitBtn.disabled = false; if (submitBtn.dataset.label) { submitBtn.innerHTML = submitBtn.dataset.label; delete submitBtn.dataset.label; } }
    }
  });

  document.addEventListener('input', function (e) {
    var t = e.target;
    // R-357：在新建/编辑表单里继续输入时，清掉该字段的就地红字与顶部提示
    if (t && t.closest && S.req && (S.req.newProject || S.req.newReq || S.req.editing) && t.closest('#modalRoot .req-edit-field')) {
      var _fe = t.closest('.req-edit-field'); var _feErr = _fe ? _fe.querySelector('.req-edit-ferr') : null;
      if (_feErr) _feErr.remove();
      var _feAl = document.querySelector('#modalRoot .req-edit-alert'); if (_feAl) _feAl.remove();
    }
    if (t && S.hr && S.hr.dict && S.hr.dict.open) {
      if (t.id === 'mbDictAddDept') { S.hr.dict.addDept.val = t.value; if (S.hr.dict.addDept.err) { S.hr.dict.addDept.err = ''; var _de1 = document.getElementById('mbDictAddDeptErr'); if (_de1) _de1.textContent = ''; } return; }
      if (t.id === 'mbDictAddRole') { S.hr.dict.addRole.val = t.value; if (S.hr.dict.addRole.err) { S.hr.dict.addRole.err = ''; var _de2 = document.getElementById('mbDictAddRoleErr'); if (_de2) _de2.textContent = ''; } return; }
      if (t.id === 'mbDictRenameInput' && S.hr.dict.ren) { S.hr.dict.ren.val = t.value; if (S.hr.dict.ren.err) { S.hr.dict.ren.err = ''; var _de3 = document.getElementById('mbDictRenameErr'); if (_de3) _de3.textContent = ''; } return; }
    }
    if (t && t.getAttribute && t.getAttribute('data-mb-field')) { hrMbOnField(t); return; }
    if (t && t.id === 'reqEditOwnerSearch' && S.req) { S.req.editOwnerQuery = t.value; reqOwnerPaint(); return; }
    if (t && t.id === 'hrmSearch') { var hhs = hrmEnsure(); hhs.search = t.value; render(); return; }
    if (t && t.matches && t.matches('.m23-person [data-pf]')) { m23Input(t); return; }
    if (t && t.closest && t.closest('.hrm-modal')) { hrmModalInput(t); return; }
    if (t && t.matches && t.matches('input[data-hr-field="display"]')) {
      hrOnEditInput(t.value);
      return;
    }
    if (t && t.id === 'reqSearch' && S.req) {
      S.req.filters.search = t.value;
      var clr = t.parentNode ? t.parentNode.querySelector('.req-search-clear') : null;
      if (clr) clr.classList.toggle('hidden', t.value === '');
      clearTimeout(S.req.searchTimer);
      if (e.isComposing || S.req.composing) return;
      S.req.searchTimer = setTimeout(function () {
        S.req.searchTimer = null;
        if (S.req.composing) return;
        if (S.route && S.route.page === 'boss-requirements') render();
      }, 200);
      return;
    }
    if (t && t.matches && t.matches('input[data-cfg-field]')) {
      if (!S.cfgDraft) S.cfgDraft = cfgEmptyDraft();
      var cfgKey = t.dataset.cfgField;
      var cfgVal = t.value;
      if (cfgKey === 'seal' && /^[a-z]$/.test(cfgVal)) { cfgVal = cfgVal.toUpperCase(); t.value = cfgVal; }
      S.cfgDraft[cfgKey] = cfgVal;
      if (S.cfgServerErrors) delete S.cfgServerErrors[cfgKey];
      var cfgF = cfgFieldByKey(cfgKey);
      if (cfgF) {
        var cfgCntEl = document.getElementById('cfgCount-' + cfgKey);
        if (cfgCntEl) cfgCntEl.textContent = cfgKey === 'seal' ? '' : (cfgCharLen(cfgVal.trim()) + '/' + cfgF.max);
      }
      if (S.cfgTouched && S.cfgTouched[cfgKey]) {
        cfgSetErrorUI(cfgKey, cfgF ? cfgValidateField(cfgF, cfgVal) : '');
      } else if (cfgF) {
        S.cfgErrTimers = S.cfgErrTimers || {};
        clearTimeout(S.cfgErrTimers[cfgKey]);
        (function (k, f2) {
          S.cfgErrTimers[k] = setTimeout(function () {
            if (!S.cfgTouched) S.cfgTouched = {};
            S.cfgTouched[k] = true;
            cfgSetErrorUI(k, cfgValidateField(f2, (S.cfgDraft || {})[k] || ''));
          }, 300);
        })(cfgKey, cfgF);
      }
      S.cfgDirty = cfgDirtyNow();
      cfgUpdatePreview();
      return;
    }
    if (t && t.id === 'cgName') { var ncnt = document.getElementById('cgNameCount'); if (ncnt) ncnt.textContent = t.value.trim().length + '/30'; }
    if (t && t.id === 'pickSearch') {
      var pform = t.closest('form'); if (pform) {
        var q = t.value.trim().toLowerCase();
        var shown = 0;
        pform.querySelectorAll('.pick-item').forEach(function (it) {
          var hit = !q || (it.dataset.search || '').indexOf(q) >= 0;
          it.style.display = hit ? '' : 'none';
          if (hit) shown++;
        });
        var pe = pform.querySelector('#pickEmpty'); if (pe) pe.hidden = shown > 0;
      }
    }
    if (t && t.matches && t.matches('textarea[data-draft]')) {
      S.drafts[t.dataset.draft] = t.value;
      autoGrow(t);
      updateComposerState(t);
    }
    onV11Input(t);
  });

  document.addEventListener('compositionstart', function (e) {
    if (e.target && e.target.id === 'reqSearch' && S.req) S.req.composing = true;
  });
  document.addEventListener('compositionend', function (e) {
    if (e.target && e.target.id === 'reqSearch' && S.req) {
      S.req.composing = false;
      S.req.filters.search = e.target.value;
      clearTimeout(S.req.searchTimer);
      S.req.searchTimer = setTimeout(function () {
        S.req.searchTimer = null;
        if (S.route && S.route.page === 'boss-requirements') render();
      }, 200);
    }
  });

  document.addEventListener('change', function (e) {
    var t = e.target;
    if (!t || !t.matches) return;
    if (t.id === 'mbAvatarFile') { hrMbAvatarPick(t); return; }
    if (t.id === 'reqStatusSelect') { reqStatusApply(t.value); return; }
    if (t.matches('input[data-req-prio]')) {
      var grp = t.closest ? t.closest('.req-prio-radios') : null;
      if (grp) {
        var rds = grp.querySelectorAll('input[data-req-prio]');
        for (var ri = 0; ri < rds.length; ri++) rds[ri].setAttribute('aria-checked', rds[ri].checked ? 'true' : 'false');
      }
      var pf = t.closest ? t.closest('.req-edit-field') : null;
      var perr = pf ? pf.querySelector('.req-edit-ferr') : null;
      if (perr) perr.remove();
      return;
    }
    if (t.getAttribute && t.getAttribute('data-mb-field')) { hrMbOnField(t); return; }
    if (t.closest && t.closest('.hrm-modal')) { hrmModalInput(t); return; }
    if (t.matches('input[name="m23EmpType"],input[data-m23-confirm-pi]')) { m23Change(t); return; }
    if (t.matches('select[data-req-select]')) {
      var rk = t.dataset.reqSelect;
      if (S.req && (rk === 'owner' || rk === 'category' || rk === 'batch' || rk === 'sort')) {
        if (S.req.filters[rk] !== t.value) { S.req.filters[rk] = t.value; render(); }
      }
      return;
    }
    if (t.matches('select[data-hr-work-uid]')) { hrChangeWorkUid(t.value); return; }
    if (t.matches('select[data-req-draft]')) {
      var dk = t.dataset.reqDraft;
      if (S.req && S.req.draft) S.req.draft[dk] = t.value;
      return;
    }
    if (!t) return;
    if (t.id === 'ideaVis') { S.ideaVis = t.value; return; }
    if (onV11Change(t)) return;
    if (t.name === 'members' && t.closest && t.closest('form[data-form]')) {
      updatePickCount(t.closest('form'));
    }
    if (t.name === 'user_id' && t.closest && t.closest('form')) {
      var rf = t.closest('form');
      rf.querySelectorAll('.pick-item').forEach(function (it) { var rb = it.querySelector('input[name="user_id"]'); it.classList.toggle('is-picked', !!(rb && rb.checked)); });
    }
  });

  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') {
      var mr = document.getElementById('modalRoot');
      if (mr && mr.children.length && !S.modalBusy) {
        if (S.req && S.req.deleteConfirm) { S.req.deleteConfirm = null; reqPaintDetailModal(true); }
        else closeModal();
      }
      document.querySelectorAll('details.menu[open]').forEach(function (d) { d.removeAttribute('open'); });
      return;
    }
    var mr2 = document.getElementById('modalRoot');
    if (mr2 && mr2.children.length && e.key === 'Tab') {
      var focusables = Array.prototype.filter.call(mr2.querySelectorAll('a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'), function (el) { return el.offsetParent !== null; });
      if (focusables.length) {
        var firstF = focusables[0], lastF = focusables[focusables.length - 1];
        if (e.shiftKey && (document.activeElement === firstF || document.activeElement === mr2.querySelector('.modal, .req-sheet'))) { e.preventDefault(); lastF.focus(); return; }
        if (!e.shiftKey && document.activeElement === lastF) { e.preventDefault(); firstF.focus(); return; }
      }
    }
    if (mr2 && mr2.children.length) return;
    var curRoute = parseHash();
    if ((curRoute.page === 'boss-home' || curRoute.page === 'boss-office') && S.officeView !== 'list' && !S.error) {
      var aeK = document.activeElement;
      var typingK = !!(aeK && /^(INPUT|TEXTAREA|SELECT)$/.test(aeK.tagName));
      if (!typingK && !e.ctrlKey && !e.metaKey && !e.altKey) {
        if (e.key === '+' || e.key === '=') { e.preventDefault(); setOfficeZoom((S.officeZoom || 1) + OFFICE_ZOOM_STEP); return; }
        if (e.key === '-' || e.key === '_') { e.preventDefault(); setOfficeZoom((S.officeZoom || 1) - OFFICE_ZOOM_STEP); return; }
        if (e.key === '0') { e.preventDefault(); setOfficeZoom(1); return; }
      }
    }
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing && e.keyCode !== 229) {
      var ta = e.target && e.target.closest ? e.target.closest('textarea[data-enter-send]') : null;
      if (ta && isDesktop()) {
        e.preventDefault();
        var box = ta.closest('.composer');
        var btn = box ? box.querySelector('.send-btn') : null;
        if (btn && !btn.disabled) btn.click();
      }
    }
  });

  // 点开「群管理」菜单时，收起其他已展开的菜单
  document.addEventListener('toggle', function (e) {
    var d = e.target;
    if (d && d.matches && d.matches('details.menu') && d.open) {
      document.querySelectorAll('details.menu[open]').forEach(function (o) { if (o !== d) o.removeAttribute('open'); });
    }
  }, true);

  // 地图缩放：滚轮 / 双击空白（手机用按钮 + 双击空白）；prefers-reduced-motion 由 CSS 关闭过渡
  document.addEventListener('wheel', function (e) {
    if (!S.ready || !e.target || !e.target.closest) return;
    var r = parseHash();
    if (r.page !== 'boss-home' && r.page !== 'boss-office') return;
    if (S.officeView === 'list') return;
    if (!e.target.closest('#officeViewport')) return;
    e.preventDefault();
    setOfficeZoom((S.officeZoom || 1) + (e.deltaY < 0 ? 1 : -1) * OFFICE_ZOOM_STEP);
  }, { passive: false });
  document.addEventListener('dblclick', function (e) {
    if (!S.ready || !e.target || !e.target.closest) return;
    var r = parseHash();
    if (r.page !== 'boss-home' && r.page !== 'boss-office') return;
    if (S.officeView === 'list') return;
    if (!e.target.closest('#officeViewport')) return;
    if (e.target.closest('button')) return;
    setOfficeZoom((S.officeZoom || 1) > 1.001 ? 1 : 1.5);
  });

  // R-347 2D 办公室：放大后拖拽平移（鼠标/触摸 pointer 事件，边界限位、不破坏点击定位）
  var officeDragState = null, officeDragEndAt = 0;
  document.addEventListener('pointerdown', function (e) {
    officeDragEndAt = 0; // 新的真实点击/触摸序列开始：解除上一次拖拽后的 click 抑制
    if (!S.ready || !e.target || !e.target.closest) return;
    var r = parseHash();
    if (r.page !== 'boss-home' && r.page !== 'boss-office') return;
    if (S.officeView === 'list') return;
    if (!e.target.closest('#officeViewport')) return;
    if ((S.officeZoom || 1) <= 1.001) return;
    if (e.pointerType === 'mouse' && e.button !== 0) return;
    officeDragState = { id: e.pointerId, x: e.clientX, y: e.clientY, panX: S.officePan.x || 0, panY: S.officePan.y || 0, moved: false };
  }, true);
  document.addEventListener('pointermove', function (e) {
    if (!officeDragState || e.pointerId !== officeDragState.id) return;
    var dx = e.clientX - officeDragState.x, dy = e.clientY - officeDragState.y;
    if (!officeDragState.moved && (Math.abs(dx) > 5 || Math.abs(dy) > 5)) {
      officeDragState.moved = true;
      var vp1 = document.getElementById('officeViewport');
      if (vp1) vp1.classList.add('is-panning');
      try { if (vp1 && vp1.setPointerCapture && e.pointerId !== undefined) vp1.setPointerCapture(e.pointerId); } catch (e0) { /* synthetic event */ }
      document.body.classList.add('office-panning');
    }
    if (!officeDragState.moved) return;
    if (e.cancelable) e.preventDefault();
    S.officePan.x = officeDragState.panX + dx;
    S.officePan.y = officeDragState.panY + dy;
    clampOfficePan();
    applyOfficeTransform();
  }, { passive: false });
  function officeEndDrag(e) {
    if (!officeDragState) return;
    if (e && e.pointerId !== undefined && e.pointerId !== officeDragState.id) return;
    var st = officeDragState; officeDragState = null;
    if (st.moved) officeDragEndAt = Date.now();
    var vp = document.getElementById('officeViewport');
    if (vp) { vp.classList.remove('is-panning'); try { if (vp.hasPointerCapture && e && e.pointerId !== undefined && vp.hasPointerCapture(e.pointerId)) vp.releasePointerCapture(e.pointerId); } catch (e1) { /* noop */ } }
    document.body.classList.remove('office-panning');
  }
  document.addEventListener('pointerup', officeEndDrag, true);
  document.addEventListener('pointercancel', officeEndDrag, true);
  document.addEventListener('click', function (e) {
    if (officeDragEndAt && Date.now() - officeDragEndAt < 350) { officeDragEndAt = 0; e.stopPropagation(); e.preventDefault(); }
  }, true);

  window.addEventListener('hashchange', function () {
    if (!S.ready) return;
    var r = parseHash();
    if (S.cfgDirty && S.route && S.route.page === 'boss-settings' && r.page !== 'boss-settings') {
      S.cfgPendingHash = location.hash || '#/boss';
      history.replaceState(null, '', '#/boss/settings');
      openCfgLeaveModal();
      return;
    }
    if (['boss-pm', 'emp-group', 'emp-pm', 'boss-inbox'].indexOf(r.page) >= 0 && r.page !== 'boss-inbox') S.pendingScroll = 'thread';
    if (['boss-pm', 'emp-group', 'emp-pm', 'boss-inbox', 'boss-peer'].indexOf(r.page) >= 0 && r.page !== 'boss-inbox') S.pendingScroll = 'thread';
    if ((r.page === 'boss-inbox' || r.page === 'boss-groups' || r.page === 'emp-groups') && !isDesktop()) { S.pendingScroll = null; }
    S.scrollTopPending = true;
    renderRoute();
  });
  // 重复点击当前页签（hash 不变不触发 hashchange）也回到顶部
  document.addEventListener('click', function (e) {
    if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return; // R-337：辅助键/中键点击不回顶
    var a = e.target && e.target.closest ? e.target.closest('a[href^="#/"]') : null;
    if (!a) return;
    if (a.getAttribute('href') === location.hash) {
      try { window.scrollTo(0, 0); document.documentElement.scrollTop = 0; document.body.scrollTop = 0; } catch (e2) { /* noop */ }
    }
  });

  // ---------- R-406 自动刷新保护：用户可控开关＋交互中推迟＋无变化不重绘 ----------
  var __rfScrollAt = 0, __rfPointerAt = 0;
  window.addEventListener('scroll', function () { __rfScrollAt = Date.now(); }, { capture: true, passive: true });
  window.addEventListener('wheel', function () { __rfScrollAt = Date.now(); }, { capture: true, passive: true });
  window.addEventListener('touchmove', function () { __rfScrollAt = Date.now(); }, { capture: true, passive: true });
  window.addEventListener('touchstart', function () { __rfPointerAt = Date.now(); }, { capture: true, passive: true });
  document.addEventListener('pointerdown', function () { __rfPointerAt = Date.now(); }, true);
  function autoRefreshOn() { return S.autoRefresh !== false; }
  function autoRefreshBtnPaint() {
    var b = document.getElementById('autoRefreshBtn'); if (!b) return;
    var on = autoRefreshOn();
    b.setAttribute('aria-checked', on ? 'true' : 'false');
    b.classList.toggle('is-on', on);
    b.classList.toggle('is-off', !on);
    b.setAttribute('title', on ? '自动刷新：开（点击关闭）' : '自动刷新：关（点击开启）');
    b.setAttribute('aria-label', on ? '自动刷新：开' : '自动刷新：关');
    var st = b.querySelector('.auto-state'); if (st) st.textContent = on ? '开' : '关';
  }
  function setAutoRefresh(on) {
    S.autoRefresh = !!on;
    try { localStorage.setItem('opc3_auto_refresh', S.autoRefresh ? '1' : '0'); } catch (e) { /* noop */ }
    autoRefreshBtnPaint();
    updateOfficeUpdatedLabel(); // 办公室页「每 5 秒自动刷新」↔「自动刷新已关闭」同位置切换（不整页重绘）
    notify(S.autoRefresh ? '已开启自动刷新' : '已关闭自动刷新');
    if (S.autoRefresh && S.ready) {
      var r = parseHash();
      if (guardRoute(r)) return;
      if (r.page === 'boss-requirements') { if (!rfInteracting()) reqAutoRefresh(); }
      else { if (!rfInteracting()) softRefresh(); }
    }
  }
  function rfModalOpen() { var mr = document.getElementById('modalRoot'); return !!(mr && mr.children.length); }
  function rfEditableFocus() {
    var ae = document.activeElement;
    if (!ae || ae === document.body) return false;
    var tag = ae.tagName;
    if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return true;
    if (ae.isContentEditable) return true;
    return false;
  }
  // 交互中：输入/下拉聚焦中、details 菜单展开中、滚动/点击 1.5s 内 → 推迟刷新与整页重绘
  function rfInteracting() {
    var now = Date.now();
    if (rfEditableFocus()) return true;
    if (document.querySelector('details[open]')) return true;
    if (now - __rfScrollAt < 1500) return true;
    if (now - __rfPointerAt < 700) return true;
    if (S.req && S.req.composing) return true;
    return false;
  }
  // 路由级数据签名：轮询后签名不变 → 不重绘（仅更新 chrome/时间戳）；变化才按需局部更新或重绘
  function hrStableSig() {
    function noSync(o, keys) {
      if (!o || typeof o !== 'object') return o;
      var c = Object.assign({}, o);
      keys.forEach(function (k) { delete c[k]; });
      return c;
    }
    return JSON.stringify([
      noSync(S.hr.roster || null, ['synced_at']),
      noSync(S.hr.status || null, ['roster_synced_at', 'workitems_synced_at']),
      S.hr.rosterError || '',
      S.hr.statusError || ''
    ]);
  }
  function routeSig(route) {
    var p = route && route.page;
    if (p === 'boss-home' || p === 'boss-office' || p === 'boss-overview') return JSON.stringify(S.data.office || null);
    var sig = JSON.stringify(S.data || null);
    if (p === 'boss-roster') sig += '|hr:' + hrStableSig();
    return sig;
  }
  // ---------- 轮询（每 5 秒静默刷新，状态更新 10 秒内可见；不打断输入、滚动、下拉与弹窗） ----------
  async function softRefresh() {
    if (!S.ready || document.hidden || !S.token || S.polling) return;
    if (!autoRefreshOn()) return;
    var route = parseHash();
    if (guardRoute(route)) return;
    if (rfInteracting()) return;
    // R-406：弹窗内输入/下拉聚焦或刚点击时被暂缓的详情数据更新，在交互结束后补一次
    if (S.req && S.req.detailPending && S.modalKind === 'req-detail' && S.req.detailId && !S.req.editing && !S.req.deleteConfirm && !S.req.newReq && !S.req.newProject) {
      var _dae = document.activeElement;
      var _dmodal = document.querySelector('#modalRoot .req-modal');
      var _typingInModal = !!(_dae && _dmodal && _dmodal.contains(_dae) && (_dae.tagName === 'SELECT' || _dae.tagName === 'INPUT' || _dae.tagName === 'TEXTAREA'));
      if (!_typingInModal) reqSyncDetailSnapshot();
    }
    // R-406：上一轮被交互推迟的整页重绘，在交互结束且无弹窗时补刷一次（数据早已在内存）
    if (S.rfDirty && !rfModalOpen()) {
      S.rfDirty = false;
      if (route.page !== 'ops') render();
    }
    if (route.page === 'ops' || route.page === 'boss-settings' || route.page === 'boss-requirements' || route.page === 'boss-hr') return;
    var mr = document.getElementById('modalRoot');
    var modalOpen = !!(mr && mr.children.length);
    var officeRoute = route.page === 'boss-home' || route.page === 'boss-office';
    if (modalOpen && !officeRoute) return;
    if (['emp-report', 'gov-roster', 'gov-dm', 'boss-team-weekly', 'boss-team-okr', 'boss-team-perf', 'boss-peer'].indexOf(route.page) >= 0) return;
    S.polling = true;
    try {
      if (officeRoute) {
        // 办公室默认首页：拉 /api/office + /api/me；有变化只局部更新工位/计数/统计，弹窗内只更新数据字段
        await refreshOfficeData({ fromPoll: true });
        return;
      }
      var before = routeSig(route);
      await loadRoute(route);
      var after = routeSig(route);
      if (after !== before) {
        if (rfInteracting() || rfModalOpen()) { S.rfDirty = true; renderChrome(); }
        else render();
      } else {
        renderChrome();
      }
    } catch (e) {
      if (e && e.status === 401) { try { await reLogin(); await loadRoute(route); render(); } catch (e2) { /* silent */ } }
    } finally { S.polling = false; }
  }
  setInterval(softRefresh, 5000);
  reqResetAutoTimer();
  // 页面不可见暂停轮询（softRefresh 内 document.hidden 判断）；回到前台立即刷新一次
  document.addEventListener('visibilitychange', function () {
    if (!document.hidden && S.ready) {
      softRefresh();
      var vr = parseHash();
      if (vr.page === 'boss-requirements' && !guardRoute(vr)) {
        reqAutoRefresh();
        reqResetAutoTimer();
      }
    }
  });
  setInterval(function () { var c = document.getElementById('clock'); if (c) c.textContent = fmtClock(); }, 20000);

  // ---------- 启动 ----------
  async function boot() {

    if (window.__plain) return;
    try { if ('scrollRestoration' in history) history.scrollRestoration = 'manual'; } catch (eS) { /* noop */ }
    try {
      // 读取本机能力标志：staff_mode（仅本机运维模式为 true）
      try { var h = await api('/api/health', { noAuth: true }); S.staffMode = !!(h && h.staff_mode); } catch (e0) { S.staffMode = false; }
      var role = sessionStorage.getItem('opc3_role') || '';
      var wantRole = (S.staffMode && role && role !== 'boss') ? role : 'boss';
      // 正式版固定老板本机视角（忽略外部身份参数）；仅 staff_mode 下保留上次运维身份
      if (role === wantRole && S.token) {
        S.role = wantRole;
        try { applyMe(await api('/api/me')); } catch (e) { await loginAs(wantRole, true); }
      } else {
        await loginAs(wantRole, true);
      }
      await loadConfig();
      S.ready = true;
      if (!location.hash || location.hash === '#/' || location.hash === '#') {
        location.hash = defaultHash();
      } else {
        S.scrollTopPending = true;
        await renderRoute();
      }
      try { window.scrollTo(0, 0); } catch (eS2) { /* noop */ }
    } catch (e) {
      S.error = e.message || '暂时连不上本机服务，请确认平台已启动后重试';
      document.getElementById('app').innerHTML = viewHTML();
    }
  }


  // ================= H1：2D 办公室预留工位 =================
  function officeSlotsInfo(o) {
    o = o || {};
    var slots = Array.isArray(o.slots) ? o.slots : null;
    var map = {}; var reservedCount = 0;
    if (slots) {
      slots.forEach(function (sl) {
        if (!sl) return;
        if (sl.kind === 'reserved') {
          var key = sl.dept || sl.dept_code || '';
          if (!map[key]) map[key] = [];
          map[key].push(sl); reservedCount++;
        }
      });
      Object.keys(map).forEach(function (k) { map[k].sort(function (a, b) { return (a.seq || 0) - (b.seq || 0); }); });
    }
    if (typeof o.reserved_count === 'number') reservedCount = o.reserved_count;
    return { hasSlots: !!slots, reservedByDept: map, reservedCount: reservedCount, seat_counts: o.seat_counts || {} };
  }
  function reservedSeatHTML(slot) {
    var dept = slot.dept || '';
    return '<button type="button" class="seat seat-reserved" data-act="reserved-open" data-slot="' + esc(slot.slot_id) + '" data-dept="' + esc(dept) + '" aria-label="' + esc('预留工位，' + dept + '，槽位 ' + slot.slot_id + '，待入职，点开详情') + '">' +
      '<span class="seat-bubble-placeholder" aria-hidden="true"></span>' +
      '<span class="seat-reserved-tag">待入职</span>' +
      '<span class="seat-desk seat-desk-reserved" aria-hidden="true"></span>' +
      '<span class="seat-plate"><b><span class="lbl-full">预留工位</span><span class="lbl-short">预留</span></b><em>' + esc(slot.slot_id) + '</em></span>' +
    '</button>';
  }
  function reservedSummaryRow(n) {
    if (!n) return '';
    return '<div class="office-reserved-row" aria-label="本部门预留 ' + n + ' 个工位"><span class="reserved-mini-box" aria-hidden="true"></span><span>本部门预留 ' + n + ' 个工位</span></div>';
  }
  function openReservedModal(slotId, dept) {
    openModal(modalHead('预留工位 · ' + dept) +
      '<div class="modal-body"><div class="reserved-modal">' +
        '<div class="row" style="gap:8px;flex-wrap:wrap;align-items:center"><span class="me-meta">槽位编号</span><span class="tag brand">' + esc(slotId) + '</span><span class="tag reserved">预留中 · 待入职</span></div>' +
        '<p class="reserved-desc">这个工位留给后续入职的新同事。治理员在『人员与工位』新增员工时，会自动分配到本部门第一个预留工位。</p>' +
      '</div></div>' +
      '<div class="modal-foot"><button type="button" class="btn" data-act="modal-close">关闭</button></div>');
  }


  // ================= 正式版：本机运维入口（#/ops，仅 staff_mode） =================
  function renderOps() {
    if (!S.staffMode) {
      return '<div class="page-head"><div><h1 class="page-title">本机运维入口</h1><p class="page-sub">当前未开启。</p></div></div>' +
        '<section class="card"><div class="empty"><span class="empty-mark">' + icon('lock') + '</span><div class="empty-title">本机运维入口未开启</div><p class="empty-text">仅当平台以本机运维模式启动时可用。请回到' + esc(bossLabel()) + '视角。</p><a class="btn btn-primary" href="#/boss">回到' + esc(bossLabel()) + '视角</a></div></section>';
    }
    var desks = (S.data.opsOffice && S.data.opsOffice.desks) || [];
    var ppl = [];
    desks.forEach(function (d) { (d.items || []).forEach(function (it) { if (it && it.user && !it.user.is_boss) ppl.push(it.user); }); });
    var rows = ppl.map(function (u) {
      return '<button type="button" class="ops-person" data-act="ops-login" data-uid="' + esc(u.id) + '">' + avatar(u, 'md') +
        '<span class="ops-person-main"><span class="ops-person-name">' + esc(u.name) + ' <em>' + esc(u.alias || '') + '</em></span><span class="ops-person-role">' + esc(u.role || '') + ' · ' + esc(u.dept || '') + '</span></span>' + icon('chevRight', 'ico-sm') + '</button>';
    }).join('');
    var gov = ppl.filter(function (u) { return /治理|董事会秘书/.test(u.role || ''); })[0];
    return '<div class="page-head"><div><h1 class="page-title">本机运维入口</h1></div>' +
      '<div class="page-actions"><a class="btn btn-ghost" href="#/boss">' + icon('arrowLeft') + '回到' + esc(bossLabel()) + '视角</a></div></div>' +
      '<section class="card" style="margin-bottom:14px"><div class="card-head"><h2 class="card-title">伙伴员工端 <span class="count-pill">' + ppl.length + '</span></h2><span class="card-note">点击进入对应伙伴的「我的工位」</span></div>' +
      (rows ? '<div class="ops-grid">' + rows + '</div>' : '<div class="empty-mini">暂无伙伴数据</div>') + '</section>' +
      (gov ? '<section class="card"><div class="card-head"><h2 class="card-title">治理员治理</h2><span class="card-note">群聊治理视角</span></div>' +
      '<div class="row" style="align-items:center;gap:10px;flex-wrap:wrap"><span class="ops-person-role" style="flex:1;min-width:160px">进入治理员视角，查看群聊治理页。</span>' +
      '<button type="button" class="btn btn-primary" data-act="ops-login" data-uid="' + esc(gov.id) + '" data-target="#/emp/gov">' + icon('shield', 'ico-sm') + '进入治理员治理</button></div></section>' : '');
  }
  async function opsLogin(uid, target) {
    if (!S.staffMode) { notify('本机运维入口未开启'); return; }
    try {
      await loginAs(uid, true);
      var dest = target || (uid === 'boss' ? '#/boss' : '#/emp');
      if (location.hash !== dest) { location.hash = dest; } else { await renderRoute(); }
    } catch (e) { notify(e.message || '进入失败'); }
  }
  // ---- 页签 / 日期小工具 ----
  function tabsHTML(items, label) {
    return '<div class="tabs" role="tablist" aria-label="' + esc(label || '页面页签') + '">' + items.map(function (it) {
      var badge = it.badge ? ' <span class="unread-badge">' + (it.badge > 99 ? '99+' : it.badge) + '</span>' : '';
      return '<a class="tab' + (it.active ? ' active' : '') + '" role="tab" aria-selected="' + (it.active ? 'true' : 'false') + '" href="' + it.href + '"' + (it.active ? ' aria-current="page"' : '') + '>' + esc(it.label) + badge + '</a>';
    }).join('') + '</div>';
  }
  function inboxTabsHTML(active) {
    return tabsHTML([
      { label: '与我的私聊', href: '#/boss/inbox', active: active === 'pm', badge: S.nav.pm_unread || 0 },
      { label: '员工间私聊', href: '#/boss/inbox/peer', active: active === 'peer' },
      { label: '群汇报', href: '#/boss/inbox/reports', active: active === 'reports', badge: S.nav.reports_unread || 0 }
    ], '收件箱分类');
  }
  function govTabsHTML(active) {
    return tabsHTML([
      { label: '群聊治理', href: '#/emp/gov', active: active === 'groups' },
      { label: '人员与工位', href: '#/emp/gov/roster', active: active === 'roster' },
      { label: '私聊记录', href: '#/emp/gov/dm', active: active === 'dm' }
    ], '治理页签');
  }
  function reportTabsHTML(base, active, team) {
    return tabsHTML([
      { label: '周报', href: base + (team ? '/weekly' : ''), active: active === 'weekly' },
      { label: 'OKR', href: base + '/okr', active: active === 'okr' },
      { label: '绩效', href: base + '/perf', active: active === 'perf' }
    ], team ? '团队页签' : '周报 OKR 绩效');
  }
  function pad2(n) { return String(n).padStart(2, '0'); }
  function dateStr(d) { return d.getFullYear() + '-' + pad2(d.getMonth() + 1) + '-' + pad2(d.getDate()); }
  function weekStartOf(d) { var x = new Date(d.getFullYear(), d.getMonth(), d.getDate()); var wd = x.getDay(); x.setDate(x.getDate() + (wd === 0 ? -6 : 1 - wd)); return dateStr(x); }
  function weekEndOf(start) { var p = String(start).split('-'); var d = new Date(Number(p[0]), Number(p[1]) - 1, Number(p[2])); d.setDate(d.getDate() + 6); return dateStr(d); }
  function shiftWeek(start, delta) { var p = String(start).split('-'); var d = new Date(Number(p[0]), Number(p[1]) - 1, Number(p[2])); d.setDate(d.getDate() + 7 * delta); return dateStr(d); }
  function currentMonthStr() { var d = new Date(); return d.getFullYear() + '-' + pad2(d.getMonth() + 1); }
  function shiftMonth(m, delta) { var p = String(m).split('-'); var d = new Date(Number(p[0]), Number(p[1]) - 1 + delta, 1); return d.getFullYear() + '-' + pad2(d.getMonth() + 1); }

  // ---- H2 治理员：人员与工位 ----
  function renderGovRoster() {
    var d = S.data.rosterSummary || {};
    var depts = d.depts || []; var active = d.active || []; var offb = d.offboarded || [];
    var events = S.data.rosterEvents || [];
    var head = '<div class="page-head"><div><h1 class="page-title">治理 <span class="tag brand">治理员</span></h1>' +
      '<p class="page-sub">这里只读查看名册、部门容量与工位、变动记录。</p></div>' +
      '<div class="page-actions"><a class="btn btn-ghost" href="#/emp">' + icon('arrowLeft') + '回到我的工位</a></div></div>' + govTabsHTML('roster');
    var hrNotice = '<div class="notice-bar gov-hr-notice" role="note">' + icon('shield') +
      '<div class="gov-hr-notice-body"><div class="gov-hr-notice-main">人事变动请到' + esc(bossLabel()) + '端「人事」页面办理</div>' +
      '<div class="gov-hr-notice-sub">此处为只读查看：在岗名册 / 部门容量与工位 / 变动记录。办理离职、新增员工、增加预留工位请到' + esc(bossLabel()) + '端「人事」。</div></div></div>';

    var capCards = depts.map(function (dp) {
      var chips = (dp.reserved_slots || []).map(function (rs) {
        if (rs.state === 'occupied') {
          var occ = null; active.forEach(function (a) { if ((a.slot_id && a.slot_id === rs.slot_id) || a.id === rs.user_id) occ = a; });
          return '<span class="chip-xs">' + esc(rs.origin_slot_id || rs.slot_id) + ' → ' + esc(occ ? occ.name : '已占用') + '</span>';
        }
        return '<span class="chip-xs brand">' + esc(rs.slot_id) + ' 可用</span>';
      }).join('');
      var isZJ = dp.dept_code === 'ZJ' || dp.includes_boss;
      return '<div class="card dept-cap">' +
        '<div class="dept-cap-name">' + esc(dp.dept) + '</div>' +
        '<div class="dept-cap-stats"><span>在岗 <b>' + dp.active + '</b>' + (isZJ ? ' <small>（含' + esc(bossLabel()) + '主位）</small>' : '') + '</span><span>预留 <b>' + dp.reserved + '</b></span><span>容量 <b>' + dp.capacity + '</b></span></div>' +
        '<div class="dept-cap-chips">' + (chips || '<span class="card-note">暂无预留位</span>') + '</div>' +
      '</div>';
    }).join('');

    var view = S.rosterView === 'offboarded' ? 'offboarded' : 'active';
    var rows;
    if (view === 'active') {
      var bossRow = '<tr class="roster-boss-row"><td data-l="成员"><div class="roster-member">' + avatar(BOSS_USER, 'sm') + '<div><div class="rm-name">' + esc(bossLabel()) + '</div><div class="rm-sub">主位</div></div></div></td><td data-l="岗位">老板</td><td data-l="部门">' + esc(OFFICE_BOSS_DEPT) + '</td><td data-l="工位编号"><span class="tabular">OPC-BOSS</span></td><td data-l="状态"><span class="chip-xs">主位</span></td><td data-l="入职日期">—</td></tr>';
      var body = active.map(function (u) {
        return '<tr>' +
          '<td data-l="成员"><div class="roster-member">' + avatar(u, 'sm') + '<div><div class="rm-name">' + esc(u.name) + '</div><div class="rm-sub">' + esc(u.alias || u.id) + '</div></div></div></td>' +
          '<td data-l="岗位">' + esc(u.role) + '</td><td data-l="部门">' + esc(u.dept) + '</td>' +
          '<td data-l="工位编号"><span class="tabular">' + esc(u.slot_id || ('OPC-' + String(u.id).toUpperCase())) + '</span></td>' +
          '<td data-l="状态"><span class="chip-xs">在岗</span></td><td data-l="入职日期">' + esc(u.hired_at || '—') + '</td></tr>';
'</td></tr>';
      }).join('');
      rows = '<div class="roster-table-wrap"><table class="roster-table"><thead><tr><th>成员</th><th>岗位</th><th>部门</th><th>工位编号</th><th>状态</th><th>入职日期</th></tr></thead><tbody>' + bossRow + body + '</tbody></table></div>';
    } else {
      rows = offb.length ? '<div class="roster-off-list">' + offb.map(function (u) {
        return '<div class="roster-off-card">' + avatar(u, 'sm') + '<div class="rm-info"><div class="rm-name">' + esc(u.name) + ' <span class="tag gray">已离职</span></div>' +
          '<div class="rm-sub">' + esc(u.role) + ' · ' + esc(u.dept) + ' · 离职日期 ' + esc(String(u.offboarded_at || '').slice(0, 10) || '—') + ' · 原工位 ' + esc(u.slot_id || '—') + '</div></div></div>';
      }).join('') + '</div>' : '<div class="empty"><span class="empty-mark">' + icon('users') + '</span><div class="empty-title">暂无已离职员工</div></div>';
    }

    var rosterCard = '<section class="card" style="margin-top:14px">' +
      '<div class="card-head"><h2 class="card-title">在岗名册（' + active.length + ' 位伙伴 + ' + esc(bossLabel()) + '）</h2>' +
      '<div class="row" style="gap:8px;flex-wrap:wrap;align-items:center"><div class="seg">' +
        '<button type="button" class="seg-btn' + (view === 'active' ? ' active' : '') + '" data-act="roster-filter" data-v="active">在岗</button>' +
        '<button type="button" class="seg-btn' + (view === 'offboarded' ? ' active' : '') + '" data-act="roster-filter" data-v="offboarded">已离职</button></div>' +
      '</div></div>' + rows + '</section>';

    var evMap = { 'roster.hire': ['入职', 'brand'], 'roster.offboard': ['离职', 'gray'], 'roster.slot_add': ['增加预留工位', ''] };
    var evRows = events.map(function (ev) {
      var m = evMap[ev.action] || [ev.action, ''];
      var ok = !(ev.result === 'fail' || ev.result === 'failed' || ev.result === 'error' || ev.result === false || ev.result === 0 || ev.result === '0');
      return '<tr><td data-l="时间">' + esc(fmtFull(ev.at)) + '</td><td data-l="操作人">' + esc(ev.actor_name || ev.actor_id || '—') + '</td>' +
        '<td data-l="动作"><span class="chip-xs ' + m[1] + '">' + esc(m[0]) + '</span></td><td data-l="对象">' + esc(ev.target_name || ev.target_id || '—') + '</td>' +
        '<td data-l="部门">' + esc(ev.dept || '—') + '</td><td data-l="工位">' + esc(ev.slot_id || '—') + '</td>' +
        '<td data-l="结果"><span class="chip-xs ' + (ok ? 'ok' : 'accent') + '">' + (ok ? '成功' : '失败') + '</span></td></tr>';
    }).join('');
    var evCard = '<section class="card" style="margin-top:14px"><div class="card-head"><h2 class="card-title">人员与工位变动记录</h2><span class="card-note">仅展示元数据，按时间倒序</span></div>' +
      (events.length ? '<div class="roster-table-wrap"><table class="roster-table roster-events"><thead><tr><th>时间</th><th>操作人</th><th>动作</th><th>对象</th><th>部门</th><th>工位</th><th>结果</th></tr></thead><tbody>' + evRows + '</tbody></table></div>'
        : '<div class="empty-mini">暂无变动记录</div>') + '</section>';

    return head + hrNotice + '<section class="card roster-caps-card"><div class="card-head"><h2 class="card-title">部门容量</h2><span class="card-note">共 ' + (d.totals ? d.totals.slots_total : '—') + ' 个槽位 · 在岗 ' + (d.totals ? d.totals.active_total : '—') + '（含' + esc(bossLabel()) + '主位）· 预留 ' + (d.totals ? d.totals.reserved : '—') + '</span></div>' +
      '<div class="dept-cap-grid">' + capCards + '</div></section>' + rosterCard + evCard;
  }
  // ---- I1 私聊（员工）+ ' + esc(bossLabel()) + '员工间私聊 + 治理员私聊记录 ----
  function dmConvPeer(conv) {
    if (!conv) return null; var ps = conv.participants || [];
    if (conv.type === 'boss') return BOSS_USER;
    for (var i = 0; i < ps.length; i++) { if (ps[i].id !== S.role && ps[i].id !== 'boss') return ps[i]; }
    return ps[0] || null;
  }
  function dmConvOtherId(conv) { var p = dmConvPeer(conv); return p ? p.id : ''; }
  function dmMsgListHTML(messages, participants, viewerRole, readonly, ctype) {
    var byId = {}; (participants || []).forEach(function (p) { byId[p.id] = p; });
    byId['boss'] = byId['boss'] || BOSS_USER; if (S.me) byId[S.me.id] = byId[S.me.id] || S.me;
    var out = ''; var lastDay = null;
    (messages || []).forEach(function (m) {
      var at = m.at || m.created_at || '';
      var d = parseIso(at); var dayKey = d ? d.toDateString() : '';
      if (dayKey && dayKey !== lastDay) { out += '<div class="day-sep">' + esc(fmtDayLabel(at)) + '</div>'; lastDay = dayKey; }
      var from = m.from || m.from_id || (m.from_boss ? 'boss' : '');
      var mine = viewerRole === 'emp' && from === S.role;
      var sender = byId[from] || { id: from, name: userName(from), color: '#7d8f86' };
      var rf = '';
      if (ctype === 'boss' && mine && typeof m.read_by_boss !== 'undefined') {
        var rd = !!m.read_by_boss;
        rf = '<div class="msg-foot"><span class="read-flag' + (rd ? ' read' : '') + '">' + esc(rd ? ('已读 · ' + (d ? fmtHM(d) : '')) : '已送达 · 对方未读') + '</span></div>';
      }
      out += '<div class="msg ' + (mine ? 'mine' : 'them') + '">' + avatar(sender, 'sm') +
        '<div class="msg-col"><div class="msg-meta"><span class="msg-name">' + esc(sender.name || '') + '</span><span>' + esc(d ? fmtHM(d) : '') + '</span></div>' +
        '<div class="bubble">' + esc(m.text != null ? m.text : (m.content || '')) + '</div>' + rf + '</div></div>';
    });
    return out;
  }
  function renderEmpPM() {
    var convs = S.data.dmConvs || [];
    var curId = S.data.dmConv;
    var showThread = !!(S.route.conv && curId);
    var head = '<div class="page-head"><div><h1 class="page-title">私聊' + esc(bossLabel()) + '</h1></div></div>';
    var lanes = convs.map(function (c) {
      var peer = dmConvPeer(c); var isBoss = c.type === 'boss';
      var nm = isBoss ? '' + esc(bossLabel()) + '' : ((peer && peer.name) || '');
      var role = isBoss ? '老板' : ((peer && peer.role) || '');
      var av = isBoss ? avatar(BOSS_USER, 'lg') : avatar(peer || { id: '', name: nm }, 'lg');
      var off = peer && peer.state === 'offboarded';
      return '<a class="lane' + (curId === c.conv_id ? ' active' : '') + (c.unread ? ' unread' : '') + '" href="#/emp/pm/' + encodeURIComponent(c.conv_id) + '"' + (curId === c.conv_id ? ' aria-current="true"' : '') + '>' + av +
        '<div class="lane-main"><div class="lane-name">' + esc(nm) + (off ? ' <span class="chip-xs gray">已离职</span>' : '') + ' <span class="lane-role">' + esc(role) + '</span></div>' +
        '<div class="lane-preview">' + (c.last_text ? esc(c.last_text) : '<span class="lane-empty-txt">暂无消息</span>') + '</div></div>' +
        '<div class="lane-side">' + (c.unread ? '<span class="unread-badge">' + c.unread + '</span>' : '') + '<span class="lane-time">' + (c.last_at ? esc(fmtListTime(c.last_at)) : '') + '</span></div></a>';
    }).join('');
    var side = '<aside class="chat-side"><div class="side-head"><div class="side-title">私聊 <span class="card-note">' + convs.length + ' 位可聊（含' + esc(bossLabel()) + '）</span></div></div>' +
      '<div class="side-list">' + (convs.length ? lanes : '<div class="empty-mini">暂无可聊对象</div>') + '</div></aside>';
    var curConv = null; convs.forEach(function (c) { if (c.conv_id === curId) curConv = c; });
    var thread;
    if (S.data.dmError) {
      thread = '<section class="thread"><div class="empty" style="flex:1"><span class="empty-mark">' + icon('lock') + '</span><div class="empty-title">' + esc(S.data.dmError) + '</div><a class="btn btn-soft btn-sm" href="#/emp/pm">返回私聊列表</a></div></section>';
    } else if (curConv && S.data.dmThread) {
      var peer = dmConvPeer(curConv); var isBossC = curConv.type === 'boss'; var offd = peer && peer.state === 'offboarded';
      var pname = isBossC ? '' + esc(bossLabel()) + '' : ((peer && peer.name) || '');
      var msgs = S.data.dmThread.messages || []; var th = S.data.dmThread;
      var draftKey = 'dm:' + curConv.conv_id;
      var headHTML = '<div class="thread-head"><a class="back-btn" href="#/emp/pm" aria-label="返回私聊列表">' + icon('arrowLeft') + '</a>' +
        '<div class="thread-head-main">' + (isBossC ? avatar(BOSS_USER, 'lg') : avatar(peer || { id: '', name: pname }, 'lg')) +
          '<div class="thread-titles"><div class="thread-title">' + esc(pname) + (offd ? ' <span class="chip-xs gray">已离职</span>' : '') + '</div>' +
          '<div class="thread-sub">' + esc(isBossC ? '老板 · ' + esc(bossLabel()) + '' : (((peer && peer.role) || '') + ' · ' + ((peer && peer.dept) || ''))) + '</div></div></div>' +
        '<span class="privacy-pill">' + icon('lock') + '查看留痕</span></div>';
      var notice = '<div class="notice-bar">' + icon('lock') + '<span>私聊记录对参与双方、' + esc(bossLabel()) + '和治理员可见；查看留痕</span></div>';
      var body = '<div class="thread-body" data-scroll-key="thread">' + (msgs.length ? dmMsgListHTML(msgs, th.participants || curConv.participants, 'emp', false, curConv.type) : '<div class="empty-mini" style="margin:auto">' + icon('chat') + '<span>还没有和 ' + esc(pname) + ' 的私聊，发一条消息开始吧。</span></div>') + '</div>';
      var composer;
      if (offd || th.readonly) {
        composer = '<div class="composer"><div class="composer-hint"><span>' + esc(pname) + ' 已离职，历史会话只读保留</span></div></div>';
      } else {
        composer = '<div class="composer"><div class="composer-box"><textarea data-draft="' + esc(draftKey) + '" data-focus-key="ta:' + esc(draftKey) + '" data-enter-send rows="1" maxlength="1000" placeholder="给 ' + esc(pname) + ' 发消息…" aria-label="输入私聊内容">' + esc(S.drafts[draftKey] || '') + '</textarea>' +
          '<button class="send-btn" data-act="dm-send" data-conv="' + esc(curConv.conv_id) + '" data-to="' + esc(dmConvOtherId(curConv)) + '" data-draft="' + esc(draftKey) + '" aria-label="发送" title="发送">' + icon('send') + '</button></div>' +
          '<div class="composer-hint"><span>Enter 发送，Shift + Enter 换行</span><span>私聊记录对参与双方、' + esc(bossLabel()) + '和治理员可见；查看留痕</span></div></div>';
      }
      thread = '<section class="thread">' + headHTML + notice + body + composer + '</section>';
    } else {
      thread = '<section class="thread"><div class="empty" style="flex:1"><span class="empty-mark">' + icon('chat') + '</span><div class="empty-title">选一位伙伴开始私聊</div><p class="empty-text">左侧置顶' + esc(bossLabel()) + '，其余是在岗同事；未读的会话排在前面。</p></div></section>';
    }
    return head + '<div class="chat-shell' + (showThread ? ' show-thread' : '') + '">' + side + thread + '</div>';
  }
  async function sendDm(convId, toId, draftKey) {
    var text = String(S.drafts[draftKey] || '').trim();
    if (!text) { notify('先写点内容再发送'); return; }
    try {
      try {
        await api('/api/dm/messages', { method: 'POST', body: { to: toId, text: text } });
      } catch (e0) {
        if (toId === 'boss') { await api('/api/pm/' + encodeURIComponent(S.role), { method: 'POST', body: { content: text } }); }
        else throw e0;
      }
      delete S.drafts[draftKey]; S.pendingScroll = 'thread';
      await reloadCurrent();
    } catch (e) { notify(e.message || '发送失败，请重试'); }
  }
  function renderBossPeer() {
    var convs = S.data.peerConvs || [];
    var curId = S.data.peerConv;
    var showThread = !!(curId && S.route.conv);
    var head = '<div class="page-head"><div><h1 class="page-title">收件箱</h1><p class="page-sub">员工之间的私聊记录，只读查看（不计入未读角标）。</p></div></div>' + inboxTabsHTML('peer');
    if (!convs.length && !S.data.peerError) {
      return head + '<section class="card peer-empty-card"><div class="empty"><span class="empty-mark">' + icon('chat') + '</span><div class="empty-title">员工之间还没有私聊记录</div><p class="empty-text">员工之间发起私聊后，会在这里只读展示；查看留痕。</p></div></section>';
    }
    var sideList = convs.map(function (c) {
      var ps = c.participants || []; var a = ps[0] || {}; var b = ps[1] || {};
      var off = ps.some(function (p) { return p.state === 'offboarded'; });
      return '<a class="lane lane-peer' + (curId === c.conv_id ? ' active' : '') + '" href="#/boss/inbox/peer/' + encodeURIComponent(c.conv_id) + '"' + (curId === c.conv_id ? ' aria-current="true"' : '') + '>' +
        '<span class="pair-av">' + avatar(a, 'sm') + avatar(b, 'sm') + '</span>' +
        '<div class="lane-main"><div class="lane-name">' + esc((a.name || '') + ' ↔ ' + (b.name || '')) + (off ? ' <span class="chip-xs gray">已离职</span>' : '') + '</div><div class="lane-preview">' + esc(c.last_text || '') + '</div></div>' +
        '<div class="lane-side"><span class="lane-time">' + (c.last_at ? esc(fmtListTime(c.last_at)) : '') + '</span><span class="chip-xs">' + (c.message_count || 0) + ' 条</span></div></a>';
    }).join('');
    var side = '<aside class="chat-side"><div class="side-head"><div class="side-title">员工间私聊 <span class="count-pill">' + convs.length + '</span></div></div>' +
      '<div class="side-list">' + (convs.length ? sideList : '<div class="empty-mini">员工之间还没有私聊记录。</div>') + '</div></aside>';
    var thread; var cur = null; convs.forEach(function (c) { if (c.conv_id === curId) cur = c; });
    if (S.data.peerError) {
      thread = '<section class="thread"><div class="empty" style="flex:1"><span class="empty-mark">' + icon('lock') + '</span><div class="empty-title">' + esc(S.data.peerError) + '</div></section>';
    } else if (cur && S.data.peerThread) {
      var th = S.data.peerThread; var ps = th.participants || cur.participants || []; var a = ps[0] || {}; var b = ps[1] || {};
      var offNames = ps.filter(function (p) { return p.state === 'offboarded'; }).map(function (p) { return p.name; });
      thread = '<section class="thread"><div class="thread-head"><a class="back-btn" href="#/boss/inbox/peer" aria-label="返回员工间私聊列表">' + icon('arrowLeft') + '</a>' +
        '<div class="thread-head-main"><span class="pair-av">' + avatar(a, 'md') + avatar(b, 'md') + '</span><div class="thread-titles"><div class="thread-title">' + esc((a.name || '') + ' ↔ ' + (b.name || '')) + ' <span class="tag line">只读</span></div>' +
        '<div class="thread-sub">' + esc(((a.role || '') + ' · ' + (a.dept || '') + '　' + (b.role || '') + ' · ' + (b.dept || ''))) + '</div></div></div></div>' +
        '<div class="notice-bar">' + icon('lock') + '<span>员工之间的私聊记录，只读查看' + (offNames.length ? '；' + esc(offNames.join('、')) + ' 已离职，历史会话只读保留' : '') + '</span></div>' +
        '<div class="thread-body" data-scroll-key="thread" aria-label="只读消息记录">' + ((th.messages || []).length ? dmMsgListHTML(th.messages, ps, 'boss', true) : '<div class="empty-mini" style="margin:auto">员工之间还没有私聊记录。</div>') + '</div></section>';
    } else {
      thread = '<section class="thread"><div class="empty" style="flex:1"><span class="empty-mark">' + icon('chat') + '</span><div class="empty-title">选择左侧会话查看</div><p class="empty-text">员工之间的私聊记录只读查看；查看留痕。</p></div></section>';
    }
    return head + '<div class="chat-shell' + (showThread ? ' show-thread' : '') + '">' + side + thread + '</div>';
  }
  function renderGovDm() {
    var g = S.data.govDm || {}; var convs = g.conversations || [];
    var usersMap = {}; convs.forEach(function (c) { (c.participants || []).forEach(function (p) { usersMap[p.id] = p; }); });
    var ppl = S.people || [];
    var seen = {}; var optUsers = [];
    ppl.forEach(function (p) { if (!p.is_boss && !seen[p.id]) { seen[p.id] = 1; optUsers.push(p); } });
    Object.keys(usersMap).forEach(function (id) { if (id !== 'boss' && !seen[id]) { seen[id] = 1; optUsers.push(usersMap[id]); } });
    var selOpts = '<option value="">全部</option>' + optUsers.map(function (p) { return '<option value="' + esc(p.id) + '"' + (S.govDmUser === p.id ? ' selected' : '') + '>' + esc(p.name + (p.state === 'offboarded' ? '（已离职）' : '')) + '</option>'; }).join('');
    var rows = convs.map(function (c) {
      var ps = c.participants || []; var isBoss = c.type === 'boss';
      var a = ps[0] || {}; var b = ps[1] || {};
      var other = ps.filter(function (p) { return p.id !== 'boss'; })[0] || {};
      var title = isBoss ? ('' + esc(bossLabel()) + '与 ' + (other.name || '') + ' 的私聊') : ((a.name || '') + ' ↔ ' + (b.name || ''));
      var avs = ps.slice(0, 2).map(function (p) { return avatar(p, 'sm'); }).join('');
      return '<div class="gov-dm-row"><span class="pair-av">' + avs + '</span>' +
        '<div class="lane-main"><div class="lane-name"><span class="chip-xs ' + (isBoss ? '' : 'brand') + '">' + (isBoss ? '与' + esc(bossLabel()) + '' : '员工间') + '</span> ' + esc(title) + (ps.some(function (p) { return p.state === 'offboarded'; }) ? ' <span class="chip-xs gray">已离职</span>' : '') + '</div>' +
        '<div class="lane-preview">' + esc(c.last_text || '') + ' <span class="card-note">· ' + (c.message_count || 0) + ' 条</span></div></div>' +
        '<div class="lane-side"><span class="lane-time">' + (c.last_at ? esc(fmtListTime(c.last_at)) : '') + '</span><button type="button" class="btn btn-soft btn-sm" data-act="gov-dm-view" data-conv="' + esc(c.conv_id) + '" data-title="' + esc(title) + '">查看</button></div></div>';
    }).join('');
    var head = '<div class="page-head"><div><h1 class="page-title">治理 <span class="tag brand">治理员</span></h1>' +
      '<p class="page-sub">这里可只读查看平台内全部私聊记录（与' + esc(bossLabel()) + '的私聊、员工间私聊），用于管理与违规处理；每次查看写入治理审计。</p></div>' +
      '<div class="page-actions"><a class="btn btn-ghost" href="#/emp">' + icon('arrowLeft') + '回到我的工位</a></div></div>' + govTabsHTML('dm');
    var tools = '<div class="row gov-dm-tools"><label class="me-meta" for="govDmFilter">参与人</label><select class="select" id="govDmFilter">' + selOpts + '</select><span class="card-note">共 ' + convs.length + ' 段会话</span></div>';
    return head + '<section class="card"><div class="card-head"><h2 class="card-title">私聊记录 <span class="count-pill">' + convs.length + '</span></h2>' + tools + '</div>' +
      (convs.length ? '<div class="gov-dm-list">' + rows + '</div>' : '<div class="empty"><span class="empty-mark">' + icon('chat') + '</span><div class="empty-title">暂无符合条件私聊记录</div></div>') + '</section>';
  }
  async function openGovDmView(convId, title) {
    try {
      var d = await api('/api/governance/dm/' + encodeURIComponent(convId) + '/messages');
      var ps = d.participants || [];
      var isBoss = d.type === 'boss';
      var other = ps.filter(function (p) { return p.id !== 'boss'; })[0] || ps[0] || {};
      var ttl = isBoss ? ('' + esc(bossLabel()) + '与 ' + (other.name || '') + ' 的私聊') : ((ps[0] && ps[0].name || '') + ' ↔ ' + (ps[1] && ps[1].name || ''));
      var msgs = d.messages || [];
      var lastAt = msgs.length ? (msgs[msgs.length - 1].at || msgs[msgs.length - 1].created_at || '') : '';
      openModal(modalHead(ttl, '共 ' + msgs.length + ' 条 · 最近 ' + esc(fmtListTime(lastAt)) + ' · 只读') +
        '<div class="modal-body" style="padding-top:0"><div class="notice-bar warn" style="border-radius:10px;border:1px solid var(--line)">' + icon('lock') + '<span>本次查看将记入治理审计</span></div>' +
        '<div class="gov-dm-msgs" aria-label="只读消息记录">' + (msgs.length ? dmMsgListHTML(msgs, ps, 'gov', true) : '<div class="empty-mini">暂无消息</div>') + '</div></div>' +
        '<div class="modal-foot"><button type="button" class="btn" data-act="modal-close">关闭</button></div>', true);
    } catch (e) {
      openModal(modalHead((title || '私聊记录') + '（只读）') + '<div class="modal-body"><div class="form-error show" role="alert">' + esc(e.message || '加载失败，请重试') + '</div></div><div class="modal-foot"><button type="button" class="btn" data-act="modal-close">关闭</button></div>', true);
    }
  }

  // ---- I3 周报 / I4 OKR / I5 绩效：员工与团队 ----
  function renderEmpReport() {
    var tab = S.route.tab || 'weekly';
    var head = '<div class="page-head"><div><h1 class="page-title">周报·OKR·绩效</h1><p class="page-sub">在平台内填写周报、制定 OKR；绩效月评由评价人确认发布后仅本人可见。</p></div></div>' + reportTabsHTML('#/emp/report', tab, false);
    if (tab === 'okr') return head + renderEmpOkrBody();
    if (tab === 'perf') return head + renderEmpPerfBody();
    return head + renderEmpWeeklyBody();
  }
  function renderEmpWeeklyBody() {
    var wm = S.data.wkMe || {};
    var d = S.wkDraft || { week_start: weekStartOf(new Date()), task: '', why: '', problem: '', result: '' };
    var ws = d.week_start || wm.week_start || weekStartOf(new Date());
    var we = wm.week_end || weekEndOf(ws);
    var submitted = wm.state === 'submitted';
    var curWeek = wm.current_week_start || weekStartOf(new Date());
    var isFuture = ws >= curWeek;
    var fields = [
      ['task', '①', '任务（本周做了什么）', '请填写 ① 任务'],
      ['why', '②', '为什么做', '请填写 ② 为什么做'],
      ['problem', '③', '解决什么问题', '请填写 ③ 解决什么问题'],
      ['result', '④', '结果或目标', '请填写 ④ 结果或目标']
    ];
    var toolbar = '<div class="row report-toolbar">' +
      '<button type="button" class="btn btn-sm btn-ghost" data-act="wk-prev">' + icon('arrowLeft', 'ico-sm') + '上一周</button>' +
      '<span class="wk-range tabular">' + esc(ws + ' ~ ' + we) + '</span>' +
      '<button type="button" class="btn btn-sm btn-ghost" data-act="wk-next"' + (isFuture ? ' disabled' : '') + '>下一周</button>' +
      (submitted ? '<span class="tag brand">已提交' + (wm.submitted_at ? ' · ' + esc(fmtListTime(wm.submitted_at)) : '') + '</span>' : '<span class="tag warn">草稿</span>') +
      '<span class="card-note" style="margin-left:auto">每周五 18:00 前提交</span></div>';
    var card;
    if (submitted) {
      card = '<section class="card wk-card"><div class="wk-readonly">' + fields.map(function (f) {
        return '<div class="wk-ro-item"><div class="wk-label">' + esc(f[1] + ' ' + f[2]) + '</div><div class="wk-text">' + esc(wm[f[0]] || '') + '</div></div>';
      }).join('') + '</div><p class="card-foot">本周周报已提交并锁定</p></section>';
    } else {
      card = '<section class="card wk-card"><div class="wk-form">' + fields.map(function (f) {
        var err = (S.wkErr && S.wkErr[f[0]]) || '';
        return '<div class="field"><label for="wk_' + f[0] + '"><span class="wk-num">' + esc(f[1]) + '</span> ' + esc(f[2]) + ' <span class="req">*</span></label>' +
          '<textarea id="wk_' + f[0] + '" class="textarea wk-input" rows="3" maxlength="500" data-wk-field="' + f[0] + '" data-focus-key="wk-' + f[0] + '" placeholder="请填写">' + esc(d[f[0]] || '') + '</textarea>' +
          '<div class="wk-foot-row"><span class="form-error wk-err' + (err ? ' show' : '') + '" id="wkErr-' + f[0] + '" role="alert">' + esc(err) + '</span><span class="char-count" id="wkCnt_' + f[0] + '">' + String(d[f[0]] || '').length + '/500</span></div></div>';
      }).join('') +
      '<div class="row wk-actions"><button type="button" class="btn" data-act="wk-save">保存草稿</button><button type="button" class="btn btn-primary" data-act="wk-submit">提交周报</button></div></div>' +
      '<p class="card-foot">提交后本周周报锁定，不能修改。草稿仅自己可见。</p></section>';
    }
    var hist = wm.history || [];
    var histCard = '<section class="card wk-hist"><div class="card-head"><h2 class="card-title">我的周报</h2></div>' +
      (hist.length ? hist.map(function (h) {
        return '<button type="button" class="wk-hist-row' + (h.week_start === ws ? ' active' : '') + '" data-act="wk-pick" data-week="' + esc(h.week_start) + '"><span class="tabular">' + esc(h.week_start + ' ~ ' + (h.week_end || weekEndOf(h.week_start))) + '</span>' +
          '<span class="tag ' + (h.state === 'submitted' ? 'brand' : 'warn') + '">' + (h.state === 'submitted' ? '已提交' : '草稿') + '</span>' +
          '<span class="card-note">' + (h.submitted_at ? esc(fmtListTime(h.submitted_at)) : '') + '</span>' + icon('chevRight', 'ico-sm') + '</button>';
      }).join('') : '<div class="empty-mini">还没有历史周报</div>') + '</section>';
    return toolbar + card + histCard;
  }
  function weekFieldName(k) { return ({ task: '① 任务', why: '② 为什么做', problem: '③ 解决什么问题', result: '④ 结果或目标' })[k]; }
  function validateWeekDraft() {
    var d = S.wkDraft || {}; var errs = {};
    ['task', 'why', 'problem', 'result'].forEach(function (k) { if (!String(d[k] || '').trim()) errs[k] = '请填写 ' + weekFieldName(k); });
    S.wkErr = errs;
    return Object.keys(errs).length ? errs : null;
  }
  async function saveWeeklyDraft() {
    var d = S.wkDraft || {}; var ws = d.week_start || S.wkStart || weekStartOf(new Date());
    if (validateWeekDraft()) { notify('请先填写完整四项内容'); render(); return; }
    try {
      await api('/api/weekly/draft', { method: 'PUT', body: { week_start: ws, task: String(d.task || '').trim(), why: String(d.why || '').trim(), problem: String(d.problem || '').trim(), result: String(d.result || '').trim() } });
      S.wkDirty = false; notify('草稿已保存'); await reloadCurrent();
    } catch (e) { notify(e.message || '保存失败'); }
  }
  function openWeeklySubmitConfirm() {
    if (validateWeekDraft()) { notify('四项都请填写完整'); render(); return; }
    openModal(modalHead('提交周报') +
      '<div class="modal-body"><p class="modal-text">提交后本周周报锁定，不能修改。确认提交？</p></div>' +
      '<div class="modal-foot"><button type="button" class="btn" data-act="modal-close">取消</button><button type="button" class="btn btn-primary" data-act="wk-submit-do">确认提交</button></div>');
  }
  async function submitWeeklyDo() {
    var d = S.wkDraft || {}; var ws = d.week_start || S.wkStart;
    try {
      await api('/api/weekly/draft', { method: 'PUT', body: { week_start: ws, task: String(d.task || '').trim(), why: String(d.why || '').trim(), problem: String(d.problem || '').trim(), result: String(d.result || '').trim() } });
      await api('/api/weekly/submit', { method: 'POST', body: { week_start: ws, confirm: true } });
      S.wkDirty = false; closeModal(); notify('周报已提交'); await reloadCurrent();
    } catch (e) { closeModal(); notify(e.message || '提交失败'); }
  }
  function teamSummaryText(sum) {
    if (sum && sum.text) return sum.text;
    var submitted = (sum && sum.submitted) || 0; var total = (sum && sum.total) || 0; var unsub = (sum && typeof sum.unsubmitted === 'number') ? sum.unsubmitted : Math.max(0, total - submitted);
    return '已提交 ' + submitted + ' / ' + total + ' · 未提交 ' + unsub;
  }
  function renderTeamWeekly() {
    var tw = S.data.teamWeekly || {}; var items = tw.items || [];
    var ws = tw.week_start || S.teamWeekStart || weekStartOf(new Date());
    var we = tw.week_end || weekEndOf(ws);
    var curWeek = weekStartOf(new Date());
    var head = '<div class="page-head"><div><h1 class="page-title">团队</h1><p class="page-sub">查看全员周报、OKR 与绩效；草稿不展示，只显示已提交内容。</p></div></div>' + reportTabsHTML('#/boss/team', 'weekly', true);
    var summary = tw.summary || { submitted: tw.submitted, total: tw.total, unsubmitted: tw.unsubmitted };
    var toolbar = '<div class="row report-toolbar"><button type="button" class="btn btn-sm btn-ghost" data-act="team-week-prev">' + icon('arrowLeft', 'ico-sm') + '上一周</button>' +
      '<span class="wk-range tabular">' + esc(ws + ' ~ ' + we) + '</span>' +
      '<button type="button" class="btn btn-sm btn-ghost" data-act="team-week-next"' + (ws >= curWeek ? ' disabled' : '') + '>下一周</button>' +
      '<span class="team-stats">' + esc(teamSummaryText(summary)) + '</span></div>';
    var unsub = [], sub = [], offs = [];
    items.forEach(function (it) {
      var u = it.user || {};
      if (u.state === 'offboarded') offs.push(it);
      else if (!it.report) unsub.push(it);
      else sub.push(it);
    });
    var ucard = function (it) {
      var u = it.user || {};
      return '<div class="card team-card team-unsub"><div class="team-card-head">' + avatar(u, 'md') + '<div class="lane-main"><div class="lane-name">' + esc(u.name) + ' <span class="lane-role">' + esc(u.role || '') + ' · ' + esc(u.dept || '') + '</span></div>' +
        '<div class="lane-preview">尚未提交周报</div></div><span class="tag line">未提交</span></div></div>';
    };
    var scard = function (it) {
      var u = it.user || {}; var r = it.report || {};
      return '<div class="card team-card"><div class="team-card-head">' + avatar(u, 'md') + '<div class="lane-main"><div class="lane-name">' + esc(u.name) + ' <span class="lane-role">' + esc(u.role || '') + ' · ' + esc(u.dept || '') + '</span></div>' +
        '<div class="lane-preview">' + (r.submitted_at ? '提交于 ' + esc(fmtListTime(r.submitted_at)) : '') + '</div></div>' +
        (it.read ? '<span class="tag ok">已阅</span>' : '<span class="tag accent">新提交</span>') +
        (it.read ? '<span class="card-note">已阅 · ' + esc(fmtListTime(it.read_at || r.submitted_at)) + '</span>' : '<button type="button" class="btn btn-soft btn-sm" data-act="weekly-read" data-id="' + esc(r.id) + '">标为已阅</button>') + '</div>' +
        '<details class="team-details"><summary>展开四字段全文</summary><div class="team-detail-body">' +
        [['① 任务（本周做了什么）', 'task'], ['② 为什么做', 'why'], ['③ 解决什么问题', 'problem'], ['④ 结果或目标', 'result']].map(function (f) {
          return '<div class="wk-ro-item"><div class="wk-label">' + f[0] + '</div><div class="wk-text">' + esc(r[f[1]] || '') + '</div></div>';
        }).join('') + '</div></details></div>';
    };
    var body = '';
    if (unsub.length) body += '<div class="team-group-title">未提交 <span class="count-pill">' + unsub.length + '</span></div><div class="team-list">' + unsub.map(ucard).join('') + '</div>';
    body += '<div class="team-group-title">已提交 <span class="count-pill brand">' + sub.length + '</span></div>' + (sub.length ? '<div class="team-list">' + sub.map(scard).join('') + '</div>' : '<div class="card empty"><div class="empty-title">本周还没有人提交周报。</div></div>');
    if (offs.length) body += '<div class="team-group-title">已离职（不计入统计）</div><div class="team-list">' + offs.map(scard).join('') + '</div>';
    return '<div class="team-page">' + head + toolbar + body + '</div>';
  }
  async function markWeeklyRead(id, el) {
    if (el) el.disabled = true;
    try { await api('/api/weekly/' + encodeURIComponent(id) + '/read', { method: 'POST' }); notify('已标为已阅'); await reloadCurrent(); }
    catch (e) { notify(e.message || '操作失败'); if (el) el.disabled = false; }
  }
  function defaultOkrPeriods() { return ['2026 Q4', '2027 Q1']; }
  function okrEditFromSheet(sheet) {
    return { id: sheet.id || '', period: sheet.period || S.okrPeriod, state: sheet.state || 'draft', updated_at: sheet.updated_at || '', submitted_at: sheet.submitted_at || '', serverProgress: sheet.progress != null ? sheet.progress : 0,
      objectives: (sheet.objectives || []).map(function (o) { return { id: o.id || '', title: o.title || '', krs: (o.krs || []).map(function (k) { return { id: k.id || '', content: k.content || '', progress: Number(k.progress) || 0, status: k.status || '正常', evidence: k.evidence || '' }; }) }; }) };
  }
  function okrProgress(ed) {
    if (!ed || !ed.objectives || !ed.objectives.length) return 0;
    var vals = []; ed.objectives.forEach(function (o) { (o.krs || []).forEach(function (k) { vals.push(Math.max(0, Math.min(100, Number(k.progress) || 0))); }); });
    if (!vals.length) return 0;
    return Math.round(vals.reduce(function (a, b) { return a + b; }, 0) / vals.length);
  }
  function startOkrEdit() {
    S.okrEdit = { id: '', period: S.okrPeriod, state: 'draft', objectives: [{ id: '', title: '', krs: [{ id: '', content: '', progress: 0, status: '正常', evidence: '' }] }] };
    S.okrDirty = true; S.okrErr = {}; render();
  }
  function renderEmpOkrBody() {
    var om = S.data.okrMe || {};
    var periods = om.periods && om.periods.length ? om.periods : defaultOkrPeriods();
    var sheet = om.sheet;
    if (!S.okrEdit && sheet) S.okrEdit = okrEditFromSheet(sheet);
    var ed = S.okrEdit;
    var progress = ed ? okrProgress(ed) : 0;
    var toolbar = '<div class="row report-toolbar"><label class="me-meta" for="okrPeriodSel">周期</label><select class="select select-sm" id="okrPeriodSel">' +
      periods.map(function (p) { return '<option value="' + esc(p) + '"' + (p === (om.period || S.okrPeriod) ? ' selected' : '') + '>' + esc(p) + '</option>'; }).join('') + '</select>' +
      (ed ? (ed.state === 'submitted' ? '<span class="tag brand">已提交</span>' : '<span class="tag warn">草稿</span>') : '') +
      '<span class="bar-inline" style="margin-left:auto"><span class="me-meta">整份进度</span><span class="bar" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="' + progress + '"><i id="okrProgBar" style="width:' + progress + '%"></i></span><span class="bar-num" id="okrProgNum">' + progress + '%</span></span></div>';
    if (!ed) {
      return toolbar + '<section class="card"><div class="empty"><span class="empty-mark">' + icon('flag') + '</span><div class="empty-title">还没有制定本周期 OKR</div><p class="empty-text">先建 1–3 个目标，每个目标 1–4 条关键结果。</p><button type="button" class="btn btn-primary" data-act="okr-start">开始制定 OKR</button></div></section>' + okrRulesNote();
    }
    var editableText = ed.state !== 'submitted';
    var cards = ed.objectives.map(function (o, i) {
      var krs = o.krs.map(function (k, j) {
        if (editableText) {
          return '<div class="kr-row"><span class="kr-no">KR' + (j + 1) + '</span>' +
            '<input class="input kr-content" data-okr-field="content" data-o="' + i + '" data-k="' + j + '" maxlength="150" placeholder="关键结果内容" value="' + esc(k.content) + '" aria-label="KR' + (j + 1) + ' 内容">' +
            '<span class="kr-prog"><input type="range" min="0" max="100" step="1" value="' + (Number(k.progress) || 0) + '" class="okr-range" data-okr-field="progress" data-o="' + i + '" data-k="' + j + '" aria-label="KR' + (j + 1) + ' 进度滑块"><input type="number" class="input kr-num" min="0" max="100" value="' + (Number(k.progress) || 0) + '" data-okr-field="progress" data-o="' + i + '" data-k="' + j + '" aria-label="KR' + (j + 1) + ' 进度数值">%</span>' +
            '<select class="select kr-status" data-okr-field="status" data-o="' + i + '" data-k="' + j + '" aria-label="KR' + (j + 1) + ' 状态">' + ['正常', '有风险', '延期'].map(function (sv) { return '<option value="' + sv + '"' + (k.status === sv ? ' selected' : '') + '>' + sv + '</option>'; }).join('') + '</select>' +
            '<input class="input kr-ev" data-okr-field="evidence" data-o="' + i + '" data-k="' + j + '" maxlength="200" placeholder="选填：交付证据/说明" value="' + esc(k.evidence) + '" aria-label="KR' + (j + 1) + ' 证据">' +
            '<button type="button" class="btn btn-ghost btn-sm btn-icon" data-act="okr-del-kr" data-i="' + i + '" data-j="' + j + '" aria-label="删除 KR' + (j + 1) + '"' + (o.krs.length <= 1 ? ' disabled' : '') + '>' + icon('x', 'ico-sm') + '</button></div>';
        }
        return '<div class="kr-row kr-read"><span class="kr-no">KR' + (j + 1) + '</span><span class="kr-read-content">' + esc(k.content) + '</span>' +
          '<span class="bar-inline"><span class="bar bar-' + (k.status === '延期' ? 'accent' : (k.status === '有风险' ? 'rest' : 'brand')) + '"><i style="width:' + (Number(k.progress) || 0) + '%"></i></span><span class="bar-num">' + (Number(k.progress) || 0) + '%</span></span>' +
          '<span class="tag ' + (k.status === '延期' ? 'accent' : (k.status === '有风险' ? 'warn' : 'ok')) + '">' + esc(k.status) + '</span>' +
          '<select class="select kr-status" data-okr-field="status" data-o="' + i + '" data-k="' + j + '" aria-label="KR' + (j + 1) + ' 状态">' + ['正常', '有风险', '延期'].map(function (sv) { return '<option value="' + sv + '"' + (k.status === sv ? ' selected' : '') + '>' + sv + '</option>'; }).join('') + '</select>' +
          '<span class="kr-prog"><input type="range" min="0" max="100" step="1" value="' + (Number(k.progress) || 0) + '" class="okr-range" data-okr-field="progress" data-o="' + i + '" data-k="' + j + '" aria-label="KR' + (j + 1) + ' 进度滑块"><input type="number" class="input kr-num" min="0" max="100" value="' + (Number(k.progress) || 0) + '" data-okr-field="progress" data-o="' + i + '" data-k="' + j + '" aria-label="KR' + (j + 1) + ' 进度数值">%</span>' +
          '<input class="input kr-ev" data-okr-field="evidence" data-o="' + i + '" data-k="' + j + '" maxlength="200" placeholder="证据/说明" value="' + esc(k.evidence) + '" aria-label="KR' + (j + 1) + ' 证据">';
      }).join('');
      var ohead = editableText
        ? '<div class="okr-o-head"><span class="okr-o-no">目标 O' + (i + 1) + '</span><input class="input okr-o-title" data-okr-field="title" data-o="' + i + '" maxlength="100" placeholder="如：把办公平台 1.0 做到可用、可验收" value="' + esc(o.title) + '" aria-label="目标 O' + (i + 1) + ' 标题"><button type="button" class="btn btn-ghost btn-sm" data-act="okr-del-o" data-i="' + i + '"' + (ed.objectives.length <= 1 ? ' disabled' : '') + '>删除</button></div>'
        : '<div class="okr-o-head"><span class="okr-o-no">O' + (i + 1) + '</span><h3 class="okr-o-read">' + esc(o.title) + '</h3></div>';
      return '<div class="card okr-o">' + ohead + '<div class="okr-krs">' + krs + '</div>' +
        (editableText ? '<div class="row okr-kr-actions"><button type="button" class="btn btn-ghost btn-sm" data-act="okr-add-kr" data-i="' + i + '"' + (o.krs.length >= 4 ? ' disabled' : '') + '>' + icon('plus', 'ico-sm') + '添加 KR</button><span class="pr-hint">每 O 最多 4 条' + (o.krs.length >= 4 ? ' · 每个目标最多 4 条关键结果' : '') + '</span></div>' : '') + '</div>';
    }).join('');
    var actions = editableText
      ? '<div class="row wk-actions"><button type="button" class="btn btn-ghost" data-act="okr-add-o"' + (ed.objectives.length >= 3 ? ' disabled' : '') + '>' + icon('plus', 'ico-sm') + '添加目标 O</button>' +
        (ed.objectives.length >= 3 ? '<span class="pr-hint">每份 OKR 最多 3 个目标</span>' : '') +
        '<span style="flex:1"></span><button type="button" class="btn" data-act="okr-save">保存草稿</button><button type="button" class="btn btn-primary" data-act="okr-submit">提交 OKR</button></div>'
      : '<div class="row wk-actions"><span class="card-note">' + (ed.updated_at ? '最近更新：' + esc(fmtListTime(ed.updated_at)) : '') + '</span><span style="flex:1"></span><button type="button" class="btn btn-primary" data-act="okr-progress-save"' + (S.okrDirty ? '' : ' disabled') + '>保存进度</button></div>';
    var notice = ed.state === 'submitted' ? '<div class="notice-bar">' + icon('lock') + '<span>提交后仍可更新进度、状态和证据；目标与 KR 文案提交后不可修改。</span></div>' : '';
    var errKeys = Object.keys(S.okrErr || {});
    var errHtml = errKeys.length ? '<div class="form-error show" role="alert" style="margin:8px 0">' + esc(S.okrErr[errKeys[0]]) + '</div>' : '';
    return toolbar + notice + errHtml + cards + actions + (editableText ? okrRulesNote() : '');
  }
  function okrRulesNote() { return '<p class="card-foot">规则：1–3 个目标 O，每个 O 1–4 条 KR；进度 0–100；状态 正常 / 有风险 / 延期。</p>'; }
  function renderTeamOkr() {
    var to = S.data.teamOkr || {}; var items = to.items || [];
    var periods = to.periods && to.periods.length ? to.periods : defaultOkrPeriods();
    var filter = S.okrTeamFilter || 'all';
    var head = '<div class="page-head"><div><h1 class="page-title">团队</h1><p class="page-sub">全员 OKR 只读查看；未提交或草稿不展示。</p></div></div>' + reportTabsHTML('#/boss/team', 'okr', true);
    var summary = to.summary || { submitted: to.submitted, total: to.total, unsubmitted: to.unsubmitted };
    var toolbar = '<div class="row report-toolbar"><label class="me-meta" for="teamOkrPeriodSel">周期</label><select class="select select-sm" id="teamOkrPeriodSel">' + periods.map(function (p) { return '<option value="' + esc(p) + '"' + (p === (to.period || S.okrPeriod) ? ' selected' : '') + '>' + esc(p) + '</option>'; }).join('') + '</select>' +
      '<span class="team-stats">' + esc(teamSummaryText(summary)) + '</span>' +
      '<div class="seg" role="group" aria-label="OKR 筛选">' + [['all', '全部'], ['submitted', '已提交'], ['unsubmitted', '未提交']].map(function (f) { return '<button type="button" class="seg-btn' + (filter === f[0] ? ' active' : '') + '" data-act="okr-team-filter" data-v="' + f[0] + '">' + f[1] + '</button>'; }).join('') + '</div></div>';
    var shown = items.filter(function (it) {
      if (filter === 'submitted') return !!(it.submitted && it.sheet);
      if (filter === 'unsubmitted') return !it.submitted;
      return true;
    });
    var cards = shown.map(function (it) {
      var u = it.user || {};
      var subd = !!it.submitted && !!it.sheet;
      if (!subd) {
        return '<div class="card team-card team-unsub"><div class="team-card-head">' + avatar(u, 'md') + '<div class="lane-main"><div class="lane-name">' + esc(u.name) + ' <span class="lane-role">' + esc(u.role || '') + ' · ' + esc(u.dept || '') + '</span></div><div class="lane-preview">尚未提交 OKR</div></div><span class="tag line">未提交</span></div></div>';
      }
      var sh = it.sheet; var prog = sh.progress != null ? sh.progress : 0;
      var body = (sh.objectives || []).map(function (o, i) {
        return '<div class="okr-read-o"><div class="okr-o-head"><span class="okr-o-no">O' + (i + 1) + '</span><h3 class="okr-o-read">' + esc(o.title) + '</h3></div>' +
          (o.krs || []).map(function (k, j) {
            return '<div class="kr-small"><div class="kr-small-top"><span class="kr-no">KR' + (j + 1) + '</span><span class="kr-read-content">' + esc(k.content) + '</span></div>' +
              '<div class="row" style="gap:8px;flex-wrap:wrap;align-items:center"><span class="bar-inline"><span class="bar bar-' + (k.status === '延期' ? 'accent' : (k.status === '有风险' ? 'rest' : 'brand')) + '"><i style="width:' + (Number(k.progress) || 0) + '%"></i></span><span class="bar-num">' + (Number(k.progress) || 0) + '%</span></span>' +
              '<span class="tag ' + (k.status === '延期' ? 'accent' : (k.status === '有风险' ? 'warn' : 'ok')) + '">' + esc(k.status) + '</span>' +
              '<span class="card-note">证据：' + esc(k.evidence || '—') + '</span></div></div>';
          }).join('') + '</div>';
      }).join('');
      return '<div class="card team-card"><div class="team-card-head">' + avatar(u, 'md') + '<div class="lane-main"><div class="lane-name">' + esc(u.name) + ' <span class="lane-role">' + esc(u.role || '') + ' · ' + esc(u.dept || '') + '</span></div>' +
        '<div class="lane-preview">' + (sh.updated_at ? '最近更新 ' + esc(fmtListTime(sh.updated_at)) : '') + '</div></div>' +
        '<span class="tag brand">已提交</span><span class="bar-inline"><span class="bar"><i style="width:' + prog + '%"></i></span><span class="bar-num">' + prog + '%</span></span></div>' +
        '<details class="team-details"><summary>展开 OKR</summary><div class="team-detail-body">' + body + '</div></details></div>';
    }).join('');
    return '<div class="team-page">' + head + toolbar + (cards ? '<div class="team-list">' + cards + '</div>' : '<div class="card empty"><div class="empty-title">没有符合条件的 OKR</div><button type="button" class="btn btn-soft btn-sm" data-act="okr-team-filter" data-v="all">查看全部</button></div>') + '</div>';
  }
  function onOkrInput(t, isChange) {
    if (!S.okrEdit) return;
    var i = Number(t.dataset.o), j = t.dataset.k != null ? Number(t.dataset.k) : -1, f = t.dataset.okrField;
    var o = S.okrEdit.objectives[i]; if (!o) return;
    var val = t.value;
    if (f === 'title') { o.title = val; }
    else if (j >= 0 && o.krs[j]) {
      if (f === 'progress') { var n = Math.max(0, Math.min(100, Math.round(Number(val) || 0))); o.krs[j].progress = n; syncOkrProgress(i, j, n); }
      else if (f === 'status') o.krs[j].status = val;
      else o.krs[j][f] = val;
    }
    S.okrDirty = true; S.okrErr = {};
    updateOkrProgressUI();
  }
  function syncOkrProgress(i, j, n) {
    document.querySelectorAll('[data-okr-field="progress"][data-o="' + i + '"][data-k="' + j + '"]').forEach(function (el) { if ((el.type === 'number' || el.type === 'range') && String(el.value) !== String(n)) el.value = n; });
  }
  function updateOkrProgressUI() {
    var p = okrProgress(S.okrEdit);
    var bar = document.getElementById('okrProgBar'); if (bar) bar.style.width = p + '%';
    var num = document.getElementById('okrProgNum'); if (num) num.textContent = p + '%';
    var wrap = document.querySelector('.bar[role="progressbar"]'); if (wrap) wrap.setAttribute('aria-valuenow', p);
  }
  function okrCollect(ed) {
    return { period: ed.period || S.okrPeriod, objectives: ed.objectives.map(function (o) {
      return { title: String(o.title || '').trim(), krs: o.krs.map(function (k) { return { content: String(k.content || '').trim(), progress: Math.max(0, Math.min(100, Math.round(Number(k.progress) || 0))), status: k.status || '正常', evidence: String(k.evidence || '').trim() }; }) };
    }) };
  }
  function okrValidate(ed) {
    if (!ed || !ed.objectives.length) return '请至少添加 1 个目标 O';
    if (ed.objectives.length > 3) return '每份 OKR 最多 3 个目标';
    for (var i = 0; i < ed.objectives.length; i++) {
      var o = ed.objectives[i];
      if (!String(o.title || '').trim()) return '请填写目标 O 标题';
      if (!o.krs.length) return '每个目标至少保留 1 条关键结果';
      if (o.krs.length > 4) return '每个目标最多 4 条关键结果';
      for (var j = 0; j < o.krs.length; j++) if (!String(o.krs[j].content || '').trim()) return '请填写 KR 内容';
    }
    return '';
  }
  async function saveOkr() {
    var ed = S.okrEdit; if (!ed) return;
    var err = okrValidate(ed);
    if (err) { S.okrErr = { general: err }; notify(err); render(); return; }
    try {
      var r = await api('/api/okr/draft', { method: 'PUT', body: okrCollect(ed) });
      S.okrDirty = false; S.okrErr = {}; notify('草稿已保存');
      if (r && r.sheet) S.okrEdit = okrEditFromSheet(r.sheet);
      await reloadCurrent();
    } catch (e) { notify(e.message || '保存失败'); }
  }
  function openOkrSubmitConfirm() {
    var ed = S.okrEdit; if (!ed) return;
    var err = okrValidate(ed); if (err) { S.okrErr = { general: err }; notify(err); render(); return; }
    openModal(modalHead('提交 OKR') +
      '<div class="modal-body"><p class="modal-text">提交后仍可更新进度与状态。确认提交？</p></div>' +
      '<div class="modal-foot"><button type="button" class="btn" data-act="modal-close">取消</button><button type="button" class="btn btn-primary" data-act="okr-submit-do">确认提交</button></div>');
  }
  async function submitOkrDo() {
    var ed = S.okrEdit; if (!ed) return;
    try {
      await api('/api/okr/draft', { method: 'PUT', body: okrCollect(ed) });
      var r = await api('/api/okr/submit', { method: 'POST', body: { period: ed.period || S.okrPeriod, confirm: true } });
      S.okrDirty = false; closeModal(); notify('OKR 已提交');
      if (r && r.sheet) S.okrEdit = okrEditFromSheet(r.sheet);
      await reloadCurrent();
    } catch (e) { closeModal(); notify(e.message || '提交失败'); }
  }
  async function saveOkrProgress() {
    var ed = S.okrEdit; if (!ed || ed.state !== 'submitted') return;
    try {
      var payload = { period: ed.period || S.okrPeriod, objectives: ed.objectives.map(function (o) { return { id: o.id, krs: o.krs.map(function (k) { return { id: k.id, progress: Math.max(0, Math.min(100, Math.round(Number(k.progress) || 0))), status: k.status || '正常', evidence: String(k.evidence || '').trim() }; }) }; }) };
      var r = await api('/api/okr/progress', { method: 'PUT', body: payload });
      S.okrDirty = false; notify('进度已更新');
      if (r && r.sheet) S.okrEdit = okrEditFromSheet(r.sheet);
      await reloadCurrent();
    } catch (e) { notify(e.message || '保存失败'); }
  }
  function okrAddO() { if (!S.okrEdit || S.okrEdit.objectives.length >= 3) return; S.okrEdit.objectives.push({ id: '', title: '', krs: [{ id: '', content: '', progress: 0, status: '正常', evidence: '' }] }); S.okrDirty = true; render(); }
  function okrDelO(i) { if (!S.okrEdit || S.okrEdit.objectives.length <= 1) return; S.okrEdit.objectives.splice(i, 1); S.okrDirty = true; render(); }
  function okrAddKr(i) { var o = S.okrEdit && S.okrEdit.objectives[i]; if (!o || o.krs.length >= 4) return; o.krs.push({ id: '', content: '', progress: 0, status: '正常', evidence: '' }); S.okrDirty = true; render(); }
  function okrDelKr(i, j) { var o = S.okrEdit && S.okrEdit.objectives[i]; if (!o || o.krs.length <= 1) return; o.krs.splice(j, 1); S.okrDirty = true; render(); }

  function renderEmpPerfBody() {
    var pm = S.data.perfMe || {}; var items = pm.items || []; var periods = pm.periods || [];
    var cur = periods[0] || currentMonthStr();
    var curItem = null; items.forEach(function (x) { if (x.period === cur) curItem = x; });
    if (!curItem && items.length) curItem = items[0];
    var html = '';
    if (curItem) {
      html += '<section class="card perf-me"><div class="card-head"><h2 class="card-title">本月绩效 · ' + esc(curItem.period) + '</h2></div>' +
        '<div class="perf-me-body"><div class="perf-grade-big">' + esc(curItem.grade || '—') + '</div><div class="perf-me-main"><div class="perf-comment">' + esc(curItem.comment || '') + '</div>' +
        '<div class="perf-meta">评价人：' + esc(curItem.reviewer_name || '—') + ' · 确认时间 ' + esc(fmtListTime(curItem.confirmed_at)) + '</div></div></div>' +
        '<p class="card-foot">已确认月评，只向本人和授权人展示</p></section>';
    } else {
      html += '<section class="card"><div class="empty"><span class="empty-mark">' + icon('file') + '</span><div class="empty-title">本月绩效尚未确认。</div></div></section>';
    }
    var hist = items.filter(function (x) { return !curItem || x.period !== curItem.period; });
    html += '<section class="card"><div class="card-head"><h2 class="card-title">历史月评</h2></div>' +
      (hist.length ? hist.map(function (h) { return '<div class="perf-hist-row"><span class="tabular">' + esc(h.period) + '</span><span class="grade-pill">' + esc(h.grade) + '</span><span class="card-note">确认于 ' + esc(fmtListTime(h.confirmed_at)) + '</span></div>'; }).join('') : '<div class="empty-mini">暂无历史月评</div>') + '</section>';
    return html;
  }
  function renderTeamPerf() {
    var tp = S.data.teamPerf || {}; var items = tp.items || [];
    var period = tp.period || S.perfPeriod || currentMonthStr();
    var periods = tp.periods && tp.periods.length ? tp.periods : [period];
    var filter = S.perfTeamFilter || 'active';
    var activeItems = items.filter(function (it) { return !it.user || it.user.state !== 'offboarded'; });
    var offItems = items.filter(function (it) { return it.user && it.user.state === 'offboarded'; });
    var x = 0, y = 0, z = 0;
    activeItems.forEach(function (it) { if (it.state === 'confirmed') x++; else if (it.state === 'draft') y++; else z++; });
    var head = '<div class="page-head"><div><h1 class="page-title">团队</h1><p class="page-sub">按月填写与确认员工绩效；确认后员工本人可见，不能再修改。</p></div></div>' + reportTabsHTML('#/boss/team', 'perf', true);
    var idx = periods.indexOf(period);
    var prevP = idx >= 0 && idx < periods.length - 1 ? periods[idx + 1] : shiftMonth(period, -1);
    var nextP = idx > 0 ? periods[idx - 1] : shiftMonth(period, 1);
    var toolbar = '<div class="row report-toolbar"><button type="button" class="btn btn-sm btn-ghost" data-act="perf-period-prev">' + icon('arrowLeft', 'ico-sm') + esc(prevP) + '</button>' +
      '<span class="wk-range tabular">' + esc(period) + '</span>' +
      '<button type="button" class="btn btn-sm btn-ghost" data-act="perf-period-next">' + esc(nextP) + '</button>' +
      '<span class="team-stats">已确认 ' + x + ' · 草稿 ' + y + ' · 未评价 ' + z + '</span>' +
      '<div class="seg"><button type="button" class="seg-btn' + (filter === 'active' ? ' active' : '') + '" data-act="perf-filter" data-v="active">在岗</button><button type="button" class="seg-btn' + (filter === 'all' ? ' active' : '') + '" data-act="perf-filter" data-v="all">含已离职</button></div></div>';
    var rowsItems = filter === 'all' ? activeItems.concat(offItems) : activeItems;
    var rows = rowsItems.map(function (it) {
      var u = it.user || {}; var isOff = u.state === 'offboarded';
      var stMap = { none: ['未评价', 'line'], draft: ['草稿', 'warn'], confirmed: ['已确认', 'ok'] };
      var st = stMap[it.state] || stMap.none; var btn = '';
      if (!isOff) {
        if (it.state === 'confirmed') btn = '<button type="button" class="btn btn-sm" data-act="perf-view-open" data-uid="' + esc(u.id) + '">查看</button>';
        else if (it.state === 'draft') btn = '<button type="button" class="btn btn-soft btn-sm" data-act="perf-edit-open" data-uid="' + esc(u.id) + '">编辑草稿</button>';
        else btn = '<button type="button" class="btn btn-soft btn-sm" data-act="perf-edit-open" data-uid="' + esc(u.id) + '">填写评价</button>';
      } else if (it.state === 'confirmed') btn = '<button type="button" class="btn btn-sm" data-act="perf-view-open" data-uid="' + esc(u.id) + '">查看</button>';
      return '<div class="perf-row' + (isOff ? ' is-offboard-row' : '') + '">' +
        '<div class="roster-member">' + avatar(u, 'sm') + '<div><div class="rm-name">' + esc(u.name) + (isOff ? ' <span class="chip-xs gray">已离职</span>' : '') + '</div><div class="rm-sub">' + esc(u.alias || u.id || '') + '</div></div></div>' +
        '<div class="perf-col-role" data-l="岗位">' + esc(u.role || '') + ' · ' + esc(u.dept || '') + '</div>' +
        '<div data-l="状态"><span class="tag ' + st[1] + '">' + st[0] + '</span></div>' +
        '<div data-l="等级">' + (it.grade ? '<span class="grade-pill">' + esc(it.grade) + '</span>' : '<span class="card-note">—</span>') + '</div>' +
        '<div class="perf-col-meta" data-l="评价人">' + (it.reviewer_name ? esc(it.reviewer_name) + (it.confirmed_at ? ' · ' + esc(fmtListTime(it.confirmed_at)) : '') : '—') + '</div>' +
        '<div data-l="操作">' + btn + '</div></div>';
    }).join('');
    return '<div class="team-page">' + head + toolbar + (rows ? '<div class="card perf-table">' + rows + '</div>' : '<div class="card empty"><div class="empty-title">暂无符合条件的员工</div></div>') + '</div>';
  }
  var perfViewSeq = 0;
  function perfViewCommentHTML(pv) {
    if (pv.loading) return '<div class="card-note perf-view-loading" role="status">加载中…</div>';
    if (pv.error) return '<div class="form-error show" role="alert">' + esc(pv.error) + '</div>' +
      '<div class="row" style="margin-top:8px"><button type="button" class="btn btn-sm" data-act="perf-view-retry">重试</button></div>';
    return '<div class="wk-text" id="perfViewComment">' + (pv.comment ? esc(pv.comment) : '<span class="card-note">暂无评语</span>') + '</div>';
  }
  function perfViewMetaText(pv) {
    var it = pv.it || {};
    return '评价人：' + (it.reviewer_name || '—') + ' · 确认时间 ' + (it.confirmed_at ? fmtListTime(it.confirmed_at) : '—') + ' · 周期 ' + pv.period;
  }
  async function perfViewFetch(uid, period, seq) {
    if (!S.perfView || S.perfView.seq !== seq) return;
    S.perfView.loading = true; S.perfView.error = '';
    var w = document.getElementById('perfViewCommentWrap');
    if (w) w.innerHTML = perfViewCommentHTML(S.perfView);
    try {
      var d = await api('/api/perf/team/' + encodeURIComponent(uid) + '?period=' + encodeURIComponent(period));
      if (!S.perfView || S.perfView.seq !== seq) return;
      S.perfView.loading = false;
      S.perfView.comment = (d && typeof d.comment === 'string') ? d.comment : '';
      if (d && d.grade) S.perfView.it.grade = d.grade;
      if (d && d.reviewer_name) S.perfView.it.reviewer_name = d.reviewer_name;
      if (d && d.confirmed_at) S.perfView.it.confirmed_at = d.confirmed_at;
    } catch (e) {
      if (!S.perfView || S.perfView.seq !== seq) return;
      S.perfView.loading = false;
      S.perfView.error = (e && e.message) || '评语加载失败，请重试';
    }
    var w2 = document.getElementById('perfViewCommentWrap');
    if (w2) w2.innerHTML = perfViewCommentHTML(S.perfView);
    var gEl = document.getElementById('perfViewGrade');
    if (gEl) gEl.textContent = S.perfView.it.grade || '—';
    var mEl = document.getElementById('perfViewMeta');
    if (mEl) mEl.textContent = perfViewMetaText(S.perfView);
  }
  function openPerfViewModal(uid, period, it, u) {
    var seq = ++perfViewSeq;
    S.modalKind = 'perf-view';
    S.perfView = { seq: seq, uid: uid, period: period, it: it, u: u, loading: true, error: '', comment: '' };
    var headHtml = modalHead('绩效评价 · ' + period, esc(u.name) + ' · ' + esc(u.role || '') + ' · ' + esc(u.dept || ''));
    var urow = '<div class="perf-emp-row">' + avatar(u, 'sm') + '<div><div class="rm-name">' + esc(u.name) + ' <em class="alias">' + esc(u.alias || '') + '</em></div><div class="rm-sub">' + esc(u.role || '') + ' · ' + esc(u.dept || '') + '</div></div></div>';
    openModal(headHtml + '<div class="modal-body">' + urow +
      '<div class="perf-view-row"><span class="grade-pill grade-pill-lg" id="perfViewGrade">' + esc(it.grade || '—') + '</span><span class="tag ok">已确认</span></div>' +
      '<div class="field"><label>评语</label><div id="perfViewCommentWrap">' + perfViewCommentHTML(S.perfView) + '</div></div>' +
      '<div class="perf-meta" id="perfViewMeta">' + esc(perfViewMetaText(S.perfView)) + '</div></div>' +
      '<div class="modal-foot"><button type="button" class="btn" data-act="modal-close">关闭</button></div>');
    perfViewFetch(uid, period, seq);
  }
  function openPerfModal(uid, mode) {
    var tp = S.data.teamPerf || {}; var items = tp.items || [];
    var it = null; items.forEach(function (x) { if (x.user && x.user.id === uid) it = x; });
    if (!it) { notify('未找到员工绩效'); return; }
    var u = it.user || {}; var period = tp.period || S.perfPeriod || currentMonthStr();
    var isView = mode === 'view' || it.state === 'confirmed';
    S.perfCtx = { uid: uid, period: period, name: u.name, mode: it.state === 'confirmed' ? 'view' : (it.state === 'draft' ? 'draft' : 'new') };
    if (isView) { openPerfViewModal(uid, period, it, u); return; }
    // 列表接口不含评语：编辑草稿前按 uid 取详情回填，避免评语空白被再次保存覆盖
    if (it.state === 'draft' && it.comment === undefined) {
      var seq0 = S.perfEditSeq = (S.perfEditSeq || 0) + 1;
      api('/api/perf/team/' + encodeURIComponent(uid) + '?period=' + encodeURIComponent(period)).then(function (d) {
        if (S.perfEditSeq !== seq0) return;
        it.comment = (d && typeof d.comment === 'string') ? d.comment : '';
        if (d && d.grade) it.grade = d.grade;
        renderPerfEditModal(it, u, period);
      }).catch(function (e) {
        if (S.perfEditSeq !== seq0) return;
        notify((e && e.message) || '评语加载失败，请重试');
      });
      return;
    }
    renderPerfEditModal(it, u, period);
  }
  function renderPerfEditModal(it, u, period) {
    var title = it.state === 'draft' ? ('编辑绩效评价 · ' + period) : ('填写绩效评价 · ' + period);
    var headHtml = modalHead(title, esc(u.name) + ' · ' + esc(u.role || '') + ' · ' + esc(u.dept || ''));
    var urow = '<div class="perf-emp-row">' + avatar(u, 'sm') + '<div><div class="rm-name">' + esc(u.name) + ' <em class="alias">' + esc(u.alias || '') + '</em></div><div class="rm-sub">' + esc(u.role || '') + ' · ' + esc(u.dept || '') + '</div></div></div>';
    var g = it.grade || ''; var comment = it.comment || '';
    var grades = ['A', 'B', 'C', 'D', 'E', 'F'];
    var gradeGrid = '<div class="grade-grid" role="radiogroup" aria-label="绩效等级">' + grades.map(function (x) { return '<label class="grade-opt"><input type="radio" name="perfGrade" value="' + x + '"' + (g === x ? ' checked' : '') + '><span>' + x + '</span></label>'; }).join('') + '</div><div class="hint">A 最优 · F 待改进</div>';
    openModal(headHtml + '<form data-form="perf-review" novalidate><div class="modal-body"><div class="form-error" role="alert"></div>' + urow +
      '<div class="field"><label>等级 *</label>' + gradeGrid + '</div>' +
      '<div class="field"><label for="perfComment">评语 *</label><textarea id="perfComment" class="textarea" rows="4" maxlength="500" placeholder="写清本月亮点与待改进">' + esc(comment) + '</textarea>' +
      '<div class="row" style="justify-content:space-between"><span class="hint" style="margin:0">写清本月亮点与待改进</span><span class="char-count" id="perfCharCount">' + String(comment).length + '/500</span></div></div>' +
      '<p class="card-note">不拿在线时长打分</p></div>' +
      '<div class="modal-foot"><button type="button" class="btn" data-act="modal-close">取消</button><button type="submit" class="btn">保存草稿</button><button type="button" class="btn btn-primary" data-act="perf-confirm">确认发布</button></div></form>');
  }
  function readPerfForm() {
    var f = document.querySelector('form[data-form="perf-review"]'); if (!f) return null;
    var gEl = f.querySelector('input[name="perfGrade"]:checked');
    var cEl = f.querySelector('#perfComment');
    return { grade: gEl ? gEl.value : '', comment: cEl ? String(cEl.value || '').trim() : '', errBox: f.querySelector('.form-error') };
  }
  async function savePerfDraftForm(f) {
    var d = readPerfForm(); var ctx = S.perfCtx || {};
    if (!d) return;
    if (!d.grade || !d.comment) {
      var msg = !d.grade ? '请选择等级 A–F' : '请填写评语（1–500 字）';
      if (d.errBox) { d.errBox.textContent = msg; d.errBox.classList.add('show'); }
      throw new Error(msg);
    }
    await api('/api/perf/draft', { method: 'PUT', body: { user_id: ctx.uid, period: ctx.period, grade: d.grade, comment: d.comment } });
    closeModal(); notify('已保存草稿'); await reloadCurrent();
  }
  function confirmPerfStart() {
    var d = readPerfForm(); var ctx = S.perfCtx || {}; if (!d) return;
    if (!d.grade || !d.comment) {
      var msg = !d.grade ? '请选择等级 A–F' : '请填写评语（1–500 字）';
      if (d.errBox) { d.errBox.textContent = msg; d.errBox.classList.add('show'); }
      notify(msg); return;
    }
    S.perfPending = { grade: d.grade, comment: d.comment };
    openModal(modalHead('确认发布绩效') +
      '<div class="modal-body"><div role="alertdialog" aria-label="确认发布"><p class="modal-text">确认后 ' + esc(ctx.name) + ' 可以看到这条月评，且不能再修改。确认发布？</p></div></div>' +
      '<div class="modal-foot"><button type="button" class="btn" data-act="perf-confirm-back">取消</button><button type="button" class="btn btn-primary" data-act="perf-confirm-do">确认发布</button></div>');
  }
  function perfConfirmBack() {
    var ctx = S.perfCtx || {}; var p = S.perfPending || {};
    var tp = S.data.teamPerf || {}; var it = null; (tp.items || []).forEach(function (x) { if (x.user && x.user.id === ctx.uid) it = x; });
    if (!it) return;
    var idx = tp.items.indexOf(it); if (idx < 0) return;
    var inMem = { user: it.user, state: it.state, grade: p.grade || it.grade, comment: p.comment || it.comment, reviewer_name: it.reviewer_name, confirmed_at: it.confirmed_at };
    tp.items[idx] = inMem;
    try { openPerfModal(ctx.uid, 'edit'); } finally { tp.items[idx] = it; }
  }
  async function confirmPerfDo() {
    var ctx = S.perfCtx || {}; var p = S.perfPending; if (!p) return;
    try {
      await api('/api/perf/draft', { method: 'PUT', body: { user_id: ctx.uid, period: ctx.period, grade: p.grade, comment: p.comment } });
      await api('/api/perf/confirm', { method: 'POST', body: { user_id: ctx.uid, period: ctx.period, confirm: true } });
      closeModal(); notify('已确认发布'); await reloadCurrent();
    } catch (e) { notify(e.message || '确认失败'); }
  }
  function onV11Input(t) {
    if (!t || !t.dataset) return;
    if (t.dataset.wkField) {
      if (S.wkDraft) S.wkDraft[t.dataset.wkField] = t.value;
      S.wkDirty = true;
      var cnt = document.getElementById('wkCnt_' + t.dataset.wkField); if (cnt) cnt.textContent = String(t.value || '').length + '/500';
      var ef = document.getElementById('wkErr-' + t.dataset.wkField); if (ef) { ef.textContent = ''; ef.classList.remove('show'); }
      return;
    }
    if (t.dataset.okrField) { onOkrInput(t); return; }
    if (t.id === 'rhAlias') { t.value = String(t.value || '').toLowerCase().replace(/\s+/g, ''); updateHireSlotPreview(); return; }
    if (t.id === 'perfComment') { var cc = document.getElementById('perfCharCount'); if (cc) cc.textContent = String(t.value || '').length + '/500'; return; }
  }
  function onV11Change(t) {
    if (!t) return false;
    if (t.id === 'rhDept') { updateHireSlotPreview(); return true; }
    if (t.id === 'okrPeriodSel') { S.okrPeriod = t.value; S.okrEdit = null; S.okrDirty = false; S.okrErr = {}; reloadCurrent(); return true; }
    if (t.id === 'teamOkrPeriodSel') { S.okrPeriod = t.value; reloadCurrent(); return true; }
    if (t.id === 'govDmFilter') { S.govDmUser = t.value || ''; reloadCurrent(); return true; }
    if (t.dataset && t.dataset.okrField) { onOkrInput(t, true); return true; }
    return false;
  }
  async function actV11(act, ds, el) {
    switch (act) {
      case 'reserved-open': openReservedModal(ds.slot, ds.dept); break;
      case 'roster-filter': S.rosterView = ds.v === 'offboarded' ? 'offboarded' : 'active'; render(); break;
      case 'dm-send': await sendDm(ds.conv, ds.to, ds.draft); break;
      case 'gov-dm-view': await openGovDmView(ds.conv, ds.title); break;
      case 'wk-prev': S.wkStart = shiftWeek((S.wkDraft && S.wkDraft.week_start) || weekStartOf(new Date()), -1); S.wkDirty = false; S.wkErr = {}; await reloadCurrent(); break;
      case 'wk-next': S.wkStart = shiftWeek((S.wkDraft && S.wkDraft.week_start) || weekStartOf(new Date()), 1); S.wkDirty = false; S.wkErr = {}; await reloadCurrent(); break;
      case 'wk-pick': S.wkStart = ds.week; S.wkDirty = false; S.wkErr = {}; await reloadCurrent(); break;
      case 'wk-save': await saveWeeklyDraft(); break;
      case 'wk-submit': openWeeklySubmitConfirm(); break;
      case 'wk-submit-do': await submitWeeklyDo(); break;
      case 'team-week-prev': S.teamWeekStart = shiftWeek(S.teamWeekStart || weekStartOf(new Date()), -1); await reloadCurrent(); break;
      case 'team-week-next': S.teamWeekStart = shiftWeek(S.teamWeekStart || weekStartOf(new Date()), 1); await reloadCurrent(); break;
      case 'weekly-read': await markWeeklyRead(ds.id, el); break;
      case 'okr-start': startOkrEdit(); break;
      case 'okr-add-o': okrAddO(); break;
      case 'okr-del-o': okrDelO(Number(ds.i)); break;
      case 'okr-add-kr': okrAddKr(Number(ds.i)); break;
      case 'okr-del-kr': okrDelKr(Number(ds.i), Number(ds.j)); break;
      case 'okr-save': await saveOkr(); break;
      case 'okr-submit': openOkrSubmitConfirm(); break;
      case 'okr-submit-do': await submitOkrDo(); break;
      case 'okr-progress-save': await saveOkrProgress(); break;
      case 'okr-team-filter': S.okrTeamFilter = ds.v || 'all'; render(); break;
      case 'perf-period-prev': S.perfPeriod = shiftMonth(S.perfPeriod || currentMonthStr(), -1); await reloadCurrent(); break;
      case 'perf-period-next': S.perfPeriod = shiftMonth(S.perfPeriod || currentMonthStr(), 1); await reloadCurrent(); break;
      case 'perf-filter': S.perfTeamFilter = ds.v === 'all' ? 'all' : 'active'; render(); break;
      case 'perf-edit-open': openPerfModal(ds.uid, 'edit'); break;
      case 'perf-view-open': openPerfModal(ds.uid, 'view'); break;
      case 'perf-view-retry': if (S.perfView) { perfViewFetch(S.perfView.uid, S.perfView.period, S.perfView.seq); } break;
      case 'perf-confirm': confirmPerfStart(); break;
      case 'perf-confirm-back': perfConfirmBack(); break;
      case 'perf-confirm-do': await confirmPerfDo(); break;
      default: break;
    }
  }

  // ================= R-329 M2/M3＋R-314 负责人端「招员工」（配置单/向导/详情/回执只读）2026-12-17 =================
  var M23_STATES = ['待HRBP配置', '配置中', '培训中', '待入职确认', '已入职'];
  var M23_RECEIPT_LABELS = { '配置中': '已接单 · 配置中', '退回补正': '退回补正', '配置完成待培训': '配置完成 · 进入培训', '培训通过': '培训通过 · 即将同步入职', '培训不通过': '培训未通过 · 退回补正' };
  function m23ChainNodes() { return ['申请方', 'HRBP评估', '三方共决', bossLabel() + '逐人确认']; }
  function m23TempNotice1() { return '临时员工：单项目≤3 人且全公司≤3 人，须完成 4 节点审批（申请方→HRBP评估→三方共决→' + bossLabel() + '逐人确认）；不设三级保护；到期由直属负责人与 HRBP 评估退出。'; }
  function m23TempNotice2() { return '仅指定岗位负责人可直接向 HRBP 申请；其他负责人请先与对应项目负责人及' + bossLabel() + '确认后再提交。'; }
  function m23Ensure() {
    var h = hrmEnsure();
    if (!h.recruit) h.recruit = { sub: 'list', id: '', list: null, listLoading: false, listError: '', detail: null, detailError: '', wiz: null, modal: null, busy: false };
    return h.recruit;
  }
  function m23StateCls(s) {
    if (s === '已入职') return 'ok';
    if (s === '退回补正') return 'accent';
    if (s === '草稿' || s === '已取消') return 'gray';
    if (s === '培训中' || s === '待入职确认') return 'rest';
    return 'brand';
  }
  function m23ErrText(e) {
    var d = e && e.data || {};
    var msgs = [];
    if (d.fields && d.fields.length) d.fields.forEach(function (f) { if (f && f.message) msgs.push(f.message); });
    if (!msgs.length && e && e.message) msgs.push(e.message);
    return msgs.join('；') || '操作失败，请重试';
  }
  function m23DefaultChain() {
    return [1, 2, 3, 4].map(function (n) { return { no: n, node: m23ChainNodes()[n - 1], state: '待办', at: '', by: '', note: '' }; });
  }
  function m23NormalizeChain(chain) {
    var out = m23DefaultChain();
    (chain || []).forEach(function (x) { if (x && x.no >= 1 && x.no <= 4) out[x.no - 1] = Object.assign({}, out[x.no - 1], x); });
    return out;
  }
  function m23NewWizard() {
    return { step: 1, id: '', config_version: 0, state: '', position: '', gender: '', employee_type: 'formal', temp: { project: '', deadline: '', mentor: '', task: '', chain: m23DefaultChain() }, config: null, generation: null, dedupe: null, errors: [], fromLoad: false };
  }
  function m23WizardFromRequest(req) {
    var w = m23NewWizard();
    w.id = req.id || ''; w.config_version = req.config_version || 1; w.state = req.state || '';
    w.position = req.position || ''; w.gender = req.gender || ''; w.employee_type = req.employee_type || 'formal';
    w.config = JSON.parse(JSON.stringify(req.config || {}));
    var p0 = (w.config.people || [])[0] || {};
    if (!w.position) w.position = w.config.position || '';
    if (!w.gender) w.gender = p0.gender || '';
    if (w.employee_type === 'temp') {
      var t = p0.temp || {};
      w.temp = { project: t.project || '', deadline: t.deadline || '', mentor: t.mentor || '', task: t.task || '', chain: m23NormalizeChain(t.approval_chain) };
    }
    w.step = 2; w.generation = req.generation || w.config.generation || { mode: 'template', degraded: false, reason: '' };
    w.dedupe = req.dedupe || w.config.dedupe || {};
    w.fromLoad = true;
    return w;
  }
  function m23FmtTime(ts) {
    if (!ts) return '—';
    try { return fmtFull(ts); } catch (e) { return String(ts).replace('T', ' ').slice(0, 16); }
  }
  function m23DaysLeft(deadline) {
    if (!deadline) return null;
    var d = new Date(String(deadline) + 'T00:00:00');
    if (isNaN(d.getTime())) return null;
    var now = new Date(); var t0 = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
    return Math.round((d.getTime() - t0) / 86400000);
  }

  // ---------- 列表 ----------
  async function m23LoadList() {
    var r = m23Ensure(); r.listError = '';
    try { var res = await api('/api/hr/requests?type=hire'); r.list = res.requests || []; } catch (e) { r.listError = m23ErrText(e); }
  }
  async function m23ReloadList() { await m23LoadList(); render(); }
  function m23RenderList() {
    var r = m23Ensure();
    if (r.listError) return '<section class="card hrm-card"><div class="form-error show" role="alert">招员工配置单加载失败：' + esc(r.listError) + '</div><div class="hrm-load-act"><button type="button" class="btn btn-sm" data-act="m23-list-retry">重试</button></div></section>';
    var list = r.list || [];
    if (!list.length) {
      return '<section class="card hrm-card m23-list-card"><div class="empty m23-empty"><span class="empty-mark">' + icon('spark') + '</span>' +
        '<div class="empty-title">还没有招聘需求</div><p class="empty-text">点击「＋ 招员工」创建配置单，提交给 HRBP 配置与培训；培训通过后自动同步入职。</p>' +
        '<button type="button" class="btn btn-primary" data-act="m23-new">＋ 招员工</button></div></section>';
    }
    var rows = list.map(function (it) {
      var names = (it.people || []).map(function (p) { return p.name; }).join('、');
      var st = it.state || '草稿';
      var editable = (st === '草稿' || st === '退回补正' || st === '待HRBP配置');
      return '<div class="m23-row" data-id="' + esc(it.id) + '">' +
        '<div class="m23-row-main">' +
          '<div class="m23-row-title"><span class="m23-id tabular">' + esc(it.id || '') + '</span> <b>' + esc(it.position || '—') + '</b>' +
            '<span class="chip-xs ' + (it.employee_type === 'temp' ? 'rest' : 'gray') + '">' + (it.employee_type === 'temp' ? '临时员工' : '正式员工') + '</span>' +
            '<span class="chip-xs ' + m23StateCls(st) + '">' + esc(st) + '</span></div>' +
          '<div class="m23-row-sub">人选：' + esc(names || '—') + (it.dept_summary ? ' · ' + esc(it.dept_summary) : '') + ' · 更新于 ' + esc(m23FmtTime(it.updated_at)) + '</div>' +
        '</div>' +
        '<div class="m23-row-acts">' +
          '<button type="button" class="btn btn-sm btn-ghost" data-act="m23-open" data-id="' + esc(it.id) + '">查看</button>' +
          (editable ? '<button type="button" class="btn btn-sm btn-soft" data-act="m23-edit" data-id="' + esc(it.id) + '">继续编辑</button>' : '') +
        '</div></div>';
    }).join('');
    return '<section class="card hrm-card m23-list-card"><div class="card-head"><h2 class="card-title">招员工配置单 <span class="count-pill">' + list.length + '</span></h2>' +
      '<div class="page-actions"><button type="button" class="btn btn-primary btn-sm" data-act="m23-new">＋ 招员工</button></div></div>' +
      '<div class="m23-list">' + rows + '</div></section>';
  }

  // ---------- 向导 Step1 / Step2 ----------
  function m23StepsHTML(step) {
    var items = [['需求', 1], ['方案预览', 2], ['确认提交', 3]];
    return '<ol class="m23-steps" aria-label="招员工步骤">' + items.map(function (it) {
      var cls = it[1] < step ? 'done' : (it[1] === step ? 'active' : '');
      return '<li class="m23-step ' + cls + '"><span class="m23-step-no">' + it[1] + '</span><span>' + it[0] + '</span></li>';
    }).join('') + '</ol>';
  }
  function m23RenderStep1(w) {
    var isTemp = w.employee_type === 'temp';
    var chainHtml = '';
    if (isTemp) {
      var rows = '';
      for (var n = 1; n <= 3; n++) {
        var nd = w.temp.chain[n - 1] || { no: n, node: m23ChainNodes()[n - 1], state: '', at: '', by: '', note: '' };
        rows += '<div class="m23-chain-row" data-m23-chain="' + n + '">' +
          '<div class="m23-chain-node">' + n + ' ' + m23ChainNodes()[n - 1] + '</div>' +
          '<div class="m23-chain-fields">' +
            '<input class="input" data-chain-by placeholder="确认人（姓名/三方）" aria-label="节点' + n + '确认人" value="' + esc(nd.by || '') + '">' +
            '<input class="input" data-chain-at type="datetime-local" aria-label="节点' + n + '确认时间" value="' + esc(nd.at || '') + '">' +
            '<label class="m23-check"><input type="checkbox" data-chain-done' + (nd.state === '已完成' ? ' checked' : '') + '><span>已完成</span></label>' +
            '<input class="input" data-chain-note placeholder="备注（选填）" aria-label="节点' + n + '备注" value="' + esc(nd.note || '') + '">' +
          '</div></div>';
      }
      chainHtml = '<div class="m23-temp-box">' +
        '<div class="notice-bar m23-temp-notice" role="note">' + icon('shield') + '<div><div class="m23-notice-line">' + esc(m23TempNotice1()) + '</div><div class="m23-notice-line muted">' + esc(m23TempNotice2()) + '</div></div></div>' +
        '<div class="m23-grid">' +
          '<div class="field"><label for="m23TmpProject">归属项目 *</label><input class="input" id="m23TmpProject" placeholder="填写项目名称" value="' + esc(w.temp.project || '') + '"></div>' +
          '<div class="field"><label for="m23TmpDeadline">期限 *</label><input class="input" id="m23TmpDeadline" placeholder="3 个月（如 2027-01-31）" value="' + esc(w.temp.deadline || '') + '"></div>' +
          '<div class="field"><label for="m23TmpMentor">带教人/直属负责人 *</label><input class="input" id="m23TmpMentor" placeholder="姓名或花名" value="' + esc(w.temp.mentor || '') + '"></div>' +
          '<div class="field m23-col-full"><label for="m23TmpTask">工作内容/任务清单 *</label><textarea class="textarea" id="m23TmpTask" rows="2" placeholder="一行一项">' + esc(w.temp.task || '') + '</textarea></div>' +
        '</div>' +
        '<div class="m23-chain"><div class="m23-chain-title">审批链（4 节点：① 申请方 → ② HRBP评估 → ③ 三方共决 → ④ ' + esc(bossLabel()) + '逐人确认）</div>' + rows +
          '<div class="m23-chain-row m23-chain-last"><div class="m23-chain-node">4 ' + esc(bossLabel()) + '逐人确认</div><div class="m23-chain-fields m23-chain-auto">提交时由系统自动完成（不手填）</div></div></div>' +
        '<div class="card-note">临时员工名额：单项目≤3 人、全公司合计≤3 人；超限需报' + esc(bossLabel()) + '特批。</div>' +
      '</div>';
    }
    var errHtml = (w.errors && w.errors.length) ? '<div class="form-error show m23-step-err" role="alert">' + w.errors.map(function (x) { return '<div>' + esc(x) + '</div>'; }).join('') + '</div>' : '<div class="form-error m23-step-err" role="alert"></div>';
    return '<section class="card hrm-card m23-wizard">' + m23StepsHTML(1) +
      '<div class="card-head"><h2 class="card-title">招员工 · 需求</h2><span class="card-note">仅' + esc(bossLabel()) + '可见 · 本地模板离线生成，零外网</span></div>' +
      '<div class="m23-form">' + errHtml +
        '<div class="field"><label for="m23Pos">职位 *</label><input class="input" id="m23Pos" placeholder="如：游戏测试工程师" maxlength="30" autocomplete="off" value="' + esc(w.position || '') + '"><div class="hint">2–30 字，仅中文/字母/数字/空格/+/-//，不含「·」</div></div>' +
        '<div class="field"><label>性别 *</label><div class="seg-radio m23-radio-row" role="radiogroup" aria-label="性别">' +
          '<label class="radio-pill"><input type="radio" name="m23Gender" value="男"' + (w.gender === '男' ? ' checked' : '') + '><span>男</span></label>' +
          '<label class="radio-pill"><input type="radio" name="m23Gender" value="女"' + (w.gender === '女' ? ' checked' : '') + '><span>女</span></label>' +
        '</div></div>' +
        '<div class="field"><label>员工类型 *</label><div class="seg-radio m23-radio-row" role="radiogroup" aria-label="员工类型">' +
          '<label class="radio-pill"><input type="radio" name="m23EmpType" value="formal"' + (!isTemp ? ' checked' : '') + '><span>正式员工</span></label>' +
          '<label class="radio-pill"><input type="radio" name="m23EmpType" value="temp"' + (isTemp ? ' checked' : '') + '><span>临时员工</span></label>' +
        '</div></div>' +
        chainHtml +
      '</div>' +
      '<div class="m23-foot"><button type="button" class="btn btn-primary" data-act="m23-generate">生成方案 →</button></div>' +
    '</section>';
  }
  function m23RenderStep2(w) {
    var people = (w.config && w.config.people) || [];
    var isTemp = w.employee_type === 'temp';
    var genTxt = '本地模板 · 离线';
    var cards = people.map(function (p, i) {
      var skills = (p.skills || []).map(function (sk) { return '<span class="chip-xs ' + (sk.configured && sk.verified ? 'ok' : 'gray') + '">' + esc(sk.name || '') + (sk.configured ? ' · 已配置' : '') + (sk.verified ? ' · 已验证' : '') + '</span>'; }).join(' ');
      var resps = (p.responsibilities || []).map(function (x) { return '<li>' + esc(typeof x === 'string' ? x : (x.name || x.text || JSON.stringify(x))) + '</li>'; }).join('');
      var abis = (p.abilities || []).map(function (x) { return '<li>' + esc(typeof x === 'string' ? x : (x.name || x.text || JSON.stringify(x))) + '</li>'; }).join('');
      var train = (p.training && p.training.plan) || [];
      var exams = (p.training && p.training.exam) || [];
      var tempHtml = '';
      if (isTemp) {
        var tp = p.temp || {};
        var dl = tp.deadline || w.temp.deadline || '';
        var days = m23DaysLeft(dl);
        var ch = m23NormalizeChain(tp.approval_chain || w.temp.chain);
        tempHtml = '<div class="m23-sec m23-temp-sec"><div class="m23-sec-t">临时员工信息</div>' +
          '<div class="m23-kv"><span>归属项目</span><b>' + esc(tp.project || w.temp.project || '—') + '</b></div>' +
          '<div class="m23-kv"><span>期限</span><b>' + esc(dl || '—') + (days !== null ? '（剩余 ' + days + ' 天）' : '') + '</b></div>' +
          '<div class="m23-kv"><span>带教人/直属负责人</span><b>' + esc(tp.mentor || w.temp.mentor || '—') + '</b></div>' +
          '<div class="m23-kv"><span>工作内容/任务清单</span><b>' + esc(tp.task || w.temp.task || '—') + '</b></div>' +
          '<div class="m23-chain-mini">' + ch.map(function (nd) { return '<span class="chip-xs ' + (nd.state === '已完成' ? 'ok' : 'gray') + '">' + nd.no + ' ' + esc(nd.node || m23ChainNodes()[nd.no - 1]) + ' · ' + esc(nd.state || '待办') + (nd.by ? ' · ' + esc(nd.by) : '') + '</span>'; }).join(' ') + '</div>' +
        '</div>';
      }
      return '<section class="card m23-person" data-pi="' + i + '">' +
        '<div class="card-head"><h3 class="card-title">人选 ' + (i + 1) + '</h3><span class="card-note">性别 ' + esc(p.gender || w.gender || '—') + ' · ' + (isTemp ? '临时员工' : '正式员工') + '</span>' +
          (people.length > 1 ? '<button type="button" class="btn btn-ghost btn-sm" data-act="m23-del-person" data-pi="' + i + '">删除人选</button>' : '') + '</div>' +
        '<div class="m23-grid">' +
          '<div class="field"><label>姓名 *</label><input class="input" data-pi="' + i + '" data-pf="name" placeholder="如：林小满" value="' + esc(p.name || '') + '"></div>' +
          '<div class="field"><label>花名 *</label><input class="input" data-pi="' + i + '" data-pf="alias" placeholder="如：Mia" value="' + esc(p.alias || '') + '"></div>' +
          '<div class="field"><label>性别</label><select class="select" data-pi="' + i + '" data-pf="gender"><option value="男"' + ((p.gender || w.gender) === '男' ? ' selected' : '') + '>男</option><option value="女"' + ((p.gender || w.gender) === '女' ? ' selected' : '') + '>女</option></select></div>' +
          '<div class="field"><label>岗位 *</label><input class="input" data-pi="' + i + '" data-pf="role" placeholder="职位" value="' + esc(p.role || '') + '"></div>' +
          '<div class="field"><label>职级建议</label><input class="input" data-pi="' + i + '" data-pf="level" placeholder="如：P4" value="' + esc(p.level || '') + '"></div>' +
          '<div class="field"><label>部门 *</label><input class="input" data-pi="' + i + '" data-pf="dept" placeholder="部门" value="' + esc(p.dept || '') + '"></div>' +
          '<div class="field"><label>入职日期</label><input class="input" data-pi="' + i + '" data-pf="start_date" type="date" value="' + esc(p.start_date || '') + '"></div>' +
        '</div>' +
        '<div class="m23-sec"><div class="m23-sec-t">岗位职责</div>' + (resps ? '<ul class="m23-list-ul">' + resps + '</ul>' : '<div class="card-note">（模板未提供）</div>') + '</div>' +
        (abis ? '<div class="m23-sec"><div class="m23-sec-t">能力要求</div><ul class="m23-list-ul">' + abis + '</ul></div>' : '') +
        '<div class="m23-sec"><div class="m23-sec-t">Skill 清单</div>' + (skills || '<div class="card-note">—</div>') + '</div>' +
        '<div class="m23-sec"><div class="m23-sec-t">入职培训</div><div class="card-note">' + esc(train.join(' / ') || '—') + '</div></div>' +
        '<div class="m23-sec"><div class="m23-sec-t">考核题</div>' + (exams.length ? exams.map(function (q) { return '<div class="m23-exam"><b>' + esc(q.q || '') + '</b><span>' + esc(q.points || '') + '</span></div>'; }).join('') : '<div class="card-note">—</div>') + '</div>' +
        tempHtml +
      '</section>';
    }).join('');
    var warn = (w.dedupe && w.dedupe.warning) ? '<div class="notice-bar warn m23-warn">' + icon('alert') + '<span>' + esc(w.dedupe.warning) + '</span></div>' : '';
    var errHtml = (w.errors && w.errors.length) ? '<div class="form-error show m23-step-err" role="alert">' + w.errors.map(function (x) { return '<div>' + esc(x) + '</div>'; }).join('') + '</div>' : '<div class="form-error m23-step-err" role="alert"></div>';
    return '<section class="m23-wizard" data-step="2">' + m23StepsHTML(2) + warn + errHtml +
      '<section class="card hrm-card m23-preview-head"><div class="card-head"><h2 class="card-title">方案预览 <span class="chip-xs brand">' + esc(genTxt) + '</span></h2>' +
        '<span class="card-note">职位：' + esc(w.position || (w.config && w.config.position) || '—') + ' · ' + (isTemp ? '临时员工' : '正式员工') + '</span></div>' +
        '<div class="m23-preview-tools"><button type="button" class="btn btn-soft btn-sm" data-act="m23-add-person">＋ 添加一位人选</button>' +
        '<button type="button" class="btn btn-ghost btn-sm" data-act="m23-regen-open">重新生成</button>' +
        '<button type="button" class="btn btn-ghost btn-sm" data-act="m23-draft-save">保存草稿</button>' +
        '<button type="button" class="btn btn-primary btn-sm" data-act="m23-submit-open">确认配置单并提交 HRBP</button></div></section>' +
      cards + '</section>';
  }
  function m23RenderWizard() {
    var r = m23Ensure(); var w = r.wiz; if (!w) return '<section class="card hrm-card"><div class="empty"><div class="empty-title">向导未初始化</div></div></section>';
    if (w.step === 1) return m23RenderStep1(w);
    return m23RenderStep2(w);
  }

  // ---------- 详情 ----------
  function m23ReceiptCardHTML(rc) {
    var p = rc.payload || {};
    var by = String(rc.receipt_by || '');
    var byTxt = (by === 'boss') ? bossLabel() : 'HRBP';
    var label = M23_RECEIPT_LABELS[rc.result] || rc.result || '—';
    var tr = p.training || {};
    var cindy = p.cindy || {};
    var skills = (p.skills || []).map(function (sk) { return '<span class="chip-xs ' + (sk.configured && sk.verified ? 'ok' : 'gray') + '">' + esc(sk.name || '') + (sk.configured ? ' · 已配置' : '') + (sk.verified ? ' · 已验证' : '') + (sk.verify_result ? ' · ' + esc(sk.verify_result) : '') + '</span>'; }).join(' ');
    var lines = [];
    if (p.return_reason) lines.push('<div class="m23-kv"><span>退回原因</span><b>' + esc(p.return_reason) + '</b></div>');
    if (p.notes) lines.push('<div class="m23-kv"><span>备注</span><b>' + esc(p.notes) + '</b></div>');
    if (p.accepted_at) lines.push('<div class="m23-kv"><span>接单时间</span><b>' + esc(m23FmtTime(p.accepted_at)) + '</b></div>');
    if (p.model_permission_result) lines.push('<div class="m23-kv"><span>模型与最小权限配置</span><b>' + esc(p.model_permission_result) + '</b></div>');
    if (cindy.display_name) lines.push('<div class="m23-kv"><span>Cindy 显示名</span><b>' + esc(cindy.display_name) + '</b></div>');
    if (p.seat_actual) lines.push('<div class="m23-kv"><span>实际工位/部门</span><b>' + esc(p.seat_actual) + '</b></div>');
    if (p.start_date) lines.push('<div class="m23-kv"><span>入职日期</span><b>' + esc(String(p.start_date).slice(0, 10)) + '</b></div>');
    if (tr.completed_at || tr.conclusion) lines.push('<div class="m23-kv"><span>培训结论</span><b>' + esc(tr.conclusion || '—') + (tr.completed_at ? ' · 完成于 ' + esc(m23FmtTime(tr.completed_at)) : '') + (tr.material_version ? ' · 教材 ' + esc(tr.material_version) : '') + (tr.exam && typeof tr.exam.score === 'number' ? ' · 考试 ' + tr.exam.score + ' 分' + (tr.exam.passed ? '（通过）' : '（未通过）') : '') + '</b></div>');
    if (tr.privacy_ack || tr.secrecy_ack) lines.push('<div class="m23-kv"><span>知晓确认</span><b>' + (tr.privacy_ack ? '隐私告知 ' + esc(tr.privacy_ack.at || '') + ' @' + esc(tr.privacy_ack.where || '') : '') + (tr.secrecy_ack ? '；保密 ' + esc(tr.secrecy_ack.at || '') + ' @' + esc(tr.secrecy_ack.where || '') : '') + '</b></div>');
    if (p.avatar_compliant) lines.push('<div class="m23-kv"><span>头像合规</span><b>' + (p.avatar_compliant.pass ? '合规' : '不合规') + (p.avatar_compliant.note ? ' · ' + esc(p.avatar_compliant.note) : '') + '</b></div>');
    if (skills) lines.push('<div class="m23-kv"><span>Skill 核验</span><b>' + skills + '</b></div>');
    return '<article class="m23-receipt">' +
      '<div class="m23-receipt-head"><span class="chip-xs brand">回执 v' + esc(String(rc.version || '')) + '</span> <span class="chip-xs ' + (rc.result === '培训通过' ? 'ok' : (rc.result === '退回补正' || rc.result === '培训不通过' ? 'accent' : 'brand')) + '">' + esc(label) + '</span>' +
        '<span class="m23-receipt-meta">回执人 ' + esc(byTxt) + ' · ' + esc(m23FmtTime(rc.receipt_at)) + '</span></div>' +
      '<div class="m23-receipt-body">' + (lines.length ? lines.join('') : '<div class="card-note">无附加字段</div>') + '</div></article>';
  }
  function m23RenderDetail() {
    var r = m23Ensure(); var d = r.detail;
    if (r.detailError) return '<section class="card hrm-card"><div class="form-error show" role="alert">配置单加载失败：' + esc(r.detailError) + '</div><div class="hrm-load-act"><button type="button" class="btn btn-sm" data-act="m23-detail-retry">重试</button><a class="btn btn-ghost btn-sm" href="#/boss/hr/recruit">返回列表</a></div></section>';
    if (!d) return '<section class="card hrm-card"><div class="empty-mini">正在加载配置单…</div></section>';
    var st = d.state || '草稿';
    var people = d.people || (d.config && d.config.people) || [];
    var isTemp = d.employee_type === 'temp';
    var receipts = d.receipts || [];
    var timeline = '<div class="m23-timeline" aria-label="配置单进度">' + M23_STATES.map(function (s, i) {
      var done = M23_STATES.indexOf(st) > i || st === '已入职' && s !== '已入职' ? true : false;
      var active = st === s || (st === '草稿' || st === '退回补正' || st === '已取消') && i === 0;
      return '<span class="m23-tl ' + (done ? 'done' : (active ? 'active' : '')) + '"><span class="m23-tl-dot">' + (done ? '✓' : (i + 1)) + '</span>' + esc(s) + '</span>';
    }).join('') + '</div>';
    var banner = '';
    if (st === '退回补正') banner = '<div class="notice-bar warn m23-banner" role="status">' + icon('alert') + '<div><b>HRBP 退回补正：' + esc(d.return_reason || '请按回执修改后重新提交') + '</b></div></div>';
    if (st === '已入职') {
      var p0 = people[0] || {};
      banner = '<div class="notice-bar m23-banner ok" role="status">' + icon('checkCircle') + '<div><b>已入职：' + esc(p0.name || '') + ' · ' + esc(p0.dept || '') + ' · 工位 OPC-' + esc(String(p0.alias || '').toUpperCase()) + '</b>' + (d.hired_at ? '<span class="m23-banner-sub">入职时间 ' + esc(m23FmtTime(d.hired_at)) + '</span>' : '') + '</div></div>';
    }
    if (st === '待HRBP配置' || st === '配置中' || st === '培训中' || st === '待入职确认') {
      banner += '<div class="card-note m23-wait-note">当前状态：' + esc(st) + ' · 等待 HRBP 处理' + (st === '培训中' ? '，培训通过后由平台自动同步入职' : '') + '。</div>';
    }
    var cancelBtn = (st !== '已入职' && st !== '已取消') ? '<button type="button" class="btn btn-danger btn-sm" data-act="m23-cancel-open">取消招聘</button>' : '';
    var editBtn = (st === '草稿' || st === '退回补正' || st === '待HRBP配置') ? '<button type="button" class="btn btn-ghost btn-sm" data-act="m23-edit" data-id="' + esc(d.id) + '">' + (st === '退回补正' ? '修改后重新提交' : '继续编辑') + '</button>' : '';
    var info = '<section class="card hrm-card m23-detail-card"><div class="card-head"><h2 class="card-title">配置单 ' + esc(d.id) + ' <span class="chip-xs ' + m23StateCls(st) + '">' + esc(st) + '</span>' +
      (isTemp ? ' <span class="chip-xs rest">临时员工</span>' : ' <span class="chip-xs gray">正式员工</span>') + '</h2>' +
      '<div class="page-actions"><a class="btn btn-ghost btn-sm" href="#/boss/hr/recruit">返回列表</a>' + editBtn + cancelBtn + '</div></div>' +
      timeline + banner +
      '<div class="m23-grid m23-detail-meta">' +
        '<div class="m23-kv"><span>职位</span><b>' + esc(d.position || '—') + '</b></div>' +
        '<div class="m23-kv"><span>性别</span><b>' + esc(d.gender || '—') + '</b></div>' +
        '<div class="m23-kv"><span>员工类型</span><b>' + (isTemp ? '临时员工' : '正式员工') + '</b></div>' +
        '<div class="m23-kv"><span>配置版本</span><b>v' + esc(String(d.config_version || 1)) + '</b></div>' +
        '<div class="m23-kv"><span>提交时间</span><b>' + esc(m23FmtTime(d.confirmed_at)) + '</b></div>' +
        '<div class="m23-kv"><span>提交人</span><b>' + esc(d.confirmed_by === 'boss' ? bossLabel() : (d.confirmed_by || '—')) + '</b></div>' +
        (d.canceled_at ? '<div class="m23-kv"><span>取消时间</span><b>' + esc(m23FmtTime(d.canceled_at)) + (d.cancel_reason ? ' · ' + esc(d.cancel_reason) : '') + '</b></div>' : '') +
        (d.return_reason ? '<div class="m23-kv"><span>退回原因</span><b>' + esc(d.return_reason) + '</b></div>' : '') +
        '<div class="m23-kv"><span>处理方</span><b>HRBP</b></div>' +
      '</div></section>';
    var peopleHtml = people.map(function (p, i) {
      var tp = p.temp || {};
      var tHtml = '';
      if (isTemp) {
        var dl = tp.deadline || ''; var days = tp.days_left !== undefined ? tp.days_left : m23DaysLeft(dl);
        var appr = null;
        (d.temp_approval || []).forEach(function (x) { if (x.seq === (p.seq || i + 1) || x.alias === p.alias) appr = x; });
        if (!appr) appr = (d.temp_approval || [])[i] || null;
        var chain = (appr && appr.approval_chain) || tp.approval_chain || [];
        tHtml = '<div class="m23-sec"><div class="m23-sec-t">临时员工信息 <span class="chip-xs rest">临时员工</span></div>' +
          '<div class="m23-kv"><span>归属项目</span><b>' + esc(tp.project || '—') + '</b></div>' +
          '<div class="m23-kv"><span>期限</span><b>' + esc(dl || '—') + (typeof days === 'number' ? '（剩余 ' + days + ' 天' + (days <= 7 && days >= 0 ? ' · 临期' : '') + '）' : '') + '</b></div>' +
          '<div class="m23-kv"><span>带教人/直属负责人</span><b>' + esc(tp.mentor || '—') + '</b></div>' +
          '<div class="m23-kv"><span>工作内容/任务清单</span><b>' + esc(tp.task || '—') + '</b></div>' +
          (d.quota ? '<div class="m23-kv"><span>临时员工名额</span><b>公司合计 ' + esc(String(d.quota.company_used || 0)) + '/3 · 项目「' + esc(d.quota.project || tp.project || '—') + '」 ' + esc(String(d.quota.project_used || 0)) + '/3（单项目≤3、公司合计≤3，超限需报' + esc(bossLabel()) + '特批）</b></div>' : '') +
          '<div class="m23-chain-title">审批链（4 节点）</div>' +
          (chain.length ? chain.map(function (nd) { return '<div class="m23-chain-view"><span class="chip-xs ' + (nd.state === '已完成' ? 'ok' : (nd.state === '退回' ? 'accent' : 'gray')) + '">' + nd.no + ' ' + esc(nd.node || m23ChainNodes()[nd.no - 1]) + ' · ' + esc(nd.state || '待办') + '</span><span class="card-note">' + esc(nd.by || '—') + ' · ' + esc(nd.at || '—') + (nd.note ? ' · ' + esc(nd.note) : '') + '</span></div>'; }).join('') : '<div class="card-note">审批链待确认</div>') +
        '</div>';
      }
      var skills = (p.skills || []).map(function (sk) { return '<span class="chip-xs ' + (sk.configured && sk.verified ? 'ok' : 'gray') + '">' + esc(sk.name || '') + (sk.configured ? ' · 已配置' : '') + (sk.verified ? ' · 已验证' : '') + '</span>'; }).join(' ');
      return '<section class="card hrm-card m23-person"><div class="card-head"><h3 class="card-title">人选 ' + (i + 1) + '：' + esc(p.name || '') + ' <span class="card-note">' + esc(p.alias || '') + ' · ' + esc(p.gender || '') + '</span></h3></div>' +
        '<div class="m23-grid m23-detail-meta">' +
          '<div class="m23-kv"><span>岗位</span><b>' + esc(p.role || '—') + '</b></div>' +
          '<div class="m23-kv"><span>部门</span><b>' + esc(p.dept || '—') + '</b></div>' +
          '<div class="m23-kv"><span>职级</span><b>' + esc(p.level || '—') + '</b></div>' +
          '<div class="m23-kv"><span>入职日期</span><b>' + esc(String(p.start_date || '').slice(0, 10) || '—') + '</b></div>' +
        '</div>' +
        ((p.responsibilities || []).length ? '<div class="m23-sec"><div class="m23-sec-t">岗位职责</div><ul class="m23-list-ul">' + p.responsibilities.map(function (x) { return '<li>' + esc(typeof x === 'string' ? x : (x.name || x.text || '')) + '</li>'; }).join('') + '</ul></div>' : '') +
        '<div class="m23-sec"><div class="m23-sec-t">Skill 清单</div>' + (skills || '<span class="card-note">—</span>') + '</div>' +
        tHtml +
      '</section>';
    }).join('');
    var rcHtml = receipts.length ? receipts.slice().sort(function (a, b) { return (a.version || 0) - (b.version || 0); }).map(m23ReceiptCardHTML).join('') : '<div class="empty-mini m23-no-receipt">HRBP 尚未回执</div>';
    var rcSection = '<section class="card hrm-card m23-receipts-card"><div class="card-head"><h2 class="card-title">HRBP 回执（只读） <span class="count-pill">' + receipts.length + '</span></h2><span class="card-note">回执版本化只追加、不改历史；由 HRBP 本人经 MCP 工具提交</span></div>' + rcHtml + '</section>';
    return info + '<div class="m23-detail-people">' + peopleHtml + '</div>' + rcSection;
  }

  // ---------- 页面入口 ----------
  function m23RenderPage() {
    var r = m23Ensure();
    if (r.sub === 'new') return m23RenderWizard();
    if (r.sub === 'detail') return m23RenderDetail();
    return m23RenderList();
  }

  // ---------- 交互 ----------
  function m23ReadStep1() {
    var r = m23Ensure(); var w = r.wiz; if (!w) return;
    var pos = document.getElementById('m23Pos'); if (pos) w.position = pos.value.trim();
    var g = document.querySelector('input[name="m23Gender"]:checked'); w.gender = g ? g.value : '';
    var et = document.querySelector('input[name="m23EmpType"]:checked'); if (et) w.employee_type = et.value;
    var pr = document.getElementById('m23TmpProject'); if (pr) w.temp.project = pr.value.trim();
    var dl = document.getElementById('m23TmpDeadline'); if (dl) w.temp.deadline = dl.value.trim();
    var mn = document.getElementById('m23TmpMentor'); if (mn) w.temp.mentor = mn.value.trim();
    var tk = document.getElementById('m23TmpTask'); if (tk) w.temp.task = tk.value.trim();
    for (var n = 1; n <= 3; n++) {
      var row = document.querySelector('[data-m23-chain="' + n + '"]'); if (!row) continue;
      var by = row.querySelector('[data-chain-by]'); var at = row.querySelector('[data-chain-at]'); var cb = row.querySelector('[data-chain-done]'); var nt = row.querySelector('[data-chain-note]');
      var nd = w.temp.chain[n - 1];
      nd.by = by ? by.value.trim() : ''; nd.at = at ? at.value : ''; nd.note = nt ? nt.value.trim() : '';
      nd.state = (cb && cb.checked) ? '已完成' : (nd.state === '退回' ? '退回' : '待办');
    }
  }
  function m23SyncStep2() {
    var r = m23Ensure(); var w = r.wiz; if (!w || !w.config) return;
    if (!w.config.position) w.config.position = w.position;
    if (!w.config.employee_type) w.config.employee_type = w.employee_type;
    if (!w.config.gender) w.config.gender = w.gender;
    document.querySelectorAll('.m23-person [data-pf]').forEach(function (el) {
      var pi = Number(el.dataset.pi); var pf = el.dataset.pf; var p = (w.config.people || [])[pi]; if (!p) return;
      p[pf] = el.value.trim ? el.value.trim() : el.value;
    });
    (w.config.people || []).forEach(function (p) { if (w.gender && !p.gender) p.gender = w.gender; });
  }
  async function m23Generate() {
    var r = m23Ensure(); var w = r.wiz; if (!w) return;
    m23ReadStep1();
    var errs = [];
    if (!w.position || w.position.length < 2 || w.position.length > 30) errs.push('请填写职位（2–30 字，不含 ·）');
    if (w.position.indexOf('·') >= 0) errs.push('职位不能包含「·」');
    if (!w.gender) errs.push('请选择性别（男 / 女）');
    if (w.employee_type === 'temp') {
      if (!w.temp.project) errs.push('请填写归属项目');
      if (!w.temp.deadline) errs.push('请填写期限（如 2027-01-31）');
      if (!w.temp.mentor) errs.push('请填写带教人/直属负责人');
      if (!w.temp.task) errs.push('请填写工作内容/任务清单');
      for (var n = 1; n <= 3; n++) {
        var nd = w.temp.chain[n - 1];
        if (!(nd.state === '已完成' && nd.by && nd.at)) { errs.push('请完成审批链 ' + n + ' ' + m23ChainNodes()[n - 1] + '（确认人＋时间＋勾选已完成）'); }
      }
    }
    if (errs.length) { w.errors = errs; render(); return; }
    r.busy = true;
    try {
      var body = { position: w.position, gender: w.gender, employee_type: w.employee_type, people_count: 1 };
      if (w.employee_type === 'temp') {
        body.temp = { project: w.temp.project, deadline: w.temp.deadline, mentor: w.temp.mentor, task: w.temp.task, approval_chain: w.temp.chain.map(function (x) { return Object.assign({}, x); }) };
      }
      var res = await api('/api/hr/requests/generate', { method: 'POST', body: body });
      w.config = JSON.parse(JSON.stringify(res.config || {}));
      w.generation = res.generation || (w.config && w.config.generation) || { mode: 'template', degraded: false, reason: '' };
      w.dedupe = res.dedupe || (w.config && w.config.dedupe) || { scope: 'platform', sources: [], warning: '' };
      w.config.position = w.position; w.config.gender = w.gender; w.config.employee_type = w.employee_type;
      w.config.generation = w.generation; w.config.dedupe = w.dedupe;
      if (w.employee_type === 'temp') {
        (w.config.people || []).forEach(function (p) {
          p.gender = p.gender || w.gender;
          p.temp = Object.assign({}, p.temp || {}, { project: w.temp.project, deadline: w.temp.deadline, mentor: w.temp.mentor, task: w.temp.task, approval_chain: w.temp.chain.map(function (x) { return Object.assign({}, x); }) });
        });
      } else {
        (w.config.people || []).forEach(function (p) { delete p.temp; if (!p.gender) p.gender = w.gender; });
      }
      w.step = 2; w.errors = [];
      r.busy = false; render();
    } catch (e) { r.busy = false; w.errors = [m23ErrText(e)]; render(); }
  }
  async function m23SaveDraft(silent) {
    var r = m23Ensure(); var w = r.wiz; if (!w || !w.config) return null;
    m23SyncStep2();
    var cfg = JSON.parse(JSON.stringify(w.config));
    cfg.position = w.position || cfg.position; cfg.gender = w.gender || cfg.gender; cfg.employee_type = w.employee_type || cfg.employee_type;
    var res;
    if (w.id && w.state && w.state !== '草稿') {
      try { res = await api('/api/hr/requests/' + encodeURIComponent(w.id), { method: 'PUT', body: { config_version: w.config_version, config: cfg } }); }
      catch (e) { if (silent) throw e; if (!r.listError) { /* noop */ } notify(m23ErrText(e), 3600); return null; }
    } else {
      res = await api('/api/hr/requests', { method: 'POST', body: { action: 'draft', config: cfg, id: w.id || '' } });
    }
    var req = res.request || res;
    w.id = req.id || w.id; w.config_version = req.config_version || w.config_version || 1; w.state = req.state || '草稿';
    w.config = cfg; w.fromLoad = false;
    return w;
  }
  async function m23OnDraftSave() {
    var r = m23Ensure(); if (r.busy) return; r.busy = true;
    try { await m23SaveDraft(false); notify('草稿已保存'); render(); }
    catch (e) { notify(m23ErrText(e), 3600); }
    r.busy = false;
  }
  function m23OpenRegenModal() {
    var r = m23Ensure(); r.modal = { kind: 'regen' };
    openModal(modalHead('重新生成方案？', '将按本地模板整体重新生成并覆盖当前已修改内容。') +
      '<div class="modal-body"><p class="card-note">重新生成后，Step2 的人选、职责、培训与考核题会按当前职位/性别/员工类型重出。</p></div>' +
      '<div class="modal-foot"><button type="button" class="btn" data-act="m23-modal-close">取消</button><button type="button" class="btn btn-primary" data-act="m23-regen-confirm">重新生成</button></div>', true);
  }
  function m23CloseModal() { var r = m23Ensure(); r.modal = null; closeModal(); }
  async function m23RegenConfirm() {
    var r = m23Ensure(); var w = r.wiz; if (!w) return;
    closeModal(); r.modal = null; w.errors = [];
    if (w.step !== 2) { render(); return; }
    // 重新按本地模板生成，覆盖已改内容
    w.step = 1; render();
    await m23Generate();
  }
  function m23AddPerson() {
    var r = m23Ensure(); var w = r.wiz; if (!w || !w.config) return;
    m23SyncStep2();
    var tpl = JSON.parse(JSON.stringify((w.config.people || [])[0] || {}));
    var n = (w.config.people || []).length + 1;
    var cn = ['一', '二', '三', '四', '五', '六'][n - 1] || String(n);
    tpl.seq = n; tpl.name = '新伙伴' + cn; tpl.alias = 'New' + ['A', 'B', 'C', 'D', 'E', 'F'][n - 1];
    tpl.gender = w.gender || tpl.gender || '男';
    if (w.employee_type === 'temp') tpl.temp = Object.assign({}, tpl.temp || {}, { approval_chain: w.temp.chain.map(function (x) { return Object.assign({}, x); }) });
    w.config.people = (w.config.people || []).concat([tpl]);
    render();
  }
  function m23DelPerson(i) {
    var r = m23Ensure(); var w = r.wiz; if (!w || !w.config) return;
    m23SyncStep2();
    if ((w.config.people || []).length <= 1) return;
    w.config.people.splice(i, 1);
    render();
  }
  async function m23OpenSubmitModal() {
    var r = m23Ensure(); var w = r.wiz; if (!w || !w.config) return;
    if (r.busy) return;
    r.busy = true;
    try {
      // 确保已存草稿/更新（拿到 id 与 config_version）
      if (!w.id) {
        var saved = await m23SaveDraft(true);
      } else if (w.step === 2) {
        await m23SaveDraft(true);
      }
    } catch (e) { r.busy = false; notify(m23ErrText(e), 3600); return; }
    r.busy = false;
    var people = (w.config && w.config.people) || [];
    var rows = people.map(function (p, i) {
      return '<label class="m23-confirm-row"><input type="checkbox" data-m23-confirm-pi="' + i + '"><span class="m23-confirm-main"><b>' + esc(p.name || '') + '</b> <span class="card-note">' + esc(p.alias || '') + ' · ' + esc(p.role || '') + ' · ' + esc(p.dept || '') + '</span></span></label>';
    }).join('');
    openModal(modalHead('确认配置单并提交 HRBP', '请逐人核对姓名与花名后勾选确认（默认不勾选；提交后进入待HRBP配置）。') +
      '<div class="modal-body"><div class="form-error" id="m23ConfirmErr" role="alert"></div><div class="m23-confirm-list">' + rows + '</div>' +
      (w.employee_type === 'temp' ? '<div class="card-note">临时员工：提交后审批链节点④「' + esc(bossLabel()) + '逐人确认」由系统按本次提交自动完成。</div>' : '') + '</div>' +
      '<div class="modal-foot"><button type="button" class="btn" data-act="m23-modal-close">取消</button><button type="button" class="btn btn-primary" id="m23ConfirmBtn" data-act="m23-confirm-submit" disabled>确认提交</button></div>', true);
    r.modal = { kind: 'confirm' };
  }
  function m23ConfirmModalChange() {
    var m = document.querySelector('#modalRoot .modal'); if (!m) return;
    var boxes = m.querySelectorAll('input[data-m23-confirm-pi]');
    var all = boxes.length > 0; boxes.forEach(function (b) { if (!b.checked) all = false; });
    var btn = m.querySelector('#m23ConfirmBtn'); if (btn) btn.disabled = !all;
  }
  async function m23ConfirmSubmit() {
    var r = m23Ensure(); var w = r.wiz; if (!w || !w.id || r.busy) return;
    var m = document.querySelector('#modalRoot .modal'); if (!m) return;
    var boxes = Array.prototype.slice.call(m.querySelectorAll('input[data-m23-confirm-pi]'));
    var all = boxes.length > 0 && boxes.every(function (b) { return b.checked; });
    var errBox = m.querySelector('#m23ConfirmErr');
    if (!all) { if (errBox) { errBox.textContent = '请逐人勾选确认全部人选'; errBox.classList.add('show'); } return; }
    var people = (w.config && w.config.people) || [];
    var confirmed = people.map(function (p) { return { name: p.name || '', alias: p.alias || '' }; });
    r.busy = true; var btn = m.querySelector('#m23ConfirmBtn'); if (btn) btn.disabled = true;
    try {
      await api('/api/hr/requests/' + encodeURIComponent(w.id) + '/confirm', { method: 'POST', body: { confirm: true, config_version: w.config_version, confirmed: confirmed } });
      r.busy = false; closeModal(); r.modal = null;
      notify('已提交给 HRBP 配置');
      location.hash = '#/boss/hr/recruit/' + encodeURIComponent(w.id);
    } catch (e) {
      r.busy = false; if (btn) btn.disabled = false;
      if (errBox) { errBox.textContent = m23ErrText(e); errBox.classList.add('show'); }
    }
  }
  function m23OpenCancelModal() {
    var r = m23Ensure(); var d = r.detail; if (!d) return;
    r.modal = { kind: 'cancel' };
    openModal(modalHead('取消招聘？', '取消后配置单标记为已取消，不能恢复；如 HRBP 已配置需线下知会。') +
      '<div class="modal-body"><div class="form-error" id="m23CancelErr" role="alert"></div><div class="field"><label for="m23CancelReason">取消原因（选填）</label><textarea class="textarea" id="m23CancelReason" rows="2" maxlength="200" placeholder="选填"></textarea></div></div>' +
      '<div class="modal-foot"><button type="button" class="btn" data-act="m23-modal-close">再想想</button><button type="button" class="btn btn-danger-solid" data-act="m23-cancel-confirm">确认取消招聘</button></div>', true);
  }
  async function m23CancelConfirm() {
    var r = m23Ensure(); var d = r.detail; if (!d || r.busy) return;
    var reasonEl = document.getElementById('m23CancelReason'); var reason = reasonEl ? reasonEl.value.trim() : '';
    r.busy = true;
    try {
      await api('/api/hr/requests/' + encodeURIComponent(d.id) + '/cancel', { method: 'POST', body: { confirm: true, reason: reason } });
      r.busy = false; closeModal(); r.modal = null; notify('配置单已取消');
      await reloadCurrent();
    } catch (e) {
      r.busy = false; var eb = document.getElementById('m23CancelErr'); if (eb) { eb.textContent = m23ErrText(e); eb.classList.add('show'); }
    }
  }
  async function m23OpenDetail(id) {
    var r = m23Ensure(); r.sub = 'detail'; r.id = id; r.detail = null; r.detailError = '';
    try { var res = await api('/api/hr/requests/' + encodeURIComponent(id)); r.detail = res.request; } catch (e) { r.detailError = m23ErrText(e); }
  }
  async function m23OpenEdit(id) {
    var r = m23Ensure(); r.id = id;
    try {
      var res = await api('/api/hr/requests/' + encodeURIComponent(id));
      r.wiz = m23WizardFromRequest(res.request);
      r.sub = 'new'; r.id = id;
      if (location.hash !== '#/boss/hr/recruit/new/' + encodeURIComponent(id)) { history.replaceState(null, '', '#/boss/hr/recruit/new/' + encodeURIComponent(id)); }
      render();
    } catch (e) { notify(m23ErrText(e), 3600); }
  }
  function m23Input(t) {
    var r = m23Ensure();
    if (t.matches && t.matches('.m23-person [data-pf]')) {
      var w = r.wiz; if (!w || !w.config) return;
      var pi = Number(t.dataset.pi); var pf = t.dataset.pf; var p = (w.config.people || [])[pi]; if (p) p[pf] = t.value;
      return;
    }
  }
  function m23Change(t) {
    if (t.matches && t.matches('input[name="m23EmpType"]')) {
      var r = m23Ensure(); var w = r.wiz; if (!w) return;
      m23ReadStep1(); render(); return;
    }
    if (t.matches && t.matches('input[data-m23-confirm-pi]')) { m23ConfirmModalChange(); return; }
  }

  boot();
})();
