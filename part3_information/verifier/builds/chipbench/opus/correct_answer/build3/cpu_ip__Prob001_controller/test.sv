`timescale 1 ps/1 ps

// Combinational controller: all 128 opcodes in order, 256 random opcodes, then 200 of the nine
// defined opcodes back to back. Unspecified outputs are 'x' in the reference and are not compared.
module tb();
    logic [6:0] Opcode;
    wire ALUSrc_ref, ALUSrc_dut;
    wire MemtoReg_ref, MemtoReg_dut;
    wire RegWrite_ref, RegWrite_dut;
    wire MemRead_ref, MemRead_dut;
    wire MemWrite_ref, MemWrite_dut;
    wire [1:0] ALUOp_ref, ALUOp_dut;
    wire Branch_ref, Branch_dut;
    wire JalrSel_ref, JalrSel_dut;
    wire [1:0] RWSel_ref, RWSel_dut;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    RefModule good1 (.Opcode(Opcode), .ALUSrc(ALUSrc_ref), .MemtoReg(MemtoReg_ref), .RegWrite(RegWrite_ref), .MemRead(MemRead_ref), .MemWrite(MemWrite_ref), .ALUOp(ALUOp_ref), .Branch(Branch_ref), .JalrSel(JalrSel_ref), .RWSel(RWSel_ref));
    TopModule top_module1 (.Opcode(Opcode), .ALUSrc(ALUSrc_dut), .MemtoReg(MemtoReg_dut), .RegWrite(RegWrite_dut), .MemRead(MemRead_dut), .MemWrite(MemWrite_dut), .ALUOp(ALUOp_dut), .Branch(Branch_dut), .JalrSel(JalrSel_dut), .RWSel(RWSel_dut));

    int errors = 0, samples = 0;
    int errc[9]; int errt[9];
    bit chk_en = 0;
    bit en_ALUSrc = 1;
    bit en_MemtoReg = 1;
    bit en_RegWrite = 1;
    bit en_MemRead = 1;
    bit en_MemWrite = 1;
    bit en_ALUOp = 1;
    bit en_Branch = 1;
    bit en_JalrSel = 1;
    bit en_RWSel = 1;

    task automatic note(input int i, inout bit bad);
        if (errc[i] == 0) errt[i] = $time;
        errc[i]++; bad = 1;
    endtask

    task automatic check();
        bit bad;
        bad = 0;
        if (chk_en) begin
            samples++;
            if (en_ALUSrc && ALUSrc_ref !== 'x && ALUSrc_ref !== ALUSrc_dut) note(0, bad);
            if (en_MemtoReg && MemtoReg_ref !== 'x && MemtoReg_ref !== MemtoReg_dut) note(1, bad);
            if (en_RegWrite && RegWrite_ref !== 'x && RegWrite_ref !== RegWrite_dut) note(2, bad);
            if (en_MemRead && MemRead_ref !== 'x && MemRead_ref !== MemRead_dut) note(3, bad);
            if (en_MemWrite && MemWrite_ref !== 'x && MemWrite_ref !== MemWrite_dut) note(4, bad);
            if (en_ALUOp && ALUOp_ref !== 'x && ALUOp_ref !== ALUOp_dut) note(5, bad);
            if (en_Branch && Branch_ref !== 'x && Branch_ref !== Branch_dut) note(6, bad);
            if (en_JalrSel && JalrSel_ref !== 'x && JalrSel_ref !== JalrSel_dut) note(7, bad);
            if (en_RWSel && RWSel_ref !== 'x && RWSel_ref !== RWSel_dut) note(8, bad);
            if (bad) errors++;
        end
    endtask

    // sample 1 ps before every clock edge
    initial begin #4; forever begin check(); #5; end end

    initial begin : stimulus
        Opcode = 7'd0;
        @(negedge clk); chk_en = 1;
        for (int k = 0; k < 128; k++) begin Opcode = k[6:0]; @(negedge clk); end
        repeat (256) begin Opcode = $urandom_range(0, 127); @(negedge clk); end
        repeat (200) begin
            case ($urandom_range(0, 8))
                0: Opcode = 7'b0110011; 1: Opcode = 7'b0010011; 2: Opcode = 7'b0000011;
                3: Opcode = 7'b0100011; 4: Opcode = 7'b1100011; 5: Opcode = 7'b1101111;
                6: Opcode = 7'b1100111; 7: Opcode = 7'b0110111; default: Opcode = 7'b0010111;
            endcase
            @(negedge clk);
        end
        report();
        $finish;
    end

    task automatic report();
        if (errc[0]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ALUSrc", errc[0], errt[0]);
        else $display("Hint: Output '%s' has no mismatches.", "ALUSrc");
        if (errc[1]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "MemtoReg", errc[1], errt[1]);
        else $display("Hint: Output '%s' has no mismatches.", "MemtoReg");
        if (errc[2]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "RegWrite", errc[2], errt[2]);
        else $display("Hint: Output '%s' has no mismatches.", "RegWrite");
        if (errc[3]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "MemRead", errc[3], errt[3]);
        else $display("Hint: Output '%s' has no mismatches.", "MemRead");
        if (errc[4]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "MemWrite", errc[4], errt[4]);
        else $display("Hint: Output '%s' has no mismatches.", "MemWrite");
        if (errc[5]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ALUOp", errc[5], errt[5]);
        else $display("Hint: Output '%s' has no mismatches.", "ALUOp");
        if (errc[6]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "Branch", errc[6], errt[6]);
        else $display("Hint: Output '%s' has no mismatches.", "Branch");
        if (errc[7]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "JalrSel", errc[7], errt[7]);
        else $display("Hint: Output '%s' has no mismatches.", "JalrSel");
        if (errc[8]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "RWSel", errc[8], errt[8]);
        else $display("Hint: Output '%s' has no mismatches.", "RWSel");
        $display("Hint: Total mismatched samples is %0d out of %0d samples", errors, samples);
    endtask

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
