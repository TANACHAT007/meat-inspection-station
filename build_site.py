"""Generates the static pages (python3 build_site.py). Data: downloads/bom.csv, modules.json."""
import csv, html, json, os
H = os.path.dirname(os.path.abspath(__file__))
E = html.escape
NAV = [('index.html', 'เครื่อง'), ('model.html', 'โมเดล 3 มิติ'), ('sim.html', 'จำลองการทำงาน'), ('how.html', 'การทำงาน'), ('build.html', 'สร้างเอง'), ('assembly.html', 'ประกอบ'), ('wiring.html', 'วงจร'), ('test.html', 'ทดสอบโปรแกรม'), ('learn.html', 'งานวิจัย'), ('judges.html', 'สำหรับกรรมการ')]
def page(fn, title, body, desc='', extra_head='', script=''):
    links = ''.join(f'<a href="{h}">{t}</a>' for h, t in NAV)
    out = f'''<!doctype html><html lang="th"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(title)}</title><meta name="description" content="{E(desc)}"><meta name="theme-color" content="#c2303f">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Anuphan:wght@400;500;600;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="site.css"><script src="site.js"></script>{extra_head}</head><body>
<nav><div class="wrap"><a class="brand" href="index.html"><span class="logo">🥩</span>Meat Inspection Station</a>
<div class="links" id="links">{links}<button class="tbtn" id="tbtn" aria-label="สลับโหมดมืด">◐</button></div><button class="mbtn" id="mbtn" aria-label="เมนู">☰</button></div></nav>
{body}
<footer><div class="wrap">โครงงานสถานีตรวจคุณภาพเนื้อวัวบนสายพาน · ออกแบบด้วย Fusion 360 · ภาพและโมเดล 3 มิติสร้างจากแบบ CAD ไม่ใช่ภาพถ่ายของจริง · ข้อมูลอัปเดต 18 พ.ย. 2569 · <a href="judges.html#limits" style="text-decoration:underline">ข้อจำกัด</a></div></footer>{script}</body></html>'''
    open(os.path.join(H, fn), 'w', encoding='utf-8').write(out)

IMP = '<script type="importmap">{"imports":{"three":"./vendor/three.module.min.js"}}</script>'
mods = json.load(open(os.path.join(H, 'modules.json'), encoding='utf-8'))

# ---------------------------------------------------------------- index
page('index.html', 'สถานีตรวจคุณภาพเนื้อวัวบนสายพาน', f'''
<header class="hero"><div class="wrap"><div>
<span class="kick">โครงงานสถานีตรวจเนื้อ · งบเป้าหมาย 4,500–6,000 บาท</span>
<h1>ตรวจคุณภาพเนื้อวัว<br>บนสายพานเล็ก ๆ</h1>
<p class="lead">แพ็กเนื้อเลื่อนเข้าอุโมงค์ปิดแสง หยุดถ่ายภาพ วัดไขมันแทรก สีเนื้อ และอ่านเซนเซอร์เสริม แล้วสรุปเป็นสถานะ ไม่ได้คัดแยกเนื้อ (โมดูลคัดแยกเป็นออปชัน)</p>
<div class="row"><a class="btn go" href="model.html">ดูโมเดล 3 มิติ →</a><a class="btn ghost" href="#demo">▶ คลิปแนะนำ</a><a class="btn ghost" href="build.html">สร้างเอง</a></div>
<div class="chips"><span class="chip">โปรไฟล์อะลูมิเนียม 2020</span><span class="chip">อะคริลิกตัดและเจาะเอง</span><span class="chip">พิมพ์ 3 มิติ PETG</span><span class="chip">ESP32 + กล้อง USB</span><span class="chip">มอเตอร์ DC + เอนโค้ดเดอร์</span></div>
</div><div class="v3d" id="hero3d"><div class="ld" id="ld">กำลังโหลดโมเดล 3 มิติ…</div><span class="hint">ลากเพื่อหมุน · ถ่างนิ้วเพื่อซูม</span></div></div></header>

<section id="demo"><div class="wrap"><h2>คลิปแนะนำ</h2><p class="sub">แนวตั้ง 53 วินาที พากย์ไทย (เสียงสังเคราะห์) ภาพในคลิปเป็นเรนเดอร์จากโมเดล</p>
<div class="vid"><video controls playsinline preload="metadata" poster="img/poster.jpg"><source src="demo.mp4" type="video/mp4"></video>
<div class="note"><b>หมายเหตุ</b> เครื่องนี้ยังเป็นแบบ CAD ที่ออกแบบให้ประกอบได้ ยังไม่ได้ประกอบและทดสอบกับมอเตอร์ กล้อง และเซนเซอร์จริง</div></div></div></section>

<section class="alt"><div class="wrap"><h2>จุดเด่น</h2><p class="sub">ออกแบบให้คนทั่วไปสร้างได้เอง ด้วยของที่หาซื้อในไทยและเครื่องพิมพ์ 3 มิติ</p>
<div class="grid">
<div class="card feat"><div class="ic">📸</div><h3>ถ่ายแบบควบคุมแสง</h3><p>อุโมงค์ปิดแสง ไฟขาว (และ NIR/UV ในชุด Plus) แผ่นอ้างอิงสีขาว/เทา 18% ในทุกภาพ</p></div>
<div class="card feat"><div class="ic">🥩</div><h3>วัด marbling และสีเนื้อ</h3><p>แยกไขมันจากกล้ามเนื้อด้วยสี Lab คำนวณ % ไขมันแทรก สี L*a*b* และอัตราส่วนสีน้ำตาล</p></div>
<div class="card feat"><div class="ic">🧪</div><h3>สัญญาณเสริม</h3><p>สเปกตรัมจุด AS7341 อุณหภูมิผิว MLX90614 แก๊ส MQ-137 และฟิล์มกะหล่ำม่วงบ่งชี้ความสด</p></div>
<div class="card feat"><div class="ic">🔧</div><h3>ถอดประกอบง่าย</h3><p>เสาร่องสอดแผ่นอะคริลิก ฝาแม่เหล็ก ตลับกล้องสไลด์ เสียบคอนเนคเตอร์ ไม่มีสายลอย</p></div>
<div class="card feat"><div class="ic">🎯</div><h3>หยุดแม่นด้วยเอนโค้ดเดอร์</h3><p>มอเตอร์ DC เกียร์ฉาก + BTS7960 (IBT-2) ลูปตำแหน่ง 1 kHz บน ESP32</p></div>
<div class="card feat"><div class="ic">💸</div><h3>งบประหยัด</h3><p>อะคริลิกแผ่นเต็มตัดเอง ชิ้นส่วนพิมพ์เอง ไม่กัด PCB ใช้บอร์ดสำเร็จรูป</p></div></div></div></section>

<section><div class="wrap"><h2>ภาพจากแบบ</h2><p class="sub">เรนเดอร์จาก Fusion 360</p><div class="grid">
<div class="card"><img src="img/cu_meatpack.jpg" alt="" loading="lazy"><div class="b"><h3>แพ็กเนื้อวัว</h3><p>ถาดโฟม 65×90 มม. แผ่นซับ สเต็ก ฟิล์ม สติกเกอร์ ขนาดตามมุมมองกล้อง</p></div></div>
<div class="card"><img src="img/cu_tunnel_open.jpg" alt="" loading="lazy"><div class="b"><h3>อุโมงค์ปิดแสง</h3><p>เสาพิมพ์มีร่องสอดแผ่นอะคริลิกดำ ตลับกล้องหางเหยี่ยว</p></div></div>
<div class="card"><img src="img/cu_drive.jpg" alt="" loading="lazy"><div class="b"><h3>ชุดขับ</h3><p>มอเตอร์ DC เกียร์ฉาก เอนโค้ดเดอร์ รางไวร์ดักท์ 20×20</p></div></div>
<div class="card"><img src="img/cu_controller.jpg" alt="" loading="lazy"><div class="b"><h3>กล่องควบคุม</h3><p>อะคริลิกใส เสาพิมพ์ แผงสอดร่อง ฝาแม่เหล็ก</p></div></div>
<div class="card"><img src="img/cu_mains.jpg" alt="" loading="lazy"><div class="b"><h3>ไฟเข้าเครื่อง</h3><p>ช่อง IEC C14 มีฟิวส์+สวิตช์ สาย AC ปลั๊กไทย</p></div></div>
<div class="card"><img src="img/cu_blocks.jpg" alt="" loading="lazy"><div class="b"><h3>ลูกกลิ้งและแท่นลูกปืน</h3><p>ลูกกลิ้งพิมพ์ 608ZZ ยึดบนรางด้วย M5 + T-nut</p></div></div></div></div></section>

<section class="alt"><div class="wrap"><h2>ตัวเลขหลักของแบบ</h2><p class="sub">จากแบบ CAD ปัจจุบัน (ค่าบางส่วนเป็นประมาณ ดูหน้า "สำหรับกรรมการ")</p><div class="kpi">
<div><b>485×162</b><span>มม. ขนาดโครง (โหมด COMPACT)</span></div><div><b>≈ 120</b><span>มม. ความสูงผิวสายพานจากโต๊ะ</span></div><div><b>≈ 0.84</b><span>กก. PETG · ≈ 45 ชม. พิมพ์</span></div><div><b>≈ 6,300</b><span>บาท งบแกนหลัก (ประมาณ)</span></div><div><b>≤ 65</b><span>มม. ขนาดชิ้นเนื้อตามแนวสายพาน</span></div></div></div></section>
''', 'แบบสถานีตรวจคุณภาพเนื้อวัวบนสายพานขนาดเล็ก พร้อมโมเดล 3 มิติ BOM และไฟล์พิมพ์',
 IMP, '<script type="module">import{mount}from"./viewer3d.js";mount(document.getElementById("hero3d"),{auto:true}).then(()=>document.getElementById("ld").remove()).catch(()=>{document.getElementById("ld").textContent="โหลดโมเดล 3 มิติไม่ได้ ลองรีเฟรช หรือดูภาพด้านล่าง"})</script>')

