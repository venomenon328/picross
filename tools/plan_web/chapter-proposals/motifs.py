import math, sys
from pencil import *
from pencil import Art
RED=(196,48,38); WOOD=(150,98,58); DARK=(84,58,44); GOLD=(214,166,72); CREAM=(240,226,196); GREEN=(86,122,70); STONE=(166,158,146)
def rect(x0,y0,x1,y1): return [(x0,y0),(x1,y0),(x1,y1),(x0,y1)]
def lerp(a,b,t): return (a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t)
def quad(a,b,c,d,u0,v0,u1,v1):  # a tl, b tr, c br, d bl
    f=lambda u,v: lerp(lerp(a,b,u),lerp(d,c,u),v)
    return [f(u0,v0),f(u1,v0),f(u1,v1),f(u0,v1)]

def torii():
    A=Art(); v=(206,62,40)
    A.fill(smooth([(8,93),(20,90),(50,91),(82,90),(93,93),(80,97),(50,98),(20,97)]),(150,150,118),angle=0,line=.25)
    for s in(1,-1):
        X=lambda x:50+s*(x-50)
        A.fill([(X(23),88),(X(33.5),88),(X(34.5),94),(X(22),94)],(62,56,56),angle=80)
        m=A.fill([(X(26.5),26),(X(33),26),(X(32.8),88),(X(24),88)],v,angle=85,relief=2.4,depth=.42)
        A.hatch(m*(np.mgrid[0:N,0:N][1]/A.k>(28.5 if s>0 else 71)),80,1.0,.18,(110,20,18),.4)
    A.fill(rect(16,37,84,43.5),v,angle=0,relief=1.8,depth=.4); A.shadow(rect(22,43.5,78,46),.45,.6)
    for x in(20.5,75.5): A.fill(rect(x,35.6,x+4,45),(176,44,30),angle=80,relief=1)
    m=A.fill(rect(45,27,55,38),(70,60,58),angle=80); A.fill(rect(46.4,28.6,53.6,36.5),GOLD,angle=80,line=.25)
    for y in(30.2,32.4,34.6): A.stroke([(48.6,y),(51.4,y)],.5); 
    A.stroke([(50,29.5),(50,35.8)],.45)
    low=smooth([(10,21),(30,24),(50,25),(70,24),(90,21)],False); A.fill(low+[(88,27.6),(70,29.6),(50,30.2),(30,29.6),(12,27.6)],v,angle=0,relief=1.6,depth=.4)
    A.shadow([(20,30),(80,30),(78,32.5),(22,32.5)],.4,.6)
    top=smooth([(4,11.5),(16,15.5),(32,18),(50,18.8),(68,18),(84,15.5),(96,11.5)],False)
    bot=smooth([(92.5,20),(84,22.6),(68,24.8),(50,25.6),(32,24.8),(16,22.6),(7.5,20)],False)
    m=A.fill(top+bot,(66,60,62),angle=5,relief=2,depth=.5)
    A.hatch(m,5,1.2,.2,(20,18,22),.4)
    return A

