"""Create self-contained vector charts using the archived timing records."""
from html import escape
from math import log10
from statistics import median
from holdout import FAMILIES, panel
from replay import RUN, LABELS, family_groups, large, table

INK, RULE, BLUE, RUST = "#1a2029", "#d9dddf", "#184d70", "#86364b"


class Chart:
    def __init__(self, height, title, subtitle):
        self.lines = [f'<svg xmlns="http://www.w3.org/2000/svg" width="900" height="{height}" viewBox="0 0 900 {height}" role="img" aria-labelledby="title">',
                      f'<title id="title">{escape(title)}</title>',
                      f'<rect width="900" height="{height}" fill="#ffffff"/>',
                      """<g font-family="'Latin Modern Roman', 'CMU Serif', 'Computer Modern', 'STIX Two Text', 'Times New Roman', serif">"""]
        self.line(24, 10, 876, 10, INK, 1.4)
        self.text(24, 42, title, 26)
        self.text(24, 69, subtitle, 18)
        self.line(24, 81, 876, 81, INK, .8)

    def text(self,x,y,s,size=18,color=INK,anchor='start'):
        self.lines.append(f'<text x="{x}" y="{y}" fill="{color}" text-anchor="{anchor}" font-size="{size}">{escape(str(s))}</text>')

    def line(self,x,y,u,v,color=RULE,w=1):
        self.lines.append(f'<line x1="{x:.2f}" y1="{y}" x2="{u:.2f}" y2="{v}" stroke="{color}" stroke-width="{w}"/>')

    def dot(self,x,y,color,square=False):
        if square:
            self.lines.append(f'<rect x="{x-5:.2f}" y="{y-5}" width="10" height="10" fill="white" stroke="{color}" stroke-width="2"/>')
        else:
            self.lines.append(f'<circle cx="{x:.2f}" cy="{y}" r="5" fill="{color}" stroke="#ffffff" stroke-width="1"/>')

    def svg(self):
        return '\n'.join(self.lines+['</g></svg>'])+'\n'


def ratios(hosts):
    rows = [('mac','Mac',INK), ('linux','Linux VM','#006a64')]
    c = Chart(486, 'Complete scorers by family  ·  mostar-graphs (ours) and CGTea',
              'CGTea time / mostar-graphs time   ·   24 graphs   ·   3 shuffled vertex orders per graph')
    x = lambda t: 410+147*log10(t)
    c.text(24,111,'Graph family')
    for i,(_,title,color) in enumerate(rows):
        c.dot(229 if not i else 300,105,color,bool(i))
        c.text(275+i*107,111,title,17,color,'end')
    for t in [1,3,10,30,100,300,1000]:
        c.text(x(t),111,t,16,INK,'middle')
        c.line(x(t),122,x(t),390,INK if t==1 else RULE)
    c.line(24,122,876,122,INK)
    for j,f in enumerate(('tree','cyclic','biclique','regular4','barbell','ladder')):
        y=145+44*j
        c.text(24,y+6,LABELS[f])
        if j == 5:
            c.line(24,y+22,876,y+22,INK,1.3)
        for i,(key,_,color) in enumerate(rows):
            points=[r for (name,n),r in panel(hosts[key]).items() if name==f]
            mid=family_groups(hosts[key])[f]
            c.text(275+i*107,y+6,f'{mid:.2f}',18,color,'end')
            h=y+(-6 if i==0 else 6)
            c.line(x(min(points)),h,x(max(points)),h,color,2)
            c.dot(x(mid),h,color,i==1)
    c.text(24,418,'Each mark shows the geometric mean of four graph medians. Lines show the observed range.',17)
    c.text(24,445,'The scale is logarithmic. A ratio above 1 favors mostar-graphs. Timings exclude input conversion.',17)
    c.text(24,471,'68–564 vertices  ·  Markers identify computers. Ratios include all differences between the scorers.',16,INK)
    return c.svg()


def paired(hosts):
    cases=[(key, i) for key in ('mac','linux') for i in range(4)]
    c=Chart(642, 'mostar-graphs  ·  Effect of the shared-neighbor optimization',
            'Cyclic graph  ·  564 vertices  ·  20,320 edges  ·  diameter 4  ·  Mostar index 16')
    c.dot(31,106,BLUE)
    c.text(47,112,'mostar-graphs · Shared neighbors (ours)',19,BLUE)
    c.dot(467,106,RUST,True)
    c.text(483,112,'Baseline · Packed BFS (shortcut off)',19,RUST)
    c.text(24,142,'Both builds use the same C++17 scorer. BFS means breadth-first search. Lower time is better.',17)
    c.line(24,155,876,155,INK,.8)
    c.lines.append('<g transform="translate(0 65)">')
    c.text(24,115,'Vertex order')
    c.text(322,115,'Ours (ms)',17,BLUE,'end')
    c.text(436,115,'BFS (ms)',17,RUST,'end')
    pairs=[]
    for key,layout in cases:
        r,=[r for r in hosts[key] if r['n']==564 and r['layout']==layout]
        pairs.append([median(r['wall'][k])/1e6 for k in ('current','disabled')])
    span=max(max(v) for v in pairs)
    step=next(k for k in (.1,.2,.25,.5,1,2,5,10) if 4*k>=span)
    x=lambda z:468+96*z/step
    for i in range(5):
        c.line(x(i*step),130,x(i*step),442)
        c.text(x(i*step),115,f'{i*step:g}',16,INK,'middle')
    c.line(24,130,876,130,INK)
    for j,((key,layout),(a,b)) in enumerate(zip(cases,pairs)):
        y=151+38*j+(7 if j>=4 else 0)
        host='Mac' if key=='mac' else 'Linux VM'
        c.text(24,y+6,host+(' · original' if not layout else f' · shuffle {layout}'))
        c.text(322,y+6,f'{a:.3f}',18,BLUE,'end')
        c.text(436,y+6,f'{b:.3f}',18,RUST,'end')
        c.line(x(a),y-5,x(b),y+5,'#8b9399',1.6)
        c.dot(x(a),y-5,BLUE)
        c.dot(x(b),y+5,RUST,True)
    c.line(24,286,876,286)
    c.line(24,443,876,443,INK,1.3)
    c.text(24,470,'Median of eight calls after warm-up. Packed BFS ran last in each round. Both builds returned 16.',17)
    c.line(24,485,876,485,INK,.8)
    c.text(24,508,'Separate Mac test  ·  10,000 vertices  ·  earlier scorer  ·  median of three calls on packed edges',18,INK)
    t=large()
    c.text(24,542,f"Ours · Shared neighbors   {t['formula']:.3f} s",22,BLUE)
    c.text(463,542,f"Baseline · Queue BFS   {t['direct']:.3f} s",22,RUST)
    c.line(24,561,876,561,INK,1.3)
    c.lines.append('</g>')
    return c.svg()


def figures(hosts):
    return {RUN/'families.svg':ratios(hosts), RUN/'shared-neighbors.svg':paired(hosts)}


if __name__=='__main__':
    for path,content in figures(table()[0]).items():
        path.write_text(content)
