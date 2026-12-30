`timescale 1ns/1ps
// Testbench: constant multiplier B = A * 0xFB (combinational). Exhaustive over all 256 inputs
// in ascending, descending and pseudo-random order (so that no hidden state is relied upon).
module tb;
    reg  [7:0]  A;
    wire [15:0] B_ref, B_dut;

    RefModule ref_i (.A(A), .B(B_ref));
    TopModule dut_i (.A(A), .B(B_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk     = 0;

    initial begin
        #0.5;
        forever begin
            #1;
            if (chk) begin
                samples = samples + 1;
                if (B_ref !== B_dut) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0d A=%0d exp=%0d got=%0d", $time, A, B_ref, B_dut);
                end
            end
        end
    end

    integer i;
    reg [31:0] lfsr;
    initial begin
        A = 8'd0;
        lfsr = 32'h1BADB002;
        #2;
        chk = 1;
        for (i = 0; i < 256; i = i + 1) begin A = i[7:0]; #2; end
        for (i = 255; i >= 0; i = i - 1) begin A = i[7:0]; #2; end
        for (i = 0; i < 1000; i = i + 1) begin
            lfsr = {lfsr[30:0], lfsr[31] ^ lfsr[21] ^ lfsr[1] ^ lfsr[0]};
            A = lfsr[15:8];
            #2;
        end
        // single-bit and walking patterns
        for (i = 0; i < 8; i = i + 1) begin A = 8'd1 << i; #2; A = ~(8'd1 << i); #2; end
        #2;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);

    initial begin
        #100000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
