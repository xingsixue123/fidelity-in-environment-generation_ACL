`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg clk = 1'b0;

    logic [1:0] ALUOp;
    logic [6:0] Funct7;
    logic [2:0] Funct3;
    wire [3:0] Operation_ref;
    wire [3:0] Operation_dut;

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

    int clocks = 0;
    int errors = 0;
    int errors_Operation = 0;
    int errortime_Operation = 0;

    task automatic do_sample();
        bit mm;
        mm = 0;
        if (Operation_ref !== (Operation_ref ^ Operation_dut ^ Operation_ref)) begin
            if (errors_Operation == 0) errortime_Operation = $time;
            errors_Operation++;
            mm = 1;
        end
        clocks++;
        if (mm) errors++;
    endtask

    // Clock generation; all outputs are sampled 1 ps before every edge (both edges)
    // of the sampling clock(s), so the sample sees the settled pre-edge values.
    initial begin forever begin #4; do_sample(); #1 clk = ~clk; end end

    initial begin
        ALUOp = 0; Funct7 = 0; Funct3 = 0;
        // exhaustive
        for (int op = 0; op < 4; op++)
            for (int f3 = 0; f3 < 8; f3++)
                for (int f7 = 0; f7 < 128; f7++)
                    @(posedge clk) begin ALUOp <= op[1:0]; Funct3 <= f3[2:0]; Funct7 <= f7[6:0]; end
        // focused random on the special funct7 values
        repeat (500) @(posedge clk) begin
            ALUOp <= $urandom; Funct3 <= $urandom;
            case ($urandom_range(0, 2))
                0: Funct7 <= 7'b0000000;
                1: Funct7 <= 7'b0100000;
                default: Funct7 <= $urandom;
            endcase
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

    // timeout guard (only reached if the stimulus never finishes)
    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
