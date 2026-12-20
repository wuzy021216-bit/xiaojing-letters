"""A fixed version 3-L byte-mode QR for the pendant's short local setup links."""
SIZE=29

def multiply(x,y):
    product=0
    for _ in range(8):
        if y&1:product^=x
        x=(x<<1)^ (0x11d if x&128 else 0)
        y>>=1
    return product

def codewords(payload):
    if len(payload)>53:raise ValueError("setup QR too long")
    data=bytearray(55);bit=0
    def put(value,count):
        nonlocal bit
        for k in range(count-1,-1,-1):
            data[bit//8]|=((value>>k)&1)<<(7-bit%8);bit+=1
    put(4,4);put(len(payload),8)
    for c in payload:put(c,8)
    put(0,4);first=bit//8
    for i in range(first,55):data[i]=0x11 if (i-first)%2 else 0xec
    divisor=bytearray(15);divisor[-1]=1;root=1
    for _ in range(15):
        for j in range(15):
            divisor[j]=multiply(divisor[j],root)^(divisor[j+1] if j<14 else 0)
        root=multiply(root,2)
    check=bytearray(15)
    for c in data:
        factor=c^check[0]
        for j in range(15):
            check[j]=(check[j+1] if j<14 else 0)^multiply(factor,divisor[j])
    return data+check

def matrix(text):
    data=codewords(text.encode())
    m=[bytearray(b"\x02"*SIZE) for _ in range(SIZE)]
    for i in range(SIZE):m[6][i]=m[i][6]=1-i%2
    for cx,cy in ((3,3),(SIZE-4,3),(3,SIZE-4)):
        for y in range(max(0,cy-4),min(SIZE,cy+5)):
            for x in range(max(0,cx-4),min(SIZE,cx+5)):
                m[y][x]=max(abs(x-cx),abs(y-cy)) not in (2,4)
    for dy in range(-2,3):
        for dx in range(-2,3):m[22+dy][22+dx]=max(abs(dx),abs(dy))!=1
    fmt=0x77c4  # format BCH for correction level L, mask zero
    for i in range(15):
        b=(fmt>>i)&1
        if i<6:m[i][8]=b
        elif i==6:m[7][8]=b
        elif i==7:m[8][8]=b
        elif i==8:m[8][7]=b
        else:m[8][14-i]=b
        if i<8:m[8][SIZE-1-i]=b
        else:m[SIZE-15+i][8]=b
    m[SIZE-8][8]=1
    bit=0;right=SIZE-1;up=True
    while right>0:
        if right==6:right-=1
        for step in range(SIZE):
            y=SIZE-1-step if up else step
            for x in (right,right-1):
                if m[y][x]!=2:continue
                value=(data[bit//8]>>(7-bit%8))&1 if bit<len(data)*8 else 0
                m[y][x]=value^((x+y)%2==0);bit+=1
        right-=2;up=not up
    return m

def draw(lcd,text,x,y,scale=5):
    grid=matrix(text);side=(SIZE+8)*scale
    white=b"\xff\xff"*side;black=b"\x00\x00"*scale
    for r in range(-4,SIZE+4):
        line=bytearray(white)
        if 0<=r<SIZE:
            for col,dark in enumerate(grid[r]):
                if dark:
                    start=(col+4)*scale*2;line[start:start+len(black)]=black
        for n in range(scale):lcd.blit(line,x,y+(r+4)*scale+n,side,1)
