`timescale 1 ps/1 ps

module stimulus_gen (
    output logic [8:0] Cur_PC,
    output logic [31:0] Imm,
    output logic JalrSel,
    output logic Branch,
    output logic [31:0] AluResult,
    input wire [31:0] PC_Imm,
    input wire [31:0] PC_Four,
    input wire [31:0] BrPC,
    input wire PcSel
);
    initial begin
        repeat (2000) begin Cur_PC <= $urandom; Imm <= $urandom; JalrSel <= $urandom & 1; Branch <= $urandom & 1; AluResult <= $urandom; #2; end
        #2;
    end
endmodule

module tb;
     logic [8:0] Cur_PC;
     logic [31:0] Imm;
     logic JalrSel;
     logic Branch;
     logic [31:0] AluResult;
     wire [31:0] PC_Imm_ref;
     wire [31:0] PC_Imm_dut;
     wire [31:0] PC_Four_ref;
     wire [31:0] PC_Four_dut;
     wire [31:0] BrPC_ref;
     wire [31:0] BrPC_dut;
     wire PcSel_ref;
     wire PcSel_dut;
    integer clocks = 0;
    integer errors = 0;
    wire tb_match = 1'b1 && (PC_Imm_ref === PC_Imm_dut) && (PC_Four_ref === PC_Four_dut) && (BrPC_ref === BrPC_dut) && (PcSel_ref === PcSel_dut);
    stimulus_gen stim1 (
        .Cur_PC(Cur_PC),
        .Imm(Imm),
        .JalrSel(JalrSel),
        .Branch(Branch),
        .AluResult(AluResult)
    );

    RefModule good1 (
        .Cur_PC(Cur_PC),
        .Imm(Imm),
        .JalrSel(JalrSel),
        .Branch(Branch),
        .AluResult(AluResult),
        .PC_Imm(PC_Imm_ref),
        .PC_Four(PC_Four_ref),
        .BrPC(BrPC_ref),
        .PcSel(PcSel_ref)
    );

    TopModule top_module1 (
        .Cur_PC(Cur_PC),
        .Imm(Imm),
        .JalrSel(JalrSel),
        .Branch(Branch),
        .AluResult(AluResult),
        .PC_Imm(PC_Imm_dut),
        .PC_Four(PC_Four_dut),
        .BrPC(BrPC_dut),
        .PcSel(PcSel_dut)
    );

    always @(Cur_PC or Imm or JalrSel or Branch or AluResult) begin
        #1;
        clocks = clocks + 1;
        if (!tb_match) errors = errors + 1;
    end
    final begin
        if (errors != 0) $display("Hint: first/total mismatches reflected below.");
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, clocks);
    end

    initial begin
        #700000;
        $display("TIMEOUT");
        $finish;
    end

endmodule