# ---------------------------------------------------------------- model
mlist = ''.join(f'<label><input type="checkbox" data-k="{m["key"]}" checked>{E(m["th"])}<small>{m["tris"]//1000}k</small></label>' for m in mods if m['tris'])
page('model.html', 'โมเดล 3 มิติ — สถานีตรวจเนื้อ', f'''
<section style="padding-top:30px"><div class="wrap"><h2>โมเดล 3 มิติ</h2><p class="sub">แปลงจากไฟล์ STEP ของ Fusion 360 ลากเพื่อหมุน เลื่อนล้อเมาส์เพื่อซูม ติ๊กเพื่อซ่อน/แสดงแต่ละส่วน</p>
<div class="split"><div class="mods" id="mods"><b style="padding:6px 10px;display:block">ส่วนประกอบ</b>{mlist}
<div style="padding:8px 10px;border-top:1px solid var(--line)"><b style="font-size:14px">โปร่งใส (มองทะลุ)</b>
<label style="padding:6px 0"><input type="checkbox" id="xt">อุโมงค์ปิดแสง</label><label style="padding:6px 0"><input type="checkbox" id="xc">กล่องควบคุม</label><label style="padding:6px 0"><input type="checkbox" id="xa">ทั้งหมด (X-ray)</label></div>
<div style="padding:8px 10px"><button class="btn ghost" id="solo" style="padding:8px 14px;font-size:14px">แสดงทั้งหมด</button></div>
<div style="padding:8px 10px;font-size:13px;color:var(--muted)">แผ่นอะคริลิกโปร่งใส · ชิ้นส่วนบางตัว (E-stop, ช่อง C14, PSU, ไดรเวอร์) เป็นรูปทรงทั่วไป ยังไม่ปรับตามสินค้าจริง</div></div>
<div class="v3d tall" id="v"><div class="ld" id="ld">กำลังโหลดโมเดล 3 มิติ (6.6 MB)…</div></div></div>
<p style="margin-top:14px"><a class="btn ghost" href="downloads/assembly.step" download>ดาวน์โหลด STEP (8 MB)</a></p></div></section>''',
 '', IMP, '''<script type="module">import{mount}from"./viewer3d.js";const ld=document.getElementById("ld");
mount(document.getElementById("v"),{auto:false,onProgress:p=>ld.textContent="กำลังโหลด "+Math.round(p*100)+"%"}).then(v=>{ld.remove();
document.querySelectorAll("#mods input").forEach(i=>i.onchange=()=>v.setVisible(i.dataset.k,i.checked));
const xr=(keys,on)=>keys.forEach(k=>v.setOpacity(k,on?0.14:1));
document.getElementById("xt").onchange=e=>xr(["tunnel"],e.target.checked);document.getElementById("xc").onchange=e=>xr(["control"],e.target.checked);
document.getElementById("xa").onchange=e=>{xr(["frame","conveyor","drive","tunnel","sensing","control"],e.target.checked);document.getElementById("xt").checked=document.getElementById("xc").checked=e.target.checked};
document.getElementById("solo").onclick=()=>document.querySelectorAll("#mods input").forEach(i=>{i.checked=true;v.setVisible(i.dataset.k,true)})}).catch(()=>ld.textContent="โหลดโมเดลไม่ได้ ลองรีเฟรช")</script>''')

# ---------------------------------------------------------------- how
page('how.html', 'หลักการทำงาน', '''
<section style="padding-top:30px"><div class="wrap"><h2>หลักการทำงาน (stop-and-capture)</h2><p class="sub">ESP32 คุมสายพานด้วยตำแหน่งจากเอนโค้ดเดอร์ ส่วนโปรแกรมบนคอมพิวเตอร์ถ่ายภาพและวิเคราะห์</p>
<ol class="steps">
<li><b>วางแพ็ก</b> โฟโต้เซนเซอร์ E18-D80NK ตรวจพบถาด</li>
<li><b>เดินเข้ากล้อง</b> สายพานเดินระยะที่ตั้งไว้ (ปรับด้วย <code>DIST</code>) จนถาดหยุดกลางภาพกล้องในอุโมงค์</li>
<li><b>ถ่ายภาพ</b> ไฟขาว (และ NIR 850 / UV 365 ในชุด Plus) ติดทีละแบบ กล้องถ่ายพร้อมแผ่นสีอ้างอิง</li>
<li><b>วิเคราะห์ภาพ</b> แปลงเป็นแสงเชิงเส้น ปรับด้วยการ์ดเทา 18% แยกเนื้อด้วย Lab แยกไขมันด้วย Otsu บนแกน a* คำนวณ % marbling สี L*a*b* อัตราส่วนสีน้ำตาล</li>
<li><b>อ่านเซนเซอร์</b> เลื่อนถาดไปใต้ AS7341 / MLX90614 / MQ-137 รอ 1.2 วินาที</li>
<li><b>สรุปผล</b> สถานะ ok / watch / alarm (กฎเริ่มต้น ต้องปรับเทียบ) บันทึก CSV และภาพ annotated แล้วปล่อยถาดออก</li></ol>
<h2 style="margin-top:44px">ฮาร์ดแวร์ → ขา ESP32</h2><div class="tw"><table>
<tr><th>ขา</th><th>ใช้ทำ</th><th>หมายเหตุ</th></tr>
<tr><td>26 / 27</td><td>BTS7960 RPWM / LPWM</td><td>PWM 20 kHz</td></tr><tr><td>13 / 14</td><td>Encoder A / B</td><td>จ่ายไฟ encoder 3.3 V</td></tr>
<tr><td>34</td><td>โฟโต้เซนเซอร์</td><td>NPN + pull-up 10k</td></tr><tr><td>32</td><td>ปุ่ม START</td><td>ต่อลง GND</td></tr><tr><td>33</td><td>ESTOP_OK</td><td>อ่านราง 12 V ผ่านตัวแบ่งแรงดัน</td></tr>
<tr><td>16</td><td>รีเลย์ 1 ช่อง ไฟขาว</td><td>เปิด/ปิดเท่านั้น (active-LOW)</td></tr><tr><td>17 / 18</td><td>MOSFET ไฟ NIR / UV (ชุด Plus)</td><td>PWM 5 kHz</td></tr><tr><td>21 / 22</td><td>I²C: AS7341 + MLX90614</td><td></td></tr><tr><td>35</td><td>MQ-137 (AO)</td><td>ต้องมีตัวแบ่ง 10k/20k</td></tr></table></div>
<p class="sub" style="margin-top:14px">E-stop ตัดไฟ 12 V แบบฮาร์ดแวร์เท่านั้น ไม่ใช่ฟังก์ชันความปลอดภัยที่รับรอง ไฟบ้านอยู่ในกล่อง A เท่านั้น ให้ช่างไฟตรวจ</p>
<div class="note ok"><b>สถานะซอฟต์แวร์</b> firmware คอมไพล์ผ่านบน ESP32 core 3.3.12 (ใช้แฟลช 26%) และโปรแกรม Python ผ่าน unit test 5 ข้อบนภาพสังเคราะห์ <b>ยังไม่ได้ทดสอบกับฮาร์ดแวร์จริง</b></div></div></section>''', 'หลักการทำงานของสถานีตรวจเนื้อ')

