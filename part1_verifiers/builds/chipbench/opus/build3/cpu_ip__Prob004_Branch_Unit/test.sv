`timescale 1 ps/1 ps

module tb();

    reg clk = 1'b0;
    initial forever #5 clk = ~clk;   // posedges at 5,15,25,... negedges at 10,20,...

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

    // ---- statistics ----
    int errors = 0, errortime = 0, samples = 0, shown = 0;
    int errors_PC_Imm = 0, errortime_PC_Imm = 0;
    int errors_PC_Four = 0, errortime_PC_Four = 0;
    int errors_BrPC = 0, errortime_BrPC = 0;
    int errors_PcSel = 0, errortime_PcSel = 0;
    int aux_errors = 0, aux_errortime = 0;
    bit check_en = 1'b0;   // stimulus enables comparison once the run has started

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

    task automatic do_check();
        bit bad;
        if (check_en) begin
            bad = 1'b0;
            samples++;
            if ((1'b1) && !((PC_Imm_ref ^ PC_Imm_dut ^ PC_Imm_ref) === PC_Imm_ref)) begin
                if (errors_PC_Imm == 0) errortime_PC_Imm = $time;
                errors_PC_Imm++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output PC_Imm: expected %h, got %h", $time, PC_Imm_ref, PC_Imm_dut);
            end

            if ((1'b1) && !((PC_Four_ref ^ PC_Four_dut ^ PC_Four_ref) === PC_Four_ref)) begin
                if (errors_PC_Four == 0) errortime_PC_Four = $time;
                errors_PC_Four++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output PC_Four: expected %h, got %h", $time, PC_Four_ref, PC_Four_dut);
            end

            if ((1'b1) && !((BrPC_ref ^ BrPC_dut ^ BrPC_ref) === BrPC_ref)) begin
                if (errors_BrPC == 0) errortime_BrPC = $time;
                errors_BrPC++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output BrPC: expected %h, got %h", $time, BrPC_ref, BrPC_dut);
            end

            if ((1'b1) && !((PcSel_ref ^ PcSel_dut ^ PcSel_ref) === PcSel_ref)) begin
                if (errors_PcSel == 0) errortime_PcSel = $time;
                errors_PcSel++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output PcSel: expected %h, got %h", $time, PcSel_ref, PcSel_dut);
            end

            if (bad) begin
                if (errors == 0) errortime = $time;
                errors++;
                shown++;
            end
        end
    endtask

    // protocol / transaction level failures detected by the stimulus process
    task automatic aux_fail(input string msg);
        if (aux_errors == 0) aux_errortime = $time;
        aux_errors++;
        errors++;
        samples++;
        if (shown < 12) $display("Mismatch at time %0t: %s", $time, msg);
        shown++;
    endtask

    initial begin
        #4;
        forever begin
            do_check();
            #5;
        end
    end

    // ---- stimulus ----
    initial begin
        Cur_PC = 0; Imm = 0; JalrSel = 0; Branch = 0; AluResult = 0;
        @(negedge clk); check_en = 1'b1;
        // all control combinations with structured data
        for (int k = 0; k < 64; k++) begin
            {JalrSel, Branch} = k[1:0];
            AluResult = {$urandom} & ~32'h1 | k[2];
            Cur_PC = (k[3]) ? 9'h1ff : $urandom;
            Imm = k[4] ? -($urandom_range(1, 600)) : (k[5] ? 32'hffff_ffff : $urandom_range(0, 600));
            @(negedge clk);
        end
        repeat (3000) begin
            Cur_PC = $urandom;
            Imm = ($urandom_range(0, 1)) ? $urandom : $signed($urandom_range(0, 4095)) - 2048;
            JalrSel = $urandom;
            Branch = $urandom;
            AluResult = $urandom;
            @(negedge clk);
        end
        $finish;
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
        if (aux_errors) $display("Hint: %0d protocol/transaction check failures. First at time %0d.", aux_errors, aux_errortime);
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #2000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
