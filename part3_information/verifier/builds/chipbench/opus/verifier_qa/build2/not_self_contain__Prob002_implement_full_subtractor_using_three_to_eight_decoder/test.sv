`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg clk = 1'b0;

    logic A;
    logic B;
    logic Ci;
    wire D_ref;
    wire D_dut;
    wire Co_ref;
    wire Co_dut;

    RefModule good1 (
        .A(A),
        .B(B),
        .Ci(Ci),
        .D(D_ref),
        .Co(Co_ref) );

    TopModule top_module1 (
        .A(A),
        .B(B),
        .Ci(Ci),
        .D(D_dut),
        .Co(Co_dut) );

    int clocks = 0;
    int errors = 0;
    int errors_D = 0;
    int errortime_D = 0;
    int errors_Co = 0;
    int errortime_Co = 0;

    task automatic do_sample();
        bit mm;
        mm = 0;
        if (D_ref !== (D_ref ^ D_dut ^ D_ref)) begin
            if (errors_D == 0) errortime_D = $time;
            errors_D++;
            mm = 1;
        end
        if (Co_ref !== (Co_ref ^ Co_dut ^ Co_ref)) begin
            if (errors_Co == 0) errortime_Co = $time;
            errors_Co++;
            mm = 1;
        end
        clocks++;
        if (mm) errors++;
    endtask

    // Clock generation; all outputs are sampled 1 ps before every edge (both edges)
    // of the sampling clock(s), so the sample sees the settled pre-edge values.
    initial begin forever begin #4; do_sample(); #1 clk = ~clk; end end

    initial begin
        {A, B, Ci} = 3'b000;
        repeat (4) for (int k = 0; k < 8; k++) @(posedge clk) {A, B, Ci} <= k[2:0];
        repeat (200) @(posedge clk) {A, B, Ci} <= $urandom;
        @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_D) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "D", errors_D, errortime_D);
        else $display("Hint: Output '%s' has no mismatches.", "D");
        if (errors_Co) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "Co", errors_Co, errortime_Co);
        else $display("Hint: Output '%s' has no mismatches.", "Co");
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
