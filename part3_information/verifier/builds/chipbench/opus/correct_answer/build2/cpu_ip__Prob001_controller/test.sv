`timescale 1 ps/1 ps

// Combinational: all 128 opcodes applied (twice, ascending then in a shuffled order).
// For the 9 RISC-V opcodes (R, I, LW, SW, BR, JAL, JALR, LUI, AUIPC) every output is compared.
// For any other opcode only ALUSrc is specified (=0), so only ALUSrc is compared there.
module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic [6:0] Opcode;
    wire ALUSrc_ref, MemtoReg_ref, RegWrite_ref, MemRead_ref, MemWrite_ref, Branch_ref, JalrSel_ref;
    wire ALUSrc_dut, MemtoReg_dut, RegWrite_dut, MemRead_dut, MemWrite_dut, Branch_dut, JalrSel_dut;
    wire [1:0] ALUOp_ref, RWSel_ref, ALUOp_dut, RWSel_dut;

    RefModule good1 (.Opcode(Opcode), .ALUSrc(ALUSrc_ref), .MemtoReg(MemtoReg_ref), .RegWrite(RegWrite_ref),
        .MemRead(MemRead_ref), .MemWrite(MemWrite_ref), .ALUOp(ALUOp_ref), .Branch(Branch_ref),
        .JalrSel(JalrSel_ref), .RWSel(RWSel_ref));
    TopModule top_module1 (.Opcode(Opcode), .ALUSrc(ALUSrc_dut), .MemtoReg(MemtoReg_dut), .RegWrite(RegWrite_dut),
        .MemRead(MemRead_dut), .MemWrite(MemWrite_dut), .ALUOp(ALUOp_dut), .Branch(Branch_dut),
        .JalrSel(JalrSel_dut), .RWSel(RWSel_dut));

    int errors = 0, samples = 0, errortime = 0;
    int err[9];
    int errt[9];
    function string names(input int i);
        case (i)
            0: names = "ALUSrc";   1: names = "MemtoReg"; 2: names = "RegWrite";
            3: names = "MemRead";  4: names = "MemWrite"; 5: names = "ALUOp";
            6: names = "Branch";   7: names = "JalrSel";  default: names = "RWSel";
        endcase
    endfunction

    function automatic bit known_op(input [6:0] op);
        case (op)
            7'b0110011, 7'b0010011, 7'b0000011, 7'b0100011, 7'b1100011,
            7'b1101111, 7'b1100111, 7'b0110111, 7'b0010111: known_op = 1'b1;
            default: known_op = 1'b0;
        endcase
    endfunction

    task automatic check();
        bit [8:0] bad;
        bit full;
        full = known_op(Opcode);
        bad = '0;
        bad[0] = (ALUSrc_ref !== ALUSrc_dut);
        if (full) begin
            bad[1] = (MemtoReg_ref !== MemtoReg_dut);
            bad[2] = (RegWrite_ref !== RegWrite_dut);
            bad[3] = (MemRead_ref  !== MemRead_dut);
            bad[4] = (MemWrite_ref !== MemWrite_dut);
            bad[5] = (ALUOp_ref    !== ALUOp_dut);
            bad[6] = (Branch_ref   !== Branch_dut);
            bad[7] = (JalrSel_ref  !== JalrSel_dut);
            bad[8] = (RWSel_ref    !== RWSel_dut);
        end
        samples++;
        if (bad != 0) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        for (int i = 0; i < 9; i++)
            if (bad[i]) begin
                if (err[i] == 0) errt[i] = $time;
                err[i]++;
            end
    endtask

    integer seed = 12345;
    int order[128];
    initial begin
        for (int i = 0; i < 9; i++) begin err[i] = 0; errt[i] = 0; end
        for (int i = 0; i < 128; i++) begin
            Opcode = i[6:0];
            #5 check();
            #5;
        end
        for (int i = 0; i < 128; i++) order[i] = i;
        for (int i = 127; i > 0; i--) begin
            int j, t;
            j = $unsigned($random(seed)) % (i + 1);
            t = order[i]; order[i] = order[j]; order[j] = t;
        end
        for (int i = 0; i < 128; i++) begin
            Opcode = order[i][6:0];
            #5 check();
            #5;
        end
        #1 $finish;
    end

    int fk;
    final begin
        for (fk = 0; fk < 9; fk++)
            if (err[fk]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", names(fk), err[fk], errt[fk]);
            else $display("Hint: Output '%s' has no mismatches.", names(fk));
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
