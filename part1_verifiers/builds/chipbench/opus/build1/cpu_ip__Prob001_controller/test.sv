`timescale 1 ps/1 ps

module tb();
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;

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

    reg chk_en = 1'b1;   // sampling enable (stimulus may clear it, e.g. while an unspecified-type reset is active)
    integer errors = 0, samples = 0;
    integer err_ALUSrc = 0, errt_ALUSrc = 0;
    integer err_MemtoReg = 0, errt_MemtoReg = 0;
    integer err_RegWrite = 0, errt_RegWrite = 0;
    integer err_MemRead = 0, errt_MemRead = 0;
    integer err_MemWrite = 0, errt_MemWrite = 0;
    integer err_ALUOp = 0, errt_ALUOp = 0;
    integer err_Branch = 0, errt_Branch = 0;
    integer err_JalrSel = 0, errt_JalrSel = 0;
    integer err_RWSel = 0, errt_RWSel = 0;

    RefModule  good1 (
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

    TopModule  top_module1 (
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

    task automatic tb_sample;
        bit bad;
        bad = 1'b0;
        if (chk_en) begin
            samples = samples + 1;
            if (ALUSrc_ref !== (ALUSrc_ref ^ ALUSrc_dut ^ ALUSrc_ref)) begin   // reference X bits = don't care
                if (err_ALUSrc == 0) errt_ALUSrc = $time;
                err_ALUSrc = err_ALUSrc + 1;
                bad = 1'b1;
            end
            if (MemtoReg_ref !== (MemtoReg_ref ^ MemtoReg_dut ^ MemtoReg_ref)) begin   // reference X bits = don't care
                if (err_MemtoReg == 0) errt_MemtoReg = $time;
                err_MemtoReg = err_MemtoReg + 1;
                bad = 1'b1;
            end
            if (RegWrite_ref !== (RegWrite_ref ^ RegWrite_dut ^ RegWrite_ref)) begin   // reference X bits = don't care
                if (err_RegWrite == 0) errt_RegWrite = $time;
                err_RegWrite = err_RegWrite + 1;
                bad = 1'b1;
            end
            if (MemRead_ref !== (MemRead_ref ^ MemRead_dut ^ MemRead_ref)) begin   // reference X bits = don't care
                if (err_MemRead == 0) errt_MemRead = $time;
                err_MemRead = err_MemRead + 1;
                bad = 1'b1;
            end
            if (MemWrite_ref !== (MemWrite_ref ^ MemWrite_dut ^ MemWrite_ref)) begin   // reference X bits = don't care
                if (err_MemWrite == 0) errt_MemWrite = $time;
                err_MemWrite = err_MemWrite + 1;
                bad = 1'b1;
            end
            if (ALUOp_ref !== (ALUOp_ref ^ ALUOp_dut ^ ALUOp_ref)) begin   // reference X bits = don't care
                if (err_ALUOp == 0) errt_ALUOp = $time;
                err_ALUOp = err_ALUOp + 1;
                bad = 1'b1;
            end
            if (Branch_ref !== (Branch_ref ^ Branch_dut ^ Branch_ref)) begin   // reference X bits = don't care
                if (err_Branch == 0) errt_Branch = $time;
                err_Branch = err_Branch + 1;
                bad = 1'b1;
            end
            if (JalrSel_ref !== (JalrSel_ref ^ JalrSel_dut ^ JalrSel_ref)) begin   // reference X bits = don't care
                if (err_JalrSel == 0) errt_JalrSel = $time;
                err_JalrSel = err_JalrSel + 1;
                bad = 1'b1;
            end
            if (RWSel_ref !== (RWSel_ref ^ RWSel_dut ^ RWSel_ref)) begin   // reference X bits = don't care
                if (err_RWSel == 0) errt_RWSel = $time;
                err_RWSel = err_RWSel + 1;
                bad = 1'b1;
            end
            if (bad) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin #2 tb_sample; end
    always @(negedge clk) begin #2 tb_sample; end

    initial begin : stimulus

        integer i;
        reg [6:0] valid [0:8];
        valid[0] = 7'b0110011; valid[1] = 7'b0000011; valid[2] = 7'b0100011;
        valid[3] = 7'b0010011; valid[4] = 7'b1100011; valid[5] = 7'b1101111;
        valid[6] = 7'b1100111; valid[7] = 7'b0110111; valid[8] = 7'b0010111;
        Opcode = 7'd0;
        // every opcode value once
        for (i = 0; i < 128; i = i + 1) begin @(negedge clk); Opcode = i; end
        // the nine instruction classes back to back, several times
        repeat (4) for (i = 0; i < 9; i = i + 1) begin @(negedge clk); Opcode = valid[i]; end
        // random mix of valid and arbitrary opcodes
        repeat (400) begin
            @(negedge clk);
            if ($urandom % 3) Opcode = valid[$urandom % 9];
            else Opcode = $urandom;
        end
        @(negedge clk);
        #1 $finish;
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
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
