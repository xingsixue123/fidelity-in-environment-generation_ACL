`timescale 1 ps/1 ps

// Combinational 32-bit ALU. For every operation code: directed corner operands
// (0, 1, -1, min/max signed, equal operands, shift amounts 0..31 and SrcB values
// with bits above [4:0] set) plus many random operands. ALUResult compared
// 4 time units after each input change. Operation 4'b1011 is not defined by the
// specification: the reference drives X there (don't care).
module tb();

    logic [31:0] SrcA, SrcB;
    logic [3:0]  Operation;
    wire  [31:0] ALUResult_ref, ALUResult_dut;

    RefModule good1 (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_ref));
    TopModule top_module1 (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_dut));

    int errors = 0, errortime = 0, samples = 0;
    int errop [16];

    task automatic check;
        samples++;
        if (ALUResult_ref !== (ALUResult_ref ^ ALUResult_dut ^ ALUResult_ref)) begin
            if (errors == 0) errortime = $time;
            errors++;
            errop[Operation]++;
        end
    endtask

    task automatic apply(input [31:0] a, input [31:0] b, input [3:0] op);
        SrcA = a; SrcB = b; Operation = op;
        #4 check();
        #6;
    endtask

    function automatic [31:0] corner(input int k);
        case (k)
            0: corner = 32'h0000_0000;  1: corner = 32'h0000_0001;  2: corner = 32'hFFFF_FFFF;
            3: corner = 32'h8000_0000;  4: corner = 32'h7FFF_FFFF;  5: corner = 32'h8000_0001;
            6: corner = 32'hFFFF_FFFE;  7: corner = 32'h0000_001F;  8: corner = 32'h0000_0020;
            9: corner = 32'h0000_0021; 10: corner = 32'hDEAD_BEEF; 11: corner = 32'h1234_5678;
            12: corner = 32'h0000_003F; 13: corner = 32'hFFFF_FFE1; 14: corner = 32'h0000_0100;
            default: corner = 32'h5555_AAAA;
        endcase
    endfunction

    integer fi;

    initial begin
        // corner x corner for every operation
        for (int op = 0; op < 16; op++)
            for (int i = 0; i < 16; i++)
                for (int j = 0; j < 16; j++)
                    apply(corner(i), corner(j), op[3:0]);
        // shifts: every shift amount, with and without upper SrcB bits
        for (int op = 4; op < 8; op++)
            for (int s = 0; s < 64; s++) begin
                apply(32'h8765_4321, s, op[3:0]);
                apply(32'h8000_0001, s, op[3:0]);
                apply($urandom, {$urandom} & 32'hFFFF_FFE0 | s[4:0], op[3:0]);
            end
        // comparisons with equal / nearly equal operands
        for (int op = 8; op < 16; op++)
            repeat (60) begin
                logic [31:0] x;
                x = $urandom;
                apply(x, x, op[3:0]);
                apply(x, x + 1, op[3:0]);
                apply(x + 1, x, op[3:0]);
                apply(x ^ 32'h8000_0000, x, op[3:0]);
            end
        // random
        repeat (8000) apply($urandom, $urandom, $urandom);
        #10 $finish;
    end

    final begin
        if (errors) begin
            $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ALUResult", errors, errortime);
            for (fi = 0; fi < 16; fi = fi + 1)
                if (errop[fi]) $display("Hint:   Operation %b: %0d mismatches", fi[3:0], errop[fi]);
        end
        else $display("Hint: Output '%s' has no mismatches.", "ALUResult");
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
