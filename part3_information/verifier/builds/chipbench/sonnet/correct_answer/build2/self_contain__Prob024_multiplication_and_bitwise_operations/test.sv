`timescale 1ns/1ps
// Testbench: combinational constant multiplier B = A * 0xFB. All 256 inputs are applied in ascending,
// descending and pseudo-random order; outputs are sampled 1 and 4 time units after each input change
// and 2 units after both clock edges.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg  [7:0]  A;
    wire [15:0] b_ref, b_dut;

    RefModule ref_i (.A(A), .B(b_ref));
    TopModule dut_i (.A(A), .B(b_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk_en  = 1'b0;

    task automatic check;
        begin
            if (chk_en) begin
                samples = samples + 1;
                if (b_ref !== b_dut) begin
                    errors = errors + 1;
                    if (errors <= 10) $display("MISMATCH t=%0t A=%0d ref=%0d dut=%0d", $time, A, b_ref, b_dut);
                end
            end
        end
    endtask
    always @(posedge clk) begin #2; check; end
    always @(negedge clk) begin #2; check; end

    reg [31:0] seed = 32'hFEEDBEEF;
    function [31:0] Tb_xs(input [31:0] x);
        reg [31:0] y;
        begin y = x; y = y ^ (y << 13); y = y ^ (y >> 17); y = y ^ (y << 5); Tb_xs = y; end
    endfunction

    task automatic apply(input [7:0] v);
        begin
            @(posedge clk); #3;
            A = v;
            #1 check;               // 1 unit after the change
        end
    endtask

    integer i;
    initial begin
        A = 8'd0;
        #1;
        chk_en = 1'b1;
        for (i = 0; i < 256; i = i + 1) apply(i[7:0]);
        for (i = 255; i >= 0; i = i - 1) apply(i[7:0]);
        for (i = 0; i < 8; i = i + 1) begin apply(8'd1 << i); apply(~(8'd1 << i)); apply(8'd0); apply(8'hFF); end
        for (i = 0; i < 700; i = i + 1) begin
            seed = Tb_xs(seed);
            apply(seed[15:8]);
        end
        @(posedge clk); #3;
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
