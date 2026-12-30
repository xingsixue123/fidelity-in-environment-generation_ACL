`timescale 1 ps/1 ps

// RISC-V main controller: purely combinational. All 128 opcodes are applied
// (several times, in sequential and random order); every output is compared
// 4 time units after each change. Opcodes that are not one of the nine listed
// instruction classes must drive all outputs to 0.
module tb();

    logic [6:0] Opcode;
    wire       ALUSrc_ref, MemtoReg_ref, RegWrite_ref, MemRead_ref, MemWrite_ref, Branch_ref, JalrSel_ref;
    wire [1:0] ALUOp_ref, RWSel_ref;
    wire       ALUSrc_dut, MemtoReg_dut, RegWrite_dut, MemRead_dut, MemWrite_dut, Branch_dut, JalrSel_dut;
    wire [1:0] ALUOp_dut, RWSel_dut;

    RefModule good1 (.Opcode(Opcode), .ALUSrc(ALUSrc_ref), .MemtoReg(MemtoReg_ref), .RegWrite(RegWrite_ref),
        .MemRead(MemRead_ref), .MemWrite(MemWrite_ref), .ALUOp(ALUOp_ref), .Branch(Branch_ref),
        .JalrSel(JalrSel_ref), .RWSel(RWSel_ref));
    TopModule top_module1 (.Opcode(Opcode), .ALUSrc(ALUSrc_dut), .MemtoReg(MemtoReg_dut), .RegWrite(RegWrite_dut),
        .MemRead(MemRead_dut), .MemWrite(MemWrite_dut), .ALUOp(ALUOp_dut), .Branch(Branch_dut),
        .JalrSel(JalrSel_dut), .RWSel(RWSel_dut));

    wire [12:0] all_ref = {ALUSrc_ref, MemtoReg_ref, RegWrite_ref, MemRead_ref, MemWrite_ref, ALUOp_ref, Branch_ref, JalrSel_ref, RWSel_ref};
    wire [12:0] all_dut = {ALUSrc_dut, MemtoReg_dut, RegWrite_dut, MemRead_dut, MemWrite_dut, ALUOp_dut, Branch_dut, JalrSel_dut, RWSel_dut};

    int errors = 0, errortime = 0, samples = 0;
    int err_o [9];
    int errt_o [9];
    function automatic string oname(input int i);
        case (i)
            0: return "ALUSrc";  1: return "MemtoReg"; 2: return "RegWrite";
            3: return "MemRead"; 4: return "MemWrite"; 5: return "ALUOp";
            6: return "Branch";  7: return "JalrSel";  default: return "RWSel";
        endcase
    endfunction

    task automatic chk1(input int idx, input logic [1:0] r, input logic [1:0] d);
        if (r !== (r ^ d ^ r)) begin
            if (err_o[idx] == 0) errt_o[idx] = $time;
            err_o[idx]++;
        end
    endtask

    task automatic check;
        samples++;
        if (all_ref !== (all_ref ^ all_dut ^ all_ref)) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        chk1(0, ALUSrc_ref, ALUSrc_dut);   chk1(1, MemtoReg_ref, MemtoReg_dut);
        chk1(2, RegWrite_ref, RegWrite_dut); chk1(3, MemRead_ref, MemRead_dut);
        chk1(4, MemWrite_ref, MemWrite_dut); chk1(5, ALUOp_ref, ALUOp_dut);
        chk1(6, Branch_ref, Branch_dut);   chk1(7, JalrSel_ref, JalrSel_dut);
        chk1(8, RWSel_ref, RWSel_dut);
    endtask

    function automatic logic [6:0] known(input int i);
        case (i)
            0: return 7'b0110011; 1: return 7'b0010011; 2: return 7'b0000011;
            3: return 7'b0100011; 4: return 7'b1100011; 5: return 7'b1101111;
            6: return 7'b1100111; 7: return 7'b0110111; default: return 7'b0010111;
        endcase
    endfunction

    initial begin
        // the nine instruction classes
        for (int i = 0; i < 9; i++) begin Opcode = known(i); #4 check(); #6; end
        // exhaustive, ascending and descending
        for (int v = 0; v < 128; v++) begin Opcode = v; #4 check(); #6; end
        for (int v = 127; v >= 0; v--) begin Opcode = v; #4 check(); #6; end
        // random order, mixing known opcodes and random ones
        repeat (600) begin
            if ($urandom_range(0, 1)) Opcode = known($urandom_range(0, 8));
            else Opcode = $urandom;
            #4 check(); #6;
        end
        #10 $finish;
    end

    integer fi;
    final begin
        // (no loop-local declarations in final: unsupported by iverilog)
        for (fi = 0; fi < 9; fi = fi + 1) begin
            if (err_o[fi]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", oname(fi), err_o[fi], errt_o[fi]);
            else $display("Hint: Output '%s' has no mismatches.", oname(fi));
        end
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
