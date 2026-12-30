`timescale 1ns/1ps
// Fractional divider testbench: clk_in period 10ns (posedge at 5,15,...). clk_out is compared (!==) on a 0.5ns grid (offset so it
// never coincides with a clk_in edge), 0.1ns and 2.5ns after every clk_in edge, 10ps after every change of either output, and
// 0.1/1/3ns after every reset assertion / release (clk_out must be 0 while rst is low, i.e. asynchronous clear).
// Resets are held across >= 1 clock edge and asserted/released >= 1ns away from clock edges.
module tb;
    reg clk_in = 0;
    always #5 clk_in = ~clk_in;

    reg rst;
    wire o_r, o_d;

    RefModule ref_i (.clk_in(clk_in), .rst(rst), .clk_out(o_r));
    TopModule dut_i (.clk_in(clk_in), .rst(rst), .clk_out(o_d));

    integer errors = 0, samples = 0;
    reg started = 0;
    always @(posedge clk_in) started <= 1;       // comparisons start after the first clk_in edge (rst low since time 0)

    task automatic check(input integer tag);
        begin
            if (started) begin
                samples = samples + 1;
                if (o_r !== o_d) begin
                    errors = errors + 1;
                    if (errors <= 5) $display("MISMATCH t=%0t tag=%0d rst=%b clk_out ref=%b dut=%b", $time, tag, rst, o_r, o_d);
                end
            end
        end
    endtask

    always @(clk_in) begin #0.1 check(1); #2.4 check(2); end
    initial begin #0.25; forever begin #0.5 check(3); end end
    always @(o_r or o_d) begin #0.01 check(4); end
    always @(rst) begin #0.1 check(5); #0.9 check(6); #2 check(7); end

    // wait until a point 1..4 ns after a clk_in edge (random edge type)
    task automatic rand_point;
        real off;
        begin
            @(posedge clk_in);
            off = 1.0 + ($urandom % 31) / 10.0;
            #(off);
            if ($urandom % 2) #5;
        end
    endtask

    task automatic run_clks(input integer n); begin repeat (n) @(posedge clk_in); end endtask

    // reset pulse spanning k half-periods (k>=2, so at least one posedge), asserted/released at the same phase offset (1..4ns after an edge)
    task automatic reset_pulse(input integer k);
        begin
            rand_point; rst = 0;
            #(5.0 * k);
            rst = 1;
        end
    endtask

    integer i, n;

    initial begin
        rst = 0;
        run_clks(3); #1;
        @(posedge clk_in); #1 rst = 1;
        run_clks(87 * 30);                                          // 300 output periods
        // reset asserted after every possible number of cycles (all positions of the 87-cycle super period, both clock phases)
        for (n = 0; n < 92; n = n + 1) begin
            reset_pulse(2 + (n % 5));
            run_clks(n + 1);
        end
        for (n = 0; n < 92; n = n + 1) begin
            reset_pulse(2);                                         // exactly one posedge (and one negedge) inside reset
            run_clks(n + 1);
        end
        // random resets at random phases and with random hold times
        for (i = 0; i < 300; i = i + 1) begin
            run_clks($urandom % 200);
            reset_pulse(2 + ($urandom % 14));
            run_clks($urandom % 60);
        end
        // long free runs after restart: several hundred output periods
        rst = 1;
        run_clks(87 * 150);
        reset_pulse(5);
        run_clks(87 * 250);
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000000; $display("TIMEOUT"); $finish; end
endmodule