def daruma():
    A=Art()
    body=smooth([(50,8),(68,11),(83,24),(90,44),(89,66),(79,84),(62,92.5),(38,92.5),(21,84),(11,66),(10,44),(17,24),(32,11)])
    m=A.fill(body,(204,44,36),angle=50,relief=11,depth=.5,line=.6)
    ys,xs=np.mgrid[0:N,0:N]/A.k
    A.hatch(m*(np.clip((xs+ys-105)/40,0,1)),50,1.3,.24,(96,12,18),.6)
    face=smooth([(50,24),(60,20),(71,23),(78,34),(77,48),(68,58),(50,62),(32,58),(23,48),(22,34),(29,23),(40,20)])
    f=A.fill(face,(246,222,192),angle=30,relief=5,depth=.22,line=.5)
    for s in(1,-1):
        X=lambda x:50+s*(x-50)
        A.fill(smooth([(X(54),31),(X(62),25.5),(X(72),27),(X(76),34),(X(70),31.5),(X(62),31.5),(X(56),35)]),(44,38,38),angle=20,line=.25,relief=1)
        A.fill(ellipse(X(63.5),40.5,7,6.2),(252,248,238),relief=2,depth=.2,line=.55)
        A.fill(ellipse(X(62.5),41,3.3,3.5),(34,28,30),line=0,relief=1); A.fill(ellipse(X(62.5)-1.1,39.8,.9,.9),(255,255,255),line=0,tex=0)
        for i in range(4): A.stroke(smooth([(X(55+i*1.5),52+i*.6),(X(62+i*2),51.5+i*1.6),(X(69+i*1.4),55-i*.2)],False),.75,(40,34,34),taper=True)
        g=smooth([(X(60),70),(X(70),67),(X(79),70),(X(81),76),(X(74),82),(X(64),80),(X(69),75)],False)
        A.stroke(g,1.7,(226,176,66),.95); A.stroke(smooth([(X(83),40),(X(86.5),52),(X(84),63)],False),1.3,(226,176,66),.95)
    A.stroke(smooth([(48,40),(46.6,47),(50,49.5),(53.4,47),(52,40)],False),.55)
    A.stroke(smooth([(43,56),(50,54.6),(57,56)],False),1.0,(150,38,34))
    for y in(70,79): A.fill([(50,y-4.6),(54.4,y),(50,y+4.6),(45.6,y)],(226,176,66),relief=1,line=.3)
    return A

def windmill():
    A=Art(); ys,xs=np.mgrid[0:N,0:N]/A.k
    A.fill(smooth([(14,93),(30,89.5),(50,90),(72,89.5),(88,93),(70,97),(48,98),(26,97)]),(126,148,84),angle=10,line=.25)
    A.fill([(36,72),(64,72),(67,92),(33,92)],(168,92,66),angle=0,relief=4,depth=.35)
    for i,y in enumerate((75,78,81,84,87,90)):
        A.stroke([(35.4-(y-72)*.14,y),(64.6+(y-72)*.14,y)],.18,(100,48,36),.6)
        for x in range(36+(i%2)*2,66,4): A.stroke([(x,y-3),(x,y)],.16,(100,48,36),.55)
    A.fill([(45,79),(50,76.6),(55,79),(55,92),(45,92)],(70,104,84),angle=88); A.stroke([(50,77),(50,92)],.25)
    A.fill(rect(28,69.5,72,72.5),(214,196,160),angle=0,relief=1)
    for x in range(29,73,4): A.stroke([(x,64),(x,69.5)],.4,(120,92,66))
    A.stroke([(28,64),(72,64)],.6,(120,92,66)); 
    for x in(31,69): A.stroke([(x,72.5),(36 if x<50 else 64,80)],.6,(110,80,58))
    t=[(41,34),(59,34),(64.5,69.5),(35.5,69.5)]; m=A.fill(t,(150,120,86),angle=75,relief=5,depth=.45)
    for u in(.28,.72): A.stroke([lerp(t[0],t[1],u),lerp(t[3],t[2],u)],.4)
    for k in range(1,12): A.stroke([lerp(t[0],t[3],k/12),lerp(t[1],t[2],k/12)],.16,(80,56,40),.55)
    A.hatch(m*(xs>50+(ys-34)*.09),75,1.0,.18,(60,40,30),.5)
    for y in(45,58): A.fill(rect(47.4,y,52.6,y+6),(236,232,220),relief=1); A.stroke([(50,y),(50,y+6)],.25); A.stroke([(47.4,y+3),(52.6,y+3)],.25)
    A.fill(smooth([(38.5,34.5),(40,27),(46,21.5),(54,21.5),(60,27),(61.5,34.5)],False),(74,66,62),angle=60,relief=3,depth=.5)
    hub=(50,29)
    for ang in(38,128,218,308):
        r=math.radians(ang); d=(math.cos(r),math.sin(r)); n=(-d[1],d[0])
        P=lambda a,b:(hub[0]+d[0]*a+n[0]*b,hub[1]+d[1]*a+n[1]*b)
        sail=[P(9,.6),P(33,.6),P(33,8.4),P(9,8.4)]
        A.fill(sail,(238,222,188),angle=-ang,relief=1.6,depth=.2,line=.35)
        for k in range(1,8): A.stroke([P(9+3*k,.6),P(9+3*k,8.4)],.24,(112,80,54),.8)
        for b in(3.2,5.8): A.stroke([P(9,b),P(33,b)],.22,(112,80,54),.8)
        A.fill([P(0,-.9),P(34,-.6),P(34,.6),P(0,.9)],(122,76,48),angle=-ang,relief=.6,line=.28)
    A.fill(ellipse(*hub,2.6,2.6),(92,64,48),relief=1.2)
    return A

