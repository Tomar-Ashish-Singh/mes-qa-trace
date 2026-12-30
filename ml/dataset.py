"""Synthetic document/certificate dataset generator (no real data)."""
import random, re
TYPES = ["test_report","calibration_cert","inspection_note","diary_entry","handover_cert","approval_note"]
MATERIALS = ["cement","steel","aggregate","bitumen","bricks","cable","paint","timber"]
TEMPLATES = {
 "test_report": "Material test report {cert} {material} compressive strength result pass tested on {date} laboratory sample batch {batch}",
 "calibration_cert": "Calibration certificate {cert} instrument calibrated valid until {date} laboratory standard traceable",
 "inspection_note": "Inspection note {cert} site inspection {material} work checked engineer remarks satisfactory date {date}",
 "diary_entry": "Site diary {cert} daily progress labour deployed weather clear work executed date {date}",
 "handover_cert": "Handover certificate {cert} work completed handed over taking over date {date} defects liability",
 "approval_note": "Approval note {cert} sanction approved competent authority expenditure date {date} concurrence",
}
FILLER = ["station","section","division","record","file","copy","original","verified","signed","office"]
def generate(n=1200, seed=42):
    rng=random.Random(seed); docs=[]
    for i in range(n):
        t=TYPES[i%len(TYPES)]; cert=f"CERT-{1000+i}"; mat=rng.choice(MATERIALS)
        date=f"2026-{rng.randint(1,12):02d}-{rng.randint(1,28):02d}"; batch=f"BATCH-{rng.randint(1,999):03d}"
        text=TEMPLATES[t].format(cert=cert,material=mat,date=date,batch=batch)
        text+=" "+" ".join(rng.choices(FILLER,k=rng.randint(2,6)))
        # OCR-like noise
        if rng.random()<0.3: text=text.replace("certificate","certifcate").replace("inspection","inspecton")
        docs.append({"text":text,"label":t,"cert_id":cert,"date":date,"material":mat if t in("test_report","inspection_note") else None})
    rng.shuffle(docs); return docs
def extract_fields(text):
    if not isinstance(text,str): text=""
    cert=re.search(r"CERT-\d+",text)
    date=None
    for m in re.finditer(r"\d{4}-\d{2}-\d{2}",text):
        y,mo,d=(int(x) for x in m.group(0).split("-"))
        if 1<=mo<=12 and 1<=d<=31: date=m; break
    mat=next((m for m in MATERIALS if m in text.lower()),None)
    return {"cert_id":cert.group(0) if cert else None,"date":date.group(0) if date else None,"material":mat,
            "confidence":round(sum(x is not None for x in[cert,date,mat])/3,3)}
