`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg clk = 1'b0;

    logic rst_n;
    logic a;
    wire match_ref;
    wire match_dut;

    task automatic bits(input int n);
        repeat (n) begin
            case ($urandom_range(0, 7))
                0, 1: for (int i = 7; i >= 0; i--) @(posedge clk) a <= 8'b0111_0001 >> i;   // the pattern
                2:    for (int i = 7; i >= 0; i--) @(posedge clk) a <= (8'b0111_0001 ^ (8'd1 << $urandom_range(0, 7))) >> i;
                3:    for (int i = 4; i >= 0; i--) @(posedge clk) a <= 5'b10111 >> i;   // ...10111 0001 overlaps
                default: @(posedge clk) a <= $urandom;
            endcase
        end
    endtask

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .a(a),
        .match(match_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .a(a),
        .match(match_dut) );

    int clocks = 0;
    int errors = 0;
    int errors_match = 0;
    int errortime_match = 0;

    task automatic do_sample();
        bit mm;
        mm = 0;
        if (match_ref !== (match_ref ^ match_dut ^ match_ref)) begin
            if (errors_match == 0) errortime_match = $time;
            errors_match++;
            mm = 1;
        end
        clocks++;
        if (mm) errors++;
    endtask

    // Clock generation; all outputs are sampled 1 ps before every edge (both edges)
    // of the sampling clock(s), so the sample sees the settled pre-edge values.
    initial begin forever begin #4; do_sample(); #1 clk = ~clk; end end

    initial begin
        rst_n = 1; a = 0;
        #1 rst_n = 0;
        repeat (2) @(posedge clk) a <= $urandom;
        #2 rst_n = 1;
        bits(400);
        @(posedge clk); #2 rst_n = 0;          // asynchronous reset in mid-run
        for (int i = 7; i >= 0; i--) @(posedge clk) a <= 8'b0111_0001 >> i;
        @(negedge clk); #2 rst_n = 1;
        bits(100);
        // pattern completes, then reset between the shift and the registered match
        for (int i = 7; i >= 0; i--) @(posedge clk) a <= 8'b0111_0001 >> i;
        @(posedge clk); #2 rst_n = 0;
        @(negedge clk); #2 rst_n = 1;
        bits(100);
        @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_match) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "match", errors_match, errortime_match);
        else $display("Hint: Output '%s' has no mismatches.", "match");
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
