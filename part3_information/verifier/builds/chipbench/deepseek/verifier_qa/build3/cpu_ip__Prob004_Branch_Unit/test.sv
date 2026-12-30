`timescale 1ns/1ps

module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg [8:0] Cur_PC;
    reg [31:0] Imm, AluResult;
    reg JalrSel, Branch;
    wire [31:0] PC_Imm_ref, PC_Four_ref, BrPC_ref;
    wire PcSel_ref;
    wire [31:0] PC_Imm_dut, PC_Four_dut, BrPC_dut;
    wire PcSel_dut;
    integer errors = 0, samples = 0, i;

    RefModule r(.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch),
        .AluResult(AluResult), .PC_Imm(PC_Imm_ref), .PC_Four(PC_Four_ref),
        .BrPC(BrPC_ref), .PcSel(PcSel_ref));
    TopModule d(.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch),
        .AluResult(AluResult), .PC_Imm(PC_Imm_dut), .PC_Four(PC_Four_dut),
        .BrPC(BrPC_dut), .PcSel(PcSel_dut));

    task automatic check;
        begin
            samples = samples + 1;
            if (PC_Imm_ref !== PC_Imm_dut) errors = errors + 1;
            if (PC_Four_ref !== PC_Four_dut) errors = errors + 1;
            if (BrPC_ref !== BrPC_dut) errors = errors + 1;
            if (PcSel_ref !== PcSel_dut) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin
        #1;
        check;
    end

    initial begin
        Cur_PC = 0; Imm = 0; AluResult = 0; JalrSel = 0; Branch = 0;
        for (i = 0; i < 1000; i = i + 1) begin
            @(negedge clk);
            Cur_PC = $urandom;
            Imm = $urandom;
            AluResult = $urandom;
            JalrSel = $urandom;
            Branch = $urandom;
        end
        @(negedge clk);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