def phonebox():
    A=Art(); R=(200,40,38); ys,xs=np.mgrid[0:N,0:N]/A.k
    A.fill([(29,92),(71,92),(73,97),(27,97)],(150,146,140),angle=0,relief=1.5)
    m=A.fill(rect(31,20,69,92),R,angle=85,relief=4,depth=.4,line=.55)
    A.hatch(m*(xs>65),85,.9,.2,(90,8,14),.6)
    A.fill(rect(28.5,13.5,71.5,21),R,angle=0,relief=1.5); A.shadow(rect(32,21,68,23.5),.45,.6)
    A.fill(smooth([(30,13.5),(33,8.5),(42,5.2),(50,4.4),(58,5.2),(67,8.5),(70,13.5)],False),R,angle=20,relief=3,depth=.45)
    A.fill(rect(34,15,66,19.6),(250,246,232),angle=0,relief=.8,line=.35)
    for i,x in enumerate(np.linspace(37,63,9)):  # lettering only hinted
        A.stroke([(x-.9,17.3),(x+.9,17.3)],.9,(60,54,54),.7)
    A.fill(rect(35,24,65,85),(176,30,32),angle=85,relief=1.4,line=.45)
    ws=(37,42.6,57.4,63)
    for r in range(8):
        y=26+r*7.1
        for a,b in zip(ws,ws[1:]):
            A.fill(rect(a+.5,y,b-.5,y+5.9),(196,220,224),angle=50,relief=1.5,depth=.25,line=.3)
            A.stroke([(a+1.4,y+4.6),(min(b-1,a+4.4),y+1.2)],.45,(250,252,252),.7)
    A.fill(rect(35,85,65,90),(188,36,34),angle=0,relief=1.2,line=.35)
    A.fill(ellipse(38.6,58,.8,2.0),GOLD,relief=.5,line=.25)
    for x in(43,57): pass
    A.fill(smooth([(47,9.6),(48.4,7.6),(50,9),(51.6,7.6),(53,9.6),(52.5,12),(47.5,12)]),GOLD,relief=.8,line=.25)
    return A

