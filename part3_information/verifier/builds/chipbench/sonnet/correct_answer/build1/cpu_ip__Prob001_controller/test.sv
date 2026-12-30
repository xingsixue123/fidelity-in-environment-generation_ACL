`timescale 1ns/1ps
// Testbench for the (combinational) RISC-V controller. All 128 opcodes are applied in several orders
// (ascending, descending, shuffled, and all 128x128 opcode->opcode transitions).
// Only what the prompt determines is compared (see care()):
//   - ALUSrc for every opcode (prompt: 0 for every opcode except LW/SW/I-type/JALR)
//   - for the 9 defined RV32 opcodes: RegWrite, MemRead, MemWrite, ALUOp, Branch, JalrSel
//   - MemtoReg only for R/I/LW, RWSel only for instructions that write the register file
//   - for undefined opcodes nothing but ALUSrc.
module tb;
    reg clk = 1'b0;
    always #2 clk = ~clk;

    reg  [6:0] Opcode;
    wire r_ALUSrc, r_MemtoReg, r_RegWrite, r_MemRead, r_MemWrite, r_Branch, r_JalrSel;
    wire [1:0] r_ALUOp, r_RWSel;
    wire d_ALUSrc, d_MemtoReg, d_RegWrite, d_MemRead, d_MemWrite, d_Branch, d_JalrSel;
    wire [1:0] d_ALUOp, d_RWSel;

    RefModule u_ref (.Opcode(Opcode), .ALUSrc(r_ALUSrc), .MemtoReg(r_MemtoReg), .RegWrite(r_RegWrite),
                     .MemRead(r_MemRead), .MemWrite(r_MemWrite), .ALUOp(r_ALUOp), .Branch(r_Branch),
                     .JalrSel(r_JalrSel), .RWSel(r_RWSel));
    TopModule u_dut (.Opcode(Opcode), .ALUSrc(d_ALUSrc), .MemtoReg(d_MemtoReg), .RegWrite(d_RegWrite),
                     .MemRead(d_MemRead), .MemWrite(d_MemWrite), .ALUOp(d_ALUOp), .Branch(d_Branch),
                     .JalrSel(d_JalrSel), .RWSel(d_RWSel));

    // bit order: [10]=ALUSrc [9]=MemtoReg [8]=RegWrite [7]=MemRead [6]=MemWrite [5:4]=ALUOp [3]=Branch [2]=JalrSel [1:0]=RWSel
    wire [10:0] rv = {r_ALUSrc, r_MemtoReg, r_RegWrite, r_MemRead, r_MemWrite, r_ALUOp, r_Branch, r_JalrSel, r_RWSel};
    wire [10:0] dv = {d_ALUSrc, d_MemtoReg, d_RegWrite, d_MemRead, d_MemWrite, d_ALUOp, d_Branch, d_JalrSel, d_RWSel};

    integer errors  = 0;
    integer samples = 0;

    function [10:0] care(input [6:0] op);
        reg [10:0] m;
        begin
            m = 11'b100_0000_0000;                       // ALUSrc: always determined
            case (op)
                7'b0110011, 7'b0010011, 7'b0000011,      // R, I, LW
                7'b0100011, 7'b1100011, 7'b1101111,      // SW, BR, JAL
                7'b1100111, 7'b0110111, 7'b0010111:      // JALR, LUI, AUIPC
                    m = m | 11'b001_1111_1100;           // RegWrite MemRead MemWrite ALUOp Branch JalrSel
                default: ;
            endcase
            case (op)
                7'b0110011, 7'b0010011, 7'b0000011: m = m | 11'b010_0000_0000; // MemtoReg
                default: ;
            endcase
            case (op)
                7'b0110011, 7'b0010011, 7'b0000011,
                7'b1101111, 7'b1100111, 7'b0110111, 7'b0010111: m = m | 11'b000_0000_0011; // RWSel
                default: ;
            endcase
            care = m;
        end
    endfunction

    task automatic check;
        reg [10:0] m;
        begin
            m = care(Opcode);
            samples = samples + 1;
            if (((rv ^ dv) & m) !== 11'b0) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t Opcode=%b exp=%b got=%b care=%b", $time, Opcode, rv, dv, m);
            end
        end
    endtask

    // apply an opcode at the falling clock edge, sample after it has settled (before the rising edge)
    task automatic apply(input [6:0] op);
        begin
            @(negedge clk);
            Opcode = op;
            #1 check;
        end
    endtask

    integer i, j, k;
    integer seed = 32'h1c0de001;
    initial begin
        Opcode = 7'd0;
        // pass 1: ascending, pass 2: descending
        for (i = 0; i < 128; i = i + 1) apply(i[6:0]);
        for (i = 127; i >= 0; i = i - 1) apply(i[6:0]);
        // pass 3: shuffled order (affine permutation of 0..127)
        for (i = 0; i < 128; i = i + 1) apply(((i * 37 + 11) % 128));
        for (i = 0; i < 128; i = i + 1) apply(((i * 101 + 5) % 128));
        // pass 4: every opcode -> opcode transition
        for (i = 0; i < 128; i = i + 1)
            for (j = 0; j < 128; j = j + 1) begin
                apply(i[6:0]);
                apply(j[6:0]);
            end
        // pass 5: random
        for (k = 0; k < 2000; k = k + 1) apply($random(seed));
        @(negedge clk);
        $finish;
    end

    initial begin
        #100000000;
        $display("TIMEOUT");
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
