`timescale 1ns/1ps
// Testbench: ALU control decoder. The input space is only 2*7*3 = 12 bits, so it is applied exhaustively
// (4096 vectors, twice, in two different orders).
module tb;
    reg  [1:0] ALUOp;
    reg  [6:0] Funct7;
    reg  [2:0] Funct3;
    wire [3:0] r_op, d_op;

    RefModule ref_i (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(r_op));
    TopModule dut_i (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(d_op));

    integer errors = 0, samples = 0;
    reg chk = 0;
    initial begin
        #0.5;
        forever begin
            #1;
            if (chk) begin
                samples = samples + 1;
                if (r_op !== d_op) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t ALUOp=%b Funct3=%b Funct7=%b exp=%b got=%b", $time, ALUOp, Funct3, Funct7, r_op, d_op);
                end
            end
        end
    end

    integer i;
    reg [11:0] v;
    initial begin
        ALUOp = 0; Funct7 = 0; Funct3 = 0;
        #2; chk = 1;
        for (i = 0; i < 4096; i = i + 1) begin
            {ALUOp, Funct3, Funct7} = i[11:0]; #2;
        end
        for (i = 0; i < 4096; i = i + 1) begin
            v = i[11:0] * 12'd2731 + 12'd77;   // odd multiplier => permutation of 0..4095
            {Funct7, Funct3, ALUOp} = v; #2;
        end
        #2;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000; $display("TIMEOUT"); $finish; end
endmodule