def cuckoo():
    A=Art(); ys,xs=np.mgrid[0:N,0:N]/A.k
    for x,y in((42,83),(58,90)):
        A.stroke([(x,60),(x,y-8)],.5,(150,120,60))
        c=smooth([(x,y-9),(x+3.4,y-5),(x+3.8,y),(x+2.4,y+5),(x,y+8),(x-2.4,y+5),(x-3.8,y),(x-3.4,y-5)]); m=A.fill(c,(130,84,52),angle=70,relief=2,depth=.4)
        for g in np.arange(-14,14,2.4):
            A.stroke([(x-6,y+g-4),(x+6,y+g+4)],.22,(60,36,24),.75,clip=m); A.stroke([(x-6,y+g+4),(x+6,y+g-4)],.22,(60,36,24),.75,clip=m)
    A.stroke([(50,60),(50,74)],.55,(110,74,46)); A.fill(ellipse(50,76,4,4),GOLD,relief=2)
    m=A.fill([(29,33),(71,33),(71,64),(29,64)],(158,100,58),angle=5,relief=4,depth=.35,line=.5)
    A.fill([(29,34),(50,13),(71,34)],(158,100,58),angle=5,relief=3,depth=.3)
    for y in range(37,64,4): A.stroke([(29,y),(71,y)],.18,(84,48,28),.5)
    A.fill(smooth([(25,64),(34,63),(50,64.5),(66,63),(75,64),(70,69),(58,68),(50,71.5),(42,68),(30,69)]),(122,74,44),angle=0,relief=1.8,depth=.4)
    # opened door with bird
    A.fill([(43,35),(43,26.5),(46,23),(50,21.6),(54,23),(57,26.5),(57,35)],(58,38,30),angle=80,relief=1.5)
    A.fill([(43,35),(43,26.5),(37.5,24.5),(37.5,34.5)],(190,132,78),angle=80,relief=1); A.fill([(57,35),(57,26.5),(62.5,24.5),(62.5,34.5)],(190,132,78),angle=80,relief=1)
    A.fill(smooth([(46.5,35),(46,30.5),(48,26.6),(51,26.2),(53.2,28.4),(53.6,32),(53,35)]),(110,146,166),angle=60,relief=1.6)
    A.fill([(47,28.4),(43.4,30.2),(47,31)],(232,160,50),relief=.6,line=.28); A.fill(ellipse(49,29,.75,.75),(30,26,28),line=0)
    # dial
    A.fill(ellipse(50,50,12.6,12.6),(94,58,38),relief=1.6,depth=.4); A.fill(ellipse(50,50,10.6,10.6),(246,234,206),relief=3,depth=.2,line=.35)
    for i in range(12):
        t=math.radians(30*i); A.stroke([(50+math.cos(t)*7.7,50+math.sin(t)*7.7),(50+math.cos(t)*9.6,50+math.sin(t)*9.6)],1.0 if i%3==0 else .6,(70,44,32),jitter=.03)
    A.stroke([(50,50),(45.4,45.6)],1.0,(50,34,28)); A.stroke([(50,50),(56.4,43.8)],.8,(50,34,28)); A.fill(ellipse(50,50,1.2,1.2),GOLD,relief=.5,line=.25)
    # roof and leaves
    for s in(1,-1):
        X=lambda x:50+s*(x-50)
        A.fill([(50,8),(X(80),36.5),(X(75.5),40),(50,15.6)],(112,64,40),angle=-45*s,relief=2,depth=.45,line=.5)
        for i in range(1,9): t=i/9; A.stroke([lerp((50,8),(X(80),36.5),t),lerp((50,15.6),(X(75.5),40),t)],.25,(62,34,24),.8)
        for cx,cy,rot,L in((73,45,75,10),(72,57,100,9),(60,16,42,10),(71,26.5,44,10)):
            r=math.radians(rot if s>0 else 180-rot); d=(math.cos(r),math.sin(r)); n=(-d[1],d[0]); P=lambda a,b:(X(cx)+d[0]*a+n[0]*b,cy+d[1]*a+n[1]*b)
            A.fill(smooth([P(-L*.55,0),P(-L*.25,L*.27),P(.1*L,L*.3),P(L*.38,L*.17),P(L*.62,0),P(L*.38,-L*.17),P(.1*L,-L*.3),P(-L*.25,-L*.27)]),(104,134,76),angle=rot,relief=1.4,depth=.35)
            A.stroke([P(-L*.5,0),P(L*.5,0)],.3,(52,70,40)); 
            for a in(-.2,.05,.3):
                for q in(1,-1): A.stroke([P(a*L,0),P((a+.14)*L,q*L*.19)],.2,(52,70,40),.8)
    A.fill(ellipse(50,9,4,4),(170,50,40),relief=1.6); 
    return A

