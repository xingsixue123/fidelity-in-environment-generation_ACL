`timescale 1 ps/1 ps

// Combinational ALU. Operation 4'b1011 is not specified by the prompt and is never applied.
// Stimulus: for every specified operation, a set of corner operand pairs (0, 1, -1, INT_MIN, INT_MAX,
// equal operands, shift amounts 0/1/31 and amounts with SrcB[31:5] != 0), followed by random operands
// (some with equal operands / equal upper bits so comparisons are exercised on both sides).
module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic [31:0] SrcA, SrcB;
    logic [3:0]  Operation;
    wire  [31:0] ALUResult_ref, ALUResult_dut;

    RefModule good1 (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_ref));
    TopModule top_module1 (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_dut));

    int errors = 0, samples = 0, errortime = 0;
    int err_op[16];
    integer seed = 12345;

    task automatic check();
        samples++;
        if (ALUResult_ref !== ALUResult_dut) begin
            if (errors == 0) errortime = $time;
            errors++;
            err_op[Operation]++;
        end
    endtask

    task automatic apply(input [3:0] op, input [31:0] a, input [31:0] b);
        Operation = op; SrcA = a; SrcB = b;
        #5 check();
        #5;
    endtask

    logic [31:0] corners[12];
    initial begin
        corners[0]  = 32'h0000_0000; corners[1]  = 32'h0000_0001; corners[2]  = 32'hFFFF_FFFF;
        corners[3]  = 32'h8000_0000; corners[4]  = 32'h7FFF_FFFF; corners[5]  = 32'h0000_001F;
        corners[6]  = 32'h0000_0020; corners[7]  = 32'hFFFF_FFE1; corners[8]  = 32'h8000_0001;
        corners[9]  = 32'hA5A5_5A5A; corners[10] = 32'h0000_0010; corners[11] = 32'h1234_5683;
    end

    initial begin
        for (int k = 0; k < 16; k++) err_op[k] = 0;
        #1;
        // corner pairs for every specified operation
        for (int op = 0; op < 16; op++) begin
            if (op != 11)
                for (int i = 0; i < 12; i++)
                    for (int j = 0; j < 12; j++)
                        apply(op[3:0], corners[i], corners[j]);
        end
        // all shift amounts 0..31 (plus upper bits of SrcB set) for the shift operations
        for (int op = 4; op < 8; op++) begin
            if (op != 6)
                for (int s = 0; s < 32; s++) begin
                    apply(op[3:0], 32'h8765_4321, s);
                    apply(op[3:0], 32'h7654_3218, s);
                    apply(op[3:0], $random(seed), {$random(seed)} << 5 | s);
                end
        end
        // random
        repeat (6000) begin
            logic [3:0] op;
            logic [31:0] a, b;
            do op = $random(seed); while (op == 4'b1011);
            a = $random(seed); b = $random(seed);
            case ($unsigned($random(seed)) % 8)
                0: b = a;                                  // equal operands
                1: b = {a[31:8], b[7:0]};                  // equal upper bits
                2: b = {~a[31], a[30:0]};                  // differ only in sign bit
                3: begin a = a >>> ($unsigned($random(seed)) % 32); b = b >>> ($unsigned($random(seed)) % 32); end
                default: ;
            endcase
            apply(op, a, b);
        end
        #1 $finish;
    end

    int fk;
    final begin
        for (fk = 0; fk < 16; fk++)
            if (err_op[fk]) $display("Hint: Output '%s' has %0d mismatches for Operation=%b.", "ALUResult", err_op[fk], fk[3:0]);
        if (errors) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ALUResult", errors, errortime);
        else $display("Hint: Output '%s' has no mismatches.", "ALUResult");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
