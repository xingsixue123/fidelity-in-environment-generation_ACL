`timescale 1 ps/1 ps

module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic [8:0] Cur_PC;
    logic [31:0] Imm, AluResult;
    logic JalrSel, Branch;
    logic [31:0] PC_Imm_r, PC_Four_r, BrPC_r, PC_Imm_d, PC_Four_d, BrPC_d;
    logic PcSel_r, PcSel_d;
    integer errors = 0, samples = 0;

    wire [96:0] refv = {PC_Imm_r, PC_Four_r, BrPC_r, PcSel_r};
    wire [96:0] dutv = {PC_Imm_d, PC_Four_d, BrPC_d, PcSel_d};

    RefModule r(.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch),
                .AluResult(AluResult), .PC_Imm(PC_Imm_r), .PC_Four(PC_Four_r),
                .BrPC(BrPC_r), .PcSel(PcSel_r));
    TopModule d(.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch),
                .AluResult(AluResult), .PC_Imm(PC_Imm_d), .PC_Four(PC_Four_d),
                .BrPC(BrPC_d), .PcSel(PcSel_d));

    always @(posedge clk, negedge clk) begin
        samples = samples + 1;
        if (!(refv === (refv ^ dutv ^ refv))) errors = errors + 1;
    end

    integer i;
    initial begin
        Cur_PC = 0; Imm = 0; JalrSel = 0; Branch = 0; AluResult = 0;
        repeat (500) begin
            @(posedge clk);
            Cur_PC <= $urandom;
            Imm <= $urandom;
            JalrSel <= $urandom;
            Branch <= $urandom;
            AluResult <= $urandom & (($urandom & 1) ? 32'hFFFFFFFE : 32'hFFFFFFFF);
        end
        @(posedge clk); #1;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