def edelweiss():
    A=Art()
    A.stroke(smooth([(50,46),(51.5,66),(49,82),(46,97)],False),2.6,(62,82,48)); A.stroke(smooth([(50,46),(51.5,66),(49,82),(46,97)],False),1.9,(134,156,104))
    for s,y in((1,72),(-1,80)):
        X=lambda x:50+s*(x-50)
        A.fill(smooth([(X(50),y),(X(60),y-9),(X(72),y-13),(X(80),y-12),(X(72),y-6),(X(61),y-1)]),(140,162,118),angle=-20*s,relief=2,depth=.4); A.stroke(smooth([(X(50),y),(X(62),y-6),(X(78),y-11.5)],False),.3,(70,92,60))
    def bract(ang,L,W,c):
        r=math.radians(ang); d=(math.cos(r),math.sin(r)); n=(-d[1],d[0]); P=lambda a,b:(50+d[0]*a+n[0]*b,40+d[1]*a*.96+n[1]*b)
        A.shadow([P(5,-W*.8),P(L*.7,-W*.9),P(L*.7,W*.9),P(5,W*.8)],.3,1.2)
        m=A.fill(smooth([P(2,-W*.45),P(L*.35,-W),P(L*.68,-W*.82),P(L*.93,-W*.22),P(L,0),P(L*.93,W*.22),P(L*.68,W*.82),P(L*.35,W),P(2,W*.45)]),c,angle=-ang,relief=2.6,depth=.42,tex=.06,line=.45,ink=(74,78,74))
        A.stroke([P(6,0),P(L*.88,0)],.3,(128,136,120),.7)
        for b in(-.55,-.28,.28,.55): A.stroke(smooth([P(8,b*W*.7),P(L*.45,b*W*1.1),P(L*.8,b*W*.7)],False),.2,(150,156,142),.7,taper=True)
    for i in range(7): bract(-90+360/7*(i+.5),30,5.6,(214,218,204))
    for i in range(8): bract(-90+45*i+(6 if i%2 else -4),37 if i%2==0 else 32,6.2,(242,241,230))
    for i in range(6):
        t=math.radians(60*i+20); c=(50+7.2*math.cos(t),40+6.8*math.sin(t))
        A.fill(ellipse(*c,4,3.8),(214,186,92),relief=1.6,depth=.4)
        for k in range(16): u,v=rng.random()*2*math.pi,rng.random()**.5*3; A.fill(ellipse(c[0]+math.cos(u)*v,c[1]+math.sin(u)*v,.5,.5,n=10),(150,112,44) if k%2 else (246,226,142),line=0,tex=0)
    A.fill(ellipse(50,40,4.8,4.6),(224,198,104),relief=1.8,depth=.4)
    for k in range(26): u,v=rng.random()*2*math.pi,rng.random()**.5*3.8; A.fill(ellipse(50+math.cos(u)*v,40+math.sin(u)*v,.55,.55,n=10),(150,112,44) if k%2 else (250,232,152),line=0,tex=0)
    return A

def pagoda():
    A=Art(); ys,xs=np.mgrid[0:N,0:N]/A.k
    A.fill([(20,91),(80,91),(84,97),(16,97)],STONE,angle=0,relief=1.6); A.fill([(24,87),(76,87),(79,91),(21,91)],(184,176,162),angle=0,relief=1.2)
    y=87; 
    tiers=[(21,11.5,35),(18.5,10.2,31.5),(16,9,28),(13.6,8,24.5),(11.2,7,21)]
    boxes=[]
    for hw,h,rw in tiers: boxes.append((y,hw,h,rw)); y-=h+5.2
    for k,(yb,hw,h,rw) in enumerate(boxes):
        yt=yb-h
        m=A.fill(rect(50-hw,yt,50+hw,yb),(186,62,44),angle=88,relief=4,depth=.35)
        A.hatch(m*(xs>50+hw*.55),88,.9,.2,(80,14,14),.5)
        n=5
        for i in range(n):
            a=50-hw+2*hw*i/n; b=a+2*hw/n
            if i==n//2: A.fill([(a+.7,yb),(a+.7,yt+4),((a+b)/2,yt+2.6),(b-.7,yt+4),(b-.7,yb)],(66,40,34),angle=88,relief=1,line=.3)
            else:
                A.fill(rect(a+.8,yt+3.4,b-.8,yb-2.6),(238,214,162),angle=88,relief=.8,line=.28)
                A.stroke([((a+b)/2,yt+3.4),((a+b)/2,yb-2.6)],.22); A.stroke([(a+.8,(yt+yb+.8)/2),(b-.8,(yt+yb+.8)/2)],.22)
        A.fill(rect(50-hw-1.2,yb-1.6,50+hw+1.2,yb),(206,160,84),angle=0,relief=.6,line=.3)
        A.shadow(rect(50-hw,yt,50+hw,yt+3),.5,.7)
        nw=(tiers[k+1][0] if k<4 else 4)+1.5; top=yt-5.6
        L=smooth([(50-nw,top),(50-nw-(rw-nw)*.45,yt-2.6),(50-rw+2,yt-.2),(50-rw-2.4,yt-3.2)],False)
        Rr=[(100-x,q) for x,q in L]
        roof=L+[(50-rw+1.4,yt+2.2)]+smooth([(50-rw+1.4,yt+2.2),(50,yt+2.9),(50+rw-1.4,yt+2.2)],False)+Rr[::-1]
        r=A.fill(roof,(72,112,104),angle=80,relief=1.8,depth=.5,line=.5)
        for i in range(-9,10):
            t=i/9; A.stroke([(50+t*nw,top),(50+t*(nw+(rw-nw)*.5),yt-2.2),(50+t*(rw-1),yt+2.3)],.22,(30,58,54),.8,clip=r)
        A.stroke(smooth([(50-rw+1.4,yt+2),(50,yt+2.8),(50+rw-1.4,yt+2)],False),.8,(214,170,84),.95)
        for s in(-1,1): A.stroke([(50+s*(rw-.4),yt+1.8),(50+s*(rw-.4),yt+3.6)],.3); A.fill(ellipse(50+s*(rw-.4),yt+4.4,.9,1.1),GOLD,relief=.4,line=.25)
    t=boxes[-1][0]-boxes[-1][2]-5.4
    A.fill([(48.8,t+.6),(49.4,t-11),(50.6,t-11),(51.2,t+.6)],GOLD,relief=.5,line=.3)
    for i,w in enumerate((3.2,2.7,2.2,1.7)): A.fill(ellipse(50,t-1.6-i*2.3,w,.9),GOLD,relief=.6,line=.3)
    A.fill(ellipse(50,t-12,1.4,1.6),GOLD,relief=.7,line=.3)
    return A

