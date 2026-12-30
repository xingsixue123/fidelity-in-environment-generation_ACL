`timescale 1ns/1ps
// 7:1 divider testbench: clk_in period 10ns (posedge at 5,15,...). clk_out7 is compared (with !==) on a 0.5ns grid
// (offset so it never coincides with a clk_in edge), 0.1ns and 2.5ns after every clk_in edge, and 10ps after every change of
// either output. The prompt does not say whether reset is asynchronous, so comparisons are skipped for one clock period after
// each reset assertion; resets are always held for >= 25ns and released/asserted at least 1ns away from clock edges.
module tb;
    reg clk_in = 0;
    always #5 clk_in = ~clk_in;

    reg rst;
    wire o_r, o_d;

    RefModule ref_i (.rst(rst), .clk_in(clk_in), .clk_out7(o_r));
    TopModule dut_i (.rst(rst), .clk_in(clk_in), .clk_out7(o_d));

    integer errors = 0, samples = 0;
    real skip_until = 12.0;           // no comparison before the first negedge has passed in reset
    always @(negedge rst) skip_until = $realtime + 10.5;

    task automatic check(input integer tag);
        begin
            if ($realtime > skip_until) begin
                samples = samples + 1;
                if (o_r !== o_d) begin
                    errors = errors + 1;
                    if (errors <= 5) $display("MISMATCH t=%0t tag=%0d rst=%b clk_out7 ref=%b dut=%b", $time, tag, rst, o_r, o_d);
                end
            end
        end
    endtask

    always @(clk_in) begin #0.1 check(1); #2.4 check(2); end
    initial begin #0.25; forever begin #0.5 check(3); end end
    always @(o_r or o_d) begin #0.01 check(4); end

    // wait for a point 1..4 ns after a random clk_in edge (so never within 1ns of an edge)
    task automatic rand_point;
        real off;
        begin
            @(posedge clk_in);
            off = 1.0 + ($urandom % 31) / 10.0;                     // 1.0 .. 4.0
            #(off);
            if ($urandom % 2) #5;                                   // or the same after the negedge
        end
    endtask

    task automatic run_clks(input integer n); begin repeat (n) @(posedge clk_in); end endtask

    integer i, n;

    initial begin
        rst = 0;
        run_clks(3); #1;
        @(posedge clk_in); #1 rst = 1;                              // release 1ns after a posedge
        run_clks(7 * 40);                                           // 40 output periods
        // reset asserted/released at many different phases of clk_in and of the divider counter
        for (i = 0; i < 160; i = i + 1) begin
            run_clks($urandom % 40);
            rand_point; rst = 0;
            #(25.0 + ($urandom % 400) / 10.0);                      // hold 25..65 ns
            rand_point; rst = 1;
            run_clks(10 + ($urandom % 60));
        end
        // directed: reset asserted just after a posedge / just after a negedge, at successive counter positions
        for (n = 0; n < 14; n = n + 1) begin
            run_clks(n / 2 + 1);                                    // now exactly at a posedge
            if (n % 2) #6.0; else #1.0;
            rst = 0; run_clks(3); #2.5; rst = 1;                    // held 3 clocks + 2.5ns
            run_clks(20);
        end
        // long free run
        rst = 1;
        run_clks(7 * 1200);
        // a final reset and restart
        rand_point; rst = 0; #31.0; rand_point; rst = 1;
        run_clks(7 * 60);
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000000; $display("TIMEOUT"); $finish; end
endmodule
