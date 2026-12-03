"""Build softly rounded UI fonts from bundled, permissively licensed DejaVu fonts.
Only straight-straight corners are rounded; curves, spacing and counters are retained.
Requires fontTools to regenerate; the game uses the included TTF outputs directly.
"""
from pathlib import Path
import math
from fontTools.ttLib import TTFont
from fontTools import subset
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
ROOT=Path(__file__).resolve().parents[1]/'assets/fonts'

def make(bold):
 source=ROOT/('DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf')
 font=TTFont(source)
 opts=subset.Options();opts.name_IDs=['*'];opts.name_legacy=True;opts.name_languages=['*'];opts.hinting=False
 sub=subset.Subsetter(options=opts);sub.populate(unicodes=list(range(32,127))+[0x2013,0x2014,0x2018,0x2019,0x201c,0x201d,0x2026,0x00d7,0x2190,0x2192])
 sub.subset(font);glyphset=font.getGlyphSet();new={}
 for name in font.getGlyphOrder():
  rec=DecomposingRecordingPen(glyphset);glyphset[name].draw(rec);pen=TTGlyphPen(None);contour=[]
  def finish():
   if not contour:return
   start=contour[0][1][0];segments=contour[1:]
   if not segments:return
   last=segments[-1][1][-1]
   if last!=start:segments.append(('lineTo',(start,)))
   vertices=[start]+[v[-1] for k,v in segments[:-1]]
   entries=list(vertices);exits=list(vertices)
   radius=105 if bold else 55
   for i,v in enumerate(vertices):
    prev=segments[i-1];nxt=segments[i]
    if prev[0]!='lineTo' or nxt[0]!='lineTo':continue
    a=vertices[i-1];b=nxt[1][-1]
    la=math.dist(a,v);lb=math.dist(b,v)
    if min(la,lb)<1:continue
    dist=min(radius,la*.36,lb*.36)
    entries[i]=tuple(v[j]+(a[j]-v[j])*dist/la for j in (0,1))
    exits[i]=tuple(v[j]+(b[j]-v[j])*dist/lb for j in (0,1))
   pen.moveTo(entries[0])
   for i,v in enumerate(vertices):
    if entries[i]!=exits[i]:pen.qCurveTo(v,exits[i])
    k,pts=segments[i];next_i=(i+1)%len(vertices)
    if k=='lineTo':pen.lineTo(entries[next_i])
    else:getattr(pen,k)(*pts)
   pen.closePath()
  for command,points in rec.value:
   if command=='moveTo':contour=[(command,points)]
   elif command in ('closePath','endPath'):finish();contour=[]
   else:contour.append((command,points))
  new[name]=pen.glyph()
 for name,glyph in new.items():font['glyf'][name]=glyph
 for table in ('fpgm','prep','cvt '):
  if table in font:del font[table]
 style='Bold' if bold else 'Regular';family='UAC Snow Round'
 for n in font['name'].names:
  if n.nameID in (1,2,3,4,6,16,17):
   value={1:family,2:style,3:family+' '+style+' 1.0',4:family+' '+style,6:'UACSnowRound-'+style,16:family,17:style}[n.nameID]
   n.string=value.encode(n.getEncoding(),errors='replace')
 font.save(ROOT/('UACSnowRound-'+style+'.ttf'))
 print('Built',family,style)
if __name__=='__main__':
 make(False);make(True)
