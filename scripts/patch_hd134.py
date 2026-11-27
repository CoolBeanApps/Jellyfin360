#!/usr/bin/env python3
"""Apply the H264-only halfres correction to the exact GPL 0.13.3 homebrew XEX.

This is a narrowly verified PowerPC patch, not an XDK recompilation. It adds
the same hint.codec != AV_CODEC_ID_H264 test as DVDFactoryCodec.cpp, in unused
padding in the existing executable code page. All non-H264 paths are retained.
Only our known plaintext/basic-compressed homebrew image is accepted.
"""
from pathlib import Path
import argparse
import hashlib
import json
import struct

BASE_SHA256='a7ac7138d7dcc1744565ae0b60d71d1bb7c3706cc716af2393948f48f2620912'
ORIGIN=0x824D8AB4
OLD_HIGH=ORIGIN+4
OLD_SKIP=0x824D8B20
CAVE=0x830CF3D4

def u32(b,n):return struct.unpack_from('>I',b,n)[0]
def branch(source,target):
    delta=target-source
    if delta%4 or not -0x2000000<=delta<0x2000000:raise ValueError('Branch out of range')
    return 0x48000000 | (delta & 0x03FFFFFC)

def unpack(data):
    if data[:4]!=b'XEX2':raise ValueError('Not an XEX')
    payload,security,count=u32(data,8),u32(data,16),u32(data,20)
    entries=dict(struct.unpack_from('>II',data,24+i*8) for i in range(count))
    fmt=entries[0x3ff]
    if struct.unpack_from('>HH',data,fmt+4)!=(0,1):raise ValueError('Expected plaintext basic compression')
    digest=hashlib.sha1(data[security+0x17c:payload]+data[:security+8]).digest()
    if digest!=data[security+0x164:security+0x178]:raise ValueError('Invalid header digest')
    image=bytearray();mapping=[];position=payload
    for at in range(fmt+8,fmt+u32(data,fmt),8):
        stored,zero=struct.unpack_from('>II',data,at)
        mapping.append((len(image),len(image)+stored,position))
        image+=data[position:position+stored]+bytes(zero);position+=stored
    if position!=len(data):raise ValueError('Unexpected stored payload size')
    image+=bytes(max(0,u32(data,security+4)-len(image)))
    if image[:2]!=b'MZ':raise ValueError('Missing PE')
    pe=struct.unpack_from('<I',image,0x3c)[0];coff=pe+4;optional=coff+20
    if image[pe:pe+4]!=b'PE\0\0' or struct.unpack_from('<H',image,coff)[0]!=0x1f2:raise ValueError('Wrong PE architecture')
    base=struct.unpack_from('<I',image,optional+28)[0]
    sections=[];table=optional+struct.unpack_from('<H',image,coff+16)[0]
    for n in range(struct.unpack_from('<H',image,coff+2)[0]):
        at=table+n*40
        sections.append(dict(name=bytes(image[at:at+8]).split(b'\0')[0].decode(),offset=at,
                             size=struct.unpack_from('<I',image,at+8)[0],rva=struct.unpack_from('<I',image,at+12)[0],
                             raw_size=struct.unpack_from('<I',image,at+16)[0]))
    return image,mapping,base,sections,security,payload

def repack(original,image,mapping):
    result=bytearray(original)
    for start,end,position in mapping:result[position:position+end-start]=image[start:end]
    return result

def patch(source,destination):
    before=source.read_bytes()
    if hashlib.sha256(before).hexdigest()!=BASE_SHA256:raise ValueError('Unrecognized baseline; refusing patch')
    image,mapping,base,sections,security,payload=unpack(before)
    text=next(s for s in sections if s['name']=='.text')
    if base!=0x82000000 or base+text['rva']+text['size']!=CAVE:raise ValueError('Unexpected text bounds')
    if u32(image,ORIGIN-base)!=0x4099006c:raise ValueError('Unexpected original branch')
    if any(image[CAVE-base:CAVE-base+24]):raise ValueError('Code padding is not unused')
    if text['size']+24>text['raw_size']:raise ValueError('Insufficient code padding')
    # The six instructions neither call functions nor alter the stack/LR.
    # r11 is scratch and is overwritten by both original successor paths.
    words=[0x40990014,0x817e0000,0x2f0b001c,0x419a0008,
           branch(CAVE+16,OLD_HIGH),branch(CAVE+20,OLD_SKIP)]
    struct.pack_into('>I',image,ORIGIN-base,branch(ORIGIN,CAVE))
    for i,word in enumerate(words):struct.pack_into('>I',image,CAVE-base+i*4,word)
    struct.pack_into('<I',image,text['offset']+8,text['size']+24)
    locations=[];start=0
    while True:
        at=image.find(b'0.13.3',start)
        if at<0:break
        if not any(s['name']=='.rdata' and s['rva']<=at<s['rva']+s['size'] for s in sections):raise ValueError('Version outside read-only data')
        image[at:at+6]=b'0.13.4';locations.append(at);start=at+6
    if len(locations)!=6:raise ValueError('Unexpected version literal count')
    after=repack(before,image,mapping)
    # Confirm that neither XEX header nor the compression tables were changed.
    if after[:payload]!=before[:payload] or len(after)!=len(before):raise ValueError('Unexpected container change')
    decoded,_,_,_,_,_=unpack(after)
    if decoded!=image:raise ValueError('Repacking mismatch')
    # The original code page permissions include the padding used above.
    page=0;executable=False
    for n in range(u32(after,security+0x180)):
        word=u32(after,security+0x184+n*24);count=word>>4;kind=word&15
        if page*65536<=CAVE-base<(page+count)*65536:executable=kind==1
        page+=count
    if not executable:raise ValueError('Patch landing page is not executable')
    destination.parent.mkdir(parents=True,exist_ok=True);destination.write_bytes(after)
    changed=sum(a!=b for a,b in zip(before,after))
    return dict(client_version='0.13.4',method='targeted PowerPC patch of known 0.13.3 build',
                xdk_recompiled=False,input_sha256=BASE_SHA256,xex_sha256=hashlib.sha256(after).hexdigest(),
                origin=hex(ORIGIN),cave=hex(CAVE),cave_words=[hex(w) for w in words],
                version_literals_updated=len(locations),changed_bytes=changed,
                file_length_unchanged=True,xex_header_unchanged=True,code_page_executable=True,
                physical_console_tested=False)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('destination',type=Path);p.add_argument('--report',type=Path);a=p.parse_args()
    result=patch(a.source,a.destination)
    if a.report:a.report.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
