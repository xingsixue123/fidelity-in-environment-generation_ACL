`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg clk = 1'b0;

    logic rst_n;
    wire [3:0] gray_out_ref;
    wire [3:0] gray_out_dut;

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .gray_out(gray_out_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .gray_out(gray_out_dut) );

    int clocks = 0;
    int errors = 0;
    int errors_gray_out = 0;
    int errortime_gray_out = 0;

    task automatic do_sample();
        bit mm;
        mm = 0;
        if (gray_out_ref !== (gray_out_ref ^ gray_out_dut ^ gray_out_ref)) begin
            if (errors_gray_out == 0) errortime_gray_out = $time;
            errors_gray_out++;
            mm = 1;
        end
        clocks++;
        if (mm) errors++;
    endtask

    // Clock generation; all outputs are sampled 1 ps before every edge (both edges)
    // of the sampling clock(s), so the sample sees the settled pre-edge values.
    initial begin forever begin #4; do_sample(); #1 clk = ~clk; end end

    initial begin
        rst_n = 1;
        #1 rst_n = 0;
        repeat (2) @(posedge clk);
        #2 rst_n = 1;
        repeat (80) @(posedge clk);
        for (int k = 1; k <= 4; k++) begin
            repeat (k) @(posedge clk);
            #2 rst_n = 0;
            if (k[0]) @(negedge clk); else @(posedge clk);
            #2 rst_n = 1;
            repeat (40) @(posedge clk);
        end
        #1 $finish;
    end

    final begin
        if (errors_gray_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "gray_out", errors_gray_out, errortime_gray_out);
        else $display("Hint: Output '%s' has no mismatches.", "gray_out");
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
