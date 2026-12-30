`timescale 1ns/1ps
// Testbench: 8-bit ALU (combinational). Exhaustive over all 2^18 (in_A, in_B, in_operation) combinations,
// one new vector per ns, compared 0.5 ns after each change; then random single-input transitions.
module tb;
    reg  [7:0] in_A, in_B;
    reg  [1:0] in_operation;
    wire [7:0] out_ref, out_dut;

    RefModule ref_i (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_ref));
    TopModule dut_i (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk     = 0;

    initial begin
        #0.5;
        forever begin
            #1;
            if (chk) begin
                samples = samples + 1;
                if (out_ref !== out_dut) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t op=%b A=%h B=%h exp=%h got=%h",
                                 $time, in_operation, in_A, in_B, out_ref, out_dut);
                end
            end
        end
    end

    integer i;
    reg [31:0] lfsr = 32'h5eed1234;
    initial begin
        in_A = 0; in_B = 0; in_operation = 0;
        #2 chk = 1;
        for (i = 0; i < 262144; i = i + 1) begin
            {in_operation, in_A, in_B} = i[17:0];
            #1;
        end
        // random transitions that change only one input at a time
        for (i = 0; i < 4000; i = i + 1) begin
            lfsr = lfsr ^ (lfsr << 13); lfsr = lfsr ^ (lfsr >> 17); lfsr = lfsr ^ (lfsr << 5);
            case (lfsr[31:30])
                2'd0: in_A = lfsr[7:0];
                2'd1: in_B = lfsr[15:8];
                default: in_operation = lfsr[17:16];
            endcase
            #1;
        end
        #2 $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
