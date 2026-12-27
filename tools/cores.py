def graph(u,v):
    H,k=25,28
    G={}
    def link(a,b):
        G.setdefault(a,set()).add(b)
        G.setdefault(b,set()).add(a)
    sizes=[1,u,50+u,100,100,50+v,v,1]
    for i in range(7):
        for a in range(sizes[i]):
            for b in range(sizes[i+1]):link(('Y',i,a),('Y',i+1,b))
    def ids(t,i):
        return range(H*k if i in (0,7) else H+(v if i==3 else u if i==4 else 0)*(t=='P'))
    def end(d,x,y,w):
        loss=4-w
        def neutral(a):return a<25
        def bad(a):return 25<=a<25+loss
        def spare(a):return a>=25+loss
        if d==0:return not(neutral(x) or neutral(y))
        if d==10:return not(bad(x) or bad(y))
        a=d-1-(d>10)
        if bad(x) or bad(y): m=20*int(x==y)
        elif spare(x) and spare(y):m=0
        elif spare(x) or spare(y):m=2-int(min(x,y)<loss)
        elif (x-y)%25 in (1,24):m=12
        elif x==y:m=46-loss-24-(3-loss)*(2-int(x<loss))
        else:m=0
        return a>=m
    for i in range(8):
        for t in 'PQ':
            for a in ids(t,i):
                if i<7:
                    for b in ids(t,i+1):
                        if a%H==b%H:link((t,i,a),(t,i+1,b))
                if t=='Q':continue
                for b in ids('Q',i):
                    d=(b-a)%H
                    if i in (0,7):ok=end(d,a//H,b//H,u if i else v)
                    elif i in (1,6):ok=False
                    elif i in (2,5):ok=d in (0,1,2,3,4,5,9)
                    else:
                        j=1 if i==3 else 3
                        w=v if i==3 else u
                        ok=not((d==j and a<25) or (d==j+1 and a>=w))
                    if ok:link(('P',i,a),('Q',i,b))
    for i in (0,7):
        for a in range(H*k):link(('P',i,a),('d',i,0))
        link(('Y',i,0),('d',i,0))
    return G

def masks_for(G):
    for (t,i,a),adj in G.items():
        if t in ("P","Q") and i in (0,7):
            assert sum(r in ("P","Q") and j==i for r,j,b in adj)>350
    nodes=list(G)
    idx={v:i for i,v in enumerate(nodes)}
    real=sum(1<<i for i,v in enumerate(nodes) if v[0]!='d')
    return nodes,real,[sum(1<<idx[w] for w in G[v]) for v in nodes]
def sums(u,v):
    nodes,real,masks=masks_for(graph(u,v))
    counts={}
    for start,(t,i,a) in enumerate(nodes):
        if t=='d':continue
        front=seen=1<<start
        dist=total=0
        while front:
            total+=dist*(front&real).bit_count()
            nxt=0
            while front:
                bit=front & -front
                nxt |= masks[bit.bit_length()-1]
                front ^= bit
            front=nxt & ~seen
            seen |= front
            dist+=1
        assert seen.bit_count()==len(nodes)
        channel=(a%25<v)+(a%25<u) if t=='P' else 0
        adjusted=total+(v-u)*i+2*channel+2*(t=='Y' and 0<i<7)
        counts.setdefault(t,set()).add(adjusted)
    d=v-u
    assert len(nodes)-2==3402+3*(u+v)
    expected={'Y':19682+25*(u-1)+16*d,'P':17274+33*(u-1)+20*d,'Q':17578+35*(u-1)+21*d}
    assert counts=={key:{val} for key,val in expected.items()}
    print(u,v,len(nodes)-2,expected,flush=True)
if __name__=='__main__':
    if not __debug__:raise RuntimeError("Do not use -O")
    for p in range(2,8):sums(p//2,(p+1)//2)
