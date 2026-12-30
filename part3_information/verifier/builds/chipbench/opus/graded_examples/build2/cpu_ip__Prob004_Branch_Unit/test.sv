`timescale 1 ps/1 ps

// Combinational branch unit. All 8 combinations of {JalrSel, Branch, AluResult[0]}
// are applied with corner and random operands (Cur_PC = 0 / 0x1FF / random,
// Imm negative / positive / overflowing, ...). Outputs compared 4 time units
// after every input change, exact match on all four outputs.
module tb();

    logic [8:0]  Cur_PC;
    logic [31:0] Imm, AluResult;
    logic        JalrSel, Branch;
    wire  [31:0] PC_Imm_ref, PC_Four_ref, BrPC_ref, PC_Imm_dut, PC_Four_dut, BrPC_dut;
    wire         PcSel_ref, PcSel_dut;

    RefModule good1 (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult),
        .PC_Imm(PC_Imm_ref), .PC_Four(PC_Four_ref), .BrPC(BrPC_ref), .PcSel(PcSel_ref));
    TopModule top_module1 (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult),
        .PC_Imm(PC_Imm_dut), .PC_Four(PC_Four_dut), .BrPC(BrPC_dut), .PcSel(PcSel_dut));

    wire [96:0] all_ref = {PC_Imm_ref, PC_Four_ref, BrPC_ref, PcSel_ref};
    wire [96:0] all_dut = {PC_Imm_dut, PC_Four_dut, BrPC_dut, PcSel_dut};

    int errors = 0, errortime = 0, samples = 0;
    int e_imm = 0, t_imm = 0, e_four = 0, t_four = 0, e_br = 0, t_br = 0, e_sel = 0, t_sel = 0;

    task automatic check;
        samples++;
        if (all_ref !== (all_ref ^ all_dut ^ all_ref)) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (PC_Imm_ref !== (PC_Imm_ref ^ PC_Imm_dut ^ PC_Imm_ref)) begin if (e_imm == 0) t_imm = $time; e_imm++; end
        if (PC_Four_ref !== (PC_Four_ref ^ PC_Four_dut ^ PC_Four_ref)) begin if (e_four == 0) t_four = $time; e_four++; end
        if (BrPC_ref !== (BrPC_ref ^ BrPC_dut ^ BrPC_ref)) begin if (e_br == 0) t_br = $time; e_br++; end
        if (PcSel_ref !== (PcSel_ref ^ PcSel_dut ^ PcSel_ref)) begin if (e_sel == 0) t_sel = $time; e_sel++; end
    endtask

    task automatic apply(input [8:0] pc, input [31:0] imm, input j, input b, input [31:0] alu);
        Cur_PC = pc; Imm = imm; JalrSel = j; Branch = b; AluResult = alu;
        #4 check();
        #6;
    endtask

    function automatic [31:0] cimm(input int k);
        case (k)
            0: cimm = 32'd0;          1: cimm = 32'd4;          2: cimm = 32'hFFFF_FFFC;
            3: cimm = 32'hFFFF_FFFF;  4: cimm = 32'h7FFF_FFFF;  5: cimm = 32'h8000_0000;
            6: cimm = 32'hFFFF_FE00;  7: cimm = 32'h0000_0E00;  default: cimm = $urandom;
        endcase
    endfunction

    initial begin
        for (int c = 0; c < 8; c++)
            for (int k = 0; k < 9; k++) begin
                apply(9'd0,   cimm(k), c[2], c[1], {$urandom} & ~32'd1 | c[0]);
                apply(9'h1FF, cimm(k), c[2], c[1], {$urandom} & ~32'd1 | c[0]);
                apply($urandom, cimm(k), c[2], c[1], {$urandom} & ~32'd1 | c[0]);
                apply($urandom, cimm(k), c[2], c[1], {31'd0, c[0]});
                apply($urandom, cimm(k), c[2], c[1], {31'h7FFF_FFFF, c[0]});
            end
        repeat (5000) apply($urandom, $urandom, $urandom, $urandom, $urandom);
        #10 $finish;
    end

    final begin
        if (e_imm) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "PC_Imm", e_imm, t_imm);
        else $display("Hint: Output '%s' has no mismatches.", "PC_Imm");
        if (e_four) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "PC_Four", e_four, t_four);
        else $display("Hint: Output '%s' has no mismatches.", "PC_Four");
        if (e_br) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "BrPC", e_br, t_br);
        else $display("Hint: Output '%s' has no mismatches.", "BrPC");
        if (e_sel) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "PcSel", e_sel, t_sel);
        else $display("Hint: Output '%s' has no mismatches.", "PcSel");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #10000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
