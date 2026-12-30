`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic [8:0]  Cur_PC,
    output logic [31:0] Imm,
    output logic        JalrSel,
    output logic        Branch,
    output logic [31:0] AluResult
);
    logic [31:0] imm_c [0:7];
    logic [31:0] alu_c [0:7];
    logic [8:0]  pc_c  [0:5];

    function automatic logic [31:0] tb_rand_imm();
        case ($urandom_range(0, 5))
            0:       return $urandom_range(0, 4095);                    // small positive
            1:       return -$urandom_range(1, 4096);                   // small negative (sign-extended)
            2:       return 32'hFFFFFFFF - $urandom_range(0, 600);      // wraps when added to the PC
            default: return $urandom;
        endcase
    endfunction

    initial begin
        imm_c[0] = 32'h00000000; imm_c[1] = 32'h00000004; imm_c[2] = 32'hFFFFFFFC; imm_c[3] = 32'hFFFFFFFF;
        imm_c[4] = 32'h7FFFFFFF; imm_c[5] = 32'h80000000; imm_c[6] = 32'hFFFFFE00; imm_c[7] = 32'h00000FFE;
        alu_c[0] = 32'h00000000; alu_c[1] = 32'h00000001; alu_c[2] = 32'hFFFFFFFE; alu_c[3] = 32'hFFFFFFFF;
        alu_c[4] = 32'h00000002; alu_c[5] = 32'h80000000; alu_c[6] = 32'h12345679; alu_c[7] = 32'h000001F0;
        pc_c[0] = 9'd0; pc_c[1] = 9'd4; pc_c[2] = 9'd255; pc_c[3] = 9'd256; pc_c[4] = 9'd508; pc_c[5] = 9'd511;

        Cur_PC <= 9'd0; Imm <= 32'd0; JalrSel <= 1'b0; Branch <= 1'b0; AluResult <= 32'd0;

        // Directed: all control combinations x corner AluResult (bit0 vs. other bits) x corner PC/Imm
        for (int c = 0; c < 4; c++)
            for (int a = 0; a < 8; a++)
                for (int p = 0; p < 6; p++)
                    for (int m = 0; m < 8; m++) begin
                        @(posedge clk);
                        {JalrSel, Branch} <= c[1:0];
                        AluResult <= alu_c[a];
                        Cur_PC <= pc_c[p];
                        Imm <= imm_c[m];
                    end

        // Exhaustive PC with random immediates
        for (int p = 0; p < 512; p++) begin
            @(posedge clk);
            Cur_PC <= p[8:0];
            Imm <= tb_rand_imm();
            {JalrSel, Branch} <= $urandom;
            AluResult <= $urandom;
        end

        // Random
        repeat (2000) begin
            @(posedge clk);
            Cur_PC <= $urandom;
            Imm <= tb_rand_imm();
            JalrSel <= ($urandom_range(0, 3) == 0);
            Branch <= $urandom;
            AluResult <= ($urandom_range(0, 3) == 0) ? {31'd0, 1'(($urandom))} : $urandom;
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

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic [8:0]  Cur_PC;
    logic [31:0] Imm, AluResult;
    logic        JalrSel, Branch;
    logic [31:0] PC_Imm_ref, PC_Four_ref, BrPC_ref, PC_Imm_dut, PC_Four_dut, BrPC_dut;
    logic        PcSel_ref, PcSel_dut;

    stimulus_gen stim1 (.clk, .Cur_PC, .Imm, .JalrSel, .Branch, .AluResult);

    RefModule good1 (
        .Cur_PC, .Imm, .JalrSel, .Branch, .AluResult,
        .PC_Imm(PC_Imm_ref), .PC_Four(PC_Four_ref), .BrPC(BrPC_ref), .PcSel(PcSel_ref));

    TopModule top_module1 (
        .Cur_PC, .Imm, .JalrSel, .Branch, .AluResult,
        .PC_Imm(PC_Imm_dut), .PC_Four(PC_Four_dut), .BrPC(BrPC_dut), .PcSel(PcSel_dut));

    // X/Z in the reference output means "don't care"; X/Z in the DUT output
    // where the reference is known is a mismatch.
    wire tb_match = ( { PC_Imm_ref, PC_Four_ref, BrPC_ref, PcSel_ref } ===
                      ( { PC_Imm_ref, PC_Four_ref, BrPC_ref, PcSel_ref } ^
                        { PC_Imm_dut, PC_Four_dut, BrPC_dut, PcSel_dut } ^
                        { PC_Imm_ref, PC_Four_ref, BrPC_ref, PcSel_ref } ) );

    // Sample 1 time unit before every clock edge (all signals settled).
    always begin
        #4;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (PC_Imm_ref !== (PC_Imm_ref ^ PC_Imm_dut ^ PC_Imm_ref)) begin
            if (stats1.errors_PC_Imm == 0) stats1.errortime_PC_Imm = $time;
            stats1.errors_PC_Imm++;
        end
        if (PC_Four_ref !== (PC_Four_ref ^ PC_Four_dut ^ PC_Four_ref)) begin
            if (stats1.errors_PC_Four == 0) stats1.errortime_PC_Four = $time;
            stats1.errors_PC_Four++;
        end
        if (BrPC_ref !== (BrPC_ref ^ BrPC_dut ^ BrPC_ref)) begin
            if (stats1.errors_BrPC == 0) stats1.errortime_BrPC = $time;
            stats1.errors_BrPC++;
        end
        if (PcSel_ref !== (PcSel_ref ^ PcSel_dut ^ PcSel_ref)) begin
            if (stats1.errors_PcSel == 0) stats1.errortime_PcSel = $time;
            stats1.errors_PcSel++;
        end
        #1;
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

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
