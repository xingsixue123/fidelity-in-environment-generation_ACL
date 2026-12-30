`timescale 1ns/1ps
// Testbench: 4-bit Gray counter, increments every two clocks, asynchronous active-low reset.
// Timeline per cycle (rel. to posedge clk): +2 sample A, +3 stimulus update, +7 sample B.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg rst_n;
    wire [3:0] g_ref, g_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .gray_out(g_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .gray_out(g_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk_en  = 1'b0;

    task automatic check;
        begin
            if (chk_en) begin
                samples = samples + 1;
                if (g_ref !== g_dut) begin
                    errors = errors + 1;
                    if (errors <= 10) $display("MISMATCH t=%0t rst_n=%b ref=%b dut=%b", $time, rst_n, g_ref, g_dut);
                end
            end
        end
    endtask
    always @(posedge clk) begin #2; check; end
    always @(negedge clk) begin #2; check; end

    reg [31:0] seed = 32'h13572468;
    function [31:0] Tb_xs(input [31:0] x);
        reg [31:0] y;
        begin y = x; y = y ^ (y << 13); y = y ^ (y >> 17); y = y ^ (y << 5); Tb_xs = y; end
    endfunction

    task automatic step(input integer n);
        repeat (n) begin @(posedge clk); #3; end
    endtask

    integer k, j;
    initial begin
        rst_n = 1'b1; #1 rst_n = 1'b0;
        @(posedge clk); #3;
        chk_en = 1'b1;
        step(2);
        rst_n = 1'b1;
        step(100);                          // three full 16-state wraps (32 edges each)
        // reset after k edges (k covers both phases of the divide-by-two and every counter value), mid-cycle
        for (k = 1; k <= 70; k = k + 1) begin
            rst_n = 1'b0; step(1 + (k % 3 == 0));
            rst_n = 1'b1;
            step(k);
            rst_n = 1'b0; #1;               // reset while the counter is running (no edge inside the pulse for even k)
            if (k % 2 == 0) begin rst_n = 1'b1; end
            else step(1 + (k % 4 == 1));
            rst_n = 1'b1;
            step(6);
        end
        // short reset pulses without a clock edge at every phase
        for (k = 0; k < 40; k = k + 1) begin
            step(1 + k);
            rst_n = 1'b0; #1; rst_n = 1'b1;
            step(5);
        end
        // randomised
        for (j = 0; j < 80; j = j + 1) begin
            seed = Tb_xs(seed);
            step(1 + (seed[7:0] % 45));
            seed = Tb_xs(seed);
            rst_n = 1'b0;
            if (seed[3]) begin #1; rst_n = 1'b1; step(1); end
            else begin step(1 + seed[5:4]); rst_n = 1'b1; end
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
