`timescale 1 ps/1 ps
`define OK 12
`define INCORRECT 13

module stimulus_gen (
    input clk,
    output logic A,
    output logic B,
    output logic Ci
);
    initial begin

        A <= 0; B <= 0; Ci <= 0;
        for (int i = 0; i < 8; i++) begin @(posedge clk); {A, B, Ci} <= i[2:0]; end
        repeat (200) begin @(posedge clk); {A, B, Ci} <= $urandom; end
        @(posedge clk);
        #1 $finish;
    end

endmodule

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int errors_D;
        int errortime_D;
        int errors_Co;
        int errortime_Co;

        int clocks;
    } stats;

    stats stats1;

    reg clk=0;
    initial forever
        #5 clk = ~clk;

    logic A;
    logic B;
    logic Ci;
    logic D_ref;
    logic D_dut;
    logic Co_ref;
    logic Co_dut;

    wire match_D = (D_ref === (D_ref ^ D_dut ^ D_ref));
    wire match_Co = (Co_ref === (Co_ref ^ Co_dut ^ Co_ref));
    wire tb_match = match_D & match_Co;
    wire tb_mismatch = ~tb_match;

    stimulus_gen stim1 (
        .clk(clk),
        .A,
        .B,
        .Ci );

    RefModule good1 (
        .A,
        .B,
        .Ci,
        .D(D_ref),
        .Co(Co_ref) );

    TopModule top_module1 (
        .A,
        .B,
        .Ci,
        .D(D_dut),
        .Co(Co_dut) );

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
        if (!match_D) begin
            if (stats1.errors_D == 0) stats1.errortime_D = $time;
            stats1.errors_D = stats1.errors_D + 1'b1;
        end
        if (!match_Co) begin
            if (stats1.errors_Co == 0) stats1.errortime_Co = $time;
            stats1.errors_Co = stats1.errors_Co + 1'b1;
        end
    end

    final begin
        if (stats1.errors_D) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "D", stats1.errors_D, stats1.errortime_D);
        else $display("Hint: Output '%s' has no mismatches.", "D");
        if (stats1.errors_Co) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "Co", stats1.errors_Co, stats1.errortime_Co);
        else $display("Hint: Output '%s' has no mismatches.", "Co");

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
