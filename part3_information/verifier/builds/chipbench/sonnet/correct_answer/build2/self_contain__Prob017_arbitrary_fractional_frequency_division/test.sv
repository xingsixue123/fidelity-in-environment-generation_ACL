`timescale 1ns/1ps
// Testbench: 8.7x fractional frequency divider (clk_out registered, rst active low and effective at once).
// Outputs sampled 2 time units after both edges of clk_in and 1 unit after each reset assertion.
// Reset is always held across >= 1 clock edge (a no-edge pulse is not tested).
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg rst;
    wire o_ref, o_dut;

    RefModule ref_i (.clk_in(clk), .rst(rst), .clk_out(o_ref));
    TopModule dut_i (.clk_in(clk), .rst(rst), .clk_out(o_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk_en  = 1'b0;

    task automatic check;
        begin
            if (chk_en) begin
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

    reg [31:0] seed = 32'h5EED1234;
    function [31:0] Tb_xs(input [31:0] x);
        reg [31:0] y;
        begin y = x; y = y ^ (y << 13); y = y ^ (y >> 17); y = y ^ (y << 5); Tb_xs = y; end
    endfunction

    task automatic step(input integer n);
        repeat (n) begin @(posedge clk); #3; end
    endtask

    // reset for 'hold' cycles; late=1: assert/release half a cycle later (+8)
    task automatic do_reset(input integer hold, input integer late);
        begin
            if (late) #5;
            rst = 1'b0;
            #1 check;                 // clk_out must be 0 right away
            step(hold);
            if (late) #5;
            rst = 1'b1;
        end
    endtask

    integer k;
    integer lens [0:19];
    initial begin
        lens[0]=0;  lens[1]=1;  lens[2]=3;  lens[3]=4;  lens[4]=7;  lens[5]=8;  lens[6]=11; lens[7]=22; lens[8]=23; lens[9]=24;
        lens[10]=25; lens[11]=33; lens[12]=42; lens[13]=60; lens[14]=77; lens[15]=85; lens[16]=86; lens[17]=87; lens[18]=88; lens[19]=130;
        rst = 1'b1; #1 rst = 1'b0;
        step(3);
        chk_en = 1'b1;
        step(1);
        rst = 1'b1;
        step(87 * 6 + 5);            // six super-periods right after the first reset release
        for (k = 0; k < 20; k = k + 1) begin
            do_reset(1 + (k % 3), k % 2);
            step(lens[k] + 1);       // run from the reset for lens[k] cycles ...
            do_reset(1 + ((k + 1) % 3), (k / 2) % 2);   // ... then reset again and watch a full super-period
            step(87 + 5);
        end
        // randomised resets
        for (k = 0; k < 40; k = k + 1) begin
            seed = Tb_xs(seed);
            step(1 + (seed[7:0] % 120));
            seed = Tb_xs(seed);
            do_reset(1 + (seed[1:0] % 3), seed[8]);
            step(95);
        end
        step(300);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
    initial begin
        #20000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
