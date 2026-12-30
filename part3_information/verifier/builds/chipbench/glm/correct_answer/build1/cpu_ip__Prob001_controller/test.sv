`timescale 1ps/1ps
module tb ;
    localparam integer CYCLES = 1500;
    integer errors = 0;
    integer samples = 0;
    integer cycle;
    integer index;
    logic [6:0] Opcode;
    wire  ref_ALUSrc;
    wire  cand_ALUSrc;
    wire  ref_MemtoReg;
    wire  cand_MemtoReg;
    wire  ref_RegWrite;
    wire  cand_RegWrite;
    wire  ref_MemRead;
    wire  cand_MemRead;
    wire  ref_MemWrite;
    wire  cand_MemWrite;
    wire [1:0] ref_ALUOp;
    wire [1:0] cand_ALUOp;
    wire  ref_Branch;
    wire  cand_Branch;
    wire  ref_JalrSel;
    wire  cand_JalrSel;
    wire [1:0] ref_RWSel;
    wire [1:0] cand_RWSel;

    RefModule reference (
        .Opcode(Opcode),
        .ALUSrc(ref_ALUSrc),
        .MemtoReg(ref_MemtoReg),
        .RegWrite(ref_RegWrite),
        .MemRead(ref_MemRead),
        .MemWrite(ref_MemWrite),
        .ALUOp(ref_ALUOp),
        .Branch(ref_Branch),
        .JalrSel(ref_JalrSel),
        .RWSel(ref_RWSel)
    );

    TopModule candidate (
        .Opcode(Opcode),
        .ALUSrc(cand_ALUSrc),
        .MemtoReg(cand_MemtoReg),
        .RegWrite(cand_RegWrite),
        .MemRead(cand_MemRead),
        .MemWrite(cand_MemWrite),
        .ALUOp(cand_ALUOp),
        .Branch(cand_Branch),
        .JalrSel(cand_JalrSel),
        .RWSel(cand_RWSel)
    );

    initial Opcode = '0;

    task automatic randomize_inputs(input integer step);
        begin
            Opcode = $urandom % (2 ** (6 + 1));
        end
    endtask


    initial begin
        #49;
        samples = samples + 1;
        if (ref_ALUSrc !== cand_ALUSrc || ref_MemtoReg !== cand_MemtoReg || ref_RegWrite !== cand_RegWrite || ref_MemRead !== cand_MemRead || ref_MemWrite !== cand_MemWrite || ref_ALUOp !== cand_ALUOp || ref_Branch !== cand_Branch || ref_JalrSel !== cand_JalrSel || ref_RWSel !== cand_RWSel) errors = errors + 1;
        #1;
        for (cycle = 0; cycle < CYCLES; cycle = cycle + 1) begin
            #10;
            #1;
            randomize_inputs(cycle);
            #8;
            samples = samples + 1;
            if (ref_ALUSrc !== cand_ALUSrc || ref_MemtoReg !== cand_MemtoReg || ref_RegWrite !== cand_RegWrite || ref_MemRead !== cand_MemRead || ref_MemWrite !== cand_MemWrite || ref_ALUOp !== cand_ALUOp || ref_Branch !== cand_Branch || ref_JalrSel !== cand_JalrSel || ref_RWSel !== cand_RWSel) errors = errors + 1;
        end
        #20;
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
