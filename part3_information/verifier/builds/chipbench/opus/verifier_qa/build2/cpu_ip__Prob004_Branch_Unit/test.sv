`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg clk = 1'b0;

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

    int clocks = 0;
    int errors = 0;
    int errors_PC_Imm = 0;
    int errortime_PC_Imm = 0;
    int errors_PC_Four = 0;
    int errortime_PC_Four = 0;
    int errors_BrPC = 0;
    int errortime_BrPC = 0;
    int errors_PcSel = 0;
    int errortime_PcSel = 0;

    task automatic do_sample();
        bit mm;
        mm = 0;
        if (PC_Imm_ref !== (PC_Imm_ref ^ PC_Imm_dut ^ PC_Imm_ref)) begin
            if (errors_PC_Imm == 0) errortime_PC_Imm = $time;
            errors_PC_Imm++;
            mm = 1;
        end
        if (PC_Four_ref !== (PC_Four_ref ^ PC_Four_dut ^ PC_Four_ref)) begin
            if (errors_PC_Four == 0) errortime_PC_Four = $time;
            errors_PC_Four++;
            mm = 1;
        end
        if (BrPC_ref !== (BrPC_ref ^ BrPC_dut ^ BrPC_ref)) begin
            if (errors_BrPC == 0) errortime_BrPC = $time;
            errors_BrPC++;
            mm = 1;
        end
        if (PcSel_ref !== (PcSel_ref ^ PcSel_dut ^ PcSel_ref)) begin
            if (errors_PcSel == 0) errortime_PcSel = $time;
            errors_PcSel++;
            mm = 1;
        end
        clocks++;
        if (mm) errors++;
    endtask

    // Clock generation; all outputs are sampled 1 ps before every edge (both edges)
    // of the sampling clock(s), so the sample sees the settled pre-edge values.
    initial begin forever begin #4; do_sample(); #1 clk = ~clk; end end

    initial begin
        Cur_PC = 0; Imm = 0; JalrSel = 0; Branch = 0; AluResult = 0;
        for (int k = 0; k < 8; k++) repeat (20) @(posedge clk) begin
            {JalrSel, Branch} <= k[2:1];
            AluResult <= {$urandom_range(0, 1) ? 31'h0 : 31'($urandom), k[0]};
            Cur_PC <= $urandom;
            Imm <= $urandom_range(0, 1) ? $urandom : (32'h0 - $urandom_range(0, 600));
        end
        repeat (1000) @(posedge clk) begin
            {JalrSel, Branch} <= $urandom;
            AluResult <= $urandom;
            Cur_PC <= ($urandom_range(0, 9) == 0) ? 9'h1FF : 9'($urandom);
            case ($urandom_range(0, 3))
                0: Imm <= 32'h0 - $urandom_range(0, 1024);
                1: Imm <= $urandom_range(0, 1024);
                2: Imm <= 32'hFFFFFFFF - $urandom_range(0, 3);
                default: Imm <= $urandom;
            endcase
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

    // timeout guard (only reached if the stimulus never finishes)
    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
