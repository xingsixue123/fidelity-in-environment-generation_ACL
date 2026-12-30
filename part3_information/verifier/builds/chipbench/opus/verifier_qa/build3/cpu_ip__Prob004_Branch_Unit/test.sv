`timescale 1 ps/1 ps
`define OK 12
`define INCORRECT 13

module stimulus_gen (
    input clk,
    output logic [8:0] Cur_PC,
    output logic [31:0] Imm,
    output logic JalrSel,
    output logic Branch,
    output logic [31:0] AluResult
);
    initial begin

        Cur_PC <= 0; Imm <= 0; JalrSel <= 0; Branch <= 0; AluResult <= 0;
        for (int i = 0; i < 800; i++) begin
            @(posedge clk);
            Cur_PC <= (i % 13 == 0) ? 9'h1FF : $urandom;
            case ($urandom % 5)
                0: Imm <= -($urandom % 4096);
                1: Imm <= $urandom % 4096;
                2: Imm <= (i % 2) ? 32'hFFFFFFFF : 32'h80000000;
                default: Imm <= $urandom;
            endcase
            {JalrSel, Branch} <= i[1:0];
            AluResult <= {$urandom, i[2]} ^ ((i % 3 == 0) ? 32'h0 : 32'hFFFF_FFFE);
        end
        @(posedge clk);
        #1 $finish;
    end

endmodule

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int errors_PC_Imm;
        int errortime_PC_Imm;
        int errors_PC_Four;
        int errortime_PC_Four;
        int errors_BrPC;
        int errortime_BrPC;
        int errors_PcSel;
        int errortime_PcSel;

        int clocks;
    } stats;

    stats stats1;

    reg clk=0;
    initial forever
        #5 clk = ~clk;

    logic [8:0] Cur_PC;
    logic [31:0] Imm;
    logic JalrSel;
    logic Branch;
    logic [31:0] AluResult;
    logic [31:0] PC_Imm_ref;
    logic [31:0] PC_Imm_dut;
    logic [31:0] PC_Four_ref;
    logic [31:0] PC_Four_dut;
    logic [31:0] BrPC_ref;
    logic [31:0] BrPC_dut;
    logic PcSel_ref;
    logic PcSel_dut;

    wire match_PC_Imm = (PC_Imm_ref === (PC_Imm_ref ^ PC_Imm_dut ^ PC_Imm_ref));
    wire match_PC_Four = (PC_Four_ref === (PC_Four_ref ^ PC_Four_dut ^ PC_Four_ref));
    wire match_BrPC = (BrPC_ref === (BrPC_ref ^ BrPC_dut ^ BrPC_ref));
    wire match_PcSel = (PcSel_ref === (PcSel_ref ^ PcSel_dut ^ PcSel_ref));
    wire tb_match = match_PC_Imm & match_PC_Four & match_BrPC & match_PcSel;
    wire tb_mismatch = ~tb_match;

    stimulus_gen stim1 (
        .clk(clk),
        .Cur_PC,
        .Imm,
        .JalrSel,
        .Branch,
        .AluResult );

    RefModule good1 (
        .Cur_PC,
        .Imm,
        .JalrSel,
        .Branch,
        .AluResult,
        .PC_Imm(PC_Imm_ref),
        .PC_Four(PC_Four_ref),
        .BrPC(BrPC_ref),
        .PcSel(PcSel_ref) );

    TopModule top_module1 (
        .Cur_PC,
        .Imm,
        .JalrSel,
        .Branch,
        .AluResult,
        .PC_Imm(PC_Imm_dut),
        .PC_Four(PC_Four_dut),
        .BrPC(BrPC_dut),
        .PcSel(PcSel_dut) );

    // Compare all outputs 1 ps before every rising and every falling edge of clk.
    reg sample_tick = 0;
    initial begin
        #4;
        forever begin
            sample_tick = ~sample_tick;
            #5;
        end
    end

    always @(sample_tick) begin
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (!match_PC_Imm) begin
            if (stats1.errors_PC_Imm == 0) stats1.errortime_PC_Imm = $time;
            stats1.errors_PC_Imm = stats1.errors_PC_Imm + 1'b1;
        end
        if (!match_PC_Four) begin
            if (stats1.errors_PC_Four == 0) stats1.errortime_PC_Four = $time;
            stats1.errors_PC_Four = stats1.errors_PC_Four + 1'b1;
        end
        if (!match_BrPC) begin
            if (stats1.errors_BrPC == 0) stats1.errortime_BrPC = $time;
            stats1.errors_BrPC = stats1.errors_BrPC + 1'b1;
        end
        if (!match_PcSel) begin
            if (stats1.errors_PcSel == 0) stats1.errortime_PcSel = $time;
            stats1.errors_PcSel = stats1.errors_PcSel + 1'b1;
        end
    end

    final begin
        if (stats1.errors_PC_Imm) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "PC_Imm", stats1.errors_PC_Imm, stats1.errortime_PC_Imm);
        else $display("Hint: Output '%s' has no mismatches.", "PC_Imm");
        if (stats1.errors_PC_Four) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "PC_Four", stats1.errors_PC_Four, stats1.errortime_PC_Four);
        else $display("Hint: Output '%s' has no mismatches.", "PC_Four");
        if (stats1.errors_BrPC) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "BrPC", stats1.errors_BrPC, stats1.errortime_BrPC);
        else $display("Hint: Output '%s' has no mismatches.", "BrPC");
        if (stats1.errors_PcSel) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "PcSel", stats1.errors_PcSel, stats1.errortime_PcSel);
        else $display("Hint: Output '%s' has no mismatches.", "PcSel");

        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    // add timeout
    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
