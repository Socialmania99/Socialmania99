"""Original Social Mania artwork. All metrics come from the refresh job."""
from html import escape

class Artwork:
    def __init__(self,dark,data):
        self.data = data
        self.dark=dark
        self.ink,self.small,self.muted,self.bg,self.line,self.accent,self.wash,self.pale,self.mid,self.sky,self.category,self.flame=(
        ('#F2F7FF','#B9C9DA','#97AEC9','#101B2C','#2B405B','#75CCFF','#122C48','#1A3656','#283F5F','#45D6FF','#8ED9FF','#4FCFF8') if dark else
        ('#102442','#35506E','#526881','#F8FBFF','#CCDBEC','#065CB9','#E8F3FF','#E1EDFC','#D6E4F7','#0498D9','#075CBA','#087FD4'))
        self.items=[]
    def push(self,s):self.items.append(s)
    def text(self,x,y,txt,z=14,fill=None,weight=500,anchor="start",space=0):
        self.push(f'<text x="{x}" y="{y}" font-size="{z}" fill="{fill or self.ink}" font-weight="{weight}" text-anchor="{anchor}" letter-spacing="{space}">{escape(str(txt))}</text>')
    def rect(self,x,y,w,h,fill,r=0,stroke=None):
        self.push(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}"'+(f' stroke="{stroke}"' if stroke else '')+'/>')
    def circle(self,x,y,r,c):
        self.push(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}"/>')
    def icon(self,x,y,name,color=None,z=19):
        paths={
        'star':'M12 2.7 15 9l6.8 1-4.9 4.8 1.1 6.8-6-3.3-6 3.3 1.1-6.8L2.2 10 9 9Z',
        'commit':'M2 12H7M17 12H22M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0',
        'pull':'M5 7V17M7 5a2 2 0 1 1-4 0 2 2 0 1 1 4 0M7 19a2 2 0 1 1-4 0 2 2 0 1 1 4 0M20 19a2 2 0 1 1-4 0 2 2 0 1 1 4 0M18 17V9a4 4 0 0 0-4-4H11M14 2l-3 3 3 3',
        'code':'M7 6l-6 6 6 6m10 0 6-6-6-6M14 3l-4 18',
        'pulse':'M1 12h5l3-9 5 18 3-9h6',
        'up':'M3 17l6-6 4 4 8-9M14 6h7v7',
        'calendar':'M4 5h16q2 0 2 2v13H2V7Q2 5 4 5M7 3v4m10-4v4M2 10h20M7 14h1m3 0h1m3 0h1m-9 3h1m3 0h1',
        'arrow':'M5 19 19 5M5 5h14v14',
        'mail':'M2 5h20v14H2ZM2 6l10 8 10-8',
        'globe':'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M2 12h20M12 2q-8 9 0 20Q20 11 12 2'}
        self.push(f'<path d="{paths[name]}" transform="translate({x} {y}) scale({z/24})" stroke="{color or self.accent}" stroke-width="1.95" fill="none" stroke-linejoin="round" stroke-linecap="round"/>')
    def save(self,name,w,h,label):
        v=f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img">
<title>{escape(label)}</title>
<defs>
  <linearGradient id="tide" x1="0%" x2="100%" y1="100%" y2="0%"><stop stop-color="#2160EC"/><stop offset="1" stop-color="#22D0F3"/></linearGradient>
  <linearGradient id="panel" x1="0%" x2="100%" y1="80%" y2="0%"><stop stop-color="{self.bg}"/><stop offset=".76" stop-color="{self.bg}"/><stop offset="1" stop-color="{self.wash}"/></linearGradient>
  <linearGradient id="gold" x1="0%" x2="100%"><stop stop-color="#FFDE3C"/><stop offset="1" stop-color="#FFEE83"/></linearGradient>
