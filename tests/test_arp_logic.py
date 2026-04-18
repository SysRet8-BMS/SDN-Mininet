import unittest

from controller.arp_logic import build_arp_reply, learn_host, resolve_ipv4_output


class ArpLogicTests(unittest.TestCase):
    def test_build_arp_reply_for_known_target(self):
        table = {}
        learn_host(table, "10.0.0.2", "00:00:00:00:00:02", 2)

        reply = build_arp_reply(
            table,
            requester_ip="10.0.0.1",
            requester_mac="00:00:00:00:00:01",
            target_ip="10.0.0.2",
            in_port=1,
        )

        self.assertIsNotNone(reply)
        self.assertEqual(reply.target_mac, "00:00:00:00:00:02")
        self.assertEqual(reply.out_port, 1)

    def test_unknown_target_returns_no_reply(self):
        table = {}
        reply = build_arp_reply(
            table,
            requester_ip="10.0.0.1",
            requester_mac="00:00:00:00:00:01",
            target_ip="10.0.0.99",
            in_port=1,
        )
        self.assertIsNone(reply)

    def test_ipv4_output_uses_learned_port(self):
        table = {}
        learn_host(table, "10.0.0.3", "00:00:00:00:00:03", 3)
        self.assertEqual(resolve_ipv4_output(table, "10.0.0.3"), 3)
        self.assertIsNone(resolve_ipv4_output(table, "10.0.0.77"))


if __name__ == "__main__":
    unittest.main()