def lantern():
    A=Art(); ys,xs=np.mgrid[0:N,0:N]/A.k
    A.stroke(smooth([(50,14),(47,8),(50,3),(53,8),(50,14)],False),.9,(196,144,54))
    for i in range(15):
        x=50+(i-7)*.75; A.stroke(smooth([(50+(i-7)*.35,74),(x,84),(50+(i-7)*1.0+rng.normal()*.3,97)],False),.62,(200+rng.integers(-24,12),44,36),.95)
    A.fill(smooth([(46.6,70),(53.4,70),(54.4,74),(53,78),(47,78),(45.6,74)]),GOLD,relief=1.4,depth=.4)
    A.stroke([(46.6,76.6),(53.4,76.6)],.35)
    body=ellipse(50,41,37,24.5); m=A.fill(body,(208,42,34),angle=60,relief=9,depth=.5,line=.6)
    glow=np.exp(-(((xs-43)/17)**2+((ys-37)/13)**2)); A._over(np.array([250,170,84.]),m*glow*.5)
    A.hatch(m*np.clip((xs-60)/26,0,1),70,1.2,.22,(90,8,16),.6)
    for f in(.2,.42,.63,.8,.93):
        for s in(-1,1): A.stroke(ellipse(50,41,37*f,24.5,0,-90,90,40) if s>0 else ellipse(50,41,37*f,24.5,0,90,270,40),.42,(122,16,20),.85)
    A.stroke([(50,16.5),(50,65.5)],.42,(122,16,20),.85)
    # golden ornament
    G=(238,190,82)
    A.fill(ellipse(50,41,10.6,10.6),G,relief=2,depth=.35,line=.35); A.fill(ellipse(50,41,8.6,8.6),(196,38,32),relief=1.6,line=.3)
    for a in range(0,360,90):
        t=math.radians(a+45); A.fill(ellipse(50+math.cos(t)*3.5,41+math.sin(t)*3.5,3.3,2.2,a+45),G,relief=1,line=.28)
    A.fill(ellipse(50,41,1.6,1.6),G,relief=.6,line=.28)
    for y0,y1,w in((13.5,19.5,15),(62.5,68.5,15)):
        A.fill([(50-w+1.5,y0),(50+w-1.5,y0),(50+w,y0+1.5),(50+w,y1-1.5),(50+w-1.5,y1),(50-w+1.5,y1),(50-w,y1-1.5),(50-w,y0+1.5)],G,angle=0,relief=1.8,depth=.45,line=.45)
        for x in np.arange(50-w+2.5,50+w-1,2.5): A.stroke([(x,y0+1.3),(x,y1-1.3)],.3,(150,96,34),.8)
    return A
if __name__=='__main__':
    for n in sys.argv[1:] or ['torii','daruma','windmill','phonebox','cuckoo','edelweiss','pagoda','lantern']:
        globals()[n]().save(f'{n}.png'); print(n,flush=True)
