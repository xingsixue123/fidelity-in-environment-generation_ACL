`timescale 1ns/1ps
module tb;
    reg clk = 0;
    always #5 clk = ~clk;
    reg [6:0] Opcode;
    wire ALUSrc_1, MemtoReg_1, RegWrite_1, MemRead_1, MemWrite_1, Branch_1, JalrSel_1;
    wire [1:0] ALUOp_1, RWSel_1;
    wire ALUSrc_2, MemtoReg_2, RegWrite_2, MemRead_2, MemWrite_2, Branch_2, JalrSel_2;
    wire [1:0] ALUOp_2, RWSel_2;
    integer errors = 0, samples = 0, i;
    reg [6:0] ops [0:8];

    RefModule r_ref(.Opcode(Opcode), .ALUSrc(ALUSrc_1), .MemtoReg(MemtoReg_1),
        .RegWrite(RegWrite_1), .MemRead(MemRead_1), .MemWrite(MemWrite_1),
        .ALUOp(ALUOp_1), .Branch(Branch_1), .JalrSel(JalrSel_1), .RWSel(RWSel_1));
    TopModule dut(.Opcode(Opcode), .ALUSrc(ALUSrc_2), .MemtoReg(MemtoReg_2),
        .RegWrite(RegWrite_2), .MemRead(MemRead_2), .MemWrite(MemWrite_2),
        .ALUOp(ALUOp_2), .Branch(Branch_2), .JalrSel(JalrSel_2), .RWSel(RWSel_2));

    always @(posedge clk) begin
        #1; samples = samples + 1;
        if ({ALUSrc_1,MemtoReg_1,RegWrite_1,MemRead_1,MemWrite_1,ALUOp_1,Branch_1,JalrSel_1,RWSel_1} !==
            {ALUSrc_2,MemtoReg_2,RegWrite_2,MemRead_2,MemWrite_2,ALUOp_2,Branch_2,JalrSel_2,RWSel_2}) begin
            errors = errors + 1;
            if (errors < 5) $display("mismatch opcode=%b ref=%b dut=%b", Opcode,
                {ALUSrc_1,MemtoReg_1,RegWrite_1,MemRead_1,MemWrite_1,ALUOp_1,Branch_1,JalrSel_1,RWSel_1},
                {ALUSrc_2,MemtoReg_2,RegWrite_2,MemRead_2,MemWrite_2,ALUOp_2,Branch_2,JalrSel_2,RWSel_2});
        end
    end

    initial begin
        ops[0] = 7'b0110011; ops[1] = 7'b0010011; ops[2] = 7'b0000011;
        ops[3] = 7'b0100011; ops[4] = 7'b1100011; ops[5] = 7'b1101111;
        ops[6] = 7'b1100111; ops[7] = 7'b0110111; ops[8] = 7'b0010111;
        Opcode = ops[0];
        for (i = 0; i < 9; i = i + 1) begin
            @(negedge clk); Opcode = ops[i];
            repeat (2) @(negedge clk);
        end
        repeat (4) @(negedge clk);
        $finish;
    end
    initial begin #20000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
