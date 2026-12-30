`timescale 1ns/1ps
// Testbench: 7:1 clock divider with 50% duty cycle (reset kind not stated -> sync or async accepted).
// clk_in is both the clock and the only data; outputs are sampled 2 time units after BOTH edges of clk_in.
// After a reset assertion the next two samples are masked (a synchronous reset needs up to 1.5 cycles to
// clear clkp/clkn); reset is always held for >= 2 cycles and never pulsed without a clock edge.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg rst;
    wire o_ref, o_dut;

    RefModule ref_i (.clk_in(clk), .rst(rst), .clk_out7(o_ref));
    TopModule dut_i (.clk_in(clk), .rst(rst), .clk_out7(o_dut));

    integer errors  = 0;
    integer samples = 0;
    integer skip    = 0;
    reg     chk_en  = 1'b0;

    task automatic check;
        begin
            if (skip > 0) skip = skip - 1;
            else if (chk_en) begin
                samples = samples + 1;
                if (o_ref !== o_dut) begin
                    errors = errors + 1;
                    if (errors <= 10) $display("MISMATCH t=%0t rst=%b ref=%b dut=%b", $time, rst, o_ref, o_dut);
                end
            end
        end
    endtask
    always @(posedge clk) begin #2; check; end
    always @(negedge clk) begin #2; check; end

    reg [31:0] seed = 32'h0BADF00D;
    function [31:0] Tb_xs(input [31:0] x);
        reg [31:0] y;
        begin y = x; y = y ^ (y << 13); y = y ^ (y >> 17); y = y ^ (y << 5); Tb_xs = y; end
    endfunction

    task automatic step(input integer n);
        repeat (n) begin @(posedge clk); #3; end
    endtask

    // assert reset at the current stimulus time (+3) or half a cycle later (+8), hold for n cycles, release at same phase
    task automatic do_reset(input integer hold, input integer late);
        begin
            if (late) #5;
            rst = 1'b0; skip = 2;
            step(hold);
            if (late) #5;
            rst = 1'b1;
        end
    endtask

    integer k, p;
    initial begin
        rst = 1'b1; #1 rst = 1'b0;
        step(3);                    // reset held across several edges
        chk_en = 1'b1;
        rst = 1'b1;
        step(60);                   // 8+ periods, first-cycle behaviour after reset is checked
        for (k = 0; k < 30; k = k + 1) begin
            // reset after k extra cycles, so that every phase of the divider is hit
            step(k + 1);
            do_reset(2 + (k % 3), k % 2);
            if (k % 2) step(0);
            step(25);
        end
        // release reset in the other half-cycle
        step(2);
        rst = 1'b0; skip = 2; step(2); #5 rst = 1'b1; #0; step(1);
        step(80);
        // randomised resets
        for (k = 0; k < 40; k = k + 1) begin
            seed = Tb_xs(seed);
            step(1 + (seed[7:0] % 23));
            seed = Tb_xs(seed);
            do_reset(2 + (seed[3:0] % 4), seed[8]);
            step(1);
        end
        step(120);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
    initial begin
        #5000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
