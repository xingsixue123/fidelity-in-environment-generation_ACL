`timescale 1 ps/1 ps

// Combinational ALU: every operation code with corner operands (0, 1, -1, min/max signed, equal
// operands, shift amounts 0/31 with random upper SrcB bits) and random operands. Operation 1011 is unspecified
// (reference 'x, not compared).
module tb();
    logic [31:0] SrcA;
    logic [31:0] SrcB;
    logic [3:0] Operation;
    wire [31:0] ALUResult_ref, ALUResult_dut;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    RefModule good1 (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_ref));
    TopModule top_module1 (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_dut));

    int errors = 0, samples = 0;
    int errc[1]; int errt[1];
    bit chk_en = 0;
    bit en_ALUResult = 1;

    task automatic note(input int i, inout bit bad);
        if (errc[i] == 0) errt[i] = $time;
        errc[i]++; bad = 1;
    endtask

    task automatic check();
        bit bad;
        bad = 0;
        if (chk_en) begin
            samples++;
            if (en_ALUResult && ALUResult_ref !== 'x && ALUResult_ref !== ALUResult_dut) note(0, bad);
            if (bad) errors++;
        end
    endtask

    // sample 1 ps before every clock edge
    initial begin #4; forever begin check(); #5; end end

    logic [31:0] corner [0:9];
    initial begin
        corner[0] = 32'h00000000; corner[1] = 32'h00000001; corner[2] = 32'hFFFFFFFF; corner[3] = 32'h80000000;
        corner[4] = 32'h7FFFFFFF; corner[5] = 32'h0000001F; corner[6] = 32'h00000020; corner[7] = 32'hFFFFFFE1;
        corner[8] = 32'h12345678; corner[9] = 32'hDEADBEEF;
    end

    initial begin : stimulus
        SrcA = 0; SrcB = 0; Operation = 0;
        @(negedge clk); chk_en = 1;
        for (int op = 0; op < 16; op++)
            for (int i = 0; i < 10; i++)
                for (int j = 0; j < 10; j++) begin
                    Operation = op; SrcA = corner[i]; SrcB = corner[j]; @(negedge clk);
                end
        repeat (4000) begin
            Operation = $urandom_range(0, 15);
            SrcA = $urandom;
            case ($urandom_range(0, 3))
                0: SrcB = SrcA;                                   // equal operands
                1: SrcB = {$urandom_range(0, 32'h07FFFFFF), 5'(($urandom_range(0, 31)))}; // shifts: random upper bits
                2: SrcB = SrcA ^ (32'h1 << $urandom_range(0, 31));// near-equal
                default: SrcB = $urandom;
            endcase
            if ($urandom_range(0, 3) == 0) SrcA = {1'b1, SrcA[30:0]};
            @(negedge clk);
        end
        report();
        $finish;
    end

    task automatic report();
        if (errc[0]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ALUResult", errc[0], errt[0]);
        else $display("Hint: Output '%s' has no mismatches.", "ALUResult");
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
