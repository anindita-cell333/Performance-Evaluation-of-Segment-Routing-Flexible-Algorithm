from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
import re
source=Path('PROJECT_DOCUMENTATION.md').read_text(encoding='utf8')
styles=getSampleStyleSheet()
styles.add(ParagraphStyle(name='DocTitle',parent=styles['Title'],fontName='Helvetica-Bold',fontSize=24,leading=29,textColor=colors.HexColor('#0b2545'),alignment=1,spaceAfter=10))
styles.add(ParagraphStyle(name='Deck',parent=styles['Normal'],fontSize=11,leading=16,textColor=colors.HexColor('#4b5563'),alignment=1,spaceAfter=22))
styles.add(ParagraphStyle(name='H1x',parent=styles['Heading1'],fontSize=16,leading=20,textColor=colors.HexColor('#0b2545'),spaceBefore=13,spaceAfter=7,keepWithNext=True))
styles.add(ParagraphStyle(name='H2x',parent=styles['Heading2'],fontSize=12,leading=15,textColor=colors.HexColor('#0072b2'),spaceBefore=8,spaceAfter=5,keepWithNext=True))
styles.add(ParagraphStyle(name='Bodyx',parent=styles['BodyText'],fontSize=8.7,leading=12,spaceAfter=5))
styles.add(ParagraphStyle(name='Smallx',parent=styles['BodyText'],fontSize=7.2,leading=9,spaceAfter=1))
styles.add(ParagraphStyle(name='CodeBlock',fontName='Courier',fontSize=7.2,leading=9,leftIndent=7,rightIndent=7,borderColor=colors.HexColor('#d8e0e8'),borderWidth=.5,borderPadding=6,backColor=colors.HexColor('#f0f4f8'),spaceBefore=3,spaceAfter=7))
def inline(s):
 s=escape(s)
 s=re.sub(r"\*\*(.+?)\*\*",r"<b>\1</b>",s)
 s=re.sub(r"(?<!\*)\*([^*]+)\*",r"<i>\1</i>",s)
 return s

story=[];lines=source.splitlines();i=0;first=True
while i<len(lines):
 line=lines[i]
 if not line.strip():i+=1;continue
 if line.startswith('# '):
  if first:story += [Spacer(1,.55*inch),Paragraph(inline(line[2:]),styles['DocTitle']),Paragraph('Architecture • Scientific model • Experiments • API • Dashboard • Operations',styles['Deck'])];first=False
  else:story.append(Paragraph(inline(line[2:]),styles['H1x']))
  i+=1;continue
 if line.startswith('## '):story.append(Paragraph(inline(line[3:]),styles['H1x']));i+=1;continue
 if line.startswith('### '):story.append(Paragraph(inline(line[4:]),styles['H2x']));i+=1;continue
 if line.startswith('|'):
  rows=[]
  while i<len(lines) and lines[i].startswith('|'):
   cells=[c.strip() for c in lines[i].strip('|').split('|')]
   if not all(re.fullmatch(r'[-: ]+',c or '-') for c in cells):rows.append([Paragraph(inline(c),styles['Smallx']) for c in cells])
   i+=1
  if rows:
   n=max(len(x) for x in rows);t=Table(rows,colWidths=[7.15*inch/n]*n,repeatRows=1,hAlign='LEFT');t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#0b2545')),('TEXTCOLOR',(0,0),(-1,0),colors.white),('GRID',(0,0),(-1,-1),.35,colors.HexColor('#cbd5e1')),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),5),('RIGHTPADDING',(0,0),(-1,-1),5),('TOPPADDING',(0,0),(-1,-1),4),('BOTTOMPADDING',(0,0),(-1,-1),4),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#f0f4f8')]) ]));story += [Spacer(1,3),t,Spacer(1,6)]
  continue
 if line.startswith('```'):
  i+=1;buf=[]
  while i<len(lines) and not lines[i].startswith('```'):buf.append(lines[i]);i+=1
  story.append(Paragraph('<br/>'.join(escape(x).replace(' ','&#160;') for x in buf),styles['CodeBlock']));i+=1;continue
 if line.strip()=='---':i+=1;continue
 if re.match(r'^\d+\. ',line):story.append(Paragraph('• '+inline(re.sub(r'^\d+\. ','',line)),styles['Bodyx']));i+=1;continue
 if line.startswith('- '):story.append(Paragraph('• '+inline(line[2:]),styles['Bodyx']));i+=1;continue
 story.append(Paragraph(inline(line),styles['Bodyx']));i+=1
def footer(c,d):
 c.saveState();w,h=letter;c.setStrokeColor(colors.HexColor('#d8e0e8'));c.line(.68*inch,.55*inch,w-.68*inch,.55*inch);c.setFont('Helvetica',8);c.setFillColor(colors.HexColor('#4b5563'));c.drawString(.7*inch,.37*inch,'SR-MPLS Flex-Algo • Project Documentation');c.drawRightString(w-.7*inch,.37*inch,str(d.page));c.restoreState()
doc=SimpleDocTemplate('PROJECT_DOCUMENTATION.pdf',pagesize=letter,rightMargin=.68*inch,leftMargin=.68*inch,topMargin=.62*inch,bottomMargin=.72*inch,title='SR-MPLS Flex-Algo Project Documentation')
doc.build(story,onFirstPage=footer,onLaterPages=footer)
print(Path('PROJECT_DOCUMENTATION.pdf').resolve(),Path('PROJECT_DOCUMENTATION.pdf').stat().st_size)
