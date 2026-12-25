from pypdf import PdfReader,PdfWriter
from pypdf.generic import ContentStream
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph
from reportlab.lib.styles import ParagraphStyle
from io import BytesIO
src=PdfReader('/Users/ashabkhan/Downloads/cn_questions.pdf')
p=src.pages[1]; cs=ContentStream(p.get_contents(),src)
x=y=0; ops=[]
for a,o in cs.operations:
    if o==b'Tm': x,y=float(a[4]),float(a[5])
    elif o in (b'Td',b'TD'): x+=float(a[0]);y+=float(a[1])
    if o in (b'TJ',b'Tj',b"'",b'"') and 515<y<715: continue
    ops.append((a,o))
cs.operations=ops;p.replace_contents(cs)
W,H=595.276,841.89
sty=ParagraphStyle('body',fontName='Times-Roman',fontSize=11,leading=14)
def para(c,t,top):
    q=Paragraph(t,sty); w,h=q.wrap(451,700);q.drawOn(c,72,H-top-h);return top+h
b=BytesIO();c=canvas.Canvas(b,pagesize=(W,H));c.setFillColorRGB(1,1,1);c.rect(68,H-330,465,205,fill=1,stroke=0);c.setFillColorRGB(0,0,0)
t=para(c,'<b>Q4.</b> A client and a server are connected through one router. Both links have rate <i>R</i> bytes per second. The client transmits one packet of <i>L</i> bytes to the server. The router starts transmitting after receiving the first <i>h</i> bytes, instead of waiting for the whole packet (<i>h</i> ≤ <i>L</i>). Propagation, processing and queuing delays are negligible. What is the end-to-end delay?',133)
for s in ['(A) 2L/R','(B) h/R','(C) (L + h)/R','(D) (L + 2h)/R']:
    t=para(c,s,t+9)
c.save();p.merge_page(PdfReader(b).pages[0])
b=BytesIO();c=canvas.Canvas(b,pagesize=(W,H));t=para(c,'<b>Q4. Answer: C</b>',76)
t=para(c,'The router receives the first <i>h</i> bytes after <i>h/R</i> seconds and starts forwarding immediately. Since both links have the same rate, the router can keep transmitting without running out of bytes.',t+12)
t=para(c,'Transmitting the entire packet from the router to the server takes <i>L/R</i> seconds from the moment forwarding starts. Therefore, the last byte reaches the server after:',t+10)
t=para(c,'<b>End-to-end delay = h/R + L/R = (L + h)/R.</b>',t+12)
t=para(c,'Check: when <i>h = L</i>, the router waits for the whole packet, giving the usual store-and-forward delay of <i>2L/R</i>. Option A assumes this special case; B omits the packet transmission time; D counts the initial waiting time twice.',t+12)
c.save()
w=PdfWriter();w.add_page(src.pages[0]);w.add_page(p);w.add_page(PdfReader(b).pages[0]);w.write('output/pdf/cn_questions_updated.pdf')
