`timescale 1 ps/1 ps
`default_nettype wire

module tb();
    int errors = 0, errortime = 0, samples = 0;
    int errors_ALUSrc = 0,   errortime_ALUSrc = 0;
    int errors_MemtoReg = 0, errortime_MemtoReg = 0;
    int errors_RegWrite = 0, errortime_RegWrite = 0;
    int errors_MemRead = 0,  errortime_MemRead = 0;
    int errors_MemWrite = 0, errortime_MemWrite = 0;
    int errors_ALUOp = 0,    errortime_ALUOp = 0;
    int errors_Branch = 0,   errortime_Branch = 0;
    int errors_JalrSel = 0,  errortime_JalrSel = 0;
    int errors_RWSel = 0,    errortime_RWSel = 0;
    int shown = 0;

    logic [6:0] Opcode;
    wire        ALUSrc_ref,   ALUSrc_dut;
    wire        MemtoReg_ref, MemtoReg_dut;
    wire        RegWrite_ref, RegWrite_dut;
    wire        MemRead_ref,  MemRead_dut;
    wire        MemWrite_ref, MemWrite_dut;
    wire [1:0]  ALUOp_ref,    ALUOp_dut;
    wire        Branch_ref,   Branch_dut;
    wire        JalrSel_ref,  JalrSel_dut;
    wire [1:0]  RWSel_ref,    RWSel_dut;

    RefModule good1 (
        .Opcode(Opcode),
        .ALUSrc(ALUSrc_ref), .MemtoReg(MemtoReg_ref), .RegWrite(RegWrite_ref),
        .MemRead(MemRead_ref), .MemWrite(MemWrite_ref), .ALUOp(ALUOp_ref),
        .Branch(Branch_ref), .JalrSel(JalrSel_ref), .RWSel(RWSel_ref) );

    TopModule top_module1 (
        .Opcode(Opcode),
        .ALUSrc(ALUSrc_dut), .MemtoReg(MemtoReg_dut), .RegWrite(RegWrite_dut),
        .MemRead(MemRead_dut), .MemWrite(MemWrite_dut), .ALUOp(ALUOp_dut),
        .Branch(Branch_dut), .JalrSel(JalrSel_dut), .RWSel(RWSel_dut) );

    task automatic check();
        bit err;
        err = 0;
        samples++;
        if (ALUSrc_ref !== (ALUSrc_ref ^ ALUSrc_dut ^ ALUSrc_ref)) begin
            if (errors_ALUSrc == 0) errortime_ALUSrc = $time; errors_ALUSrc++; err = 1; end
        if (MemtoReg_ref !== (MemtoReg_ref ^ MemtoReg_dut ^ MemtoReg_ref)) begin
            if (errors_MemtoReg == 0) errortime_MemtoReg = $time; errors_MemtoReg++; err = 1; end
        if (RegWrite_ref !== (RegWrite_ref ^ RegWrite_dut ^ RegWrite_ref)) begin
            if (errors_RegWrite == 0) errortime_RegWrite = $time; errors_RegWrite++; err = 1; end
        if (MemRead_ref !== (MemRead_ref ^ MemRead_dut ^ MemRead_ref)) begin
            if (errors_MemRead == 0) errortime_MemRead = $time; errors_MemRead++; err = 1; end
        if (MemWrite_ref !== (MemWrite_ref ^ MemWrite_dut ^ MemWrite_ref)) begin
            if (errors_MemWrite == 0) errortime_MemWrite = $time; errors_MemWrite++; err = 1; end
        if (ALUOp_ref !== (ALUOp_ref ^ ALUOp_dut ^ ALUOp_ref)) begin
            if (errors_ALUOp == 0) errortime_ALUOp = $time; errors_ALUOp++; err = 1; end
        if (Branch_ref !== (Branch_ref ^ Branch_dut ^ Branch_ref)) begin
            if (errors_Branch == 0) errortime_Branch = $time; errors_Branch++; err = 1; end
        if (JalrSel_ref !== (JalrSel_ref ^ JalrSel_dut ^ JalrSel_ref)) begin
            if (errors_JalrSel == 0) errortime_JalrSel = $time; errors_JalrSel++; err = 1; end
        if (RWSel_ref !== (RWSel_ref ^ RWSel_dut ^ RWSel_ref)) begin
            if (errors_RWSel == 0) errortime_RWSel = $time; errors_RWSel++; err = 1; end
        if (err) begin
            if (errors == 0) errortime = $time;
            errors++;
            if (shown < 8) begin
                shown++;
                $display("Mismatch at %0t: Opcode=%b  ref{ALUSrc,MemtoReg,RegWrite,MemRead,MemWrite,ALUOp,Branch,JalrSel,RWSel}=%b_%b_%b_%b_%b_%b_%b_%b_%b  dut=%b_%b_%b_%b_%b_%b_%b_%b_%b",
                    $time, Opcode,
                    ALUSrc_ref, MemtoReg_ref, RegWrite_ref, MemRead_ref, MemWrite_ref, ALUOp_ref, Branch_ref, JalrSel_ref, RWSel_ref,
                    ALUSrc_dut, MemtoReg_dut, RegWrite_dut, MemRead_dut, MemWrite_dut, ALUOp_dut, Branch_dut, JalrSel_dut, RWSel_dut);
            end
        end
    endtask

    // apply a vector, compare 5 time units later (inputs settled), next vector 10 units later
    task automatic apply(input logic [6:0] op);
        Opcode = op;
        #5 check();
        #5;
    endtask

    // the nine RISC-V opcodes of the prompt: R, I-type ALU, LW, SW, BR, JAL, JALR, LUI, AUIPC
    function automatic logic [6:0] op_at(input int i);
        case (i)
            0: op_at = 7'b0110011;
            1: op_at = 7'b0010011;
            2: op_at = 7'b0000011;
            3: op_at = 7'b0100011;
            4: op_at = 7'b1100011;
            5: op_at = 7'b1101111;
            6: op_at = 7'b1100111;
            7: op_at = 7'b0110111;
            default: op_at = 7'b0010111;
        endcase
    endfunction

    initial begin
        Opcode = 7'b0;
        #10;
        // all nine RISC-V opcodes, every ordered pair (also catches stale/latched outputs)
        for (int i = 0; i < 9; i++) for (int j = 0; j < 9; j++) begin
            apply(op_at(i));
            apply(op_at(j));
        end
        // exhaustive sweep of all 128 opcode values, forwards and backwards
        for (int k = 0; k < 128; k++) apply(k[6:0]);
        for (int k = 127; k >= 0; k--) apply(k[6:0]);
        // random mix of listed and unlisted opcodes
        repeat (600) begin
            if ($urandom_range(0, 1)) apply(op_at($urandom_range(0, 8)));
            else                      apply($urandom_range(0, 127));
        end
        #1 $finish;
    end

    final begin
        if (errors_ALUSrc)   $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ALUSrc", errors_ALUSrc, errortime_ALUSrc);
        else $display("Hint: Output '%s' has no mismatches.", "ALUSrc");
        if (errors_MemtoReg) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "MemtoReg", errors_MemtoReg, errortime_MemtoReg);
        else $display("Hint: Output '%s' has no mismatches.", "MemtoReg");
        if (errors_RegWrite) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "RegWrite", errors_RegWrite, errortime_RegWrite);
        else $display("Hint: Output '%s' has no mismatches.", "RegWrite");
        if (errors_MemRead)  $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "MemRead", errors_MemRead, errortime_MemRead);
        else $display("Hint: Output '%s' has no mismatches.", "MemRead");
        if (errors_MemWrite) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "MemWrite", errors_MemWrite, errortime_MemWrite);
        else $display("Hint: Output '%s' has no mismatches.", "MemWrite");
        if (errors_ALUOp)    $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ALUOp", errors_ALUOp, errortime_ALUOp);
        else $display("Hint: Output '%s' has no mismatches.", "ALUOp");
        if (errors_Branch)   $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "Branch", errors_Branch, errortime_Branch);
        else $display("Hint: Output '%s' has no mismatches.", "Branch");
        if (errors_JalrSel)  $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "JalrSel", errors_JalrSel, errortime_JalrSel);
        else $display("Hint: Output '%s' has no mismatches.", "JalrSel");
        if (errors_RWSel)    $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "RWSel", errors_RWSel, errortime_RWSel);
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
