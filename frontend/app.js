var API = "http://localhost:8000";
var users = [];

function $(id) {
  return document.getElementById(id);
}

function msg(el, text, ok) {
  el.textContent = text;
  el.className = ok ? "ok" : "bad";
}

function api(path, options) {
  options = options || {};
  return fetch(API + path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  }).then(function (res) {
    return res.json().then(function (data) {
      if (!res.ok) {
        var d = data.detail || JSON.stringify(data);
        throw new Error(d);
      }
      return data;
    });
  });
}

function fillUsers() {
  var a = $("prefUser");
  var b = $("sendUser");
  a.innerHTML = "";
  b.innerHTML = "";
  for (var i = 0; i < users.length; i++) {
    var u = users[i];
    var o1 = document.createElement("option");
    o1.value = u.id;
    o1.textContent = u.name;
    a.appendChild(o1);
    var o2 = document.createElement("option");
    o2.value = u.id;
    o2.textContent = u.name;
    b.appendChild(o2);
  }
}

function onUserChange() {
  var u = users.find(function (x) {
    return String(x.id) === $("sendUser").value;
  });
  if (!u) return;
  $("sendEmail").value = u.email;
  $("sendPhone").value = u.phone;
  $("sendDevice").value = u.device_token;
  loadPrefs();
}

function loadPrefs() {
  var uid = $("prefUser").value;
  var t = $("prefType").value;
  if (!uid) return;
  api("/preferences/" + uid).then(function (data) {
    var chans = data.preferences[t] || [];
    $("ch_email").checked = chans.indexOf("email") !== -1;
    $("ch_sms").checked = chans.indexOf("sms") !== -1;
    $("ch_push").checked = chans.indexOf("push") !== -1;
  });
}

$("savePref").onclick = function () {
  var chans = [];
  if ($("ch_email").checked) chans.push("email");
  if ($("ch_sms").checked) chans.push("sms");
  if ($("ch_push").checked) chans.push("push");
  api("/preferences", {
    method: "POST",
    body: JSON.stringify({
      user_id: Number($("prefUser").value),
      notification_type: $("prefType").value,
      channels: chans,
    }),
  })
    .then(function () {
      msg($("prefMsg"), "saved", true);
    })
    .catch(function (e) {
      msg($("prefMsg"), e.message, false);
    });
};

$("sendBtn").onclick = function () {
  var mode = "now";
  var radios = document.getElementsByName("mode");
  for (var i = 0; i < radios.length; i++) {
    if (radios[i].checked) mode = radios[i].value;
  }
  var payload = {
    user_id: Number($("sendUser").value),
    notification_type: $("sendType").value,
    email: $("sendEmail").value,
    phone: $("sendPhone").value,
    device_token: $("sendDevice").value,
    mode: mode,
    delay_seconds: Number($("delaySec").value || 0),
    scheduled_at: $("atTime").value ? new Date($("atTime").value).toISOString() : "",
  };
  api("/notifications", {
    method: "POST",
    body: JSON.stringify(payload),
  })
    .then(function (data) {
      msg($("sendMsg"), "queued id=" + data.id + " status=" + data.status, true);
      loadList();
    })
    .catch(function (e) {
      msg($("sendMsg"), e.message, false);
    });
};

function loadList() {
  api("/notifications").then(function (items) {
    var body = $("listBody");
    body.innerHTML = "";
    for (var i = 0; i < items.length; i++) {
      var n = items[i];
      var tr = document.createElement("tr");
      tr.innerHTML =
        "<td>" +
        n.id +
        "</td><td>" +
        n.notification_type +
        "</td><td>" +
        n.status +
        "</td><td>" +
        n.channels +
        "</td><td>" +
        n.scheduled_time +
        "</td><td><button data-id='" +
        n.id +
        "'>detail</button></td>";
      body.appendChild(tr);
    }
    var btns = body.getElementsByTagName("button");
    for (var j = 0; j < btns.length; j++) {
      btns[j].onclick = function () {
        openDetail(this.getAttribute("data-id"));
      };
    }
  });
}

function openDetail(id) {
  api("/notifications/" + id).then(function (n) {
    $("detail").style.display = "block";
    $("detailPre").textContent = JSON.stringify(n, null, 2);
  });
}

$("closeDetail").onclick = function () {
  $("detail").style.display = "none";
};

$("refreshBtn").onclick = loadList;
$("prefUser").onchange = loadPrefs;
$("prefType").onchange = loadPrefs;
$("sendUser").onchange = onUserChange;

api("/users")
  .then(function (data) {
    users = data;
    fillUsers();
    onUserChange();
    loadList();
  })
  .catch(function (e) {
    msg($("sendMsg"), "api not up yet: " + e.message, false);
  });
