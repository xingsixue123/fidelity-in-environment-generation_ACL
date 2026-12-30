`timescale 1 ps/1 ps

module tb();

    int errors = 0;
    int errortime = 0;
    int clocks = 0;
    int errors_Operation = 0;
    int errortime_Operation = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic [1:0] ALUOp;
    logic [6:0] Funct7;
    logic [2:0] Funct3;
    logic [3:0] Operation_ref;
    logic [3:0] Operation_dut;

    RefModule good1 (
        .ALUOp(ALUOp),
        .Funct7(Funct7),
        .Funct3(Funct3),
        .Operation(Operation_ref) );

    TopModule top_module1 (
        .ALUOp(ALUOp),
        .Funct7(Funct7),
        .Funct3(Funct3),
        .Operation(Operation_dut) );

    wire tb_match = (Operation_ref === (Operation_ref ^ Operation_dut ^ Operation_ref));

    always @(posedge clk, negedge clk) begin
        clocks++;
        if (!tb_match) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (!(Operation_ref === (Operation_ref ^ Operation_dut ^ Operation_ref))) begin
            if (errors_Operation == 0) errortime_Operation = $time;
            errors_Operation++;
        end
    end

    initial begin
        ALUOp <= 2'd0; Funct7 <= 7'd0; Funct3 <= 3'd0;
        // exhaustive over all 4096 input combinations
        for (int i = 0; i < 4096; i++) @(posedge clk) begin
            ALUOp <= i[11:10]; Funct3 <= i[9:7]; Funct7 <= i[6:0];
        end
        @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_Operation) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "Operation", errors_Operation, errortime_Operation);
        else $display("Hint: Output '%s' has no mismatches.", "Operation");

        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
