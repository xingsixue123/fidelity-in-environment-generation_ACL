`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg clk = 1'b0;

    logic [3:0] A_in;
    logic [3:0] B_in;
    logic C_1;
    wire [3:0] S_ref;
    wire [3:0] S_dut;
    wire CO_ref;
    wire CO_dut;

    RefModule good1 (
        .A_in(A_in),
        .B_in(B_in),
        .C_1(C_1),
        .S(S_ref),
        .CO(CO_ref) );

    TopModule top_module1 (
        .A_in(A_in),
        .B_in(B_in),
        .C_1(C_1),
        .S(S_dut),
        .CO(CO_dut) );

    int clocks = 0;
    int errors = 0;
    int errors_S = 0;
    int errortime_S = 0;
    int errors_CO = 0;
    int errortime_CO = 0;

    task automatic do_sample();
        bit mm;
        mm = 0;
        if (S_ref !== (S_ref ^ S_dut ^ S_ref)) begin
            if (errors_S == 0) errortime_S = $time;
            errors_S++;
            mm = 1;
        end
        if (CO_ref !== (CO_ref ^ CO_dut ^ CO_ref)) begin
            if (errors_CO == 0) errortime_CO = $time;
            errors_CO++;
            mm = 1;
        end
        clocks++;
        if (mm) errors++;
    endtask

    // Clock generation; all outputs are sampled 1 ps before every edge (both edges)
    // of the sampling clock(s), so the sample sees the settled pre-edge values.
    initial begin forever begin #4; do_sample(); #1 clk = ~clk; end end

    initial begin
        A_in = 0; B_in = 0; C_1 = 0;
        for (int k = 0; k < 512; k++) @(posedge clk) {C_1, A_in, B_in} <= k[8:0];
        repeat (300) @(posedge clk) {C_1, A_in, B_in} <= $urandom;
        @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_S) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "S", errors_S, errortime_S);
        else $display("Hint: Output '%s' has no mismatches.", "S");
        if (errors_CO) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "CO", errors_CO, errortime_CO);
        else $display("Hint: Output '%s' has no mismatches.", "CO");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, clocks);
    end

    // timeout guard (only reached if the stimulus never finishes)
    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