# ---------------------------------------------------------------- build (BOM)
rows = list(csv.DictReader(open(os.path.join(H, 'downloads', 'bom.csv'), encoding='utf-8-sig')))
tot = {}
trs = ''
for r in rows:
    t = r['Tier']; v = float(r['Total THB'] or 0); tot[t] = tot.get(t, 0) + v
    pill = {'core': 'g', 'plus': 'y', 'sort': 'r'}.get(t, '')
    lnk = f' <a href="{E(r["Shopee"])}" target="_blank" rel="noopener" style="color:var(--sky)">Shopee</a>' if r['Shopee'] else ''
    trs += f'<tr><td>{r["#"]}</td><td><span class="pill {pill}">{t}</span></td><td>{E(r["Group"])}</td><td><b>{E(r["Item"])}</b><br><span style="color:var(--muted);font-size:13px">{E(r["Spec"])}</span></td><td>{E(r["Qty"])}</td><td>{E(r["Unit THB (est.)"])}</td><td>{E(r["Total THB"])}</td><td>{lnk}</td></tr>'
page('build.html', 'สร้างเอง — BOM และไฟล์', f'''
<section style="padding-top:30px"><div class="wrap"><h2>ไฟล์สำหรับสร้างเอง</h2><p class="sub">ไฟล์พิมพ์ 3 มิติ แบบตัดอะคริลิก STEP โปรแกรมและเฟิร์มแวร์</p>
<div class="dl"><a href="downloads/print_stl_petg.zip"><b>⬇ STL พิมพ์ PETG</b><span>84 ชิ้น · 4.5 MB · รวมคู่มือพิมพ์</span></a>
<a href="downloads/acrylic_dxf.zip"><b>⬇ DXF แผ่นอะคริลิก</b><span>18 ชิ้น + ใบรายการตัด/เจาะด้วยมือ</span></a>
<a href="downloads/assembly.step"><b>⬇ STEP ทั้งชุด</b><span>8 MB</span></a>
<a href="downloads/bom.csv"><b>⬇ BOM (CSV)</b><span>52 รายการ</span></a>
<a href="downloads/meat_station.ino"><b>⬇ Firmware ESP32</b><span>Arduino · meat_station.ino</span></a>
<a href="downloads/host_python.zip"><b>⬇ โปรแกรมวิเคราะห์ภาพ</b><span>Python + OpenCV + unit test</span></a></div>
<h2 style="margin-top:46px">วิธีสร้างโดยย่อ</h2>
<ol class="steps"><li>ตัดโปรไฟล์ 2020 ตามรายการ (ขา 86×4, ราง 445×4, คาน 122×3 มม.) ประกอบด้วยฉากมุมหล่อและ T-nut</li>
<li>พิมพ์ชิ้นส่วน PETG ฝังเกลียวทองเหลืองด้วยหัวแร้ง (เฉพาะในชิ้นพิมพ์)</li>
<li>ซื้ออะคริลิกแผ่นเต็ม ตัดและเจาะเองตามใบรายการ (ขีดด้วยคัตเตอร์อะคริลิกแล้วหัก เจาะด้วยดอกสำหรับพลาสติก) ทาบชิ้นพิมพ์แล้วเจาะรูที่ต้องตรงกัน</li>
<li>ประกอบสายพาน ลูกกลิ้ง ตุ๊กตาลูกปืน 608ZZ และชุดมอเตอร์ ตั้งแรงตึงสายพาน</li>
<li>ประกอบอุโมงค์ ตลับกล้อง ไฟ และกล่องควบคุม ต่อสายตามขาที่ระบุ ให้ช่างไฟตรวจงานไฟบ้าน</li>
<li>อัปโหลด firmware ปรับเทียบ counts/มม. จูน PID ตั้งโฟกัสกล้อง และเก็บภาพเนื้อจริงเพื่อตั้งเกณฑ์</li></ol>
<h2 style="margin-top:46px">รายการอุปกรณ์ (BOM)</h2><p class="sub">ราคาเป็นราคาประมาณ ไม่ใช่ใบเสนอราคา (ยืนยันแล้วเฉพาะเว็บแคม C270 และเส้นพลาสติก 350 บาท/ม้วน) ลิงก์เป็นหน้าค้นหา</p>
<div class="kpi" style="margin-bottom:16px"><div><b>≈ {tot.get("core",0):,.0f}</b><span>บาท แกนหลัก (core) · ≈ 6,070 ถ้ามีเครื่องมือตัดเจาะแล้ว</span></div><div><b>+ {tot.get("plus",0):,.0f}</b><span>บาท ชุด Plus</span></div><div><b>+ {tot.get("sort",0):,.0f}</b><span>บาท โมดูลคัดแยก (ออปชัน)</span></div></div>
<div class="tw"><table><tr><th>#</th><th>ชุด</th><th>กลุ่ม</th><th>รายการ</th><th>จำนวน</th><th>ราคา/หน่วย</th><th>รวม</th><th></th></tr>{trs}</table></div>
<p class="sub" style="margin-top:12px">ตารางนี้เป็นราคาประมาณตอนออกแบบ ส่วนที่สั่งจริง ณ 17 พ.ย. 2569 รวมประมาณ 6,400–6,700 บาท (รวมเซนเซอร์ Plus ≈ 1,100) ดูรายการจริงใน <a href="downloads/lists_buy_and_print.pdf">PDF รายการอุปกรณ์และพาร์ทพิมพ์</a> · ที่ซื้อต่างจากแบบ: ขาโปรไฟล์ตัดจาก 100 เหลือ 86 มม. · LED 4000 K · heat-set M4 ยาว 6 มม.</p></div></section>''', 'BOM ไฟล์พิมพ์ DXF และวิธีสร้างสถานีตรวจเนื้อ')

