"""Animations des manifestants animés (rotations en degrés, repère du personnage : face vers −y, z vers le haut) et cibles des mains des poses fixes."""
STAND = {'upper_arm_L': (0, 12, 0), 'upper_arm_R': (0, -12, 0), 'forearm_L': (-10, 0, 0), 'forearm_R': (-10, 0, 0)}
CLIPS = {
  # deux poings levés qui pompent vers le ciel (bras vers l'avant et le haut, pas sur les côtés : pas de battement d'ailes)
  'cheer': (1.1, [(0, {'upper_arm_L': (-160, -10, 0), 'upper_arm_R': (-160, 10, 0), 'forearm_L': (-8, 0, 0), 'forearm_R': (-8, 0, 0), 'head': (-10, 0, 0)}),
                  (.55, {'upper_arm_L': (-138, -12, 0), 'upper_arm_R': (-138, 12, 0), 'forearm_L': (-42, 0, 0), 'forearm_R': (-42, 0, 0), 'head': (-5, 0, 0), 'spine': (3, 0, 0)})]),
  'fist': (.9, [(0, {'upper_arm_R': (-165, 8, 0), 'forearm_R': (-5, 0, 0), 'head': (-8, 0, 0)}),
                (.45, {'upper_arm_R': (-115, 10, 0), 'forearm_R': (-65, 0, 0), 'head': (-4, 0, 0), 'spine': (4, 0, 0)})]),
  'throw': (2.6, [(0, {}),
                  (.55, {'spine': (35, 0, 0), 'upper_arm_R': (-45, -10, 0), 'forearm_R': (-15, 0, 0), 'upper_arm_L': (-20, 12, 0), 'thigh_L': (-12, 0, 0), 'shin_L': (18, 0, 0), 'thigh_R': (-12, 0, 0), 'shin_R': (18, 0, 0)}),
                  (1.1, {'spine': (-8, 0, -30), 'head': (0, 0, 25), 'upper_arm_R': (30, 90, 0), 'forearm_R': (0, 90, 0), 'upper_arm_L': (-70, 0, 0), 'forearm_L': (-20, 0, 0), 'thigh_L': (-15, 0, 0), 'shin_L': (15, 0, 0)}),
                  (1.42, {'spine': (18, 0, 28), 'head': (0, 0, -10), 'upper_arm_R': (-85, -15, 0), 'forearm_R': (-10, 0, 0), 'upper_arm_L': (-10, 30, 0), 'thigh_L': (-25, 0, 0), 'shin_L': (20, 0, 0), 'thigh_R': (10, 0, 0)}),
                  (1.8, {'spine': (28, 0, 20), 'upper_arm_R': (-45, -35, 0), 'forearm_R': (-20, 0, 0), 'upper_arm_L': (0, 15, 0), 'thigh_L': (-15, 0, 0), 'shin_L': (15, 0, 0)})]),
  'smash': (1.3, [(0, {'spine': (10, 0, 0), 'upper_arm_L': (-50, 0, -22), 'upper_arm_R': (-50, 0, 22), 'forearm_L': (-25, 0, 0), 'forearm_R': (-25, 0, 0)}),
                  (.6, {'spine': (-12, 0, 0), 'head': (-10, 0, 0), 'upper_arm_L': (-160, -12, 0), 'upper_arm_R': (-160, 12, 0), 'forearm_L': (-35, 0, 0), 'forearm_R': (-35, 0, 0)}),
                  (.82, {'spine': (32, 0, 0), 'head': (10, 0, 0), 'upper_arm_L': (-60, 0, -22), 'upper_arm_R': (-60, 0, 22), 'forearm_L': (-10, 0, 0), 'forearm_R': (-10, 0, 0),
                         'thigh_L': (-12, 0, 0), 'shin_L': (16, 0, 0), 'thigh_R': (-12, 0, 0), 'shin_R': (16, 0, 0)})]),
  'kick': (1.4, [(0, {'upper_arm_L': (0, -10, 0), 'upper_arm_R': (0, 10, 0)}),
                 (.45, {'thigh_R': (25, 0, 0), 'shin_R': (70, 0, 0), 'spine': (-5, 0, 0), 'upper_arm_L': (-20, -35, 0), 'upper_arm_R': (20, 35, 0), 'thigh_L': (-5, 0, 0), 'shin_L': (10, 0, 0)}),
                 (.72, {'thigh_R': (-80, 0, 0), 'shin_R': (8, 0, 0), 'foot_R': (-15, 0, 0), 'spine': (-18, 0, 0), 'upper_arm_L': (-30, -45, 0), 'upper_arm_R': (10, 45, 0), 'shin_L': (8, 0, 0)}),
                 (1.0, {'thigh_R': (-30, 0, 0), 'shin_R': (60, 0, 0), 'spine': (-5, 0, 0)})]),
  # ---- scène de l'agression (porche) ----
  'walk': (1.0, [(0, {'thigh_L': (-24, 0, 0), 'shin_L': (6, 0, 0), 'thigh_R': (18, 0, 0), 'shin_R': (16, 0, 0), 'upper_arm_L': (18, 12, 0), 'upper_arm_R': (-18, -12, 0), 'forearm_L': (-12, 0, 0), 'forearm_R': (-22, 0, 0), 'spine': (3, 0, 4)}),
                 (.25, {'thigh_L': (-2, 0, 0), 'shin_L': (6, 0, 0), 'thigh_R': (-14, 0, 0), 'shin_R': (48, 0, 0), 'spine': (3, 0, 0)}),
                 (.5, {'thigh_R': (-24, 0, 0), 'shin_R': (6, 0, 0), 'thigh_L': (18, 0, 0), 'shin_L': (16, 0, 0), 'upper_arm_R': (18, -12, 0), 'upper_arm_L': (-18, 12, 0), 'forearm_R': (-12, 0, 0), 'forearm_L': (-22, 0, 0), 'spine': (3, 0, -4)}),
                 (.75, {'thigh_R': (-2, 0, 0), 'shin_R': (6, 0, 0), 'thigh_L': (-14, 0, 0), 'shin_L': (48, 0, 0), 'spine': (3, 0, 0)})]),
  'run': (.68, [(0, {'thigh_L': (-45, 0, 0), 'shin_L': (25, 0, 0), 'thigh_R': (25, 0, 0), 'shin_R': (35, 0, 0), 'upper_arm_L': (40, 12, 0), 'upper_arm_R': (-50, -12, 0), 'forearm_L': (-70, 0, 0), 'forearm_R': (-85, 0, 0), 'spine': (14, 0, 8)}),
                (.17, {'thigh_L': (-8, 0, 0), 'shin_L': (15, 0, 0), 'thigh_R': (-30, 0, 0), 'shin_R': (100, 0, 0), 'upper_arm_L': (0, 12, 0), 'upper_arm_R': (0, -12, 0), 'forearm_L': (-80, 0, 0), 'forearm_R': (-80, 0, 0), 'spine': (14, 0, 0)}),
                (.34, {'thigh_R': (-45, 0, 0), 'shin_R': (25, 0, 0), 'thigh_L': (25, 0, 0), 'shin_L': (35, 0, 0), 'upper_arm_R': (40, -12, 0), 'upper_arm_L': (-50, 12, 0), 'forearm_R': (-70, 0, 0), 'forearm_L': (-85, 0, 0), 'spine': (14, 0, -8)}),
                (.51, {'thigh_R': (-8, 0, 0), 'shin_R': (15, 0, 0), 'thigh_L': (-30, 0, 0), 'shin_L': (100, 0, 0), 'upper_arm_L': (0, 12, 0), 'upper_arm_R': (0, -12, 0), 'forearm_L': (-80, 0, 0), 'forearm_R': (-80, 0, 0), 'spine': (14, 0, 0)})]),
  'idle': (3.2, [(0, {'upper_arm_R': (-30, -8, 0), 'forearm_R': (-95, 0, 0), 'upper_arm_L': (-12, 10, 0), 'forearm_L': (-55, 0, 0), 'head': (28, 0, 0), 'spine': (4, 0, 0)}),   # regarde son téléphone
                 (1.6, {'upper_arm_R': (-33, -8, 0), 'forearm_R': (-98, 0, 0), 'upper_arm_L': (-12, 10, 0), 'forearm_L': (-58, 0, 0), 'head': (24, 0, 8), 'spine': (5, 0, 0)})]),
  'guard': (.8, [(0, {'upper_arm_L': (-95, 15, 0), 'upper_arm_R': (-95, -15, 0), 'forearm_L': (-110, 0, 0), 'forearm_R': (-110, 0, 0), 'spine': (-8, 0, 0), 'head': (15, 0, 0), 'thigh_L': (-10, 0, 0), 'shin_L': (15, 0, 0)}),
                 (.4, {'upper_arm_L': (-100, 15, 0), 'upper_arm_R': (-100, -15, 0), 'forearm_L': (-115, 0, 0), 'forearm_R': (-115, 0, 0), 'spine': (-12, 0, 4), 'head': (20, 0, 0), 'thigh_L': (-10, 0, 0), 'shin_L': (15, 0, 0)})]),
  'punch': (.9, [(0, {'upper_arm_R': (-60, -10, 0), 'forearm_R': (-110, 0, 0), 'upper_arm_L': (-70, 10, 0), 'forearm_L': (-110, 0, 0), 'spine': (8, 0, 0), 'thigh_L': (-15, 0, 0), 'shin_L': (12, 0, 0)}),
                 (.22, {'upper_arm_R': (-88, -5, 0), 'forearm_R': (-8, 0, 0), 'upper_arm_L': (-60, 10, 0), 'forearm_L': (-115, 0, 0), 'spine': (14, 0, -22), 'thigh_L': (-18, 0, 0), 'shin_L': (12, 0, 0)}),
                 (.42, {'upper_arm_R': (-60, -10, 0), 'forearm_R': (-110, 0, 0), 'upper_arm_L': (-70, 10, 0), 'forearm_L': (-110, 0, 0), 'spine': (8, 0, 0), 'thigh_L': (-15, 0, 0), 'shin_L': (12, 0, 0)}),
                 (.64, {'upper_arm_L': (-88, 5, 0), 'forearm_L': (-8, 0, 0), 'upper_arm_R': (-60, -10, 0), 'forearm_R': (-115, 0, 0), 'spine': (14, 0, 22), 'thigh_L': (-18, 0, 0), 'shin_L': (12, 0, 0)})]),
  'kickg': (1.1, [(0, {'upper_arm_L': (-25, 20, 0), 'upper_arm_R': (-25, -20, 0), 'forearm_L': (-60, 0, 0), 'forearm_R': (-60, 0, 0), 'spine': (10, 0, 0)}),   # coup de pied vers le sol
                  (.4, {'thigh_R': (30, 0, 0), 'shin_R': (70, 0, 0), 'spine': (4, 0, 0), 'upper_arm_L': (-35, 30, 0), 'upper_arm_R': (10, -25, 0), 'forearm_L': (-50, 0, 0), 'thigh_L': (-6, 0, 0), 'shin_L': (12, 0, 0)}),
                  (.62, {'thigh_R': (-42, 0, 0), 'shin_R': (12, 0, 0), 'foot_R': (-20, 0, 0), 'spine': (-6, 0, 0), 'upper_arm_L': (-15, 35, 0), 'upper_arm_R': (-30, -30, 0), 'thigh_L': (-6, 0, 0), 'shin_L': (14, 0, 0)}),
                  (.85, {'thigh_R': (-10, 0, 0), 'shin_R': (30, 0, 0), 'spine': (6, 0, 0)})]),
  # chute en arrière (le basculement du corps entier est fait dans la page) puis immobile au sol
  'fall': (1.0, [(0, {'upper_arm_L': (-95, 15, 0), 'upper_arm_R': (-95, -15, 0), 'forearm_L': (-110, 0, 0), 'forearm_R': (-110, 0, 0), 'spine': (-8, 0, 0), 'head': (15, 0, 0)}),
                 (.3, {'spine': (-15, 0, 6), 'head': (-25, 0, 0), 'upper_arm_L': (-60, -40, 0), 'upper_arm_R': (-70, 40, 0), 'forearm_L': (-30, 0, 0), 'forearm_R': (-30, 0, 0), 'thigh_L': (-30, 0, 0), 'shin_L': (40, 0, 0), 'thigh_R': (-15, 0, 0), 'shin_R': (25, 0, 0)}),
                 (.7, {'spine': (8, 0, 0), 'head': (20, 0, 0), 'upper_arm_L': (-110, -35, 0), 'upper_arm_R': (-100, 35, 0), 'forearm_L': (-20, 0, 0), 'forearm_R': (-20, 0, 0), 'thigh_L': (-35, 0, 0), 'shin_L': (45, 0, 0), 'thigh_R': (-20, 0, 0), 'shin_R': (20, 0, 0)}),
                 (1.0, {'upper_arm_L': (-160, -40, 0), 'upper_arm_R': (-150, 45, 0), 'forearm_L': (-25, 0, 0), 'forearm_R': (-15, 0, 0), 'thigh_L': (-30, 0, 0), 'shin_L': (55, 0, 0), 'thigh_R': (-4, 0, 0), 'shin_R': (6, 0, 0), 'head': (0, 0, 35)})], 'once'),
  'lie': (4.0, [(0, {'upper_arm_L': (-160, -40, 0), 'upper_arm_R': (-150, 45, 0), 'forearm_L': (-25, 0, 0), 'forearm_R': (-15, 0, 0), 'thigh_L': (-30, 0, 0), 'shin_L': (55, 0, 0), 'thigh_R': (-4, 0, 0), 'shin_R': (6, 0, 0), 'head': (0, 0, 35)}),
                (2.0, {'upper_arm_L': (-160, -40, 0), 'upper_arm_R': (-150, 45, 0), 'forearm_L': (-25, 0, 0), 'forearm_R': (-15, 0, 0), 'thigh_L': (-30, 0, 0), 'shin_L': (55, 0, 0), 'thigh_R': (-4, 0, 0), 'shin_R': (6, 0, 0), 'head': (0, 0, 33), 'spine': (-2, 0, 0)})]),
}

