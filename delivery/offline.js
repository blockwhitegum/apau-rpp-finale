"use strict";
(() => {
  const $ = id => document.getElementById(id);
  const info = [
    ["把六张审听批注放回原带",5,"1:50"],
    ["和声歌手的换线返送",11,"5:39"],
    ["多一拍，少一拍",21,"6:56"],
    ["去杂音之前，先保护搓碟",6,"1:47"],
    ["双版锁画串剪",12,"4:24"],
    ["三路伴奏的现场交接",9,"4:25"]
  ];
  const roles = {
    input: ["答题包","交给答题者。解压后打开 index.html，提交工单要求的音频、清单和说明。"],
    listener: ["首听包","同一份首听包分别交给两位未见答案的听者。各自导出首听记录，交回前请勿讨论。"],
    evaluator: ["评阅包","含参考位置、评分器和私有证据。只交保管人，勿发给答题者或首听人。"]
  };
  const archives = window.APAU_ARCHIVES;
  const picks = document.querySelectorAll('input[name="role"]');
  let waves = new Map(), role = "input", busy = false;
  function status(message, failed = false) {
    $("status").textContent = message;
    $("status").classList.toggle("error", failed);
  }
  function freeze(value) {
    busy = value;
    for (const el of document.querySelectorAll("button, input")) el.disabled = value;
  }
  function label(t) {
    return "APAU-" + t.toUpperCase() + "-" + role + ".zip";
  }
  function draw() {
    document.body.dataset.role = role;
    $("rows").replaceChildren();
    $("help").textContent = roles[role][1];
    for (const [i,[name,count,duration]] of info.entries()) {
      const t = "r0" + (i+1);
      const key = role + "/" + t + ".zip";
      const row = document.createElement("div");
      row.className = "row";
      const size = archives ? Math.round(archives[key].bytes/1e6) + " MB" : "";
      row.innerHTML = '<span class="code">'+t.toUpperCase()+'</span><div class="work"><b>'+name+
        '</b><span class="meta">'+count+' 卷　·　'+duration+'　·　'+label(t)+'</span></div>'+
        '<div class="actions"><a href="apau_rpp_finale_v2/docs/prompts/'+t+'.html">题面</a>'+
        '<a href="apau_rpp_finale_v2/tasks/'+t+'/private/index.html">证据</a>'+
        '<button type="button" class="download" data-task="'+t+'">取'+roles[role][0]+' <small>'+size+' ↓</small></button></div>';
      const button = row.querySelector("button");
      button.setAttribute("aria-label", t.toUpperCase()+" 取"+roles[role][0]);
      button.addEventListener("click",() => save(t,key));
      $("rows").append(row);
    }
  }
  for (const radio of picks) radio.addEventListener("change",() => {
    if (radio.checked && !busy) {
      role=radio.value;
      draw();
      status(waves.size ? "已读取目录。请核对接收人和题号。" : "试听和阅读无需选择目录。取包时，页面将核对每份 ZIP 的 SHA-256。");
    }
  });
  $("select").addEventListener("click", () => $("choose").click());
  $("choose").addEventListener("change", () => {
    const input = $("choose");
    waves.clear();
    for (const file of input.files) {
      const parts = file.webkitRelativePath.split("/");
      if (parts[0]==="tasks" && /^r0[1-6]$/.test(parts[1]) && file.name.endsWith(".wav"))
        waves.set(parts.slice(1).join("/"),file);
    }
    input.value="";
    if (!waves.size) {
      status("没有找到六题录音。请选中解压后的 tasks 这一层文件夹。",true);
      return;
    }
    status("已在本机读取 "+waves.size+" 份音频文件。请选择角色和题号。");
  });
  function assemble(key) {
    if(!/^(input|listener|evaluator)\/r0[1-6]\.zip$/.test(key)) throw new Error("超出六题分发范围。");
    const parts=[];
    for (const part of archives[key].parts) {
      if (part.data) {
        const str=atob(part.data);
        const bytes=new Uint8Array(str.length);
        for (let k=0;k<str.length;k++) bytes[k]=str.charCodeAt(k);
        parts.push(bytes);
      } else if(part.wave) {
        const file=waves.get(part.wave);
        if (!file || file.size!==part.bytes) throw new Error("音频缺失或大小不符，检查 "+part.wave);
        parts.push(file);
      } else if(part.archive===key.replace("evaluator/","listener/") && key.startsWith("evaluator/")) {
        parts.push(assemble(part.archive));
      } else {
        throw new Error("分发索引有误，请重新解压。");
      }
    }
    const result=new Blob(parts,{type:"application/zip"});
    if (result.size!==archives[key].bytes) throw new Error("分包长度不符。");
    return result;
  }
  async function save(t,key) {
    if (busy) return;
    if (!archives) return status("缺少打包索引。请使用完整的保管人离线 ZIP。",true);
    if (!waves.size) {
      status("请先选择 apau_rpp_finale_v2 内的 tasks 文件夹，再点取包。",true);
      $("select").focus();
      return;
    }
    const filename=label(t);
    freeze(true);
    status("正在核对 "+filename+"，请暂时保持页面打开。");
    try {
      if (!window.crypto || !window.crypto.subtle) throw new Error("此浏览器无法在本机核对 SHA-256。");
      const blob=assemble(key);
      const sum=await crypto.subtle.digest("SHA-256",await blob.arrayBuffer());
      const actual=[...new Uint8Array(sum)].map(b=>b.toString(16).padStart(2,"0")).join("");
      if (actual!==archives[key].sha256) throw new Error("校验失败，已停止分发。请重新解压原包。");
      const href=URL.createObjectURL(blob);
      const a=document.createElement("a");
      a.href=href;a.download=filename;document.body.append(a);a.click();a.remove();
      setTimeout(()=>URL.revokeObjectURL(href),90000);
      status("SHA-256 一致，已请求浏览器保存 "+filename+"。请在浏览器下载记录中确认。");
    } catch (err) {
      status(err.message+" 也可使用总包内的 restore.py。",true);
    } finally {
      freeze(false);
    }
  }
  picks[0].checked=true;
  draw();
  if (!archives) {
    status("源码目录没有音频和分包索引。请下载保管人离线总包后完整解压。",true);
    freeze(true);
  }
})();