</defs>
<g font-family="Inter, Segoe UI, Arial, sans-serif">
'''+'\n'.join(self.items)+'</g></svg>'
        return (name+'.svg', v)
    def block(self,x,y,w,h):
        self.push(f'<g transform="translate({x} {y})">')
        self.rect(.75,.75,w-1.5,h-1.5,'url(#panel)',18,self.line)
    def end(self):self.push('</g>')
    def cardheading(self,icon,title):
        self.icon(22,21,icon,self.accent,21)
        self.text(53,38,title,18,self.ink,700)
    def stats(self,x,y):
        self.block(x,y,396,202)
        self.cardheading('pulse','GitHub overview')
        for i,(ico,txt,n) in enumerate([('star','Stars earned',self.data.stars),('commit','Commits · past year',self.data.commits),('pull','Pull requests',self.data.prs)]):
            yy=82+i*43
            self.icon(22,yy-15,ico,self.accent,18)
            self.text(50,yy,txt,14,self.small,500)
            self.text(240,yy,n,min(19,85/len(str(n))),self.ink,700,"end")
            if i<2:self.rect(24,yy+15,216,1,self.line)
        self.circle(317,110,50,self.wash)
        self.push('<circle cx="317" cy="110" r="44" stroke="url(#tide)" stroke-width="5" fill="none"/>')
        self.text(317,120,self.data.rank,30,self.ink,700,'middle')
        self.text(317,179,'RANK',10.5,self.muted,700,'middle',1.7)
        self.end()
    def languages(self,x,y):
        self.block(x,y,396,202)
        self.cardheading('code','Most used languages')
        lang=self.data.languages
        self.push('<clipPath id="bar"><rect x="23" y="59" width="350" height="12" rx="6"/></clipPath><g clip-path="url(#bar)">')
        start=23
        for i,(title,pct,colour) in enumerate(lang):
            size=350*pct/sum(l[1] for l in lang)
            self.rect(round(start,3),59,max(0,round(size-(0 if i==len(lang)-1 else min(1.5,size*.3)),3)),12,'#'+colour)
            start+=size
        self.end()
        for i,(title,pct,colour) in enumerate(lang):
            x=28+(i//3)*185
            y=103+(i%3)*34
            self.circle(x,y-5,5,'#'+colour)
            self.text(x+12,y,title if len(title)<=14 else title[:13]+'…',14 if len(title)<=10 else 11,self.small,500)
            self.text(x+160,y,f'{pct:.2f}%',14,self.ink,700,'end')
        self.end()
    def streak(self,y,mob):
        d=self.data
        current=d.current.dates(d.today.year)
        record=d.longest.dates(d.today.year)
        if mob:
            self.block(0,y,396,245)
            self.text(198,34,'Contribution streaks',18,self.ink,700,'middle')
            self.rect(22,52,352,1,self.line)
            self.text(28,95,d.total,28,self.ink,700)
            self.text(28,117,'Total contributions',14,self.small,600)
            self.text(28,138,d.since,12.5,self.muted)
            self.rect(26,153,172,1,self.line)
            self.text(28,187,d.longest.label(),23,self.ink,700)
            self.text(28,208,'Longest streak',14,self.small,600)
            self.text(28,227,record,12.5 if len(record)<23 else 10,self.muted)
            cx,cy=292,120
        else:
            self.block(0,y,806,174)
            for x in [270,535]:self.rect(x,28,1,118,self.line)
            for x,num,label,dt,ico in [(135,d.total,'Total contributions',d.since,'calendar'),(670,d.longest.length,'Longest streak',record,'up')]:
                self.icon(x-10,23,ico,self.accent,21)
                self.text(x,88,str(num),37,self.ink,700,'middle')
                self.text(x,115,label,15,self.small,600,'middle')
                self.text(x,138,dt,13,self.muted,500,'middle')
            cx,cy=403,66
        self.circle(cx,cy,40,self.wash)
        self.push(f'<circle cx="{cx}" cy="{cy}" r="38" fill="none" stroke="url(#tide)" stroke-linecap="round" stroke-width="4" stroke-dasharray="209 32" transform="rotate(-68 {cx} {cy})"/>')
        self.push(f'<path transform="translate({cx-12} {cy-52})" d="M12 0c2 6-5 7-4 13-2-2-3-3-3-6C-2 16 5 24 12 24s14-9 6-18c0 4-2 5-2 5 1-5-1-9-4-11Z" fill="{self.flame}"/>')
        self.text(cx,cy+12,d.current.length,33 if d.current.length<100 else 24 if d.current.length<1000 else 19,self.ink,700,'middle')
        self.text(cx,cy+61,'Current streak',15,self.accent,700,'middle')
        self.text(cx,cy+82,current,13 if len(current)<21 else 10,self.muted,500,'middle')
        self.end()
def draw(data,dark,mob):
    a=Artwork(dark,data)
    a.stats(0,0)
    a.languages(0 if mob else 410,216 if mob else 0)
    a.streak(432 if mob else 216,mob)
    return a.save('dashboard-'+('small-' if mob else '')+('dark' if dark else 'light'),396 if mob else 806,677 if mob else 390,data.description)