# ---------------------------------------------------------------- learn
page('learn.html', 'งานวิจัยที่ใช้ — ตรวจคุณภาพเนื้อ', '''
<section style="padding-top:30px"><div class="wrap"><h2>วิธีตรวจคุณภาพเนื้อแบบใหม่ ๆ ที่ค้นมา</h2><p class="sub">ค้นเมื่อ 4 พ.ย. 2569 อ่านจากบทคัดย่อและหน้าสรุปเท่านั้น ยังไม่ได้อ่านฉบับเต็ม ตัวเลขความแม่นยำมาจากคนละชุดข้อมูล เทียบกันตรง ๆ ไม่ได้ และยังไม่ได้ทดสอบกับเนื้อของโครงงานนี้</p>
<div class="tw"><table><tr><th>วิธี</th><th>ต้นทุน</th><th>การตัดสินใจ</th></tr>
<tr><td>Multi-waveband LED + กล้องธรรมดา (Applied Sciences 2019)</td><td>ต่ำ</td><td><span class="pill g">เลือก</span> ไฟขาว + NIR 850 + UV 365</td></tr>
<tr><td>เซนเซอร์สเปกตรัม AS7341 (Biosensors 2022 เนื้อหมู)</td><td>ต่ำ</td><td><span class="pill g">เลือก</span> เก็บเป็น feature ต้องสร้าง calibration เอง</td></tr>
<tr><td>ฟิล์ม/อาร์เรย์สี (colorimetric) อ่านด้วยกล้อง</td><td>ต่ำมาก</td><td><span class="pill g">เลือก</span> ฟิล์มกะหล่ำม่วง ให้ค่าสีเท่านั้น</td></tr>
<tr><td>Computer vision สี + marbling (MSENet, SegFormer, YOLOv8)</td><td>ต่ำ</td><td><span class="pill g">เลือก</span> ใช้วิธีดั้งเดิม (Lab + Otsu) ก่อน แล้วค่อยต่อยอด</td></tr>
<tr><td>Thermal IR จุดเดียว MLX90614</td><td>ต่ำ</td><td><span class="pill g">เลือก</span> อุณหภูมิผิว</td></tr>
<tr><td>แก๊ส MQ-137 / e-nose</td><td>ต่ำ</td><td><span class="pill y">ทดลอง</span> ไวต่อชื้นและอุณหภูมิ ต้องปรับเทียบ</td></tr>
<tr><td>Structured-illumination (SIRI)</td><td>กลาง</td><td><span class="pill y">ต่อยอด</span> เกินงบ</td></tr>
<tr><td>Electrical impedance (EIS)</td><td>กลาง</td><td><span class="pill y">ต่อยอด</span> ต้องแตะเนื้อ</td></tr>
<tr><td>Hyperspectral imaging (HSI)</td><td>สูงมาก</td><td><span class="pill r">ไม่ใช้</span> เกินงบ</td></tr>
<tr><td>Raman / NIRS / Terahertz</td><td>สูง</td><td><span class="pill r">ไม่ใช้</span> เกินงบ</td></tr></table></div>
<h2 style="margin-top:44px">ตัวชี้วัดต่อแพ็กที่เครื่องรายงาน</h2><ol class="steps"><li><b>Marbling %</b> พื้นที่ไขมัน ÷ พื้นที่กล้ามเนื้อ และเกรด 3 ระดับ (ยังไม่ validate)</li><li><b>สีเนื้อ L*a*b*</b> จากภาพโพลาไรซ์ไขว้และแผ่นอ้างอิง</li><li><b>ดัชนีสีฟิล์มกะหล่ำ</b> ตารางสี→สถานะต้องปรับเทียบเอง</li><li><b>สเปกตรัม 11 ช่อง + ภาพ NIR/UV</b> เก็บเป็น feature สำหรับโมเดล</li><li><b>อุณหภูมิผิว + แนวโน้มแก๊ส NH₃</b></li><li><b>สถานะรวม</b> ok / watch / alarm ไม่ใช่การรับรองความปลอดภัยอาหาร</li></ol>
<div class="note" style="margin-top:20px"><b>ข้อควรระวังจากงานวิจัย</b> Computer vision ทำนาย pH ได้ไม่ดี (R² ≈ 0.32) จึงไม่รายงาน pH ตัวเลขของ HSI/สเปกตรัมมาจากเครื่องห้องแล็บที่ปรับเทียบกับ TVB-N เซนเซอร์ราคาถูกของโครงงานต้องสร้างการปรับเทียบเอง</div>
<h2 style="margin-top:44px">แหล่งอ้างอิง</h2><p class="sub">บทคัดย่อ/หน้าสรุป</p><ul style="color:var(--muted)">
<li><a style="text-decoration:underline" href="https://pmc.ncbi.nlm.nih.gov/articles/PMC12681067/" target="_blank" rel="noopener">รีวิว HSI (PMC12681067)</a></li>
<li><a style="text-decoration:underline" href="https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9688451/" target="_blank" rel="noopener">AS7341 ความสดเนื้อหมู (Biosensors 2022)</a></li>
<li><a style="text-decoration:underline" href="https://www.ncbi.nlm.nih.gov/pmc/articles/PMC11731488/" target="_blank" rel="noopener">Colorimetric/fluorescent arrays</a></li>
<li><a style="text-decoration:underline" href="https://agris.fao.org/search/zh/records/64747d4b2d3f560f80afa255" target="_blank" rel="noopener">Multi-waveband LED (Applied Sciences 2019)</a></li></ul>
</div></section>''', 'งานวิจัยวิธีตรวจคุณภาพเนื้อแบบใหม่ที่ใช้กับโครงงาน')

# ---------------------------------------------------------------- judges
page('judges.html', 'สำหรับกรรมการ', '''
<section style="padding-top:30px"><div class="wrap"><h2>สำหรับกรรมการ</h2><p class="sub">สรุปว่าโครงงานทำอะไร อะไรทำเสร็จแล้ว และอะไรยังไม่ได้พิสูจน์</p>
<div class="kpi"><div><b>ออกแบบแล้ว</b><span>CAD ครบ 120 รายการยึด ชนกัน 4 จุดจิ๋ว ≤ 22 มม.³</span></div><div><b>เขียนแล้ว</b><span>firmware + โปรแกรมภาพ ผ่านการทดสอบเชิงโค้ด</span></div><div><b>ยังไม่ได้</b><span>ประกอบ ทดสอบกับของจริง และ validate เกรด</span></div></div>
<h2 style="margin-top:40px">คำถามที่คาดว่าจะถูกถาม</h2>
<details><summary>ต่างจากเครื่องคัดเกรดเนื้อทั่วไปอย่างไร</summary><p>เป็นสถานีตรวจราคาประหยัดที่สร้างเองได้ (เป้า 4,500–6,000 บาท) ใช้กล้องธรรมดา ไฟหลายช่วงคลื่น และเซนเซอร์ราคาถูกร่วมกัน ไม่ได้อ้างว่าแม่นเท่าเครื่องอุตสาหกรรม</p></details>
<details><summary>ความแม่นยำเท่าไร</summary><p>ยังไม่มีตัวเลข เกณฑ์ marbling และสถานะเป็นค่าตั้งต้น (USER_UNVALIDATED) ต้องเก็บภาพเนื้อจริงอย่างน้อย 100 ถาดต่อเกรดพร้อมค่าอ้างอิงจากผู้เชี่ยวชาญก่อน การทดสอบที่ทำแล้วใช้ภาพสังเคราะห์ที่รู้ค่าจริง ซึ่งตรวจได้แค่ว่าโค้ดทำงาน</p></details>
<details><summary>ตรวจความสดหรือความปลอดภัยของอาหารได้ไหม</summary><p>ไม่รับรอง เครื่องรายงานสัญญาณช่วยคัดกรอง (สี อุณหภูมิผิว ก๊าซ ฟิล์มสี) งานวิจัยชี้ว่าการทำนาย pH จากภาพทำได้ไม่ดี จึงไม่รายงาน pH</p></details>
<details><summary>ทำไมขนาดแพ็กเล็ก</summary><p>มุมมองกล้อง 16:9 ตามแนวสายพานราว 74 มม. ชิ้นเนื้อควรไม่เกิน ~65 มม. ถ้าใหญ่กว่า โปรแกรมจะติดธง clipped_by_frame</p></details>
<details><summary>ความปลอดภัยทางไฟฟ้า</summary><p>ไฟบ้านเข้าทางช่อง C14 ที่มีฟิวส์และสวิตช์ อยู่ในกล่อง A เท่านั้น ส่วนอื่นเป็น 12 V และ 5 V ต้องให้ช่างไฟตรวจงานเดินสาย E-stop เป็นการตัดไฟฮาร์ดแวร์ ไม่ใช่ระบบความปลอดภัยที่รับรอง</p></details>
<details><summary>งบประมาณจริงเท่าไร</summary><p>ที่สั่งจริงรวมประมาณ 6,400–6,700 บาท (รวมเซนเซอร์ Plus ≈ 1,100 บาท) ไม่รวมค่าสายพานสั่งทำและค่าตัดเลเซอร์ที่ยังไม่ทราบราคาจริง เป็นราคาในตะกร้า ไม่ใช่ใบเสร็จ ดูหน้า "สร้างเอง"</p></details>
<h2 id="limits" style="margin-top:40px">ข้อจำกัดที่ต้องรู้</h2>
<div class="note"><p><b>ภาพและโมเดล 3 มิติ</b> สร้างจากแบบ CAD ไม่ใช่เครื่องจริง</p><p><b>ส่วนประกอบทั่วไป</b> E-stop ช่อง C14 PSU ไดรเวอร์ มอเตอร์ ใช้ขนาดจากข้อมูลผู้ขายหรือรูปทรงมาตรฐาน ต้องวัดของจริงก่อนพิมพ์ขายึดและเจาะ</p><p><b>ยังไม่ได้ทดสอบ</b> PID ต้องจูน ปรับเทียบ counts/มม. ตั้งโฟกัสกล้องที่ ~15 ซม. เว็บแคมส่วนใหญ่มีฟิลเตอร์ตัด IR ทำให้แถบ NIR 850 มืด ต้องใช้กล้องที่ไม่มี IR-cut</p><p><b>เสียงพากย์ในคลิป</b> เป็นเสียงสังเคราะห์</p></div>
</div></section>''', 'สรุปโครงงานสำหรับกรรมการ: สิ่งที่ทำแล้ว ความแม่นยำ และข้อจำกัด')

