`timescale 1ns/1ps
// Testbench: full subtractor (combinational). Exhaustive over {A,B,Ci}, in many different orders
// (so every single-input transition is exercised), compared 0.5 ns after every integer-time change.
module tb;
    reg  A, B, Ci;
    wire D_ref, Co_ref, D_dut, Co_dut;

    RefModule ref_i (.A(A), .B(B), .Ci(Ci), .D(D_ref), .Co(Co_ref));
    TopModule dut_i (.A(A), .B(B), .Ci(Ci), .D(D_dut), .Co(Co_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk     = 0;

    initial begin
        #0.5;
        forever begin
            #1;
            if (chk) begin
                samples = samples + 1;
                if ({D_ref, Co_ref} !== {D_dut, Co_dut}) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t A=%b B=%b Ci=%b exp D=%b Co=%b got D=%b Co=%b",
                                 $time, A, B, Ci, D_ref, Co_ref, D_dut, Co_dut);
                end
            end
        end
    end

    integer i, j;
    reg [31:0] lfsr = 32'h1badc0de;
    initial begin
        A = 0; B = 0; Ci = 0;
        #2 chk = 1;
        // each of the 8 input vectors in order, twice
        for (j = 0; j < 2; j = j + 1)
            for (i = 0; i < 8; i = i + 1) begin
                {A, B, Ci} = i[2:0]; #2;
            end
        // all 64 ordered transitions between input vectors
        for (i = 0; i < 8; i = i + 1)
            for (j = 0; j < 8; j = j + 1) begin
                {A, B, Ci} = i[2:0]; #2;
                {A, B, Ci} = j[2:0]; #2;
            end
        // random walk
        for (i = 0; i < 2000; i = i + 1) begin
            lfsr = lfsr ^ (lfsr << 13); lfsr = lfsr ^ (lfsr >> 17); lfsr = lfsr ^ (lfsr << 5);
            {A, B, Ci} = lfsr[10:8];
            #1;
        end
        #2 $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
