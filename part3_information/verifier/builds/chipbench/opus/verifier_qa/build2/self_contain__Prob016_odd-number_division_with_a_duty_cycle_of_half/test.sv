`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg clk_in = 1'b0;

    logic rst;
    wire clk_out7_ref;
    wire clk_out7_dut;

    RefModule good1 (
        .clk_in(clk_in),
        .rst(rst),
        .clk_out7(clk_out7_ref) );

    TopModule top_module1 (
        .clk_in(clk_in),
        .rst(rst),
        .clk_out7(clk_out7_dut) );

    int clocks = 0;
    int errors = 0;
    int errors_clk_out7 = 0;
    int errortime_clk_out7 = 0;

    task automatic do_sample();
        bit mm;
        mm = 0;
        if (clk_out7_ref !== (clk_out7_ref ^ clk_out7_dut ^ clk_out7_ref)) begin
            if (errors_clk_out7 == 0) errortime_clk_out7 = $time;
            errors_clk_out7++;
            mm = 1;
        end
        clocks++;
        if (mm) errors++;
    endtask

    // Clock generation; all outputs are sampled 1 ps before every edge (both edges)
    // of the sampling clock(s), so the sample sees the settled pre-edge values.
    initial begin forever begin #4; do_sample(); #1 clk_in = ~clk_in; end end

    initial begin
        rst = 1;
        #1 rst = 0;
        repeat (2) @(posedge clk_in);
        #2 rst = 1;
        repeat (80) @(posedge clk_in);
        for (int k = 1; k <= 9; k++) begin   // asynchronous resets at different phases, released after either edge
            repeat (k) @(posedge clk_in);
            if (k[0]) begin #2 rst = 0; end else begin @(negedge clk_in); #2 rst = 0; end
            repeat (2) @(posedge clk_in);
            if (k[1]) begin #2 rst = 1; end else begin @(negedge clk_in); #2 rst = 1; end
            repeat (30) @(posedge clk_in);
        end
        repeat (30) @(posedge clk_in);
        #1 $finish;
    end

    final begin
        if (errors_clk_out7) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "clk_out7", errors_clk_out7, errortime_clk_out7);
        else $display("Hint: Output '%s' has no mismatches.", "clk_out7");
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
