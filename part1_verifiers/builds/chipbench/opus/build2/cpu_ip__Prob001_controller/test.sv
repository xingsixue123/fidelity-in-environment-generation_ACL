`timescale 1 ps/1 ps

module tb();

    // ---------------- statistics ----------------
    int tb_errors = 0;      // samples with at least one mismatching output
    int tb_samples = 0;     // number of comparison points
    int tb_errortime = 0;
    int tb_refx = 0;        // checked output samples where the reference is (partly) X: don't care bits
    bit tb_chk = 0;         // global compare enable
    int tb_err_ALUSrc = 0; int tb_errtime_ALUSrc = 0; bit tb_en_ALUSrc = 1;
    int tb_err_MemtoReg = 0; int tb_errtime_MemtoReg = 0; bit tb_en_MemtoReg = 1;
    int tb_err_RegWrite = 0; int tb_errtime_RegWrite = 0; bit tb_en_RegWrite = 1;
    int tb_err_MemRead = 0; int tb_errtime_MemRead = 0; bit tb_en_MemRead = 1;
    int tb_err_MemWrite = 0; int tb_errtime_MemWrite = 0; bit tb_en_MemWrite = 1;
    int tb_err_ALUOp = 0; int tb_errtime_ALUOp = 0; bit tb_en_ALUOp = 1;
    int tb_err_Branch = 0; int tb_errtime_Branch = 0; bit tb_en_Branch = 1;
    int tb_err_JalrSel = 0; int tb_errtime_JalrSel = 0; bit tb_en_JalrSel = 1;
    int tb_err_RWSel = 0; int tb_errtime_RWSel = 0; bit tb_en_RWSel = 1;

    // ---------------- clocks ----------------
    logic clk = 1'b0;
    initial forever #5 clk = ~clk;

    // ---------------- DUT inputs / outputs ----------------
    logic [6:0] Opcode;
    wire  ALUSrc_ref;
    wire  ALUSrc_dut;
    wire  MemtoReg_ref;
    wire  MemtoReg_dut;
    wire  RegWrite_ref;
    wire  RegWrite_dut;
    wire  MemRead_ref;
    wire  MemRead_dut;
    wire  MemWrite_ref;
    wire  MemWrite_dut;
    wire  [1:0] ALUOp_ref;
    wire  [1:0] ALUOp_dut;
    wire  Branch_ref;
    wire  Branch_dut;
    wire  JalrSel_ref;
    wire  JalrSel_dut;
    wire  [1:0] RWSel_ref;
    wire  [1:0] RWSel_dut;


    // the nine RISC-V opcodes the specification defines
    function automatic bit tb_valid_op(input logic [6:0] op);
        case (op)
            7'b0110011, 7'b0010011, 7'b0000011, 7'b0100011, 7'b1100011,
            7'b1101111, 7'b1100111, 7'b0110111, 7'b0010111: return 1'b1;
            default: return 1'b0;
        endcase
    endfunction
    function automatic logic [6:0] tb_ops(input int i);
        case (i)
            0: return 7'b0110011; 1: return 7'b0010011; 2: return 7'b0000011;
            3: return 7'b0100011; 4: return 7'b1100011; 5: return 7'b1101111;
            6: return 7'b1100111; 7: return 7'b0110111; default: return 7'b0010111;
        endcase
    endfunction
    // ALUSrc is specified for every opcode; the other outputs only for the nine defined opcodes
    always_comb begin
        tb_en_MemtoReg = tb_valid_op(Opcode); tb_en_RegWrite = tb_valid_op(Opcode);
        tb_en_MemRead  = tb_valid_op(Opcode); tb_en_MemWrite = tb_valid_op(Opcode);
        tb_en_ALUOp    = tb_valid_op(Opcode); tb_en_Branch   = tb_valid_op(Opcode);
        tb_en_JalrSel  = tb_valid_op(Opcode); tb_en_RWSel    = tb_valid_op(Opcode);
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

    // ---------------- comparison ----------------
    task automatic tb_check();
        bit tb_any;
        tb_any = 1'b0;
        if (tb_en_ALUSrc && $isunknown(ALUSrc_ref)) tb_refx++;
        if (tb_en_ALUSrc && (ALUSrc_ref !== (ALUSrc_ref ^ ALUSrc_dut ^ ALUSrc_ref))) begin
            if (tb_err_ALUSrc == 0) tb_errtime_ALUSrc = $time;
            tb_err_ALUSrc++;
            tb_any = 1'b1;
        end
        if (tb_en_MemtoReg && $isunknown(MemtoReg_ref)) tb_refx++;
        if (tb_en_MemtoReg && (MemtoReg_ref !== (MemtoReg_ref ^ MemtoReg_dut ^ MemtoReg_ref))) begin
            if (tb_err_MemtoReg == 0) tb_errtime_MemtoReg = $time;
            tb_err_MemtoReg++;
            tb_any = 1'b1;
        end
        if (tb_en_RegWrite && $isunknown(RegWrite_ref)) tb_refx++;
        if (tb_en_RegWrite && (RegWrite_ref !== (RegWrite_ref ^ RegWrite_dut ^ RegWrite_ref))) begin
            if (tb_err_RegWrite == 0) tb_errtime_RegWrite = $time;
            tb_err_RegWrite++;
            tb_any = 1'b1;
        end
        if (tb_en_MemRead && $isunknown(MemRead_ref)) tb_refx++;
        if (tb_en_MemRead && (MemRead_ref !== (MemRead_ref ^ MemRead_dut ^ MemRead_ref))) begin
            if (tb_err_MemRead == 0) tb_errtime_MemRead = $time;
            tb_err_MemRead++;
            tb_any = 1'b1;
        end
        if (tb_en_MemWrite && $isunknown(MemWrite_ref)) tb_refx++;
        if (tb_en_MemWrite && (MemWrite_ref !== (MemWrite_ref ^ MemWrite_dut ^ MemWrite_ref))) begin
            if (tb_err_MemWrite == 0) tb_errtime_MemWrite = $time;
            tb_err_MemWrite++;
            tb_any = 1'b1;
        end
        if (tb_en_ALUOp && $isunknown(ALUOp_ref)) tb_refx++;
        if (tb_en_ALUOp && (ALUOp_ref !== (ALUOp_ref ^ ALUOp_dut ^ ALUOp_ref))) begin
            if (tb_err_ALUOp == 0) tb_errtime_ALUOp = $time;
            tb_err_ALUOp++;
            tb_any = 1'b1;
        end
        if (tb_en_Branch && $isunknown(Branch_ref)) tb_refx++;
        if (tb_en_Branch && (Branch_ref !== (Branch_ref ^ Branch_dut ^ Branch_ref))) begin
            if (tb_err_Branch == 0) tb_errtime_Branch = $time;
            tb_err_Branch++;
            tb_any = 1'b1;
        end
        if (tb_en_JalrSel && $isunknown(JalrSel_ref)) tb_refx++;
        if (tb_en_JalrSel && (JalrSel_ref !== (JalrSel_ref ^ JalrSel_dut ^ JalrSel_ref))) begin
            if (tb_err_JalrSel == 0) tb_errtime_JalrSel = $time;
            tb_err_JalrSel++;
            tb_any = 1'b1;
        end
        if (tb_en_RWSel && $isunknown(RWSel_ref)) tb_refx++;
        if (tb_en_RWSel && (RWSel_ref !== (RWSel_ref ^ RWSel_dut ^ RWSel_ref))) begin
            if (tb_err_RWSel == 0) tb_errtime_RWSel = $time;
            tb_err_RWSel++;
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
        Opcode = 7'b0110011;
        tb_chk = 1;
        // each defined opcode, several times, in different orders
        repeat (4) for (int i = 0; i < 9; i++) @(posedge clk) Opcode <= tb_ops(i);
        for (int i = 8; i >= 0; i--) @(posedge clk) Opcode <= tb_ops(i);
        repeat (60) @(posedge clk) Opcode <= tb_ops($urandom_range(0,8));
        // exhaustive sweep of all 128 opcodes (ALUSrc must be 0 for every undefined one)
        for (int k = 0; k < 128; k++) @(posedge clk) Opcode <= k[6:0];
        repeat (200) @(posedge clk) Opcode <= ($urandom_range(0,1)) ? tb_ops($urandom_range(0,8)) : 7'($urandom);
        @(posedge clk);
        @(posedge clk);
        $finish;
    end

    final begin
        if (tb_err_ALUSrc) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ALUSrc", tb_err_ALUSrc, tb_errtime_ALUSrc);
        else $display("Hint: Output '%s' has no mismatches.", "ALUSrc");
        if (tb_err_MemtoReg) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "MemtoReg", tb_err_MemtoReg, tb_errtime_MemtoReg);
        else $display("Hint: Output '%s' has no mismatches.", "MemtoReg");
        if (tb_err_RegWrite) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "RegWrite", tb_err_RegWrite, tb_errtime_RegWrite);
        else $display("Hint: Output '%s' has no mismatches.", "RegWrite");
        if (tb_err_MemRead) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "MemRead", tb_err_MemRead, tb_errtime_MemRead);
        else $display("Hint: Output '%s' has no mismatches.", "MemRead");
        if (tb_err_MemWrite) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "MemWrite", tb_err_MemWrite, tb_errtime_MemWrite);
        else $display("Hint: Output '%s' has no mismatches.", "MemWrite");
        if (tb_err_ALUOp) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ALUOp", tb_err_ALUOp, tb_errtime_ALUOp);
        else $display("Hint: Output '%s' has no mismatches.", "ALUOp");
        if (tb_err_Branch) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "Branch", tb_err_Branch, tb_errtime_Branch);
        else $display("Hint: Output '%s' has no mismatches.", "Branch");
        if (tb_err_JalrSel) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "JalrSel", tb_err_JalrSel, tb_errtime_JalrSel);
        else $display("Hint: Output '%s' has no mismatches.", "JalrSel");
        if (tb_err_RWSel) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "RWSel", tb_err_RWSel, tb_errtime_RWSel);
        else $display("Hint: Output '%s' has no mismatches.", "RWSel");
        $display("Hint: Total mismatched samples is %1d out of %1d samples (first at time %0d)\n", tb_errors, tb_samples, tb_errortime);
        if (tb_refx) $display("Hint: %0d checked output samples had reference bits that the specification leaves open (X = don't care).", tb_refx);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", tb_errors, tb_samples);
    end

    // watchdog
    initial begin
        #100000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
