"""Two lightweight offline games for waiting during video generation."""
import random, tkinter as tk
from tkinter import ttk
def open_2048(parent):
    w=tk.Toplevel(parent); w.title("等候小憩 · 2048"); n=tk.StringVar(); ttk.Label(w,textvariable=n).pack(pady=8)
    c=tk.Canvas(w,width=320,height=320,bg="#faf3e0",highlightthickness=0); c.pack(padx=12)
    st={"grid":[[0]*4 for _ in range(4)],"score":0}
    def add():
        z=[(i,j) for i in range(4) for j in range(4) if not st["grid"][i][j]]
        if z:
            i,j=random.choice(z); st["grid"][i][j]=2 if random.random()<.9 else 4
    def draw():
        c.delete("all"); colors={0:"#eee4da",2:"#eee4da",4:"#ede0c8",8:"#f2b179",16:"#f59563",32:"#f67c5f",64:"#f65e3b",128:"#edcf72",256:"#edcc61",512:"#edc850",1024:"#edc53f",2048:"#edc22e"}
        for i in range(4):
            for j in range(4):
                v=st["grid"][i][j]; x=j*80;y=i*80;c.create_rectangle(x+4,y+4,x+76,y+76,fill=colors.get(v,"#3c3a32"),outline="")
                if v:c.create_text(x+40,y+40,text=str(v),font=("Helvetica",20,"bold"),fill="#776e65" if v<8 else "white")
        n.set(f"得分 {st['score']} · 方向键移动 · 回车重开")
    def move(e):
        if e.keysym=="Return": st["grid"]=[[0]*4 for _ in range(4)];st["score"]=0;add();add();draw();return
        d={"Left":(0,-1),"Right":(0,1),"Up":(-1,0),"Down":(1,0)}.get(e.keysym)
        if not d:return
        changed=False
        for k in range(4):
            line=[st["grid"][k][j] for j in range(4)] if d[0]==0 else [st["grid"][i][k] for i in range(4)]
            if d in ((0,1),(1,0)):line.reverse()
            vals=[x for x in line if x]
            out=[];i=0
            while i<len(vals):
                if i+1<len(vals) and vals[i]==vals[i+1]:out.append(vals[i]*2);st["score"]+=vals[i]*2;i+=2
                else:out.append(vals[i]);i+=1
            out += [0]*(4-len(out));
            if d in ((0,1),(1,0)):out.reverse()
            old=[st["grid"][k][j] for j in range(4)] if d[0]==0 else [st["grid"][i][k] for i in range(4)]
            if out!=old:changed=True
            for j,v in enumerate(out):
                if d[0]==0:st["grid"][k][j]=v
                else:st["grid"][j][k]=v
        if changed:add();draw()
    w.bind("<KeyPress>",move);w.focus_set();st["grid"]=[[0]*4 for _ in range(4)];add();add();draw()
def open_memory(parent):
    w=tk.Toplevel(parent);w.title("等候小憩 · 记忆翻牌");n=tk.StringVar(value="配对相同图案");ttk.Label(w,textvariable=n).pack(pady=8)
    vals=list("AABBCCDDEEFF");random.shuffle(vals);buttons=[];open_idx=[];matched=set();busy=[False]
    def click(i):
        if busy[0] or i in matched or i in open_idx:return
        buttons[i].config(text=vals[i]);open_idx.append(i)
        if len(open_idx)==2:
            a,b=open_idx
            if vals[a]==vals[b]:matched.update(open_idx);open_idx.clear();n.set(f"已配对 {len(matched)//2}/6")
            else:
                busy[0]=True
                def hide():
                    for x in (a,b):buttons[x].config(text="?")
                    open_idx.clear();busy[0]=False
                w.after(650,hide)
    frame=tk.Frame(w);frame.pack(padx=12,pady=8)
    for i in range(12):
        b=tk.Button(frame,text="?",width=5,height=2,command=lambda i=i:click(i));b.grid(row=i//4,column=i%4,padx=3,pady=3);buttons.append(b)
