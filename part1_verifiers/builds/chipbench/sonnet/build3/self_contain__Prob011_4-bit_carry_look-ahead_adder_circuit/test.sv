`timescale 1ns/1ps
// Testbench: 4-bit carry look-ahead adder (purely combinational).
// Exhaustive: all 512 combinations of A_in, B_in, C_1, applied in three different orders
// (ascending, descending, pseudo-random) so that any state-holding/latch behaviour is exposed.
module tb;
    reg  [3:0] A_in, B_in;
    reg        C_1;
    wire [3:0] S_ref, S_dut;
    wire       CO_ref, CO_dut;

    RefModule ref_i (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_ref), .CO(CO_ref));
    TopModule dut_i (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_dut), .CO(CO_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk     = 0;

    // Stimulus only changes at integer times; sample at x.5.
    initial begin
        #0.5;
        forever begin
            #1;
            if (chk) begin
                samples = samples + 1;
                if ({CO_ref, S_ref} !== {CO_dut, S_dut}) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t A=%b B=%b Cin=%b exp CO,S=%b,%b got CO,S=%b,%b",
                                 $time, A_in, B_in, C_1, CO_ref, S_ref, CO_dut, S_dut);
                end
            end
        end
    end

    integer i, k;
    reg [8:0] v;
    initial begin
        A_in = 0; B_in = 0; C_1 = 0;
        #2;
        chk = 1;
        for (i = 0; i < 512; i = i + 1) begin
            {A_in, B_in, C_1} = i[8:0];
            #2;
        end
        for (i = 511; i >= 0; i = i - 1) begin
            {A_in, B_in, C_1} = i[8:0];
            #2;
        end
        v = 9'd1;
        for (k = 0; k < 1024; k = k + 1) begin
            v = {v[7:0], v[8] ^ v[4]};          // 9-bit LFSR (maximal length)
            if (v == 0) v = 9'd1;
            {A_in, B_in, C_1} = v;
            #2;
        end
        // single-input toggles from a few base points
        for (i = 0; i < 16; i = i + 1) begin
            A_in = i[3:0]; B_in = ~i[3:0]; C_1 = 0; #2;
            C_1 = 1; #2; C_1 = 0; #2;
            A_in = ~A_in; #2;
            B_in = ~B_in; #2;
        end
        #2;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
