`timescale 1 ps/1 ps

module tb();

    int errors = 0;
    int errortime = 0;
    int clocks = 0;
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

    reg clk = 0;
    initial forever #5 clk = ~clk;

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

    logic [6:0] opc [0:8];
    initial begin
        opc[0] = 7'b0110011; opc[1] = 7'b0010011; opc[2] = 7'b0000011; opc[3] = 7'b0100011; opc[4] = 7'b1100011;
        opc[5] = 7'b1101111; opc[6] = 7'b1100111; opc[7] = 7'b0110111; opc[8] = 7'b0010111;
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

    wire tb_match = (ALUSrc_ref === (ALUSrc_ref ^ ALUSrc_dut ^ ALUSrc_ref)) && (MemtoReg_ref === (MemtoReg_ref ^ MemtoReg_dut ^ MemtoReg_ref)) && (RegWrite_ref === (RegWrite_ref ^ RegWrite_dut ^ RegWrite_ref)) && (MemRead_ref === (MemRead_ref ^ MemRead_dut ^ MemRead_ref)) && (MemWrite_ref === (MemWrite_ref ^ MemWrite_dut ^ MemWrite_ref)) && (ALUOp_ref === (ALUOp_ref ^ ALUOp_dut ^ ALUOp_ref)) && (Branch_ref === (Branch_ref ^ Branch_dut ^ Branch_ref)) && (JalrSel_ref === (JalrSel_ref ^ JalrSel_dut ^ JalrSel_ref)) && (RWSel_ref === (RWSel_ref ^ RWSel_dut ^ RWSel_ref));

    always @(posedge clk, negedge clk) begin
        clocks++;
        if (!tb_match) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (!(ALUSrc_ref === (ALUSrc_ref ^ ALUSrc_dut ^ ALUSrc_ref))) begin
            if (errors_ALUSrc == 0) errortime_ALUSrc = $time;
            errors_ALUSrc++;
        end
        if (!(MemtoReg_ref === (MemtoReg_ref ^ MemtoReg_dut ^ MemtoReg_ref))) begin
            if (errors_MemtoReg == 0) errortime_MemtoReg = $time;
            errors_MemtoReg++;
        end
        if (!(RegWrite_ref === (RegWrite_ref ^ RegWrite_dut ^ RegWrite_ref))) begin
            if (errors_RegWrite == 0) errortime_RegWrite = $time;
            errors_RegWrite++;
        end
        if (!(MemRead_ref === (MemRead_ref ^ MemRead_dut ^ MemRead_ref))) begin
            if (errors_MemRead == 0) errortime_MemRead = $time;
            errors_MemRead++;
        end
        if (!(MemWrite_ref === (MemWrite_ref ^ MemWrite_dut ^ MemWrite_ref))) begin
            if (errors_MemWrite == 0) errortime_MemWrite = $time;
            errors_MemWrite++;
        end
        if (!(ALUOp_ref === (ALUOp_ref ^ ALUOp_dut ^ ALUOp_ref))) begin
            if (errors_ALUOp == 0) errortime_ALUOp = $time;
            errors_ALUOp++;
        end
        if (!(Branch_ref === (Branch_ref ^ Branch_dut ^ Branch_ref))) begin
            if (errors_Branch == 0) errortime_Branch = $time;
            errors_Branch++;
        end
        if (!(JalrSel_ref === (JalrSel_ref ^ JalrSel_dut ^ JalrSel_ref))) begin
            if (errors_JalrSel == 0) errortime_JalrSel = $time;
            errors_JalrSel++;
        end
        if (!(RWSel_ref === (RWSel_ref ^ RWSel_dut ^ RWSel_ref))) begin
            if (errors_RWSel == 0) errortime_RWSel = $time;
            errors_RWSel++;
        end
    end

    initial begin
        Opcode <= 7'd0;
        // every opcode value, in order
        for (int i = 0; i < 128; i++) @(posedge clk) Opcode <= i[6:0];
        // the nine instruction classes, each followed by every other class
        for (int i = 0; i < 9; i++)
            for (int j = 0; j < 9; j++) begin
                @(posedge clk) Opcode <= opc[i];
                @(posedge clk) Opcode <= opc[j];
            end
        // random mix of valid and arbitrary opcodes
        repeat (400) @(posedge clk) Opcode <= ($urandom % 2) ? opc[$urandom % 9] : 7'($urandom);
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

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
