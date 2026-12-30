`timescale 1 ps/1 ps
`default_nettype wire

module tb();
    int errors = 0, errortime = 0, samples = 0;
    int errors_ALUResult = 0, errortime_ALUResult = 0;
    int shown = 0;

    logic [31:0] SrcA, SrcB;
    logic [3:0]  Operation;
    wire  [31:0] ALUResult_ref, ALUResult_dut;

    RefModule good1 (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_ref));
    TopModule top_module1 (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_dut));

    task automatic check();
        samples++;
        if (ALUResult_ref !== (ALUResult_ref ^ ALUResult_dut ^ ALUResult_ref)) begin
            if (errors_ALUResult == 0) errortime_ALUResult = $time;
            errors_ALUResult++;
            if (errors == 0) errortime = $time;
            errors++;
            if (shown < 10) begin
                shown++;
                $display("Mismatch at %0t: Operation=%b SrcA=%h SrcB=%h  ref=%h dut=%h",
                         $time, Operation, SrcA, SrcB, ALUResult_ref, ALUResult_dut);
            end
        end
    endtask

    // apply a vector, compare 5 time units later (inputs settled), next vector 10 units later
    task automatic apply(input logic [3:0] op, input logic [31:0] a, input logic [31:0] b);
        Operation = op; SrcA = a; SrcB = b;
        #5 check();
        #5;
    endtask

    logic [31:0] corner [0:11];
    initial begin
        corner[0]  = 32'h0000_0000; corner[1]  = 32'h0000_0001; corner[2]  = 32'hFFFF_FFFF;
        corner[3]  = 32'h7FFF_FFFF; corner[4]  = 32'h8000_0000; corner[5]  = 32'h8000_0001;
        corner[6]  = 32'hFFFF_FFFE; corner[7]  = 32'h0000_001F; corner[8]  = 32'h0000_0020;
        corner[9]  = 32'h0000_0021; corner[10] = 32'hAAAA_AAAA; corner[11] = 32'h5555_5555;
    end

    logic [31:0] a, b;
    logic [3:0]  op;
    initial begin
        SrcA = 0; SrcB = 0; Operation = 0;
        #10;
        // every operation code with every pair of corner operands
        for (int op = 0; op < 16; op++)
            for (int i = 0; i < 12; i++)
                for (int j = 0; j < 12; j++)
                    apply(op[3:0], corner[i], corner[j]);
        // shifts: every shift amount 0..31, with SrcB upper bits zero and random (only SrcB[4:0] counts)
        for (int k = 0; k < 3; k++) begin
            op = (k == 0) ? 4'b0100 : (k == 1) ? 4'b0101 : 4'b0111;
            for (int s = 0; s < 32; s++) begin
                apply(op, 32'h8000_0001, s);
                apply(op, 32'hF0F0_0F0F, s);
                apply(op, 32'h7F00_00FF, s | 32'h0000_0020);
                apply(op, $urandom, ($urandom & 32'hFFFF_FFE0) | s);
                apply(op, $urandom | 32'h8000_0000, ($urandom & 32'hFFFF_FFE0) | s);
            end
        end
        // comparisons: equal operands, operands differing in one bit, sign-boundary pairs
        for (int op = 8; op < 16; op++) begin
            repeat (20) begin
                a = $urandom;
                apply(op[3:0], a, a);
                b = a ^ (32'h1 << $urandom_range(0, 31));
                apply(op[3:0], a, b);
                apply(op[3:0], b, a);
                apply(op[3:0], a | 32'h8000_0000, a & 32'h7FFF_FFFF);
                apply(op[3:0], a & 32'h7FFF_FFFF, a | 32'h8000_0000);
            end
        end
        // random operands for every operation
        for (int op = 0; op < 16; op++)
            repeat (400) apply(op[3:0], $urandom, $urandom);
        // random operation + operands, mixed with small values
        repeat (3000) begin
            a = $urandom; b = $urandom;
            if ($urandom_range(0, 3) == 0) b = b & 32'h3F;
            if ($urandom_range(0, 7) == 0) b = a;
            apply($urandom_range(0, 15), a, b);
        end
        #1 $finish;
    end

    final begin
        if (errors_ALUResult) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ALUResult", errors_ALUResult, errortime_ALUResult);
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
