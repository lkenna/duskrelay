import socket
import struct
import unittest

from netframe.wire import Intent, ProtocolError, encode, receive


class TransportTests(unittest.TestCase):
    def test_consecutive_frames(self):
        actions = [
            Intent(0, "move", point=(1, 3)),
            Intent(1, "cast", target=2),
            Intent(2, "brace"),
        ]
        first, second = socket.socketpair()
        with first, second:
            first.sendall(b"".join(map(encode, actions)))
            self.assertEqual([receive(second) for _ in actions], actions)

    def test_invalid_length(self):
        first, second = socket.socketpair()
        with first, second:
            first.sendall(struct.pack("!I", 2**30))
            with self.assertRaises(ProtocolError):
                receive(second)

    def test_truncated_frame(self):
        first, second = socket.socketpair()
        with first, second:
            first.sendall(struct.pack("!I", 80) + b"{")
            first.shutdown(socket.SHUT_WR)
            with self.assertRaises(EOFError):
                receive(second)

    def test_invalid_target(self):
        with self.assertRaises(ProtocolError):
            encode(Intent(2, "cast", target=True))
