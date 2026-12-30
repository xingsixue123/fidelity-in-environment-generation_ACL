`timescale 1 ps/1 ps

module stimulus_gen (
    input clk,
    output logic [8:0] Cur_PC,
    output logic [31:0] Imm,
    output logic JalrSel,
    output logic Branch,
    output logic [31:0] AluResult
);
    initial begin
        Cur_PC = 9'b0;
        Imm = 32'b0;
        JalrSel = 1'b0;
        Branch = 1'b0;
        AluResult = 32'b0;
        @(posedge clk);
        repeat (400) begin
            @(posedge clk);
            Cur_PC = $urandom_range(0, 511);
            Imm = $urandom();
            JalrSel = $urandom_range(0, 1);
            Branch = $urandom_range(0, 1);
            AluResult = $urandom();
        end
        @(posedge clk);
        repeat (50) begin
            @(posedge clk);
            Cur_PC = $urandom_range(0, 511);
            Imm = $urandom();
            JalrSel = $urandom_range(0, 1);
            Branch = $urandom_range(0, 1);
            AluResult = $urandom();
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;



    logic [8:0] Cur_PC;
    logic [31:0] Imm;
    logic JalrSel;
    logic Branch;
    logic [31:0] AluResult;
    logic [31:0] PC_Imm;
    logic [31:0] PC_Four;
    logic [31:0] BrPC;
    logic PcSel;
    logic [31:0] PC_Imm_ref;
    logic [31:0] PC_Four_ref;
    logic [31:0] BrPC_ref;
    logic PcSel_ref;
    logic [31:0] PC_Imm_dut;
    logic [31:0] PC_Four_dut;
    logic [31:0] BrPC_dut;
    logic PcSel_dut;


    stimulus_gen stim1 (
        .clk,
        .Cur_PC(Cur_PC),
        .Imm(Imm),
        .JalrSel(JalrSel),
        .Branch(Branch),
        .AluResult(AluResult)

    );

    RefModule good1 (
        .clk(clk),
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
        .clk(clk),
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

    int stats1_errors = 0;
    int stats1_clocks = 0;

    always @(posedge clk or negedge clk) begin
        stats1_clocks++;
        if (!(PC_Imm_ref === PC_Imm_dut && PC_Four_ref === PC_Four_dut && BrPC_ref === BrPC_dut && PcSel_ref === PcSel_dut)) stats1_errors++;
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1_errors, stats1_clocks);
    end

    initial begin
        #1000000 begin $display("TIMEOUT"); $finish(); end
    end
endmodule
