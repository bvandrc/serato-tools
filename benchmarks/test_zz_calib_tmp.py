from benchmarks._calib_tmp import workload


def test_calibration(benchmark):
    benchmark(workload)
