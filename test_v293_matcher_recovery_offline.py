import unittest
import v293_matcher_recovery as v

class Recovery(unittest.TestCase):
    def test_numeric(self):
        self.assertTrue(v.number_equal("Sixteen, Maybe Less", "16, Maybe Less"))
        self.assertFalse(v.number_equal("Sixteen, Maybe Less", "17, Maybe Less"))
        self.assertFalse(v.number_equal("Sixteen, Maybe Less", "16, Maybe More"))
        self.assertFalse(v.number_equal("Sixteen, Maybe Less - Live", "16, Maybe Less"))
    def test_credit(self):
        self.assertTrue(v.full_credit("Calexico/Iron & Wine", ["Calexico","Iron & Wine"], "Sixteen, Maybe Less","16, Maybe Less"))
        self.assertTrue(v.full_credit("Simone Tavazzi & Mihalis Safras", ["Mihalis Safras","Simone Tavazzi"], "Leave - Part 1 (Original Mix)","Leave - Part 1 (Original Mix)"))
        self.assertTrue(v.full_credit("Solomun Vs. Ost & Kjex", ["Solomun","Ost & Kjex"], "Federgewicht (Hamburg Version)","Federgewicht - Hamburg Version"))
        self.assertFalse(v.full_credit("Calexico/Iron & Wine", ["Calexico"], "Sixteen, Maybe Less","16, Maybe Less"))
        self.assertFalse(v.full_credit("Solomun Vs. Ost & Kjex", ["Solomun","Ost & Kjex"], "Federgewicht (Hamburg Version)","Federgewicht (Oslo Version)"))
        self.assertTrue(v.full_credit("Jaakko Eino Kalevi Suad Khalifa", ["Jaakko Eino Kalevi","Suad Khalifa"], "Deeper Shadows","Deeper Shadows"))
        self.assertFalse(v.full_credit("Jaakko Eino Kalevi Suad Khalifa", ["Jaakko Eino Kalevi","Khalifa"], "Deeper Shadows","Deeper Shadows"))
    def test_bonus(self):
        self.assertEqual(v.bonus_title("Ouch (Bonus Track)"), "Ouch")
        self.assertIsNone(v.bonus_title("Ouch (Live) (Bonus Track)"))
    def test_search(self):
        a,t = "Calexico/Iron & Wine","Sixteen, Maybe Less"
        q=v.query(a,t,{},1)
        self.assertIn("16, Maybe Less",q)
        self.assertNotEqual(q,v.query(a,t,{"queries":[q]},2))
        self.assertIn("Hamburg Version",v.query("Solomun Vs. Ost & Kjex","Federgewicht (Hamburg Version)",{},1,True))
    def test_retry(self):
        self.assertTrue(v.retry_relevant("Calexico/Iron & Wine","Sixteen, Maybe Less"))
        self.assertTrue(v.retry_relevant("Katzenjammer","Ouch (Bonus Track)"))
        self.assertFalse(v.retry_relevant("AC/DC","Thunderstruck"))
        self.assertFalse(v.retry_relevant("Tired Pony Tribute","All Things At Once"))
        self.assertFalse(v.retry_relevant("GoldLink & Hare Squead","Herside Story"))
    def test_original_mix(self):
        a,t = "Style of Eye","Colores (Original Mix)"
        q = v.original_mix_query(a,t,{},1)
        self.assertEqual(q,'artist:"Style of Eye" track:"Colores"')
        self.assertIn('album:"Colores"',v.original_mix_query(a,t,{"queries":[q]},2))
        self.assertEqual(v.original_mix_query("Other Artist","Another Song - Original Mix",{"queries":['artist:"Other Artist" track:"Another Song"']},2),"Other Artist Another Song")
        self.assertIsNone(v.original_mix_query(a,"Colores (Live) (Original Mix)",{},1))
        self.assertIsNone(v.original_mix_query(a,"Colores (Named Remix)",{},2))
    def test_verified(self):
        self.assertEqual(v.verified_metadata("SALVIA","Pytnha (Rutina)"),("SALVIA","Рутина (Rutina)"))
        self.assertEqual(v.verified_metadata("Msaki x Tubatsi","Madonna"),("Msaki x Tubatsi Mpho Moloi","Madonna"))

if __name__ == "__main__":
    unittest.main()