ARM = {
    'down':  lambda s: ((s * .23, -.03, .9), (s * .2, .4, 0), None),
    'hips':  lambda s: ((s * .17, .03, 1.0), (s * 1, .3, 0), (s * -.3, .3, -1)),
    'board': lambda s: ((s * .19, -.31, 1.36), (s, 0, -1), (s * -.4, -.3, .6)),
    'fist':  lambda s: ((.27, -.06, 1.95), (1, .2, -.2), (0, 0, 1)) if s > 0 else ((-.23, -.03, .9), (-.2, .4, 0), None),
    'sign':  lambda s: ((.07, -.27, 1.5), (1, 0, -.6), (-1, 0, 0)) if s > 0 else ((.02, -.26, 1.2), (-1, 0, -.6), (1, 0, 0)),
    'mega':  lambda s: ((.07, -.22, 1.55), (1, 0, -.7), (-.4, -1, 0)) if s > 0 else ((-.23, -.03, .9), (-.2, .4, 0), None),
    'banner': lambda s: ((.05, -.27, 1.42), (1, 0, -.6), (-1, 0, 0)) if s > 0 else ((.03, -.26, 1.08), (-1, 0, -.6), (1, 0, 0)),
    'shield': lambda s: ((.15, -.34, 1.18), (1, 0, -.5), (-.3, -1, 0)) if s > 0 else ((-.25, -.1, .95), (-.3, 1, 0), None),
    'apose': lambda s: ((s * .33, -.02, .93), (s * .2, .4, 0), None),
    'radio': lambda s: ((.1, -.13, 1.55), (1, 0, -1), (-.5, -.5, .4)) if s > 0 else ((-.23, -.03, .9), (-.2, .4, 0), None),
}
