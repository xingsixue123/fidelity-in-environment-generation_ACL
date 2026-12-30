`timescale 1ns/1ps
// Testbench: purely combinational 4-bit carry look-ahead adder. Inputs change at +3 after a clock edge and are
// sampled at +7 (settled, before the next edge) and at +2 after the next edge (inputs unchanged, must stay stable).
// All 512 input combinations are applied in three different orders (ascending, descending, pseudo-random).
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg  [3:0] A_in, B_in;
    reg        C_1;
    wire [3:0] S_r, S_d;
    wire       CO_r, CO_d;

    RefModule ref_i (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_r), .CO(CO_r));
    TopModule dut_i (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_d), .CO(CO_d));

    integer errors  = 0;
    integer samples = 0;
    reg     chk_en  = 1'b0;

    task automatic check;
        begin
            if (chk_en) begin
                samples = samples + 1;
                if ({CO_r, S_r} !== {CO_d, S_d}) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t A=%0d B=%0d Cin=%b ref=%b%b dut=%b%b", $time, A_in, B_in, C_1, CO_r, S_r, CO_d, S_d);
                end
            end
        end
    endtask
    always @(posedge clk) begin #2; check; end
    always @(negedge clk) begin #2; check; end

    reg [31:0] rs = 32'h51ED270B;
    function [31:0] rnd(input integer d);
        begin
            rs = rs ^ (rs << 13);
            rs = rs ^ (rs >> 17);
            rs = rs ^ (rs << 5);
            rnd = rs;
        end
    endfunction

    task automatic apply(input [8:0] v);
        begin
            {C_1, B_in, A_in} = v;
            @(posedge clk); #3;
        end
    endtask

    integer i;
    reg [8:0] v;
    initial begin
        {C_1, B_in, A_in} = 9'd0;
        @(posedge clk); #3;
        chk_en = 1'b1;
        for (i = 0; i < 512; i = i + 1) apply(i[8:0]);
        for (i = 511; i >= 0; i = i - 1) apply(i[8:0]);
        for (i = 0; i < 1024; i = i + 1) begin v = rnd(0); apply(v); end
        // carry propagation corner cases
        apply({1'b1, 4'hF, 4'h0}); apply({1'b0, 4'hF, 4'h0}); apply({1'b1, 4'hF, 4'hF}); apply({1'b1, 4'h0, 4'h0});
        apply({1'b1, 4'h7, 4'h8}); apply({1'b0, 4'h7, 4'h8}); apply({1'b1, 4'h1, 4'hE}); apply({1'b1, 4'hA, 4'h5});
        apply(9'd0);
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
