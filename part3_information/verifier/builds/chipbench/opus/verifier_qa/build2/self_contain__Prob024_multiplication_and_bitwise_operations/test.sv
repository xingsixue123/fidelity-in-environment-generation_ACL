`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg clk = 1'b0;

    logic [7:0] A;
    wire [15:0] B_ref;
    wire [15:0] B_dut;

    RefModule good1 (
        .A(A),
        .B(B_ref) );

    TopModule top_module1 (
        .A(A),
        .B(B_dut) );

    int clocks = 0;
    int errors = 0;
    int errors_B = 0;
    int errortime_B = 0;

    task automatic do_sample();
        bit mm;
        mm = 0;
        if (B_ref !== (B_ref ^ B_dut ^ B_ref)) begin
            if (errors_B == 0) errortime_B = $time;
            errors_B++;
            mm = 1;
        end
        clocks++;
        if (mm) errors++;
    endtask

    // Clock generation; all outputs are sampled 1 ps before every edge (both edges)
    // of the sampling clock(s), so the sample sees the settled pre-edge values.
    initial begin forever begin #4; do_sample(); #1 clk = ~clk; end end

    initial begin
        A = 0;
        for (int k = 0; k < 256; k++) @(posedge clk) A <= k[7:0];
        repeat (100) @(posedge clk) A <= $urandom;
        @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_B) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "B", errors_B, errortime_B);
        else $display("Hint: Output '%s' has no mismatches.", "B");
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
