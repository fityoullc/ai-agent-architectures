"""The nine architectures, in order of how much the model decides."""
from patterns import (p0_single_call, p1_chaining, p2_routing, p3_parallel, p4_evaluator, p5_agent,
                      p6_orchestrator, p7_manager, p8_skills)

PATTERNS = {"P0": p0_single_call, "P1": p1_chaining, "P2": p2_routing, "P3": p3_parallel, "P4": p4_evaluator,
            "P5": p5_agent, "P6": p6_orchestrator, "P7": p7_manager, "P8": p8_skills}
