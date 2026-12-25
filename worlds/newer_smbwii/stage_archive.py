"""Read the user's U8/LZ stage containers without packaging their contents."""
import struct
from .map_patch import unpack_map


def archive_files(data):
    if data[:4]!=b'U\xaa8-':data=unpack_map(data)
    if data[:4]!=b'U\xaa8-' or len(data)<32:raise ValueError('Invalid U8 archive')
    root=struct.unpack_from('>I',data,4)[0]
    if root+12>len(data):raise ValueError('Invalid U8 root')
    count=struct.unpack_from('>I',data,root+8)[0];strings=root+count*12
    if not 1<=count<=4096 or strings>len(data):raise ValueError('Invalid U8 table')
    for i in range(1,count):
        kind_name,offset,size=struct.unpack_from('>III',data,root+i*12)
        if kind_name>>24:continue
        start=strings+(kind_name&0xFFFFFF)
        if start>=len(data) or offset+size>len(data):raise ValueError('Invalid U8 file bounds')
        end=data.index(b'\0',start)
        yield data[start:end].decode('ascii'),data[offset:offset+size]
