"""Compile production ACK statements + installed NimBLE template overloads.

Host harness replaces hardware/storage only, not ACK serialization. It also
executes the old pointer call to prove the regression detects the original bug.
Run in WSL: python3 mobile/test_ack_native.py (requires g++).
"""
import re
import subprocess
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[1]
    source = (root / 'firmware/src/mobile_ble.cpp').read_text(encoding='utf-8')
    lib = root / 'firmware/.pio/libdeps/esp32c3_ble/NimBLE-Arduino/src'
    value = (lib / 'NimBLEAttValue.h').read_text()
    characteristic = (lib / 'NimBLECharacteristic.h').read_text()
    statements = source[source.index('String ack='):source.index('trace("ACK id=')].strip()
    assert 'status->setValue(reinterpret_cast<const uint8_t*>(ack.c_str()), ack.length());' in statements
    traits = value[value.index('template <typename T, typename = void'):value.index('/**\n * @brief A specialized')]
    templates = value[value.index('    /*********************** Template Functions'):value.index('    /**\n     * @brief Template to return')]
    forward = re.search(r'template<typename T>\s+void\s+setValue\(const T &s\) \{[^}]+\}', characteristic).group()
    code = r'''
#include <cassert>
#include <cstdint>
#include <cstring>
#include <iostream>
#include <string>
#include <type_traits>
#include <utility>
#include <vector>
using namespace std;
''' + traits + r'''
class Value {
 public:
 vector<uint8_t> bytes;
 bool setValue(const uint8_t* p,size_t n) {bytes.assign(p,p+n);return true;}
''' + templates + r'''
};
class Characteristic {
 public:
 Value m_value;
 void setValue(const uint8_t* p,size_t n) {m_value.setValue(p,n);}
''' + forward + r'''
};
struct String: string {
 using string::string;
 String(const string& s):string(s){}
 String(uint32_t n):string(to_string(n)){}
};
String operator+(const String& a,const String& b) {return String(string(a)+string(b));}
struct Hud {uint32_t count;uint32_t benchmarkDisplayCommitCount(){return count;}};
vector<uint8_t> emit(uint32_t id,bool rendered) {
 Characteristic instance;auto status=&instance;
 Hud hud{rendered?8u:7u};auto displayHud=&hud;uint32_t before=7;
''' + statements + r'''
 return instance.m_value.bytes;
}
int main() {
 for(uint32_t id: {1u,12u,123456789u,2147483647u,4294967295u}) {
  for(bool rendered: {true,false}) {
   auto actual=emit(id,rendered);
   string expected=string(rendered?"R:":"A:")+to_string(id);
   assert(actual==vector<uint8_t>(expected.begin(),expected.end()));
   assert(actual.size()==expected.size());
   for(auto b:actual)assert(b!=0);
  }
 }
 assert(emit(1,true)==vector<uint8_t>({0x52,0x3a,0x31}));
 Characteristic old;String ack("R:1");old.setValue(ack.c_str());
 assert(old.m_value.bytes.size()==sizeof(const char*));
 assert(old.m_value.bytes!=emit(1,true));
 Characteristic other;other.setValue("HV1 READY");
 assert(other.m_value.bytes==vector<uint8_t>({'H','V','1',' ','R','E','A','D','Y',0}));
 other.setValue("ERROR overflow");
 assert(other.m_value.bytes.size()==15 && other.m_value.bytes.back()==0);
 cout<<"PASS: production ACK R:1 = 52 3a 31, len3; 10 R/A vectors; no NUL; full uint32; old pointer bug detected; literals audited\n";
}
'''
    folder = root / 'mobile/local-data/ack-regression'
    folder.mkdir(parents=True, exist_ok=True)
    cpp = folder / 'ack_native.cpp'
    exe = folder / 'ack_native'
    cpp.write_text(code)
    subprocess.run(['g++', '-std=c++17', '-Wall', '-Wextra', '-Werror', str(cpp), '-o', str(exe)], check=True)
    result = subprocess.run([str(exe)], text=True, capture_output=True, check=True)
    (root / 'mobile/evidence/ack-native-test.txt').write_text(result.stdout)
    print(result.stdout, end='')


if __name__ == '__main__':
    main()
