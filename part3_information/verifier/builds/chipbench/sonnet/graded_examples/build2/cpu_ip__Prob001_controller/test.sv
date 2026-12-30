`timescale 1ns/1ps
// Combinational controller. Inputs change 1ns after posedge and 1ns after negedge (two vectors per clock period);
// outputs compared 1ns and 2ns after every input change, and again 4ns after posedge / 9ns after posedge.
// Defined opcodes: all 9 outputs compared. Undefined opcodes: only the "side-effect" signals
// (ALUSrc, RegWrite, MemRead, MemWrite, Branch, JalrSel) must be 0; MemtoReg/ALUOp/RWSel are not compared.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg  [6:0] Opcode;
    wire r_ALUSrc, r_MemtoReg, r_RegWrite, r_MemRead, r_MemWrite, r_Branch, r_JalrSel;
    wire d_ALUSrc, d_MemtoReg, d_RegWrite, d_MemRead, d_MemWrite, d_Branch, d_JalrSel;
    wire [1:0] r_ALUOp, r_RWSel, d_ALUOp, d_RWSel;

    RefModule ref_i (.Opcode(Opcode), .ALUSrc(r_ALUSrc), .MemtoReg(r_MemtoReg), .RegWrite(r_RegWrite),
        .MemRead(r_MemRead), .MemWrite(r_MemWrite), .ALUOp(r_ALUOp), .Branch(r_Branch), .JalrSel(r_JalrSel), .RWSel(r_RWSel));
    TopModule dut_i (.Opcode(Opcode), .ALUSrc(d_ALUSrc), .MemtoReg(d_MemtoReg), .RegWrite(d_RegWrite),
        .MemRead(d_MemRead), .MemWrite(d_MemWrite), .ALUOp(d_ALUOp), .Branch(d_Branch), .JalrSel(d_JalrSel), .RWSel(d_RWSel));

    function automatic is_def(input [6:0] op);
        is_def = (op === 7'b0110011) || (op === 7'b0010011) || (op === 7'b0000011) || (op === 7'b0100011) ||
                 (op === 7'b1100011) || (op === 7'b1101111) || (op === 7'b1100111) || (op === 7'b0110111) ||
                 (op === 7'b0010111);
    endfunction

    integer errors = 0, samples = 0;
    reg bad;
    task automatic check(input integer tag);
        begin
            samples = samples + 1;
            bad = 0;
            if ({r_ALUSrc, r_RegWrite, r_MemRead, r_MemWrite, r_Branch, r_JalrSel} !==
                {d_ALUSrc, d_RegWrite, d_MemRead, d_MemWrite, d_Branch, d_JalrSel}) bad = 1;
            if (is_def(Opcode)) begin
                if ({r_MemtoReg, r_ALUOp, r_RWSel} !== {d_MemtoReg, d_ALUOp, d_RWSel}) bad = 1;
            end
            if (bad) begin
                errors = errors + 1;
                if (errors <= 5) $display("MISMATCH t=%0t tag=%0d op=%b ref={ALUSrc=%b MtR=%b RW=%b MR=%b MW=%b ALUOp=%b Br=%b Jr=%b RWSel=%b} dut={%b %b %b %b %b %b %b %b %b}",
                    $time, tag, Opcode, r_ALUSrc, r_MemtoReg, r_RegWrite, r_MemRead, r_MemWrite, r_ALUOp, r_Branch, r_JalrSel, r_RWSel,
                    d_ALUSrc, d_MemtoReg, d_RegWrite, d_MemRead, d_MemWrite, d_ALUOp, d_Branch, d_JalrSel, d_RWSel);
            end
        end
    endtask

    // clock-sampling points (inputs are stable here)
    always @(posedge clk) begin
        #4 check(1);
        #5 check(2);
    end

    // two vectors per clock period: one 1ns after posedge, one 1ns after negedge
    reg phase = 0;
    task automatic vec(input [6:0] op);
        begin
            if (!phase) begin @(posedge clk); end else begin @(negedge clk); end
            phase = ~phase;
            #1 Opcode = op;
            #1 check(3);
            #1 check(4);
        end
    endtask

    integer i, j, k;
    reg [6:0] perm [0:127];
    reg [6:0] tmp;
    initial begin
        Opcode = 7'b0110011;
        @(posedge clk);
        // ascending / descending
        for (i = 0; i < 128; i = i + 1) vec(i[6:0]);
        for (i = 127; i >= 0; i = i - 1) vec(i[6:0]);
        // all ordered pairs (catches latches / state holding between opcodes)
        for (i = 0; i < 128; i = i + 1)
            for (j = 0; j < 128; j = j + 1) begin
                vec(i[6:0]); vec(j[6:0]);
            end
        // random permutations and random opcodes
        for (k = 0; k < 8; k = k + 1) begin
            for (i = 0; i < 128; i = i + 1) perm[i] = i[6:0];
            for (i = 127; i > 0; i = i - 1) begin
                j = $urandom % (i + 1);
                tmp = perm[i]; perm[i] = perm[j]; perm[j] = tmp;
            end
            for (i = 0; i < 128; i = i + 1) vec(perm[i]);
        end
        for (i = 0; i < 2000; i = i + 1) vec($urandom);
        @(posedge clk); #3;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #100000000; $display("TIMEOUT"); $finish; end
endmodule
