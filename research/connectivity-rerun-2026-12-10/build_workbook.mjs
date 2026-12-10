import fs from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { Workbook, SpreadsheetFile } from '@oai/artifact-tool';

const out = fileURLToPath(new URL('../../outputs/connectivity-rerun-2026-12-10', import.meta.url));
const rows = JSON.parse(await fs.readFile(`${out}/site-comparison.json`, 'utf8'));
const summary = JSON.parse(await fs.readFile(`${out}/comparison-summary.json`, 'utf8'));
const samples = JSON.parse(await fs.readFile(`${out}/sample-audit.json`, 'utf8'));
const wb = Workbook.create();
const ink = '#173126', green = '#245849', pale = '#EAF2ED';
const asCell = v => v === '' || v === undefined ? null : v;

function base(name, title, last, count) {
  const sh = wb.worksheets.add(name);
  sh.showGridLines = false;
  sh.getRange(`A1:A${count+8}`).format.columnWidth = 2;
  sh.getRange(`B2:${last}${count+6}`).format.font = {name:'Helvetica Neue',size:10,color:ink};
  sh.getRange('B2').values = [[title]];
  sh.getRange('B2').format.font = {name:'Helvetica Neue',size:14,bold:true,color:green};
  sh.getRange('B3').values = [[name]];
  sh.getRange('B3').format.font = {name:'Helvetica Neue',size:10,italic:true,color:green};
  sh.getRange(`B2:${last}2`).format.borders = {bottom:{style:'thin',color:'#86A398'}};
  sh.freezePanes.freezeRows(6);
  return sh;
}

function table(sh, endCol, header, data, name) {
  sh.getRange(`B6:${endCol}6`).values = [header];
  sh.getRange('B7').write(data.map(row => row.map(asCell)));
  const lastRow = 6+data.length;
  const t = sh.tables.add(`B6:${endCol}${lastRow}`, true, name);
  t.style = 'TableStyleMedium2';
  t.showFilterButton = true;
  sh.getRange(`B6:${endCol}6`).format = {fill:green,font:{name:'Helvetica Neue',size:10,bold:true,color:'#FFFFFF'}};
  sh.getRange(`B7:${endCol}${lastRow}`).format.rowHeight = 27;
  return lastRow;
}

const main = base('Site comparison','District-wide connectivity grading, 10 December 2026','S',58);
main.getRange('B4').values = [[`${summary.policy_count} policies scored: ${summary.rerun_band_supported_grades} band-supported, ${summary.rerun_conservative_floor_grades} conservative floors, ${summary.rerun_point_proxy_grades} point proxy. ${summary.paired_rank_sites} paired ranks. A is highest.`]];
main.getRange('B5').values = [['Numbers such as 4.15 are site policy references in the B&NES draft Local Plan. Positive shift means earlier. Same-grade sites share a competition rank.']];
const mainHeader = ['Policy','Site','Council 2025','Map PDF p.','My grade','Full pos.','Council pos. calc.','My pos. calc.','Shift + earlier','Mean S46','Squares','Grade basis','Council gap','My grade gap','Boundary','2025 map relation','Peer bounds','Submitted grade'];
const mainData = rows.map(r => [r.policy,r.site,r.published_council_grade,r.council_source_pdf_page,r.my_grade_display,r.my_full_grade_position,r.council_position_calculated,r.my_paired_position_calculated,r.signed_shift_earlier_positive,r.raw_s46_mean,r.sampled_squares,r.my_grade_basis,r.missing_council_reason,r.missing_independent_reason,r.boundary_status,r['2025_to_2026_geometry'],r.peer_lower_bound === '' ? '' : `${r.peer_lower_bound} to ${r.peer_upper_bound}`,r.submitted_grade]);
table(main,'S',mainHeader,mainData,'ConnectivitySites');
for (const [col,width] of Object.entries({B:9,C:43,D:13,E:12,F:18,G:10,H:16,I:14,J:14,K:12,L:9,M:55,N:55,O:75,P:27,Q:35,R:20,S:15})) main.getRange(`${col}:${col}`).format.columnWidth = width;
main.getRange('K7:K64').format.numberFormat = '0.0';
main.getRange('J7:J64').format.numberFormat = '+0;-0;0';

const changes = base('Submitted vs rerun','Submitted workbook against this rerun','L',58);
changes.getRange('B4').values = [['The same 43 previously graded policies keep their letters and same-set positions. Six blanks gain band-supported letters, eight receive conservative floors, and 4.10 gets a point estimate.']];
const changeHeader = ['Policy','Site','Submitted grade','Rerun grade','Submitted peer order','Old common pos.','New common pos.','Shift + earlier','Mean change','Square change','Why result differs'];
const changeData = rows.slice().sort((a,b)=>Number(a.policy.split('.')[0])-Number(b.policy.split('.')[0]) || Number(a.policy.split('.')[1])-Number(b.policy.split('.')[1])).map(r => [r.policy,r.site,r.submitted_grade,r.my_grade_display,r.submitted_peer_order,r.submitted_common_grade_position,r.rerun_common_grade_position,r.common_position_change,r.raw_score_change,r.sampled_square_change,r.submitted_grade !== r.my_grade ? r.my_grade_basis : (r.missing_independent_reason || 'No grade or input change')]);
table(changes,'L',changeHeader,changeData,'SubmittedRerun');
for (const [col,width] of Object.entries({B:9,C:44,D:16,E:14,F:18,G:18,H:18,I:15,J:15,K:16,L:70})) changes.getRange(`${col}:${col}`).format.columnWidth = width;

