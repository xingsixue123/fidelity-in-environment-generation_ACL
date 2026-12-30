`timescale 1 ps/1 ps
`define OK 12
`define INCORRECT 13

module stimulus_gen (
    input clk,
    output logic [31:0] SrcA,
    output logic [31:0] SrcB,
    output logic [3:0] Operation
);

    function automatic logic [31:0] pick();
        case ($urandom % 10)
            0: pick = 32'h00000000;
            1: pick = 32'h00000001;
            2: pick = 32'hFFFFFFFF;
            3: pick = 32'h80000000;
            4: pick = 32'h7FFFFFFF;
            5: pick = $urandom % 64;
            6: pick = -($urandom % 64);
            default: pick = $urandom;
        endcase
    endfunction

    initial begin

        logic [31:0] a, b;
        logic [3:0] op;
        SrcA <= 0; SrcB <= 0; Operation <= 0;
        // every operation with every corner pair
        for (int o = 0; o < 16; o++) begin
            if (o != 11) begin   // 4'b1011 is never applied
                for (int i = 0; i < 64; i++) begin
                    @(posedge clk);
                    Operation <= o[3:0];
                    a = pick(); b = pick();
                    if (i % 5 == 0) b = a;
                    if (i % 7 == 0) b = a + 1;
                    if (i % 11 == 0) b = a - 1;
                    SrcA <= a; SrcB <= b;
                end
            end
        end
        // shifts with every shift amount and junk in SrcB[31:5]
        for (int o = 4; o < 8; o++) begin
            if (o != 6) begin
                for (int s = 0; s < 32; s++) begin
                    @(posedge clk);
                    Operation <= o[3:0];
                    SrcA <= (s % 2) ? 32'h8000_0001 : $urandom;
                    SrcB <= {$urandom, 5'b0} | s;
                end
            end
        end
        // random mix
        repeat (1500) begin
            @(posedge clk);
            do op = $urandom; while (op == 4'b1011);
            Operation <= op;
            a = pick(); b = ($urandom % 4 == 0) ? a : pick();
            SrcA <= a; SrcB <= b;
        end
        @(posedge clk);
        #1 $finish;
    end

endmodule

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int errors_ALUResult;
        int errortime_ALUResult;

        int clocks;
    } stats;

    stats stats1;

    reg clk=0;
    initial forever
        #5 clk = ~clk;

    logic [31:0] SrcA;
    logic [31:0] SrcB;
    logic [3:0] Operation;
    logic [31:0] ALUResult_ref;
    logic [31:0] ALUResult_dut;

    wire match_ALUResult = (ALUResult_ref === (ALUResult_ref ^ ALUResult_dut ^ ALUResult_ref));
    wire tb_match = match_ALUResult;
    wire tb_mismatch = ~tb_match;

    stimulus_gen stim1 (
        .clk(clk),
        .SrcA,
        .SrcB,
        .Operation );

    RefModule good1 (
        .SrcA,
        .SrcB,
        .Operation,
        .ALUResult(ALUResult_ref) );

    TopModule top_module1 (
        .SrcA,
        .SrcB,
        .Operation,
        .ALUResult(ALUResult_dut) );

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
        if (!match_ALUResult) begin
            if (stats1.errors_ALUResult == 0) stats1.errortime_ALUResult = $time;
            stats1.errors_ALUResult = stats1.errors_ALUResult + 1'b1;
        end
    end

    final begin
        if (stats1.errors_ALUResult) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ALUResult", stats1.errors_ALUResult, stats1.errortime_ALUResult);
        else $display("Hint: Output '%s' has no mismatches.", "ALUResult");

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
