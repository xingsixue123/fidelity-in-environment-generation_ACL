`timescale 1 ps/1 ps

module tb();

    reg clk = 1'b0;
    initial forever #5 clk = ~clk;   // posedges at 5,15,25,... negedges at 10,20,...

    logic [6:0] Opcode;
    logic ALUSrc_ref;
    logic ALUSrc_dut;
    logic MemtoReg_ref;
    logic MemtoReg_dut;
    logic RegWrite_ref;
    logic RegWrite_dut;
    logic MemRead_ref;
    logic MemRead_dut;
    logic MemWrite_ref;
    logic MemWrite_dut;
    logic [1:0] ALUOp_ref;
    logic [1:0] ALUOp_dut;
    logic Branch_ref;
    logic Branch_dut;
    logic JalrSel_ref;
    logic JalrSel_dut;
    logic [1:0] RWSel_ref;
    logic [1:0] RWSel_dut;

    // ---- statistics ----
    int errors = 0, errortime = 0, samples = 0, shown = 0;
    int errors_ALUSrc = 0, errortime_ALUSrc = 0;
    int errors_MemtoReg = 0, errortime_MemtoReg = 0;
    int errors_RegWrite = 0, errortime_RegWrite = 0;
    int errors_MemRead = 0, errortime_MemRead = 0;
    int errors_MemWrite = 0, errortime_MemWrite = 0;
    int errors_ALUOp = 0, errortime_ALUOp = 0;
    int errors_Branch = 0, errortime_Branch = 0;
    int errors_JalrSel = 0, errortime_JalrSel = 0;
    int errors_RWSel = 0, errortime_RWSel = 0;
    int aux_errors = 0, aux_errortime = 0;
    bit check_en = 1'b0;   // stimulus enables comparison once the run has started

    logic [6:0] ops [0:8];
    initial begin
        ops[0] = 7'b0110011; ops[1] = 7'b0000011; ops[2] = 7'b0100011; ops[3] = 7'b0010011;
        ops[4] = 7'b1100011; ops[5] = 7'b1101111; ops[6] = 7'b1100111; ops[7] = 7'b0110111;
        ops[8] = 7'b0010111;
    end

    RefModule good1 (
        .Opcode(Opcode),
        .ALUSrc(ALUSrc_ref),
        .MemtoReg(MemtoReg_ref),
        .RegWrite(RegWrite_ref),
        .MemRead(MemRead_ref),
        .MemWrite(MemWrite_ref),
        .ALUOp(ALUOp_ref),
        .Branch(Branch_ref),
        .JalrSel(JalrSel_ref),
        .RWSel(RWSel_ref) );

    TopModule top_module1 (
        .Opcode(Opcode),
        .ALUSrc(ALUSrc_dut),
        .MemtoReg(MemtoReg_dut),
        .RegWrite(RegWrite_dut),
        .MemRead(MemRead_dut),
        .MemWrite(MemWrite_dut),
        .ALUOp(ALUOp_dut),
        .Branch(Branch_dut),
        .JalrSel(JalrSel_dut),
        .RWSel(RWSel_dut) );

    task automatic do_check();
        bit bad;
        if (check_en) begin
            bad = 1'b0;
            samples++;
            if ((1'b1) && !((ALUSrc_ref ^ ALUSrc_dut ^ ALUSrc_ref) === ALUSrc_ref)) begin
                if (errors_ALUSrc == 0) errortime_ALUSrc = $time;
                errors_ALUSrc++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output ALUSrc: expected %h, got %h", $time, ALUSrc_ref, ALUSrc_dut);
            end

            if ((1'b1) && !((MemtoReg_ref ^ MemtoReg_dut ^ MemtoReg_ref) === MemtoReg_ref)) begin
                if (errors_MemtoReg == 0) errortime_MemtoReg = $time;
                errors_MemtoReg++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output MemtoReg: expected %h, got %h", $time, MemtoReg_ref, MemtoReg_dut);
            end

            if ((1'b1) && !((RegWrite_ref ^ RegWrite_dut ^ RegWrite_ref) === RegWrite_ref)) begin
                if (errors_RegWrite == 0) errortime_RegWrite = $time;
                errors_RegWrite++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output RegWrite: expected %h, got %h", $time, RegWrite_ref, RegWrite_dut);
            end

            if ((1'b1) && !((MemRead_ref ^ MemRead_dut ^ MemRead_ref) === MemRead_ref)) begin
                if (errors_MemRead == 0) errortime_MemRead = $time;
                errors_MemRead++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output MemRead: expected %h, got %h", $time, MemRead_ref, MemRead_dut);
            end

            if ((1'b1) && !((MemWrite_ref ^ MemWrite_dut ^ MemWrite_ref) === MemWrite_ref)) begin
                if (errors_MemWrite == 0) errortime_MemWrite = $time;
                errors_MemWrite++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output MemWrite: expected %h, got %h", $time, MemWrite_ref, MemWrite_dut);
            end

            if ((1'b1) && !((ALUOp_ref ^ ALUOp_dut ^ ALUOp_ref) === ALUOp_ref)) begin
                if (errors_ALUOp == 0) errortime_ALUOp = $time;
                errors_ALUOp++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output ALUOp: expected %h, got %h", $time, ALUOp_ref, ALUOp_dut);
            end

            if ((1'b1) && !((Branch_ref ^ Branch_dut ^ Branch_ref) === Branch_ref)) begin
                if (errors_Branch == 0) errortime_Branch = $time;
                errors_Branch++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output Branch: expected %h, got %h", $time, Branch_ref, Branch_dut);
            end

            if ((1'b1) && !((JalrSel_ref ^ JalrSel_dut ^ JalrSel_ref) === JalrSel_ref)) begin
                if (errors_JalrSel == 0) errortime_JalrSel = $time;
                errors_JalrSel++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output JalrSel: expected %h, got %h", $time, JalrSel_ref, JalrSel_dut);
            end

            if ((1'b1) && !((RWSel_ref ^ RWSel_dut ^ RWSel_ref) === RWSel_ref)) begin
                if (errors_RWSel == 0) errortime_RWSel = $time;
                errors_RWSel++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output RWSel: expected %h, got %h", $time, RWSel_ref, RWSel_dut);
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
        Opcode = 7'b0;
        @(negedge clk); check_en = 1'b1;
        // the nine RISC-V opcodes, several times
        repeat (4) begin
            for (int i = 0; i < 9; i++) begin Opcode = ops[i]; @(negedge clk); end
        end
        // every opcode value
        for (int i = 0; i < 128; i++) begin Opcode = i[6:0]; @(negedge clk); end
        // random mix (mostly valid opcodes)
        repeat (600) begin
            if ($urandom_range(0, 3) != 0) Opcode = ops[$urandom_range(0, 8)];
            else Opcode = $urandom;
            @(negedge clk);
        end
        $finish;
    end

    final begin
        if (errors_ALUSrc) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ALUSrc", errors_ALUSrc, errortime_ALUSrc);
        else $display("Hint: Output '%s' has no mismatches.", "ALUSrc");
        if (errors_MemtoReg) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "MemtoReg", errors_MemtoReg, errortime_MemtoReg);
        else $display("Hint: Output '%s' has no mismatches.", "MemtoReg");
        if (errors_RegWrite) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "RegWrite", errors_RegWrite, errortime_RegWrite);
        else $display("Hint: Output '%s' has no mismatches.", "RegWrite");
        if (errors_MemRead) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "MemRead", errors_MemRead, errortime_MemRead);
        else $display("Hint: Output '%s' has no mismatches.", "MemRead");
        if (errors_MemWrite) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "MemWrite", errors_MemWrite, errortime_MemWrite);
        else $display("Hint: Output '%s' has no mismatches.", "MemWrite");
        if (errors_ALUOp) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ALUOp", errors_ALUOp, errortime_ALUOp);
        else $display("Hint: Output '%s' has no mismatches.", "ALUOp");
        if (errors_Branch) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "Branch", errors_Branch, errortime_Branch);
        else $display("Hint: Output '%s' has no mismatches.", "Branch");
        if (errors_JalrSel) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "JalrSel", errors_JalrSel, errortime_JalrSel);
        else $display("Hint: Output '%s' has no mismatches.", "JalrSel");
        if (errors_RWSel) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "RWSel", errors_RWSel, errortime_RWSel);
        else $display("Hint: Output '%s' has no mismatches.", "RWSel");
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
