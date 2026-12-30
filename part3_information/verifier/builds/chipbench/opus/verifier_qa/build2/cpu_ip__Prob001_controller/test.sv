`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg clk = 1'b0;

    logic [6:0] Opcode;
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

    function automatic logic [6:0] valid_op(input int k);
        case (k)
            0: valid_op = 7'b0110011; 1: valid_op = 7'b0010011; 2: valid_op = 7'b0000011;
            3: valid_op = 7'b0100011; 4: valid_op = 7'b1100011; 5: valid_op = 7'b1101111;
            6: valid_op = 7'b1100111; 7: valid_op = 7'b0110111; default: valid_op = 7'b0010111;
        endcase
    endfunction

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

    int clocks = 0;
    int errors = 0;
    int errors_ALUSrc = 0;
    int errortime_ALUSrc = 0;
    int errors_MemtoReg = 0;
    int errortime_MemtoReg = 0;
    int errors_RegWrite = 0;
    int errortime_RegWrite = 0;
    int errors_MemRead = 0;
    int errortime_MemRead = 0;
    int errors_MemWrite = 0;
    int errortime_MemWrite = 0;
    int errors_ALUOp = 0;
    int errortime_ALUOp = 0;
    int errors_Branch = 0;
    int errortime_Branch = 0;
    int errors_JalrSel = 0;
    int errortime_JalrSel = 0;
    int errors_RWSel = 0;
    int errortime_RWSel = 0;

    task automatic do_sample();
        bit mm;
        mm = 0;
        if (ALUSrc_ref !== (ALUSrc_ref ^ ALUSrc_dut ^ ALUSrc_ref)) begin
            if (errors_ALUSrc == 0) errortime_ALUSrc = $time;
            errors_ALUSrc++;
            mm = 1;
        end
        if (MemtoReg_ref !== (MemtoReg_ref ^ MemtoReg_dut ^ MemtoReg_ref)) begin
            if (errors_MemtoReg == 0) errortime_MemtoReg = $time;
            errors_MemtoReg++;
            mm = 1;
        end
        if (RegWrite_ref !== (RegWrite_ref ^ RegWrite_dut ^ RegWrite_ref)) begin
            if (errors_RegWrite == 0) errortime_RegWrite = $time;
            errors_RegWrite++;
            mm = 1;
        end
        if (MemRead_ref !== (MemRead_ref ^ MemRead_dut ^ MemRead_ref)) begin
            if (errors_MemRead == 0) errortime_MemRead = $time;
            errors_MemRead++;
            mm = 1;
        end
        if (MemWrite_ref !== (MemWrite_ref ^ MemWrite_dut ^ MemWrite_ref)) begin
            if (errors_MemWrite == 0) errortime_MemWrite = $time;
            errors_MemWrite++;
            mm = 1;
        end
        if (ALUOp_ref !== (ALUOp_ref ^ ALUOp_dut ^ ALUOp_ref)) begin
            if (errors_ALUOp == 0) errortime_ALUOp = $time;
            errors_ALUOp++;
            mm = 1;
        end
        if (Branch_ref !== (Branch_ref ^ Branch_dut ^ Branch_ref)) begin
            if (errors_Branch == 0) errortime_Branch = $time;
            errors_Branch++;
            mm = 1;
        end
        if (JalrSel_ref !== (JalrSel_ref ^ JalrSel_dut ^ JalrSel_ref)) begin
            if (errors_JalrSel == 0) errortime_JalrSel = $time;
            errors_JalrSel++;
            mm = 1;
        end
        if (RWSel_ref !== (RWSel_ref ^ RWSel_dut ^ RWSel_ref)) begin
            if (errors_RWSel == 0) errortime_RWSel = $time;
            errors_RWSel++;
            mm = 1;
        end
        clocks++;
        if (mm) errors++;
    endtask

    // Clock generation; all outputs are sampled 1 ps before every edge (both edges)
    // of the sampling clock(s), so the sample sees the settled pre-edge values.
    initial begin forever begin #4; do_sample(); #1 clk = ~clk; end end

    initial begin
        Opcode = 7'd0;
        // every opcode value
        for (int i = 0; i < 128; i++) @(posedge clk) Opcode <= i[6:0];
        // the nine instruction classes, then a random mix of valid and arbitrary opcodes
        for (int k = 0; k < 9; k++) @(posedge clk) Opcode <= valid_op(k);
        repeat (400) @(posedge clk) Opcode <= ($urandom_range(0, 1) == 0) ? valid_op($urandom_range(0, 8)) : 7'($urandom);
        @(posedge clk);
        #1 $finish;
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
