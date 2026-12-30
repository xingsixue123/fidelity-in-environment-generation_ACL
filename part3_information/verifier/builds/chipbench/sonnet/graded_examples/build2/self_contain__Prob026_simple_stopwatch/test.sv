`timescale 1ns/1ps
// Stopwatch testbench: full runs through minute 60 (pause), resets at many points (async, between clock edges).
module tb;
    reg clk = 0;
    always #5 clk = ~clk;          // posedges at 5,15,25,...

    reg rst_n = 1'b1;
    wire [5:0] sec_r, min_r, sec_d, min_d;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .second(sec_r), .minute(min_r));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .second(sec_d), .minute(min_d));

    integer errors = 0, samples = 0;
    task automatic check(input integer tag);
        begin
            samples = samples + 1;
            if ({sec_r, min_r} !== {sec_d, min_d}) begin
                errors = errors + 1;
                if (errors <= 5) $display("MISMATCH t=%0t tag=%0d second ref=%0d dut=%0d minute ref=%0d dut=%0d",
                                          $time, tag, sec_r, sec_d, min_r, min_d);
            end
        end
    endtask

    always @(posedge clk) begin
        #4 check(1);
        #5 check(2);
    end

    task automatic fe; begin @(posedge clk); #1; end endtask
    task automatic cyc(input integer n); begin repeat (n) fe; end endtask

    // wait (following the reference) until minute==m and second==s is visible
    task automatic wait_for(input integer m, input integer s);
        begin
            while (!(min_r == m && sec_r == s)) fe;
        end
    endtask

    // async reset held low for n clock edges, asserted 2 ns after a posedge, released 1 ns after a posedge
    task automatic rst_hold(input integer n);
        begin
            #1 rst_n = 1'b0;
            #0.5 check(10);
            repeat (n) fe;
            rst_n = 1'b1;
            #0.5 check(11);
        end
    endtask
    // glitch between clock edges (no posedge while low)
    task automatic rst_glitch;
        begin
            #1 rst_n = 1'b0;
            #0.4 check(12);
            #1.5 rst_n = 1'b1;
            #0.4 check(13);
        end
    endtask

    // scenario: reset, run until the reference shows minute m / second s, run c more edges, then apply a reset of type rt
    // (0: glitch between edges, k>0: hold for k edges)
    task automatic scen(input integer m, input integer s, input integer c, input integer rt);
        begin
            rst_hold(1 + (m % 3));
            wait_for(m, s);
            cyc(c);
            if (rt == 0) rst_glitch; else rst_hold(rt);
        end
    endtask

    integer i;
    initial begin
        #1 rst_n = 1'b0;
        cyc(3); rst_n = 1'b1;
        // ---- run 1: from reset through minute 60 and well into the paused state (no reset at all)
        wait_for(60, 1);
        cyc(300);
        rst_glitch; cyc(5);          // glitch while paused: counters must clear asynchronously
        // ---- scenarios: resets at interesting points
        scen(0, 0, 0, 1);            // reset again right after reset
        scen(0, 1, 0, 0);
        scen(0, 30, 3, 2);
        scen(0, 59, 0, 1);
        scen(0, 60, 0, 1);           // second==60 visible, reset before it wraps
        scen(0, 60, 1, 3);           // wrapped (1:1), then reset
        scen(1, 1, 0, 0);
        scen(1, 60, 0, 0);
        scen(2, 59, 1, 1);
        scen(2, 60, 1, 2);
        scen(10, 1, 7, 0);
        scen(30, 17, 0, 0);
        scen(58, 60, 0, 1);
        scen(59, 1, 0, 2);
        scen(59, 59, 0, 0);
        scen(59, 60, 0, 1);          // last wrap before the pause
        scen(59, 60, 1, 2);          // exactly the pausing edge (minute->60), then reset
        scen(59, 60, 2, 0);          // paused (60:1), reset glitch
        scen(59, 60, 40, 1);         // paused for a while, reset
        // ---- repeated random resets in the first minutes
        for (i = 0; i < 40; i = i + 1) begin
            rst_hold(1);
            cyc(1 + ($urandom % 190));
            if (i % 3 == 0) rst_glitch; else rst_hold(1 + ($urandom % 3));
        end
        // ---- full uninterrupted run again, to the pause and beyond
        rst_hold(2);
        wait_for(60, 1);
        cyc(500);
        // reset, then a quarter of a run, reset, and one more full run
        rst_hold(1);
        cyc(1000);
        rst_hold(1);
        wait_for(60, 1);
        cyc(100);
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #100000000; $display("TIMEOUT"); $finish; end
endmodule
