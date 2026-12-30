`timescale 1 ps/1 ps

module tb();

    int errors = 0;
    int errortime = 0;
    int clocks = 0;
    int errors_PC_Imm = 0;
    int errortime_PC_Imm = 0;
    int errors_PC_Four = 0;
    int errortime_PC_Four = 0;
    int errors_BrPC = 0;
    int errortime_BrPC = 0;
    int errors_PcSel = 0;
    int errortime_PcSel = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;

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

    RefModule good1 (
        .Cur_PC(Cur_PC),
        .Imm(Imm),
        .JalrSel(JalrSel),
        .Branch(Branch),
        .AluResult(AluResult),
        .PC_Imm(PC_Imm_ref),
        .PC_Four(PC_Four_ref),
        .BrPC(BrPC_ref),
        .PcSel(PcSel_ref) );

    TopModule top_module1 (
        .Cur_PC(Cur_PC),
        .Imm(Imm),
        .JalrSel(JalrSel),
        .Branch(Branch),
        .AluResult(AluResult),
        .PC_Imm(PC_Imm_dut),
        .PC_Four(PC_Four_dut),
        .BrPC(BrPC_dut),
        .PcSel(PcSel_dut) );

    wire tb_match = (PC_Imm_ref === (PC_Imm_ref ^ PC_Imm_dut ^ PC_Imm_ref)) && (PC_Four_ref === (PC_Four_ref ^ PC_Four_dut ^ PC_Four_ref)) && (BrPC_ref === (BrPC_ref ^ BrPC_dut ^ BrPC_ref)) && (PcSel_ref === (PcSel_ref ^ PcSel_dut ^ PcSel_ref));

    always @(posedge clk, negedge clk) begin
        clocks++;
        if (!tb_match) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (!(PC_Imm_ref === (PC_Imm_ref ^ PC_Imm_dut ^ PC_Imm_ref))) begin
            if (errors_PC_Imm == 0) errortime_PC_Imm = $time;
            errors_PC_Imm++;
        end
        if (!(PC_Four_ref === (PC_Four_ref ^ PC_Four_dut ^ PC_Four_ref))) begin
            if (errors_PC_Four == 0) errortime_PC_Four = $time;
            errors_PC_Four++;
        end
        if (!(BrPC_ref === (BrPC_ref ^ BrPC_dut ^ BrPC_ref))) begin
            if (errors_BrPC == 0) errortime_BrPC = $time;
            errors_BrPC++;
        end
        if (!(PcSel_ref === (PcSel_ref ^ PcSel_dut ^ PcSel_ref))) begin
            if (errors_PcSel == 0) errortime_PcSel = $time;
            errors_PcSel++;
        end
    end

    initial begin
        Cur_PC <= 9'd0; Imm <= 32'd0; JalrSel <= 1'b0; Branch <= 1'b0; AluResult <= 32'd0;
        // all JalrSel/Branch/AluResult[0] combinations with fixed data
        for (int i = 0; i < 8; i++) @(posedge clk) begin
            JalrSel <= i[2]; Branch <= i[1]; AluResult <= {31'h2468ace0 >> 1, i[0]};
            Cur_PC <= 9'h1fc; Imm <= 32'hfffffff8;
        end
        repeat (2000) @(posedge clk) begin
            Cur_PC <= 9'($urandom);
            case ($urandom % 4)
                0: Imm <= 32'($signed(8'($urandom)));
                1: Imm <= 32'hfffffe00 | 32'($urandom % 512);
                default: Imm <= $urandom;
            endcase
            JalrSel <= ($urandom % 3 == 0);
            Branch <= $urandom % 2;
            AluResult <= $urandom;
        end
        @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_PC_Imm) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "PC_Imm", errors_PC_Imm, errortime_PC_Imm);
        else $display("Hint: Output '%s' has no mismatches.", "PC_Imm");
        if (errors_PC_Four) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "PC_Four", errors_PC_Four, errortime_PC_Four);
        else $display("Hint: Output '%s' has no mismatches.", "PC_Four");
        if (errors_BrPC) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "BrPC", errors_BrPC, errortime_BrPC);
        else $display("Hint: Output '%s' has no mismatches.", "BrPC");
        if (errors_PcSel) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "PcSel", errors_PcSel, errortime_PcSel);
        else $display("Hint: Output '%s' has no mismatches.", "PcSel");

        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
