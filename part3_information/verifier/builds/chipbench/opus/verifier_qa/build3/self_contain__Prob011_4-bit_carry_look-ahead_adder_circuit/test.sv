`timescale 1 ps/1 ps
`define OK 12
`define INCORRECT 13

module stimulus_gen (
    input clk,
    output logic [3:0] A_in,
    output logic [3:0] B_in,
    output logic C_1
);
    initial begin

        A_in <= 0; B_in <= 0; C_1 <= 0;
        for (int i = 0; i < 512; i++) begin
            @(posedge clk);
            {C_1, A_in, B_in} <= i[8:0];
        end
        repeat (200) begin @(posedge clk); {C_1, A_in, B_in} <= $urandom; end
        @(posedge clk);
        #1 $finish;
    end

endmodule

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int errors_S;
        int errortime_S;
        int errors_CO;
        int errortime_CO;

        int clocks;
    } stats;

    stats stats1;

    reg clk=0;
    initial forever
        #5 clk = ~clk;

    logic [3:0] A_in;
    logic [3:0] B_in;
    logic C_1;
    logic [3:0] S_ref;
    logic [3:0] S_dut;
    logic CO_ref;
    logic CO_dut;

    wire match_S = (S_ref === (S_ref ^ S_dut ^ S_ref));
    wire match_CO = (CO_ref === (CO_ref ^ CO_dut ^ CO_ref));
    wire tb_match = match_S & match_CO;
    wire tb_mismatch = ~tb_match;

    stimulus_gen stim1 (
        .clk(clk),
        .A_in,
        .B_in,
        .C_1 );

    RefModule good1 (
        .A_in,
        .B_in,
        .C_1,
        .S(S_ref),
        .CO(CO_ref) );

    TopModule top_module1 (
        .A_in,
        .B_in,
        .C_1,
        .S(S_dut),
        .CO(CO_dut) );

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
        if (!match_S) begin
            if (stats1.errors_S == 0) stats1.errortime_S = $time;
            stats1.errors_S = stats1.errors_S + 1'b1;
        end
        if (!match_CO) begin
            if (stats1.errors_CO == 0) stats1.errortime_CO = $time;
            stats1.errors_CO = stats1.errors_CO + 1'b1;
        end
    end

    final begin
        if (stats1.errors_S) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "S", stats1.errors_S, stats1.errortime_S);
        else $display("Hint: Output '%s' has no mismatches.", "S");
        if (stats1.errors_CO) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "CO", stats1.errors_CO, stats1.errortime_CO);
        else $display("Hint: Output '%s' has no mismatches.", "CO");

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