# ---------------------------------------------------------------- sim
page('sim.html', 'จำลองการทำงาน — สถานีตรวจเนื้อ', """
<section style="padding-top:30px"><div class="wrap"><h2>จำลองการทำงาน</h2><p class="sub">แพ็กเนื้อวิ่งเข้าอุโมงค์ หยุดใต้กล้อง หยุดใต้เซนเซอร์ แล้วออกจากสายพาน ตามลำดับที่ firmware ตั้งไว้ (FEED → TO_CAM → AT_CAM → TO_SEN → AT_SEN → CLEAR)</p>
<div class="split" style="grid-template-columns:1fr 300px">
<div class="v3d tall" id="v"><div class="ld" id="ld">กำลังโหลดโมเดล 3 มิติ…</div>
<div id="hud" style="position:absolute;right:10px;top:10px;background:color-mix(in srgb,var(--panel) 90%,transparent);border:1px solid var(--line);border-radius:14px;padding:10px 14px;font-size:13px;min-width:190px;display:none"></div></div>
<div class="mods"><b style="padding:6px 10px;display:block">ขั้นตอน</b><div id="stp"></div>
<div style="padding:8px 10px;display:flex;gap:8px;flex-wrap:wrap"><button class="btn go" id="pp" style="padding:8px 16px;font-size:14px">⏸ หยุด</button><button class="btn ghost" id="sp" style="padding:8px 16px;font-size:14px">เร็ว ×1</button></div>
<div style="padding:4px 10px"><label style="padding:4px 0"><input type="checkbox" id="xt" checked>มองทะลุอุโมงค์</label><label style="padding:4px 0"><input type="checkbox" id="xc">มองทะลุกล่องควบคุม</label></div>
<div style="padding:8px 10px;font-size:12.5px;color:var(--muted)">ค่าที่แสดงเป็น <b>ตัวอย่างจำลอง</b> ไม่ใช่ผลวัดจริง การเคลื่อนที่จำลองจากลำดับในเฟิร์มแวร์ ไม่ใช่ข้อมูลจากเครื่องจริง</div></div></div></div></section>""",
 '', IMP, r"""<script type="module">import{mount}from"./viewer3d.js";
const ld=document.getElementById("ld"),hud=document.getElementById("hud"),stp=document.getElementById("stp");
const PH=[["FEED","สายพานวิ่งช้า ตรวจพบถาด (IR)",2.0],["AT_CAM","หยุดใต้กล้อง ถ่ายภาพ ขาว / NIR / UV",3.2],["TO_SEN","เลื่อนไปใต้เซนเซอร์",1.3],["AT_SEN","อ่าน AS7341 / MLX90614 / MQ-137",2.2],["CLEAR","ปล่อยถาดออกจากสายพาน",2.4]];
stp.innerHTML=PH.map((p,i)=>`<div class="sl" data-i="${i}" style="padding:7px 10px;border-radius:10px;font-size:14px"><b>${p[0]}</b><br><span style="color:var(--muted)">${p[1]}</span></div>`).join("");
const DEMO=[{m:11.8,L:43.1,a:22.4,b:11.0,t:3.8,s:"ok"},{m:19.5,L:40.2,a:24.9,b:12.3,t:4.1,s:"ok"},{m:6.4,L:37.6,a:18.2,b:10.1,t:8.9,s:"watch"}];
mount(document.getElementById("v"),{auto:false,onProgress:p=>ld.textContent="กำลังโหลด "+Math.round(p*100)+"%"}).then(v=>{ld.remove();
const U=v.unit,pack=v.nodesOf("meat"),base=pack.map(n=>n.position.x);const X0=175;
const setX=x=>pack.forEach((n,i)=>n.position.x=base[i]+(x-X0)*U);
const flash=k=>v.nodesOf("meat").forEach(n=>n.traverse(e=>{if(e.isMesh&&e.material.emissive){e.material.emissive.setRGB(k,k,k)}}));
v.setOpacity("tunnel",.14);
document.getElementById("xt").onchange=e=>v.setOpacity("tunnel",e.target.checked?.14:1);document.getElementById("xc").onchange=e=>v.setOpacity("control",e.target.checked?.14:1);
v.ctl.autoRotate=false;v.ctl.target.set(0,-.16,0);v.cam.position.set(1.15,.4,1.45);
let play=true,spd=1,t=0,idx=0,last=performance.now(),cyc=0;
const pp=document.getElementById("pp"),sp=document.getElementById("sp");
pp.onclick=()=>{play=!play;pp.textContent=play?"⏸ หยุด":"▶ เล่น"};sp.onclick=()=>{spd=spd===1?2:spd===2?.5:1;sp.textContent="เร็ว ×"+spd};
const ease=k=>k<0?0:k>1?1:k*k*(3-2*k);
function hudHtml(ph,k){const d=DEMO[cyc%3];let h=`<b>แพ็ก #${cyc+1}</b> <span class="pill">ตัวอย่างจำลอง</span><br>`;
if(ph===1){h+=k<.45?"แสงขาว…":k<.7?"NIR 850…":k<.9?"UV 365…":"วิเคราะห์ภาพ…";if(k>.9)h+=`<br>marbling ≈ ${d.m}% · L* ${d.L} a* ${d.a} b* ${d.b}`}
else if(ph===3){h+=k<.6?"กำลังอ่านเซนเซอร์…":`อุณหภูมิผิว ${d.t} °C`;}
else if(ph===4){h+=`marbling ≈ ${d.m}% · สถานะ <span class="pill ${d.s==="ok"?"g":"y"}">${d.s}</span>`}
else h+="รอตรวจ…";return h}
function step(now){requestAnimationFrame(step);const dt=Math.min(.1,(now-last)/1000);last=now;if(play)t+=dt*spd;
let a=t,ph=0;for(;ph<PH.length;ph++){if(a<PH[ph][2])break;a-=PH[ph][2]}
if(ph>=PH.length){t=0;cyc++;ph=0;a=0}
const k=a/PH[ph][2];let x;
if(ph===0)x=95+80*ease(k);else if(ph===1)x=175;else if(ph===2)x=175+65*ease(k);else if(ph===3)x=240;else x=240+170*ease(k);
setX(x);flash(ph===1?(.12+.1*Math.sin(now/90)):0);
hud.style.display="block";hud.innerHTML=hudHtml(ph,k);
stp.querySelectorAll(".sl").forEach((e,i)=>{e.style.background=i===ph?"var(--panel2)":"";e.style.outline=i===ph?"2px solid var(--accent)":""});}
requestAnimationFrame(step);}).catch(()=>ld.textContent="โหลดโมเดลไม่ได้ ลองรีเฟรช")</script>""")

print('pages ok')


