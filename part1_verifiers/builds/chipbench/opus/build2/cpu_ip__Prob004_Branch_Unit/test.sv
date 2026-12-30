`timescale 1 ps/1 ps

module tb();

    // ---------------- statistics ----------------
    int tb_errors = 0;      // samples with at least one mismatching output
    int tb_samples = 0;     // number of comparison points
    int tb_errortime = 0;
    int tb_refx = 0;        // checked output samples where the reference is (partly) X: don't care bits
    bit tb_chk = 0;         // global compare enable
    int tb_err_PC_Imm = 0; int tb_errtime_PC_Imm = 0; bit tb_en_PC_Imm = 1;
    int tb_err_PC_Four = 0; int tb_errtime_PC_Four = 0; bit tb_en_PC_Four = 1;
    int tb_err_BrPC = 0; int tb_errtime_BrPC = 0; bit tb_en_BrPC = 1;
    int tb_err_PcSel = 0; int tb_errtime_PcSel = 0; bit tb_en_PcSel = 1;

    // ---------------- clocks ----------------
    logic clk = 1'b0;
    initial forever #5 clk = ~clk;

    // ---------------- DUT inputs / outputs ----------------
    logic [8:0] Cur_PC;
    logic [31:0] Imm;
    logic JalrSel;
    logic Branch;
    logic [31:0] AluResult;
    wire  [31:0] PC_Imm_ref;
    wire  [31:0] PC_Imm_dut;
    wire  [31:0] PC_Four_ref;
    wire  [31:0] PC_Four_dut;
    wire  [31:0] BrPC_ref;
    wire  [31:0] BrPC_dut;
    wire  PcSel_ref;
    wire  PcSel_dut;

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

    // ---------------- comparison ----------------
    task automatic tb_check();
        bit tb_any;
        tb_any = 1'b0;
        if (tb_en_PC_Imm && $isunknown(PC_Imm_ref)) tb_refx++;
        if (tb_en_PC_Imm && (PC_Imm_ref !== (PC_Imm_ref ^ PC_Imm_dut ^ PC_Imm_ref))) begin
            if (tb_err_PC_Imm == 0) tb_errtime_PC_Imm = $time;
            tb_err_PC_Imm++;
            tb_any = 1'b1;
        end
        if (tb_en_PC_Four && $isunknown(PC_Four_ref)) tb_refx++;
        if (tb_en_PC_Four && (PC_Four_ref !== (PC_Four_ref ^ PC_Four_dut ^ PC_Four_ref))) begin
            if (tb_err_PC_Four == 0) tb_errtime_PC_Four = $time;
            tb_err_PC_Four++;
            tb_any = 1'b1;
        end
        if (tb_en_BrPC && $isunknown(BrPC_ref)) tb_refx++;
        if (tb_en_BrPC && (BrPC_ref !== (BrPC_ref ^ BrPC_dut ^ BrPC_ref))) begin
            if (tb_err_BrPC == 0) tb_errtime_BrPC = $time;
            tb_err_BrPC++;
            tb_any = 1'b1;
        end
        if (tb_en_PcSel && $isunknown(PcSel_ref)) tb_refx++;
        if (tb_en_PcSel && (PcSel_ref !== (PcSel_ref ^ PcSel_dut ^ PcSel_ref))) begin
            if (tb_err_PcSel == 0) tb_errtime_PcSel = $time;
            tb_err_PcSel++;
            tb_any = 1'b1;
        end
        tb_samples++;
        if (tb_any) begin
            if (tb_errors == 0) tb_errortime = $time;
            tb_errors++;
        end
    endtask

    always @(negedge clk) if (tb_chk) tb_check();

    // ---------------- stimulus ----------------
    initial begin : tb_stimulus
        Cur_PC = 0; Imm = 0; JalrSel = 0; Branch = 0; AluResult = 0;
        tb_chk = 1;
        // all control combinations with corner PCs / immediates
        for (int c = 0; c < 8; c++)
            for (int k = 0; k < 12; k++) begin
                @(posedge clk);
                {JalrSel, Branch} <= c[2:1];
                AluResult <= {$urandom} & ~32'h1 | c[0];
                case (k % 4)
                    0: Cur_PC <= 9'h000; 1: Cur_PC <= 9'h1FF; 2: Cur_PC <= 9'h1FC; default: Cur_PC <= $urandom;
                endcase
                case (k / 4)
                    0: Imm <= 32'hFFFF_FFFC;              // negative immediate
                    1: Imm <= 32'h8000_0000;
                    default: Imm <= $urandom;
                endcase
            end
        repeat (3000) begin
            @(posedge clk);
            Cur_PC <= $urandom; JalrSel <= $urandom; Branch <= $urandom; AluResult <= $urandom;
            case ($urandom_range(0,3))
                0: Imm <= $urandom;
                1: Imm <= -$urandom_range(1,2048);       // small negative offsets
                2: Imm <= $urandom_range(0,4096);
                default: Imm <= 32'hFFFF_F000 | $urandom;
            endcase
        end
        @(posedge clk);
        @(posedge clk);
        $finish;
    end

    final begin
        if (tb_err_PC_Imm) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "PC_Imm", tb_err_PC_Imm, tb_errtime_PC_Imm);
        else $display("Hint: Output '%s' has no mismatches.", "PC_Imm");
        if (tb_err_PC_Four) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "PC_Four", tb_err_PC_Four, tb_errtime_PC_Four);
        else $display("Hint: Output '%s' has no mismatches.", "PC_Four");
        if (tb_err_BrPC) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "BrPC", tb_err_BrPC, tb_errtime_BrPC);
        else $display("Hint: Output '%s' has no mismatches.", "BrPC");
        if (tb_err_PcSel) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "PcSel", tb_err_PcSel, tb_errtime_PcSel);
        else $display("Hint: Output '%s' has no mismatches.", "PcSel");
        $display("Hint: Total mismatched samples is %1d out of %1d samples (first at time %0d)\n", tb_errors, tb_samples, tb_errortime);
        if (tb_refx) $display("Hint: %0d checked output samples had reference bits that the specification leaves open (X = don't care).", tb_refx);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", tb_errors, tb_samples);
    end

    // watchdog
    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
