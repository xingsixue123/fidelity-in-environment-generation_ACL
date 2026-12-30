`timescale 1 ps/1 ps

// Combinational ALU control: exhaustive over ALUOp x Funct3 x Funct7 (4096 combinations), then random.
module tb();
    logic [1:0] ALUOp;
    logic [6:0] Funct7;
    logic [2:0] Funct3;
    wire [3:0] Operation_ref, Operation_dut;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    RefModule good1 (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Operation_ref));
    TopModule top_module1 (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Operation_dut));

    int errors = 0, samples = 0;
    int errc[1]; int errt[1];
    bit chk_en = 0;
    bit en_Operation = 1;

    task automatic note(input int i, inout bit bad);
        if (errc[i] == 0) errt[i] = $time;
        errc[i]++; bad = 1;
    endtask

    task automatic check();
        bit bad;
        bad = 0;
        if (chk_en) begin
            samples++;
            if (en_Operation && Operation_ref !== 'x && Operation_ref !== Operation_dut) note(0, bad);
            if (bad) errors++;
        end
    endtask

    // sample 1 ps before every clock edge
    initial begin #4; forever begin check(); #5; end end

    initial begin : stimulus
        ALUOp = 0; Funct7 = 0; Funct3 = 0;
        @(negedge clk); chk_en = 1;
        for (int k = 0; k < 4096; k++) begin
            {ALUOp, Funct3, Funct7} = k[11:0]; @(negedge clk);
        end
        repeat (500) begin {ALUOp, Funct3, Funct7} = $urandom; @(negedge clk); end
        report();
        $finish;
    end

    task automatic report();
        if (errc[0]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "Operation", errc[0], errt[0]);
        else $display("Hint: Output '%s' has no mismatches.", "Operation");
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
