import math
import unittest

from archimedes.experiment import CUSTOM, LIQUIDS, MATERIALS, NEUTRAL, Settings, Trial
from archimedes.physics import CLEARANCE, DT, G, Body, Motion, Shape


def advance(motion, seconds):
    for _ in range(round(seconds / DT)):
        motion.step()


class GeometryTests(unittest.TestCase):
    def test_surface_and_full_immersion_for_all_shapes(self):
        for shape in Shape:
            with self.subTest(shape=shape):
                body = Body(shape, 0.008, 650)
                radius = body.height / 2
                self.assertEqual(body.submerged_volume(radius), 0)
                self.assertAlmostEqual(body.submerged_volume(0), body.volume / 2)
                self.assertEqual(body.submerged_volume(-radius), body.volume)
                self.assertEqual(body.submerged_volume(-2 * radius), body.volume)

    def test_quarter_height_is_not_quarter_volume_for_a_sphere(self):
        for shape in Shape:
            with self.subTest(shape=shape):
                body = Body(shape, 0.008, 650)
                fraction = body.submerged_volume(body.height / 4) / body.volume
                expected = 5 / 32 if shape == Shape.SPHERE else 1 / 4
                self.assertAlmostEqual(fraction, expected)

    def test_invalid_inputs_are_rejected(self):
        for volume, density in ((0, 500), (0.008, -1), (float("nan"), 500)):
            with self.subTest(volume=volume, density=density):
                with self.assertRaises(ValueError):
                    Body(Shape.CUBE, volume, density)
        with self.assertRaises(ValueError):
            Motion(Body(Shape.CUBE, 0.008, 650), 0)
        with self.assertRaises(ValueError):
            Motion(Body(Shape.CUBE, 0.008, 650), 1000, -0.1)
        with self.assertRaises(ValueError):
            Motion(Body(Shape.CUBE, 1, 650), 1000)


class MotionTests(unittest.TestCase):
    def test_first_air_step_is_semi_implicit_euler(self):
        motion = Motion(Body(Shape.CUBE, 0.008, 650), 1000)
        motion.place()
        initial_y = motion.y
        motion.step()
        self.assertAlmostEqual(motion.v, -G * DT)
        self.assertAlmostEqual(motion.y, initial_y - G * DT**2)
        self.assertEqual(motion.forces().buoyancy, 0)
        self.assertEqual(motion.forces().drag, 0)

    def test_forces_at_half_immersion(self):
        motion = Motion(Body(Shape.SPHERE, 0.008, 650), 1000)
        motion.v = -0.3
        falling = motion.forces()
        motion.v *= -1
        rising = motion.forces()
        self.assertAlmostEqual(falling.weight, 650 * G * 0.008)
        self.assertAlmostEqual(falling.buoyancy, 1000 * G * 0.004)
        self.assertGreater(falling.drag, 0)
        self.assertAlmostEqual(falling.drag, -rising.drag)
        motion.y = -motion.body.height / 2
        self.assertAlmostEqual(motion.forces().drag, 2 * rising.drag)

    def test_floating_equilibrium_from_both_launch_positions(self):
        for shape in Shape:
            for submerged in (False, True):
                with self.subTest(shape=shape, submerged=submerged):
                    motion = Motion(Body(shape, 0.008, 650), 1000)
                    motion.place(submerged)
                    advance(motion, 28)
                    self.assertAlmostEqual(motion.v, 0, delta=0.003)
                    self.assertAlmostEqual(motion.body.submerged_volume(motion.y) / motion.body.volume, 0.65,
                                           delta=0.003)
                    self.assertEqual(motion.forces().normal, 0)

    def test_neutral_body_stays_at_release_depth(self):
        for shape in Shape:
            with self.subTest(shape=shape):
                motion = Motion(Body(shape, 0.008, 1000), 1000)
                motion.place(True)
                self.assertAlmostEqual(motion.y, -motion.body.height / 2 - CLEARANCE)
                release_y = motion.y
                advance(motion, 5)
                self.assertAlmostEqual(motion.y, release_y)
                self.assertAlmostEqual(motion.v, 0)
                self.assertAlmostEqual(motion.forces().net, 0)

    def test_sink_stops_at_floor_and_reaction_balances_weight(self):
        motion = Motion(Body(Shape.CUBE, 0.008, 7870), 1000)
        motion.place()
        for _ in range(round(4 / DT)):
            motion.step()
            self.assertGreaterEqual(motion.y, motion.floor_y)
        forces = motion.forces()
        self.assertEqual(motion.y, motion.floor_y)
        self.assertEqual(motion.v, 0)
        self.assertGreater(forces.normal, 0)
        self.assertAlmostEqual(forces.net, 0)

    def test_floating_body_releases_from_floor(self):
        motion = Motion(Body(Shape.CUBE, 0.008, 650), 1000)
        motion.y = motion.floor_y
        self.assertEqual(motion.forces().normal, 0)
        motion.step()
        self.assertGreater(motion.y, motion.floor_y)
        self.assertGreater(motion.v, 0)

    def test_extreme_custom_density_ratios_stay_finite(self):
        for body_rho, liquid_rho in ((20, 20000), (20000, 20)):
            with self.subTest(body=body_rho, liquid=liquid_rho):
                motion = Motion(Body(Shape.CUBE, 0.0005, body_rho), liquid_rho)
                motion.place(submerged=True)
                for _ in range(round(6 / DT)):
                    motion.step()
                    self.assertTrue(math.isfinite(motion.y) and math.isfinite(motion.v))
                    self.assertGreaterEqual(motion.y, motion.floor_y)
                fraction = motion.body.submerged_volume(motion.y) / motion.body.volume
                self.assertAlmostEqual(fraction, min(1.0, body_rho / liquid_rho), delta=0.01)


class ExperimentTests(unittest.TestCase):
    def test_custom_values_and_neutral_preset(self):
        settings = Settings(material=NEUTRAL, liquid=CUSTOM, liquid_density=1111)
        motion = settings.make_motion(True)
        self.assertEqual(motion.body.density, 1111)
        self.assertEqual(motion.liquid_density, 1111)
        settings.material = CUSTOM
        settings.body_density = 777
        self.assertEqual(settings.make_motion(False).body.density, 777)

    def test_all_presets_can_launch_in_both_positions(self):
        for material in MATERIALS:
            for liquid in LIQUIDS:
                settings = Settings(material=material, liquid=liquid, liters=32, shape=Shape.SPHERE)
                airborne = settings.make_motion(False)
                submerged = settings.make_motion(True)
                self.assertAlmostEqual(airborne.body.submerged_volume(airborne.y), 0)
                self.assertAlmostEqual(submerged.body.submerged_volume(submerged.y), 0.032)

    def test_history_includes_last_step_and_resets(self):
        trial = Trial(Settings())
        for _ in range(13):
            trial.step()
        self.assertEqual([sample.time for sample in trial.samples()], [0, 12 * DT, 13 * DT])
        trial.reset(True)
        self.assertEqual(trial.time, 0)
        self.assertEqual(trial.previous_y, trial.motion.y)
        self.assertAlmostEqual(trial.samples()[0].submerged_liters, 8)


if __name__ == "__main__":
    unittest.main()
