`timescale 1 ps/1 ps
`default_nettype wire

module tb();
    int errors = 0, errortime = 0, samples = 0;
    int errors_Operation = 0, errortime_Operation = 0;
    int shown = 0;

    logic [1:0] ALUOp;
    logic [6:0] Funct7;
    logic [2:0] Funct3;
    wire  [3:0] Operation_ref, Operation_dut;

    RefModule good1 (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Operation_ref));
    TopModule top_module1 (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Operation_dut));

    task automatic check();
        samples++;
        if (Operation_ref !== (Operation_ref ^ Operation_dut ^ Operation_ref)) begin
            if (errors_Operation == 0) errortime_Operation = $time;
            errors_Operation++;
            if (errors == 0) errortime = $time;
            errors++;
            if (shown < 10) begin
                shown++;
                $display("Mismatch at %0t: ALUOp=%b Funct3=%b Funct7=%b  ref=%b dut=%b",
                         $time, ALUOp, Funct3, Funct7, Operation_ref, Operation_dut);
            end
        end
    endtask

    // apply a vector, compare 5 time units later (inputs settled), next vector 10 units later
    task automatic apply(input logic [1:0] op, input logic [6:0] f7, input logic [2:0] f3);
        ALUOp = op; Funct7 = f7; Funct3 = f3;
        #5 check();
        #5;
    endtask

    initial begin
        ALUOp = 0; Funct7 = 0; Funct3 = 0;
        #10;
        // exhaustive: all 2^12 input combinations, in two different orders
        for (int v = 0; v < 4096; v++) apply(v[11:10], v[9:3], v[2:0]);
        for (int v = 4095; v >= 0; v--) apply(v[1:0], v[11:5], v[4:2]);
        // random order
        repeat (2000) apply($urandom, $urandom, $urandom);
        #1 $finish;
    end

    final begin
        if (errors_Operation) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "Operation", errors_Operation, errortime_Operation);
        else $display("Hint: Output '%s' has no mismatches.", "Operation");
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