const history = base('Site history','2025 options against September allocations','F',58);
history.getRange('B4').values = [['Map relations compare published polygons. A missing 2025 option polygon does not date when the site entered planning evidence. December modifications remain proposals.']];
table(history,'F',['Policy','Current site','2025 map feature','Geometry relation','Council match'],rows.slice().sort((a,b)=>Number(a.policy.split('.')[0])-Number(b.policy.split('.')[0]) || Number(a.policy.split('.')[1])-Number(b.policy.split('.')[1])).map(r=>[r.policy,r.site,r['2025_map_feature'],r['2025_to_2026_geometry'],r.council_match]),'SiteHistory');
for (const [col,width] of Object.entries({B:9,C:45,D:55,E:50,F:90})) history.getRange(`${col}:${col}`).format.columnWidth = width;

const audit = base('Sample audit','All 1,009 square samples, submitted vs rerun','H',1009);
audit.getRange('B4').values = [['Square IDs and raw S46 scores are unchanged. ONS classifications were added from neighbouring official Output Areas for 93 previously unclassified squares.']];
const sampleData = samples.map(r=>[r.policy,r.square_id,r.rerun_s46,r.submitted_s46,r.old_ruc,r.current_ruc,r.current_oa11cd]);
table(audit,'H',['Policy','Square ID','Rerun S46','Submitted S46','Old RUC','Current RUC','Current OA11CD'],sampleData,'SquareAudit');
for (const [col,width] of Object.entries({B:9,C:20,D:14,E:16,F:15,G:16,H:25})) audit.getRange(`${col}:${col}`).format.columnWidth = width;

const rules = base('Sources and rules','Method, evidence and rank rules','D',16);
rules.getRange('B4:D17').values = [
  ['Policy references','4.15 and similar numbers are site policy references from the B&NES draft Local Plan.',''],
  ['Current boundary','Council sitesv100 KMZ checked 10 December 2026; 57 numbered polygons. Policy 4.10 lacks one.',''],
  ['Current score','350 official DfT Overall S46 tiles and the Matrix checked 10 December; every payload matched 8 December.',''],
  ['ONS join','583 retained B&NES Output Areas match the current service. 28 neighbouring areas classify 93 formerly unknown samples.',''],
  ['Selection','100 m cell centres covered by a polygon. If none, greatest polygon overlap. Equal cell weight.',''],
  ['Grade','A is highest. Single-class site mean uses the DfT class Matrix. Mixed classes use mean cell positions.',''],
  ['Censored tails','Below 10 uses [0,10); at least 90 uses [90,100]. If the site interval crosses letters, the displayed grade is the conservative lower one and is marked floor.',''],
  ['Tie rule',summary.tie_rule,''],
  ['Paired ranks',summary.paired_rule,''],
  ['Council grade','Published 2025 option letter, with physical Options PDF page. Qualified crosswalk grades do not enter paired ranks.',''],
  ['Submitted comparison','The 25 October workbook has 43 independent letters. Same-set grade ranks use those same 43 policies on each side.',''],
  ['Policy 4.10','Four named masterplan reference points give illustrative C and mean S46 72.25. No full-site position or rank is assigned.',''],
  ['Latest Council stage','September Regulation 19 draft and December proposed modifications. No adopted numbered-boundary change established.',''],
  ['Limits','Grade/ordering measure connectivity only. They do not establish sewage, school, GP or transport capacity.',''],
];
rules.getRange('B:B').format.columnWidth = 25;
rules.getRange('C:C').format.columnWidth = 110;
rules.getRange('D:D').format.columnWidth = 3;
rules.getRange('B4:C17').format.wrapText = true;
rules.getRange('B4:C17').format.rowHeight = 37;
rules.getRange('B4:B17').format.font = {name:'Helvetica Neue',size:10,bold:true,color:green};

wb.recalculate();
const check = await wb.inspect({kind:'table',range:'Site comparison!B6:S10',include:'values',tableMaxRows:5,tableMaxCols:18,maxChars:3000});
console.log(check.ndjson);
const preview = await wb.render({sheetName:'Site comparison',range:'B2:L17',scale:1.4,format:'png'});
await fs.writeFile(`${out}/workbook-preview.png`,new Uint8Array(await preview.arrayBuffer()));
for (const [name,range,fileName] of [
  ['Submitted vs rerun','B2:L13','submitted-preview.png'],
  ['Site history','B2:F13','history-preview.png'],
  ['Sample audit','B2:H13','samples-preview.png'],
  ['Sources and rules','B2:C11','rules-preview.png'],
]) {
  const image = await wb.render({sheetName:name,range,scale:1.2,format:'png'});
  await fs.writeFile(`${out}/${fileName}`,new Uint8Array(await image.arrayBuffer()));
}
const file = await SpreadsheetFile.exportXlsx(wb);
await file.save(`${out}/Banes_connectivity_recalculated_10_December_2026.xlsx`);
console.log('Workbook exported');
