import math
import unittest
from tools.engineering.excavation import (
    PlugStage, PressureLayer, ToeLayer, BondLayer, check_confined_base_heave,
    integrate_layered_wall_pressure, check_anchored_wall_toe, check_tieback_bond_geometry,
)


class ExcavationTests(unittest.TestCase):
    def test_plug_stages_and_action_margin(self) -> None:
        stages=[PlugStage(id="initial",base_elevation_ft=90,confined_head_ft=100),
                PlugStage(id="target",base_elevation_ft=90,confined_head_ft=92,head_confirmed=True)]
        r=check_confined_base_heave(80,100,120,stages,.9,1.5,60,93)
        a,b=r["stages"]
        self.assertAlmostEqual(a["fs"],.9)
        self.assertAlmostEqual(b["fs"],1.5)
        self.assertEqual(b["maximum_head_ft"],92)
        self.assertTrue(b["conditional_pass"])
        self.assertFalse(b["action_head_within_limit"])
        self.assertFalse(r["all_numeric_pass"])
        self.assertFalse(r["all_stage_heads_confirmed"])

    def test_plug_breach_and_no_uplift(self) -> None:
        r=check_confined_base_heave(0,10,120,[PlugStage(id="breach",base_elevation_ft=0,confined_head_ft=-1),
                                      PlugStage(id="dry",base_elevation_ft=5,confined_head_ft=-1)],.9,1.5)
        self.assertFalse(r["stages"][0]["numeric_pass"])
        self.assertIsNone(r["stages"][0]["fs"])
        self.assertTrue(r["stages"][1]["numeric_pass"])

    def test_pressure_exact_triangle_and_water(self) -> None:
        l=[PressureLayer(id="soil",bottom_elevation_ft=0,total_weight_pcf=120,earth_coefficient=.5)]
        r=integrate_layered_wall_pressure(10,0,10,l,0,10,None,60)
        self.assertAlmostEqual(r["soil_force_plf"],1500)
        self.assertAlmostEqual(r["water_force_plf"],3000)
        self.assertAlmostEqual(r["total_moment_ftlb_per_ft"],30000)
        self.assertAlmostEqual(r["resultant_elevation_ft"],10/3)
        same=integrate_layered_wall_pressure(10,0,10,l,0,10,10,60)
        self.assertAlmostEqual(same["water_force_plf"],0)
        self.assertAlmostEqual(same["base_total_vertical_psf"],1200)
        self.assertAlmostEqual(same["base_effective_vertical_psf"],600)

    def test_pressure_jumps_and_tension_cutoff(self) -> None:
        layers=[PressureLayer(id="top",bottom_elevation_ft=5,total_weight_pcf=100,earth_coefficient=.5),
                PressureLayer(id="bottom",bottom_elevation_ft=0,total_weight_pcf=100,earth_coefficient=1,cohesion_psf=300)]
        r=integrate_layered_wall_pressure(10,0,10,layers,0,0)
        self.assertEqual(len(r["segments"]),3)
        self.assertAlmostEqual(r["soil_force_plf"],625+800)
        self.assertEqual(r["segments"][0]["soil_bottom_psf"],250)
        self.assertEqual(r["segments"][1]["soil_top_psf"],0)
        with self.assertRaises(ValueError):
            integrate_layered_wall_pressure(10,-1,10,layers,0,0)

    def test_toe_unknown_layer_not_credited(self) -> None:
        layers=[ToeLayer(id="clay",bottom_ft=0,undrained_su_psf=1000),ToeLayer(id="sand",bottom_ft=-1)]
        r=check_anchored_wall_toe(5,-1,15,12000,120000,2000,layers,1.5,1.5,5,0)
        self.assertEqual(r["uncredited_embedment_ft"],1)
        self.assertAlmostEqual(r["passive_force_plf"],10000)
        self.assertAlmostEqual(r["passive_moment_ftlb_per_ft"],125000)
        self.assertFalse(r["rotation_numeric_pass"])
        self.assertFalse(r["all_embedment_parameters_supplied"])
        self.assertAlmostEqual(r["anchor_axial_kip"],(12000-10000/1.5)*5/1000)
        with self.assertRaises(ValueError):
            check_anchored_wall_toe(5,-1,15,12000,120000,5000,layers,1.5,1.5,5,0)

    def test_bond_geometry_and_missing_capacity(self) -> None:
        layers=[BondLayer(id="upper",bottom_ft=90,ultimate_bond_stress_psi=10),
                BondLayer(id="lower",bottom_ft=80,ultimate_bond_stress_psi=20)]
        r=check_tieback_bond_geometry(100,30,10,20,6,20,2,layers,40,1.33,.75)
        self.assertAlmostEqual(r["bond_start_ft"],95)
        self.assertAlmostEqual(r["bond_end_ft"],85)
        self.assertAlmostEqual(r["layers"][0]["bond_length_ft"],10)
        self.assertAlmostEqual(r["layers"][1]["bond_length_ft"],10)
        self.assertAlmostEqual(r["credited_ultimate_kip"],math.pi*6*12*10*30/1000)
        self.assertTrue(r["bond_numeric_pass"])
        self.assertAlmostEqual(r["proof_load_kip"],26.6)
        layers[1]=BondLayer(id="lower",bottom_ft=80)
        r=check_tieback_bond_geometry(100,30,10,20,6,20,2,layers)
        self.assertAlmostEqual(r["unknown_bond_length_ft"],10)
        self.assertIsNone(r["bond_numeric_pass"])
        self.assertIsNone(r["proof_within_tendon_capacity"])