# ---------------------------------------------------------------- assembly guide page (from 10_manual/assembly/assembly_guide.md)
import re, shutil
md = open(os.path.join(H, '..', '10_manual', 'assembly', 'assembly_guide.md'), encoding='utf-8').read()
steps_html = ''
for m in re.finditer(r'### ขั้นที่ (\d+) (.+?)\n\n!\[[^\]]*\]\(img/s(\d+)\.png\)\n\n(.*?)(?=\n### ขั้นที่|\n---|\Z)', md, re.S):
    n, title, im, rest = m.groups()
    items = re.findall(r'^\d+\. (.+)$', rest, re.M); chk = re.search(r'\*\*ตรวจ:\*\* (.+)', rest)
    conv = lambda t: re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', E(t).replace('&#x27;', "'")).replace('`', '')
    li = ''.join(f'<li>{conv(i)}</li>' for i in items)
    steps_html += f'<div class="card acard" style="margin:0 0 18px"><img src="img/assembly/s{im}.jpg" alt="ขั้นที่ {n}" loading="lazy"><div class="b"><h3>ขั้นที่ {n} {E(title)}</h3><ol class="steps">{li}</ol>' + (f'<p class="note"><b>ตรวจ:</b> {conv(chk.group(1))}</p>' if chk else '') + '</div></div>'
    for x in re.finditer(r'#### ภาพแยกชิ้น: (.+?)\n\n!\[[^\]]*\]\(img/(x\w+)\.jpg\)\n\n((?:\|.*\n)+)', rest):
        t, xid, tb = x.groups()
        shutil.copy(os.path.join(H, '..', '10_manual', 'assembly', 'img', xid + '.jpg'), os.path.join(H, 'img', 'assembly', xid + '.jpg'))
        rows = ''
        for r in tb.strip().split('\n')[2:]:
            c = [v.strip() for v in r.strip('|').split('|')]
            rows += f'<tr><td>{c[0]}</td><td>{E(c[1])}</td><td>{E(c[2])}</td><td>{E(c[3])}</td></tr>'
        steps_html += f'<details class="card xfig" open><summary>ขั้นที่ {n} · ภาพแยกชิ้น: {E(t)}</summary><a href="img/assembly/{xid}.jpg"><img src="img/assembly/{xid}.jpg" alt="{E(t)}" loading="lazy"></a><div class="tw"><table><tr><th>เลข</th><th>ชิ้น</th><th>จำนวน</th><th>ตำแหน่ง / วิธีใส่</th></tr>{rows}</table></div></details>'
page('assembly.html', 'คู่มือประกอบ — สถานีตรวจเนื้อ', f'''
<style>.xfig{{margin:-8px 0 24px;padding:12px 16px}}.xfig summary{{cursor:pointer;font-weight:700}}.xfig img{{width:100%;height:auto;max-height:none;aspect-ratio:auto;object-fit:contain;background:#fff;margin:10px 0}}.no{{display:inline-block;width:22px;height:22px;line-height:22px;border-radius:50%;color:#fff;text-align:center;font-size:12px;font-weight:700}}.acard{{display:grid;grid-template-columns:1.1fr 1fr;align-items:center}}.acard img{{width:100%;height:100%;max-height:360px;object-fit:contain;background:#fff}}@media(max-width:760px){{.acard{{grid-template-columns:1fr}}}}</style>
<section style="padding-top:30px"><div class="wrap"><h2>คู่มือประกอบ 12 ขั้นตอน</h2>
<p class="sub">ภาพส้ม = ชิ้นที่เพิ่มในขั้นนั้น ภาพเป็นเรนเดอร์จากไฟล์ STEP (ผนังอุโมงค์/กล่องในภาพเป็นอะคริลิกใส แต่ของจริงพิมพ์ทึบ) ลำดับนี้ร่างจากแบบ <b>ยังไม่เคยประกอบจริง</b></p>
<div class="note" style="margin-bottom:18px"><b>ความปลอดภัย</b> หัวแร้งฝังเกลียวใช้เมื่อมีครูดูแล · ไฟบ้านเข้าช่อง C14 กล่องซ้ายเท่านั้น ให้ครูหรือช่างไฟตรวจก่อนเสียบปลั๊ก (ยังไม่มีแผนผังสายไฟที่ช่างไฟตรวจแล้ว) · ห้ามเสียบ/ถอดสายมอเตอร์ตอนมีไฟ · ห้ามมองไฟ IR/UV ตรง ๆ</div>
<div class="row" style="margin-bottom:18px"><a class="btn go" href="downloads/assembly_guide.pdf">⬇ คู่มือประกอบ (PDF)</a><a class="btn ghost" href="downloads/box_map.pdf">⬇ ผังแผ่นตู้และกล่อง</a><a class="btn ghost" href="downloads/cad_parts_sheet.pdf">⬇ ภาพ CAD ชิ้นพิมพ์ (A4 1 หน้า)</a><a class="btn ghost" href="downloads/lists_buy_and_print.pdf">⬇ รายการอุปกรณ์ + พาร์ทพิมพ์ (PDF)</a></div>
<div class="vid" style="margin:0 auto 24px;max-width:340px"><video controls playsinline preload="metadata" poster="img/assembly/poster.jpg"><source src="assembly_clip.mp4" type="video/mp4"></video></div>
{steps_html}
<p class="sub">ทีมผู้จัดทำ: นายก้องภพ วาทปราชญ์ · นายปรัชกรณ์ ภิมุกภักดี · นายประกฤษฎิ์ ศรีเบญจบุตร (ม.5/2) · ครูที่ปรึกษา ครูสายสุดา เรืองซา</p></div></section>''', 'คู่มือประกอบสถานีตรวจคุณภาพเนื้อ 12 ขั้นตอน พร้อมภาพและคลิป')


# ---------------------------------------------------------------- wiring page
sheets = [('01_power', 'หน้า 1 ไฟเข้าเครื่องและไฟ 12 V', 'ช่องรับไฟ C14 → แหล่งจ่าย 12 V → ปุ่มหยุดฉุกเฉิน → บัค 5 V · ไฟบ้านต้องให้ครูหรือช่างไฟตรวจก่อนเสียบปลั๊ก'),
          ('02_motor', 'หน้า 2 มอเตอร์และตัวขับ BTS7960', 'ESP32 สั่ง PWM เข้า BTS7960 ขับมอเตอร์ JGY370 และอ่านเอนโค้ดเดอร์ (ใช้ 3.3 V เท่านั้น)'),
          ('03_inputs', 'หน้า 3 เซนเซอร์ตรวจถาด ปุ่ม START และ ESTOP_OK', 'ตัวแบ่งแรงดัน 100 kΩ / 33 kΩ ทำให้ขา GPIO33 ได้ ≈ 3.0 V ไม่เกินพิกัด'),
          ('04_lights', 'หน้า 4 ไฟ LED: ไฟขาวผ่านรีเลย์ · NIR/UV ผ่าน MOSFET', 'ไฟขาวชุดหลักเปิด/ปิดด้วยรีเลย์ 1 ช่อง · NIR/UV เป็นชุด Plus'),
          ('05_sensors', 'หน้า 5 เซนเซอร์ I²C แก๊ส และบัซเซอร์', 'AS7341 + MLX90614 ใช้ SDA/SCL ร่วมกัน · MQ-137 ผ่านตัวแบ่งแรงดัน')]
cards = ''.join(f'<div class="card" style="margin:0 0 20px"><a href="img/wiring/{k}.jpg"><img src="img/wiring/{k}.jpg" alt="{E(t)}" loading="lazy" style="width:100%;height:auto;max-height:none;object-fit:contain;aspect-ratio:auto"></a><div class="b"><h3>{E(t)}</h3><p>{E(d)}</p></div></div>' for k, t, d in sheets)
page('wiring.html', 'ภาพต่อวงจร — สถานีตรวจเนื้อ', f'''
<section style="padding-top:30px"><div class="wrap"><h2>ภาพต่อวงจร</h2>
<p class="sub">ภาพแบบบอร์ดจริง สายสี และเลขกำกับสาย 5 หน้า จาก firmware (ขา GPIO ตาม <code>08_firmware/README.md</code>)</p>
<div class="note" style="margin-bottom:18px"><b>ข้อควรระวัง</b> ร่างจาก firmware <b>ยังไม่ผ่านการตรวจโดยช่างไฟ</b> ห้ามต่อไฟบ้านจนกว่าครูตรวจ · สีสายและชื่อขาของมอเตอร์ โมดูล MOSFET AS7341 MQ-137 และ PSU เป็นค่าทั่วไป ต้องเทียบกับป้ายบนของจริงก่อนต่อ · ยังไม่ได้ทดสอบกับของจริง</div>
<div class="row" style="margin-bottom:18px"><a class="btn go" href="downloads/wiring_diagrams.pdf">⬇ ภาพต่อวงจร (PDF 5 หน้า)</a><a class="btn ghost" href="downloads/wire_list.md">⬇ รายการสาย (wire list)</a></div>
{cards}</div></section>''', 'ภาพต่อวงจรสถานีตรวจคุณภาพเนื้อ 5 หน้า พร้อมรายการสาย')

