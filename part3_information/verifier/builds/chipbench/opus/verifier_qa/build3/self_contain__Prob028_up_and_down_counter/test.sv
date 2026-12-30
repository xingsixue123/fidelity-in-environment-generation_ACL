`timescale 1 ps/1 ps
`define OK 12
`define INCORRECT 13

module stimulus_gen (
    input clk,
    output logic rst_n,
    output logic mode
);
    initial begin

        rst_n <= 1'b0; mode <= 1'b1;
        repeat (3) @(posedge clk);
        #2 rst_n = 1'b1;
        repeat (25) begin @(posedge clk); mode <= 1'b1; end
        repeat (25) begin @(posedge clk); mode <= 1'b0; end
        repeat (400) begin
            @(posedge clk);
            if ($urandom % 6 == 0) mode <= ~mode;
        end
        repeat (100) begin @(posedge clk); mode <= $urandom; end
        #2 rst_n = 1'b0;
        repeat (2) @(posedge clk);
        #2 rst_n = 1'b1;
        @(posedge clk); mode <= 1'b0;
        repeat (30) @(posedge clk);
        #1 $finish;
    end

endmodule

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int errors_number;
        int errortime_number;
        int errors_zero;
        int errortime_zero;

        int clocks;
    } stats;

    stats stats1;

    reg clk=0;
    initial forever
        #5 clk = ~clk;

    logic rst_n;
    logic mode;
    logic [3:0] number_ref;
    logic [3:0] number_dut;
    logic zero_ref;
    logic zero_dut;

    wire match_number = (number_ref === (number_ref ^ number_dut ^ number_ref));
    wire match_zero = (zero_ref === (zero_ref ^ zero_dut ^ zero_ref));
    wire tb_match = match_number & match_zero;
    wire tb_mismatch = ~tb_match;

    stimulus_gen stim1 (
        .clk(clk),
        .rst_n,
        .mode );

    RefModule good1 (
        .clk,
        .rst_n,
        .mode,
        .number(number_ref),
        .zero(zero_ref) );

    TopModule top_module1 (
        .clk,
        .rst_n,
        .mode,
        .number(number_dut),
        .zero(zero_dut) );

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
        if (!match_number) begin
            if (stats1.errors_number == 0) stats1.errortime_number = $time;
            stats1.errors_number = stats1.errors_number + 1'b1;
        end
        if (!match_zero) begin
            if (stats1.errors_zero == 0) stats1.errortime_zero = $time;
            stats1.errors_zero = stats1.errors_zero + 1'b1;
        end
    end

    final begin
        if (stats1.errors_number) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "number", stats1.errors_number, stats1.errortime_number);
        else $display("Hint: Output '%s' has no mismatches.", "number");
        if (stats1.errors_zero) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "zero", stats1.errors_zero, stats1.errortime_zero);
        else $display("Hint: Output '%s' has no mismatches.", "zero");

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
