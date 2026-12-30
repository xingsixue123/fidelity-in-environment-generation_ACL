`timescale 1ns/1ps

module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg [6:0] Opcode;
    wire ALUSrc_ref, MemtoReg_ref, RegWrite_ref, MemRead_ref, MemWrite_ref, Branch_ref, JalrSel_ref;
    wire [1:0] ALUOp_ref, RWSel_ref;
    wire ALUSrc_dut, MemtoReg_dut, RegWrite_dut, MemRead_dut, MemWrite_dut, Branch_dut, JalrSel_dut;
    wire [1:0] ALUOp_dut, RWSel_dut;

    integer errors = 0;
    integer samples = 0;

    RefModule r(.Opcode(Opcode), .ALUSrc(ALUSrc_ref), .MemtoReg(MemtoReg_ref),
        .RegWrite(RegWrite_ref), .MemRead(MemRead_ref), .MemWrite(MemWrite_ref),
        .ALUOp(ALUOp_ref), .Branch(Branch_ref), .JalrSel(JalrSel_ref), .RWSel(RWSel_ref));
    TopModule d(.Opcode(Opcode), .ALUSrc(ALUSrc_dut), .MemtoReg(MemtoReg_dut),
        .RegWrite(RegWrite_dut), .MemRead(MemRead_dut), .MemWrite(MemWrite_dut),
        .ALUOp(ALUOp_dut), .Branch(Branch_dut), .JalrSel(JalrSel_dut), .RWSel(RWSel_dut));

    task automatic check;
        begin
            samples = samples + 1;
            if (ALUSrc_ref   !== ALUSrc_dut)   errors = errors + 1;
            if (MemtoReg_ref !== MemtoReg_dut) errors = errors + 1;
            if (RegWrite_ref !== RegWrite_dut) errors = errors + 1;
            if (MemRead_ref  !== MemRead_dut)  errors = errors + 1;
            if (MemWrite_ref !== MemWrite_dut) errors = errors + 1;
            if (ALUOp_ref    !== ALUOp_dut)    errors = errors + 1;
            if (Branch_ref   !== Branch_dut)   errors = errors + 1;
            if (JalrSel_ref  !== JalrSel_dut)  errors = errors + 1;
            if (RWSel_ref    !== RWSel_dut)    errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin
        #1;
        check;
    end

    integer i;
    initial begin
        Opcode = 0;
        for (i = 0; i < 128; i = i + 1) begin
            @(negedge clk);
            Opcode = i[6:0];
        end
        @(negedge clk);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
