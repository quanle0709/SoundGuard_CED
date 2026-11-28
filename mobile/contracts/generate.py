"""Regenerate shared golden bytes only after a reviewed contract change."""
from pathlib import Path
import struct
from mobile.server.contract import audio_packet
from soundguard.display.display_transport import encode_hud_frame

def main():
    sid="00112233-4455-6677-8899-aabbccddeeff"
    sg=encode_hud_frame("subtitle","Xin chào, tôi đang nghe tiếng Việt trên kính HearVis.")
    values={"session":sid,"audio":audio_packet(sid,7,12345,bytes.fromhex("0080ff7f0000")).hex(),
            "sg":sg.hex(),"ble":(struct.pack("<2sBIHH",b"HB",1,17,8000,len(sg))+sg).hex()}
    Path(__file__).with_name("golden.properties").write_text("\n".join(f"{k}={v}" for k,v in values.items())+"\n",encoding="ascii")
if __name__=="__main__":main()