# ---------------------------------------------------------------- firmware test page

TEST = r"""
<section style="padding-top:30px"><div class="wrap"><h2>ทดสอบโปรแกรม (ESP32)</h2>
<p class="sub">ต่อ ESP32 ด้วยสาย USB แล้วสั่งงานจากหน้านี้ผ่าน Web Serial · ใช้ได้กับ Chrome / Edge บนคอมพิวเตอร์ (ต้องเปิดผ่าน https) · ไม่มีบอร์ดก็กด “โหมดจำลอง” เพื่อลองหน้าตาได้</p>
<div class="note" style="margin-bottom:16px"><b>ก่อนเริ่ม</b> ปิด Serial Monitor ของ Arduino IDE และโปรแกรม <code>run.py</code> ก่อน (พอร์ตเปิดได้ทีละโปรแกรม) · ทดสอบสายพานโดยยกสายพานให้ลอยหรือถอดสายพานออกก่อนครั้งแรก · ห้ามต่อไฟบ้านจนกว่าครูตรวจ</div>
<div class="row" style="margin-bottom:14px;gap:10px;flex-wrap:wrap">
<button class="btn go" id="tConn">🔌 เชื่อมต่อ ESP32</button><button class="btn ghost" id="tSim">🧪 โหมดจำลอง</button><button class="btn ghost" id="tDisc" disabled>ตัดการเชื่อมต่อ</button>
<span id="tState" class="chip">ยังไม่เชื่อมต่อ</span></div>
<div id="tNo" class="note" style="display:none;margin-bottom:14px;border-color:#d32f2f"><b>เบราว์เซอร์นี้ไม่รองรับ Web Serial</b> ใช้ Chrome หรือ Edge บนคอมพิวเตอร์ (มือถือ/Safari/Firefox ใช้ไม่ได้) — ยังใช้ “โหมดจำลอง” ได้</div>

<div class="grid">
<div class="card" style="padding:16px"><h3>สถานะเครื่อง</h3>
<table id="tTab" style="width:100%;border-collapse:collapse;font-size:.95em">
<tr><td>สถานะ</td><td id="s_state">–</td></tr><tr><td>ไฟ 12 V (E-stop)</td><td id="s_pw">–</td></tr><tr><td>เซนเซอร์ถาด (IR)</td><td id="s_ir">–</td></tr>
<tr><td>สายพานเคลื่อนที่</td><td id="s_mv">–</td></tr><tr><td>ความเร็ว (mm/s)</td><td id="s_sp">–</td></tr><tr><td>counts/mm</td><td id="s_cp">–</td></tr>
<tr><td>AS7341 / MLX90614</td><td id="s_i2c">–</td></tr><tr><td>อุณหภูมิผิว / อากาศ</td><td id="s_t">–</td></tr><tr><td>MQ-137 (ดิบ)</td><td id="s_mq">–</td></tr><tr><td>เอนโค้ดเดอร์</td><td id="s_enc">–</td></tr></table>
<div class="row" style="margin-top:10px;gap:8px;flex-wrap:wrap"><button class="btn ghost" data-c="PING">PING</button><button class="btn ghost" data-c="STATUS">STATUS</button><button class="btn ghost" data-c="READ">READ เซนเซอร์</button><button class="btn ghost" data-c="ENC">ENC</button></div></div>

<div class="card" style="padding:16px"><h3>ไฟขาว (รีเลย์ GPIO16)</h3>
<p style="margin:4px 0 10px">เปิด/ปิดเท่านั้น หรี่ไม่ได้ · ได้ยินเสียง “แกร๊ก” ที่รีเลย์ และไฟ LED ติด/ดับ</p>
<div class="row" style="gap:8px;flex-wrap:wrap"><button class="btn go" data-c="LED W 255">💡 เปิดไฟขาว</button><button class="btn ghost" data-c="LED W 0">ปิดไฟขาว</button><button class="btn ghost" data-c="ALLOFF">ปิดไฟทั้งหมด</button></div>
<p class="sub" style="margin-top:10px;font-size:.9em"><b>ถ้าสลับกัน</b> (สั่งเปิดแล้วดับ) แก้ <code>RELAY_ACTIVE_LOW</code> ใน meat_station.ino เป็น false แล้วอัปโหลดใหม่</p>
<h3 style="margin-top:14px">ไฟ NIR / UV (ชุด Plus)</h3>
<label>NIR <input type="range" id="rN" min="0" max="255" value="0"></label><br><label>UV &nbsp;&nbsp;<input type="range" id="rU" min="0" max="255" value="0"></label></div>

<div class="card" style="padding:16px"><h3>สายพาน</h3>
<div class="row" style="gap:8px;flex-wrap:wrap;margin-bottom:8px"><label>ระยะ mm <input id="iAdv" type="number" value="100" style="width:80px"></label><button class="btn go" id="bAdv">▶ ADV เดินหน้า</button><button class="btn ghost" data-c="STOP">⏹ STOP</button></div>
<div class="row" style="gap:8px;flex-wrap:wrap;margin-bottom:8px"><label>ความเร็ว <input id="iSp" type="number" value="40" style="width:70px"></label><button class="btn ghost" id="bSp">ตั้ง SPEED</button></div>
<div class="row" style="gap:8px;flex-wrap:wrap;margin-bottom:8px"><label>ระยะวัดจริง mm <input id="iMeas" type="number" value="100" style="width:80px"></label><button class="btn ghost" id="bCal">คำนวณ CAL</button></div>
<p class="sub" style="font-size:.9em">สอบเทียบ: สั่ง ADV 100 → วัดระยะที่สายพานเดินจริง → ใส่ในช่อง “ระยะวัดจริง” → กดคำนวณ CAL (ค่าใหม่ = ค่าเดิม × 100 ÷ ระยะวัดจริง)</p>
<div class="row" style="gap:8px;flex-wrap:wrap"><button class="btn go" data-c="RUN">RUN วงรอบเต็ม</button><button class="btn ghost" data-c="NEXT">NEXT</button><button class="btn ghost" data-c="AUTO 1">AUTO 1</button><button class="btn ghost" data-c="AUTO 0">AUTO 0</button></div></div>
</div>

<h3 style="margin-top:22px">รายการทดสอบ</h3>
<div class="card" style="padding:16px"><ol id="tChk" style="line-height:2;margin:0;padding-left:22px">
<li><label><input type="checkbox"> เชื่อมต่อแล้วกด PING ได้ pong กลับมา</label></li>
<li><label><input type="checkbox"> STATUS: ไฟ 12 V = ใช่ เมื่อปล่อยปุ่ม E-stop และ = ไม่ เมื่อกดปุ่ม</label></li>
<li><label><input type="checkbox"> เอามือบังเซนเซอร์ถาด: IR เปลี่ยนเป็น “มีถาด”</label></li>
<li><label><input type="checkbox"> เปิด/ปิดไฟขาว: รีเลย์แกร๊ก ไฟติด/ดับตรงกับปุ่ม</label></li>
<li><label><input type="checkbox"> ADV 100: สายพานเดินไปข้างหน้า แล้วหยุดเอง · STOP หยุดได้ทันที</label></li>
<li><label><input type="checkbox"> ENC: ค่า count เพิ่มขึ้นหลังสั่ง ADV (เอนโค้ดเดอร์ทำงาน)</label></li>
<li><label><input type="checkbox"> สอบเทียบ CAL แล้ว ADV 100 เดินจริง ≈ 100 มม.</label></li>
<li><label><input type="checkbox"> READ: ได้ค่าอุณหภูมิ/สเปกตรัม (ถ้าติดตั้งชุด Plus)</label></li>
<li><label><input type="checkbox"> กด E-stop ระหว่างเดิน: สายพานหยุดและไฟดับ</label></li>
</ol></div>

<h3 style="margin-top:22px">เทอร์มินัล</h3>
<div class="card" style="padding:12px"><pre id="tLog" style="height:260px;overflow:auto;margin:0;font-size:.82em;white-space:pre-wrap"></pre>
<div class="row" style="gap:8px;margin-top:8px"><input id="tIn" placeholder="พิมพ์คำสั่ง เช่น LED W 255 แล้วกด Enter" style="flex:1;min-width:0"><button class="btn go" id="tSend">ส่ง</button><button class="btn ghost" id="tClr">ล้าง</button></div></div>
<p class="sub" style="margin-top:12px">คำสั่งทั้งหมดดูที่ <a href="downloads/firmware_README.md">README เฟิร์มแวร์</a> · ผลทดสอบหน้านี้ไม่ได้ยืนยันว่าเครื่องผ่านเกณฑ์ ใช้ตรวจว่าต่อสายถูกเท่านั้น</p>
</div></section>
<script>
(()=>{
const $=id=>document.getElementById(id); const log=$('tLog'); let port=null, writer=null, reader=null, sim=false, buf='', simTimer=null;
const S={state:'IDLE',power_ok:1,ir:0,moving:0,speed:40,counts_per_mm:35.5,led:0};
if(!('serial' in navigator)) $('tNo').style.display='block';
function add(t,c){const d=document.createElement('div'); d.textContent=t; if(c) d.style.color=c; log.appendChild(d); log.scrollTop=log.scrollHeight; while(log.childNodes.length>600) log.removeChild(log.firstChild);}
function setState(t,on){$('tState').textContent=t; $('tConn').disabled=on; $('tSim').disabled=on; $('tDisc').disabled=!on;}
function handle(line){ add('← '+line,'#2e7d32'); let j; try{j=JSON.parse(line)}catch(e){return}
 if(j.ev==='status'){ $('s_state').textContent=j.state; $('s_pw').textContent=j.power_ok?'✅ มีไฟ':'⛔ ตัดไฟ (E-stop)'; $('s_ir').textContent=j.ir?'🟥 มีถาด':'ว่าง'; $('s_mv').textContent=j.moving?'กำลังเดิน':'หยุด'; $('s_sp').textContent=j.speed; $('s_cp').textContent=j.counts_per_mm; $('s_i2c').textContent=(j.as7341?'พบ':'ไม่พบ')+' / '+(j.mlx90614?'พบ':'ไม่พบ'); window._cp=j.counts_per_mm; }
 else if(j.ev==='state') $('s_state').textContent=j.state;
 else if(j.ev==='sensors'){ $('s_t').textContent=(j.t_obj==null?'–':j.t_obj)+' / '+(j.t_amb==null?'–':j.t_amb)+' °C'; $('s_mq').textContent=j.mq137_raw; }
 else if(j.ev==='enc') $('s_enc').textContent='count '+j.count+' · duty '+j.duty; }
function feed(txt){buf+=txt; let i; while((i=buf.indexOf('\n'))>=0){const l=buf.slice(0,i).trim(); buf=buf.slice(i+1); if(l) handle(l);}}
function simReply(c){const u=c.trim().toUpperCase(); const o=[]; const st=()=>o.push(JSON.stringify({ev:'status',state:S.state,id:0,moving:S.moving,ir:S.ir,power_ok:S.power_ok,counts_per_mm:S.counts_per_mm,speed:S.speed,d_cam:150,d_sen:300,d_clear:450,as7341:1,mlx90614:1,auto:1}));
 if(u==='PING') o.push('{"ev":"pong"}'); else if(u==='STATUS') st();
 else if(u.startsWith('LED ')){o.push('{"ev":"led_ok"}')} else if(u==='ALLOFF'){} else if(u.startsWith('ADV ')){S.moving=1;S.state='ADV';st();o.push('{"ev":"adv_start"}');setTimeout(()=>{S.moving=0;S.state='IDLE';feed(JSON.stringify({ev:'state',state:'IDLE',id:0})+'\n')},1500);}
 else if(u==='STOP'){S.moving=0;S.state='IDLE';st()} else if(u.startsWith('SPEED ')){S.speed=+u.split(' ')[1];st()} else if(u.startsWith('CAL ')){S.counts_per_mm=+u.split(' ')[1];st()}
 else if(u==='READ') o.push('{"ev":"sensors","id":0,"t_obj":4.2,"t_amb":24.8,"mq137_raw":812,"as":null}'); else if(u==='ENC') o.push('{"ev":"enc","count":3564,"duty":0}');
 else if(u.startsWith('RUN')){S.state='FEED';st()} else o.push('{"ev":"error","msg":"unknown command"}');
 setTimeout(()=>o.forEach(x=>feed(x+'\n')),120);}
async function send(c){ if(!sim&&!writer){add('ยังไม่เชื่อมต่อ','#d32f2f');return} add('→ '+c,'#1565c0'); if(sim){simReply(c);return} try{await writer.write(c+'\n')}catch(e){add('ส่งไม่ได้: '+e.message,'#d32f2f')} }
$('tConn').onclick=async()=>{ if(!('serial' in navigator)){add('ใช้ Chrome/Edge บนคอมพิวเตอร์','#d32f2f');return}
 try{ port=await navigator.serial.requestPort(); await port.open({baudRate:115200}); const enc=new TextEncoderStream(); enc.readable.pipeTo(port.writable); writer=enc.writable.getWriter();
  setState('เชื่อมต่อแล้ว',true); add('เชื่อมต่อแล้ว (115200)','#2e7d32'); const dec=new TextDecoderStream(); port.readable.pipeTo(dec.writable); reader=dec.readable.getReader();
  (async()=>{try{for(;;){const {value,done}=await reader.read(); if(done)break; if(value) feed(value)}}catch(e){add('อ่านไม่ได้: '+e.message,'#d32f2f')}})(); setTimeout(()=>send('STATUS'),1500);
 }catch(e){add('เชื่อมต่อไม่สำเร็จ: '+e.message,'#d32f2f'); port=null;} };
$('tDisc').onclick=async()=>{ if(sim){sim=false;setState('ยังไม่เชื่อมต่อ',false);add('ออกจากโหมดจำลอง');return}
 try{ await send('ALLOFF'); await send('STOP'); await reader.cancel(); await writer.close(); await port.close(); }catch(e){} port=null;writer=null;reader=null; setState('ยังไม่เชื่อมต่อ',false); add('ตัดการเชื่อมต่อแล้ว'); };
$('tSim').onclick=()=>{sim=true;setState('โหมดจำลอง (ไม่มีบอร์ด)',true);add('โหมดจำลอง: คำตอบเป็นค่าสมมุติ ไม่ได้มาจากเครื่องจริง','#ef6c00');send('STATUS')};
document.querySelectorAll('[data-c]').forEach(b=>b.onclick=()=>send(b.dataset.c));
$('bAdv').onclick=()=>send('ADV '+(+$('iAdv').value||0)); $('bSp').onclick=()=>send('SPEED '+(+$('iSp').value||40));
$('bCal').onclick=()=>{const m=+$('iMeas').value, cp=window._cp; if(!cp||!m){add('กด STATUS ก่อน เพื่ออ่านค่า counts/mm เดิม','#d32f2f');return} const v=(cp*100/m); send('CAL '+v.toFixed(3))};
$('rN').onchange=e=>send('LED NIR '+e.target.value); $('rU').onchange=e=>send('LED UV '+e.target.value);
$('tSend').onclick=()=>{const v=$('tIn').value.trim(); if(v){send(v);$('tIn').value=''}}; $('tIn').onkeydown=e=>{if(e.key==='Enter')$('tSend').click()}; $('tClr').onclick=()=>{log.textContent=''};
document.querySelectorAll('#tTab td').forEach(td=>td.style.padding='5px 6px');
window.addEventListener('beforeunload',()=>{if(writer) try{writer.write('ALLOFF\n');writer.write('STOP\n')}catch(e){}});
})();
</script>
"""
page('test.html', 'ทดสอบโปรแกรม — สถานีตรวจเนื้อ', TEST, 'หน้าเว็บทดสอบเฟิร์มแวร์ ESP32 ผ่าน Web Serial')
