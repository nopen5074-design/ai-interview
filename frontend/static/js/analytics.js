async function loadAnalytics() {
  try {
    const result = await api("/api/analytics");
    const rows = result.analytics;
    if (!rows.length) { document.querySelector("#analytics-empty").classList.remove("hidden"); return; }
    document.querySelector("#analytics-content").classList.remove("hidden");
    const labels = rows.map(r => r.date.slice(0,10));
    new Chart(document.querySelector("#score-chart"), {type:"line",data:{labels,datasets:[{label:"Overall score",data:rows.map(r=>r.total_score),borderColor:"#2588ff",backgroundColor:"#2588ff22",fill:true,tension:.35}]},options:{scales:{y:{min:0,max:10}}}});
    const relevance = rows.reduce((s,r)=>s+r.relevance,0)/rows.length;
    const clarity = rows.reduce((s,r)=>s+r.clarity,0)/rows.length;
    const completeness = rows.reduce((s,r)=>s+r.completeness,0)/rows.length;
    new Chart(document.querySelector("#skill-chart"), {type:"bar",data:{labels:["Relevance","Clarity","Completeness"],datasets:[{data:[relevance,clarity,completeness],backgroundColor:["#2588ff","#795cff","#22d3a7"]}]},options:{scales:{y:{min:0,max:10}}}});
    const weakest = [["Relevance",relevance],["Clarity",clarity],["Completeness",completeness]].sort((a,b)=>a[1]-b[1])[0];
    document.querySelector("#insights").innerHTML = `<p><b>Weakest area:</b> ${weakest[0]} (${weakest[1].toFixed(1)} / 10)</p><p><b>Strongest domain:</b> ${rows.sort((a,b)=>b.total_score-a.total_score)[0].domain}</p><p>Practise ${weakest[0].toLowerCase()} with structured, detailed answers.</p>`;
  } catch (error) { toast(error.message, true); }
}
loadAnalytics();
