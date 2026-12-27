from ortools.sat.python import cp_model


def test_cp_sat_solves_on_this_machine():
    model = cp_model.CpModel()
    x = model.new_int_var(0, 9, "x")
    model.add(x <= 7)
    model.maximize(x)
    solver = cp_model.CpSolver()

    assert solver.solve(model) == cp_model.OPTIMAL
    assert solver.value(x) == 7
