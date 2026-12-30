`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg  [6:0] Opcode;
    wire ALUSrc_ref;
    wire ALUSrc_dut;
    wire MemtoReg_ref;
    wire MemtoReg_dut;
    wire RegWrite_ref;
    wire RegWrite_dut;
    wire MemRead_ref;
    wire MemRead_dut;
    wire MemWrite_ref;
    wire MemWrite_dut;
    wire [1:0] ALUOp_ref;
    wire [1:0] ALUOp_dut;
    wire Branch_ref;
    wire Branch_dut;
    wire JalrSel_ref;
    wire JalrSel_dut;
    wire [1:0] RWSel_ref;
    wire [1:0] RWSel_dut;

    integer errors = 0;      // number of mismatching samples
    integer samples = 0;     // number of samples compared
    integer err_ALUSrc = 0, errt_ALUSrc = 0;
    reg en_ALUSrc = 1'b1;     // per-output compare enable
    integer err_MemtoReg = 0, errt_MemtoReg = 0;
    reg en_MemtoReg = 1'b1;     // per-output compare enable
    integer err_RegWrite = 0, errt_RegWrite = 0;
    reg en_RegWrite = 1'b1;     // per-output compare enable
    integer err_MemRead = 0, errt_MemRead = 0;
    reg en_MemRead = 1'b1;     // per-output compare enable
    integer err_MemWrite = 0, errt_MemWrite = 0;
    reg en_MemWrite = 1'b1;     // per-output compare enable
    integer err_ALUOp = 0, errt_ALUOp = 0;
    reg en_ALUOp = 1'b1;     // per-output compare enable
    integer err_Branch = 0, errt_Branch = 0;
    reg en_Branch = 1'b1;     // per-output compare enable
    integer err_JalrSel = 0, errt_JalrSel = 0;
    reg en_JalrSel = 1'b1;     // per-output compare enable
    integer err_RWSel = 0, errt_RWSel = 0;
    reg en_RWSel = 1'b1;     // per-output compare enable
    reg chk = 1'b1;          // global compare enable

    RefModule good1 (.Opcode(Opcode), .ALUSrc(ALUSrc_ref), .MemtoReg(MemtoReg_ref), .RegWrite(RegWrite_ref), .MemRead(MemRead_ref), .MemWrite(MemWrite_ref), .ALUOp(ALUOp_ref), .Branch(Branch_ref), .JalrSel(JalrSel_ref), .RWSel(RWSel_ref));
    TopModule top_module1 (.Opcode(Opcode), .ALUSrc(ALUSrc_dut), .MemtoReg(MemtoReg_dut), .RegWrite(RegWrite_dut), .MemRead(MemRead_dut), .MemWrite(MemWrite_dut), .ALUOp(ALUOp_dut), .Branch(Branch_dut), .JalrSel(JalrSel_dut), .RWSel(RWSel_dut));

    task check;
        reg bad;
        begin
            bad = 1'b0;
            if (chk) begin
                if (en_ALUSrc && (ALUSrc_ref !== (ALUSrc_ref ^ ALUSrc_dut ^ ALUSrc_ref))) begin
                    if (err_ALUSrc == 0) errt_ALUSrc = $time;
                    err_ALUSrc = err_ALUSrc + 1; bad = 1'b1;
                end
                if (en_MemtoReg && (MemtoReg_ref !== (MemtoReg_ref ^ MemtoReg_dut ^ MemtoReg_ref))) begin
                    if (err_MemtoReg == 0) errt_MemtoReg = $time;
                    err_MemtoReg = err_MemtoReg + 1; bad = 1'b1;
                end
                if (en_RegWrite && (RegWrite_ref !== (RegWrite_ref ^ RegWrite_dut ^ RegWrite_ref))) begin
                    if (err_RegWrite == 0) errt_RegWrite = $time;
                    err_RegWrite = err_RegWrite + 1; bad = 1'b1;
                end
                if (en_MemRead && (MemRead_ref !== (MemRead_ref ^ MemRead_dut ^ MemRead_ref))) begin
                    if (err_MemRead == 0) errt_MemRead = $time;
                    err_MemRead = err_MemRead + 1; bad = 1'b1;
                end
                if (en_MemWrite && (MemWrite_ref !== (MemWrite_ref ^ MemWrite_dut ^ MemWrite_ref))) begin
                    if (err_MemWrite == 0) errt_MemWrite = $time;
                    err_MemWrite = err_MemWrite + 1; bad = 1'b1;
                end
                if (en_ALUOp && (ALUOp_ref !== (ALUOp_ref ^ ALUOp_dut ^ ALUOp_ref))) begin
                    if (err_ALUOp == 0) errt_ALUOp = $time;
                    err_ALUOp = err_ALUOp + 1; bad = 1'b1;
                end
                if (en_Branch && (Branch_ref !== (Branch_ref ^ Branch_dut ^ Branch_ref))) begin
                    if (err_Branch == 0) errt_Branch = $time;
                    err_Branch = err_Branch + 1; bad = 1'b1;
                end
                if (en_JalrSel && (JalrSel_ref !== (JalrSel_ref ^ JalrSel_dut ^ JalrSel_ref))) begin
                    if (err_JalrSel == 0) errt_JalrSel = $time;
                    err_JalrSel = err_JalrSel + 1; bad = 1'b1;
                end
                if (en_RWSel && (RWSel_ref !== (RWSel_ref ^ RWSel_dut ^ RWSel_ref))) begin
                    if (err_RWSel == 0) errt_RWSel = $time;
                    err_RWSel = err_RWSel + 1; bad = 1'b1;
                end
                samples = samples + 1;
                if (bad) errors = errors + 1;
            end
        end
    endtask


    // Valid opcodes: every output is checked.  Any other opcode: only ALUSrc is specified (0).
    reg [6:0] valid_ops [0:8];
    integer i, k;
    task set_masks;
        reg v;
        begin
            v = 1'b0;
            for (k = 0; k < 9; k = k + 1) if (Opcode == valid_ops[k]) v = 1'b1;
            en_MemtoReg = v; en_RegWrite = v; en_MemRead = v; en_MemWrite = v;
            en_ALUOp = v; en_Branch = v; en_JalrSel = v; en_RWSel = v;
        end
    endtask
    initial begin
        valid_ops[0] = 7'b0110011; valid_ops[1] = 7'b0010011; valid_ops[2] = 7'b0000011;
        valid_ops[3] = 7'b0100011; valid_ops[4] = 7'b1100011; valid_ops[5] = 7'b1101111;
        valid_ops[6] = 7'b1100111; valid_ops[7] = 7'b0110111; valid_ops[8] = 7'b0010111;
        // every opcode once, in order
        for (i = 0; i < 128; i = i + 1) begin
            Opcode = i; set_masks(); #5 check(); #5;
        end
        // random order, mostly valid opcodes (catches state/latch dependence)
        for (i = 0; i < 800; i = i + 1) begin
            if (($random & 3) != 0) Opcode = valid_ops[{$random} % 9];
            else Opcode = $random;
            set_masks(); #5 check(); #5;
        end
        $finish;
    end


    final begin
        if (err_ALUSrc) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ALUSrc", err_ALUSrc, errt_ALUSrc);
        else $display("Hint: Output '%s' has no mismatches.", "ALUSrc");
        if (err_MemtoReg) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "MemtoReg", err_MemtoReg, errt_MemtoReg);
        else $display("Hint: Output '%s' has no mismatches.", "MemtoReg");
        if (err_RegWrite) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "RegWrite", err_RegWrite, errt_RegWrite);
        else $display("Hint: Output '%s' has no mismatches.", "RegWrite");
        if (err_MemRead) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "MemRead", err_MemRead, errt_MemRead);
        else $display("Hint: Output '%s' has no mismatches.", "MemRead");
        if (err_MemWrite) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "MemWrite", err_MemWrite, errt_MemWrite);
        else $display("Hint: Output '%s' has no mismatches.", "MemWrite");
        if (err_ALUOp) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ALUOp", err_ALUOp, errt_ALUOp);
        else $display("Hint: Output '%s' has no mismatches.", "ALUOp");
        if (err_Branch) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "Branch", err_Branch, errt_Branch);
        else $display("Hint: Output '%s' has no mismatches.", "Branch");
        if (err_JalrSel) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "JalrSel", err_JalrSel, errt_JalrSel);
        else $display("Hint: Output '%s' has no mismatches.", "JalrSel");
        if (err_RWSel) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "RWSel", err_RWSel, errt_RWSel);
        else $display("Hint: Output '%s' has no mismatches.", "RWSel");
        $display("Hint: Total mismatched samples is %0d out of %0d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end

endmodule
