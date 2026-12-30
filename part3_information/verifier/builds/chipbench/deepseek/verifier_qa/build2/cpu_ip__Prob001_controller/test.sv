`timescale 1 ps/1 ps

module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic [6:0] Opcode;
    logic ALUSrc_r, MemtoReg_r, RegWrite_r, MemRead_r, MemWrite_r, Branch_r, JalrSel_r;
    logic [1:0] ALUOp_r, RWSel_r;
    logic ALUSrc_d, MemtoReg_d, RegWrite_d, MemRead_d, MemWrite_d, Branch_d, JalrSel_d;
    logic [1:0] ALUOp_d, RWSel_d;
    integer errors = 0, samples = 0;

    wire [11:0] refv = {ALUSrc_r,MemtoReg_r,RegWrite_r,MemRead_r,MemWrite_r,ALUOp_r,Branch_r,JalrSel_r,RWSel_r};
    wire [11:0] dutv = {ALUSrc_d,MemtoReg_d,RegWrite_d,MemRead_d,MemWrite_d,ALUOp_d,Branch_d,JalrSel_d,RWSel_d};

    RefModule r(.Opcode(Opcode),
        .ALUSrc(ALUSrc_r), .MemtoReg(MemtoReg_r), .RegWrite(RegWrite_r),
        .MemRead(MemRead_r), .MemWrite(MemWrite_r), .ALUOp(ALUOp_r),
        .Branch(Branch_r), .JalrSel(JalrSel_r), .RWSel(RWSel_r));
    TopModule d(.Opcode(Opcode),
        .ALUSrc(ALUSrc_d), .MemtoReg(MemtoReg_d), .RegWrite(RegWrite_d),
        .MemRead(MemRead_d), .MemWrite(MemWrite_d), .ALUOp(ALUOp_d),
        .Branch(Branch_d), .JalrSel(JalrSel_d), .RWSel(RWSel_d));

    always @(posedge clk, negedge clk) begin
        samples = samples + 1;
        if (!(refv === (refv ^ dutv ^ refv))) errors = errors + 1;
    end

    integer i;
    initial begin
        Opcode = 0;
        for (i = 0; i < 128; i = i + 1) begin
            @(posedge clk);
            Opcode <= i[6:0];
        end
        repeat (300) begin
            @(posedge clk);
            Opcode <= $urandom;
        end
        @(posedge clk); #1;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
