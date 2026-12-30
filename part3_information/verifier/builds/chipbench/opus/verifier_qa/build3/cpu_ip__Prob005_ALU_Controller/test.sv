`timescale 1 ps/1 ps
`define OK 12
`define INCORRECT 13

module stimulus_gen (
    input clk,
    output logic [1:0] ALUOp,
    output logic [6:0] Funct7,
    output logic [2:0] Funct3
);
    initial begin

        ALUOp <= 0; Funct7 <= 0; Funct3 <= 0;
        for (int i = 0; i < 4096; i++) begin
            @(posedge clk);
            {ALUOp, Funct3, Funct7} <= i[11:0];
        end
        repeat (300) begin
            @(posedge clk);
            ALUOp <= $urandom; Funct3 <= $urandom;
            Funct7 <= ($urandom % 2) ? (($urandom % 2) ? 7'b0100000 : 7'b0000000) : $urandom;
        end
        @(posedge clk);
        #1 $finish;
    end

endmodule

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int errors_Operation;
        int errortime_Operation;

        int clocks;
    } stats;

    stats stats1;

    reg clk=0;
    initial forever
        #5 clk = ~clk;

    logic [1:0] ALUOp;
    logic [6:0] Funct7;
    logic [2:0] Funct3;
    logic [3:0] Operation_ref;
    logic [3:0] Operation_dut;

    wire match_Operation = (Operation_ref === (Operation_ref ^ Operation_dut ^ Operation_ref));
    wire tb_match = match_Operation;
    wire tb_mismatch = ~tb_match;

    stimulus_gen stim1 (
        .clk(clk),
        .ALUOp,
        .Funct7,
        .Funct3 );

    RefModule good1 (
        .ALUOp,
        .Funct7,
        .Funct3,
        .Operation(Operation_ref) );

    TopModule top_module1 (
        .ALUOp,
        .Funct7,
        .Funct3,
        .Operation(Operation_dut) );

    // Compare all outputs 1 ps before every rising and every falling edge of clk.
    reg sample_tick = 0;
    initial begin
        #4;
        forever begin
            sample_tick = ~sample_tick;
            #5;
        end
    end

    always @(sample_tick) begin
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (!match_Operation) begin
            if (stats1.errors_Operation == 0) stats1.errortime_Operation = $time;
            stats1.errors_Operation = stats1.errors_Operation + 1'b1;
        end
    end

    final begin
        if (stats1.errors_Operation) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "Operation", stats1.errors_Operation, stats1.errortime_Operation);
        else $display("Hint: Output '%s' has no mismatches.", "Operation");

        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    // add timeout
    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
