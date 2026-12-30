`timescale 1ns/1ps
// Testbench: RISC-V controller (combinational). Every one of the 128 opcodes is applied (several
// times, in different orders) and all nine outputs are compared.
module tb;
    reg  [6:0] Opcode;
    wire       r_ALUSrc, r_MemtoReg, r_RegWrite, r_MemRead, r_MemWrite, r_Branch, r_JalrSel;
    wire [1:0] r_ALUOp, r_RWSel;
    wire       d_ALUSrc, d_MemtoReg, d_RegWrite, d_MemRead, d_MemWrite, d_Branch, d_JalrSel;
    wire [1:0] d_ALUOp, d_RWSel;

    RefModule ref_i (.Opcode(Opcode), .ALUSrc(r_ALUSrc), .MemtoReg(r_MemtoReg), .RegWrite(r_RegWrite),
                     .MemRead(r_MemRead), .MemWrite(r_MemWrite), .ALUOp(r_ALUOp), .Branch(r_Branch),
                     .JalrSel(r_JalrSel), .RWSel(r_RWSel));
    TopModule dut_i (.Opcode(Opcode), .ALUSrc(d_ALUSrc), .MemtoReg(d_MemtoReg), .RegWrite(d_RegWrite),
                     .MemRead(d_MemRead), .MemWrite(d_MemWrite), .ALUOp(d_ALUOp), .Branch(d_Branch),
                     .JalrSel(d_JalrSel), .RWSel(d_RWSel));

    wire [10:0] rv = {r_ALUSrc, r_MemtoReg, r_RegWrite, r_MemRead, r_MemWrite, r_ALUOp, r_Branch, r_JalrSel, r_RWSel};
    wire [10:0] dv = {d_ALUSrc, d_MemtoReg, d_RegWrite, d_MemRead, d_MemWrite, d_ALUOp, d_Branch, d_JalrSel, d_RWSel};

    integer errors = 0, samples = 0;
    reg chk = 0;
    initial begin
        #0.5;
        forever begin
            #1;
            if (chk) begin
                samples = samples + 1;
                if (rv !== dv) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t Opcode=%b exp={ALUSrc,MemtoReg,RegWrite,MemRead,MemWrite,ALUOp,Branch,JalrSel,RWSel}=%b got=%b",
                                 $time, Opcode, rv, dv);
                end
            end
        end
    end

    integer i, k;
    initial begin
        Opcode = 7'b0110011;
        #2; chk = 1;
        // all 128 opcodes ascending
        for (i = 0; i < 128; i = i + 1) begin Opcode = i[6:0]; #2; end
        // descending
        for (i = 127; i >= 0; i = i - 1) begin Opcode = i[6:0]; #2; end
        // the 9 real opcodes interleaved with their single-bit neighbours (catches partial decoders)
        for (i = 0; i < 128; i = i + 1) begin
            Opcode = 7'b0110011; #2; Opcode = i[6:0]; #2;
            Opcode = 7'b1100011; #2; Opcode = i[6:0]; #2;
        end
        for (k = 0; k < 7; k = k + 1) begin
            Opcode = 7'b0110011 ^ (7'b1 << k); #2;
            Opcode = 7'b0010011 ^ (7'b1 << k); #2;
            Opcode = 7'b0000011 ^ (7'b1 << k); #2;
            Opcode = 7'b0100011 ^ (7'b1 << k); #2;
            Opcode = 7'b1100011 ^ (7'b1 << k); #2;
            Opcode = 7'b1101111 ^ (7'b1 << k); #2;
            Opcode = 7'b1100111 ^ (7'b1 << k); #2;
            Opcode = 7'b0110111 ^ (7'b1 << k); #2;
            Opcode = 7'b0010111 ^ (7'b1 << k); #2;
        end
        // random
        repeat (1000) begin Opcode = $urandom; #2; end
        #2;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000; $display("TIMEOUT"); $finish; end
endmodule
