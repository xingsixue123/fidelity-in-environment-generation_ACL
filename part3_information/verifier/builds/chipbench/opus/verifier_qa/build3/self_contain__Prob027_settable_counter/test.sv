`timescale 1 ps/1 ps
`define OK 12
`define INCORRECT 13

module stimulus_gen (
    input clk,
    output logic rst_n,
    output logic set,
    output logic [3:0] set_num
);
    initial begin

        rst_n <= 1'b0; set <= 1'b0; set_num <= 4'd0;
        repeat (3) @(posedge clk);
        #2 rst_n = 1'b1;
        repeat (40) begin @(posedge clk); set <= 1'b0; set_num <= $urandom; end
        @(posedge clk); set <= 1'b1; set_num <= 4'd0;
        @(posedge clk); set <= 1'b1; set_num <= 4'd0;
        @(posedge clk); set <= 1'b0;
        @(posedge clk); set <= 1'b1; set_num <= 4'd15;
        @(posedge clk); set <= 1'b0;
        repeat (400) begin
            @(posedge clk);
            set <= ($urandom % 5 == 0);
            set_num <= ($urandom % 4 == 0) ? 4'd0 : $urandom;
        end
        #2 rst_n = 1'b0;
        repeat (2) begin @(posedge clk); set <= 1'b1; set_num <= 4'd7; end
        #2 rst_n = 1'b1;
        repeat (60) begin @(posedge clk); set <= ($urandom % 7 == 0); set_num <= $urandom; end
        @(posedge clk);
        #1 $finish;
    end

endmodule

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int errors_zero;
        int errortime_zero;
        int errors_number;
        int errortime_number;

        int clocks;
    } stats;

    stats stats1;

    reg clk=0;
    initial forever
        #5 clk = ~clk;

    logic rst_n;
    logic set;
    logic [3:0] set_num;
    logic zero_ref;
    logic zero_dut;
    logic [3:0] number_ref;
    logic [3:0] number_dut;

    wire match_zero = (zero_ref === (zero_ref ^ zero_dut ^ zero_ref));
    wire match_number = (number_ref === (number_ref ^ number_dut ^ number_ref));
    wire tb_match = match_zero & match_number;
    wire tb_mismatch = ~tb_match;

    stimulus_gen stim1 (
        .clk(clk),
        .rst_n,
        .set,
        .set_num );

    RefModule good1 (
        .clk,
        .rst_n,
        .set,
        .set_num,
        .zero(zero_ref),
        .number(number_ref) );

    TopModule top_module1 (
        .clk,
        .rst_n,
        .set,
        .set_num,
        .zero(zero_dut),
        .number(number_dut) );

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
        if (!match_zero) begin
            if (stats1.errors_zero == 0) stats1.errortime_zero = $time;
            stats1.errors_zero = stats1.errors_zero + 1'b1;
        end
        if (!match_number) begin
            if (stats1.errors_number == 0) stats1.errortime_number = $time;
            stats1.errors_number = stats1.errors_number + 1'b1;
        end
    end

    final begin
        if (stats1.errors_zero) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "zero", stats1.errors_zero, stats1.errortime_zero);
        else $display("Hint: Output '%s' has no mismatches.", "zero");
        if (stats1.errors_number) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "number", stats1.errors_number, stats1.errortime_number);
        else $display("Hint: Output '%s' has no mismatches.", "number");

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
