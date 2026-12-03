import unittest
from dataclasses import replace
from common.protocol import *
from common.input_manager import EdgeCounters
from common.serial_manager import SerialManager
from common.settings import FIGHT, DAMAGE

class ProtocolTests(unittest.TestCase):
    def test_crc_standard_vector(self):self.assertEqual(crc8(b'123456789'),0xF4)
    def test_key0_status_roundtrip(self):
        snap = Snapshot(linked=True, back=True)
        decoded = Snapshot.decode(snap.encode())
        self.assertTrue(decoded.linked)
        self.assertTrue(decoded.back)

    def test_status_roundtrip(self):
        s=Snapshot(255,0x1234,65535,314,FIGHT,42,0,88,76,1,1,0x1c,0x40,(255,4,7,8,9,10),True,2)
        self.assertEqual(Snapshot.decode(s.encode()),s)
    def test_command_byte_order(self):
        c=command(HITS,0x1234,0x5678,0x9abc,1,2)
        self.assertEqual(c[:12],bytes.fromhex('c3 3c 01 03 34 12 78 56 bc 9a 01 02'))
        self.assertEqual(c[-1],crc8(c[:-1]))
    def test_fragmented_and_corrupt_stream(self):
        p=StatusParser();s=Snapshot();bad=bytearray(s.encode());bad[13]^=1
        wire=b'noise'+bad+s.encode()+s.encode()
        got=[]
        for b in wire:got.extend(p.feed(bytes([b])))
        self.assertEqual(got,[s,s])
        self.assertLess(len(p.buffer),STATUS_SIZE)
    def test_embedded_magic(self):
        s=Snapshot(session=0x5aa5,edges=(165,90,165,90,165,90))
        self.assertEqual(StatusParser().feed(s.encode()),[s])
    def test_deleted_byte_recovers(self):
        s=Snapshot();frame=s.encode()
        self.assertEqual(StatusParser().feed(frame[:7]+frame[8:]+frame),[s])
    def test_bad_values(self):
        with self.assertRaises(ValueError):Snapshot.decode(Snapshot(seconds=100).encode())
    def test_edge_wrap_and_short_tap(self):
        e=EdgeCounters();e.feed((0,255,0,0,0,0),True);e.feed((0,0,0,0,0,0))
        self.assertTrue(e.consume((0,0))[0].punch)
        self.assertFalse(e.consume((0,0))[0].punch)
    def test_baseline_discards_old_edges(self):
        e=EdgeCounters();e.feed((0,0,0,0,0,0));e.feed((1,1,1,1,1,1),True)
        self.assertFalse(e.consume((0,0))[0].jump)

class FakeWire:
    """Byte-accurate device model for host tests; not an HDL simulation."""
    def __init__(self):
        self.rx=bytearray();self.tx=bytearray();self.s=Snapshot();self.drop=0
        self.applied=0;self.closed=False;self.max_write=999
    @property
    def in_waiting(self):return len(self.rx)
    def read(self,n):
        b=bytes(self.rx[:n]);del self.rx[:n];return b
    def close(self):self.closed=True
    def write(self,data):
        n=min(len(data),self.max_write);self.tx.extend(data[:n])
        while len(self.tx)>=13:
            b=bytes(self.tx[:13]);del self.tx[:13]
            assert crc8(b[:-1])==b[-1]
            v,op,ses,seq,rnd,h1,h2=struct.unpack('<BBHHHBB',b[2:12])
            if op==HELLO and ses!=self.s.session:
                self.s=Snapshot(session=ses,round_id=1,linked=True)
            elif op==HITS and ses==self.s.session and seq==(self.s.ack+1)&65535:
                self.s=replace(self.s,ack=seq)
                if rnd==self.s.round_id and self.s.state==FIGHT:
                    self.s=replace(self.s,hp1=max(0,self.s.hp1-DAMAGE[h1]),hp2=max(0,self.s.hp2-DAMAGE[h2]))
                    self.applied+=1
            if self.drop:self.drop-=1
            else:self.rx.extend(self.s.encode())
        return n

class SerialTests(unittest.TestCase):
    def setUp(self):
        self.w=FakeWire();self.m=SerialManager('FAKE',factory=lambda:self.w)
        self.m.poll(0);self.m.poll(.01)
        self.w.s=replace(self.w.s,state=FIGHT,round_id=2)
        self.w.rx.extend(self.w.s.encode());self.m.poll(.02)
    def test_handshake(self):self.assertTrue(self.m.healthy)
    def test_hit_delivered_and_acknowledged(self):
        self.m.hits(0,2);self.m.poll(.03);self.m.poll(.04)
        self.assertEqual(self.m.snapshot.hp2,88);self.assertIsNone(self.m.pending)
    def test_lost_ack_resend_applies_once(self):
        self.w.drop=2;self.m.hits(0,1)
        for i in range(3,40):self.m.poll(i/100)
        self.assertEqual(self.w.applied,1);self.assertEqual(self.m.snapshot.hp2,92)
        self.assertIsNone(self.m.pending)
    def test_stale_round_ack_without_damage(self):
        self.m.hits(0,1);self.w.s=replace(self.w.s,round_id=3)
        self.m.poll(.03);self.m.poll(.04)
        self.assertEqual(self.w.applied,0);self.assertIsNone(self.m.pending)
    def test_controls_freeze_after_stale_status(self):
        self.m.now=.5;self.assertFalse(self.m.healthy)
        self.assertEqual(self.m.controls()[0].mask,0)
    def test_sequence_wrap(self):
        self.m.sequence=65535;self.w.s=replace(self.w.s,ack=65534)
        self.m.hits(1,0);self.m.poll(.03);self.m.poll(.04)
        self.m.hits(1,0);self.m.poll(.05);self.m.poll(.06)
        self.assertEqual(self.w.s.ack,0);self.assertEqual(self.w.s.hp1,84)
    def test_partial_write(self):
        self.w.max_write=3;self.m.hits(0,1)
        for i in range(3,30):self.m.poll(i/100)
        self.assertEqual(self.w.s.hp2,92)
    def test_timeout_reopens_with_new_session(self):
        old=self.m.session;self.w.drop=100
        self.m.poll(1.5)
        self.assertFalse(self.m.ready);self.assertNotEqual(old,self.m.session)
    def test_fpga_reset_rehandshake(self):
        self.m.hits(0,1);self.w.s=Snapshot();self.w.rx.extend(self.w.s.encode())
        for i in range(3,70):self.m.poll(i/100)
        self.assertTrue(self.m.ready);self.assertIsNone(self.m.pending)
        self.assertEqual(self.m.snapshot.hp2,100)

if __name__=='__main__':unittest.main()
